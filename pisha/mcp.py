#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pisha MCP 服务入口：JSON-RPC 2.0 over stdio（零依赖薄封装）。

启动：pisha-mcp（或 python -m pisha.mcp）
凭据经环境变量 TAVILY_API_KEY 传入，本模块不读取、不存储任何密钥。
"""
import sys

from .core import serve_stdio


def main() -> None:
    serve_stdio()


if __name__ == "__main__":
    main()
