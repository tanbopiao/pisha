# -*- coding: utf-8 -*-
"""披沙（pisha）—— 轻量网络检索 MCP 服务器

道统铭文：披沙拣金，有时获宝（《史通·直书》）。
独立重写自 tavily-ai/tavily-mcp（MIT），无代码血缘；纯标准库零依赖。
"""
from .core import (  # noqa: F401
    handle,
    main,
    main_cli,
    serve_stdio,
)

__version__ = "0.1.0"
