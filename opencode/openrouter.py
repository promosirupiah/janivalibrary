#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""openrouter.py — OpenRouter LLM CLI + MCP STDIO server.

Uses the OpenRouter provider/model definitions from the user's opencode.json.
The OpenRouter catalog is embedded as a fallback so this script remains portable;
if a sibling opencode.json (or --config path) exists, it is loaded at runtime.

PYTHON / PACKAGE REQUIREMENTS
-----------------------------
- Python 3.10+
- MCP Python SDK v1 (FastMCP): `mcp>=1.30,<2`
- httpx: `httpx>=0.27,<1`
- python-dotenv: `python-dotenv>=1,<2` (optional; reads .env if installed)

Install:
    python -m pip install --upgrade pip
    python -m pip install "mcp>=1.30,<2" "httpx>=0.27,<1" "python-dotenv>=1,<2"

API KEY
-------
- Set OPENROUTER_API_KEY in the environment or a .env file beside this script.
- Never hardcode or print the API key.
- OpenRouter API: https://openrouter.ai/api/v1/chat/completions

PRICE SNAPSHOT FROM THE PROVIDED opencode.json
----------------------------------------------
All figures below are USD per 1 million tokens and are copied from the
`providers.openrouter.models[*].cost` values in the user's opencode.json.
They are configuration snapshots, NOT a live pricing feed or a billing quote.
The effective cost may vary by endpoint/provider, tiered context, caching,
modality, or later OpenRouter price changes. Check https://openrouter.ai/models
and the OpenRouter activity/credits pages before budgeting production usage.

PRICING BY OPENCODE MODEL ALIAS (USD / 1M TOKENS)
# gpt-oss-20b-darkbloom-fp4: OpenAI GPT-OSS 20B | Darkbloom FP4 | OUTPUT $0.0765/1M | API ID: openai/gpt-oss-20b | input $0.0153/1M | output $0.0765/1M
# ling-3-0-flash-antdigital-fp8: Ling 3.0 Flash | TEXT ONLY | Ant Digital FP8 | OUTPUT $0.063/1M | API ID: inclusionai/ling-3.0-flash | input $0.021/1M | output $0.063/1M
# qwen-3-7-flash: Qwen 3.7 Flash | Alibaba | OUTPUT $0.13/1M (tiered) | API ID: qwen/qwen3.7-flash | input $0.03/1M | output $0.13/1M
# tencent-hy4-flash: Tencent Hy4 Flash | Tencent Cloud FP8 | OUTPUT $0.1405/1M | API ID: tencent/hy4-flash | input $0.035/1M | output $0.1405/1M
# ling-3-0-tiny: Ling 3.0 Tiny | Ant Digital FP8 | OUTPUT $0.045/1M | API ID: inclusionai/ling-3.0-tiny | input $0.015/1M | output $0.045/1M
# llama-3-1-8b-instruct: Llama 3.1 8B Instruct | DeepInfra FP8 | OUTPUT $0.04/1M | API ID: meta-llama/llama-3.1-8b-instruct | input $0.02/1M | output $0.04/1M
# glm-5-3-flash: GLM 5.3 Flash | Relace FP4 | OUTPUT $0.0815/1M | API ID: z-ai/glm-5.3-flash | input $0.0356/1M | output $0.0815/1M
# muse-spark-1-3-contributor: Muse Spark 1.3 Contributor | Meta | OUTPUT $0.20/1M | API ID: meta/muse-spark-1.3-contributor | input $0.1/1M | output $0.2/1M
# mimo-v2-6-flash: MiMo V2.6 Flash | Darkbloom FP4 | OUTPUT $0.28/1M | API ID: xiaomi/mimo-v2.6-flash | input $0.1/1M | output $0.28/1M
# qwen3-5-9b-deepinfra-flex: Qwen 3.5 9B | DeepInfra Flex | OUTPUT $0.12/1M | API ID: qwen/qwen3.5-9b | input $0.08/1M | output $0.12/1M
# deepseek-v4-flash-0731-relace-fp4: DeepSeek V4 Flash 0731 | Relace FP4 | OUTPUT $0.14/1M | API ID: deepseek/deepseek-v4-flash-0731 | input $0.07/1M | output $0.14/1M
# ling-3-0-flash-deepinfra-fp4: Ling 3.0 Flash | TEXT ONLY | DeepInfra FP4 | OUTPUT $0.18/1M | API ID: inclusionai/ling-3.0-flash | input $0.06/1M | output $0.18/1M
# ling-3-0-flash-vl-deepinfra-fp4: Ling 3.0 Flash VL | VISION | DeepInfra FP4 | OUTPUT $0.18/1M | API ID: inclusionai/ling-3.0-flash-vl | input $0.06/1M | output $0.18/1M
# glm-5-3-flash-pareto-nvfp4: GLM 5.3 Flash | Pareto Inference NVFP4 | OUTPUT $0.125/1M | API ID: z-ai/glm-5.3-flash | input $0.0375/1M | output $0.125/1M
# qwen-3-5-9b-primeintellect-bf16: Qwen3.5 9B | Prime Intellect BF16 | OUTPUT $0.108/1M | API ID: qwen/qwen3.5-9b | input $0.074/1M | output $0.108/1M
# qwen-3-5-9b-darkbloom-fp4: Qwen3.5 9B | Darkbloom FP4 | OUTPUT $0.11172/1M | API ID: qwen/qwen3.5-9b | input $0.07644/1M | output $0.11172/1M
# qwen-3-7-flash-alibaba: Qwen 3.7 Flash | Alibaba | OUTPUT $0.13/1M BASE (TIERED) | API ID: qwen/qwen3.7-flash | input $0.03/1M | output $0.13/1M
# mimo-v2-6-flash-cohere-fp8: MiMo V2.6 Flash | Cohere FP8 | OUTPUT $0.28/1M | API ID: xiaomi/mimo-v2.6-flash | input $0.14/1M | output $0.28/1M
# tencent-hy4-flash-tencent-fp8: Tencent Hy4 Flash | Tencent Cloud FP8 | OUTPUT $0.1405/1M | API ID: tencent/hy4-flash | input $0.035/1M | output $0.1405/1M
# tencent-hy4-flash-pearl-research-fp8: Tencent Hy4 Flash | Pearl Research FP8 | OUTPUT $0.20/1M | API ID: tencent/hy4-flash | input $0.05/1M | output $0.2/1M
# gpt-6-2-astra: OpenAI GPT-6.2 Astra | OUTPUT $40/1M | API ID: openai/gpt-6.2-astra | input $8.0/1M | output $40.0/1M
# gpt-6-2-sol: OpenAI GPT-6.2 Sol | OUTPUT $10/1M | API ID: openai/gpt-6.2-sol | input $2.0/1M | output $10.0/1M
# claude-fable-5-2: Claude Fable 5.2 | OUTPUT $40/1M | API ID: anthropic/claude-fable-5.2 | input $8.0/1M | output $40.0/1M
# claude-opus-5-5: Claude Opus 5.5 | OUTPUT $20/1M | API ID: anthropic/claude-opus-5.5 | input $4.0/1M | output $20.0/1M
# claude-sonnet-5-5: Claude Sonnet 5.5 | OUTPUT $10/1M | API ID: anthropic/claude-sonnet-5.5 | input $2.0/1M | output $10.0/1M
# claude-haiku-5-5: Claude Haiku 5.5 | OUTPUT $0.50/1M BASE | API ID: anthropic/claude-haiku-5.5 | input $0.1/1M | output $0.5/1M
# gemini-4-hydrogen: Google Gemini 4 Hydrogen | OUTPUT $7.5/1M | API ID: google/gemini-4-hydrogen | input $1.5/1M | output $7.5/1M
# gemini-4-argon: Google Gemini 4 Argon | OUTPUT $10/1M | API ID: google/gemini-4-argon | input $2.0/1M | output $10.0/1M
# gemini-4-carbon: Google Gemini 4 Carbon | OUTPUT $10/1M | API ID: google/gemini-4-carbon | input $2.0/1M | output $10.0/1M
# gemini-4-neon: Google Gemini 4 Neon | OUTPUT $15/1M | API ID: google/gemini-4-neon | input $3.0/1M | output $15.0/1M
# gemini-pro-latest: Google Gemini Pro Latest (alias) | OUTPUT $10/1M | API ID: ~google/gemini-pro-latest | input $2.0/1M | output $10.0/1M
# gemini-flash-latest: Google Gemini Flash Latest (alias) | OUTPUT $7.5/1M | API ID: ~google/gemini-flash-latest | input $1.5/1M | output $7.5/1M
# grok-4-7: xAI Grok 4.7 | OUTPUT $6/1M BASE (>$200K prompt: $12/1M) | API ID: x-ai/grok-4.7 | input $2.0/1M | output $6.0/1M
# grok-latest: xAI Grok Latest (alias) | OUTPUT $6/1M BASE (>$200K prompt: $12/1M) | API ID: ~x-ai/grok-latest | input $2.0/1M | output $6.0/1M

USAGE — CLI
-----------
    python openrouter.py --pricing
    python openrouter.py --list-models
    python openrouter.py --model glm-5-3-flash --prompt "Explain MCP"
    python openrouter.py --model glm-5-3-flash --prompt "Hello" --stream
    python openrouter.py --model openai/gpt-6.2-sol --prompt "Hello"
    python openrouter.py --live-models --query "glm"

USAGE — MCP STDIO
-----------------
    python openrouter.py --mcp

GOOSE CONFIG EXAMPLE (~/.config/goose/config.yaml):
    extensions:
      openrouter:
        name: openrouter
        enabled: true
        type: stdio
        cmd: python
        args: ["D:/tools/openrouter.py", "--mcp"]
        envs: { OPENROUTER_API_KEY: "YOUR_OPENROUTER_API_KEY" }
        timeout: 3600

OPENCODE CONFIG EXAMPLE (opencode.json / opencode.jsonc; add under mcp):
    "mcp": {
      "servers": {
        "openrouter": {
          "type": "local",
          "command": ["python", "D:/tools/openrouter.py", "--mcp"],
          "environment": { "OPENROUTER_API_KEY": "{env:OPENROUTER_API_KEY}" }
        }
      }
    }

MCP tools:
- openrouter_chat: send a chat-completion request to OpenRouter.
- openrouter_list_models: list the model/pricing snapshot from opencode.json.
- openrouter_model_info: inspect one configured model and its routing settings.
- openrouter_live_models: query the current public OpenRouter /models catalog.

Notes:
- Model aliases from opencode.json are preferred because multiple aliases may
  point to the same model slug but use different inference providers/quantizations.
- For matching aliases, the script forwards the configured `body` defaults
  (for example provider.only / allow_fallbacks and reasoning.enabled).
- `stream=true` in MCP accumulates the upstream stream and returns the completed
  text when the tool call finishes. CLI --stream prints tokens as they arrive.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable

import httpx
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).with_name(".env"))
except ImportError:
    pass

APP_NAME = "openrouter-llm"
DEFAULT_TIMEOUT = float(os.getenv("OPENROUTER_TIMEOUT", "180"))
MAX_MODEL_RESULTS = 100

# This is a compact fallback snapshot extracted from providers.openrouter in
# the opencode.json supplied by the user. Runtime opencode.json takes priority.
EMBEDDED_CONFIG: dict[str, Any] = json.loads(r"""{"name":"OpenRouter","settings":{"baseURL":"https://openrouter.ai/api/v1"},"models":{"gpt-oss-20b-darkbloom-fp4":{"name":"OpenAI GPT-OSS 20B | Darkbloom FP4 | OUTPUT $0.0765/1M","modelID":"openai/gpt-oss-20b","limit":{"context":131072,"output":32768},"capabilities":{"tools":true,"input":["text"],"output":["text"]},"cost":{"input":0.0153,"output":0.0765},"body":{"provider":{"only":["darkbloom/fp4"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"ling-3-0-flash-antdigital-fp8":{"name":"Ling 3.0 Flash | TEXT ONLY | Ant Digital FP8 | OUTPUT $0.063/1M","modelID":"inclusionai/ling-3.0-flash","limit":{"context":262144,"output":32768},"capabilities":{"tools":true,"input":["text"],"output":["text"]},"cost":{"input":0.021,"output":0.063},"body":{"provider":{"only":["antdigital/fp8"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"qwen-3-7-flash":{"name":"Qwen 3.7 Flash | Alibaba | OUTPUT $0.13/1M (tiered)","modelID":"qwen/qwen3.7-flash","limit":{"context":1000000,"output":65536},"capabilities":{"tools":true,"input":["text","image","video"],"output":["text"]},"cost":{"input":0.03,"output":0.13},"body":{"reasoning":{"enabled":true},"provider":{"only":["alibaba"],"allow_fallbacks":false}}},"tencent-hy4-flash":{"name":"Tencent Hy4 Flash | Tencent Cloud FP8 | OUTPUT $0.1405/1M","modelID":"tencent/hy4-flash","limit":{"context":1048576,"output":65536},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]},"cost":{"input":0.035,"output":0.1405},"body":{"reasoning":{"enabled":true},"provider":{"only":["tencent/fp8"],"allow_fallbacks":false}}},"ling-3-0-tiny":{"name":"Ling 3.0 Tiny | Ant Digital FP8 | OUTPUT $0.045/1M","modelID":"inclusionai/ling-3.0-tiny","limit":{"context":262144,"output":250000},"capabilities":{"tools":true,"input":["text"],"output":["text"]},"cost":{"input":0.015,"output":0.045},"body":{"reasoning":{"enabled":true},"provider":{"only":["antdigital/fp8"],"allow_fallbacks":false}}},"llama-3-1-8b-instruct":{"name":"Llama 3.1 8B Instruct | DeepInfra FP8 | OUTPUT $0.04/1M","modelID":"meta-llama/llama-3.1-8b-instruct","limit":{"context":131072,"output":16384},"capabilities":{"tools":true,"input":["text"],"output":["text"]},"cost":{"input":0.02,"output":0.04},"body":{"provider":{"only":["deepinfra/fp8"],"allow_fallbacks":false}}},"glm-5-3-flash":{"name":"GLM 5.3 Flash | Relace FP4 | OUTPUT $0.0815/1M","modelID":"z-ai/glm-5.3-flash","limit":{"context":1048576,"output":131072},"capabilities":{"tools":true,"input":["text","image","video"],"output":["text"]},"cost":{"input":0.0356,"output":0.0815},"body":{"provider":{"only":["relace/fp4"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"muse-spark-1-3-contributor":{"name":"Muse Spark 1.3 Contributor | Meta | OUTPUT $0.20/1M","modelID":"meta/muse-spark-1.3-contributor","limit":{"context":1048576,"output":131072},"capabilities":{"tools":true,"input":["text","image","video"],"output":["text"]},"cost":{"input":0.1,"output":0.2},"body":{"reasoning":{"enabled":true},"provider":{"only":["meta"],"allow_fallbacks":false}}},"mimo-v2-6-flash":{"name":"MiMo V2.6 Flash | Darkbloom FP4 | OUTPUT $0.28/1M","modelID":"xiaomi/mimo-v2.6-flash","limit":{"context":65536,"output":58982},"capabilities":{"tools":true,"input":["text","image","video","audio"],"output":["text"]},"cost":{"input":0.1,"output":0.28},"body":{"reasoning":{"enabled":true},"provider":{"only":["darkbloom/fp4"],"allow_fallbacks":false}}},"qwen3-5-9b-deepinfra-flex":{"name":"Qwen 3.5 9B | DeepInfra Flex | OUTPUT $0.12/1M","modelID":"qwen/qwen3.5-9b","limit":{"context":262144,"output":65536},"capabilities":{"tools":true,"input":["text","image","video"],"output":["text"]},"cost":{"input":0.08,"output":0.12},"body":{"provider":{"only":["deepinfra/flex"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"deepseek-v4-flash-0731-relace-fp4":{"name":"DeepSeek V4 Flash 0731 | Relace FP4 | OUTPUT $0.14/1M","modelID":"deepseek/deepseek-v4-flash-0731","limit":{"context":1048576,"output":131072},"capabilities":{"tools":true,"input":["text"],"output":["text"]},"cost":{"input":0.07,"output":0.14},"body":{"provider":{"only":["relace/fp4"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"ling-3-0-flash-deepinfra-fp4":{"name":"Ling 3.0 Flash | TEXT ONLY | DeepInfra FP4 | OUTPUT $0.18/1M","modelID":"inclusionai/ling-3.0-flash","limit":{"context":131072,"output":32768},"capabilities":{"tools":true,"input":["text"],"output":["text"]},"cost":{"input":0.06,"output":0.18},"body":{"provider":{"only":["deepinfra/fp4"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"ling-3-0-flash-vl-deepinfra-fp4":{"name":"Ling 3.0 Flash VL | VISION | DeepInfra FP4 | OUTPUT $0.18/1M","modelID":"inclusionai/ling-3.0-flash-vl","limit":{"context":131072,"output":32768},"capabilities":{"tools":true,"input":["text","image","video"],"output":["text"]},"cost":{"input":0.06,"output":0.18},"body":{"provider":{"only":["deepinfra/fp4"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"glm-5-3-flash-pareto-nvfp4":{"name":"GLM 5.3 Flash | Pareto Inference NVFP4 | OUTPUT $0.125/1M","modelID":"z-ai/glm-5.3-flash","limit":{"context":1048576,"output":131072},"capabilities":{"tools":true,"input":["text","image","video"],"output":["text"]},"cost":{"input":0.0375,"output":0.125},"body":{"provider":{"only":["pareto-inference"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"qwen-3-5-9b-primeintellect-bf16":{"name":"Qwen3.5 9B | Prime Intellect BF16 | OUTPUT $0.108/1M","modelID":"qwen/qwen3.5-9b","limit":{"context":262144,"output":40960},"capabilities":{"tools":true,"input":["text","image","video"],"output":["text"]},"cost":{"input":0.074,"output":0.108},"body":{"provider":{"only":["primeintellect/bf16"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"qwen-3-5-9b-darkbloom-fp4":{"name":"Qwen3.5 9B | Darkbloom FP4 | OUTPUT $0.11172/1M","modelID":"qwen/qwen3.5-9b","limit":{"context":262144,"output":65536},"capabilities":{"tools":true,"input":["text","image","video"],"output":["text"]},"cost":{"input":0.07644,"output":0.11172},"body":{"provider":{"only":["darkbloom/fp4"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"qwen-3-7-flash-alibaba":{"name":"Qwen 3.7 Flash | Alibaba | OUTPUT $0.13/1M BASE (TIERED)","modelID":"qwen/qwen3.7-flash","limit":{"context":1000000,"output":65536},"capabilities":{"tools":true,"input":["text","image","video"],"output":["text"]},"cost":{"input":0.03,"output":0.13},"body":{"provider":{"only":["alibaba"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"mimo-v2-6-flash-cohere-fp8":{"name":"MiMo V2.6 Flash | Cohere FP8 | OUTPUT $0.28/1M","modelID":"xiaomi/mimo-v2.6-flash","limit":{"context":1048576,"output":131072},"capabilities":{"tools":true,"input":["text","image","video","audio"],"output":["text"]},"cost":{"input":0.14,"output":0.28},"body":{"provider":{"only":["cohere/fp8"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"tencent-hy4-flash-tencent-fp8":{"name":"Tencent Hy4 Flash | Tencent Cloud FP8 | OUTPUT $0.1405/1M","modelID":"tencent/hy4-flash","limit":{"context":1048576,"output":65536},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]},"cost":{"input":0.035,"output":0.1405},"body":{"provider":{"only":["tencent/fp8"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"tencent-hy4-flash-pearl-research-fp8":{"name":"Tencent Hy4 Flash | Pearl Research FP8 | OUTPUT $0.20/1M","modelID":"tencent/hy4-flash","limit":{"context":1048576,"output":943718},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]},"cost":{"input":0.05,"output":0.2},"body":{"provider":{"only":["pearl-research/fp8"],"allow_fallbacks":false},"reasoning":{"enabled":true}}},"gpt-6-2-astra":{"name":"OpenAI GPT-6.2 Astra | OUTPUT $40/1M","modelID":"openai/gpt-6.2-astra","limit":{"context":1050000,"output":128000},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]},"cost":{"input":8.0,"output":40.0},"body":{"reasoning":{"enabled":true}}},"gpt-6-2-sol":{"name":"OpenAI GPT-6.2 Sol | OUTPUT $10/1M","modelID":"openai/gpt-6.2-sol","limit":{"context":1050000,"output":128000},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]},"cost":{"input":2.0,"output":10.0},"body":{"reasoning":{"enabled":true}}},"claude-fable-5-2":{"name":"Claude Fable 5.2 | OUTPUT $40/1M","modelID":"anthropic/claude-fable-5.2","limit":{"context":1000000,"output":128000},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]},"cost":{"input":8.0,"output":40.0},"body":{"reasoning":{"enabled":true}}},"claude-opus-5-5":{"name":"Claude Opus 5.5 | OUTPUT $20/1M","modelID":"anthropic/claude-opus-5.5","limit":{"context":1000000,"output":128000},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]},"cost":{"input":4.0,"output":20.0},"body":{"reasoning":{"enabled":true}}},"claude-sonnet-5-5":{"name":"Claude Sonnet 5.5 | OUTPUT $10/1M","modelID":"anthropic/claude-sonnet-5.5","limit":{"context":1000000,"output":128000},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]},"cost":{"input":2.0,"output":10.0},"body":{"reasoning":{"enabled":true}}},"claude-haiku-5-5":{"name":"Claude Haiku 5.5 | OUTPUT $0.50/1M BASE","modelID":"anthropic/claude-haiku-5.5","limit":{"context":1000000,"output":128000},"capabilities":{"tools":true,"input":["text","image"],"output":["text"]},"cost":{"input":0.1,"output":0.5},"body":{"reasoning":{"enabled":true}}},"gemini-4-hydrogen":{"name":"Google Gemini 4 Hydrogen | OUTPUT $7.5/1M","modelID":"google/gemini-4-hydrogen","limit":{"context":1048576,"output":943718},"capabilities":{"tools":true,"input":["text","image","audio","video"],"output":["text"],"reasoning":{"supported":true,"effort":["xhigh","high","medium","low"]}},"cost":{"input":1.5,"output":7.5},"body":{"reasoning":{"enabled":true}}},"gemini-4-argon":{"name":"Google Gemini 4 Argon | OUTPUT $10/1M","modelID":"google/gemini-4-argon","limit":{"context":1048576,"output":943718},"capabilities":{"tools":true,"input":["text","image","audio","video"],"output":["text"],"reasoning":{"supported":true,"effort":["high","medium","low"]}},"cost":{"input":2.0,"output":10.0},"body":{"reasoning":{"enabled":true}}},"gemini-4-carbon":{"name":"Google Gemini 4 Carbon | OUTPUT $10/1M","modelID":"google/gemini-4-carbon","limit":{"context":1048576,"output":943718},"capabilities":{"tools":true,"input":["text","image","audio","video"],"output":["text"],"reasoning":{"supported":true,"effort":["high","medium","low"]}},"cost":{"input":2.0,"output":10.0},"body":{"reasoning":{"enabled":true}}},"gemini-4-neon":{"name":"Google Gemini 4 Neon | OUTPUT $15/1M","modelID":"google/gemini-4-neon","limit":{"context":1048576,"output":943718},"capabilities":{"tools":true,"input":["text","image","audio","video"],"output":["text"],"reasoning":{"supported":true,"effort":["xhigh","high","medium","low"]}},"cost":{"input":3.0,"output":15.0},"body":{"reasoning":{"enabled":true}}},"gemini-pro-latest":{"name":"Google Gemini Pro Latest (alias) | OUTPUT $10/1M","modelID":"~google/gemini-pro-latest","limit":{"context":1048576,"output":943718},"capabilities":{"tools":true,"input":["text","image","audio","video"],"output":["text"],"reasoning":{"supported":true,"effort":["high","medium","low"]}},"cost":{"input":2.0,"output":10.0},"body":{"reasoning":{"enabled":true}}},"gemini-flash-latest":{"name":"Google Gemini Flash Latest (alias) | OUTPUT $7.5/1M","modelID":"~google/gemini-flash-latest","limit":{"context":1048576,"output":943718},"capabilities":{"tools":true,"input":["text","image","audio","video"],"output":["text"],"reasoning":{"supported":true,"effort":["xhigh","high","medium","low"]}},"cost":{"input":1.5,"output":7.5},"body":{"reasoning":{"enabled":true}}},"grok-4-7":{"name":"xAI Grok 4.7 | OUTPUT $6/1M BASE (>$200K prompt: $12/1M)","modelID":"x-ai/grok-4.7","limit":{"context":500000,"output":450000},"capabilities":{"tools":true,"input":["text","image"],"output":["text"],"reasoning":{"supported":true,"effort":["xhigh","high","medium","low"]}},"cost":{"input":2.0,"output":6.0},"body":{"reasoning":{"enabled":true}}},"grok-latest":{"name":"xAI Grok Latest (alias) | OUTPUT $6/1M BASE (>$200K prompt: $12/1M)","modelID":"~x-ai/grok-latest","limit":{"context":500000,"output":450000},"capabilities":{"tools":true,"input":["text","image"],"output":["text"],"reasoning":{"supported":true,"effort":["xhigh","high","medium","low"]}},"cost":{"input":2.0,"output":6.0},"body":{"reasoning":{"enabled":true}}}},"default_model":"openrouter/glm-5-3-flash"}""")
CONFIG_PATH: str | None = None
_CONFIG_CACHE: dict[str, Any] | None = None

def safe_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value).strip()


def load_config(force: bool = False) -> dict[str, Any]:
    """Load OpenRouter models/base URL from opencode.json or embedded snapshot."""
    global _CONFIG_CACHE
    if _CONFIG_CACHE is not None and not force:
        return _CONFIG_CACHE

    configured_path = CONFIG_PATH or os.getenv("OPENCODE_CONFIG", "")
    candidates: list[Path] = []
    if configured_path:
        candidates.append(Path(configured_path).expanduser())
    else:
        candidates.append(Path(__file__).with_name("opencode.json"))

    for path in candidates:
        if path.is_file():
            try:
                root = json.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError) as exc:
                raise RuntimeError(f"Gagal membaca konfigurasi OpenCode {path}: {exc}") from exc
            providers = root.get("providers", {}) if isinstance(root, dict) else {}
            selected = providers.get("openrouter") if isinstance(providers, dict) else None
            if not isinstance(selected, dict) or not isinstance(selected.get("models"), dict):
                raise RuntimeError(
                    f"Provider 'openrouter' atau daftar models tidak ditemukan di {path}."
                )
            settings = selected.get("settings") or {}
            _CONFIG_CACHE = {
                "name": selected.get("name", "OpenRouter"),
                "base_url": (settings.get("baseURL") or "https://openrouter.ai/api/v1").rstrip("/"),
                "models": selected["models"],
                "default_model": root.get("model", EMBEDDED_CONFIG.get("default_model", "openrouter/glm-5-3-flash")),
                "source": str(path),
            }
            return _CONFIG_CACHE

    _CONFIG_CACHE = {
        "name": EMBEDDED_CONFIG.get("name", "OpenRouter"),
        "base_url": (EMBEDDED_CONFIG.get("settings", {}).get("baseURL") or "https://openrouter.ai/api/v1").rstrip("/"),
        "models": EMBEDDED_CONFIG.get("models", {}),
        "default_model": EMBEDDED_CONFIG.get("default_model", "openrouter/glm-5-3-flash"),
        "source": "embedded snapshot from supplied opencode.json",
    }
    return _CONFIG_CACHE


def api_key() -> str:
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "OPENROUTER_API_KEY belum diatur. Isi environment variable atau .env; "
            "jangan tulis API key langsung di source code."
        )
    return key


def default_model() -> str:
    value = str(load_config().get("default_model") or "openrouter/glm-5-3-flash")
    return value.removeprefix("openrouter/")


def resolve_model(model: str | None) -> tuple[str, dict[str, Any] | None, str]:
    """Return (API model ID, configured model entry or None, display alias)."""
    cfg = load_config()
    models: dict[str, Any] = cfg["models"]
    requested = (model or default_model()).strip()
    if requested.startswith("openrouter/"):
        requested = requested[len("openrouter/"):]

    if requested in models:
        entry = models[requested]
        model_id = str(entry.get("modelID") or requested)
        return model_id, entry, requested

    matches = [
        (alias, entry) for alias, entry in models.items()
        if str(entry.get("modelID", "")) == requested
    ]
    if len(matches) == 1:
        alias, entry = matches[0]
        return str(entry.get("modelID") or requested), entry, alias
    if len(matches) > 1:
        aliases = ", ".join(alias for alias, _ in matches)
        raise ValueError(
            f"Model ID '{requested}' memiliki beberapa varian routing di opencode.json. "
            f"Pilih alias OpenCode yang spesifik: {aliases}"
        )

    # Allow any valid OpenRouter model slug, including models not yet present
    # in the supplied config. No local price/routing metadata is assumed.
    return requested, None, requested


def model_summary(alias: str, item: dict[str, Any]) -> str:
    cost = item.get("cost") or {}
    limit = item.get("limit") or {}
    caps = item.get("capabilities") or {}
    modalities = ",".join(caps.get("input") or ["text"])
    input_price = cost.get("input")
    output_price = cost.get("output")
    price = (
        f"input ${input_price}/1M · output ${output_price}/1M"
        if input_price is not None and output_price is not None else "harga tidak ada di snapshot"
    )
    return (
        f"- `{alias}` — {item.get('name', alias)}\n"
        f"  API ID: `{item.get('modelID', alias)}` | {price}\n"
        f"  Context: {limit.get('context', '?')} | max output: {limit.get('output', '?')} | input: {modalities}"
    )


def list_models(query: str = "", max_results: int = 50) -> str:
    cfg = load_config()
    needle = query.strip().lower()
    rows = []
    for alias, item in cfg["models"].items():
        haystack = " ".join([
            alias,
            str(item.get("name", "")),
            str(item.get("modelID", "")),
        ]).lower()
        if needle and needle not in haystack:
            continue
        rows.append((alias, item))
    rows = rows[:max(1, min(MAX_MODEL_RESULTS, int(max_results)))]
    if not rows:
        return f"Tidak ada model OpenRouter dalam snapshot yang cocok dengan query: {query!r}."
    header = [
        f"OpenRouter model snapshot: {len(rows)} ditampilkan (sumber: {cfg['source']})",
        "Harga adalah USD per 1 juta token, mengikuti opencode.json; bukan harga live.",
    ]
    return "\n\n".join(header + [model_summary(alias, item) for alias, item in rows])


def get_model_info(model: str) -> str:
    model_id, item, alias = resolve_model(model)
    if item is None:
        return (
            f"Model `{model_id}` tidak ada di snapshot opencode.json. Model slug tetap dapat "
            "dipakai pada openrouter_chat, tetapi harga/routing lokal tidak diketahui. "
            "Periksa https://openrouter.ai/models."
        )
    details = {
        "alias": alias,
        "model_id": model_id,
        "name": item.get("name"),
        "limit": item.get("limit", {}),
        "capabilities": item.get("capabilities", {}),
        "cost_usd_per_1m_tokens_from_opencode_json": item.get("cost", {}),
        "request_defaults": item.get("body", {}),
        "note": "Harga adalah snapshot konfigurasi, bukan billing live.",
    }
    return json.dumps(details, ensure_ascii=False, indent=2)


def message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                if isinstance(part.get("text"), str):
                    parts.append(part["text"])
                elif part.get("type") == "text" and isinstance(part.get("content"), str):
                    parts.append(part["content"])
        return "".join(parts)
    return safe_text(content)


def build_messages(prompt: str, system_prompt: str, messages_json: str) -> list[dict[str, Any]]:
    if messages_json.strip():
        if prompt.strip() or system_prompt.strip():
            raise ValueError("Pakai messages_json ATAU prompt/system_prompt, jangan keduanya sekaligus.")
        try:
            messages = json.loads(messages_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"messages_json bukan JSON valid: {exc}") from exc
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages_json harus berupa array non-empty berisi object message.")
        if not all(isinstance(m, dict) and m.get("role") for m in messages):
            raise ValueError("Setiap message dalam messages_json harus object dan memiliki role.")
        return messages
    if not prompt.strip():
        raise ValueError("prompt wajib diisi jika messages_json tidak digunakan.")
    messages: list[dict[str, Any]] = []
    if system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    return messages


def response_cost_info(data: dict[str, Any], item: dict[str, Any] | None) -> str:
    usage = data.get("usage") or {}
    details: list[str] = []
    if usage.get("prompt_tokens") is not None:
        details.append(f"input_tokens={usage['prompt_tokens']}")
    if usage.get("completion_tokens") is not None:
        details.append(f"output_tokens={usage['completion_tokens']}")
    actual_cost = usage.get("cost", data.get("cost"))
    if actual_cost is not None:
        details.append(f"reported_cost=${actual_cost}")
    elif item and usage.get("prompt_tokens") is not None and usage.get("completion_tokens") is not None:
        price = item.get("cost") or {}
        if price.get("input") is not None and price.get("output") is not None:
            estimate = (
                usage["prompt_tokens"] * float(price["input"])
                + usage["completion_tokens"] * float(price["output"])
            ) / 1_000_000
            details.append(f"rough_estimate=${estimate:.8f} (base rates from opencode.json; not billing data)")
    return "; ".join(details)


async def perform_chat(
    *,
    model: str,
    messages: list[dict[str, Any]],
    max_tokens: int,
    temperature: float | None,
    top_p: float | None,
    stream: bool,
    reasoning_effort: str,
    extra_body_json: str,
    on_token: Callable[[str], None] | None = None,
) -> str:
    cfg = load_config()
    key = api_key()
    model_id, item, alias = resolve_model(model)

    payload: dict[str, Any] = {"model": model_id, "messages": messages}
    if max_tokens > 0:
        payload["max_tokens"] = max_tokens
    if temperature is not None:
        payload["temperature"] = temperature
    if top_p is not None:
        payload["top_p"] = top_p
    if item:
        defaults = item.get("body") or {}
        # Preserve model-specific OpenCode routing and reasoning defaults.
        for key_name, value in defaults.items():
            if isinstance(value, dict) and isinstance(payload.get(key_name), dict):
                payload[key_name] = {**value, **payload[key_name]}
            else:
                payload[key_name] = value
    if reasoning_effort:
        if reasoning_effort not in {"minimal", "low", "medium", "high", "xhigh"}:
            raise ValueError("reasoning_effort harus minimal, low, medium, high, atau xhigh.")
        reasoning = payload.get("reasoning") or {}
        if not isinstance(reasoning, dict):
            reasoning = {}
        reasoning["effort"] = reasoning_effort
        payload["reasoning"] = reasoning
    if extra_body_json.strip():
        try:
            extra = json.loads(extra_body_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"extra_body_json bukan JSON valid: {exc}") from exc
        if not isinstance(extra, dict):
            raise ValueError("extra_body_json harus berupa JSON object.")
        payload.update(extra)
    payload["stream"] = bool(stream)

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    referer = os.getenv("OPENROUTER_HTTP_REFERER", "").strip()
    title = os.getenv("OPENROUTER_APP_TITLE", "OpenRouter MCP Server").strip()
    if referer:
        headers["HTTP-Referer"] = referer
    if title:
        headers["X-OpenRouter-Title"] = title

    url = f"{cfg['base_url']}/chat/completions"
    timeout = httpx.Timeout(DEFAULT_TIMEOUT, connect=30.0)
    result_data: dict[str, Any] = {}
    output_text = ""

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        if not stream:
            response = await client.post(url, headers=headers, json=payload)
            if response.is_error:
                raise RuntimeError(f"OpenRouter HTTP {response.status_code}: {response.text[:3000]}")
            try:
                result_data = response.json()
            except ValueError as exc:
                raise RuntimeError(f"OpenRouter mengembalikan respons bukan JSON: {response.text[:1000]}") from exc
            choices = result_data.get("choices") or []
            if not choices:
                raise RuntimeError(f"Respons OpenRouter tidak memiliki choices: {json.dumps(result_data)[:2000]}")
            message = (choices[0].get("message") or {})
            output_text = message_text(message.get("content"))
            if not output_text and message.get("tool_calls"):
                output_text = "Model mengembalikan tool_calls (belum dieksekusi oleh server ini):\n" + json.dumps(message["tool_calls"], ensure_ascii=False, indent=2)
        else:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                if response.is_error:
                    body = (await response.aread()).decode("utf-8", "replace")
                    raise RuntimeError(f"OpenRouter HTTP {response.status_code}: {body[:3000]}")
                chunks: list[str] = []
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if raw == "[DONE]":
                        break
                    try:
                        event = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    if event.get("usage"):
                        result_data["usage"] = event["usage"]
                    if event.get("model"):
                        result_data["model"] = event["model"]
                    choices = event.get("choices") or []
                    if choices:
                        delta = (choices[0].get("delta") or {})
                        token = message_text(delta.get("content"))
                        if token:
                            chunks.append(token)
                            if on_token:
                                on_token(token)
                        if choices[0].get("finish_reason"):
                            result_data["finish_reason"] = choices[0]["finish_reason"]
                output_text = "".join(chunks)

    actual_model = result_data.get("model", model_id)
    usage_info = response_cost_info(result_data, item)
    header = f"Model: {actual_model} (alias: {alias})"
    if usage_info:
        header += f"\nUsage: {usage_info}"
    if result_data.get("finish_reason"):
        header += f"\nFinish reason: {result_data['finish_reason']}"
    if not output_text:
        output_text = "(Model tidak mengembalikan teks; periksa dukungan modality atau response.)"
    return f"{header}\n\n{output_text}"


async def openrouter_chat(
    model: str = "",
    prompt: str = "",
    system_prompt: str = "",
    messages_json: str = "",
    max_tokens: int = 4096,
    temperature: float | None = None,
    top_p: float | None = None,
    stream: bool = False,
    reasoning_effort: str = "",
    extra_body_json: str = "",
) -> str:
    """Call OpenRouter Chat Completions. Supply prompt OR messages_json."""
    messages = build_messages(prompt, system_prompt, messages_json)
    return await perform_chat(
        model=model or default_model(), messages=messages,
        max_tokens=max_tokens, temperature=temperature, top_p=top_p,
        stream=stream, reasoning_effort=reasoning_effort,
        extra_body_json=extra_body_json,
    )


def openrouter_list_models(query: str = "", max_results: int = 50) -> str:
    return list_models(query, max_results)


def openrouter_model_info(model: str) -> str:
    return get_model_info(model)


async def openrouter_live_models(query: str = "", max_results: int = 20, sort: str = "") -> str:
    cfg = load_config()
    params: dict[str, Any] = {}
    if query.strip():
        params["q"] = query.strip()
    if sort.strip():
        allowed = {
            "pricing-low-to-high", "pricing-high-to-low", "context-high-to-low",
            "throughput-high-to-low", "latency-low-to-high", "most-popular",
            "top-weekly", "newest",
        }
        if sort not in allowed:
            raise ValueError("sort tidak valid; pilih: " + ", ".join(sorted(allowed)))
        params["sort"] = sort
    headers = {"Authorization": f"Bearer {api_key()}"}
    async with httpx.AsyncClient(timeout=45.0) as client:
        response = await client.get(f"{cfg['base_url']}/models", params=params, headers=headers)
        if response.is_error:
            raise RuntimeError(f"OpenRouter models HTTP {response.status_code}: {response.text[:2000]}")
        data = response.json()
    rows = data.get("data") or []
    output = [f"OpenRouter live models: {len(rows)} result(s)"]
    for row in rows[:max(1, min(100, int(max_results)))]:
        price = row.get("pricing") or {}
        def per_million(key: str) -> str:
            try:
                return f"${float(price[key]) * 1_000_000:.6g}/1M"
            except (KeyError, TypeError, ValueError):
                return "n/a"
        modalities = (row.get("architecture") or {}).get("input_modalities") or []
        output.append(
            f"- `{row.get('id', '?')}` — {row.get('name', 'Unnamed')} | "
            f"input {per_million('prompt')} · output {per_million('completion')} | "
            f"context {row.get('context_length', '?')} | input {','.join(modalities)}"
        )
    return "\n".join(output)


async def run_cli_chat(args: argparse.Namespace) -> int:
    messages = build_messages(args.prompt or "", args.system or "", args.messages_json or "")
    def emit(token: str) -> None:
        print(token, end="", flush=True)
    response = await perform_chat(
        model=args.model or default_model(), messages=messages,
        max_tokens=args.max_tokens, temperature=args.temperature, top_p=args.top_p,
        stream=args.stream, reasoning_effort=args.reasoning_effort or "",
        extra_body_json=args.extra_body_json or "",
        on_token=emit if args.stream else None,
    )
    if args.stream:
        print("\n")
        # Avoid printing the streamed answer twice; print header/usage only.
        first, _, _ = response.partition("\n\n")
        print(first)
    else:
        print(response)
    return 0


def run_mcp_server() -> None:
    """Start MCP STDIO server; the MCP SDK is only required in this mode."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise SystemExit(
            "MCP SDK belum terpasang. Instal dengan:\n"
            '  python -m pip install "mcp>=1.30,<2" "httpx>=0.27,<1"\n'
            "Gunakan Python 3.10 atau lebih baru."
        ) from exc

    server = FastMCP(APP_NAME)

    @server.tool(name="openrouter_chat")
    async def openrouter_chat_tool(
        model: str = "",
        prompt: str = "",
        system_prompt: str = "",
        messages_json: str = "",
        max_tokens: int = 4096,
        temperature: float | None = None,
        top_p: float | None = None,
        stream: bool = False,
        reasoning_effort: str = "",
        extra_body_json: str = "",
    ) -> str:
        """Kirim prompt/conversation ke OpenRouter. Gunakan prompt atau messages_json; tidak keduanya."""
        try:
            return await openrouter_chat(
                model=model, prompt=prompt, system_prompt=system_prompt,
                messages_json=messages_json, max_tokens=max_tokens,
                temperature=temperature, top_p=top_p, stream=stream,
                reasoning_effort=reasoning_effort, extra_body_json=extra_body_json,
            )
        except Exception as exc:
            return f"ERROR OpenRouter chat: {exc}"

    @server.tool(name="openrouter_list_models")
    def openrouter_list_models_tool(query: str = "", max_results: int = 50) -> str:
        """Daftar model OpenRouter berdasarkan snapshot provider OpenRouter di opencode.json, beserta harga."""
        try:
            return openrouter_list_models(query, max_results)
        except Exception as exc:
            return f"ERROR OpenRouter model list: {exc}"

    @server.tool(name="openrouter_model_info")
    def openrouter_model_info_tool(model: str) -> str:
        """Detail alias/model: ID API, harga, context, modalities, dan provider routing."""
        try:
            return openrouter_model_info(model)
        except Exception as exc:
            return f"ERROR OpenRouter model info: {exc}"

    @server.tool(name="openrouter_live_models")
    async def openrouter_live_models_tool(query: str = "", max_results: int = 20, sort: str = "") -> str:
        """Cari katalog /models live OpenRouter; harga berasal dari API OpenRouter saat ini."""
        try:
            return await openrouter_live_models(query, max_results, sort)
        except Exception as exc:
            return f"ERROR OpenRouter live models: {exc}"

    server.run(transport="stdio")


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="OpenRouter LLM CLI + MCP STDIO server (catalog from opencode.json).",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument("--mcp", action="store_true", help="jalankan MCP server menggunakan STDIO")
    parser.add_argument("--config", help="path opencode.json; default: satu folder dengan script")
    parser.add_argument("--pricing", action="store_true", help="tampilkan semua model dan harga snapshot")
    parser.add_argument("--list-models", action="store_true", help="tampilkan model dari opencode.json")
    parser.add_argument("--live-models", action="store_true", help="ambil katalog model live dari OpenRouter API")
    parser.add_argument("--query", default="", help="filter model berdasarkan nama atau model ID")
    parser.add_argument("--sort", default="", help="sort live models: pricing-low-to-high, context-high-to-low, most-popular, newest, dll.")
    parser.add_argument("--max-results", type=int, default=50)
    parser.add_argument("--model", default="", help="alias opencode.json atau OpenRouter model slug")
    parser.add_argument("--prompt", help="prompt user untuk chat")
    parser.add_argument("--system", default="", help="system prompt opsional")
    parser.add_argument("--messages-json", default="", help="array JSON messages untuk conversation/multimodal")
    parser.add_argument("--max-tokens", type=int, default=4096, help="batas output token; 0 menghilangkan parameter")
    parser.add_argument("--temperature", type=float, default=None, help="temperatur; kosong berarti gunakan default model")
    parser.add_argument("--top-p", type=float, default=None, help="top_p; kosong berarti gunakan default model")
    parser.add_argument("--stream", action="store_true", help="stream token ke terminal")
    parser.add_argument("--reasoning-effort", choices=["minimal", "low", "medium", "high", "xhigh"])
    parser.add_argument("--extra-body-json", default="", help="JSON object untuk parameter tambahan OpenRouter")
    return parser


def main() -> int:
    global CONFIG_PATH
    parser = make_parser()
    args = parser.parse_args()
    if args.config:
        CONFIG_PATH = args.config
    try:
        if args.mcp:
            run_mcp_server()
            return 0
        if args.pricing or args.list_models:
            print(list_models(args.query, args.max_results if not args.pricing else MAX_MODEL_RESULTS))
            return 0
        if args.live_models:
            print(asyncio.run(_run_live_models(args)))
            return 0
        if args.prompt is not None or args.messages_json:
            return asyncio.run(run_cli_chat(args))
        parser.print_help()
        return 0
    except (RuntimeError, ValueError, OSError, httpx.RequestError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


async def _run_live_models(args: argparse.Namespace) -> str:
    return await openrouter_live_models(args.query, args.max_results, args.sort)


if __name__ == "__main__":
    raise SystemExit(main())
