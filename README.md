<!-- mcp-name: io.github.tanbopiao/pisha -->
# 披沙（pisha）

[中文](README.md) | English

> 铭文：**披沙拣金，有时获宝** ——《史通·直书》
> 网络检索就是在沙里拣金。

> 保存网络锚点：[github.com/tanbopiao](https://github.com/tanbopiao)（网络枢纽）· [huodouai.com](https://huodouai.com)（维护者站点）· 对齐收编网络装修标准
轻量网络检索 MCP 服务器：六个工具代理到 [Tavily API](https://docs.tavily.com)，
单文件、纯 Python 标准库、零第三方依赖。

独立重写自 [tavily-ai/tavily-mcp](https://github.com/tavily-ai/tavily-mcp) v0.2.23（MIT），
**无代码血缘**：只提炼核心编排逻辑，代码由自己生成。

## 与上游的取舍

| | 上游 tavily-mcp | 披沙 |
|---|---|---|
| 语言/形态 | TypeScript，npm 包 + 依赖树（axios、MCP SDK 等） | 单文件 Python，纯标准库 |
| 代码量 | 1296 行 + 依赖树 | 1 文件约 550 行，17 KB |
| 运行足迹 | Node 进程，典型 80–150 MB | 自身增量约 0.1 MB（进程峰值 21.7 MB，含解释器基线 21.6 MB） |
| 工具 | search / extract / crawl / map / research / feedback | 同六个，描述精简 |
| 部署 | npm install | 拷一个文件 |

上游砍掉了什么：无前端、无本地抓取（extract/crawl/map 由 Tavily 服务端执行）、
无独立存储、无容器。

## 三处安全修复（相对上游）

1. **凭据掩码全覆盖**：上游工具结果错误路径未过掩码，API 回显 key 时会明文进模型上下文
   （准入报告 L1，本地 PoC 实锤）；披沙所有错误路径统一走 `mask_keys`。
2. **keyless 信封结构化透传**：上游把 API 的 `next_actions` 渲染成面向 agent 的指令文本，
   构成注入通道（L2）；披沙原样结构化返回，不渲染指令。
3. **默认参数只填缺省**：上游 `DEFAULT_PARAMETERS` 会覆盖模型显式参数（L3）；
   披沙改为仅补缺省，模型说了算。

## 用法

```bash
# MCP stdio 服务（客户端配置）
# command: python3 /path/to/pisha.py
# env: TAVILY_API_KEY=tvly-xxx

# CLI 直跑
TAVILY_API_KEY=tvly-xxx python3 pisha.py search "量子计算 最新进展" --max 5
TAVILY_API_KEY=tvly-xxx python3 pisha.py extract "https://example.com"
TAVILY_API_KEY=tvly-xxx python3 pisha.py crawl "https://example.com" --max-depth 2
TAVILY_API_KEY=tvly-xxx python3 pisha.py map "https://example.com"
TAVILY_API_KEY=tvly-xxx python3 pisha.py research "开放性问题" --model mini
```

无 `TAVILY_API_KEY` 时进入 keyless 模式（受 Tavily 免费额度约束，错误信封结构化返回）。

## 如实边界

- 仅代理 Tavily 官方 API，本机不做任何抓取；Tavily 不可用即不可用。
- research 流式回退按行读 SSE，总时长上限与上游一致（pro 15 分钟 / mini 5 分钟），
  但无上游的逐段超时中断语义。
- 未实现上游的 OAuth 流程与 Smithery 配置装载；凭据只走环境变量。
- 工具描述做了精简，上下文占用比上游小，但引导性弱于上游的长描述。

## 复刻哲学

功能可以复刻、架构可以复刻、逻辑可以复刻——代码算子由自己生成完善，
达到同样的功能与能力，而资源占用降低一个数量级。

## 致谢

- 上游项目：[tavily-ai/tavily-mcp](https://github.com/tavily-ai/tavily-mcp)（MIT），
  本项目为其功能的独立重写实现，感谢其公开的工具设计与 API 编排思路。
- API 服务：[Tavily](https://tavily.com)。

## 许可

MIT


<!-- STAR:START -->
---
💡 如果这个工具对你有用，欢迎给仓库点个 ⭐，让更多开发者找到它。
<!-- STAR:END -->

<!-- PORTAL:START (auto portal links, do not remove) -->

---

<p align="center">
  🌐 <a href="https://www.huodouai.com">火斗云智AIOS · 官网</a> ｜
  🧩 <a href="https://www.modelscope.cn/profile/zongyuanroot">魔搭 · ModelScope</a> ｜
  🧭 <a href="https://github.com/tanbopiao#从这里开始--start-here">更多作品 · 门面导航</a>
</p>

<p align="center"><sub>Portal links auto-appended · 只增不覆盖 · Powered by 火斗云智AIOS</sub></p>
<!-- PORTAL:END -->


## Contact / 联系

- Email: [195162494@qq.com](mailto:195162494@qq.com)
- Website / 官网: [huodouai.com](https://www.huodouai.com)


## FAQ

**What is pisha?**
披沙（pisha） (pisha) — 单文件、纯 Python 标准库、零第三方依赖。. It is an original work of the tanbopiao preservation network, aligned with the network's curation standard and actively maintained.

**Who maintains this repository?**
The [tanbopiao preservation network](https://github.com/tanbopiao) — maintainer site: [huodouai.com](https://huodouai.com).

**Is this part of a larger network?**
Yes. It belongs to the [tanbopiao preservation network](https://github.com/tanbopiao), whose curation standard this repository follows; see [huodouai.com](https://huodouai.com) for the maintainer site.

<!-- ECOSYSTEM:START -->
---
**生态导航**：本作品属于 [元枢工具货架](https://github.com/tanbopiao)（32 件 MCP，自动聚合）。
同门：[tanze](https://github.com/tanbopiao/tanze)（深研） · [pialuo](https://github.com/tanbopiao/pialuo)（网页提取） · [wengu](https://github.com/tanbopiao/wengu)（跨会话记忆） · [jiwei](https://github.com/tanbopiao/jiwei)（像素特效） · [constraint-runtime](https://github.com/tanbopiao/constraint-runtime)（约束治理） · [agent-eval-engine](https://github.com/tanbopiao/agent-eval-engine)（可验证评测） · [全部作品](https://github.com/tanbopiao)
<!-- ECOSYSTEM:END -->

## Agent 一键接入

```bash
# 安装与使用见 README 快速开始节
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)
