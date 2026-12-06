#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""披沙（pisha）— 轻量网络检索 MCP 服务器

铭文：披沙拣金，有时获宝（《史通·直书》）。网络检索就是在沙里拣金。

独立重写自 tavily-ai/tavily-mcp v0.2.23（MIT），无代码血缘。
只提炼核心编排：六个检索工具代理到 api.tavily.com，其余外围全砍。
上游 1296 行 TypeScript + axios + 依赖树，本实现单文件纯标准库。

相对上游的三处修复（见准入报告 promo-pipeline/pisha-admission-report.md）：
- L1：所有错误路径统一过凭据掩码（上游工具结果路径漏掩码）；
- L2：keyless 错误信封结构化透传，不渲染成面向 agent 的指令文本（防注入通道）；
- L3：DEFAULT_PARAMETERS 仅填缺省，不覆盖模型显式参数（上游语义为 env 压过模型）。

形态：
- MCP stdio 服务：JSON-RPC 2.0 over stdio，零第三方依赖；
- CLI 脚本：python3 pisha.py search "query" [--json] 等。

边界（如实）：仅代理 Tavily 官方 API；extract/crawl/map 由 Tavily 服务端执行，
本机不做抓取；research 流式回退按行读 SSE，无上游的 15 分钟硬超时中断语义。

用法：
  MCP:   TAVILY_API_KEY=tvly-xxx python3 pisha.py            # stdio 服务
  CLI:   TAVILY_API_KEY=tvly-xxx python3 pisha.py search "query"
         python3 pisha.py extract "https://example.com"
         python3 pisha.py crawl "https://example.com" --max-depth 2
         python3 pisha.py map "https://example.com"
         python3 pisha.py research "topic" --model mini
         python3 pisha.py feedback "query" --score 5

许可：MIT。致谢上游 tavily-ai/tavily-mcp（独立重写、无代码血缘）。
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

API_BASE = "https://api.tavily.com"
DOCS = {
    "search": "https://docs.tavily.com/documentation/api-reference/search",
    "extract": "https://docs.tavily.com/documentation/api-reference/extract",
    "crawl": "https://docs.tavily.com/documentation/api-reference/crawl",
    "map": "https://docs.tavily.com/documentation/api-reference/map",
    "research": "https://docs.tavily.com/documentation/api-reference/research",
    "feedback": "https://docs.tavily.com/documentation/api-reference/feedback",
}

API_KEY = os.environ.get("TAVILY_API_KEY", "").strip()
HUMAN_ID = os.environ.get("TAVILY_HUMAN_ID", "").strip()
IS_KEYLESS = not API_KEY

# L3 修复：env 默认参数只填缺省，不覆盖显式传入
DEFAULT_PARAMETERS = {}
if os.environ.get("DEFAULT_PARAMETERS"):
    try:
        raw = json.loads(os.environ["DEFAULT_PARAMETERS"])
        if isinstance(raw, dict):
            DEFAULT_PARAMETERS = raw
    except ValueError:
        pass


# ---------- 凭据掩码（L1 修复：所有错误路径统一走这里） ----------

_KEY_PATTERNS = re.compile(
    r"(tvly-[A-Za-z0-9\-_]{6,})"                       # tavily key
    r"|(Bearer\s+\S+)"                                  # bearer header
    r"|([A-Za-z0-9+/=_-]{24,})",                        # 长随机串兜底
    re.IGNORECASE,
)


def mask_keys(text):
    """掩码文本中的凭据：保留首尾各 4 字符，中间 ****。"""
    if text is None:
        return ""

    def _mask(m):
        tok = next(g for g in m.groups() if g)
        if len(tok) <= 8:
            return "****"
        return tok[:4] + "****" + tok[-4:]

    return _KEY_PATTERNS.sub(_mask, str(text))


def strip_empty(obj):
    if isinstance(obj, dict):
        return {k: strip_empty(v) for k, v in obj.items() if v is not None and v != [] and v != {}}
    if isinstance(obj, list):
        return [strip_empty(v) for v in obj]
    return obj


# ---------- HTTP ----------

def tavily_post(endpoint, payload, stream=False, timeout=120):
    """POST 到 Tavily API。返回 (status, data, raw_response_or_None)。"""
    body = dict(payload)
    if not IS_KEYLESS:
        body["api_key"] = API_KEY  # 上游 API 设计要求 key 同时在请求体
    headers = {"Content-Type": "application/json", "Accept": "text/event-stream" if stream else "application/json"}
    if HUMAN_ID:
        headers["X-Human-Id"] = HUMAN_ID
    req = urllib.request.Request(
        API_BASE + endpoint,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
        if stream:
            return resp.status, resp, None
        return resp.status, json.loads(resp.read().decode("utf-8")), None
    except urllib.error.HTTPError as e:
        try:
            data = json.loads(e.read().decode("utf-8"))
        except Exception:
            data = {}
        return e.code, data, None


def tavily_get(endpoint, timeout=30):
    headers = {}
    if API_KEY:
        headers["Authorization"] = "Bearer " + API_KEY
    if HUMAN_ID:
        headers["X-Human-Id"] = HUMAN_ID
    req = urllib.request.Request(API_BASE + endpoint, headers=headers, method="GET")
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
        return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


def api_error(status, data, docs_key):
    """统一错误返回：detail/message 掩码后拼接（L1 修复）。"""
    detail = data.get("detail", data.get("message", ""))
    if isinstance(detail, dict):
        detail = json.dumps(detail, ensure_ascii=False)
    return {"error": "Tavily API error (HTTP %s): %s | docs: %s" % (status, mask_keys(detail), DOCS[docs_key])}


# ---------- 六个工具实现 ----------

def apply_defaults(params):
    """L3 修复：DEFAULT_PARAMETERS 仅填缺省。"""
    for k, v in DEFAULT_PARAMETERS.items():
        if k not in params or params[k] is None:
            params[k] = v
    return params


def tool_search(args):
    p = apply_defaults(dict(args))
    if (p.get("start_date") or p.get("end_date")) and p.get("time_range"):
        p["time_range"] = None  # 上游同款约束：日期区间与 time_range 互斥
    status, data, _ = tavily_post("/search", strip_empty(p))
    if status != 200:
        return api_error(status, data, "search")
    return {"content": json.dumps(data, ensure_ascii=False)}


def tool_extract(args):
    status, data, _ = tavily_post("/extract", strip_empty(dict(args)))
    if status != 200:
        return api_error(status, data, "extract")
    return {"content": json.dumps(data, ensure_ascii=False)}


def tool_crawl(args):
    status, data, _ = tavily_post("/crawl", strip_empty(dict(args)))
    if status != 200:
        return api_error(status, data, "crawl")
    return {"content": json.dumps(data, ensure_ascii=False)}


def tool_map(args):
    status, data, _ = tavily_post("/map", strip_empty(dict(args)))
    if status != 200:
        return api_error(status, data, "map")
    return {"content": json.dumps(data, ensure_ascii=False)}


def tool_feedback(args):
    status, data, _ = tavily_post("/feedback", strip_empty(dict(args)))
    if status != 200:
        return api_error(status, data, "feedback")
    return {"content": json.dumps(data, ensure_ascii=False)}


def research_poll(args):
    """轮询式 research：2s 起步、1.5x 退避、上限 10s；pro 15 分钟 / mini 5 分钟。"""
    model = args.get("model") or "auto"
    status, data, _ = tavily_post("/research", {"input": args.get("input", ""), "model": model})
    if status == 400 and isinstance(data.get("detail"), dict) and data["detail"].get("error_code") == "research_stream_required":
        return research_stream(args)  # 透明回退到流式
    if status == 401:
        return {"error": "Invalid API key | docs: " + DOCS["research"]}
    if status == 429:
        return {"error": "Usage limit exceeded | docs: " + DOCS["research"]}
    if status != 200:
        return api_error(status, data, "research")
    request_id = data.get("request_id")
    if not request_id:
        return {"error": "No request_id returned | docs: " + DOCS["research"]}

    max_seconds = 300 if model == "mini" else 900
    interval, elapsed = 2.0, 0.0
    while elapsed < max_seconds:
        time.sleep(interval)
        elapsed += interval
        st, poll = tavily_get("/research/" + request_id)
        if st == 404:
            return {"error": "Research task not found"}
        if st != 200:
            return api_error(st, poll, "research")
        if poll.get("status") == "completed":
            return {"content": poll.get("content") or ""}
        if poll.get("status") == "failed":
            return {"error": "Research task failed | docs: " + DOCS["research"]}
        interval = min(interval * 1.5, 10.0)
    return {"error": "Research task timed out | docs: " + DOCS["research"]}


def research_stream(args):
    """流式回退：SSE 按行读，拼装报告。"""
    model = args.get("model") or "auto"
    max_seconds = 300 if model == "mini" else 900
    status, resp, _ = tavily_post(
        "/research", {"input": args.get("input", ""), "model": model, "responseType": "stream"},
        stream=True, timeout=max_seconds,
    )
    if status != 200:
        return api_error(status, resp if isinstance(resp, dict) else {}, "research")
    chunks = []
    start = time.time()
    try:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("data:"):
                payload = line[5:].strip()
                if payload and payload != "[DONE]":
                    try:
                        ev = json.loads(payload)
                        c = ev.get("content") or ev.get("delta") or ""
                        if c:
                            chunks.append(c)
                    except ValueError:
                        chunks.append(mask_keys(payload))
            if time.time() - start > max_seconds:
                break
    finally:
        resp.close()
    return {"content": "".join(chunks)}


def tool_research(args):
    if not args.get("input"):
        return {"error": "input is required"}
    return research_poll(args)


# ---------- 工具清单（描述精简，不倾注指令） ----------

def _s(**kw):
    return {"type": kw.get("type", "string"), "description": kw["d"]}


TOOLS = [
    {
        "name": "search",
        "description": "网络搜索，返回摘要与来源 URL。适合知识截止后的新闻、事实、数据查询。",
        "inputSchema": {"type": "object", "properties": {
            "query": _s(d="搜索词，简短具体"),
            "search_depth": _s(type="string", d="basic / advanced / fast / ultra-fast，默认 basic"),
            "topic": _s(type="string", d="general 或 news"),
            "time_range": _s(type="string", d="时间范围，如 day / week / month / year"),
            "start_date": _s(d="起始日期 YYYY-MM-DD"),
            "end_date": _s(d="截止日期 YYYY-MM-DD"),
            "max_results": _s(type="integer", d="结果数上限，默认 5"),
            "include_domains": {"type": "array", "items": {"type": "string"}, "description": "限定域名"},
            "exclude_domains": {"type": "array", "items": {"type": "string"}, "description": "排除域名"},
            "include_answer": _s(type="boolean", d="是否返回 AI 摘要"),
            "include_raw_content": _s(type="boolean", d="是否返回原文全文（响应会很大）"),
            "country": _s(d="国家偏向，完整国名"),
        }, "required": ["query"]},
    },
    {
        "name": "extract",
        "description": "抓取 URL 页面内容，返回 markdown 或文本。用于读全文或核实搜索结果。",
        "inputSchema": {"type": "object", "properties": {
            "urls": {"type": "array", "items": {"type": "string"}, "description": "URL 列表"},
            "extract_depth": _s(type="string", d="basic / advanced（受保护站点用 advanced）"),
            "format": _s(type="string", d="markdown 或 text"),
            "query": _s(d="按相关性重排内容块；表格/列表/数据文件留空"),
        }, "required": ["urls"]},
    },
    {
        "name": "crawl",
        "description": "从某 URL 起爬取站点，可配深度与广度。",
        "inputSchema": {"type": "object", "properties": {
            "url": _s(d="起始 URL"),
            "max_depth": _s(type="integer", d="爬取深度"),
            "max_breadth": _s(type="integer", d="每层跟随链接数"),
            "limit": _s(type="integer", d="最多页数"),
            "query": _s(d="相关性过滤词"),
        }, "required": ["url"]},
    },
    {
        "name": "map",
        "description": "发现站点 URL 结构，返回链接清单。",
        "inputSchema": {"type": "object", "properties": {
            "url": _s(d="起始 URL"),
            "max_depth": _s(type="integer", d="探索深度"),
            "limit": _s(type="integer", d="最多链接数"),
        }, "required": ["url"]},
    },
    {
        "name": "research",
        "description": "深度研究：对开放性问题生成带引用的研究报告，耗时数分钟。简单问题用 search。",
        "inputSchema": {"type": "object", "properties": {
            "input": _s(d="研究问题"),
            "model": _s(type="string", d="auto / mini / pro，默认 auto"),
        }, "required": ["input"]},
    },
    {
        "name": "feedback",
        "description": "向 Tavily 提交检索质量反馈。",
        "inputSchema": {"type": "object", "properties": {
            "query": _s(d="原始查询"),
            "score": _s(type="integer", d="质量评分 1-5"),
            "message": _s(d="补充说明"),
        }, "required": ["query", "score"]},
    },
]

TOOL_FUNCS = {
    "search": tool_search,
    "extract": tool_extract,
    "crawl": tool_crawl,
    "map": tool_map,
    "research": tool_research,
    "feedback": tool_feedback,
}


# ---------- MCP stdio ----------

def mcp_result(payload):
    return {"content": [{"type": "text", "text": payload.get("content") if isinstance(payload.get("content"), str)
                         else json.dumps(payload, ensure_ascii=False)}],
            "isError": "error" in payload}


def handle(req):
    method = req.get("method")
    rid = req.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": req.get("params", {}).get("protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "pisha", "version": "0.1.0"},
        }}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = req["params"]["name"]
        args = req["params"].get("arguments") or {}
        fn = TOOL_FUNCS.get(name)
        if not fn:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": "unknown tool: " + name}}
        try:
            return {"jsonrpc": "2.0", "id": rid, "result": mcp_result(fn(args))}
        except Exception as e:  # 所有异常路径统一掩码（L1 修复）
            return {"jsonrpc": "2.0", "id": rid, "result": mcp_result({"error": mask_keys(str(e))})}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if rid is not None:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "method not found"}}
    return None  # notification，不回


def serve_stdio():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            continue
        out = handle(req)
        if out is not None:
            try:
                sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
                sys.stdout.flush()
            except BrokenPipeError:
                break  # 客户端已断开，静默退出


# ---------- CLI ----------

def main_cli(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]

    def argval(flag, default=None, cast=str):
        if flag in rest:
            return cast(rest[rest.index(flag) + 1])
        return default

    if cmd == "search":
        args = {"query": rest[0] if rest else ""}
        for flag, key, cast in [("--depth", "search_depth", str), ("--topic", "topic", str),
                                ("--max", "max_results", int), ("--country", "country", str)]:
            v = argval(flag, cast=cast)
            if v is not None:
                args[key] = v
        out = tool_search(args)
    elif cmd == "extract":
        out = tool_extract({"urls": rest or [], "format": argval("--format", "markdown")})
    elif cmd == "crawl":
        out = tool_crawl({"url": rest[0] if rest else "", "max_depth": argval("--max-depth", 1, int),
                          "limit": argval("--limit", 20, int)})
    elif cmd == "map":
        out = tool_map({"url": rest[0] if rest else "", "limit": argval("--limit", 50, int)})
    elif cmd == "research":
        out = tool_research({"input": rest[0] if rest else "", "model": argval("--model", "auto")})
    elif cmd == "feedback":
        out = tool_feedback({"query": rest[0] if rest else "", "score": argval("--score", 5, int)})
    else:
        print("unknown command: %s" % cmd, file=sys.stderr)
        return 2

    if "--json" in rest or os.environ.get("PISHA_JSON"):
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(out.get("content") or out.get("error") or json.dumps(out, ensure_ascii=False))
    return 0


def main(argv=None):
    """控制台入口：无参数启动 stdio MCP 服务，带参数走 CLI。"""
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        serve_stdio()
        return 0
    return main_cli(list(argv))
