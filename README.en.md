# pisha (披沙)

[中文](README.md) | English

> Epigraph: **"Sift sand for gold, and at times a treasure emerges"** — from the Shitong ("Zhishu" chapter, by Liu Zhiji, Tang dynasty)
> Web search is sifting gold from sand.

A lightweight web-search MCP server: six tools proxying to the [Tavily API](https://docs.tavily.com),
in a single file, pure Python standard library, zero third-party dependencies.

Independently rewritten from [tavily-ai/tavily-mcp](https://github.com/tavily-ai/tavily-mcp) v0.2.23 (MIT),
**with no shared code lineage**: only the core orchestration logic was distilled; the code itself was written from scratch.

## Trade-offs Against Upstream

| | Upstream tavily-mcp | pisha |
|---|---|---|
| Language / form | TypeScript, npm package + dependency tree (axios, MCP SDK, etc.) | Single-file Python, pure standard library |
| Code size | 1,296 lines + dependency tree | 1 file, ~550 lines, 17 KB |
| Runtime footprint | Node process, typically 80–150 MB | ~0.1 MB incremental (process peak 21.7 MB, including a 21.6 MB interpreter baseline) |
| Tools | search / extract / crawl / map / research / feedback | Same six, with slimmer descriptions |
| Deployment | npm install | Copy one file |

What upstream deliberately omits: no frontend, no local scraping (extract/crawl/map are executed server-side by Tavily),
no standalone storage, no container.

## Three Security Fixes (Relative to Upstream)

1. **Full credential masking on every path**: in upstream, the error paths of tool results bypass masking, so when the API echoes the key, it can enter the model context in plaintext (admission-report L1, confirmed by a local PoC); in pisha, all error paths go through `mask_keys` uniformly.
2. **Structured pass-through of the keyless envelope**: upstream renders the API's `next_actions` into agent-facing instruction text, forming an injection channel (L2); pisha returns it as structured data, without rendering instructions.
3. **Defaults only fill gaps**: upstream's `DEFAULT_PARAMETERS` can override the model's explicit parameters (L3); pisha only fills in defaults when absent — the model's explicit choice wins.

## Usage

```bash
# MCP stdio server (client configuration)
# command: python3 /path/to/pisha.py
# env: TAVILY_API_KEY=tvly-xxx

# Direct CLI runs
TAVILY_API_KEY=tvly-xxx python3 pisha.py search "量子计算 最新进展" --max 5
TAVILY_API_KEY=tvly-xxx python3 pisha.py extract "https://example.com"
TAVILY_API_KEY=tvly-xxx python3 pisha.py crawl "https://example.com" --max-depth 2
TAVILY_API_KEY=tvly-xxx python3 pisha.py map "https://example.com"
TAVILY_API_KEY=tvly-xxx python3 pisha.py research "开放性问题" --model mini
```

(The search and research terms above are sample queries; substitute your own.)

Without `TAVILY_API_KEY`, pisha enters keyless mode (subject to Tavily's free-tier limits; errors are returned as structured envelopes).

## Honest Boundaries

- It only proxies the official Tavily API; no scraping happens locally. If Tavily is down, pisha is down.
- The research streaming fallback reads SSE line by line, with the same overall time caps as upstream (pro 15 min / mini 5 min),
  but without upstream's per-segment timeout-interruption semantics.
- Upstream's OAuth flow and Smithery configuration loading are not implemented; credentials travel only via environment variables.
- Tool descriptions are slimmer, so context usage is smaller than upstream's, but with less steering power than upstream's longer descriptions.

## Rewrite Philosophy

Features can be replicated, architecture can be replicated, logic can be replicated — while the code itself is written and refined from scratch,
reaching the same functionality and capability at an order-of-magnitude lower resource footprint.

## Acknowledgments

- Upstream project: [tavily-ai/tavily-mcp](https://github.com/tavily-ai/tavily-mcp) (MIT).
  This project is an independent rewrite of its functionality; thanks for its public tool design and API orchestration ideas.
- API service: [Tavily](https://tavily.com).

## License

MIT


<!-- STAR:START -->
---
💡 If this tool is useful to you, a ⭐ on the repo helps other developers discover it.
<!-- STAR:END -->

<!-- PORTAL:START (auto portal links, do not remove) -->

---

<p align="center">
  🌐 <a href="https://www.huodouai.com">Huodou Cloud AIOS · Official Site</a> ｜
  🧩 <a href="https://www.modelscope.cn/profile/zongyuanroot">ModelScope</a> ｜
  🧭 <a href="https://github.com/tanbopiao#从这里开始--start-here">More Works · Portal</a>
</p>

<p align="center"><sub>Portal links auto-appended · Powered by YUANSHU</sub></p>
<!-- PORTAL:END -->
