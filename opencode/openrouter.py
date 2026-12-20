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
- Chat API: https://openrouter.ai/api/v1/chat/completions
- Text-to-speech API: POST https://openrouter.ai/api/v1/audio/speech
- TTS voice metadata: GET https://openrouter.ai/api/v1/audio/speech/models/{author}/{slug}
- Live provider discovery: GET /api/v1/models/{author}/{slug}/endpoints.
  This endpoint requires an authorized Bearer key; OpenRouter documents HTTP 403
  with "Only management keys can perform this operation" when the key lacks access.
  If provider discovery returns 403, check the key type/permissions in OpenRouter.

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
    python openrouter.py --free-models          # bundled free-model inventory
    python openrouter.py --live-free-models     # current free chat models from API
    python openrouter.py --model nvidia/nemotron-3-ultra-550b-a55b:free --prompt "Explain MCP"
    python openrouter.py --model openrouter/free --prompt "Explain MCP"
    python openrouter.py --model glm-5-3-flash --prompt "Explain MCP"
    python openrouter.py --model glm-5-3-flash --prompt "Hello" --stream
    python openrouter.py --model openai/gpt-6.2-sol --prompt "Hello"
    python openrouter.py --live-models --query "glm"
    python openrouter.py --providers z-ai/glm-5.3-flash
    python openrouter.py --model glm-5-3-flash --provider auto-cheapest --prompt "Hello"
    python openrouter.py --model z-ai/glm-5.3-flash --provider auto-output-cheapest --prompt "Hello"
    python openrouter.py --model z-ai/glm-5.3-flash --provider relace/fp4 --prompt "Hello"
    # Analyze one local image (choose a vision-capable model):
    python openrouter.py --model nemotron-3-5-super-vl-free --image "D:/photos/item.jpg" --prompt "Describe this photo"
    # Analyze a folder sequentially and save results:
    python openrouter.py --model gemini-4-argon --folder "D:/photos" --recursive --prompt "Describe this photo" --analysis-output results.csv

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
- openrouter_list_providers: list live provider endpoints and per-provider pricing for one model.
- openrouter_list_free_models: show the bundled free-model snapshot and usage notes.
- openrouter_live_free_models: discover current $0 input/$0 output text models
  that expose the OpenAI-compatible Chat Completions endpoint.
- openrouter_list_indonesian_tts_models: list Indonesian-capable TTS models and price snapshot.
- openrouter_list_tts_voices: discover supported voices/formats for a TTS model.
- openrouter_text_to_speech: generate audio from text and save it on the MCP host.

FREE MODEL NOTES (OpenRouter snapshot checked 2026-12-03)
---------------------------------------------------------
- Chat-capable free variants are included below; each has $0/M input and $0/M output.
- `openrouter/free` is OpenRouter's dynamic free-model router; the selected model
  can change from request to request according to compatibility/availability.
- OpenRouter's Free Models collection also lists specialized free endpoints:
  decision/classification, constrained tool-call, embedding, and reranking models.
  They are recorded for reference, but are NOT ordinary text-chat models and
  should not be sent to `openrouter_chat` unless their model docs confirm the
  Chat Completions route and expected request schema.
- OpenRouter says `:free` variants are generally limited to 20 requests/minute and
  50 requests/day; the daily limit may rise to 1,000 after the account has bought
  $10 of credits. Failed attempts count toward the daily cap. Other $0-priced
  models may still require a funded account and have provider-specific limits.
- Free means $0 model-token pricing, not guaranteed capacity, uptime, privacy,
  unlimited usage, or permanent availability. Check each model's data-use notice.
- The static list is a dated snapshot. `--live-free-models` / MCP tool
  `openrouter_live_free_models` queries the public /models API for the latest
  zero-priced, text-output, chat-completions-compatible variants.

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
import base64
import json
import mimetypes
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

# ---------------------------------------------------------------------------
# Local image input for vision-capable chat models.
# Images are read only when --image/--folder or a corresponding MCP tool is
# explicitly called. Folder processing is sequential (one image per request)
# to avoid unexpectedly large payloads and context/cost spikes.
# ---------------------------------------------------------------------------
IMAGE_EXTENSIONS_DEFAULT = ".jpg,.jpeg,.png,.webp,.gif"
MAX_LOCAL_IMAGE_BYTES = 20 * 1024 * 1024  # 20 MiB per image; provider limits may be lower.
MAX_FOLDER_IMAGES_DEFAULT = 50           # Safety cap; increase explicitly when needed.
ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def parse_image_extensions(value: str = IMAGE_EXTENSIONS_DEFAULT) -> set[str]:
    extensions = set()
    for raw in (value or IMAGE_EXTENSIONS_DEFAULT).split(","):
        ext = raw.strip().lower()
        if not ext:
            continue
        extensions.add(ext if ext.startswith(".") else f".{ext}")
    if not extensions:
        raise ValueError("Daftar ekstensi gambar kosong.")
    return extensions


def collect_local_images(
    image_paths: list[str] | None = None,
    folder: str = "",
    recursive: bool = False,
    extensions: str = IMAGE_EXTENSIONS_DEFAULT,
    max_images: int = MAX_FOLDER_IMAGES_DEFAULT,
) -> list[Path]:
    """Validate explicit image paths and/or enumerate a folder deterministically."""
    allowed = parse_image_extensions(extensions)
    found: list[Path] = []
    for raw_path in image_paths or []:
        path = Path(raw_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"File gambar tidak ditemukan: {path}")
        if path.suffix.lower() not in allowed:
            raise ValueError(f"Ekstensi gambar tidak didukung: {path.name} (diizinkan: {', '.join(sorted(allowed))})")
        found.append(path.resolve())

    if folder:
        root = Path(folder).expanduser()
        if not root.exists() or not root.is_dir():
            raise NotADirectoryError(f"Folder gambar tidak ditemukan/bukan direktori: {root}")
        iterator = root.rglob("*") if recursive else root.glob("*")
        found.extend(p.resolve() for p in iterator if p.is_file() and p.suffix.lower() in allowed)

    # De-duplicate overlapping --image and --folder inputs, retaining sorted order.
    unique = {str(p): p for p in found}
    result = [unique[k] for k in sorted(unique, key=lambda x: x.lower())]
    if not result:
        raise ValueError("Tidak ada foto yang cocok. Ekstensi yang didukung: " + ", ".join(sorted(allowed)))
    if max_images < 1:
        raise ValueError("max_images minimal 1.")
    if len(result) > max_images:
        raise ValueError(
            f"Ditemukan {len(result)} gambar, melewati batas max_images={max_images}. "
            "Naikkan --max-images secara eksplisit atau bagi folder menjadi beberapa batch."
        )
    return result


def read_local_image(path: str | Path, max_bytes: int = MAX_LOCAL_IMAGE_BYTES) -> dict[str, str]:
    """Return a Base64 data URL and metadata for one local image."""
    import base64

    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise FileNotFoundError(f"File gambar tidak ditemukan: {file_path}")
    size = file_path.stat().st_size
    if size <= 0:
        raise ValueError(f"File gambar kosong: {file_path}")
    if size > max_bytes:
        raise ValueError(
            f"Gambar {file_path.name} berukuran {size / (1024 * 1024):.1f} MiB; "
            f"batas script {max_bytes / (1024 * 1024):.0f} MiB. Resize/kompresi gambar terlebih dahulu."
        )
    mime = mimetypes.guess_type(file_path.name)[0] or ""
    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in ALLOWED_IMAGE_MIME_TYPES:
        raise ValueError(f"Format gambar {mime or file_path.suffix} tidak didukung: {file_path}")
    encoded = base64.b64encode(file_path.read_bytes()).decode("ascii")
    return {
        "path": str(file_path.resolve()),
        "media_type": mime,
        "base64": encoded,
        "data_url": f"data:{mime};base64,{encoded}",
        "size_bytes": str(size),
    }


def save_image_analysis(results: list[dict[str, str]], output_path: str = "") -> str:
    """Save per-image results to JSON or CSV; return the exact saved path."""
    if not output_path:
        return ""
    import csv

    target = Path(output_path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    suffix = target.suffix.lower()
    if suffix == ".csv":
        with target.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["image", "model", "answer", "usage"])
            writer.writeheader()
            writer.writerows(results)
    else:
        if suffix not in {".json", ".jsn"}:
            raise ValueError("--analysis-output harus berakhiran .json atau .csv.")
        target.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(target.resolve())


def attach_local_image_to_messages(
    messages: list[dict[str, Any]],
    image_path: str | Path,
    protocol: str = "openai-chat",
    image_detail: str = "auto",
) -> list[dict[str, Any]]:
    """Append one image to the final user message using the selected vendor schema."""
    import copy

    result = copy.deepcopy(messages)
    image = read_local_image(image_path)
    user_index = next((i for i in range(len(result) - 1, -1, -1) if result[i].get("role") == "user"), None)
    if user_index is None:
        result.append({"role": "user", "content": "Please analyze this image."})
        user_index = len(result) - 1

    message = result[user_index]
    content = message.get("content", "")
    if isinstance(content, str):
        if protocol == "openai-responses":
            content = [{"type": "input_text", "text": content}] if content else []
        elif protocol == "anthropic":
            content = [{"type": "text", "text": content}] if content else []
        else:
            content = [{"type": "text", "text": content}] if content else []
    elif not isinstance(content, list):
        raise ValueError("Content pesan user harus string atau array content untuk input gambar.")

    if protocol == "openai-responses":
        content.append({"type": "input_image", "image_url": image["data_url"], "detail": image_detail})
    elif protocol == "anthropic":
        # Claude Messages uses base64 source blocks instead of OpenAI image_url.
        if int(image["size_bytes"]) > 5 * 1024 * 1024:
            raise ValueError("Untuk protokol Anthropic, batasi tiap gambar hingga 5 MiB; kompresi gambar terlebih dahulu.")
        content.append({
            "type": "image",
            "source": {"type": "base64", "media_type": image["media_type"], "data": image["base64"]},
        })
    elif protocol == "openai-chat":
        content.append({
            "type": "image_url",
            "image_url": {"url": image["data_url"], "detail": image_detail},
        })
    else:
        raise ValueError(f"Protocol tidak mendukung image input: {protocol}")
    message["content"] = content
    return result

# ---------------------------------------------------------------------------
# FREE MODEL CATALOG — snapshot of OpenRouter's Free Models collection
# and model pages checked on 2026-12-03. All entries below show $0/M input
# and $0/M output on OpenRouter at the time checked. Provider, context and
# availability may change; --live-free-models fetches the current API catalog.
#
# Chat-capable text-output models (usable with /chat/completions):
#   NVIDIA Nemotron 3 Ultra              nvidia/nemotron-3-ultra-550b-a55b:free
#   Baidu ERNIE 5.5 Flash Preview        baidu/ernie-5.5-flash-preview:free
#   NVIDIA Nemotron 3.5 Super VL         nvidia/nemotron-3.5-super-vl:free
#   NVIDIA Nemotron 3.5 Lightning        nvidia/nemotron-3.5-lightning:free
#   NVIDIA Nemotron 3 Nano Omni          nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free
#   Recursive Flint                      recursive/flint-v1.0:free
#   Liquid LFM3-1.7B                     liquid/lfm-3-1.7b:free
#   Google Gemma 4 26B A4B IT            google/gemma-4-26b-a4b-it:free
#   Google Gemma 4 31B Instruct          google/gemma-4-31b-it:free
# Dynamic router (not a fixed model): openrouter/free
#
# Other zero-priced entries shown in the same OpenRouter Free Models collection
# are kept separately because they are specialized endpoints, not normal text chat:
#   scaledown/toolcall:free                    constrained tool-call only
#   perplexity/pplx-decider-v1.3:free           decision/classification output
#   perplexity/pplx-decider-flash-v1.3:free     decision/classification output
#   respan/span-01-lite                        conversation behavior scoring
#   nvidia/nemotron-3.5-embed-1b:free           embeddings
#   nvidia/nemotron-3.5-rerank-8b:free          reranking
#   nvidia/nemotron-3.5-embed-8b:free           embeddings
# These specialized models need their respective API routes/schema, not this chat tool.
FREE_MODEL_SNAPSHOT_DATE = "2026-12-03"
FREE_CHAT_MODELS: list[dict[str, Any]] = [
    {
        "alias": "nemotron-3-ultra-free",
        "id": "nvidia/nemotron-3-ultra-550b-a55b:free",
        "name": "NVIDIA Nemotron 3 Ultra (free)",
        "provider": "NVIDIA",
        "context": 1_000_000,
        "input": ["text"],
        "tools": True,
        "note": "Long-horizon reasoning, planning and agent orchestration.",
    },
    {
        "alias": "ernie-5-5-flash-preview-free",
        "id": "baidu/ernie-5.5-flash-preview:free",
        "name": "ERNIE 5.5 Flash Preview (free)",
        "provider": "Baidu",
        "context": 1_020_000,
        "input": ["text"],
        "tools": True,
        "note": "Coding, agentic work, knowledge work and research.",
    },
    {
        "alias": "nemotron-3-5-super-vl-free",
        "id": "nvidia/nemotron-3.5-super-vl:free",
        "name": "NVIDIA Nemotron 3.5 Super VL (free)",
        "provider": "NVIDIA",
        "context": 1_000_000,
        "input": ["text", "image", "video"],
        "tools": True,
        "note": "Multimodal agent model; text, images, documents, GUI screenshots and video.",
    },
    {
        "alias": "nemotron-3-5-lightning-free",
        "id": "nvidia/nemotron-3.5-lightning:free",
        "name": "NVIDIA Nemotron 3.5 Lightning (free)",
        "provider": "NVIDIA",
        "context": 1_000_000,
        "input": ["text"],
        "tools": True,
        "note": "Lightweight, high-throughput agent workloads.",
    },
    {
        "alias": "nemotron-3-nano-omni-free",
        "id": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        "name": "NVIDIA Nemotron 3 Nano Omni (free)",
        "provider": "NVIDIA",
        "context": 262_144,
        "input": ["text", "image", "audio", "video"],
        "tools": True,
        "note": "Multimodal perception/context agent; extended thinking supported.",
    },
    {
        "alias": "flint-free",
        "id": "recursive/flint-v1.0:free",
        "name": "Recursive Flint (free)",
        "provider": "Recursive",
        "context": 262_144,
        "input": ["text"],
        "tools": True,
        "note": "Coding-agent tasks: inspect codebases, fix bugs and write tests.",
    },
    {
        "alias": "lfm3-1-7b-free",
        "id": "liquid/lfm-3-1.7b:free",
        "name": "Liquid LFM3-1.7B (free)",
        "provider": "Liquid AI",
        "context": 262_144,
        "input": ["text"],
        "tools": True,
        "note": "Compact text model with tool calling and structured outputs.",
    },
    {
        "alias": "gemma-4-26b-a4b-free",
        "id": "google/gemma-4-26b-a4b-it:free",
        "name": "Google Gemma 4 26B A4B IT (free)",
        "provider": "Google",
        "context": 262_144,
        "input": ["text", "image", "video"],
        "tools": True,
        "note": "Multimodal instruction model with function calling and reasoning.",
    },
    {
        "alias": "gemma-4-31b-free",
        "id": "google/gemma-4-31b-it:free",
        "name": "Google Gemma 4 31B Instruct (free)",
        "provider": "Google",
        "context": 262_144,
        "input": ["text", "image"],
        "tools": True,
        "note": "Dense multimodal instruction model; strong coding and document tasks.",
    },
]

# Specialized zero-price entries from OpenRouter's same Free Models collection.
# These are catalogued for discovery only; their API contracts are not ordinary chat.
FREE_SPECIALIZED_MODELS: list[dict[str, str]] = [
    {"id": "scaledown/toolcall:free", "name": "ScaleDown Toolcall (free)", "type": "Constrained tool-call output only; not a prose/chat model."},
    {"id": "perplexity/pplx-decider-v1.3:free", "name": "Perplexity Decider V1.3 (free)", "type": "Structured decision/classification API; not ordinary chat."},
    {"id": "perplexity/pplx-decider-flash-v1.3:free", "name": "Perplexity Decider Flash V1.3 (free)", "type": "Structured decision/classification API; not ordinary chat."},
    {"id": "respan/span-01-lite", "name": "Respan Span-01 Lite ($0 model pricing)", "type": "Conversation behavior scoring; separate contract."},
    {"id": "nvidia/nemotron-3.5-embed-1b:free", "name": "NVIDIA Nemotron 3.5 Embed 1B (free)", "type": "Embeddings API; does not generate chat text."},
    {"id": "nvidia/nemotron-3.5-rerank-8b:free", "name": "NVIDIA Nemotron 3.5 Rerank 8B (free)", "type": "Reranking API; does not generate chat text."},
    {"id": "nvidia/nemotron-3.5-embed-8b:free", "name": "NVIDIA Nemotron 3.5 Embed 8B (free)", "type": "Embeddings API; does not generate chat text."},
]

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

    # Preserve OpenRouter's special free-model router ID before stripping the
    # usual OpenCode provider prefix. The router dynamically selects a free model.
    if requested == "openrouter/free":
        free_router_item = {
            "name": "OpenRouter Free Models Router",
            "modelID": "openrouter/free",
            "limit": {},
            "capabilities": {"tools": True, "input": ["text", "image"], "output": ["text"]},
            "cost": {"input": 0.0, "output": 0.0},
            "body": {},
        }
        return "openrouter/free", free_router_item, "openrouter-free-router"

    if requested.startswith("openrouter/"):
        requested = requested[len("openrouter/"):]

    for free_item in FREE_CHAT_MODELS:
        if requested in {free_item["alias"], free_item["id"]}:
            normalized = {
                "name": free_item["name"],
                "modelID": free_item["id"],
                "limit": {"context": free_item.get("context", "?"), "output": "provider maximum"},
                "capabilities": {
                    "tools": bool(free_item.get("tools")),
                    "input": free_item.get("input", ["text"]),
                    "output": ["text"],
                },
                "cost": {"input": 0.0, "output": 0.0},
                "body": {},
            }
            return free_item["id"], normalized, free_item["alias"]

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
    provider: str = "config",
    on_token: Callable[[str], None] | None = None,
) -> str:
    cfg = load_config()
    key = api_key()
    model_id, item, alias = resolve_model(model)
    selected_endpoint: dict[str, Any] | None = None
    if provider and provider != "config":
        selected_endpoint = await choose_provider_endpoint(model_id, provider)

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
    if selected_endpoint:
        # Explicit provider selection overrides the provider.only entry from opencode.json.
        payload["provider"] = {"only": [_provider_endpoint_tag(selected_endpoint)], "allow_fallbacks": False}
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
    if selected_endpoint:
        p_in, p_out = _endpoint_prices(selected_endpoint)
        header += (f"\nProvider: {_provider_endpoint_tag(selected_endpoint)} "
                   f"({selected_endpoint.get('provider_name') or selected_endpoint.get('name') or '?'}) "
                   f"| live input ${p_in*1_000_000:.6g}/1M, output ${p_out*1_000_000:.6g}/1M")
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
    image_paths: list[str] | None = None,
    image_detail: str = "auto",
    provider: str = "config",
) -> str:
    """Call OpenRouter Chat Completions, optionally attaching local images."""
    messages = build_messages(prompt, system_prompt, messages_json)
    model_id, model_item, model_alias = resolve_model(model or default_model())
    if image_paths:
        capabilities = (model_item or {}).get("capabilities") or {}
        modalities = capabilities.get("input") or []
        if modalities and "image" not in modalities:
            raise ValueError(
                f"Model {model_alias} ({model_id}) tercatat text-only pada opencode.json. "
                "Pilih model dengan capabilities.input yang mencakup image."
            )
        for local_image in image_paths:
            messages = attach_local_image_to_messages(messages, local_image, "openai-chat", image_detail)
    return await perform_chat(
        model=model or default_model(), messages=messages,
        max_tokens=max_tokens, temperature=temperature, top_p=top_p,
        stream=stream, reasoning_effort=reasoning_effort,
        extra_body_json=extra_body_json, provider=provider,
    )


async def openrouter_analyze_local_images(
    *,
    model: str,
    prompt: str,
    image_paths: list[Path],
    system_prompt: str = "",
    base_messages: list[dict[str, Any]] | None = None,
    max_tokens: int = 2048,
    temperature: float | None = None,
    top_p: float | None = None,
    reasoning_effort: str = "",
    image_detail: str = "auto",
    output_path: str = "",
    verbose: bool = True,
) -> list[dict[str, str]]:
    """Analyze images sequentially through OpenRouter; optionally save JSON/CSV."""
    results: list[dict[str, str]] = []
    model_id, model_item, model_alias = resolve_model(model or default_model())
    capabilities = (model_item or {}).get("capabilities") or {}
    modalities = capabilities.get("input") or []
    if modalities and "image" not in modalities:
        raise ValueError(
            f"Model {model_alias} ({model_id}) tercatat text-only pada opencode.json. "
            "Pilih model dengan capabilities.input yang mencakup image."
        )
    for index, image_path in enumerate(image_paths, 1):
        if verbose:
            print(f"\n[{index}/{len(image_paths)}] Menganalisis: {image_path}", flush=True)
        if base_messages is not None:
            messages = attach_local_image_to_messages(base_messages, image_path, "openai-chat", image_detail)
            answer = await perform_chat(
                model=model, messages=messages, max_tokens=max_tokens,
                temperature=temperature, top_p=top_p, stream=False,
                reasoning_effort=reasoning_effort, extra_body_json="",
            )
        else:
            answer = await openrouter_chat(
                model=model, prompt=prompt, system_prompt=system_prompt,
                max_tokens=max_tokens, temperature=temperature, top_p=top_p,
                reasoning_effort=reasoning_effort, image_paths=[str(image_path)],
                image_detail=image_detail,
            )
        if verbose:
            print(answer)
        results.append({"image": str(image_path), "model": model, "answer": answer, "usage": ""})
    saved = save_image_analysis(results, output_path)
    if saved and verbose:
        print(f"\nHasil analisis disimpan: {saved}")
    return results


def openrouter_list_models(query: str = "", max_results: int = 50) -> str:
    return list_models(query, max_results)


def openrouter_model_info(model: str) -> str:
    return get_model_info(model)


def openrouter_list_free_models(query: str = "", include_specialized: bool = True) -> str:
    """List the dated free-model snapshot, distinguishing chat and special APIs."""
    needle = query.strip().lower()
    lines = [
        f"OpenRouter free-model snapshot checked {FREE_MODEL_SNAPSHOT_DATE}",
        "All listed token-generation chat models: $0/M input and $0/M output.",
        "Use --live-free-models for the current public catalog; availability can change.",
        "",
        "CHAT-COMPATIBLE (use with openrouter_chat):",
        "- `openrouter/free` — dynamic free-model router; selected model can vary per call | $0/M input · $0/M output",
    ]
    shown = 0
    for item in FREE_CHAT_MODELS:
        haystack = " ".join((item["alias"], item["id"], item["name"], item["provider"], item["note"])).lower()
        if needle and needle not in haystack:
            continue
        modalities = ",".join(item.get("input", ["text"]))
        lines.append(
            f"- `{item['alias']}` → `{item['id']}` — {item['name']} | "
            f"$0/M input · $0/M output | context {item['context']:,} | "
            f"provider {item['provider']} | input {modalities} | tools {item['tools']}\n  {item['note']}"
        )
        shown += 1
    if include_specialized:
        lines.extend(["", "SPECIALIZED FREE / $0-MODEL-PRICE ENDPOINTS (not standard chat):"])
        for item in FREE_SPECIALIZED_MODELS:
            haystack = " ".join(item.values()).lower()
            if needle and needle not in haystack:
                continue
            lines.append(f"- `{item['id']}` — {item['name']} | $0 model pricing | {item['type']}")
    if needle and not shown and not any(needle in " ".join(x.values()).lower() for x in FREE_SPECIALIZED_MODELS):
        return f"Tidak ada model gratis dalam snapshot yang cocok dengan query {query!r}."
    lines.extend([
        "",
        "Usage note: `:free` variants are generally capped at 20 requests/minute and 50/day; "
        "the daily cap may rise to 1,000 after buying $10 in credits. Other $0-priced "
        "models may still require a funded account and/or have provider-specific limits.",
        "Privacy note: review the individual model page; some free endpoints log prompts or "
        "use data under provider-specific terms. Do not submit secrets or sensitive data.",
    ])
    return "\n".join(lines)


async def openrouter_live_free_models(query: str = "", max_results: int = 100, include_specialized: bool = False) -> str:
    """Fetch live $0/$0 text-output models from public OpenRouter /models API."""
    cfg = load_config()
    async with httpx.AsyncClient(timeout=45.0, follow_redirects=True) as client:
        # The OpenRouter model catalog is public; no API key is required for GET /models.
        response = await client.get(f"{cfg['base_url']}/models")
        if response.is_error:
            raise RuntimeError(f"OpenRouter models HTTP {response.status_code}: {response.text[:2000]}")
        data = response.json()
    needle = query.strip().lower()
    rows: list[dict[str, Any]] = []
    for row in data.get("data") or []:
        pricing = row.get("pricing") or {}
        architecture = row.get("architecture") or {}
        output_modalities = architecture.get("output_modalities") or []
        endpoints = row.get("endpoints") or []
        try:
            zero_price = float(pricing.get("prompt", -1)) == 0.0 and float(pricing.get("completion", -1)) == 0.0
        except (TypeError, ValueError):
            zero_price = False
        if not zero_price or "text" not in output_modalities:
            continue
        chat_compatible = "/api/v1/chat/completions" in endpoints
        if not include_specialized and not chat_compatible:
            continue
        haystack = " ".join((str(row.get("id", "")), str(row.get("name", "")), str(row.get("description", "")))).lower()
        if needle and needle not in haystack:
            continue
        rows.append(row)

    rows.sort(key=lambda item: (not item.get("id", "").endswith(":free"), item.get("name", "").lower()))
    output = [
        f"OpenRouter live $0/$0 models: {len(rows)} result(s)",
        "Filter: prompt/input price = $0 and completion/output price = $0; output modality includes text.",
        "Chat-compatible only." if not include_specialized else "Includes specialized endpoints; check API route before calling.",
    ]
    if not rows:
        output.append("No matching models. OpenRouter's public catalog or pricing may have changed.")
    for row in rows[:max(1, min(200, int(max_results)))]:
        arch = row.get("architecture") or {}
        context = row.get("context_length", "?")
        inputs = ",".join(arch.get("input_modalities") or [])
        endpoints = row.get("endpoints") or []
        chat_ok = "/api/v1/chat/completions" in endpoints
        output.append(
            f"- `{row.get('id', '?')}` — {row.get('name', 'Unnamed')} | "
            f"$0/M input · $0/M output | context {context} | "
            f"input {inputs or '?'} | chat_completions={chat_ok}"
        )
    output.extend([
        "",
        "OpenRouter free-variant rate limits and provider terms still apply; zero token price "
        "does not mean unlimited requests or guaranteed availability.",
    ])
    return "\n".join(output)


def _provider_endpoint_tag(endpoint: dict[str, Any]) -> str:
    """Return OpenRouter endpoint tag used by provider.only when available."""
    tag = str(endpoint.get("tag") or "").strip()
    if tag:
        return tag
    # Fallback for API responses without a tag. Prefer a normalized provider
    # name; provider.only accepts provider identifiers, so this is best-effort.
    name = str(endpoint.get("provider_name") or endpoint.get("name") or "").strip()
    return name.lower().replace(" ", "-")


def _endpoint_prices(endpoint: dict[str, Any]) -> tuple[float, float]:
    pricing = endpoint.get("pricing") or {}
    try:
        prompt = float(pricing.get("prompt", "inf"))
    except (TypeError, ValueError):
        prompt = float("inf")
    try:
        completion = float(pricing.get("completion", "inf"))
    except (TypeError, ValueError):
        completion = float("inf")
    return prompt, completion


async def fetch_model_endpoints(model_id: str) -> list[dict[str, Any]]:
    """Fetch live provider endpoints using OpenRouter's per-model endpoint API."""
    if "/" not in model_id:
        raise ValueError("Model ID harus berbentuk author/slug, contoh z-ai/glm-5.3-flash.")
    author, slug = model_id.split("/", 1)
    cfg = load_config()
    url = f"{cfg['base_url']}/models/{author}/{slug}/endpoints"
    headers = {"Authorization": f"Bearer {api_key()}"}
    async with httpx.AsyncClient(timeout=45.0) as client:
        response = await client.get(url, headers=headers)
        if response.is_error:
            raise RuntimeError(f"OpenRouter endpoints HTTP {response.status_code}: {response.text[:2500]}")
        payload = response.json()
    data = payload.get("data") or {}
    endpoints = data.get("endpoints") or []
    if not isinstance(endpoints, list):
        raise RuntimeError("Format respons endpoint OpenRouter tidak dikenali (data.endpoints bukan array).")
    return [e for e in endpoints if isinstance(e, dict)]


async def openrouter_list_providers(model: str, sort: str = "price") -> str:
    """List live provider endpoints and their input/output prices."""
    model_id, _, alias = resolve_model(model)
    endpoints = await fetch_model_endpoints(model_id)
    if sort not in {"price", "input", "output", "uptime", "latency"}:
        raise ValueError("sort provider harus price, input, output, uptime, atau latency.")
    def key(e: dict[str, Any]) -> float:
        prompt, completion = _endpoint_prices(e)
        if sort == "input": return prompt
        if sort == "output": return completion
        if sort == "uptime": return -float(e.get("uptime_last_1d") or 0)
        if sort == "latency": return float((e.get("latency_last_30m") or {}).get("p50") or float("inf"))
        return prompt + completion
    endpoints.sort(key=key)
    lines = [f"Live provider endpoints untuk `{model_id}` (alias: {alias}) — {len(endpoints)} endpoint(s)",
             "Harga USD per 1 juta token; `--provider auto-cheapest` memilih berdasarkan input+output."]
    for e in endpoints:
        prompt, completion = _endpoint_prices(e)
        lines.append(
            f"- provider `{_provider_endpoint_tag(e)}` | {e.get('provider_name') or e.get('name') or '?'} "
            f"| quantization {e.get('quantization') or '?'} | input ${prompt*1_000_000:.6g}/1M "
            f"| output ${completion*1_000_000:.6g}/1M | context {e.get('context_length', '?')} "
            f"| uptime 1d {e.get('uptime_last_1d', 'n/a')}%"
        )
    return "\n".join(lines)


async def choose_provider_endpoint(model_id: str, mode: str) -> dict[str, Any]:
    """Resolve auto-cheapest or a named provider into an OpenRouter endpoint."""
    endpoints = await fetch_model_endpoints(model_id)
    if not endpoints:
        raise RuntimeError(f"Tidak ada endpoint provider live untuk {model_id}.")
    if mode in {"auto-cheapest", "auto-output-cheapest", "auto-input-cheapest"}:
        def cost(e: dict[str, Any]) -> float:
            prompt, completion = _endpoint_prices(e)
            if mode == "auto-output-cheapest": return completion
            if mode == "auto-input-cheapest": return prompt
            return prompt + completion
        eligible = [e for e in endpoints if _endpoint_prices(e)[0] != float("inf") and _endpoint_prices(e)[1] != float("inf")]
        if not eligible:
            raise RuntimeError("Harga endpoint tidak tersedia; tidak bisa memilih provider termurah otomatis.")
        return min(eligible, key=cost)
    requested = mode.casefold()
    for endpoint in endpoints:
        candidates = {
            _provider_endpoint_tag(endpoint).casefold(),
            str(endpoint.get("provider_name") or "").casefold(),
            str(endpoint.get("name") or "").casefold(),
        }
        if requested in candidates:
            return endpoint
    available = ", ".join(sorted({_provider_endpoint_tag(e) for e in endpoints}))
    raise ValueError(f"Provider `{mode}` tidak ditemukan untuk {model_id}. Pilihan live: {available}")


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



# ---------------------------------------------------------------------------
# TEXT-TO-SPEECH CATALOG AND API
# Price snapshot checked 2026-12-20. TTS pricing uses different units by model:
# token-based for Qwen/Gemini and character-based for ElevenLabs.
# Re-check OpenRouter model pages before production budgeting.
# ---------------------------------------------------------------------------
TTS_SNAPSHOT_DATE = "2026-12-20"
TTS_DEFAULT_MODEL = "qwen/qwen-audio-3.1-tts-flash"
INDONESIAN_TTS_MODELS: list[dict[str, Any]] = [
    {
        "alias": "qwen-audio-3-1-tts-flash-id",
        "id": "qwen/qwen-audio-3.1-tts-flash",
        "name": "Qwen Audio 3.1 TTS Flash",
        "provider": "alibaba",
        "price": "$0.23 / 1M input text tokens · $1.87 / 1M output audio tokens",
        "language": "Indonesian voice available (embun_id)",
        "voice": "qwen-audio-3.1-tts-flash-embun_id",
        "format": "mp3",
        "extension": "mp3",
    },
    {
        "alias": "gemini-3-8-flash-lite-tts-id",
        "id": "google/gemini-3.8-flash-lite-tts",
        "name": "Google Gemini 3.8 Flash Lite TTS",
        "provider": "google-ai-studio",
        "price": "$0.50 / 1M input tokens · $6.00 / 1M output audio tokens",
        "language": "103 languages, including Indonesian",
        "voice": "Zephyr",
        "format": "wav",
        "extension": "wav",
    },
    {
        "alias": "gemini-3-8-flash-tts-id",
        "id": "google/gemini-3.8-flash-tts",
        "name": "Google Gemini 3.8 Flash TTS",
        "provider": "google-ai-studio",
        "price": "$0.50 / 1M input tokens · $9.00 / 1M output audio tokens",
        "language": "132 languages, including Indonesian",
        "voice": "Zephyr",
        "format": "wav",
        "extension": "wav",
    },
    {
        "alias": "gemini-3-1-flash-tts-preview-id",
        "id": "google/gemini-3.1-flash-tts-preview",
        "name": "Google Gemini 3.1 Flash TTS Preview",
        "provider": "google-vertex/us-central1",
        "price": "$1.00 / 1M input text tokens · $20.00 / 1M output audio tokens",
        "language": "70+ languages, including Indonesian",
        "voice": "Zephyr",
        "format": "pcm",
        "extension": "pcm",
    },
    {
        "alias": "gemini-2-5-flash-tts-id",
        "id": "google/gemini-2.5-flash-tts",
        "name": "Google Gemini 2.5 Flash TTS",
        "provider": "google-ai-studio",
        "price": "$0.50 / 1M input text tokens · $10.00 / 1M output audio tokens",
        "language": "Gemini TTS language list includes Indonesian (id-ID)",
        "voice": "Zephyr",
        "format": "wav",
        "extension": "wav",
    },
    {
        "alias": "gemini-2-5-pro-tts-id",
        "id": "google/gemini-2.5-pro-tts",
        "name": "Google Gemini 2.5 Pro TTS",
        "provider": "google-vertex/global",
        "price": "$1.00 / 1M input text tokens · $20.00 / 1M output audio tokens",
        "language": "Gemini TTS language list includes Indonesian (id-ID)",
        "voice": "Zephyr",
        "format": "wav",
        "extension": "wav",
    },
    {
        "alias": "eleven-flash-v2-5-id",
        "id": "elevenlabs/eleven-flash-v2.5",
        "name": "ElevenLabs Flash v2.5",
        "provider": "elevenlabs",
        "price": "$40.00 / 1M characters",
        "language": "32 languages, including Indonesian",
        "voice": "george",
        "format": "mp3",
        "extension": "mp3",
    },
    {
        "alias": "eleven-v4-turbo-id",
        "id": "elevenlabs/eleven-v4-turbo",
        "name": "ElevenLabs v4 Turbo",
        "provider": "elevenlabs",
        "price": "$40.00 / 1M characters",
        "language": "90+ languages, including Indonesian",
        "voice": "george",
        "format": "mp3",
        "extension": "mp3",
    },
    {
        "alias": "eleven-v3-id",
        "id": "elevenlabs/eleven-v3",
        "name": "ElevenLabs v3",
        "provider": "elevenlabs",
        "price": "$80.00 / 1M characters",
        "language": "70+ languages, including Indonesian",
        "voice": "george",
        "format": "mp3",
        "extension": "mp3",
    },
    {
        "alias": "eleven-v4-id",
        "id": "elevenlabs/eleven-v4",
        "name": "ElevenLabs v4",
        "provider": "elevenlabs",
        "price": "$80.00 / 1M characters",
        "language": "90+ languages, including Indonesian",
        "voice": "george",
        "format": "mp3",
        "extension": "mp3",
    },
    {
        "alias": "speechify-simba-3-5-id",
        "id": "speechify/simba-3.5",
        "name": "Speechify Simba 3.5",
        "provider": "speechify",
        "price": "$15.00 / 1M characters",
        "language": "48 languages, including Indonesian",
        "voice": "geffen_32",
        "format": "mp3",
        "extension": "mp3",
        "language_parameter": "language",
    },
    {
        "alias": "microsoft-mai-voice-2-1-flash-id",
        "id": "microsoft/mai-voice-2.1-flash",
        "name": "Microsoft MAI-Voice-2.1-Flash",
        "provider": "azure",
        "price": "$15.00 / 1M characters",
        "language": "23 languages, including Indonesian; choose an id-ID voice",
        "voice": "",
        "format": "mp3",
        "extension": "mp3",
    },
    {
        "alias": "microsoft-mai-voice-2-1-id",
        "id": "microsoft/mai-voice-2.1",
        "name": "Microsoft MAI-Voice-2.1",
        "provider": "azure",
        "price": "$22.00 / 1M characters",
        "language": "23 languages, including Indonesian; choose an id-ID voice",
        "voice": "",
        "format": "mp3",
        "extension": "mp3",
    },
    {
        "alias": "xai-grok-voice-tts-1-id",
        "id": "x-ai/grok-voice-tts-1.0",
        "name": "Grok Voice TTS 1.0",
        "provider": "xai",
        "price": "$15.00 / 1M characters",
        "language": "20 languages, including Indonesian",
        "voice": "eve",
        "format": "mp3",
        "extension": "mp3",
        "language_parameter": "language_code",
    },
    {
        "alias": "bytedance-seed-tts-3-id",
        "id": "bytedance-seed/seed-tts-3-0",
        "name": "ByteDance Seed-TTS 3.0",
        "provider": "seed",
        "price": "$20.00 / 1M characters",
        "language": "100+ languages, including Indonesian",
        "voice": "multi_male_mpho_v3_uranus_bigtts",
        "format": "mp3",
        "extension": "mp3",
        "language_parameter": "language_code",
    },
    {
        "alias": "fish-audio-s3-pro-free-id",
        "id": "fish-audio/s3-pro:free",
        "name": "Fish Audio S3 Pro (free)",
        "provider": "fish-audio",
        "price": "Free ($0 model price)",
        "language": "68 languages; Indonesian is in the fluent tier",
        "voice": "",
        "voice_optional": True,
        "format": "mp3",
        "extension": "mp3",
    },
]


def resolve_tts_model(model: str | None = None) -> tuple[str, dict[str, Any] | None]:
    """Resolve a configured Indonesian TTS alias or pass through an OpenRouter model ID."""
    requested = (model or TTS_DEFAULT_MODEL).strip()
    if not requested:
        requested = TTS_DEFAULT_MODEL
    for item in INDONESIAN_TTS_MODELS:
        if requested in {item["alias"], item["id"]}:
            return item["id"], item
    if "/" not in requested:
        raise ValueError(
            f"Model TTS `{requested}` tidak dikenal. Gunakan alias/model ID dari --tts-models."
        )
    return requested, None


def list_indonesian_tts_models(query: str = "", max_results: int = 50) -> str:
    """List the curated Indonesian-capable TTS models and dated price snapshot."""
    needle = query.casefold().strip()
    rows = [
        item for item in INDONESIAN_TTS_MODELS
        if not needle or needle in " ".join(item.values()).casefold()
    ]
    rows = rows[:max(1, min(100, int(max_results)))]
    lines = [
        f"OpenRouter Indonesian TTS model catalog (price snapshot: {TTS_SNAPSHOT_DATE})",
        "Prices are USD; token-priced and character-priced models use different billing units.",
        "The listed voice is a starting/default voice. Use --tts-voices to fetch live supported voices.",
    ]
    for item in rows:
        if item.get("voice"):
            voice_label = item["voice"]
        elif item.get("voice_optional"):
            voice_label = "opsional; model dapat memilih suara otomatis"
        else:
            voice_label = "pilih ID voice via --tts-voices"
        lines.append(
            f"- {item['name']} | alias `{item['alias']}` | API ID `{item['id']}`\n"
            f"  Price: {item['price']}\n"
            f"  Language: {item['language']}\n"
            f"  Suggested voice/format: `{voice_label}` / `{item['format']}`"
        )
    if not rows:
        lines.append(f"Tidak ada model TTS yang cocok dengan query {query!r}.")
    lines.extend([
        "",
        "Price note: provider routing, text/audio tokenization, usage tiers, and OpenRouter prices can change.",
        "For current voice/format capabilities, query the live TTS model metadata endpoint.",
    ])
    return "\n".join(lines)


async def fetch_tts_model_metadata(model_id: str) -> dict[str, Any]:
    """Fetch live voice/format metadata from OpenRouter's TTS model endpoint."""
    if "/" not in model_id:
        raise ValueError("Model ID TTS harus berbentuk author/slug.")
    author, slug = model_id.split("/", 1)
    cfg = load_config()
    url = f"{cfg['base_url']}/audio/speech/models/{author}/{slug}"
    headers = {"Authorization": f"Bearer {api_key()}"}
    async with httpx.AsyncClient(timeout=45.0, follow_redirects=True) as client:
        response = await client.get(url, headers=headers)
        if response.is_error:
            raise RuntimeError(
                f"OpenRouter TTS model metadata HTTP {response.status_code}: {response.text[:2000]}"
            )
        result = response.json()
    data = result.get("data", result) if isinstance(result, dict) else result
    if isinstance(data, list):
        data = next((row for row in data if row.get("id") == model_id), {})
    if not isinstance(data, dict):
        raise RuntimeError("Format metadata TTS dari OpenRouter tidak dikenali.")
    return data


def _speech_parameters(metadata: dict[str, Any]) -> dict[str, Any]:
    """Extract speech parameters from the model-level or first endpoint metadata."""
    outputs = metadata.get("output_modalities") or []
    if not outputs:
        for endpoint in metadata.get("endpoints") or []:
            outputs = endpoint.get("output_modalities") or []
            if outputs:
                break
    for output in outputs:
        if isinstance(output, dict) and output.get("type") == "speech":
            return output.get("supported_parameters") or {}
    return {}


async def openrouter_list_tts_voices(model: str) -> str:
    """Show live supported voices, audio formats and speed range for one TTS model."""
    model_id, item = resolve_tts_model(model)
    metadata = await fetch_tts_model_metadata(model_id)
    params = _speech_parameters(metadata)
    if not params:
        raise RuntimeError(f"Metadata `{model_id}` tidak memuat parameter output speech.")
    lines = [
        f"Live TTS capabilities: `{model_id}`",
        f"Name: {metadata.get('name') or (item or {}).get('name') or model_id}",
    ]
    supported_voices = metadata.get("supported_voices") or metadata.get("voices")
    if supported_voices:
        if isinstance(supported_voices, list):
            lines.append("- supported_voices: " + ", ".join(str(v) for v in supported_voices))
        else:
            lines.append("- supported_voices: " + safe_text(supported_voices))
    for field in ("voice", "response_format", "speed", "instructions", "language_code", "language"):
        value = params.get(field)
        if value is None:
            continue
        if isinstance(value, dict):
            if value.get("type") == "enum":
                rendered = ", ".join(str(v) for v in value.get("values") or [])
            elif value.get("type") == "range":
                rendered = f"{value.get('min', '?')}–{value.get('max', '?')}"
            else:
                rendered = safe_text(value)
        else:
            rendered = safe_text(value)
        lines.append(f"- {field}: {rendered}")
    return "\n".join(lines)


async def openrouter_text_to_speech(
    text: str,
    model: str = "",
    voice: str = "",
    output_file: str = "",
    response_format: str = "",
    language_code: str = "id",
    extra_body_json: str = "",
) -> str:
    """Generate speech through OpenRouter /audio/speech and save the returned audio bytes."""
    speech_text = text.strip()
    if not speech_text:
        raise ValueError("Teks TTS tidak boleh kosong.")
    model_id, catalog_item = resolve_tts_model(model)
    selected_voice = voice.strip() or ((catalog_item or {}).get("voice") or "")
    selected_format = response_format.strip().lower() or ((catalog_item or {}).get("format") or "mp3")
    if not selected_voice and not (catalog_item or {}).get("voice_optional", False):
        raise ValueError(
            f"Voice belum ditentukan untuk `{model_id}`. Jalankan --tts-voices MODEL lalu isi --tts-voice."
        )
    if selected_format not in {"mp3", "wav", "pcm"}:
        raise ValueError("Format TTS yang didukung script: mp3, wav, pcm.")

    payload: dict[str, Any] = {
        "model": model_id,
        "input": speech_text,
        "response_format": selected_format,
    }
    if selected_voice:
        payload["voice"] = selected_voice
    if catalog_item and catalog_item.get("language_parameter"):
        payload[catalog_item["language_parameter"]] = language_code or "id"
    if catalog_item and catalog_item.get("provider"):
        provider: dict[str, Any] = {"only": [catalog_item["provider"]]}
        if catalog_item["provider"] == "elevenlabs":
            provider["options"] = {"elevenlabs": {"language_code": language_code or "id"}}
        payload["provider"] = provider

    if extra_body_json.strip():
        try:
            extra = json.loads(extra_body_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"extra_body_json bukan JSON valid: {exc}") from exc
        if not isinstance(extra, dict):
            raise ValueError("extra_body_json harus berupa object JSON.")
        # Allow additional model-specific controls (for example speed/instructions),
        # while keeping the required model/text/voice/format fields authoritative.
        payload.update(extra)
        payload["model"] = model_id
        payload["input"] = speech_text
        if selected_voice:
            payload["voice"] = selected_voice
        else:
            payload.pop("voice", None)
        payload["response_format"] = selected_format
        if catalog_item and catalog_item.get("language_parameter"):
            payload[catalog_item["language_parameter"]] = language_code or "id"
        if catalog_item and catalog_item.get("provider") == "elevenlabs":
            current_provider = payload.get("provider")
            if not isinstance(current_provider, dict):
                current_provider = {}
            options = current_provider.get("options")
            if not isinstance(options, dict):
                options = {}
            eleven_options = options.get("elevenlabs")
            if not isinstance(eleven_options, dict):
                eleven_options = {}
            eleven_options.setdefault("language_code", language_code or "id")
            options["elevenlabs"] = eleven_options
            current_provider["options"] = options
            current_provider.setdefault("only", [catalog_item["provider"]])
            payload["provider"] = current_provider

    cfg = load_config()
    headers = {
        "Authorization": f"Bearer {api_key()}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, follow_redirects=True) as client:
        response = await client.post(
            f"{cfg['base_url']}/audio/speech", headers=headers, json=payload
        )
        if response.is_error:
            body = response.text[:3000]
            raise RuntimeError(f"OpenRouter TTS HTTP {response.status_code}: {body}")
        audio_bytes = response.content
        if not audio_bytes:
            raise RuntimeError("OpenRouter mengembalikan audio kosong.")
        content_type = response.headers.get("content-type", "").lower()
        if "application/json" in content_type:
            raise RuntimeError(f"OpenRouter mengembalikan JSON, bukan audio: {response.text[:2000]}")
        generation_id = response.headers.get("x-generation-id", "")

    extension = "pcm" if selected_format == "pcm" else selected_format
    target = Path(output_file).expanduser() if output_file else Path(f"speech.{extension}")
    if target.suffix.lower() != f".{extension}":
        target = target.with_suffix(f".{extension}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(audio_bytes)
    details = [
        f"TTS selesai: {target.resolve()}",
        f"Model: {model_id}",
        f"Voice: {selected_voice}",
        f"Format: {selected_format}",
        f"Ukuran audio: {len(audio_bytes):,} bytes",
    ]
    if generation_id:
        details.append(f"Generation ID: {generation_id}")
    return "\n".join(details)



async def run_cli_chat(args: argparse.Namespace) -> int:
    messages = build_messages(args.prompt or "", args.system or "", args.messages_json or "")
    if args.image or args.folder:
        paths = collect_local_images(
            image_paths=args.image, folder=args.folder or "", recursive=args.recursive,
            extensions=args.image_extensions, max_images=args.max_images,
        )
        await openrouter_analyze_local_images(
            model=args.model or default_model(), prompt=args.prompt or "Describe this image.",
            image_paths=paths, system_prompt=args.system or "", base_messages=messages,
            max_tokens=args.max_tokens,
            temperature=args.temperature, top_p=args.top_p,
            reasoning_effort=args.reasoning_effort or "", image_detail=args.image_detail,
            output_path=args.analysis_output,
        )
        print(f"Selesai menganalisis {len(paths)} foto secara berurutan.")
        return 0

    def emit(token: str) -> None:
        print(token, end="", flush=True)
    response = await perform_chat(
        model=args.model or default_model(), messages=messages,
        max_tokens=args.max_tokens, temperature=args.temperature, top_p=args.top_p,
        stream=args.stream, reasoning_effort=args.reasoning_effort or "",
        extra_body_json=args.extra_body_json or "", provider=args.provider or "config",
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
        provider: str = "config",
    ) -> str:
        """Kirim prompt/conversation ke OpenRouter. Gunakan prompt atau messages_json; tidak keduanya."""
        try:
            return await openrouter_chat(
                model=model, prompt=prompt, system_prompt=system_prompt,
                messages_json=messages_json, max_tokens=max_tokens,
                temperature=temperature, top_p=top_p, stream=stream,
                reasoning_effort=reasoning_effort, extra_body_json=extra_body_json, provider=provider,
            )
        except Exception as exc:
            return f"ERROR OpenRouter chat: {exc}"

    @server.tool(name="openrouter_analyze_local_image")
    async def openrouter_analyze_local_image_tool(
        model: str,
        image_path: str,
        prompt: str = "Describe this image in detail.",
        system_prompt: str = "",
        max_tokens: int = 2048,
        image_detail: str = "auto",
    ) -> str:
        """Read one local photo on the computer running this MCP server using a vision-capable OpenRouter model."""
        try:
            image = collect_local_images([image_path], max_images=1)[0]
            return await openrouter_chat(
                model=model, prompt=prompt, system_prompt=system_prompt,
                max_tokens=max(1, min(131072, int(max_tokens))),
                image_paths=[str(image)], image_detail=image_detail,
            )
        except Exception as exc:
            return f"ERROR OpenRouter image analysis: {exc}"

    @server.tool(name="openrouter_analyze_local_folder")
    async def openrouter_analyze_local_folder_tool(
        model: str,
        folder_path: str,
        prompt: str = "Describe this image in detail.",
        recursive: bool = False,
        max_images: int = 50,
        extensions: str = IMAGE_EXTENSIONS_DEFAULT,
        system_prompt: str = "",
        max_tokens: int = 2048,
        output_file: str = "",
        image_detail: str = "auto",
    ) -> str:
        """Analyze photos in a local folder one by one; max_images defaults to 50 to limit cost and payload."""
        try:
            paths = collect_local_images(folder=folder_path, recursive=recursive,
                                         extensions=extensions, max_images=max_images)
            results = await openrouter_analyze_local_images(
                model=model, prompt=prompt, image_paths=paths, system_prompt=system_prompt,
                max_tokens=max(1, min(131072, int(max_tokens))), image_detail=image_detail,
                output_path=output_file, verbose=False,
            )
            return "\n\n".join(f"IMAGE: {r['image']}\n{r['answer']}" for r in results)
        except Exception as exc:
            return f"ERROR OpenRouter folder analysis: {exc}"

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

    @server.tool(name="openrouter_list_providers")
    async def openrouter_list_providers_tool(model: str, sort: str = "price") -> str:
        """Tampilkan provider/endpoint live untuk satu model beserta harga per provider."""
        try:
            return await openrouter_list_providers(model, sort)
        except Exception as exc:
            return f"ERROR OpenRouter provider list: {exc}"

    @server.tool(name="openrouter_list_free_models")
    def openrouter_list_free_models_tool(query: str = "", include_specialized: bool = True) -> str:
        """Daftar model gratis snapshot, pisahkan chat biasa dari embedding/decision/rerank."""
        try:
            return openrouter_list_free_models(query, include_specialized)
        except Exception as exc:
            return f"ERROR OpenRouter free model list: {exc}"

    @server.tool(name="openrouter_live_free_models")
    async def openrouter_live_free_models_tool(query: str = "", max_results: int = 100, include_specialized: bool = False) -> str:
        """Cari semua model $0 input/$0 output dengan output teks pada katalog OpenRouter live."""
        try:
            return await openrouter_live_free_models(query, max_results, include_specialized)
        except Exception as exc:
            return f"ERROR OpenRouter live free models: {exc}"

    @server.tool(name="openrouter_list_indonesian_tts_models")
    def openrouter_list_indonesian_tts_models_tool(query: str = "", max_results: int = 50) -> str:
        """Daftar model Text-to-Speech OpenRouter yang mendukung Bahasa Indonesia beserta harga snapshot."""
        try:
            return list_indonesian_tts_models(query, max_results)
        except Exception as exc:
            return f"ERROR OpenRouter TTS model list: {exc}"

    @server.tool(name="openrouter_list_tts_voices")
    async def openrouter_list_tts_voices_tool(model: str) -> str:
        """Ambil daftar voice, format audio, dan opsi kecepatan live untuk satu model TTS."""
        try:
            return await openrouter_list_tts_voices(model)
        except Exception as exc:
            return f"ERROR OpenRouter TTS voices: {exc}"

    @server.tool(name="openrouter_text_to_speech")
    async def openrouter_text_to_speech_tool(
        text: str,
        model: str = "",
        voice: str = "",
        output_file: str = "",
        response_format: str = "",
        language_code: str = "id",
        extra_body_json: str = "",
    ) -> str:
        """Buat audio dari teks melalui OpenRouter; file disimpan di komputer tempat MCP berjalan."""
        try:
            return await openrouter_text_to_speech(
                text=text, model=model, voice=voice, output_file=output_file,
                response_format=response_format, language_code=language_code,
                extra_body_json=extra_body_json,
            )
        except Exception as exc:
            return f"ERROR OpenRouter text-to-speech: {exc}"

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
    parser.add_argument("--free-models", action="store_true", help="tampilkan snapshot model gratis dan endpoint khusus")
    parser.add_argument("--live-free-models", action="store_true", help="ambil model live dengan input/output $0 dan output text")
    parser.add_argument("--include-specialized", action="store_true", help="sertakan model decision/embedding/rerank pada pencarian live gratis")
    parser.add_argument("--live-models", action="store_true", help="ambil katalog model live dari OpenRouter API")
    parser.add_argument("--query", default="", help="filter model berdasarkan nama atau model ID")
    parser.add_argument("--sort", default="", help="sort live models: pricing-low-to-high, context-high-to-low, most-popular, newest, dll.")
    parser.add_argument("--max-results", type=int, default=50)
    parser.add_argument("--model", default="", help="alias opencode.json atau OpenRouter model slug")
    parser.add_argument("--provider", default="config", help="config (default), auto-cheapest, auto-input-cheapest, auto-output-cheapest, atau provider tag dari --providers")
    parser.add_argument("--providers", default="", help="tampilkan daftar endpoint/provider live untuk model ID atau alias yang diberikan")
    parser.add_argument("--prompt", help="prompt user untuk chat")
    parser.add_argument("--system", default="", help="system prompt opsional")
    parser.add_argument("--messages-json", default="", help="array JSON messages untuk conversation/multimodal")
    parser.add_argument("--max-tokens", type=int, default=4096, help="batas output token; 0 menghilangkan parameter")
    parser.add_argument("--temperature", type=float, default=None, help="temperatur; kosong berarti gunakan default model")
    parser.add_argument("--top-p", type=float, default=None, help="top_p; kosong berarti gunakan default model")
    parser.add_argument("--stream", action="store_true", help="stream token ke terminal")
    parser.add_argument("--reasoning-effort", choices=["minimal", "low", "medium", "high", "xhigh"])
    parser.add_argument("--extra-body-json", default="", help="JSON object untuk parameter tambahan OpenRouter")
    parser.add_argument("--image", nargs="+", default=[], metavar="FILE", help="satu atau beberapa foto lokal untuk dianalisis")
    parser.add_argument("--folder", help="folder foto lokal; setiap foto dianalisis dalam request terpisah")
    parser.add_argument("--recursive", action="store_true", help="sertakan subfolder ketika memakai --folder")
    parser.add_argument("--image-extensions", default=IMAGE_EXTENSIONS_DEFAULT, help="ekstensi foto dipisah koma; default jpg,jpeg,png,webp,gif")
    parser.add_argument("--max-images", type=int, default=MAX_FOLDER_IMAGES_DEFAULT, help="batas foto per proses folder; default 50")
    parser.add_argument("--image-detail", choices=["auto", "low", "high"], default="auto", help="tingkat detail gambar pada model yang mendukung")
    parser.add_argument("--analysis-output", default="", help="simpan hasil analisis foto ke .json atau .csv")
    parser.add_argument("--tts-models", action="store_true", help="tampilkan model TTS yang mendukung Bahasa Indonesia beserta harga")
    parser.add_argument("--tts-voices", default="", metavar="MODEL", help="ambil daftar voice/format live untuk model TTS")
    parser.add_argument("--tts-text", default=None, help="teks yang akan diubah menjadi audio; mengaktifkan mode TTS")
    parser.add_argument("--tts-model", default=TTS_DEFAULT_MODEL, help="alias atau model ID TTS; default Qwen Audio 3.1 TTS Flash")
    parser.add_argument("--tts-voice", default="", help="ID voice; default mengikuti katalog model")
    parser.add_argument("--tts-output", default="", help="file audio tujuan; ekstensi disesuaikan dengan format")
    parser.add_argument("--tts-format", choices=["mp3", "wav", "pcm"], default="", help="format audio; default mengikuti model")
    parser.add_argument("--tts-language", default="id", help="kode bahasa untuk model/provider yang mendukung; default id")
    parser.add_argument("--tts-extra-json", default="", help="object JSON parameter tambahan TTS, misalnya speed/instructions")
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
        if args.free_models:
            print(openrouter_list_free_models(args.query, include_specialized=True))
            return 0
        if args.live_free_models:
            print(asyncio.run(openrouter_live_free_models(args.query, args.max_results, args.include_specialized)))
            return 0
        if args.live_models:
            print(asyncio.run(_run_live_models(args)))
            return 0
        if args.providers:
            print(asyncio.run(openrouter_list_providers(args.providers, args.sort or "price")))
            return 0
        if args.tts_models:
            print(list_indonesian_tts_models(args.query, args.max_results))
            return 0
        if args.tts_voices:
            print(asyncio.run(openrouter_list_tts_voices(args.tts_voices)))
            return 0
        if args.tts_text is not None:
            print(asyncio.run(openrouter_text_to_speech(
                text=args.tts_text, model=args.tts_model, voice=args.tts_voice,
                output_file=args.tts_output, response_format=args.tts_format,
                language_code=args.tts_language, extra_body_json=args.tts_extra_json,
            )))
            return 0
        if args.prompt is not None or args.messages_json or args.image or args.folder:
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
