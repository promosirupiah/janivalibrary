#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kie.py - universal KIE.ai CLI + MCP server for Media and LLM.

MODES:
  - media (default): image/video/audio Market tasks, upload, polling, download.
  - Music API: dedicated actions for KIE music generation, audio upload/cover/extend, stems, MIDI, lyrics, voice, WAV and MP4.
  - chat: LLM chat using KIE vendor protocols (OpenAI Chat, OpenAI Responses,
    or Anthropic Messages).
  - mcp: MCP STDIO server for Goose, OpenCode, and other MCP clients.
  - Local vision: send one local image or a folder of images to a vision-capable chat model.

QUICK START:
  python -m pip install requests
  # MCP support (Python 3.10+; MCP SDK v1.x):
  python -m pip install "mcp>=1.30,<2"
  # Windows PowerShell:
  $env:KIE_API_KEY = "YOUR_KEY"
  setx KIE_API_KEY "YOUR_KEY"

MEDIA & MUSIC EXAMPLES:
  # List every supported KIE Music API action
  python kie.py --list-music-actions
  # Generate a track (defaults to non-custom mode, V6)
  python kie.py --music-action generate --prompt "Indonesian pop song"
  # Upload local audio automatically, then cover/restyle it
  python kie.py --music-action upload-and-cover-audio --source demo.mp3 --input-json cover.json
  # Upload a local file only and print the temporary KIE URL
  python kie.py --upload-file demo.mp3
  # Blend two local files; their URLs become input.upload_url_list
  python kie.py --music-action mashup --source song-a.mp3 song-b.mp3 --input-json mashup.json
  # Restore playable links from an older completed music task
  python kie.py --music-action recovery-audio --input-json recovery.json
  # Existing image/video media features remain available
  python kie.py --list-image-models
  python kie.py --model zimage --prompt "studio product photo"
  python kie.py --model seedream55 --prompt "studio product photo" --aspect 16:9 --resolution 2K
  # Native transparent background (real alpha channel):
  python kie.py --model seedream55 --prompt "isolated product, clean edges, no backdrop" --background transparent --output-format png
  python kie.py --model nano-banana-3 --prompt "isolated logo asset, no backdrop" --background transparent --output-format png
  # GPT Image 2.6 Flare/Sunburst/Economy: transparent PNG at 1K:
  python kie.py --model gpt-image-2-6-flare --prompt "isolated product, no backdrop" --background transparent --resolution 1K --output-format png
  python kie.py --model gpt-image-2-6-sunburst --prompt "isolated product, no backdrop" --background transparent --resolution 1K --output-format png
  python kie.py --model gpt-image-2-6-economy --prompt "isolated product, no backdrop" --background transparent --output-format png
  python kie.py --model nano-banana-3 --prompt "product cut-out" --input-json options.json
  python kie.py --preset qwen21 --prompt "studio product photo" --source ref.jpg
  python kie.py --model seedream/5-5-text-to-image --input-json seedream.json

LLM EXAMPLES:
  python kie.py --mode chat --model gpt-5-2 --prompt "Halo, jelaskan MCP."
  python kie.py --chat --model claude-haiku-5-5 --prompt "Ringkas teks ini" \
      --system "Kamu asisten teknis" \
      --max-tokens 1000
  python kie.py --chat --model gpt-6-astra --prompt "Analisis kode ini" \
      --reasoning-effort high
  python kie.py --chat --model gemini-3-8-flash-openai --prompt "Halo" --stream
  python kie.py --pricing
  python kie.py --list-chat-models
  # Live KIE catalog and pricing (no key for public model list / prices):
  python kie.py --live-models
  python kie.py --live-models --task image --query seedream
  python kie.py --check-model kling-4-0/image
  python kie.py --live-prices
  python kie.py --check-price seedream
  python kie.py --model-schema kling-4-0/image
  python kie.py --balance
  python kie.py --export-live-prices prices.csv
  # Read a single local photo using a vision-capable KIE chat model:
  python kie.py --chat --model gpt-6-astra --image "D:/photos/item.jpg" --prompt "Describe this photo"
  # Read images in a folder sequentially (50 max by default):
  python kie.py --chat --model gpt-6-astra --folder "D:/photos" --recursive --prompt "Describe this photo"

MCP:
  python kie.py --mcp
  Configure Goose/OpenCode to launch this file as an MCP STDIO process.
  API key must be in KIE_API_KEY in the process environment.

GOOSE CONFIG EXAMPLE (~/.config/goose/config.yaml):
  extensions:
    kie:
      name: kie
      enabled: true
      type: stdio
      cmd: python
      args: ["D:/tools/kie.py", "--mcp"]
      envs: { KIE_API_KEY: "YOUR_KIE_API_KEY" }
      timeout: 3600

OPENCODE CONFIG EXAMPLE (opencode.json / opencode.jsonc; add under mcp):
  "mcp": {
    "servers": {
      "kie": {
        "type": "local",
        "command": ["python", "D:/tools/kie.py", "--mcp"],
        "environment": { "KIE_API_KEY": "{env:KIE_API_KEY}" }
      }
    }
  }

MODEL SCHEMAS:
  KIE model APIs do not all use one protocol. The media task API and LLM APIs
  are deliberately kept separate. For unknown LLM models, specify --protocol
  and --base-url. For media Market models, use the model-specific JSON schema.

PRICING NOTES:
  The built-in LLM catalogue stores USD per 1M tokens using the standard
  (uncached) input price and output price. KIE's pricing table "From" column
  may show a cheaper cached-input tier; do not treat it as the normal input
  rate. Check each model's full pricing options for input, cache-write, and
  output rates.
  Snapshot checked: 2026-12-10. GPT-5.6 Luna is updated to $0.10 input /
  $0.60 output per 1M tokens. Gemini 3.8 Flash is currently shown at a
  limited-time 50% offer ($0.225 / $1.125) through 2026-12-31 06:00 UTC;
  re-check it after the offer expires.
  Current prices and model availability can change. The current official KIE CLI
  documents `list` (GET /api/v1/models), `price [keyword] --json` (no API key),
  `doc <model_id_or_slug>`, and `balance` (GET /api/v1/chat/credit):
      https://kie.ai/cli
  For the most accurate live prices, download the official kie-cli.mjs into the
  same folder as this script, or set KIE_CLI_PATH to its path. Windows PowerShell:
      Invoke-WebRequest https://kie.ai/cli/kie-cli.mjs -OutFile kie-cli.mjs
  This script uses that official `price` command when present; otherwise it tries
  the public pricing page as a fallback. Node.js 18+ is required for kie-cli.mjs.
  Current prices and model availability can change. Verify:
      https://kie.ai/pricing
  KIE's general API documentation:
      https://docs.kie.ai/market/quickstart
  LLM API protocol overview:
      https://docs.kie.ai/ai-agent/overview
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any
from html.parser import HTMLParser
from urllib.parse import quote, urlparse

try:
    import requests
except ImportError:
    raise SystemExit("Library 'requests' belum terpasang. Jalankan: python -m pip install requests")

API_BASE = "https://api.kie.ai"
UPLOAD_BASE = "https://kieai.redpandaai.co"
CREATE_URL = f"{API_BASE}/api/v1/jobs/createTask"
STATUS_URL = f"{API_BASE}/api/v1/jobs/recordInfo"
UPLOAD_URL = f"{UPLOAD_BASE}/api/file-stream-upload"


# KIE Music API actions documented at https://kie.ai/music-api.
# Prices are indicative and can change; check KIE's live pricing page before use.
MUSIC_API_ACTIONS: dict[str, dict[str, Any]] = {
    "generate": {"model": "ai-music-api/generate", "description": "Generate complete vocal/instrumental songs (V6 family)", "price": "12 credits / ~$0.06", "docs": "https://docs.kie.ai/suno-api/generate-music"},
    "extend": {"model": "ai-music-api/extend", "description": "Extend a KIE-generated track from audio_id + continue_at", "price": "12 credits / ~$0.06", "docs": "https://docs.kie.ai/suno-api/extend-music"},
    "upload-and-cover-audio": {"model": "ai-music-api/upload-and-cover-audio", "description": "Cover/restyle uploaded audio while retaining its melody", "price": "12 credits / ~$0.06", "docs": "https://docs.kie.ai/suno-api/upload-and-cover-audio"},
    "upload-and-extend-audio": {"model": "ai-music-api/upload-and-extend-audio", "description": "Extend local/external audio uploaded via upload_url", "price": "12 credits / ~$0.06", "docs": "https://docs.kie.ai/suno-api/upload-and-extend-audio"},
    "add-vocals": {"model": "ai-music-api/add-vocals", "description": "Add AI singing to uploaded instrumental/audio", "price": "12 credits / ~$0.06", "docs": "https://docs.kie.ai/suno-api/add-vocals"},
    "add-instrumental": {"model": "ai-music-api/add-instrumental", "description": "Generate instrumental accompaniment for uploaded vocals/audio", "price": "12 credits / ~$0.06", "docs": "https://docs.kie.ai/suno-api/add-instrumental"},
    "mashup": {"model": "ai-music-api/mashup", "description": "Blend two uploaded audio tracks", "price": "12 credits / ~$0.06", "docs": "https://docs.kie.ai/suno-api/generate-mashup"},
    "replace-section": {"model": "ai-music-api/replace-section", "description": "Regenerate a selected section (up to 50% of the track)", "price": "5 credits / ~$0.025", "docs": "https://docs.kie.ai/suno-api/replace-section"},
    "separate-vocals": {"model": "ai-music-api/separate-vocals", "description": "Separate vocals/instruments (2-stem, advanced, or up to 12-stem)", "price": "10–50 credits / ~$0.05–$0.25", "docs": "https://docs.kie.ai/suno-api/separate-vocals"},
    "generate-midi-from-audio": {"model": "ai-music-api/generate-midi-from-audio", "description": "Extract MIDI note data from a completed stem-separation task", "price": "Free", "docs": "https://docs.kie.ai/suno-api/generate-midi"},
    "convert-to-wav-format": {"model": "ai-music-api/convert-to-wav-format", "description": "Convert a generated song or separated stem to WAV", "price": "0.4 credits / ~$0.002", "docs": "https://docs.kie.ai/suno-api/convert-to-wav"},
    "generate-lyrics": {"model": "ai-music-api/generate-lyrics", "description": "Generate lyric variations from a prompt", "price": "0.4 credits / ~$0.002", "docs": "https://docs.kie.ai/suno-api/generate-lyrics"},
    "boost-music-style": {"model": "ai-music-api/boost-music-style", "description": "Expand/refine short music style tags", "price": "0.4 credits / ~$0.002", "docs": "https://docs.kie.ai/suno-api/boost-music-style"},
    "timestamped-lyrics": {"model": "ai-music-api/timeStamped-lyrics", "description": "Get word-aligned lyrics and waveform data (synchronous response)", "price": "0.5 credits / ~$0.0025", "docs": "https://docs.kie.ai/suno-api/get-timestamped-lyrics"},
    "create-music-video": {"model": "ai-music-api/create-music-video", "description": "Render an MP4 visualizer for a generated track", "price": "2 credits / ~$0.01", "docs": "https://docs.kie.ai/suno-api/create-music-video"},
    "sounds": {"model": "ai-music-api/sounds", "description": "Generate short sound effects/loops", "price": "2.5 credits / ~$0.0125", "docs": "https://docs.kie.ai/suno-api/generate-sounds"},
    "speech": {"model": "ai-music-api/speech", "description": "Generate spoken-word audio (simple or advanced mode)", "price": "12 credits / ~$0.06", "docs": "https://docs.kie.ai/46863003e0"},
    "cover-generate": {"model": "ai-music-api/cover-generate", "description": "Generate cover-art images for a completed music task", "price": "Check KIE pricing", "docs": "https://docs.kie.ai/suno-api/cover-suno"},
    "generate-persona": {"model": "ai-music-api/generate-persona", "description": "Create a reusable style persona from generated music", "price": "Free", "docs": "https://docs.kie.ai/suno-api/generate-persona"},
    "validation-phrase": {"model": "ai-music-api/validation-phrase", "description": "Start custom-voice validation from a source voice sample", "price": "Free", "docs": "https://docs.kie.ai/suno-api/suno-voice-validate"},
    "create-voice": {"model": "ai-music-api/create-voice", "description": "Create a reusable custom voice from verification audio", "price": "Free", "docs": "https://docs.kie.ai/suno-api/suno-voice-generate"},
    "regenerate-phrase": {"model": "ai-music-api/regenerate-phrase", "description": "Regenerate a custom-voice verification phrase", "price": "Free", "docs": "https://docs.kie.ai/suno-api/suno-voice-regenerate"},
    "check-voice": {"model": "ai-music-api/check-voice", "description": "Check whether a custom voice is available (synchronous response)", "price": "Free", "docs": "https://docs.kie.ai/suno-api/suno-voice-check-voice"},
    "recovery-audio": {"model": "ai-music-api/suno-recovery-audio", "description": "Recover playable audio URLs for a previously completed music task", "price": "Check KIE pricing", "docs": "https://docs.kie.ai/suno-api/recovery-audio"},
}

# For --source convenience: upload local files first, then inject the returned
# KIE URL into the exact field expected by that Music API model.
MUSIC_SOURCE_FIELDS = {
    "upload-and-cover-audio": "upload_url",
    "upload-and-extend-audio": "upload_url",
    "add-vocals": "upload_url",
    "add-instrumental": "upload_url",
    "mashup": "upload_url_list",
    "validation-phrase": "voice_url",
    "create-voice": "verify_url",
    "separate-vocals": "audio_url",
}
MUSIC_LIST_FIELDS = {"upload_url_list", "audio_urls", "image_urls", "video_urls", "midi_urls"}
MUSIC_SYNC_ACTIONS = {"timestamped-lyrics", "check-voice"}
MUSIC_AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg", ".m4a", ".flac", ".aac"}
MUSIC_AUDIO_MAX_BYTES = 200 * 1024 * 1024  # Playground audio upload limit shown by KIE.

# Exact model IDs preserved from the four uploaded scripts.
PRESETS = {
    "qwen21": {
        "description": "Qwen Image 2.1 (text/image to image, optional mask)",
        "kind": "qwen21",
    },
    "flux3": {
        "description": "FLUX 3 Klein (text/image to image)",
        "kind": "flux3",
    },
    "gpt25": {
        "description": "GPT Image 2.5 (Flare/Sunburst; text/image to image)",
        "kind": "gpt25",
    },
    "gpt26": {
        "description": "GPT Image 2.6 (Flare/Sunburst/Economy; text/image to image)",
        "kind": "gpt26",
    },
}

# Text-to-image catalogue. API IDs and request shapes are taken from KIE's
# model-specific API docs. Prices are starting figures from https://kie.ai/pricing
# (USD); variable-resolution or usage-based models are marked as such.
# Each model has its own schema. These defaults are intentionally conservative;
# pass --input-json to set advanced or model-specific options.
IMAGE_MODEL_CATALOG: list[dict[str, Any]] = [
    {
        "alias": "minimax-h3-image", "name": "MiniMax H3 Image",
        "model": "minimax-h3/text-to-image", "price": "$0.0025 / image", "sort_price": 0.0025,
        "defaults": {"aspect_ratio": "auto", "resolution": "2K", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "docs": "https://docs.kie.ai/market/minimax-h3/text-to-image",
    },
    {
        "alias": "kling-image-4", "name": "Kling Image 4.0",
        "model": "kling-4-0/image", "price": "Varies by resolution (2K/4K/8K)", "sort_price": 999,
        "defaults": {"resolution": "2k", "aspect_ratio": "auto", "count": 1, "mode": "default"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "resolution_case": "lower",
        "source_field": "image_urls", "count_field": "count", "count_range": (1, 10),
        "resolution_values": ("2K", "4K", "8K"),
        "docs": "https://docs.kie.ai/market/kling-4-0/image",
    },
    {
        "alias": "seedream-5-pro", "name": "Seedream 5.0 Pro",
        "model": "seedream/5-pro-text-to-image", "price": "$0.0025 / image", "sort_price": 0.0025,
        "defaults": {"aspect_ratio": "1:1", "quality": "basic", "output_format": "png", "nsfw_checker": False},
        "aspect_field": "aspect_ratio", "format_field": "output_format", "supports_nsfw": True,
        "docs": "https://docs.kie.ai/market/seedream/5-pro-text-to-image",
    },
    {
        "alias": "qwen3", "name": "Qwen Image 3.0 Standard",
        "model": "qwen3/text-to-image", "price": "$0.0025 / image", "sort_price": 0.0025,
        "defaults": {"resolution": "1K", "image_size": "1:1", "output_format": "png", "prompt_extend": True, "nsfw_checker": False},
        "resolution_field": "resolution", "aspect_field": "image_size", "format_field": "output_format",
        "supports_seed": True, "supports_nsfw": True,
        "docs": "https://docs.kie.ai/market/qwen3/text-to-image",
    },
    {
        "alias": "qwen3-pro", "name": "Qwen Image 3.0 Pro",
        "model": "qwen3/pro-text-to-image", "price": "$0.0025 / image", "sort_price": 0.0025,
        "defaults": {"resolution": "1K", "image_size": "1:1", "output_format": "png", "prompt_extend": True, "nsfw_checker": False},
        "resolution_field": "resolution", "aspect_field": "image_size", "format_field": "output_format",
        "supports_seed": True, "supports_nsfw": True,
        "docs": "https://docs.kie.ai/market/qwen3-pro/text-to-image",
    },
    {
        "alias": "zimage", "name": "Z-Image",
        "model": "z-image", "price": "$0.004 / image", "sort_price": 0.004,
        "defaults": {"aspect_ratio": "1:1", "nsfw_checker": True},
        "aspect_field": "aspect_ratio", "supports_nsfw": True,
        "docs": "https://docs.kie.ai/market/z-image/z-image",
    },
    {
        "alias": "seedream55", "name": "Seedream 5.5",
        "model": "seedream/5-5-text-to-image", "price": "$0.0072 / image", "sort_price": 0.0072,
        "defaults": {"aspect_ratio": "1:1", "size": "2K", "output_format": "png", "background": "auto", "nsfw_checker": False},
        "aspect_field": "aspect_ratio", "resolution_field": "size", "format_field": "output_format",
        "supports_background": True, "supports_transparent_background": True,
        "transparent_formats": ("png",),
        "docs": "https://docs.kie.ai/market/seedream/5-5-text-to-image",
    },
    {
        "alias": "flux3-klein", "name": "FLUX 3 Klein",
        "model": "flux-3/klein-text-to-image", "price": "$0.008 / image", "sort_price": 0.008,
        "defaults": {"aspect_ratio": "1:1", "resolution": "1K", "output_format": "png", "num_images": 1, "enhance_prompt": True},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "supports_enhance": True, "supports_seed": True, "count_field": "num_images",
        "docs": "https://docs.kie.ai/market/flux3/klein-text-to-image",
    },
    {
        "alias": "seedream5-flash", "name": "Seedream 5.0 Flash",
        "model": "seedream/5-flash-text-to-image", "price": "$0.0162 / image", "sort_price": 0.0162,
        "defaults": {"aspect_ratio": "1:1", "size": "2K", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "size", "format_field": "output_format",
        "docs": "https://docs.kie.ai/market/seedream/5-flash-text-to-image",
    },
    {
        "alias": "ideogram-v3", "name": "Ideogram V3",
        "model": "ideogram/v3-text-to-image", "price": "$0.0175 / image", "sort_price": 0.0175,
        "defaults": {"rendering_speed": "BALANCED", "style": "AUTO", "expand_prompt": True, "image_size": "square_hd"},
        "docs": "https://docs.kie.ai/market/ideogram/v3-text-to-image",
    },
    {
        "alias": "seedream3", "name": "Seedream 3.0",
        "model": "bytedance/seedream", "price": "$0.0175 / image", "sort_price": 0.0175,
        "defaults": {"image_size": "square_hd", "guidance_scale": 2.5},
        "docs": "https://docs.kie.ai/market/seedream/seedream",
    },
    {
        "alias": "nano-banana", "name": "Google Nano Banana",
        "model": "google/nano-banana", "price": "$0.02 / image", "sort_price": 0.02,
        "defaults": {"aspect_ratio": "1:1", "output_format": "png"},
        "aspect_field": "aspect_ratio", "format_field": "output_format", "source_field": "image_input",
        "docs": "https://docs.kie.ai/market/google/nano-banana",
    },
    {
        "alias": "nano-banana-2-lite", "name": "Google Nano Banana 2 Lite",
        "model": "nano-banana-2-lite", "price": "$0.02 / image", "sort_price": 0.02,
        "defaults": {"aspect_ratio": "auto", "resolution": "1K", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "source_field": "image_input", "docs": "https://docs.kie.ai/market/google/nano-banana-2-lite",
    },
    {
        "alias": "nano-banana-2-1", "name": "Google Nano Banana 2.1",
        "model": "nano-banana-2-1", "price": "$0.02 / image", "sort_price": 0.02,
        "defaults": {"image_input": [], "aspect_ratio": "auto", "resolution": "1K", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "source_field": "image_input", "docs": "https://docs.kie.ai/market/google/nanobanana-2-1",
    },
    {
        "alias": "nano-banana-3", "name": "Google Nano Banana 3",
        "model": "nano-banana-3", "price": "$0.02 / image", "sort_price": 0.02,
        "defaults": {"image_input": [], "aspect_ratio": "auto", "resolution": "1K", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "source_field": "image_input", "supports_background": True,
        "supports_transparent_background": True,
        "transparent_formats": ("png", "webp"),
        "docs": "https://docs.kie.ai/market/google/nano-banana-3",
    },
    {
        "alias": "qwen21", "name": "Qwen Image 2.1",
        "model": "qwen2-1/text-to-image", "price": "$0.02 / image", "sort_price": 0.02,
        "defaults": {"aspect_ratio": "1:1", "resolution": "1K", "background": "opaque", "output_format": "png", "enhance_prompt": True},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "supports_background": True, "supports_enhance": True,
        "docs": "https://docs.kie.ai/market/qwen2-1/text-to-image",
    },
    {
        "alias": "grok-image-2", "name": "Grok Imagine Image 2.0",
        "model": "grok-imagine-image-2-0/text-to-image", "price": "$0.02 / image", "sort_price": 0.02,
        "defaults": {"aspect_ratio": "1:1"}, "aspect_field": "aspect_ratio",
        "docs": "https://docs.kie.ai/market/grok-imagine-image-2-0/text-to-image",
    },
    {
        "alias": "gpt-image-1-5", "name": "GPT Image 1.5",
        "model": "gpt-image/1.5-text-to-image", "price": "$0.02 / image", "sort_price": 0.02,
        "defaults": {"aspect_ratio": "auto", "resolution": "1K"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution",
        "docs": "https://docs.kie.ai/market/gpt-image/1-5-text-to-image",
    },
    {
        "alias": "imagen4", "name": "Google Imagen 4",
        "model": "google/imagen4", "price": "$0.02 / request", "sort_price": 0.02,
        "defaults": {"aspect_ratio": "1:1", "negative_prompt": ""}, "aspect_field": "aspect_ratio",
        "docs": "https://docs.kie.ai/market/google/imagen4",
    },
    {
        "alias": "wan27-image", "name": "Wan 2.7 Image",
        "model": "wan/2-7-image", "price": "$0.024 / image", "sort_price": 0.024,
        "defaults": {"resolution": "2K", "n": 1}, "resolution_field": "resolution",
        "source_field": "input_urls", "docs": "https://docs.kie.ai/market/wan/2-7-image",
    },
    {
        "alias": "ideogram46-dev", "name": "Ideogram 4.6 Dev",
        "model": "ideogram/v4-6-dev-text-to-image", "price": "$0.025 / image", "sort_price": 0.025,
        "defaults": {"image_size": "auto", "enable_prompt_expansion": True},
        "supports_seed": True,
        "docs": "https://docs.kie.ai/market/ideogram/v4-6-dev-text-to-image",
    },
    {
        "alias": "flux-kontext-pro", "name": "FLUX.1 Kontext Pro",
        "model": "flux1-kontext", "price": "$0.025 / image (starting)", "sort_price": 0.025,
        "defaults": {"model": "flux-kontext-pro", "enable_translation": True, "aspect_ratio": "1:1", "output_format": "jpeg", "prompt_upsampling": False},
        "aspect_field": "aspect_ratio", "format_field": "output_format", "source_field": "input_image", "source_scalar": True,
        "docs": "https://docs.kie.ai/flux-kontext-api/generate-or-edit-image",
    },
    {
        "alias": "flux2-pro", "name": "FLUX 2 Pro",
        "model": "flux-2/pro-text-to-image", "price": "$0.025 / image", "sort_price": 0.025,
        "defaults": {"aspect_ratio": "1:1", "resolution": "1K", "nsfw_checker": False},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "supports_nsfw": True,
        "docs": "https://docs.kie.ai/market/flux2/pro-text-to-image",
    },
    {
        "alias": "gpt-image-2-6-economy", "name": "GPT Image 2.6 Economy",
        "model": "gpt-image-2-6/economy-text-to-image", "price": "$0.025 / image", "sort_price": 0.025,
        "defaults": {"aspect_ratio": "auto", "background": "auto", "output_format": "png"},
        "aspect_field": "aspect_ratio", "format_field": "output_format",
        "supports_background": True, "supports_transparent_background": True,
        "transparent_formats": ("png",), "fixed_resolution": "1K",
        "docs": "https://docs.kie.ai/market/gpt/gpt-image-2-6-economy-text-to-image",
    },
    {
        "alias": "seedream5-lite", "name": "Seedream 5.0 Lite",
        "model": "seedream/5-lite-text-to-image", "price": "$0.0275 / image", "sort_price": 0.0275,
        "defaults": {"aspect_ratio": "1:1", "size": "2K", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "size", "format_field": "output_format",
        "docs": "https://docs.kie.ai/market/seedream/5-lite-text-to-image",
    },
    {
        "alias": "qwen2", "name": "Qwen Image 2.0",
        "model": "qwen2/text-to-image", "price": "$0.028 / image", "sort_price": 0.028,
        "defaults": {"image_size": "16:9", "output_format": "png"},
        "aspect_field": "image_size", "format_field": "output_format",
        "docs": "https://docs.kie.ai/market/qwen2/text-to-image",
    },
    {
        "alias": "gpt-image-2", "name": "GPT Image 2",
        "model": "gpt-image-2-text-to-image", "price": "$0.03 / image", "sort_price": 0.03,
        "defaults": {"aspect_ratio": "auto"}, "aspect_field": "aspect_ratio",
        "docs": "https://docs.kie.ai/market/gpt/gpt-image-2-text-to-image",
    },
    {
        "alias": "gpt-image-2-5-flare", "name": "GPT Image 2.5 Flare",
        "model": "gpt-image-2-5-flare-text-to-image", "price": "$0.03 / image", "sort_price": 0.03,
        "defaults": {"aspect_ratio": "auto", "resolution": "1K", "background": "auto", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "supports_background": True, "supports_transparent_background": True,
        "transparent_formats": ("png",), "transparent_resolutions": ("1K",),
        "docs": "https://docs.kie.ai/market/gpt-image-2-5-flare-text-to-image",
    },
    {
        "alias": "gpt-image-2-5-sunburst", "name": "GPT Image 2.5 Sunburst",
        "model": "gpt-image-2-5-sunburst-text-to-image", "price": "$0.03 / image", "sort_price": 0.03,
        "defaults": {"aspect_ratio": "auto", "resolution": "1K", "background": "auto", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "supports_background": True, "supports_transparent_background": True,
        "transparent_formats": ("png",), "transparent_resolutions": ("1K",),
        "docs": "https://docs.kie.ai/market/gpt-image-2-5-sunburst-text-to-image",
    },
    {
        "alias": "seedream45", "name": "Seedream 4.5",
        "model": "seedream/4.5-text-to-image", "price": "$0.0325 / image", "sort_price": 0.0325,
        "defaults": {"aspect_ratio": "1:1", "size": "2K", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "size", "format_field": "output_format",
        "docs": "https://docs.kie.ai/market/seedream/4-5-text-to-image",
    },
    {
        "alias": "nano-banana-2", "name": "Google Nano Banana 2",
        "model": "nano-banana-2", "price": "$0.04 / image", "sort_price": 0.04,
        "defaults": {"image_input": [], "aspect_ratio": "auto", "resolution": "1K", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "source_field": "image_input", "docs": "https://docs.kie.ai/market/google/nano-banana-2",
    },
    {
        "alias": "wan27-image-pro", "name": "Wan 2.7 Image Pro",
        "model": "wan/2-7-image-pro", "price": "$0.06 / image", "sort_price": 0.06,
        "defaults": {"resolution": "2K", "n": 1}, "resolution_field": "resolution",
        "source_field": "input_urls", "docs": "https://docs.kie.ai/market/wan/2-7-image-pro",
    },
    {
        "alias": "flux2-flex", "name": "FLUX 2 Flex",
        "model": "flux-2/flex-text-to-image", "price": "$0.07 / image", "sort_price": 0.07,
        "defaults": {"aspect_ratio": "1:1", "resolution": "1K", "nsfw_checker": False},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "supports_nsfw": True,
        "docs": "https://docs.kie.ai/market/flux2/flex-text-to-image",
    },
    {
        "alias": "nano-banana-pro", "name": "Google Nano Banana Pro",
        "model": "nano-banana-pro", "price": "$0.09 / image", "sort_price": 0.09,
        "defaults": {"image_input": [], "aspect_ratio": "1:1", "resolution": "1K", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "source_field": "image_input", "docs": "https://docs.kie.ai/market/google/nano-banana-pro",
    },
    {
        "alias": "gpt-image-2-6-flare", "name": "GPT Image 2.6 Flare",
        "model": "gpt-image-2-6/flare-text-to-image", "price": "$0.18 / 1M tokens (usage-based)", "sort_price": 999,
        "defaults": {"aspect_ratio": "1:1", "resolution": "1K", "quality": "medium", "background": "auto", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "supports_background": True, "supports_transparent_background": True,
        "transparent_formats": ("png",), "transparent_resolutions": ("1K",),
        "supports_quality": True,
        "docs": "https://docs.kie.ai/market/gpt/gpt-image-2-6-flare-text-to-image",
    },
    {
        "alias": "gpt-image-2-6-sunburst", "name": "GPT Image 2.6 Sunburst",
        "model": "gpt-image-2-6/sunburst-text-to-image", "price": "$0.18 / 1M tokens (usage-based)", "sort_price": 999,
        "defaults": {"aspect_ratio": "1:1", "resolution": "1K", "quality": "medium", "background": "auto", "output_format": "png"},
        "aspect_field": "aspect_ratio", "resolution_field": "resolution", "format_field": "output_format",
        "supports_background": True, "supports_transparent_background": True,
        "transparent_formats": ("png",), "transparent_resolutions": ("1K",),
        "supports_quality": True,
        "docs": "https://docs.kie.ai/market/gpt/gpt-image-2-6-sunburst-text-to-image",
    },
]


TRANSPARENT_BACKGROUND_GUIDANCE = """
TRANSPARENT BACKGROUND INSTRUCTIONS FOR AI AGENTS

Intent detection:
- Treat requests such as transparent background, no background, background removed, isolated cut-out, sticker asset, logo asset, or product cut-out as a request for a genuinely transparent image background.
- Do not confuse a transparent BACKGROUND with a transparent/translucent SUBJECT (glass, acrylic, water, etc.). Only make the subject itself translucent when the user asks for that.

Model and API settings:
- Select a catalogue model explicitly marked as supporting transparent backgrounds. Verified aliases include seedream55, nano-banana-3, GPT Image 2.5 Flare/Sunburst, and all three GPT Image 2.6 variants: gpt-image-2-6-flare, gpt-image-2-6-sunburst, and gpt-image-2-6-economy.
- Set the API field background to "transparent". Prompt wording alone does not create an alpha channel.
- Set output_format to PNG unless the selected model's catalogue metadata explicitly permits another alpha-capable format. Never choose JPEG for transparent output.
- GPT Image 2.5 Flare/Sunburst and GPT Image 2.6 Flare/Sunburst support transparent output at 1K only. GPT Image 2.6 Economy is fixed at 1K and also supports transparent output.
- When a user's explicitly selected model is not marked as supporting transparency, do not silently claim it will produce alpha. Explain the limitation; only switch to a supported model when the user has not fixed the model.

Prompt-writing guidance:
- Describe the subject, composition, pose, materials, lighting, and desired crop clearly.
- Ask for the subject to be cleanly isolated with natural, well-defined edges and no surrounding scene or backdrop.
- Do not ask for a white/black/colored backdrop or a checkerboard pattern. A checkerboard is only a visual convention and is not transparency.
- Preserve useful subject details such as fine hair, glass edges, soft shadows, and semi-transparent edge detail where appropriate, while keeping the area outside the subject transparent.

Validation:
- Expect an image with a real alpha channel, not a flat image depicting a checkerboard.
- PNG is the safest output format. Verify the downloaded file's alpha channel before treating it as a production-ready transparent asset.
"""


def image_generation_guidance(model_or_alias: str = "") -> str:
    """Return AI-agent guidance, optionally tailored to one catalogue model."""
    config = find_image_model(model_or_alias) if model_or_alias else None
    if model_or_alias and config is None:
        return (
            f"Model '{model_or_alias}' tidak ada di katalog alias text-to-image. "
            "Gunakan kie_list_image_models untuk melihat alias, lalu periksa dokumentasi model mentah.\n\n"
            + TRANSPARENT_BACKGROUND_GUIDANCE
        )
    if config is None:
        return TRANSPARENT_BACKGROUND_GUIDANCE

    if config.get("supports_transparent_background"):
        formats = ", ".join(config.get("transparent_formats", ("png",)))
        resolutions = config.get("transparent_resolutions")
        fixed_resolution = config.get("fixed_resolution")
        if resolutions:
            resolution_note = " Resolusi yang diizinkan untuk transparansi: " + ", ".join(resolutions) + "."
        elif fixed_resolution:
            resolution_note = f" Resolusi model tetap: {fixed_resolution}."
        else:
            resolution_note = " Ikuti rentang resolusi model."
        capability = (
            f"Model {config['name']} ({config['alias']}) mendukung transparent background native. "
            f"API model ID: {config['model']}. Format alpha-capable yang diizinkan: {formats}."
            + resolution_note
        )
    else:
        capability = (
            f"Model {config['name']} ({config['alias']}) TIDAK ditandai mendukung alpha/transparent background "
            "di katalog lokal. Jangan mengirim background=transparent atau menjanjikan PNG transparan."
        )
    return capability + "\n\n" + TRANSPARENT_BACKGROUND_GUIDANCE


def find_image_model(model_or_alias: str) -> dict[str, Any] | None:
    """Resolve a short catalogue alias or an exact KIE image model ID."""
    needle = (model_or_alias or "").strip().lower()
    for item in IMAGE_MODEL_CATALOG:
        if needle in (item["alias"].lower(), item["model"].lower()):
            return item
    return None


def print_image_models() -> None:
    """Print the image catalogue sorted by KIE's listed starting price."""
    print("KIE.ai Text-to-Image models (starting prices, USD):")
    print(f"{'ALIAS':<25} {'FROM':<34} {'TRANSPARENT':<13} {'MODEL ID'}")
    print("-" * 112)
    for item in sorted(IMAGE_MODEL_CATALOG, key=lambda x: (x["sort_price"], x["name"].lower())):
        if item.get("supports_transparent_background"):
            transparent = "yes"
            if item.get("transparent_resolutions"):
                transparent += " (1K only)"
            elif item.get("fixed_resolution"):
                transparent += f" (fixed {item['fixed_resolution']})"
        else:
            transparent = "no"
        print(f"{item['alias']:<25} {item['price']:<34} {transparent:<18} {item['model']}")
    print("\nGunakan: python kie.py --model ALIAS --prompt \"...\"")
    print("Harga adalah tarif awal KIE; resolusi/varian dapat mengubah biaya.")
    print("Schema lengkap: buka URL dokumentasi model di https://docs.kie.ai/market")
    print("Daftar harga: https://kie.ai/pricing")
    print("Untuk transparansi: pilih model bertanda yes, lalu gunakan --background transparent --output-format png.")


def build_catalog_image_input(
    args: argparse.Namespace,
    model_config: dict[str, Any],
    key: str,
) -> tuple[str, dict[str, Any]]:
    """Build conservative image input for a catalogue alias, allowing JSON overrides."""
    input_data = dict(model_config.get("defaults") or {})
    if args.input_json:
        input_data.update(read_json_arg(args.input_json))

    if args.prompt is not None:
        input_data["prompt"] = args.prompt
    if not isinstance(input_data.get("prompt"), str) or not input_data["prompt"].strip():
        raise KieError(f"Model {model_config['alias']} membutuhkan --prompt atau prompt pada --input-json")

    aspect_field = model_config.get("aspect_field")
    if args.aspect:
        if not aspect_field:
            raise KieError(
                f"Model {model_config['alias']} tidak memiliki pemetaan --aspect bawaan. "
                "Atur field aspek di --input-json sesuai dokumentasi model."
            )
        input_data[aspect_field] = args.aspect

    resolution_field = model_config.get("resolution_field")
    if args.resolution:
        if not resolution_field:
            raise KieError(
                f"Model {model_config['alias']} tidak memiliki pemetaan --resolution bawaan. "
                "Atur resolusi di --input-json sesuai dokumentasi model."
            )
        selected_resolution = args.resolution
        allowed_resolutions = model_config.get("resolution_values")
        if allowed_resolutions and selected_resolution not in allowed_resolutions:
            raise KieError(
                f"Resolusi untuk {model_config['alias']} harus salah satu: "
                + ", ".join(allowed_resolutions)
            )
        if model_config.get("resolution_case") == "lower":
            selected_resolution = selected_resolution.lower()
        input_data[resolution_field] = selected_resolution

    format_field = model_config.get("format_field")
    if args.output_format:
        if not format_field:
            raise KieError(
                f"Model {model_config['alias']} tidak memiliki pemetaan --output-format bawaan. "
                "Atur output_format di --input-json sesuai dokumentasi model."
            )
        input_data[format_field] = args.output_format

    if args.background:
        if not model_config.get("supports_background"):
            raise KieError(f"Model {model_config['alias']} tidak mendukung pemetaan --background di katalog.")
        input_data["background"] = args.background

    # Transparent output needs an explicitly verified alpha-capable model and format.
    if str(input_data.get("background", "")).lower() == "transparent":
        if not model_config.get("supports_transparent_background"):
            raise KieError(
                f"Model {model_config['alias']} tidak ditandai mendukung transparent background/alpha channel. "
                "Pilih model yang bertanda TRANSPARENT=yes pada --list-image-models."
            )
        allowed_resolutions = model_config.get("transparent_resolutions")
        if allowed_resolutions:
            resolution_field = model_config.get("resolution_field")
            actual_resolution = input_data.get(resolution_field) if resolution_field else None
            if actual_resolution not in allowed_resolutions:
                raise KieError(
                    f"Transparent background untuk {model_config['alias']} hanya mendukung resolusi: "
                    + ", ".join(allowed_resolutions)
                )
        format_field = model_config.get("format_field")
        if not format_field:
            raise KieError(
                f"Model {model_config['alias']} tidak memiliki field format yang terpetakan; "
                "atur output_format di --input-json sesuai dokumentasi."
            )
        allowed_formats = tuple(x.lower() for x in model_config.get("transparent_formats", ("png",)))
        actual_format = str(input_data.get(format_field, "png")).lower()
        if actual_format not in allowed_formats:
            raise KieError(
                f"Transparent background untuk {model_config['alias']} memerlukan format "
                + "/".join(allowed_formats)
                + f"; format yang dipilih: {actual_format}."
            )
        input_data[format_field] = actual_format

    if args.quality:
        if not model_config.get("supports_quality"):
            raise KieError(f"Model {model_config['alias']} tidak mendukung pemetaan --quality di katalog.")
        input_data["quality"] = args.quality
    if args.seed is not None:
        if not model_config.get("supports_seed"):
            raise KieError(f"Model {model_config['alias']} tidak mendukung --seed lewat katalog. Gunakan --input-json jika skema model menyediakan seed.")
        input_data["seed"] = args.seed
    if args.nsfw_checker:
        if not model_config.get("supports_nsfw"):
            raise KieError(f"Model {model_config['alias']} tidak mendukung --nsfw-checker lewat katalog.")
        input_data["nsfw_checker"] = True
    if args.num_images is not None:
        count_field = model_config.get("count_field")
        if not count_field:
            raise KieError(f"Model {model_config['alias']} tidak memiliki parameter jumlah output pada katalog.")
        minimum, maximum = model_config.get("count_range", (1, 4))
        if model_config.get("alias") == "kling-image-4":
            minimum, maximum = ((2, 10) if input_data.get("mode") == "series" else (1, 9))
        if not minimum <= args.num_images <= maximum:
            raise KieError(f"--num-images untuk {model_config['alias']} harus {minimum}-{maximum}.")
        input_data[count_field] = args.num_images
    if args.no_enhance:
        if not model_config.get("supports_enhance"):
            raise KieError(f"Model {model_config['alias']} tidak mendukung --no-enhance di katalog.")
        input_data["enhance_prompt"] = False

    if args.source:
        source_field = args.source_field or model_config.get("source_field")
        if not source_field:
            raise KieError(
                f"Model {model_config['alias']} ditampilkan sebagai endpoint text-to-image dan tidak punya "
                "field --source bawaan. Gunakan endpoint image-to-image yang sesuai atau atur lewat --input-json."
            )
        uploaded = [upload_file(file_path, key) for file_path in args.source]
        current = input_data.get(source_field)
        if model_config.get("source_scalar"):
            if len(uploaded) != 1:
                raise KieError(f"Model {model_config['alias']} hanya menerima satu file lewat --source")
            input_data[source_field] = uploaded[0]
        elif current is None:
            input_data[source_field] = uploaded
        elif isinstance(current, list):
            input_data[source_field] = current + uploaded
        else:
            raise KieError(f"Field {source_field} pada --input-json harus berupa array untuk --source")

    return str(model_config["model"]), input_data

ASPECTS_GENERAL = [
    "1:1", "4:3", "3:4", "3:2", "2:3", "16:9", "9:16", "21:9", "9:21"
]
GPT25_ASPECTS = [
    "auto", "1:1", "2:1", "1:2", "3:1", "1:3", "3:2", "2:3",
    "4:3", "3:4", "5:4", "4:5", "16:9", "9:16", "21:9", "9:21",
    "27:16", "16:27", "9:8", "8:9"
]
GPT26_ASPECTS = [
    "auto", "1:1", "3:2", "2:3", "4:3", "3:4", "5:4", "4:5",
    "16:9", "9:16", "2:1", "1:2", "21:9", "9:21", "3:1", "1:3"
]
GPT26_ECONOMY_ASPECTS = ["auto", "1:1", "16:9", "9:16", "3:2", "2:3", "21:9", "4:3"]


class KieError(RuntimeError):
    pass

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
        raise KieError("Daftar ekstensi gambar kosong.")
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
            raise KieError(f"File gambar tidak ditemukan: {path}")
        if path.suffix.lower() not in allowed:
            raise KieError(f"Ekstensi gambar tidak didukung: {path.name} (diizinkan: {', '.join(sorted(allowed))})")
        found.append(path.resolve())

    if folder:
        root = Path(folder).expanduser()
        if not root.exists() or not root.is_dir():
            raise KieError(f"Folder gambar tidak ditemukan/bukan direktori: {root}")
        iterator = root.rglob("*") if recursive else root.glob("*")
        found.extend(p.resolve() for p in iterator if p.is_file() and p.suffix.lower() in allowed)

    # De-duplicate overlapping --image and --folder inputs, retaining sorted order.
    unique = {str(p): p for p in found}
    result = [unique[k] for k in sorted(unique, key=lambda x: x.lower())]
    if not result:
        raise KieError("Tidak ada foto yang cocok. Ekstensi yang didukung: " + ", ".join(sorted(allowed)))
    if max_images < 1:
        raise KieError("max_images minimal 1.")
    if len(result) > max_images:
        raise KieError(
            f"Ditemukan {len(result)} gambar, melewati batas max_images={max_images}. "
            "Naikkan --max-images secara eksplisit atau bagi folder menjadi beberapa batch."
        )
    return result


def read_local_image(path: str | Path, max_bytes: int = MAX_LOCAL_IMAGE_BYTES) -> dict[str, str]:
    """Return a Base64 data URL and metadata for one local image."""
    import base64

    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise KieError(f"File gambar tidak ditemukan: {file_path}")
    size = file_path.stat().st_size
    if size <= 0:
        raise KieError(f"File gambar kosong: {file_path}")
    if size > max_bytes:
        raise KieError(
            f"Gambar {file_path.name} berukuran {size / (1024 * 1024):.1f} MiB; "
            f"batas script {max_bytes / (1024 * 1024):.0f} MiB. Resize/kompresi gambar terlebih dahulu."
        )
    mime = mimetypes.guess_type(file_path.name)[0] or ""
    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in ALLOWED_IMAGE_MIME_TYPES:
        raise KieError(f"Format gambar {mime or file_path.suffix} tidak didukung: {file_path}")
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
            raise KieError("--analysis-output harus berakhiran .json atau .csv.")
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
        raise KieError("Content pesan user harus string atau array content untuk input gambar.")

    if protocol == "openai-responses":
        content.append({"type": "input_image", "image_url": image["data_url"], "detail": image_detail})
    elif protocol == "anthropic":
        # Claude Messages uses base64 source blocks instead of OpenAI image_url.
        if int(image["size_bytes"]) > 5 * 1024 * 1024:
            raise KieError("Untuk protokol Anthropic, batasi tiap gambar hingga 5 MiB; kompresi gambar terlebih dahulu.")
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
        raise KieError(f"Protocol tidak mendukung image input: {protocol}")
    message["content"] = content
    return result


def log(message: str) -> None:
    print(message, flush=True)


def read_json_arg(value: str) -> dict[str, Any]:
    """Read JSON from a filename, or parse an inline JSON object."""
    # Detect inline JSON before constructing/checking a filesystem path; long JSON
    # strings can otherwise trigger Windows' filename-length error.
    stripped = value.lstrip()
    if stripped.startswith("{"):
        try:
            obj = json.loads(value)
        except json.JSONDecodeError as exc:
            raise KieError(f"JSON inline tidak valid: {exc}") from exc
    else:
        candidate = Path(value)
        try:
            is_file = candidate.is_file()
        except OSError:
            is_file = False
        if is_file:
            try:
                obj = json.loads(candidate.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError) as exc:
                raise KieError(f"Tidak bisa membaca JSON {candidate}: {exc}") from exc
        else:
            try:
                obj = json.loads(value)
            except json.JSONDecodeError as exc:
                raise KieError(
                    "--input-json harus berupa path file JSON atau JSON inline yang valid. "
                    f"Detail: {exc}"
                ) from exc
    if not isinstance(obj, dict):
        raise KieError("Isi --input-json harus berupa object JSON (dict), bukan array/string.")
    # Allow either the raw input object or a full createTask body containing input.
    if isinstance(obj.get("input"), dict):
        return obj["input"]
    return obj


def api_key(args: argparse.Namespace) -> str:
    key = args.api_key or os.environ.get("KIE_API_KEY")
    if not key:
        raise KieError(
            "KIE_API_KEY tidak ditemukan. Windows: setx KIE_API_KEY \"API_KEY_ANDA\" "
            "lalu buka terminal baru; atau gunakan --api-key."
        )
    return key.strip()


def json_response(response: requests.Response, action: str) -> dict[str, Any]:
    try:
        payload = response.json()
    except ValueError as exc:
        sample = (response.text or "")[:1000]
        raise KieError(f"{action}: respons bukan JSON (HTTP {response.status_code}): {sample}") from exc

    # KIE commonly reports API errors in JSON while HTTP status remains 200.
    code = payload.get("code") if isinstance(payload, dict) else None
    if response.status_code >= 400:
        raise KieError(f"{action}: HTTP {response.status_code}: {payload}")
    if code is not None and code != 200:
        hints = {
            400: "parameter/request tidak valid",
            401: "API key salah atau tidak memiliki izin",
            402: "kredit tidak cukup",
            422: "parameter tidak valid atau task tidak ditemukan",
            429: "rate limit terlampaui; coba lagi nanti",
            433: "limit penggunaan sub-key terlampaui",
            455: "layanan sedang maintenance",
            500: "server error KIE",
        }
        raise KieError(
            f"{action} gagal [code={code}]: {payload.get('msg', '')} "
            f"{hints.get(code, '')}".strip()
        )
    if not isinstance(payload, dict):
        raise KieError(f"{action}: bentuk respons tidak sesuai: {payload!r}")
    return payload


# ---------------------------------------------------------------------------
# Live KIE catalogue, pricing and availability checks.
# Official CLI reference: https://kie.ai/cli
# - Model catalogue: GET /api/v1/models (public catalogue or authenticated)
# - Live pricing: official `kie-cli.mjs price [keyword] --json` command.
#   We deliberately do not invent a public pricing REST endpoint.
# ---------------------------------------------------------------------------
KIE_MODELS_URL = f"{API_BASE}/api/v1/models"
KIE_MODEL_SCHEMA_BASE = f"{API_BASE}/api/v1/models/"
KIE_PRICING_PAGE_URL = "https://kie.ai/pricing?lang=en"
KIE_OFFICIAL_CLI_URL = "https://kie.ai/cli/kie-cli.mjs"
KIE_CREDIT_URL = f"{API_BASE}/api/v1/chat/credit"


def _mapping_list_candidates(node: Any, depth: int = 0) -> list[dict[str, Any]]:
    """Find likely model arrays in inconsistent API response envelopes."""
    if depth > 6:
        return []
    if isinstance(node, list):
        dicts = [x for x in node if isinstance(x, dict)]
        if dicts and any(
            any(k in x for k in ("id", "model", "model_id", "modelId", "slug", "name", "title"))
            for x in dicts
        ):
            return dicts
        for item in node:
            found = _mapping_list_candidates(item, depth + 1)
            if found:
                return found
    elif isinstance(node, dict):
        preferred = ("models", "items", "list", "records", "data", "result")
        for key in preferred:
            if key in node:
                found = _mapping_list_candidates(node[key], depth + 1)
                if found:
                    return found
        for value in node.values():
            if isinstance(value, (dict, list)):
                found = _mapping_list_candidates(value, depth + 1)
                if found:
                    return found
    return []


def _normalise_model_record(record: dict[str, Any]) -> dict[str, Any]:
    """Map common KIE catalog field spellings to a stable local record."""
    model_id = next((record.get(k) for k in ("model_id", "modelId", "id", "model", "slug", "key") if record.get(k) is not None), "")
    name = next((record.get(k) for k in ("name", "title", "display_name", "displayName", "model_name") if record.get(k) is not None), model_id)
    provider = next((record.get(k) for k in ("provider", "vendor", "company", "publisher") if record.get(k) is not None), "")
    task = next((record.get(k) for k in ("task", "type", "category", "media_type", "mediaType") if record.get(k) is not None), "")
    return {
        "model_id": str(model_id or ""),
        "name": str(name or model_id or "Unknown model"),
        "provider": str(provider or ""),
        "task": str(task or ""),
        "description": str(record.get("description") or record.get("summary") or ""),
        "raw": record,
    }


def fetch_live_models(api_key: str = "", task: str = "", provider: str = "", query: str = "", timeout: int = 30) -> list[dict[str, Any]]:
    """Fetch current models from KIE's documented live model-list endpoint."""
    headers = {"Accept": "application/json", "User-Agent": "kie-python-client/1.0"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    response = requests.get(KIE_MODELS_URL, headers=headers, timeout=timeout)
    try:
        payload = response.json()
    except ValueError as exc:
        raise KieError(f"KIE model catalogue returned non-JSON HTTP {response.status_code}: {(response.text or '')[:500]}") from exc
    if response.status_code >= 400:
        raise KieError(f"KIE model catalogue HTTP {response.status_code}: {payload}")
    if isinstance(payload, dict) and payload.get("code") not in (None, 200, "200"):
        raise KieError(f"KIE model catalogue error: {payload.get('msg') or payload}")
    raw_models = _mapping_list_candidates(payload)
    if not raw_models:
        raise KieError("Tidak dapat menemukan array model pada respons /api/v1/models. Simpan respons mentah untuk pemeriksaan: " + json.dumps(payload, ensure_ascii=False)[:1200])
    models = [_normalise_model_record(item) for item in raw_models]
    models = [m for m in models if m["model_id"] or m["name"]]
    if task:
        needle = task.casefold()
        models = [m for m in models if needle in (m["task"] + " " + m["description"] + " " + m["name"]).casefold()]
    if provider:
        needle = provider.casefold()
        models = [m for m in models if needle in m["provider"].casefold()]
    if query:
        needle = query.casefold()
        models = [m for m in models if needle in " ".join((m["model_id"], m["name"], m["provider"], m["task"], m["description"])).casefold()]
    # Keep raw API order; only remove exact duplicate model IDs.
    unique: dict[str, dict[str, Any]] = {}
    for model in models:
        unique[model["model_id"] or model["name"]] = model
    return list(unique.values())


class _PricingHTMLParser(HTMLParser):
    """Small standard-library parser for server-rendered pricing table rows."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self.text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if not text:
            return
        self.text_parts.append(text)
        if self._cell is not None:
            self._cell.append(text)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(" ".join(self._cell).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None
            self._cell = None


def _extract_json_from_cli_output(output: str) -> Any:
    """Parse JSON even if a CLI prints a short status line before it."""
    stripped = output.strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    starts = [i for i in (stripped.find("{"), stripped.find("[")) if i >= 0]
    for start in sorted(starts):
        try:
            return json.loads(stripped[start:])
        except json.JSONDecodeError:
            continue
    raise KieError("Output kie-cli.mjs --json bukan JSON yang dapat dibaca: " + stripped[:800])


def _find_official_cli(explicit_path: str = "") -> Path | None:
    candidates = [explicit_path, os.environ.get("KIE_CLI_PATH", ""), str(Path(__file__).resolve().with_name("kie-cli.mjs"))]
    for candidate in candidates:
        if candidate:
            path = Path(candidate).expanduser()
            if path.is_file():
                return path.resolve()
    return None


def _run_official_price_cli(keyword: str = "", cli_path: str = "", timeout: int = 60) -> Any:
    """Use KIE's own published price command when kie-cli.mjs is installed locally."""
    path = _find_official_cli(cli_path)
    if not path:
        return None
    node = shutil.which("node")
    if not node:
        raise KieError("kie-cli.mjs ditemukan tetapi Node.js tidak tersedia di PATH.")
    command = [node, str(path), "price"]
    if keyword:
        command.append(keyword)
    command.append("--json")
    completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    if completed.returncode != 0:
        message = (completed.stderr or completed.stdout or "perintah price gagal").strip()
        raise KieError(f"KIE official price command gagal (exit {completed.returncode}): {message[:1000]}")
    return _extract_json_from_cli_output(completed.stdout)


def _parse_pricing_html(html: str) -> list[dict[str, Any]]:
    parser = _PricingHTMLParser()
    parser.feed(html)
    usd_re = re.compile(r"(?:from\s*)?\$\s*([0-9]+(?:\.[0-9]+)?)", re.I)
    credits_re = re.compile(r"(?:from\s*)?([0-9]+(?:\.[0-9]+)?)\s*credits?", re.I)
    results: list[dict[str, Any]] = []
    for cells in parser.rows:
        joined = " | ".join(cells)
        usd = usd_re.search(joined)
        if not usd or not cells:
            continue
        model_name = cells[0].strip()
        if not model_name or model_name.casefold() in {"model", "models", "api pricing by model"}:
            continue
        credits = credits_re.search(joined)
        if not credits and len(cells) > 2:
            # Pricing table headings carry the unit, while the row cell often
            # contains only e.g. "from 14 per image".
            credits = re.search(r"(?:from\s*)?([0-9]+(?:\.[0-9]+)?)", cells[2], re.I)
        options = re.search(r"\b([0-9]+)\s*(?:price\s*)?options?\b", joined, re.I)
        if not options and len(cells) > 3:
            options = re.fullmatch(r"\s*([0-9]+)\s*", cells[3])
        results.append({
            "model": model_name,
            "usd_from": float(usd.group(1)),
            "credits_from": float(credits.group(1)) if credits else None,
            "price_options": int(options.group(1)) if options else None,
            "source": KIE_PRICING_PAGE_URL,
        })
    # De-duplicate while preserving order; some page layouts repeat mobile/desktop tables.
    dedup: dict[str, dict[str, Any]] = {}
    for item in results:
        dedup[item["model"].casefold()] = item
    return list(dedup.values())


def fetch_live_prices(keyword: str = "", cli_path: str = "", timeout: int = 45) -> Any:
    """Get live prices via KIE's official CLI, or parse the public pricing table as fallback."""
    cli_data = _run_official_price_cli(keyword=keyword, cli_path=cli_path, timeout=timeout)
    if cli_data is not None:
        return cli_data
    response = requests.get(KIE_PRICING_PAGE_URL, headers={"User-Agent": "Mozilla/5.0 (compatible; KIE-Python-Price-Check/1.0)"}, timeout=timeout)
    response.raise_for_status()
    records = _parse_pricing_html(response.text)
    if keyword:
        needle = keyword.casefold()
        records = [r for r in records if needle in r["model"].casefold()]
    if not records:
        raise KieError(
            "Tidak bisa membaca tabel harga langsung dari halaman pricing. "
            "Untuk hasil paling akurat, unduh kie-cli.mjs resmi ke folder yang sama dengan kie.py "
            f"({KIE_OFFICIAL_CLI_URL}) atau atur KIE_CLI_PATH. Lalu jalankan --live-prices."
        )
    return records


def fetch_model_schema(model_id: str, api_key: str = "", timeout: int = 30) -> Any:
    """Fetch official live model input schema for an exact KIE model id/slug."""
    if not model_id.strip():
        raise KieError("Model ID/slug kosong.")
    url = KIE_MODEL_SCHEMA_BASE + quote(model_id.strip().strip("/"), safe="/-_.") + "/schema"
    headers = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    response = requests.get(url, headers=headers, timeout=timeout)
    try:
        payload = response.json()
    except ValueError as exc:
        raise KieError(f"Schema API returned non-JSON HTTP {response.status_code}: {(response.text or '')[:500]}") from exc
    if response.status_code >= 400:
        raise KieError(f"Schema model '{model_id}' tidak tersedia / HTTP {response.status_code}: {payload}")
    return payload


def check_live_model(model_name: str, api_key: str = "", timeout: int = 30) -> tuple[bool, list[dict[str, Any]]]:
    """Check whether a model name or ID appears in KIE's current model catalogue."""
    models = fetch_live_models(api_key=api_key, timeout=timeout)
    needle = model_name.casefold().strip()
    exact = [m for m in models if needle in (m["model_id"].casefold(), m["name"].casefold())]
    matches = exact or [m for m in models if needle in (m["model_id"] + " " + m["name"]).casefold()]
    return bool(matches), matches


def _write_catalog_export(data: Any, output_path: str) -> str:
    target = Path(output_path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.suffix.lower() == ".csv":
        if isinstance(data, dict):
            rows = data.get("data") if isinstance(data.get("data"), list) else None
            if rows is None:
                rows = data.get("models") if isinstance(data.get("models"), list) else None
            if rows is None:
                rows = [data]
        elif isinstance(data, list):
            rows = data
        else:
            rows = [{"value": data}]
        flattened = []
        for row in rows:
            if isinstance(row, dict):
                flat = {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v) for k, v in row.items() if k != "raw"}
                flattened.append(flat)
            else:
                flattened.append({"value": row})
        fieldnames = sorted({key for row in flattened for key in row})
        with target.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames or ["value"])
            writer.writeheader()
            writer.writerows(flattened)
    else:
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(target.resolve())


def print_live_models(models: list[dict[str, Any]], as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(models, ensure_ascii=False, indent=2))
        return
    print(f"KIE live model catalogue: {len(models)} model(s)")
    print(f"{'MODEL ID':<42} {'NAME':<32} {'PROVIDER':<18} TASK")
    print("-" * 112)
    for model in models:
        print(f"{model['model_id'][:41]:<42} {model['name'][:31]:<32} {model['provider'][:17]:<18} {model['task']}")
    print("\nSumber: GET https://api.kie.ai/api/v1/models | https://kie.ai/cli")


def print_live_prices(data: Any, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    records = data if isinstance(data, list) else _mapping_list_candidates(data)
    if not records:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    rows = []
    for item in records:
        if not isinstance(item, dict):
            continue
        name = item.get("model") or item.get("name") or item.get("model_id") or item.get("id") or "?"
        usd = item.get("usd_from", item.get("usd", item.get("price_usd", item.get("price", ""))))
        credits = item.get("credits_from", item.get("credits", item.get("price_credits", "")))
        options = item.get("price_options", item.get("options", ""))
        rows.append((str(name), str(usd), str(credits), str(options)))
    if not rows:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    print("KIE live model pricing")
    print(f"{'MODEL':<42} {'USD FROM':<18} {'CREDITS FROM':<18} OPTIONS")
    print("-" * 94)
    for name, usd, credits, options in rows:
        if usd and usd != "":
            usd_text = usd if str(usd).startswith("$") else f"${usd}"
        else:
            usd_text = "-"
        print(f"{name[:41]:<42} {usd_text:<18} {credits or '-':<18} {options or '-'}")
    print("\nHarga live KIE; unit penagihan mengikuti model. Detail opsi: https://kie.ai/pricing")


def fetch_credit_balance(api_key: str, timeout: int = 30) -> Any:
    if not api_key:
        raise KieError("Pengecekan saldo memerlukan KIE_API_KEY.")
    response = requests.get(KIE_CREDIT_URL, headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"}, timeout=timeout)
    try:
        payload = response.json()
    except ValueError as exc:
        raise KieError(f"Credit API returned non-JSON HTTP {response.status_code}: {(response.text or '')[:500]}") from exc
    if response.status_code >= 400:
        raise KieError(f"Credit API HTTP {response.status_code}: {payload}")
    if isinstance(payload, dict) and payload.get("code") not in (None, 200, "200"):
        raise KieError(f"Credit API error: {payload.get('msg') or payload}")
    return payload


def upload_file(path_text: str, key: str) -> str:
    path = Path(path_text).expanduser()
    if not path.is_file():
        raise KieError(f"File untuk upload tidak ditemukan: {path_text}")

    # File Stream Upload supports images, videos, and documents. Do not impose
    # the old image scripts' 30 MB limit on video/reference models.
    original_name = path.name
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", original_name).strip(".-") or "upload.bin"
    remote_name = f"{uuid.uuid4().hex[:10]}-{safe_name}"
    mime = mimetypes.guess_type(original_name)[0] or "application/octet-stream"

    log(f"  upload: {path} ({path.stat().st_size / (1024 * 1024):.2f} MB)")
    with path.open("rb") as fh:
        response = requests.post(
            UPLOAD_URL,
            headers={"Authorization": f"Bearer {key}"},
            files={"file": (remote_name, fh, mime)},
            data={"uploadPath": "kie-universal-assets", "fileName": remote_name},
            timeout=(30, 600),
        )
    payload = json_response(response, f"Upload {path}")
    if payload.get("success") is False:
        raise KieError(f"Upload gagal untuk {path}: {payload.get('msg', payload)}")
    data = payload.get("data") or {}
    url = data.get("downloadUrl") or data.get("url")
    if not url:
        raise KieError(f"Upload berhasil tetapi downloadUrl tidak ditemukan: {payload}")
    log(f"  uploaded: {path} -> {url}")
    return str(url)


def resolve_music_action(action_or_model: str) -> tuple[str, str]:
    """Resolve a Music API action alias or accept a full ai-music-api model ID."""
    value = (action_or_model or "").strip()
    if not value:
        raise KieError("Music action kosong. Gunakan --list-music-actions.")
    needle = value.lower()
    for action, config in MUSIC_API_ACTIONS.items():
        if needle in (action.lower(), config["model"].lower()):
            return action, str(config["model"])
    if needle.startswith("ai-music-api/"):
        # Permit new KIE Music API model IDs that are not yet in the local alias list.
        return needle.split("/", 1)[1], value
    raise KieError(
        f"Music action/model tidak dikenal: {value}. Gunakan --list-music-actions "
        "atau berikan model ID ai-music-api/<model>."
    )


def print_music_actions() -> None:
    print("KIE.ai Music API actions (current documentation; indicative prices in USD):")
    print(f"{'ACTION':<27} {'PRICE':<28} {'MODEL ID'}")
    print("-" * 112)
    for action, item in MUSIC_API_ACTIONS.items():
        print(f"{action:<27} {item['price']:<28} {item['model']}")
    print("\nDocs: https://kie.ai/music-api")
    print("Use --music-action ACTION --input-json input.json for model-specific parameters.")
    print("For local files use --source FILE; for arbitrary fields use @file:PATH in JSON.")


def upload_music_audio(path_text: str, key: str) -> str:
    """Validate a local music/voice input and upload it using KIE File Upload API."""
    path = Path(path_text).expanduser()
    if not path.is_file():
        raise KieError(f"File audio untuk upload tidak ditemukan: {path_text}")
    if path.suffix.lower() not in MUSIC_AUDIO_EXTENSIONS:
        raise KieError(
            f"Format audio tidak didukung: {path.name}. Format yang diterima: "
            + ", ".join(sorted(MUSIC_AUDIO_EXTENSIONS))
        )
    size = path.stat().st_size
    if size <= 0:
        raise KieError(f"File audio kosong: {path}")
    if size > MUSIC_AUDIO_MAX_BYTES:
        raise KieError(
            f"File audio {size / (1024 * 1024):.1f} MiB melebihi batas upload audio "
            f"lokal script sebesar {MUSIC_AUDIO_MAX_BYTES / (1024 * 1024):.0f} MiB."
        )
    return upload_file(str(path), key)


def build_music_input(
    action: str,
    input_json: str = "",
    prompt: str = "",
    source_files: list[str] | None = None,
    source_field: str = "",
    key: str = "",
    music_model: str = "V6",
) -> tuple[str, dict[str, Any]]:
    """Build Music API input, upload local source files and preserve JSON overrides."""
    action_key, model_id = resolve_music_action(action)
    input_data: dict[str, Any]
    if input_json:
        input_data = read_json_arg(input_json)
    else:
        input_data = {}

    # Apply safe defaults even when the caller supplies a partial JSON object.
    # Explicit values in input_json always take precedence.
    if action_key == "generate":
        input_data.setdefault("custom_mode", False)
        input_data.setdefault("instrumental", False)
        input_data.setdefault("model", music_model)
    elif action_key in {"sounds", "upload-and-cover-audio", "upload-and-extend-audio", "add-vocals", "add-instrumental", "mashup"}:
        input_data.setdefault("model", music_model)
    elif action_key == "speech":
        input_data.setdefault("customMode", False)

    if prompt:
        if action_key == "boost-music-style":
            prompt_field = "content"
        elif action_key == "speech" and input_data.get("customMode") is True:
            prompt_field = "script"
        elif action_key == "generate" and input_data.get("custom_mode") is True:
            prompt_field = "lyrics"
        else:
            prompt_field = "prompt"
        input_data[prompt_field] = prompt

    # Make the simple CLI --prompt path satisfy Generate Music's required
    # content fields while retaining prompt for automatic lyric guidance.
    if action_key == "generate":
        has_content = any(input_data.get(k) for k in ("style", "lyrics", "negative_tags", "image_urls", "video_urls", "audio_urls", "midi_urls"))
        if not has_content and input_data.get("prompt"):
            if input_data.get("custom_mode") is True:
                input_data["lyrics"] = input_data["prompt"]
                has_content = True
            else:
                input_data["style"] = input_data["prompt"]
                has_content = True
        if input_data.get("custom_mode") is True:
            if not input_data.get("title"):
                raise KieError("Music generate custom_mode=true membutuhkan 'title'. Tambahkan title di --input-json.")
            if not any(input_data.get(k) for k in ("style", "lyrics", "negative_tags")):
                raise KieError("Music generate custom_mode=true membutuhkan salah satu field style, lyrics, atau negative_tags.")
        elif not has_content:
            raise KieError("Music generate custom_mode=false membutuhkan style/lyrics atau reference URL (image_urls, video_urls, audio_urls, midi_urls). Gunakan --prompt atau --input-json.")

    paths = source_files or []
    if paths:
        default_field = MUSIC_SOURCE_FIELDS.get(action_key, "")
        field = source_field or default_field
        if not field:
            raise KieError(
                f"--source belum punya pemetaan otomatis untuk action '{action_key}'. "
                "Tentukan --source-field (mis. audio_urls, image_urls, video_urls, midi_urls) "
                "atau gunakan @file:PATH di --input-json."
            )
        uploaded: list[str] = []
        for local_path in paths:
            if field in {"upload_url", "upload_url_list", "voice_url", "verify_url", "audio_url"}:
                uploaded.append(upload_music_audio(local_path, key))
            else:
                uploaded.append(upload_file(local_path, key))
        current = input_data.get(field)
        if field in MUSIC_LIST_FIELDS or field == "upload_url_list":
            if current is None:
                input_data[field] = uploaded
            elif isinstance(current, list):
                input_data[field] = current + uploaded
            else:
                raise KieError(f"Field '{field}' pada --input-json harus berupa array/list.")
        else:
            if len(uploaded) != 1:
                raise KieError(f"Field '{field}' menerima satu file; jumlah --source yang diberikan: {len(uploaded)}.")
            if current not in (None, ""):
                raise KieError(
                    f"Field '{field}' sudah diisi di --input-json. Hapus field tersebut atau jangan gunakan --source."
                )
            input_data[field] = uploaded[0]

    # Resolve any additional @file:C:\\path or @file:/path placeholders in any field.
    input_data = resolve_file_placeholders(input_data, key, {})
    return model_id, input_data


def _find_nested_key(value: Any, wanted: str) -> Any:
    wanted_norm = re.sub(r"[^a-z0-9]", "", wanted.lower())
    if isinstance(value, dict):
        for key, item in value.items():
            if re.sub(r"[^a-z0-9]", "", str(key).lower()) == wanted_norm:
                return item
        for item in value.values():
            found = _find_nested_key(item, wanted)
            if found is not None:
                return found
    elif isinstance(value, list):
        for item in value:
            found = _find_nested_key(item, wanted)
            if found is not None:
                return found
    return None


def _post_music_task_direct(key: str, model: str, input_data: dict[str, Any], callback_url: str | None) -> dict[str, Any]:
    body: dict[str, Any] = {"model": model, "input": input_data}
    if callback_url:
        body["callBackUrl"] = callback_url
    response = requests.post(
        CREATE_URL,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json=body,
        timeout=(30, 120),
    )
    return json_response(response, f"Music API {model}")


def poll_validation_phrase(key: str, task_id: str, timeout_seconds: int, initial_interval: float) -> dict[str, Any]:
    """Stop once verify_phrase_text appears; validation tasks wait for user recording."""
    started = time.monotonic()
    interval = max(1.0, initial_interval)
    last_state = ""
    while True:
        elapsed = time.monotonic() - started
        if elapsed > timeout_seconds:
            raise KieError(
                f"Timeout menunggu validation phrase untuk task {task_id}; state terakhir={last_state or 'unknown'}. "
                "Gunakan callBackUrl atau periksa task lagi nanti."
            )
        response = requests.get(
            STATUS_URL,
            headers={"Authorization": f"Bearer {key}"},
            params={"taskId": task_id},
            timeout=(30, 90),
        )
        payload = json_response(response, "recordInfo (validation phrase)")
        data = payload.get("data") or {}
        state = str(data.get("state") or "").lower()
        last_state = state
        result = parse_result_json(data)
        phrase = _find_nested_key(result, "verify_phrase_text")
        if phrase:
            return data
        if state == "success":
            return data
        if state == "fail":
            raise KieError(
                f"Validation phrase gagal. taskId={task_id}; failCode={data.get('failCode')}; "
                f"failMsg={data.get('failMsg')}"
            )
        log(f"  validation phrase state={state or 'waiting'}; elapsed={elapsed:.0f}s")
        time.sleep(interval)
        interval = min(interval * 1.35, 15.0)


def poll_recovery_audio(key: str, task_id: str, timeout_seconds: int = 600, initial_interval: float = 2.0) -> dict[str, Any]:
    """Poll KIE's dedicated recovery endpoint (201=pending, 200=ready, 500=failed)."""
    url = f"{API_BASE}/api/v1/suno/recovery/record-info"
    started = time.monotonic()
    interval = max(2.0, initial_interval)
    while True:
        elapsed = time.monotonic() - started
        if elapsed > timeout_seconds:
            raise KieError(f"Timeout menunggu recovery audio untuk task {task_id}.")
        response = requests.get(
            url,
            headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
            params={"task_id": task_id},
            timeout=(20, 90),
        )
        try:
            payload = response.json()
        except ValueError as exc:
            sample = (response.text or "")[:500]
            raise KieError(f"Recovery Audio returned non-JSON HTTP {response.status_code}: {sample}") from exc
        if response.status_code >= 400:
            raise KieError(f"Recovery Audio HTTP {response.status_code}: {payload}")
        try:
            code = int(payload.get("code")) if isinstance(payload, dict) and payload.get("code") is not None else None
        except (TypeError, ValueError):
            code = None
        if code == 200:
            return payload
        if code == 500:
            message = payload.get("msg") if isinstance(payload, dict) else payload
            raise KieError(f"KIE gagal memulihkan semua audio untuk task {task_id}: {message}")
        if code not in (201, None):
            message = payload.get("msg") if isinstance(payload, dict) else payload
            raise KieError(f"Recovery Audio gagal [code={code}]: {message}")
        log(f"  recovery audio masih berjalan; elapsed={elapsed:.0f}s")
        time.sleep(interval)
        interval = min(interval * 1.25, 10.0)


def fetch_midi_record_info(key: str, task_id: str, timeout: int = 60) -> dict[str, Any]:
    """Fetch MIDI note payload from the dedicated KIE MIDI record-info endpoint."""
    url = f"{API_BASE}/api/v1/midi/record-info"
    response = requests.get(
        url,
        headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
        params={"taskId": task_id},
        timeout=(20, timeout),
    )
    return json_response(response, "MIDI record-info")


def run_music_task(
    key: str,
    action: str,
    model: str,
    input_data: dict[str, Any],
    out: str = "results/",
    no_download: bool = False,
    timeout: int = 3600,
    poll_interval: float = 3.0,
    callback_url: str | None = None,
) -> str:
    """Run a Music API action, handling synchronous music utilities specially."""
    action_key, _ = resolve_music_action(action)
    resolved = resolve_file_placeholders(input_data, key, {})
    if action_key == "generate-midi-from-audio" and not callback_url:
        raise KieError("KIE mendokumentasikan callBackUrl sebagai parameter wajib untuk generate-midi-from-audio. Sediakan --callback-url / callback_url MCP.")

    if action_key in MUSIC_SYNC_ACTIONS:
        payload = _post_music_task_direct(key, model, resolved, callback_url)
        # KIE documents these two actions as synchronous: no taskId/poll cycle.
        return "========== KIE MUSIC API RESPONSE (SYNC) ==========\n" + json.dumps(payload, ensure_ascii=False, indent=2)

    if action_key == "boost-music-style":
        # This utility may return a direct structured result rather than a media URL.
        payload = _post_music_task_direct(key, model, resolved, callback_url)
        data = payload.get("data") or {}
        if not (isinstance(data, dict) and data.get("taskId")):
            return "========== KIE MUSIC STYLE BOOST RESPONSE ==========\n" + json.dumps(payload, ensure_ascii=False, indent=2)
        task_id = str(data["taskId"])
    else:
        task_id = create_task(key, model, resolved, callback_url)

    log(f"taskId: {task_id}")
    if action_key == "recovery-audio":
        recovery_payload = poll_recovery_audio(key, task_id, max(1, timeout), poll_interval)
        recovery_data = recovery_payload.get("data")
        urls = collect_result_urls(recovery_data)
        lines = [
            "========== KIE MUSIC AUDIO RECOVERY ==========",
            f"recovery taskId: {task_id}",
            "Recovered data:",
            json.dumps(recovery_data, ensure_ascii=False, indent=2),
        ]
        if no_download:
            lines.append("Result URLs:")
            lines.extend(urls)
        elif urls:
            saved = download_results(urls, task_id, out)
            lines.append(f"File tersimpan: {len(saved)}")
            lines.extend(saved)
            lines.append("Result URLs:")
            lines.extend(urls)
        else:
            lines.append("Tidak menemukan URL audio otomatis pada hasil recovery.")
        return "\n".join(lines)
    if action_key == "validation-phrase":
        data = poll_validation_phrase(key, task_id, max(1, timeout), poll_interval)
        result = parse_result_json(data)
        phrase = _find_nested_key(result, "verify_phrase_text")
        lines = [
            "========== KIE MUSIC VALIDATION PHRASE ==========",
            f"taskId (voice ID): {task_id}",
            f"state: {data.get('state', 'unknown')}",
            f"verify_phrase_text: {phrase if phrase is not None else '(belum muncul; cek callback/recordInfo nanti)'}",
            "Result JSON:",
            json.dumps(result, ensure_ascii=False, indent=2) if not isinstance(result, str) else result,
        ]
        return "\n".join(lines)

    data = poll_task(key, task_id, max(1, timeout), poll_interval)
    result = parse_result_json(data)
    lines = [
        "========== KIE MUSIC TASK SELESAI ==========",
        f"taskId: {task_id}",
        f"action: {action_key}",
        f"model: {data.get('model', model)}",
        f"costTime: {data.get('costTime', '?')}s",
        f"creditsConsumed: {data.get('creditsConsumed', '?')}",
    ]

    urls = collect_result_urls(result)
    if no_download:
        lines.append("Result JSON:")
        lines.append(json.dumps(result, ensure_ascii=False, indent=2) if not isinstance(result, str) else result)
        if urls:
            lines.append("Result URLs:")
            lines.extend(urls)
    elif urls:
        saved = download_results(urls, task_id, out)
        lines.append(f"File tersimpan: {len(saved)}")
        lines.extend(saved)
        lines.append("Result URLs:")
        lines.extend(urls)
    else:
        lines.append("Tidak menemukan result URL otomatis. resultJson mentah:")
        lines.append(json.dumps(result, ensure_ascii=False, indent=2) if not isinstance(result, str) else result)

    if action_key == "generate-midi-from-audio":
        try:
            midi_info = fetch_midi_record_info(key, task_id)
            lines.append("MIDI record-info (note data):")
            lines.append(json.dumps(midi_info, ensure_ascii=False, indent=2))
        except Exception as exc:
            lines.append(f"MIDI record-info belum bisa diambil otomatis: {exc}")
            lines.append("Task ID MIDI tetap tersedia untuk dipanggil ulang pada GET /api/v1/midi/record-info?taskId=...")

    return "\n".join(lines)


def resolve_file_placeholders(value: Any, key: str, cache: dict[str, str]) -> Any:
    """Recursively upload strings written as @file:<local path>."""
    if isinstance(value, str) and value.startswith("@file:"):
        local_path = value[len("@file:"):]
        if not local_path:
            raise KieError("Placeholder @file: tidak memiliki path")
        if local_path not in cache:
            cache[local_path] = upload_file(local_path, key)
        return cache[local_path]
    if isinstance(value, list):
        return [resolve_file_placeholders(item, key, cache) for item in value]
    if isinstance(value, dict):
        return {k: resolve_file_placeholders(v, key, cache) for k, v in value.items()}
    return value


def create_task(key: str, model: str, input_data: dict[str, Any], callback_url: str | None) -> str:
    body: dict[str, Any] = {"model": model, "input": input_data}
    if callback_url:
        body["callBackUrl"] = callback_url
    log("[createTask] Mengirim permintaan ke KIE...")
    response = requests.post(
        CREATE_URL,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json=body,
        timeout=(30, 120),
    )
    payload = json_response(response, "createTask")
    data = payload.get("data") or {}
    task_id = data.get("taskId")
    if not task_id:
        raise KieError(f"createTask tidak mengembalikan taskId: {payload}")
    return str(task_id)


def poll_task(key: str, task_id: str, timeout_seconds: int, initial_interval: float) -> dict[str, Any]:
    started = time.monotonic()
    interval = max(1.0, initial_interval)
    last_state = ""
    while True:
        elapsed = time.monotonic() - started
        if elapsed > timeout_seconds:
            raise KieError(
                f"Timeout menunggu task {task_id} setelah {timeout_seconds}s; "
                f"state terakhir={last_state or 'unknown'}"
            )
        response = requests.get(
            STATUS_URL,
            headers={"Authorization": f"Bearer {key}"},
            params={"taskId": task_id},
            timeout=(30, 90),
        )
        payload = json_response(response, "recordInfo")
        data = payload.get("data") or {}
        state = str(data.get("state") or "").lower()
        last_state = state

        if state == "success":
            return data
        if state == "fail":
            raise KieError(
                f"Task gagal. taskId={task_id}; failCode={data.get('failCode')}; "
                f"failMsg={data.get('failMsg')}"
            )

        progress = data.get("progress")
        progress_text = f", progress={progress}%" if progress not in (None, "") else ""
        log(f"  state={state or 'waiting'}{progress_text}; elapsed={elapsed:.0f}s; next poll={interval:.0f}s")
        time.sleep(interval)
        interval = min(interval * 1.35, 15.0)


def parse_result_json(data: dict[str, Any]) -> Any:
    raw = data.get("resultJson")
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw
    return raw if raw is not None else data


URL_KEYS = {
    "url", "urls", "resulturl", "resulturls", "videourl", "video_url",
    "imageurl", "image_url", "audiourl", "audio_url", "fileurl", "file_url",
    "downloadurl", "download_url", "outputurl", "output_url", "mediasrc",
}


def collect_result_urls(result: Any) -> list[str]:
    """Collect media URLs from common KIE resultJson layouts, without input params."""
    found: list[str] = []

    def add(candidate: Any) -> None:
        if isinstance(candidate, str) and candidate.startswith(("https://", "http://")):
            if candidate not in found:
                found.append(candidate)

    def walk(node: Any, parent_key: str = "") -> None:
        if isinstance(node, str):
            add(node)
        elif isinstance(node, dict):
            for k, v in node.items():
                normalized = re.sub(r"[^a-z]", "", str(k).lower())
                is_url_key = normalized in URL_KEYS or normalized.endswith("url") or normalized.endswith("urls")
                if is_url_key:
                    if isinstance(v, list):
                        for item in v:
                            if isinstance(item, str):
                                add(item)
                            elif isinstance(item, dict):
                                walk(item, str(k))
                    else:
                        add(v)
                else:
                    walk(v, str(k))
        elif isinstance(node, list):
            for item in node:
                if isinstance(item, (dict, list)):
                    walk(item, parent_key)
                elif isinstance(item, str):
                    # resultJson is output-only here, so a bare URL in a result list
                    # is safe to collect even if the provider uses an undocumented key.
                    add(item)

    walk(result)
    return found


def extension_from_response(url: str, response: requests.Response) -> str:
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix and len(suffix) <= 8:
        return suffix
    content_type = (response.headers.get("Content-Type") or "").split(";")[0].lower()
    ext = mimetypes.guess_extension(content_type) if content_type else None
    if ext == ".jpe":
        ext = ".jpg"
    return ext or ".bin"


def safe_stem(text: str) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip(".-")
    return value or "kie-result"


def download_results(urls: list[str], task_id: str, out_text: str) -> list[str]:
    out = Path(out_text).expanduser()
    is_dir = out_text.endswith(("/", "\\")) or out.is_dir() or (not out.suffix)
    if is_dir:
        out.mkdir(parents=True, exist_ok=True)
    else:
        out.parent.mkdir(parents=True, exist_ok=True)

    saved: list[str] = []
    for index, url in enumerate(urls, 1):
        log(f"  download [{index}/{len(urls)}]: {url}")
        response = requests.get(url, timeout=(30, 600), stream=True)
        response.raise_for_status()
        ext = extension_from_response(url, response)
        if is_dir:
            filename = f"kie-{safe_stem(task_id[-12:])}-{index:02d}{ext}"
            target = out / filename
        elif len(urls) == 1:
            target = out
        else:
            target = out.with_name(f"{out.stem}-{index:02d}{ext}")
        with target.open("wb") as fh:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    fh.write(chunk)
        response.close()
        log(f"  saved: {target} ({target.stat().st_size / 1024:.0f} KB)")
        saved.append(str(target))
    return saved


def build_preset_input(args: argparse.Namespace, uploaded_sources: list[str]) -> tuple[str, dict[str, Any]]:
    """Build input using the original scripts' model-specific field names."""
    prompt = args.prompt
    if not prompt:
        raise KieError("--prompt wajib diisi untuk mode --preset")
    has_source = bool(uploaded_sources)
    aspect = args.aspect
    resolution = args.resolution
    variant = args.variant
    inp: dict[str, Any] = {"prompt": prompt}

    if args.preset == "qwen21":
        if variant:
            raise KieError("Preset qwen21 tidak memakai --variant")
        if len(uploaded_sources) > 10:
            raise KieError("Qwen Image 2.1 maksimal 10 gambar sumber")
        if resolution not in (None, "1K", "2K"):
            raise KieError("Qwen Image 2.1 hanya mendukung resolusi 1K atau 2K")
        selected_aspect = aspect or ("auto" if has_source else "1:1")
        if selected_aspect not in ASPECTS_GENERAL + (["auto"] if has_source else []):
            raise KieError("Aspect ratio tidak didukung Qwen Image 2.1: " + selected_aspect)
        if args.mask and len(uploaded_sources) != 1:
            raise KieError("Qwen local-edit dengan --mask wajib tepat 1 --source")
        if args.mask and args.background == "transparent":
            raise KieError("Qwen mask tidak bisa digabung background transparent")
        model = "qwen2-1/image-to-image" if has_source else "qwen2-1/text-to-image"
        if has_source:
            inp["image_urls"] = uploaded_sources
        if args.mask:
            inp["mask_url"] = upload_file(args.mask, args.key)
        else:
            inp["aspect_ratio"] = selected_aspect
        inp["resolution"] = resolution or "1K"
        inp["background"] = args.background or "opaque"
        inp["output_format"] = args.output_format or "png"
        if not args.mask:
            inp["enhance_prompt"] = not args.no_enhance
        if args.seed is not None:
            inp["seed"] = args.seed
        if args.nsfw_checker:
            inp["nsfw_checker"] = True
        if inp["background"] == "transparent" and inp["output_format"] not in ("png", "webp"):
            raise KieError("Qwen transparent hanya mendukung output png/webp")
        return model, inp

    if args.preset == "flux3":
        if variant:
            raise KieError("Preset flux3 tidak memakai --variant")
        if len(uploaded_sources) > 10:
            raise KieError("FLUX 3 edit maksimal 10 gambar sumber")
        model = "flux-3/klein-edit-image" if has_source else "flux-3/klein-text-to-image"
        if has_source:
            inp["image_urls"] = uploaded_sources
        if (args.width is None) != (args.height is None):
            raise KieError("--width dan --height harus dipakai berpasangan")
        if args.width is not None:
            for value, label in ((args.width, "width"), (args.height, "height")):
                if not 256 <= value <= 4096:
                    raise KieError(f"FLUX 3 {label} harus 256-4096")
            ratio = args.width / args.height
            if not (1 / 2.5 <= ratio <= 2.5):
                raise KieError("Rasio FLUX 3 dari width/height harus antara 1:2.5 dan 2.5:1")
            inp["width"] = args.width
            inp["height"] = args.height
        else:
            selected_aspect = aspect or ("auto" if has_source else "1:1")
            if selected_aspect not in ASPECTS_GENERAL + (["auto"] if has_source else []):
                raise KieError("Aspect ratio tidak didukung FLUX 3: " + selected_aspect)
            inp["aspect_ratio"] = selected_aspect
            inp["resolution"] = resolution or "1K"
        inp["output_format"] = args.output_format or "png"
        inp["num_images"] = args.num_images or 1
        if args.seed is not None:
            inp["seed"] = args.seed
        inp["enhance_prompt"] = not args.no_enhance
        if args.nsfw_checker:
            inp["nsfw_checker"] = True
        if not 1 <= inp["num_images"] <= 4:
            raise KieError("FLUX 3 num-images harus 1-4")
        return model, inp

    if args.preset == "gpt25":
        variant = variant or "sunburst"
        if variant not in ("sunburst", "flare"):
            raise KieError("GPT Image 2.5 --variant harus sunburst atau flare")
        model = f"gpt-image-2-5-{variant}-{'image-to-image' if has_source else 'text-to-image'}"
        if len(uploaded_sources) > 16:
            raise KieError("GPT Image 2.5 maksimal 16 gambar sumber")
        if has_source:
            inp["input_urls"] = uploaded_sources
        selected_aspect = aspect or "auto"
        if selected_aspect not in GPT25_ASPECTS:
            raise KieError("Aspect ratio tidak didukung GPT Image 2.5: " + selected_aspect)
        selected_resolution = resolution or "1K"
        if selected_aspect in ("27:16", "16:27", "9:8", "8:9", "9:21") and selected_resolution != "1K":
            raise KieError(f"Rasio {selected_aspect} pada GPT Image 2.5 hanya didukung 1K")
        inp["aspect_ratio"] = selected_aspect
        inp["resolution"] = selected_resolution
        if args.background:
            inp["background"] = args.background
        return model, inp

    if args.preset == "gpt26":
        variant = variant or "sunburst"
        if variant not in ("sunburst", "flare", "economy"):
            raise KieError("GPT Image 2.6 --variant harus sunburst, flare, atau economy")
        if len(uploaded_sources) > 16:
            raise KieError("GPT Image 2.6 maksimal 16 gambar sumber")
        aspect = aspect or "auto"
        resolution = resolution or "1K"
        model = f"gpt-image-2-6/{variant}-{'image-to-image' if has_source else 'text-to-image'}"
        if has_source:
            inp["input_urls"] = uploaded_sources
        inp["aspect_ratio"] = aspect
        if args.mask:
            inp["mask_url"] = upload_file(args.mask, args.key) if Path(args.mask).is_file() else args.mask
        if args.markup:
            inp["markup"] = upload_file(args.markup, args.key) if Path(args.markup).is_file() else args.markup
        if args.mask and args.markup:
            raise KieError("GPT Image 2.6 --mask dan --markup tidak dapat dipakai bersamaan")
        out_format = args.output_format or "png"
        if out_format != "png":
            inp["output_format"] = out_format
        if out_format == "gif":
            inp["frame_count"] = args.frame_count or 9
            inp["frame_duration_ms"] = args.frame_duration or 200
        if out_format == "svg":
            inp["svg"] = {"model": args.svg_model or "gpt-5.6-luna"}
        if out_format in ("jpeg", "webp") and args.output_compression is not None:
            inp["output_compression"] = args.output_compression
        if args.background:
            inp["background"] = args.background
        if variant != "economy":
            inp["resolution"] = resolution
            if args.quality and args.quality != "medium":
                inp["quality"] = args.quality
            if args.complexity:
                inp["complexity"] = args.complexity
            if args.moderation:
                inp["moderation"] = args.moderation
        else:
            if resolution != "1K":
                raise KieError("GPT Image 2.6 Economy hanya 1K")
            if aspect not in GPT26_ECONOMY_ASPECTS:
                raise KieError("GPT Image 2.6 Economy tidak mendukung rasio " + aspect)
            if out_format != "png":
                raise KieError("GPT Image 2.6 Economy hanya mendukung output png")
        if aspect not in GPT26_ASPECTS:
            raise KieError("Rasio tidak didukung GPT Image 2.6: " + aspect)
        if args.background == "transparent":
            if resolution != "1K":
                raise KieError("GPT Image 2.6 transparent background hanya tersedia pada 1K; Economy memang tetap 1K")
            if out_format != "png":
                raise KieError("GPT Image 2.6 transparent background melalui preset hanya mendukung output PNG")
        return model, inp

    raise KieError(f"Preset tidak dikenal: {args.preset}")


def print_presets() -> None:
    print("Preset siap pakai:")
    for name, item in PRESETS.items():
        print(f"  {name:<8} {item['description']}")
    print("\nText-to-image: gunakan --list-image-models untuk katalog alias, API ID, dan harga awal.")
    print("Model Market lain: gunakan --model MODEL_ID --input-json input.json")
    print("Market: https://kie.ai/market")
    print("Dokumentasi: https://docs.kie.ai/market/quickstart")


def print_examples() -> None:
    examples = {
        "zimage.json": {
            "prompt": "A cinematic product photo of a ceramic coffee cup on a wooden table",
            "aspect_ratio": "16:9", "nsfw_checker": True,
        },
        "minimaxh3.json": {
            "prompt": "A cozy bookstore cafe on a rainy evening",
            "aspect_ratio": "16:9", "resolution": "2K", "output_format": "png",
        },
        "qwen3.json": {
            "prompt": "A futuristic city at sunset, cinematic lighting, ultra detailed",
            "resolution": "1K", "image_size": "16:9", "output_format": "png",
            "prompt_extend": True, "nsfw_checker": False,
        },
        "seedream55.json": {
            "prompt": "Premium product photography of a glass bottle on a clean studio set",
            "aspect_ratio": "16:9", "size": "2K", "output_format": "png", "background": "auto",
            "nsfw_checker": False,
        },
        "nanobanana21.json": {
            "prompt": "A photorealistic product image", "image_input": ["@file:refs/product.png"],
            "aspect_ratio": "auto", "resolution": "1K", "output_format": "png",
        },
        "seedance25.json": {
            "prompt": "A cinematic product shot, slow camera push-in, natural motion",
            "reference_image_urls": ["@file:refs/first-frame.png"],
            "omni_reference_task_type": "reference", "return_last_frame": False,
            "generate_audio": False, "resolution": "720p", "aspect_ratio": "9:16", "duration": 10,
        },
        "kling40.json": {
            "prompt": "@Hero picks up the product in @video_1 and turns toward camera",
            "duration": 10, "resolution": "1080p", "dynamic_range": "sdr",
            "image_urls": ["@file:refs/product.png"], "video_urls": ["@file:refs/scene.mp4"],
            "keep_original_sound": False, "elements": [], "voices": [],
        },
        "magi2.json": {
            "prompt": "A cinematic 5-second shot of a product on a rotating display stand",
            "duration": 5, "aspect_ratio": "16:9", "resolution": "1080p", "generate_audio": True,
        },
        "runway.json": {
            "prompt": "A fluffy orange cat dancing energetically in a colorful room",
            "image_url": "@file:refs/cat.jpg", "duration": 5, "quality": "720p",
            "aspect_ratio": "9:16", "watermark": "",
        },
    }
    print("Contoh file input JSON (field harus mengikuti docs model):\n")
    for filename, payload in examples.items():
        print(f"# {filename}")
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        print()
    print("Command contoh:")
    print("  python kie.py --list-image-models")
    print("  python kie.py --model zimage --prompt \"a product photo\"")
    print("  python kie.py --model minimax-h3-image --input-json minimaxh3.json")
    print("  python kie.py --model qwen3 --input-json qwen3.json")
    print("  python kie.py --model seedream55 --input-json seedream55.json")
    print("  python kie.py --model nano-banana-2-1 --input-json nanobanana21.json")
    print("  python kie.py --model bytedance/seedance-2-5 --input-json seedance25.json")
    print("  python kie.py --model kling-4.0/reference-to-video --input-json kling40.json")
    print("  python kie.py --model magi-2/text-to-video --input-json magi2.json")
    print("  python kie.py --model runway --input-json runway.json")
    print("\nFile lokal diunggah otomatis lewat placeholder @file:path.\n")





# =============================================================================
# KIE LLM PRICE REFERENCE (USD per 1 million tokens; input / output)
# =============================================================================
# Snapshot copied from the KIE provider entries in the opencode.json file that
# accompanied this request. Prices are NOT guaranteed to stay current.
# Current KIE pricing page lists the model's price options (including cached
# input where supported); the first/lowest displayed price is not always the
# same thing as the uncached input rate below. Check the billing page before
# running high-volume workloads: https://kie.ai/pricing
#
# OpenAI / Codex Responses:
#   gpt-5-6-luna       $0.100 / $0.600
#   gpt-5-6-sol        $1.400 / $8.400
#   gpt-5-6-terra      $0.560 / $3.360
#   gpt-6-sol          $0.600 / $3.000
#   gpt-6-astra        $2.800 / $14.000
#   gpt-6-1-sol        $0.600 / $3.000
#   gpt-6-1-terra      $0.300 / $1.500
#   gpt-6-2-astra      $2.400 / $12.000
#   gpt-6-2-sol        $0.600 / $3.000
#   gpt-5-2            $0.440 / $3.500  (Chat Completions endpoint)
#
# Anthropic Messages / Claude:
#   claude-fable-5     $4.000 / $20.000
#   claude-haiku-4-5   $0.275 / $1.425
#   claude-haiku-5-5   $0.060 / $0.300
#   claude-opus-4-5    $1.425 / $7.150
#   claude-opus-4-6    $1.425 / $7.150
#   claude-opus-4-7    $1.425 / $7.150
#   claude-opus-4-8    $2.000 / $10.000
#   claude-opus-5      $2.000 / $10.000
#   claude-opus-5-5    $1.600 / $8.000
#   claude-sonnet-4-5  $0.850 / $4.275
#   claude-sonnet-4-6  $0.850 / $4.275
#   claude-sonnet-5    $0.850 / $4.275
#   claude-sonnet-5-5  $0.800 / $4.000
#
# Google Gemini / OpenAI-compatible Chat Completions:
#   gemini-3-pro-openai       $0.500 / $3.500
#   gemini-3.1-pro-openai     $0.500 / $3.500
#   gemini-3-6-flash-openai   $0.225 / $1.125
#   gemini-3-8-flash-openai   $0.225 / $1.125
#   gemini-4-argon-openai     $0.800 / $4.000
#   gemini-4-carbon-openai    $0.800 / $4.000
#   gemini-4-hydrogen-openai  $0.600 / $3.000
#   gemini-4-neon-openai      $1.200 / $6.000
#
# DeepSeek / Kimi / OpenAI Responses-compatible endpoint:
#   deepseek-v4-1-flash  $0.120 / $0.475
#   kimi-k3              $2.400 / $12.000
#   kimi-k3-1-pro        $0.800 / $4.000
#
# xAI Grok / Responses-compatible endpoint:
#   grok-4-5  $0.800 / $2.400
#   grok-4-6  $0.800 / $2.400
#   grok-4-7  $0.800 / $2.400
#
# IMPORTANT:
# - These are indicative provider-config token rates; prompt caching, image
#   tokens, context tiers, special reasoning tokens, and model variants may
#   be billed differently.
# - KIE charges credits/pay-as-you-go. A request may also consume a different
#   number of credits from a simple token multiplication estimate.
# - For live availability, use KIE's model listing endpoint for the selected
#   API family or its Market UI. A model ID in this local catalogue is not a
#   promise that KIE has not renamed/retired it.
# =============================================================================


# Local model catalogue copied from the KIE provider definitions in the
# supplied OpenCode config. base_url is the API family base; protocol chooses
# the endpoint suffix and request/response format.
def _llm_entry(name: str, base_url: str, protocol: str, input_price: float, output_price: float) -> dict[str, Any]:
    return {
        "name": name,
        "base_url": base_url,
        "protocol": protocol,
        "input_price": input_price,
        "output_price": output_price,
    }


KIE_CHAT_MODELS: dict[str, dict[str, Any]] = {
    # OpenAI Responses / Codex family
    "gpt-5-6-luna": _llm_entry("GPT-5.6 Luna", "https://api.kie.ai/codex/v1", "openai-responses", 0.10, 0.60),
    "gpt-5-6-sol": _llm_entry("GPT-5.6 Sol", "https://api.kie.ai/codex/v1", "openai-responses", 1.4, 8.4),
    "gpt-5-6-terra": _llm_entry("GPT-5.6 Terra", "https://api.kie.ai/codex/v1", "openai-responses", 0.56, 3.36),
    "gpt-6-sol": _llm_entry("GPT-6 Sol", "https://api.kie.ai/codex/v1", "openai-responses", 0.6, 3.0),
    "gpt-6-astra": _llm_entry("GPT-6 Astra", "https://api.kie.ai/codex/v1", "openai-responses", 2.8, 14.0),
    "gpt-6-1-sol": _llm_entry("GPT-6.1 Sol", "https://api.kie.ai/codex/v1", "openai-responses", 0.6, 3.0),
    "gpt-6-1-terra": _llm_entry("GPT-6.1 Terra", "https://api.kie.ai/codex/v1", "openai-responses", 0.3, 1.5),
    "gpt-6-2-astra": _llm_entry("GPT-6.2 Astra", "https://api.kie.ai/codex/v1", "openai-responses", 2.4, 12.0),
    "gpt-6-2-sol": _llm_entry("GPT-6.2 Sol", "https://api.kie.ai/codex/v1", "openai-responses", 0.6, 3.0),
    # OpenAI Chat Completions
    "gpt-5-2": _llm_entry("GPT-5.2", "https://api.kie.ai/gpt-5-2/v1", "openai-chat", 0.44, 3.5),
    # Anthropic Messages
    "claude-fable-5": _llm_entry("Claude Fable 5", "https://api.kie.ai/claude", "anthropic", 4.0, 20.0),
    "claude-haiku-4-5": _llm_entry("Claude Haiku 4.5", "https://api.kie.ai/claude", "anthropic", 0.275, 1.425),
    "claude-haiku-5-5": _llm_entry("Claude Haiku 5.5", "https://api.kie.ai/claude", "anthropic", 0.06, 0.3),
    "claude-opus-4-5": _llm_entry("Claude Opus 4.5", "https://api.kie.ai/claude", "anthropic", 1.425, 7.15),
    "claude-opus-4-6": _llm_entry("Claude Opus 4.6", "https://api.kie.ai/claude", "anthropic", 1.425, 7.15),
    "claude-opus-4-7": _llm_entry("Claude Opus 4.7", "https://api.kie.ai/claude", "anthropic", 1.425, 7.15),
    "claude-opus-4-8": _llm_entry("Claude Opus 4.8", "https://api.kie.ai/claude", "anthropic", 2.0, 10.0),
    "claude-opus-5": _llm_entry("Claude Opus 5", "https://api.kie.ai/claude", "anthropic", 2.0, 10.0),
    "claude-opus-5-5": _llm_entry("Claude Opus 5.5", "https://api.kie.ai/claude", "anthropic", 1.6, 8.0),
    "claude-sonnet-4-5": _llm_entry("Claude Sonnet 4.5", "https://api.kie.ai/claude", "anthropic", 0.85, 4.275),
    "claude-sonnet-4-6": _llm_entry("Claude Sonnet 4.6", "https://api.kie.ai/claude", "anthropic", 0.85, 4.275),
    "claude-sonnet-5": _llm_entry("Claude Sonnet 5", "https://api.kie.ai/claude", "anthropic", 0.85, 4.275),
    "claude-sonnet-5-5": _llm_entry("Claude Sonnet 5.5", "https://api.kie.ai/claude", "anthropic", 0.8, 4.0),
    # Gemini model-specific OpenAI-compatible base URLs
    "gemini-3-pro-openai": _llm_entry("Gemini 3 Pro", "https://api.kie.ai/gemini-3-pro/v1", "openai-chat", 0.5, 3.5),
    "gemini-3.1-pro-openai": _llm_entry("Gemini 3.1 Pro", "https://api.kie.ai/gemini-3.1-pro/v1", "openai-chat", 0.5, 3.5),
    "gemini-3-6-flash-openai": _llm_entry("Gemini 3.6 Flash", "https://api.kie.ai/gemini-3-6-flash-openai/v1", "openai-chat", 0.225, 1.125),
    "gemini-3-8-flash-openai": _llm_entry("Gemini 3.8 Flash", "https://api.kie.ai/gemini-3-8-flash-openai/v1", "openai-chat", 0.225, 1.125),
    "gemini-4-argon-openai": _llm_entry("Gemini 4 Argon", "https://api.kie.ai/gemini-4-argon-openai/v1", "openai-chat", 0.8, 4.0),
    "gemini-4-carbon-openai": _llm_entry("Gemini 4 Carbon", "https://api.kie.ai/gemini-4-carbon-openai/v1", "openai-chat", 0.8, 4.0),
    "gemini-4-hydrogen-openai": _llm_entry("Gemini 4 Hydrogen", "https://api.kie.ai/gemini-4-hydrogen-openai/v1", "openai-chat", 0.6, 3.0),
    "gemini-4-neon-openai": _llm_entry("Gemini 4 Neon", "https://api.kie.ai/gemini-4-neon-openai/v1", "openai-chat", 1.2, 6.0),
    # OpenAI Responses endpoint shared by DeepSeek and Kimi
    "deepseek-v4-1-flash": _llm_entry("DeepSeek V4.1 Flash", "https://api.kie.ai/openai/v1", "openai-responses", 0.12, 0.475),
    "kimi-k3": _llm_entry("Kimi K3", "https://api.kie.ai/openai/v1", "openai-responses", 2.4, 12.0),
    "kimi-k3-1-pro": _llm_entry("Kimi K3.1 Pro", "https://api.kie.ai/openai/v1", "openai-responses", 0.8, 4.0),
    # Grok Responses endpoint
    "grok-4-5": _llm_entry("Grok 4.5", "https://api.kie.ai/grok/v1", "openai-responses", 0.8, 2.4),
    "grok-4-6": _llm_entry("Grok 4.6", "https://api.kie.ai/grok/v1", "openai-responses", 0.8, 2.4),
    "grok-4-7": _llm_entry("Grok 4.7", "https://api.kie.ai/grok/v1", "openai-responses", 0.8, 2.4),
}


def print_chat_models() -> None:
    print("KIE LLM model catalogue (prices USD / 1M tokens; input / output):")
    for model_id, cfg in KIE_CHAT_MODELS.items():
        print(
            f"  {model_id:<25} {cfg['name']:<22} "
            f"${cfg['input_price']:g} / ${cfg['output_price']:g}  [{cfg['protocol']}]"
        )
    print("\nSnapshot KIE pricing: 2026-12-10; cek https://kie.ai/pricing sebelum penggunaan produksi.")
    print("Catatan promo: Gemini 3.8 Flash $0.225/$1.125 per 1M token sampai 2026-12-31 06:00 UTC.")


def parse_messages_json(value: str) -> list[dict[str, Any]]:
    """Read messages as a JSON array from a file or inline text."""
    candidate = Path(value).expanduser()
    try:
        if candidate.is_file():
            raw = candidate.read_text(encoding="utf-8-sig")
        else:
            raw = value
    except OSError:
        raw = value
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise KieError(f"JSON messages tidak valid: {exc}") from exc
    if isinstance(payload, dict):
        payload = payload.get("messages")
    if not isinstance(payload, list) or not all(isinstance(x, dict) for x in payload):
        raise KieError("--messages-json harus berupa array JSON berisi object message, atau object {messages:[...]}.")
    for item in payload:
        if not item.get("role"):
            raise KieError("Setiap message wajib memiliki field 'role'.")
        if "content" not in item:
            raise KieError("Setiap message wajib memiliki field 'content'.")
    return payload


def _normalise_protocol(model: str, protocol: str, base_url: str) -> tuple[str, str]:
    p = (protocol or "auto").strip().lower()
    cfg = KIE_CHAT_MODELS.get(model)
    if p == "auto":
        if not cfg:
            raise KieError(
                f"Model '{model}' tidak ada di katalog lokal. Tentukan --protocol "
                "(openai-chat/openai-responses/anthropic) dan --base-url."
            )
        p = cfg["protocol"]
    if p not in {"openai-chat", "openai-responses", "anthropic"}:
        raise KieError("Protocol harus openai-chat, openai-responses, atau anthropic.")
    url = (base_url or (cfg.get("base_url") if cfg else "") or "").rstrip("/")
    if not url:
        raise KieError("Base URL tidak ditemukan. Gunakan --base-url atau model dari katalog bawaan.")
    return p, url


def _extract_text(payload: dict[str, Any], protocol: str) -> str:
    if protocol == "openai-chat":
        choices = payload.get("choices") or []
        if choices:
            message = (choices[0] or {}).get("message") or {}
            content = message.get("content", "")
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                return "".join(
                    str(part.get("text", "")) for part in content
                    if isinstance(part, dict) and part.get("type") in ("text", "output_text")
                )
        return safe_response_message(payload)
    if protocol == "openai-responses":
        if isinstance(payload.get("output_text"), str):
            return payload["output_text"]
        pieces: list[str] = []
        for item in payload.get("output") or []:
            if not isinstance(item, dict):
                continue
            for part in item.get("content") or []:
                if isinstance(part, dict) and part.get("type") in ("output_text", "text"):
                    pieces.append(str(part.get("text", "")))
        if pieces:
            return "".join(pieces)
        return safe_response_message(payload)
    if protocol == "anthropic":
        pieces = []
        for part in payload.get("content") or []:
            if isinstance(part, dict) and part.get("type") == "text":
                pieces.append(str(part.get("text", "")))
        if pieces:
            return "".join(pieces)
        return safe_response_message(payload)
    return safe_response_message(payload)


def safe_response_message(payload: dict[str, Any]) -> str:
    error = payload.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or error)
    if error:
        return str(error)
    if payload.get("message"):
        return str(payload["message"])
    return json.dumps(payload, ensure_ascii=False)[:3000]


def _usage_text(payload: dict[str, Any], protocol: str) -> str:
    usage = payload.get("usage") or {}
    if not isinstance(usage, dict) or not usage:
        return ""
    if protocol == "anthropic":
        input_tokens = usage.get("input_tokens", "?")
        output_tokens = usage.get("output_tokens", "?")
    elif protocol == "openai-responses":
        input_tokens = usage.get("input_tokens", usage.get("prompt_tokens", "?"))
        output_tokens = usage.get("output_tokens", usage.get("completion_tokens", "?"))
    else:
        input_tokens = usage.get("prompt_tokens", usage.get("input_tokens", "?"))
        output_tokens = usage.get("completion_tokens", usage.get("output_tokens", "?"))
    total = usage.get("total_tokens", "?")
    return f"Tokens: input={input_tokens}, output={output_tokens}, total={total}"


def _stream_llm_response(response: requests.Response, protocol: str) -> tuple[str, dict[str, Any]]:
    """Print SSE text deltas as they arrive; collect the final text and usage."""
    chunks: list[str] = []
    final_payload: dict[str, Any] = {}
    for raw_line in response.iter_lines(decode_unicode=True):
        if not raw_line:
            continue
        line = raw_line.decode("utf-8", errors="replace") if isinstance(raw_line, bytes) else raw_line
        if not line.startswith("data:"):
            continue
        data_text = line[5:].strip()
        if data_text == "[DONE]":
            continue
        try:
            event = json.loads(data_text)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        if protocol == "openai-chat":
            choices = event.get("choices") or []
            if choices:
                delta = (choices[0] or {}).get("delta") or {}
                fragment = delta.get("content")
                if isinstance(fragment, str) and fragment:
                    print(fragment, end="", flush=True)
                    chunks.append(fragment)
        elif protocol == "openai-responses":
            if event.get("type") == "response.output_text.delta":
                fragment = str(event.get("delta", ""))
                if fragment:
                    print(fragment, end="", flush=True)
                    chunks.append(fragment)
            if event.get("type") in ("response.completed", "response.done"):
                final_payload = event.get("response") or event
        else:
            if event.get("type") == "content_block_delta":
                delta = event.get("delta") or {}
                fragment = delta.get("text")
                if isinstance(fragment, str) and fragment:
                    print(fragment, end="", flush=True)
                    chunks.append(fragment)
            if event.get("type") == "message_delta":
                final_payload = event
    print()
    return "".join(chunks), final_payload


def call_llm(
    key: str,
    model: str,
    messages: list[dict[str, Any]],
    system_prompt: str = "",
    protocol: str = "auto",
    base_url: str = "",
    max_tokens: int = 4096,
    temperature: float | None = None,
    reasoning_effort: str = "",
    timeout: int = 300,
    stream: bool = False,
    image_paths: list[str] | None = None,
    image_detail: str = "auto",
) -> tuple[str, dict[str, Any], str]:
    """Call one of KIE's supported LLM wire protocols, optionally with local images."""
    selected_protocol, base = _normalise_protocol(model, protocol, base_url)
    clean_messages = [dict(m) for m in messages]
    for image_path in image_paths or []:
        clean_messages = attach_local_image_to_messages(
            clean_messages, image_path, selected_protocol, image_detail
        )
    # Remove system messages from message arrays for Responses/Anthropic, where
    # the preferred system channel is a separate top-level field.
    embedded_systems = [str(m.get("content", "")) for m in clean_messages if m.get("role") == "system"]
    clean_messages = [m for m in clean_messages if m.get("role") != "system"]
    combined_system = "\n\n".join(x for x in [system_prompt, *embedded_systems] if x)

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream" if stream else "application/json",
    }
    if selected_protocol == "openai-chat":
        url = f"{base}/chat/completions"
        body: dict[str, Any] = {
            "model": model,
            "messages": ([{"role": "system", "content": combined_system}] if combined_system else []) + clean_messages,
            "max_tokens": max_tokens,
            "stream": stream,
        }
        if temperature is not None:
            body["temperature"] = temperature
        if reasoning_effort:
            body["reasoning_effort"] = reasoning_effort
    elif selected_protocol == "openai-responses":
        url = f"{base}/responses"
        body = {
            "model": model,
            "input": clean_messages,
            "max_output_tokens": max_tokens,
            "stream": stream,
        }
        if combined_system:
            body["instructions"] = combined_system
        if temperature is not None:
            body["temperature"] = temperature
        if reasoning_effort:
            body["reasoning"] = {"effort": reasoning_effort}
    else:
        url = f"{base}/v1/messages"
        headers["anthropic-version"] = "2023-06-01"
        body = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": clean_messages,
            "stream": stream,
        }
        if combined_system:
            body["system"] = combined_system
        if temperature is not None:
            body["temperature"] = temperature

    try:
        response = requests.post(
            url,
            headers=headers,
            json=body,
            timeout=(30, max(30, timeout)),
            stream=stream,
        )
        if response.status_code >= 400:
            detail = response.text[:3000]
            raise KieError(f"KIE LLM HTTP {response.status_code}: {detail}")
        if stream:
            text, final_payload = _stream_llm_response(response, selected_protocol)
            response.close()
            # Some Responses events include usage only at completion.
            return text, final_payload if isinstance(final_payload, dict) else {}, selected_protocol
        try:
            payload = response.json()
        except ValueError as exc:
            raise KieError(f"Respons LLM bukan JSON: {response.text[:1200]}") from exc
        if not isinstance(payload, dict):
            raise KieError(f"Format respons LLM tidak dikenal: {payload!r}")
        if isinstance(payload.get("error"), dict):
            raise KieError(str(payload["error"].get("message") or payload["error"]))
        if payload.get("code") not in (None, 200):
            raise KieError(f"KIE LLM gagal [code={payload.get('code')}]: {payload.get('msg') or payload}")
        answer = _extract_text(payload, selected_protocol)
        return answer, payload, selected_protocol
    except requests.RequestException as exc:
        raise KieError(f"Gagal menghubungi endpoint KIE LLM {url}: {exc}") from exc


def analyze_local_images(
    *,
    key: str,
    model: str,
    messages: list[dict[str, Any]],
    image_paths: list[Path],
    system_prompt: str = "",
    protocol: str = "auto",
    base_url: str = "",
    max_tokens: int = 4096,
    temperature: float | None = None,
    reasoning_effort: str = "",
    timeout: int = 300,
    stream: bool = False,
    image_detail: str = "auto",
    output_path: str = "",
    verbose: bool = True,
) -> list[dict[str, str]]:
    """Analyze local photos one by one and optionally save JSON/CSV results."""
    results: list[dict[str, str]] = []
    for index, image_path in enumerate(image_paths, 1):
        if verbose:
            log(f"\n[{index}/{len(image_paths)}] Menganalisis: {image_path}")
        answer, payload, selected_protocol = call_llm(
            key=key, model=model, messages=messages, system_prompt=system_prompt,
            protocol=protocol, base_url=base_url, max_tokens=max_tokens,
            temperature=temperature, reasoning_effort=reasoning_effort,
            timeout=timeout, stream=stream, image_paths=[str(image_path)],
            image_detail=image_detail,
        )
        usage = _usage_text(payload, selected_protocol)
        if verbose and not stream:
            print(answer)
        if verbose and usage:
            print(usage)
        results.append({"image": str(image_path), "model": model, "answer": answer, "usage": usage})
    saved = save_image_analysis(results, output_path)
    if saved and verbose:
        log(f"Hasil analisis disimpan: {saved}")
    return results


def build_user_messages(args: argparse.Namespace) -> list[dict[str, Any]]:
    if args.messages_json:
        messages = parse_messages_json(args.messages_json)
        if args.prompt:
            messages.append({"role": "user", "content": args.prompt})
        return messages
    if not args.prompt:
        raise KieError("Mode chat memerlukan --prompt atau --messages-json.")
    return [{"role": "user", "content": args.prompt}]


def run_media_generic(
    key: str,
    model: str,
    input_data: dict[str, Any],
    out: str = "results/",
    no_download: bool = False,
    timeout: int = 3600,
    poll_interval: float = 3.0,
    callback_url: str | None = None,
) -> str:
    cache: dict[str, str] = {}
    resolved = resolve_file_placeholders(input_data, key, cache)
    task_id = create_task(key, model, resolved, callback_url)
    log(f"taskId: {task_id}")
    data = poll_task(key, task_id, max(1, timeout), poll_interval)
    result = parse_result_json(data)
    lines = [
        "========== KIE MEDIA TASK SELESAI ==========",
        f"taskId: {task_id}",
        f"model: {data.get('model', model)}",
        f"costTime: {data.get('costTime', '?')}s",
        f"creditsConsumed: {data.get('creditsConsumed', '?')}",
    ]
    urls = collect_result_urls(result)
    if no_download:
        lines.append("Result JSON:")
        lines.append(json.dumps(result, ensure_ascii=False, indent=2) if not isinstance(result, str) else result)
        if urls:
            lines.append("Result URLs:")
            lines.extend(urls)
        return "\n".join(lines)
    if not urls:
        lines.append("Tidak menemukan result URL otomatis. resultJson mentah:")
        lines.append(json.dumps(result, ensure_ascii=False, indent=2) if not isinstance(result, str) else result)
        return "\n".join(lines)
    saved = download_results(urls, task_id, out)
    lines.append(f"File tersimpan: {len(saved)}")
    lines.extend(saved)
    if urls:
        lines.append("Result URLs:")
        lines.extend(urls)
    return "\n".join(lines)


def run_mcp_server() -> None:
    """Start MCP STDIO server. MCP dependency is loaded only when requested."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise SystemExit(
            "MCP SDK belum terpasang. Instal dengan:\n"
            '  python -m pip install "mcp>=1.30,<2" requests\n'
            "Gunakan Python 3.10 atau lebih baru."
        ) from exc

    mcp = FastMCP("kie-universal-media-llm")

    @mcp.tool()
    def kie_list_image_models() -> str:
        """List KIE text-to-image aliases, API IDs, starting USD prices, and verified transparent-background support."""
        rows = ["KIE Text-to-Image models (starting prices, USD):"]
        for item in sorted(IMAGE_MODEL_CATALOG, key=lambda x: (x["sort_price"], x["name"].lower())):
            if item.get("supports_transparent_background"):
                transparent = "YES"
                if item.get("transparent_resolutions"):
                    transparent += " (1K only)"
                elif item.get("fixed_resolution"):
                    transparent += f" (fixed {item['fixed_resolution']})"
            else:
                transparent = "no"
            rows.append(f"- {item['alias']} | {item['name']} | {item['price']} | transparent={transparent} | {item['model']}")
        rows.append("Prices are starting rates from https://kie.ai/pricing; model schemas: https://docs.kie.ai/market")
        rows.append("For genuine alpha transparency, use a model marked transparent=YES and output_format=png (or its listed alpha-capable format).")
        return "\n".join(rows)

    @mcp.tool()
    def kie_live_models(task: str = "", provider: str = "", query: str = "") -> str:
        """Query KIE's live model catalogue. Optional filters: task, provider, or query. API key is optional for public catalogue access."""
        try:
            key = os.environ.get("KIE_API_KEY", "").strip()
            models = fetch_live_models(api_key=key, task=task, provider=provider, query=query)
            return json.dumps(models, ensure_ascii=False, indent=2)
        except Exception as exc:
            return f"ERROR KIE live models: {exc}"

    @mcp.tool()
    def kie_live_pricing(keyword: str = "") -> str:
        """Read live KIE model prices in USD and credits. Uses the published KIE price command if kie-cli.mjs is installed beside this script or KIE_CLI_PATH is set; otherwise tries the public pricing page."""
        try:
            data = fetch_live_prices(keyword=keyword)
            return json.dumps(data, ensure_ascii=False, indent=2)
        except Exception as exc:
            return f"ERROR KIE live pricing: {exc}"

    @mcp.tool()
    def kie_check_model_availability(model: str) -> str:
        """Check whether a model ID or name appears in KIE's current live model catalogue."""
        try:
            available, matches = check_live_model(model, api_key=os.environ.get("KIE_API_KEY", "").strip())
            return json.dumps({"query": model, "available": available, "matches": matches}, ensure_ascii=False, indent=2)
        except Exception as exc:
            return f"ERROR KIE model availability: {exc}"

    @mcp.tool()
    def kie_credit_balance() -> str:
        """Check remaining KIE account credits. Requires KIE_API_KEY."""
        try:
            return json.dumps(fetch_credit_balance(os.environ.get("KIE_API_KEY", "").strip()), ensure_ascii=False, indent=2)
        except Exception as exc:
            return f"ERROR KIE credit balance: {exc}"

    @mcp.tool()
    def kie_image_generation_guidance(model: str = "") -> str:
        """Return AI-agent instructions for choosing models and generating real transparent-background images. Use this before generation when the user asks for a transparent background, a cut-out, or a no-background asset. Optionally pass a model alias to check its capability and restrictions."""
        return image_generation_guidance(model)

    @mcp.tool()
    def kie_list_music_actions() -> str:
        """List documented KIE Music API actions, model IDs, indicative prices, and docs URLs."""
        rows = ["KIE Music API actions:"]
        for action, item in MUSIC_API_ACTIONS.items():
            rows.append(f"- {action} | {item['model']} | {item['price']} | {item['description']} | {item['docs']}")
        rows.append("Local audio can be uploaded automatically with kie_music_task; file upload is free and temporary URLs expire after 24 hours.")
        return "\n".join(rows)

    @mcp.tool()
    def kie_upload_file(file_path: str) -> str:
        """Upload a local file to KIE File Upload API and return its temporary download URL."""
        key = os.environ.get("KIE_API_KEY", "").strip()
        if not key:
            return "ERROR: KIE_API_KEY environment variable is not set."
        try:
            return upload_file(file_path, key)
        except Exception as exc:
            return f"ERROR KIE file upload: {exc}"

    @mcp.tool()
    def kie_music_task(
        action: str,
        input_json: str = "",
        prompt: str = "",
        source_files_json: str = "[]",
        source_field: str = "",
        music_model: str = "V6",
        output_dir: str = "results/",
        no_download: bool = False,
        timeout_seconds: int = 3600,
        poll_interval: float = 3.0,
        callback_url: str = "",
    ) -> str:
        """Run a KIE Music API action. Use action alias from kie_list_music_actions. input_json holds the exact model-specific input object. source_files_json is an optional JSON array of local paths; known audio fields are mapped/uploaded automatically. Use source_field for generate reference mode (e.g. audio_urls, image_urls, video_urls, midi_urls)."""
        key = os.environ.get("KIE_API_KEY", "").strip()
        if not key:
            return "ERROR: KIE_API_KEY environment variable is not set."
        try:
            try:
                source_files = json.loads(source_files_json or "[]")
            except json.JSONDecodeError as exc:
                raise KieError(f"source_files_json harus berupa JSON array valid: {exc}") from exc
            if not isinstance(source_files, list) or not all(isinstance(x, str) for x in source_files):
                raise KieError("source_files_json harus berupa array string path lokal.")
            model_id, input_data = build_music_input(
                action=action, input_json=input_json, prompt=prompt,
                source_files=source_files, source_field=source_field,
                key=key, music_model=music_model,
            )
            return run_music_task(
                key=key, action=action, model=model_id, input_data=input_data,
                out=output_dir, no_download=no_download,
                timeout=timeout_seconds, poll_interval=poll_interval,
                callback_url=callback_url or None,
            )
        except Exception as exc:
            return f"ERROR KIE Music API: {exc}"

    @mcp.tool()
    def kie_list_chat_models() -> str:
        """List the built-in KIE chat models with protocol and indicative USD token prices."""
        rows = ["KIE LLM models (USD per 1M tokens; input / output):"]
        for model_id, cfg in KIE_CHAT_MODELS.items():
            rows.append(
                f"- {model_id} | {cfg['name']} | ${cfg['input_price']:g}/${cfg['output_price']:g} | {cfg['protocol']}"
            )
        rows.append("Pricing snapshot checked 2026-12-10; verify https://kie.ai/pricing before production use.")
        rows.append("Temporary offer: Gemini 3.8 Flash $0.225/$1.125 per 1M tokens through 2026-12-31 06:00 UTC.")
        return "\n".join(rows)

    @mcp.tool()
    def kie_chat(
        model: str,
        message: str,
        system_prompt: str = "",
        history_json: str = "[]",
        protocol: str = "auto",
        base_url: str = "",
        max_tokens: int = 4096,
        temperature: float | None = None,
        reasoning_effort: str = "",
    ) -> str:
        """Send a chat message to a KIE LLM. history_json is an optional JSON array of role/content messages."""
        key = os.environ.get("KIE_API_KEY", "").strip()
        if not key:
            return "ERROR: KIE_API_KEY environment variable is not set."
        try:
            history = parse_messages_json(history_json) if history_json.strip() not in ("", "[]") else []
            history.append({"role": "user", "content": message})
            answer, payload, selected_protocol = call_llm(
                key=key,
                model=model,
                messages=history,
                system_prompt=system_prompt,
                protocol=protocol,
                base_url=base_url,
                max_tokens=max(1, min(131072, int(max_tokens))),
                temperature=temperature,
                reasoning_effort=reasoning_effort,
                timeout=300,
                stream=False,
            )
            usage = _usage_text(payload, selected_protocol)
            return answer + ("\n\n" + usage if usage else "")
        except Exception as exc:
            return f"ERROR KIE chat: {exc}"

    @mcp.tool()
    def kie_analyze_local_image(
        model: str,
        image_path: str,
        prompt: str = "Jelaskan isi foto ini secara rinci.",
        system_prompt: str = "",
        protocol: str = "auto",
        base_url: str = "",
        max_tokens: int = 2048,
        image_detail: str = "auto",
    ) -> str:
        """Read/analyze one image on the machine running this MCP server using a vision-capable KIE LLM."""
        key = os.environ.get("KIE_API_KEY", "").strip()
        if not key:
            return "ERROR: KIE_API_KEY environment variable is not set."
        try:
            image = collect_local_images([image_path], max_images=1)[0]
            answer, payload, selected_protocol = call_llm(
                key=key, model=model, messages=[{"role": "user", "content": prompt}],
                system_prompt=system_prompt, protocol=protocol, base_url=base_url,
                max_tokens=max(1, min(131072, int(max_tokens))), timeout=300,
                image_paths=[str(image)], image_detail=image_detail,
            )
            usage = _usage_text(payload, selected_protocol)
            return f"Image: {image}\n\n{answer}" + (f"\n\n{usage}" if usage else "")
        except Exception as exc:
            return f"ERROR KIE image analysis: {exc}"

    @mcp.tool()
    def kie_analyze_local_folder(
        model: str,
        folder_path: str,
        prompt: str = "Jelaskan isi foto ini secara rinci.",
        recursive: bool = False,
        max_images: int = 50,
        extensions: str = IMAGE_EXTENSIONS_DEFAULT,
        system_prompt: str = "",
        protocol: str = "auto",
        base_url: str = "",
        max_tokens: int = 2048,
        output_file: str = "",
        image_detail: str = "auto",
    ) -> str:
        """Analyze each photo in a local folder sequentially; default safety cap is 50 images."""
        key = os.environ.get("KIE_API_KEY", "").strip()
        if not key:
            return "ERROR: KIE_API_KEY environment variable is not set."
        try:
            paths = collect_local_images(folder=folder_path, recursive=recursive,
                                         extensions=extensions, max_images=max_images)
            results = analyze_local_images(
                key=key, model=model, messages=[{"role": "user", "content": prompt}],
                image_paths=paths, system_prompt=system_prompt, protocol=protocol,
                base_url=base_url, max_tokens=max(1, min(131072, int(max_tokens))),
                image_detail=image_detail, output_path=output_file, verbose=False,
            )
            return "\n\n".join(f"IMAGE: {r['image']}\n{r['answer']}" for r in results)
        except Exception as exc:
            return f"ERROR KIE folder analysis: {exc}"

    @mcp.tool()
    def kie_generate_media(
        model: str,
        input_json: str = "",
        prompt: str = "",
        aspect_ratio: str = "",
        resolution: str = "",
        output_format: str = "",
        background: str = "",
        quality: str = "",
        seed: int | None = None,
        num_images: int | None = None,
        nsfw_checker: bool = False,
        no_enhance: bool = False,
        output_dir: str = "results/",
        no_download: bool = False,
        timeout_seconds: int = 3600,
        poll_interval: float = 3.0,
    ) -> str:
        """Run a KIE Market task. Use a text-to-image catalogue alias plus prompt, or a raw API model ID plus input_json. Advanced fields and @file:path placeholders are supported in input_json.

        AI-AGENT INSTRUCTIONS FOR TRANSPARENT BACKGROUNDS:
        - When the user asks for transparent background, no background, background removal, a cut-out, or an isolated sticker/logo/product asset, first check kie_image_generation_guidance or kie_list_image_models.
        - Use only a model marked transparent=YES. The catalogue includes Seedream 5.5 (seedream55), Nano Banana 3 (nano-banana-3), GPT Image 2.5 Flare/Sunburst (1K only), and all GPT Image 2.6 variants: Flare (gpt-image-2-6-flare), Sunburst (gpt-image-2-6-sunburst), and Economy (gpt-image-2-6-economy).
        - Pass background='transparent' and output_format='png'. Nano Banana 3 also permits WebP; PNG is the safest default. Never use JPEG for alpha output.
        - The API background parameter is essential; saying 'transparent background' in the prompt alone is not enough.
        - Describe the intended subject and ask for clean isolation, natural edges, and no backdrop. Do not request a fake checkerboard or solid white/black background.
        - Do not confuse a transparent background with a translucent subject such as glass or water.
        - If the user fixed a model that does not support transparency, explain the limitation instead of pretending the result will have alpha. Do not silently change the requested model.
        - Respect model limits. GPT Image 2.5 Flare/Sunburst and GPT Image 2.6 Flare/Sunburst transparency are supported at 1K only. GPT Image 2.6 Economy is fixed at 1K and also supports transparency.
        """
        key = os.environ.get("KIE_API_KEY", "").strip()
        if not key:
            return "ERROR: KIE_API_KEY environment variable is not set."
        try:
            image_config = find_image_model(model)
            if image_config:
                build_args = argparse.Namespace(
                    input_json=input_json or None,
                    prompt=prompt or None,
                    aspect=aspect_ratio or None,
                    resolution=resolution or None,
                    output_format=output_format or None,
                    background=background or None,
                    quality=quality or None,
                    seed=seed,
                    num_images=num_images,
                    nsfw_checker=nsfw_checker,
                    no_enhance=no_enhance,
                    source=[],
                    source_field=None,
                )
                resolved_model, input_data = build_catalog_image_input(build_args, image_config, key)
            else:
                if not input_json:
                    return "ERROR: model ID bukan alias katalog; input_json wajib diisi sesuai dokumentasi model."
                resolved_model = model
                input_data = read_json_arg(input_json)
                if prompt:
                    input_data["prompt"] = prompt
            return run_media_generic(
                key=key,
                model=resolved_model,
                input_data=input_data,
                out=output_dir,
                no_download=no_download,
                timeout=timeout_seconds,
                poll_interval=poll_interval,
            )
        except Exception as exc:
            return f"ERROR KIE media: {exc}"

    mcp.run(transport="stdio")


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="KIE.ai universal CLI: image/video/audio tasks, LLM chat, and MCP STDIO server.",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=(
            "MODE MEDIA (default):\n"
            "  python kie.py --list-image-models\n"
            "  python kie.py --list-music-actions\n"
            "  python kie.py --music-action generate --prompt \"Indonesian pop song about Semarang\"\n"
            "  python kie.py --music-action upload-and-cover-audio --source demo.mp3 --input-json cover.json\n"
            "  python kie.py --upload-file demo.mp3\n"
            '  python kie.py --model zimage --prompt "studio product photo"\n'
            '  python kie.py --model seedream55 --prompt "studio product photo" --aspect 16:9 --resolution 2K\n'
            '  python kie.py --model nano-banana-3 --prompt "product photo" --input-json options.json\n'
            '  python kie.py --model gpt-image-2-6-flare --prompt "isolated product" --background transparent --resolution 1K --output-format png\n'
            '  python kie.py --model gpt-image-2-6-sunburst --prompt "isolated product" --background transparent --resolution 1K --output-format png\n'
            '  python kie.py --model gpt-image-2-6-economy --prompt "isolated product" --background transparent --output-format png\n'
            '  python kie.py --preset qwen21 --prompt "studio product photo" --source ref.jpg\n'
            '  python kie.py --model seedream/5-5-text-to-image --input-json seedream.json\n'
            "\nMODE CHAT:\n"
            '  python kie.py --chat --model gpt-5-2 --prompt "Halo"\n'
            '  python kie.py --chat --model claude-haiku-5-5 --prompt "Halo" --max-tokens 1200\n'
            '  python kie.py --chat --model gpt-6-astra --image foto.jpg --prompt "Jelaskan foto ini"\n'
            '  python kie.py --chat --model gpt-6-astra --folder foto/ --recursive --prompt "Jelaskan foto ini" --analysis-output hasil.csv\n'
            '  python kie.py --chat --model my-model --protocol openai-chat --base-url https://api.example.com/v1 --prompt "Halo"\n'
            "\nMODE MCP:\n"
            "  python kie.py --mcp\n"
            "\nCek model dan harga live:\n"
            "  python kie.py --live-models\n"
            "  python kie.py --live-models --task image --query seedream\n"
            "  python kie.py --check-model kling-4-0/image\n"
            "  python kie.py --live-prices\n"
            "  python kie.py --check-price seedream\n"
            "  python kie.py --model-schema kling-4-0/image\n"
            "  python kie.py --balance\n"
            "  python kie.py --export-live-prices prices.csv\n"
            "  python kie.py --list-image-models\n"
            "  python kie.py --list-chat-models\n"
            "  python kie.py --pricing\n"
        ),
    )
    parser.add_argument("--mode", choices=["media", "chat", "mcp"], default="media", help="mode operasi (default: media)")
    parser.add_argument("--chat", action="store_true", help="shortcut untuk --mode chat")
    parser.add_argument("--mcp", action="store_true", help="shortcut untuk --mode mcp / MCP STDIO server")

    source = parser.add_mutually_exclusive_group()
    source.add_argument("--preset", choices=sorted(PRESETS), help="preset media kompatibel dengan script lama")
    source.add_argument("--model", help="ID model KIE (LLM di mode chat, Market model di mode media)")

    # Existing media arguments
    parser.add_argument("--list-presets", action="store_true", help="lihat preset image/video bawaan")
    parser.add_argument("--show-examples", action="store_true", help="tampilkan contoh JSON input media")
    parser.add_argument("--list-image-models", action="store_true", help="list model text-to-image, alias, API ID, dan harga awal")
    parser.add_argument("--list-music-actions", action="store_true", help="list seluruh aksi/model Music API KIE dan harga indikatif")
    parser.add_argument("--music-action", metavar="ACTION", help="jalankan KIE Music API action/alias atau model ID ai-music-api/<name>")
    parser.add_argument("--music-model", default="V6", help="versi model musik pada input, mis. V6, V6_MINI, V6_WILD, V6_1 (default V6)")
    parser.add_argument("--upload-file", metavar="FILE", help="upload file lokal ke KIE File Upload API saja, cetak URL lalu keluar")
    parser.add_argument("--live-models", "--list-live-models", action="store_true", help="ambil katalog model KIE live dari /api/v1/models; API key opsional")
    parser.add_argument("--task", default="", help="filter katalog live berdasarkan task/kategori, mis. image, video, audio")
    parser.add_argument("--provider", default="", help="filter katalog live berdasarkan provider")
    parser.add_argument("--query", default="", help="kata kunci pencarian katalog live")
    parser.add_argument("--check-model", metavar="MODEL", help="cek apakah model ID/nama tersedia pada katalog live KIE")
    parser.add_argument("--live-prices", action="store_true", help="ambil harga model live (no API key); gunakan kie-cli.mjs resmi bila tersedia")
    parser.add_argument("--check-price", metavar="KEYWORD", help="cari harga model tertentu dari katalog live")
    parser.add_argument("--kie-cli-path", default="", help="lokasi kie-cli.mjs resmi; default: KIE_CLI_PATH atau file di folder script")
    parser.add_argument("--model-schema", metavar="MODEL_ID", help="ambil schema input live untuk satu model KIE")
    parser.add_argument("--balance", action="store_true", help="cek saldo kredit akun KIE (memerlukan KIE_API_KEY)")
    parser.add_argument("--export-live-models", metavar="FILE", help="ekspor katalog live ke .json atau .csv")
    parser.add_argument("--export-live-prices", metavar="FILE", help="ekspor harga live ke .json atau .csv")
    parser.add_argument("--catalog-json", action="store_true", help="cetak hasil katalog/harga live sebagai JSON")
    parser.add_argument("--input-json", help="path JSON atau JSON inline untuk mode media")
    parser.add_argument("--prompt", help="prompt untuk preset/media atau pesan user pada mode chat")
    parser.add_argument("--source", nargs="*", default=[], metavar="FILE", help="file lokal untuk media preset atau --source-field mode universal")
    parser.add_argument("--source-field", default=None, help="nama field array input JSON untuk --source (mengganti field bawaan alias model)")
    parser.add_argument("--mask", help="file mask lokal untuk preset yang mendukungnya")
    parser.add_argument("--markup", help="file atau URL markup untuk GPT Image 2.6")
    parser.add_argument("--variant", choices=["sunburst", "flare", "economy"], help="varian GPT Image preset")
    parser.add_argument("--aspect", help="aspect ratio; aturan mengikuti model media")
    parser.add_argument("--resolution", choices=["1K", "1.5K", "2K", "3K", "4K", "8K"], help="resolusi media; aturan mengikuti model")
    parser.add_argument("--quality", choices=["low", "medium", "high", "xhigh", "max", "auto"], help="quality GPT Image 2.6")
    parser.add_argument("--background", choices=["opaque", "transparent", "auto"], help="background; transparent memerlukan model bertanda support alpha dan PNG/WebP sesuai model")
    parser.add_argument("--output-format", choices=["png", "jpeg", "webp", "gif", "svg"], help="format output jika didukung model media")
    parser.add_argument("--width", type=int, help="width khusus FLUX 3")
    parser.add_argument("--height", type=int, help="height khusus FLUX 3")
    parser.add_argument("--num-images", type=int, help="jumlah output jika model mendukung (mis. FLUX 3 Klein atau Kling Image 4.0)")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--no-enhance", action="store_true", help="matikan prompt enhancement jika didukung")
    parser.add_argument("--nsfw-checker", action="store_true", help="aktifkan filter tambahan jika didukung")
    parser.add_argument("--frame-count", type=int, help="jumlah frame output GIF GPT Image 2.6")
    parser.add_argument("--frame-duration", type=int, help="durasi frame GIF dalam ms")
    parser.add_argument("--svg-model", choices=["gpt-5.6-luna", "gpt-6-sol", "gpt-5.6-terra"])
    parser.add_argument("--output-compression", type=int, help="kompresi JPEG/WebP 0-100")
    parser.add_argument("--complexity", choices=["low", "medium", "high"])
    parser.add_argument("--moderation", choices=["auto", "low"])
    parser.add_argument("--callback-url", help="URL webhook KIE callback (opsional)")
    parser.add_argument("--out", default="results/", help="folder output media (akhiri /) atau nama file")
    parser.add_argument("--no-download", action="store_true", help="hanya tampilkan URL hasil media")
    parser.add_argument("--timeout", type=int, default=3600, help="batas waktu media polling / LLM request (detik)")
    parser.add_argument("--poll-interval", type=float, default=3.0, help="interval polling media awal detik")
    parser.add_argument("--api-key", help="override KIE_API_KEY environment variable")
    parser.add_argument("--print-input", action="store_true", help="tampilkan JSON input media setelah upload")

    # LLM arguments
    parser.add_argument("--messages-json", help="file/JSON array message roles untuk multi-turn chat")
    parser.add_argument("--system", default="", help="system prompt untuk mode chat")
    parser.add_argument("--protocol", choices=["auto", "openai-chat", "openai-responses", "anthropic"], default="auto", help="wire protocol LLM; auto memakai katalog bawaan")
    parser.add_argument("--base-url", default="", help="base URL LLM jika model tidak ada di katalog bawaan")
    parser.add_argument("--max-tokens", type=int, default=4096, help="batas output token LLM")
    parser.add_argument("--temperature", type=float, default=None, help="temperature LLM; kosong berarti gunakan default model")
    parser.add_argument("--reasoning-effort", default="", help="reasoning effort, misalnya low/medium/high/xhigh/max (sesuai model)")
    parser.add_argument("--stream", action="store_true", help="stream token LLM ke terminal (SSE)")
    parser.add_argument("--list-chat-models", action="store_true", help="list model LLM KIE beserta harga referensi")
    parser.add_argument("--pricing", action="store_true", help="tampilkan catatan harga LLM dan sumbernya")
    parser.add_argument("--image", nargs="+", default=[], metavar="FILE", help="satu atau beberapa foto lokal untuk dianalisis dalam mode chat")
    parser.add_argument("--folder", help="folder foto lokal untuk dianalisis satu per satu dalam mode chat")
    parser.add_argument("--recursive", action="store_true", help="sertakan subfolder saat memakai --folder")
    parser.add_argument("--image-extensions", default=IMAGE_EXTENSIONS_DEFAULT, help="ekstensi foto dipisah koma; default jpg,jpeg,png,webp,gif")
    parser.add_argument("--max-images", type=int, default=MAX_FOLDER_IMAGES_DEFAULT, help="batas foto per proses folder; default 50")
    parser.add_argument("--image-detail", choices=["auto", "low", "high"], default="auto", help="detail image untuk model yang mendukung")
    parser.add_argument("--analysis-output", default="", help="simpan hasil analisis foto ke .json atau .csv")
    return parser


def main() -> int:
    parser = make_parser()
    args = parser.parse_args()
    if args.chat:
        args.mode = "chat"
    if args.mcp:
        args.mode = "mcp"

    # Live catalogue and pricing operations do not require API credentials,
    # except balance. These commands are handled before media/chat dispatch.
    public_catalog_action = any((
        args.live_models, args.check_model, args.live_prices, args.check_price,
        args.model_schema, args.balance, args.export_live_models, args.export_live_prices,
    ))
    if public_catalog_action:
        try:
            key = (args.api_key or os.environ.get("KIE_API_KEY", "")).strip()
            if args.live_models or args.export_live_models:
                models = fetch_live_models(api_key=key, task=args.task, provider=args.provider, query=args.query, timeout=args.timeout)
                if args.export_live_models:
                    print(f"Katalog model tersimpan: {_write_catalog_export(models, args.export_live_models)}")
                else:
                    print_live_models(models, as_json=args.catalog_json)
            if args.check_model:
                available, matches = check_live_model(args.check_model, api_key=key, timeout=args.timeout)
                print(f"Model '{args.check_model}': {'TERSEDIA' if available else 'TIDAK DITEMUKAN'}")
                if matches:
                    print_live_models(matches, as_json=args.catalog_json)
            if args.live_prices or args.check_price or args.export_live_prices:
                keyword = args.check_price or ""
                prices = fetch_live_prices(keyword=keyword, cli_path=args.kie_cli_path, timeout=args.timeout)
                if args.export_live_prices:
                    print(f"Harga live tersimpan: {_write_catalog_export(prices, args.export_live_prices)}")
                else:
                    print_live_prices(prices, as_json=args.catalog_json)
            if args.model_schema:
                schema = fetch_model_schema(args.model_schema, api_key=key, timeout=args.timeout)
                if args.out and args.out != "results/" and Path(args.out).suffix.lower() in (".json", ".txt"):
                    target = Path(args.out).expanduser()
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(f"Schema tersimpan: {target.resolve()}")
                else:
                    print(json.dumps(schema, ensure_ascii=False, indent=2))
            if args.balance:
                balance = fetch_credit_balance(key, timeout=args.timeout)
                print(json.dumps(balance, ensure_ascii=False, indent=2))
            return 0
        except (KieError, requests.RequestException, OSError, subprocess.SubprocessError) as exc:
            print(f"\nERROR katalog KIE: {exc}", file=sys.stderr)
            return 1

    if args.list_presets:
        print_presets()
        return 0
    if args.list_image_models:
        print_image_models()
        return 0
    if args.list_music_actions:
        print_music_actions()
        return 0
    if args.upload_file:
        try:
            key = api_key(args)
            print(upload_file(args.upload_file, key))
            return 0
        except (KieError, requests.RequestException, OSError) as exc:
            print(f"\nERROR KIE upload: {exc}", file=sys.stderr)
            return 1
    if args.show_examples:
        print_examples()
        return 0
    if args.list_chat_models:
        print_chat_models()
        return 0
    if args.pricing:
        print_chat_models()
        print("\nSumber harga: KIE.ai pricing, diverifikasi 2026-12-10. Tarif input standar (uncached) dan output; cek promo/opsi cache di https://kie.ai/pricing.")
        return 0
    if args.mode == "mcp":
        try:
            run_mcp_server()
            return 0
        except (KieError, OSError) as exc:
            print(f"\nERROR: {exc}", file=sys.stderr)
            return 1

    try:
        key = api_key(args)
        if args.music_action:
            if args.mode != "media":
                raise KieError("--music-action hanya tersedia pada --mode media/default.")
            if args.model or args.preset:
                raise KieError("Gunakan --music-action tanpa --model/--preset media.")
            model_id, music_input = build_music_input(
                action=args.music_action,
                input_json=args.input_json or "",
                prompt=args.prompt or "",
                source_files=args.source or [],
                source_field=args.source_field or "",
                key=key,
                music_model=args.music_model,
            )
            if not isinstance(music_input, dict):
                raise KieError("Input Music API harus berupa JSON object.")
            log("\n========== KIE MUSIC API TASK ==========")
            log(f"Action: {args.music_action}")
            log(f"Model : {model_id}")
            log(f"Output: {args.out}")
            if args.print_input:
                log("Input JSON:")
                print(json.dumps(music_input, ensure_ascii=False, indent=2))
            output = run_music_task(
                key=key,
                action=args.music_action,
                model=model_id,
                input_data=music_input,
                out=args.out,
                no_download=args.no_download,
                timeout=args.timeout,
                poll_interval=args.poll_interval,
                callback_url=args.callback_url,
            )
            print(output)
            return 0

        if args.mode == "chat":
            if not args.model:
                parser.error("mode chat membutuhkan --model MODEL_ID")
            messages = build_user_messages(args)
            if args.image or args.folder:
                image_paths = collect_local_images(
                    image_paths=args.image, folder=args.folder or "", recursive=args.recursive,
                    extensions=args.image_extensions, max_images=args.max_images,
                )
                results = analyze_local_images(
                    key=key, model=args.model.strip(), messages=messages, image_paths=image_paths,
                    system_prompt=args.system, protocol=args.protocol, base_url=args.base_url,
                    max_tokens=max(1, min(131072, args.max_tokens)), temperature=args.temperature,
                    reasoning_effort=args.reasoning_effort, timeout=args.timeout, stream=args.stream,
                    image_detail=args.image_detail, output_path=args.analysis_output,
                )
                model_cfg = KIE_CHAT_MODELS.get(args.model.strip())
                if model_cfg:
                    print(
                        f"\nTarif referensi: input ${model_cfg['input_price']:g}/1M, "
                        f"output ${model_cfg['output_price']:g}/1M token (cek harga aktual di KIE pricing)."
                    )
                print(f"Selesai menganalisis {len(results)} foto secara berurutan.")
                return 0

            answer, payload, selected_protocol = call_llm(
                key=key,
                model=args.model.strip(),
                messages=messages,
                system_prompt=args.system,
                protocol=args.protocol,
                base_url=args.base_url,
                max_tokens=max(1, min(131072, args.max_tokens)),
                temperature=args.temperature,
                reasoning_effort=args.reasoning_effort,
                timeout=args.timeout,
                stream=args.stream,
            )
            if not args.stream:
                print(answer)
            usage = _usage_text(payload, selected_protocol)
            if usage:
                print("\n" + usage)
            model_cfg = KIE_CHAT_MODELS.get(args.model.strip())
            if model_cfg:
                print(
                    f"Estimasi tarif referensi: input ${model_cfg['input_price']:g}/1M, "
                    f"output ${model_cfg['output_price']:g}/1M token (cek harga aktual di KIE pricing)."
                )
            return 0

        # Media mode: keep legacy presets and generic model IDs, while allowing
        # short aliases from the built-in text-to-image catalogue.
        file_cache: dict[str, str] = {}
        if args.preset:
            if not args.prompt:
                raise KieError("--prompt wajib untuk preset")
            uploaded = [upload_file(path, key) for path in args.source]
            args.key = key
            model, input_data = build_preset_input(args, uploaded)
        else:
            if not args.model:
                parser.error("mode media membutuhkan --preset atau --model (atau gunakan --list-image-models)")
            image_model_config = find_image_model(args.model)
            if image_model_config:
                model, input_data = build_catalog_image_input(args, image_model_config, key)
                log(f"Alias model: {image_model_config['alias']} -> {model}")
            else:
                if not args.input_json:
                    parser.error("model ID Market mentah membutuhkan --input-json; alias bawaan bisa langsung memakai --prompt")
                input_data = read_json_arg(args.input_json)
                if args.prompt is not None:
                    input_data["prompt"] = args.prompt
                if args.source:
                    uploaded = [upload_file(path, key) for path in args.source]
                    source_field = args.source_field or "image_urls"
                    old_value = input_data.get(source_field)
                    if old_value is None:
                        input_data[source_field] = uploaded
                    elif isinstance(old_value, list):
                        input_data[source_field] = old_value + uploaded
                    else:
                        raise KieError(f"Field {source_field} pada JSON harus berupa array agar --source bisa ditambahkan")
                input_data = resolve_file_placeholders(input_data, key, file_cache)
                model = args.model.strip()

        input_data = resolve_file_placeholders(input_data, key, file_cache)

        if not model:
            raise KieError("Model ID kosong")
        if not isinstance(input_data, dict):
            raise KieError("Input model harus berupa JSON object")
        log("\n========== KIE MEDIA TASK ==========")
        log(f"Model : {model}")
        log(f"Output: {args.out}")
        if args.print_input:
            log("Input JSON:")
            print(json.dumps(input_data, ensure_ascii=False, indent=2))
        output = run_media_generic(
            key=key,
            model=model,
            input_data=input_data,
            out=args.out,
            no_download=args.no_download,
            timeout=args.timeout,
            poll_interval=args.poll_interval,
            callback_url=args.callback_url,
        )
        print(output)
        return 0

    except (KieError, requests.RequestException, OSError) as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nDihentikan oleh pengguna.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
