#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wavespeed.py - WaveSpeedAI image/video generation and editing CLI + MCP.

WaveSpeedAI only. Supports image models plus schema-driven video editing / character-swap models.

INSTALL:
    python -m pip install requests
    # Optional MCP support for Goose / OpenCode (Python 3.10+):
    python -m pip install "mcp>=1.30,<2"

API KEY (Windows PowerShell):
    $env:WAVESPEED_API_KEY = "YOUR_WAVESPEED_API_KEY"
    setx WAVESPEED_API_KEY "YOUR_WAVESPEED_API_KEY"

CATALOG / SEARCH / PRICING:
    python wavespeed.py --list-image-models
    python wavespeed.py --list-video-models
    python wavespeed.py --list-image-to-video
    python wavespeed.py --list-image-to-video --effective-prices --export-prices wavespeed-i2v-prices.csv
    python wavespeed.py --list-all-models --export-prices wavespeed-all-prices.csv
    python wavespeed.py --list-video-upscalers
    python wavespeed.py --show-video-upscaler-prices
    python wavespeed.py --list-image-models --effective-prices
    python wavespeed.py --search-model nano-banana
    python wavespeed.py --search-model seedream --search-type image-to-image
    python wavespeed.py --search-model character-swap
    python wavespeed.py --check-model bytedance/seedream-v5.5/edit
    python wavespeed.py --check-price bytedance/seedream-v5.5/edit
    python wavespeed.py --check-price bytedance/seedream-v5.5/edit --input-json quote.json
    python wavespeed.py --model-schema bytedance/seedream-v5.5/edit
    python wavespeed.py --export-models wavespeed-models.json
    python wavespeed.py --export-prices wavespeed-image-prices.csv --effective-prices

TEXT-TO-IMAGE:
    python wavespeed.py --model wavespeed-ai/z-image/turbo --prompt "studio product photo"
    python wavespeed.py --model bytedance/seedream-v5.5 --prompt "editorial portrait" --input-json options.json

IMAGE-TO-IMAGE:
    python wavespeed.py --model bytedance/seedream-v5.5/edit --prompt "change the background to a studio" --source input.jpg
    python wavespeed.py --model openai/gpt-image-2.5-flare/edit --prompt "remove the object on the left" --source photo.png --input-json edit.json
    # Multiple reference images are accepted when the model schema allows them:
    python wavespeed.py --model bytedance/seedream-v5.5/edit --prompt "combine these references" --source a.jpg b.jpg

VIDEO UPSCALING:
    python wavespeed.py --show-video-upscaler-prices
    python wavespeed.py --list-video-upscalers
    python wavespeed.py --list-video-upscalers --effective-prices
    python wavespeed.py --model wavespeed-ai/video-upscaler --video source.mp4
    # For model-specific options, inspect the live schema first:
    python wavespeed.py --model-schema wavespeed-ai/video-upscaler

VIDEO EDITING / CHARACTER & OBJECT SWAP:
    python wavespeed.py --list-video-editing-models
    python wavespeed.py --model pruna-ai/p-video/edit --video source.mp4 --prompt "Change the jacket to red" --source style.png
    python wavespeed.py --model pruna-ai/p-video/replace --video source.mp4 --source character.png --prompt "Replace the main person"
    python wavespeed.py --model wavespeed-ai/openjutsu/character-swap --video source.mp4 --source person-a.png person-b.png --input-json '{"roles":["the woman on the left","the man on the right"],"resolution":"768p"}'
    python wavespeed.py --model wavespeed-ai/openjutsu/object-swap --video source.mp4 --input-json '{"target":"jacket","change_to":"a blue denim jacket"}'
    python wavespeed.py --model wavespeed-ai/ltx-2-19b/control --video source.mp4 --source character.png --prompt "Use the reference character; preserve source motion" --input-json '{"mode":"pose","audio_mode":"preserve"}'
    python wavespeed.py --model kwaivgi/kling-video-o3-std/video-edit --video source.mp4 --prompt "Replace the background with a modern warehouse"
    python wavespeed.py --model kwaivgi/kling-v4.0/video-edit --video source.mp4 --prompt "Change the jacket to a black leather jacket" --upload reference_images=style.png

VIDEO CLEANUP / EDITOR TOOLS:
    python wavespeed.py --model wavespeed-ai/video-eraser --video source.mp4 --prompt "Remove the logo in the upper-right corner"
    python wavespeed.py --model wavespeed-ai/video-outpainter --video source.mp4 --prompt "Continue the room beyond the frame" --resolution 1080p --aspect 16:9
    python wavespeed.py --model wavespeed-ai/ai-video-editor/auto-clip --video long1.mp4 long2.mp4 --input-json '{"caption_style":"highlight"}'
    python wavespeed.py --model wavespeed-ai/ai-video-editor/talking-head --video interview.mp4 --input-json '{"caption_style":"plain","language":"en"}'
    python wavespeed.py --model wavespeed-ai/ai-video-editor/video-translator --video interview.mp4 --input-json '{"source_language":"id","target_language":"en"}'

EXTRA MEDIA UPLOADS (audio, masks, and named media fields):
    python wavespeed.py --model alibaba/wan-3.0-prime/video-edit --video source.mp4 --prompt "Edit using these references" --upload reference_images=look.png --upload reference_audios=music.wav
    python wavespeed.py --model wavespeed-ai/video-eraser --video source.mp4 --upload mask_image=mask.png

PRICE ESTIMATE:
    python wavespeed.py --model bytedance/seedream-v5.5/edit --estimate-price --prompt "retouch portrait" --source input.jpg
    python wavespeed.py --model bytedance/seedream-v5.5 --estimate-price --prompt "product photo" --input-json options.json

RAW JSON:
    python wavespeed.py --model MODEL_ID --input-json request.json
    # --video uploads a local source video; --source uploads image/reference files.
    # For remote media URLs and model-specific options, use --input-json.
    # Always follow the selected model's live request schema.

MCP:
    python wavespeed.py --mcp

Notes:
- Model catalog and prices are fetched from WaveSpeedAI when you run discovery commands.
- Search, availability checks, schema inspection, and I2V enumeration use the live model catalog.
- `--list-image-to-video` enumerates every I2V endpoint returned by the authenticated `/models` API; the public website may list endpoints not enabled for a particular account.
- The pricing API returns the base price and account discount; an input object requests a parameter-specific estimate.
- Base price is not always the final charge; dynamic inputs can affect the price.
- Local images, videos, audio, masks, and other schema file fields are uploaded using WaveSpeedAI's direct-upload API.
- Use --upload FIELD=PATH for audio references, masks, and additional media fields; repeat for array fields.
- Use --list-image-to-video to list every account-visible I2V endpoint from the live /models catalog.
- I2V accepts --source for the starting image and --last-image for optional end-frame guidance when the model schema supports it.
- Use --list-video-editing-models to compare curated editing endpoints with the live account-visible catalog.
- Use --show-video-upscaler-prices for the public 15-model price snapshot, or --list-video-upscalers to verify availability against your API key.
- Video-upscaler prices below are starting-price snapshots; per-input quotes and current account discounts should be checked with --check-price or --effective-prices.
"""

from __future__ import annotations

import argparse
import csv
import json
import mimetypes
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

try:
    import requests
except ImportError:
    raise SystemExit("Library 'requests' belum terpasang. Jalankan: python -m pip install requests")

API_BASE = "https://api.wavespeed.ai/api/v3"
MODELS_URL = f"{API_BASE}/models"
PRICE_URL = f"{API_BASE}/model/price"
UPLOAD_TICKET_URL = f"{API_BASE}/media/uploads"
PREDICTIONS_URL = f"{API_BASE}/predictions"
API_KEY_ENV = "WAVESPEED_API_KEY"
MAX_UPLOAD_BYTES = 200 * 1024 * 1024
TRANSIENT_HTTP = {408, 425, 429, 500, 502, 503, 504}
FAILURE_STATUSES = {"failed", "cancelled", "timeout", "deleted"}
IMAGE_TYPES = {"text-to-image", "image-to-image"}

# Curated WaveSpeed video-editing endpoints. The original list includes all
# models requested by the user; the catalog also adds Kling O3 Standard and
# Kling V4.0 Video Edit. These IDs are discovery hints, not hard-coded
# availability: generation resolves the selected model against the authenticated
# live /models catalog and uses its live request_schema.
VIDEO_EDITING_CATALOG: list[dict[str, str]] = [
    {"group": "prompt-edit", "name": "Pruna P-Video Edit", "model_id": "pruna-ai/p-video/edit", "url": "https://wavespeed.ai/models/pruna-ai/p-video/edit"},
    {"group": "prompt-edit", "name": "MiniMax H3 Video Edit", "model_id": "wavespeed-ai/minimax-h3/video-edit", "url": "https://wavespeed.ai/models/wavespeed-ai/minimax-h3/video-edit"},
    {"group": "prompt-edit", "name": "Wan 2.7 Video Edit", "model_id": "alibaba/wan-2.7/video-edit", "url": "https://wavespeed.ai/models/alibaba/wan-2.7/video-edit"},
    {"group": "prompt-edit", "name": "Wan 3.0 Prime Video Edit", "model_id": "alibaba/wan-3.0-prime/video-edit", "url": "https://wavespeed.ai/models/alibaba/wan-3.0-prime/video-edit"},
    {"group": "prompt-edit", "name": "Seedance 2.6 Flash Video Edit", "model_id": "bytedance/seedance-2.6-flash/video-edit", "url": "https://wavespeed.ai/models/bytedance/seedance-2.6-flash/video-edit"},
    {"group": "prompt-edit", "name": "Seedance 2.0 Fast Video Edit", "model_id": "bytedance/seedance-2.0-fast/video-edit", "url": "https://wavespeed.ai/models/bytedance/seedance-2.0-fast/video-edit"},
    {"group": "prompt-edit", "name": "Gemini Omni 1.2 Flash Video Edit", "model_id": "google/gemini-omni-1.2-flash/video-edit", "url": "https://wavespeed.ai/models/google/gemini-omni-1.2-flash/video-edit"},
    {"group": "prompt-edit", "name": "Runway Aleph 2", "model_id": "runwayml/aleph-2", "url": "https://wavespeed.ai/models/runwayml/aleph-2"},
    {"group": "prompt-edit", "name": "Kling O3 Standard Video Edit", "model_id": "kwaivgi/kling-video-o3-std/video-edit", "url": "https://wavespeed.ai/models/kwaivgi/kling-video-o3-std/video-edit"},
    {"group": "prompt-edit", "name": "Kling Video O3 Pro Video Edit", "model_id": "kwaivgi/kling-video-o3-pro/video-edit", "url": "https://wavespeed.ai/models/kwaivgi/kling-video-o3-pro/video-edit"},
    {"group": "prompt-edit", "name": "Kling O3 Omni 4K Video Edit", "model_id": "kwaivgi/kling-video-o3-4k/video-edit", "url": "https://wavespeed.ai/models/kwaivgi/kling-video-o3-4k/video-edit"},
    {"group": "prompt-edit", "name": "Kling V4.0 Video Edit", "model_id": "kwaivgi/kling-v4.0/video-edit", "url": "https://wavespeed.ai/models/kwaivgi/kling-v4.0/video-edit"},
    {"group": "prompt-edit", "name": "Luma Ray 3.2 Video Edit", "model_id": "luma/ray-3.2/video-edit", "url": "https://wavespeed.ai/models/luma/ray-3.2/video-edit"},
    {"group": "prompt-edit", "name": "LTX-2 19B Control", "model_id": "wavespeed-ai/ltx-2-19b/control", "url": "https://wavespeed.ai/models/wavespeed-ai/ltx-2-19b/control"},
    {"group": "swap", "name": "Pruna P-Video Replace", "model_id": "pruna-ai/p-video/replace", "url": "https://wavespeed.ai/models/pruna-ai/p-video/replace"},
    {"group": "swap", "name": "Pruna P-Video-2-Pro Replace", "model_id": "pruna-ai/p-video-2-pro/replace", "url": "https://wavespeed.ai/models/pruna-ai/p-video-2-pro/replace"},
    {"group": "swap", "name": "OpenJutsu Character Swap", "model_id": "wavespeed-ai/openjutsu/character-swap", "url": "https://wavespeed.ai/models/wavespeed-ai/openjutsu/character-swap"},
    {"group": "swap", "name": "OpenJutsu Object Swap", "model_id": "wavespeed-ai/openjutsu/object-swap", "url": "https://wavespeed.ai/models/wavespeed-ai/openjutsu/object-swap"},
    {"group": "swap", "name": "PixVerse Swap", "model_id": "pixverse/swap", "url": "https://wavespeed.ai/models/pixverse/swap"},
    {"group": "swap", "name": "Flash Swap", "model_id": "wavespeed-ai/flash-swap", "url": "https://wavespeed.ai/models/wavespeed-ai/flash-swap"},
    {"group": "post", "name": "Video Eraser", "model_id": "wavespeed-ai/video-eraser", "url": "https://wavespeed.ai/models/wavespeed-ai/video-eraser"},
    {"group": "post", "name": "Video Outpainter", "model_id": "wavespeed-ai/video-outpainter", "url": "https://wavespeed.ai/models/wavespeed-ai/video-outpainter"},
    {"group": "post", "name": "AI Video Editor Talking Head", "model_id": "wavespeed-ai/ai-video-editor/talking-head", "url": "https://wavespeed.ai/models/wavespeed-ai/ai-video-editor/talking-head"},
    {"group": "post", "name": "AI Video Editor Auto Clip", "model_id": "wavespeed-ai/ai-video-editor/auto-clip", "url": "https://wavespeed.ai/models/wavespeed-ai/ai-video-editor/auto-clip"},
    {"group": "post", "name": "AI Video Translator", "model_id": "wavespeed-ai/ai-video-editor/video-translator", "url": "https://wavespeed.ai/models/wavespeed-ai/ai-video-editor/video-translator"},
]
VIDEO_EDITING_MODEL_IDS = {item["model_id"] for item in VIDEO_EDITING_CATALOG}

# Public WaveSpeed Video Upscaler Collection snapshot checked 2026-12-28.
# collection_from_price is the "From $.../s" price shown on the collection page.
# playground_base_price is the base price shown on each individual model page's
# Generate control on the same date. They can differ because model parameters,
# resolution, output options, or pricing-page presentation vary; neither value
# replaces a request-specific quote from POST /api/v3/model/price.
VIDEO_UPSCALER_PRICE_SNAPSHOT_DATE = "2026-12-28"
VIDEO_UPSCALER_CATALOG: list[dict[str, Any]] = [
    {"name": "Video Upscaler Pro", "model_id": "wavespeed-ai/video-upscaler-pro", "url": "https://wavespeed.ai/models/wavespeed-ai/video-upscaler-pro", "collection_from_price": 0.02, "playground_base_price": 0.04, "note": "Motion-aware; detail reconstruction and temporal consistency. Collection price differs from page base."},
    {"name": "Video Upscaler (Standard)", "model_id": "wavespeed-ai/video-upscaler", "url": "https://wavespeed.ai/models/wavespeed-ai/video-upscaler", "collection_from_price": 0.005, "playground_base_price": 0.005, "note": "Budget 720p/1080p/2K/4K upscaler."},
    {"name": "Ultimate Video Upscaler", "model_id": "wavespeed-ai/ultimate-video-upscaler", "url": "https://wavespeed.ai/models/wavespeed-ai/ultimate-video-upscaler", "collection_from_price": 0.02, "playground_base_price": 0.04, "note": "Premium 4K and frame-to-frame consistency; collection price differs from page base."},
    {"name": "SeedVR2 Video", "model_id": "wavespeed-ai/seedvr2/video", "url": "https://wavespeed.ai/models/wavespeed-ai/seedvr2/video", "collection_from_price": 0.02, "playground_base_price": 0.04, "note": "High-fidelity 4K and motion consistency; collection price differs from page base."},
    {"name": "ByteDance Video Upscaler", "model_id": "bytedance/video-upscaler", "url": "https://wavespeed.ai/models/bytedance/video-upscaler", "collection_from_price": 0.015, "playground_base_price": 0.015, "note": "ByteDance super-resolution; up to 4K."},
    {"name": "Bria FIBO Video Upscaler", "model_id": "bria/fibo/video-upscaler", "url": "https://wavespeed.ai/models/bria/fibo/video-upscaler", "collection_from_price": 0.06, "playground_base_price": 0.06, "note": "2x/4x upscaling, up to 8K; container/codec options."},
    {"name": "Crystal Video Upscaler", "model_id": "clarity-ai/crystal-video-upscaler", "url": "https://wavespeed.ai/models/clarity-ai/crystal-video-upscaler", "collection_from_price": 0.10, "playground_base_price": 0.10, "note": "Target-megapixel control for resolution/detail enhancement."},
    {"name": "Topaz Video Upscale", "model_id": "topaz/video/upscale", "url": "https://wavespeed.ai/models/topaz/video/upscale", "collection_from_price": 0.0057, "playground_base_price": 0.10, "note": "Topaz Proteus, Artemis, Gaia, Theia, Iris and Dione; large collection/page price difference."},
    {"name": "Topaz Video Upscale Generative", "model_id": "topaz/video/upscale-generative", "url": "https://wavespeed.ai/models/topaz/video/upscale-generative", "collection_from_price": 0.0577, "playground_base_price": 0.10, "note": "Starlight generative detail reconstruction; collection price differs from page base."},
    {"name": "Topaz Video Upscale Creative", "model_id": "topaz/video/upscale-creative", "url": "https://wavespeed.ai/models/topaz/video/upscale-creative", "collection_from_price": 0.30, "playground_base_price": 0.10, "note": "Prompt-guided generative upscale and creativity controls; collection price differs from page base."},
    {"name": "FlashVSR", "model_id": "wavespeed-ai/flashvsr", "url": "https://wavespeed.ai/models/wavespeed-ai/flashvsr", "collection_from_price": 0.012, "playground_base_price": 0.018, "note": "Fast super-resolution for low-resolution or blurry footage; price differs by page view."},
    {"name": "Pruna P-Video Upscale", "model_id": "pruna-ai/p-video/upscale", "url": "https://wavespeed.ai/models/pruna-ai/p-video/upscale", "collection_from_price": 0.0035, "playground_base_price": 0.01, "note": "Turbo/standard modes, FPS and target-resolution options; page base shown at $0.01/s."},
    {"name": "Kandinsky Video SR 2.0", "model_id": "wavespeed-ai/kandinsky/video-sr-2.0", "url": "https://wavespeed.ai/models/wavespeed-ai/kandinsky/video-sr-2.0", "collection_from_price": 0.02, "playground_base_price": 0.04, "note": "720p/1080p/2K/4K; preserves audio when available; price differs by page view."},
    {"name": "FLUX 3 Video Upscale", "model_id": "black-forest-labs/flux-3/video-upscale", "url": "https://wavespeed.ai/models/black-forest-labs/flux-3/video-upscale", "collection_from_price": 0.59, "playground_base_price": 0.83, "note": "Prompt-guided creative upscale with scale-factor and creativity controls."},
    {"name": "Runway Upscale V1", "model_id": "runwayml/upscale-v1", "url": "https://wavespeed.ai/models/runwayml/upscale-v1", "collection_from_price": 0.022, "playground_base_price": 0.022, "note": "4K video upscale; page states $0.11 per 5 seconds."},
]
VIDEO_UPSCALER_MODEL_IDS = {item["model_id"] for item in VIDEO_UPSCALER_CATALOG}

# Curated price snapshot based on WaveSpeed's live AI-agent page, checked
# 2026-12-20 (UTC). This is a convenience sample, not the complete catalog.
# Complete account-visible model lists are obtained from GET /api/v3/models.
PRICE_SNAPSHOT_DATE = "2026-12-20"
PRICE_SNAPSHOT: list[dict[str, Any]] = [
    {"type": "text-to-image", "name": "Z-Image Turbo", "model_id": "wavespeed-ai/z-image/turbo", "price": 0.005, "unit": "image", "note": "default settings"},
    {"type": "text-to-image", "name": "Seedream 5.5", "model_id": "bytedance/seedream-v5.5", "price": 0.019, "unit": "image", "note": "default settings; discounted"},
    {"type": "text-to-image", "name": "GPT Image 2.5 Flare", "model_id": "openai/gpt-image-2.5-flare/text-to-image", "price": 0.024, "unit": "image", "note": "default settings"},
    {"type": "text-to-image", "name": "Qwen Image 3.0", "model_id": "alibaba/qwen-image-3.0/text-to-image", "price": 0.030, "unit": "image", "note": "default settings"},
    {"type": "text-to-image", "name": "Nano Banana 3", "model_id": "google/nano-banana-3/text-to-image", "price": 0.036, "unit": "image", "note": "default settings; discounted"},
    {"type": "text-to-image", "name": "Seedream 5 Pro", "model_id": "bytedance/seedream-v5.0-pro", "price": 0.0405, "unit": "image", "note": "default settings; discounted"},
    {"type": "text-to-image", "name": "Qwen Image 3.0 Pro", "model_id": "alibaba/qwen-image-3.0-pro/text-to-image", "price": 0.040, "unit": "image", "note": "default settings"},
    {"type": "text-to-image", "name": "GPT Image 2.6 Sunburst", "model_id": "openai/gpt-image-2.6-sunburst/text-to-image", "price": 0.045, "unit": "image", "note": "default settings; discounted"},
    {"type": "text-to-image", "name": "GPT Image 2.6 Flare", "model_id": "openai/gpt-image-2.6-flare/text-to-image", "price": 0.045, "unit": "image", "note": "default settings; discounted"},
    {"type": "text-to-image", "name": "Nano Banana Pro", "model_id": "google/nano-banana-pro/text-to-image", "price": 0.126, "unit": "image", "note": "default settings; discounted"},
    {"type": "image-to-image", "name": "Seedream 5.5 Edit", "model_id": "bytedance/seedream-v5.5/edit", "price": 0.0266, "unit": "image", "note": "1 reference image, 1K; discounted"},
    {"type": "image-to-image", "name": "GPT Image 2.5 Flare Edit", "model_id": "openai/gpt-image-2.5-flare/edit", "price": 0.039, "unit": "image", "note": "1 reference image, medium, 1K"},
    {"type": "image-to-image", "name": "Nano Banana 3 Edit", "model_id": "google/nano-banana-3/edit", "price": 0.0378, "unit": "image", "note": "1 reference image; discounted"},
    {"type": "image-to-image", "name": "Seedream 5 Pro Edit", "model_id": "bytedance/seedream-v5.0-pro/edit", "price": 0.0405, "unit": "image", "note": "1 reference image, 1K; discounted"},
    {"type": "image-to-image", "name": "Nano Banana Pro Edit", "model_id": "google/nano-banana-pro/edit", "price": 0.126, "unit": "image", "note": "1 reference image; discounted"},
]


def log(message: str) -> None:
    print(message, flush=True)


class WaveSpeedError(RuntimeError):
    pass


def get_api_key(explicit: str | None = None, required: bool = True) -> str:
    key = (explicit or os.environ.get(API_KEY_ENV, "")).strip()
    if required and not key:
        raise WaveSpeedError(
            f"{API_KEY_ENV} belum diset. PowerShell: $env:{API_KEY_ENV}='API_KEY_ANDA' "
            f"atau setx {API_KEY_ENV} 'API_KEY_ANDA'."
        )
    return key


def auth_headers(key: str, json_content: bool = False) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {key}"}
    if json_content:
        headers["Content-Type"] = "application/json"
    return headers


def decode_response(response: requests.Response, action: str) -> dict[str, Any]:
    try:
        payload = response.json()
    except ValueError as exc:
        sample = (response.text or "")[:1000]
        raise WaveSpeedError(f"{action}: respons bukan JSON (HTTP {response.status_code}): {sample}") from exc
    if response.status_code >= 400:
        message = payload.get("message") if isinstance(payload, dict) else response.text
        raise WaveSpeedError(f"{action}: HTTP {response.status_code}: {message or payload}")
    if not isinstance(payload, dict):
        raise WaveSpeedError(f"{action}: format respons tidak sesuai: {payload!r}")
    code = payload.get("code")
    if code not in (None, 200):
        raise WaveSpeedError(f"{action} gagal [code={code}]: {payload.get('message', payload)}")
    return payload


def request_with_retry(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    json_body: dict[str, Any] | None = None,
    data: Any = None,
    timeout: tuple[int, int] = (15, 90),
    retries: int = 5,
) -> requests.Response:
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = requests.request(
                method, url, headers=headers, json=json_body, data=data, timeout=timeout
            )
            if response.status_code not in TRANSIENT_HTTP:
                return response
            retry_after = response.headers.get("Retry-After", "")
            delay = float(retry_after) if retry_after.replace(".", "", 1).isdigit() else min(30, 2 ** attempt)
            last_error = WaveSpeedError(f"HTTP {response.status_code}: {(response.text or '')[:500]}")
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_error = exc
            delay = min(30, 2 ** attempt)
        if attempt < retries:
            log(f"  koneksi sementara bermasalah; coba lagi dalam {delay:.0f} detik...")
            time.sleep(delay)
    raise WaveSpeedError(f"Request gagal setelah retry: {last_error}")


def fetch_models(key: str) -> list[dict[str, Any]]:
    response = request_with_retry("GET", MODELS_URL, headers=auth_headers(key), timeout=(10, 90))
    payload = decode_response(response, "Daftar model")
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise WaveSpeedError("Respons /models tidak memiliki data berupa array.")
    return [row for row in rows if isinstance(row, dict)]


def is_image_to_video_model(model: dict[str, Any]) -> bool:
    """Identify I2V endpoints using live type metadata, endpoint ID and description."""
    kind = model_type(model).replace("_", "-").replace(" ", "-")
    if kind in {"image-to-video", "image2video", "i2v"} or "image-to-video" in kind:
        return True
    searchable = " ".join(
        str(model.get(field) or "")
        for field in ("model_id", "name", "display_name", "title", "description", "type")
    ).lower()
    # Explicit I2V endpoint naming is reliable; avoid treating generic video editing
    # models as I2V merely because their schema has an image reference field.
    return bool(
        re.search(r"image[\s_-]*to[\s_-]*video", searchable)
        or re.search(r"(?:^|[/\s_-])i2v(?:$|[/\s_-])", searchable)
    )


def is_video_model(model: dict[str, Any]) -> bool:
    """Return True for video generation, editing, I2V, and video utility models."""
    kind = model_type(model)
    return "video" in kind or is_image_to_video_model(model) or (
        str(model.get("model_id") or "") in VIDEO_EDITING_MODEL_IDS
        or str(model.get("model_id") or "") in VIDEO_UPSCALER_MODEL_IDS
    )


def filter_catalog_models(models: list[dict[str, Any]], category: str = "all") -> list[dict[str, Any]]:
    """Filter the live catalog by model family or exact model type."""
    selected = (category or "all").strip().lower()
    if selected == "all":
        return list(models)
    if selected in {"video", "video-editing", "video-edit"}:
        return [m for m in models if is_video_model(m)]
    if selected in {"image-to-video", "image2video", "i2v"}:
        return [m for m in models if is_image_to_video_model(m)]
    if selected in {"text-to-video", "t2v"}:
        return [
            m for m in models
            if model_type(m) == "text-to-video"
            or re.search(r"text[\s_-]*to[\s_-]*video", " ".join(str(m.get(k) or "") for k in ("model_id", "name", "display_name", "title", "description")).lower())
        ]
    return [m for m in models if model_type(m) == selected]


def search_catalog_models(
    models: list[dict[str, Any]], query: str = "", category: str = "all"
) -> list[dict[str, Any]]:
    """Search model ID, name, display name, title, description, and type."""
    selected = filter_catalog_models(models, category)
    terms = [part for part in (query or "").lower().split() if part]
    if not terms:
        return sorted(selected, key=lambda m: (model_type(m), model_display_name(m).lower()))

    def searchable_text(model: dict[str, Any]) -> str:
        fields = (
            model.get("model_id"), model.get("name"), model.get("display_name"),
            model.get("title"), model.get("description"), model.get("type"),
        )
        return " ".join(str(x) for x in fields if x is not None).lower()

    matches = [m for m in selected if all(term in searchable_text(m) for term in terms)]
    return sorted(matches, key=lambda m: (sort_price(m), model_display_name(m).lower()))


def resolve_catalog_model(
    models: list[dict[str, Any]], reference: str
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Resolve exact model_id/name first, then a unique partial match."""
    needle = (reference or "").strip().lower()
    if not needle:
        return None, []
    exact_id = [m for m in models if str(m.get("model_id") or "").lower() == needle]
    if len(exact_id) == 1:
        return exact_id[0], exact_id
    exact_name = [
        m for m in models
        if any(str(m.get(field) or "").lower() == needle for field in ("display_name", "title", "name"))
    ]
    if len(exact_name) == 1:
        return exact_name[0], exact_name
    if exact_id or exact_name:
        matches = exact_id or exact_name
        return (matches[0] if len(matches) == 1 else None), matches
    partial = search_catalog_models(models, needle, "all")
    if len(partial) == 1:
        return partial[0], partial
    return None, partial


def model_request_schema(model: dict[str, Any]) -> dict[str, Any]:
    """Return the model's request schema (empty object when not published)."""
    return schema_for(model)


def print_search_results(models: list[dict[str, Any]]) -> None:
    print(f"\nHasil pencarian WaveSpeed: {len(models)} model")
    print("-" * 116)
    print(f"{'TYPE':<19}{'BASE PRICE':<15}{'MODEL NAME':<32}MODEL ID")
    print("-" * 116)
    for model in models:
        print(
            f"{model_type(model):<19}{fmt_usd(model.get('base_price')):<15}"
            f"{model_display_name(model)[:30]:<32}{model.get('model_id', '')}"
        )
    if not models:
        print("Tidak ada model yang cocok dengan kata kunci/filter tersebut.")


def print_model_check(model: dict[str, Any]) -> None:
    """Print a concise availability report for one catalog model."""
    print("STATUS: AVAILABLE (ditemukan di katalog live WaveSpeed)")
    print(f"Nama      : {model_display_name(model)}")
    print(f"Model ID  : {model.get('model_id', '')}")
    print(f"Tipe      : {model_type(model)}")
    print(f"Base price: {fmt_usd(model.get('base_price'))} USD")
    print(f"Deskripsi : {model.get('description') or '-'}")
    if "video" in model_type(model):
        print("Catatan   : Untuk video, gunakan --video file.mp4; gunakan --source untuk gambar referensi.")
    elif model_type(model) not in IMAGE_TYPES:
        print("Catatan   : Periksa request_schema dan masukkan media melalui --input-json/--video/--source sesuai field model.")


def export_models_file(models: list[dict[str, Any]], output: str) -> str:
    """Export catalog metadata as JSON or a compact CSV."""
    path = Path(output).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".csv":
        fields = ["model_id", "name", "display_name", "type", "base_price", "description"]
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for model in models:
                writer.writerow({field: model.get(field, "") for field in fields})
    else:
        payload = {
            "source": MODELS_URL,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "count": len(models),
            "models": models,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path.resolve())


def model_type(model: dict[str, Any]) -> str:
    return str(model.get("type") or "").strip().lower()


def schema_for(model: dict[str, Any]) -> dict[str, Any]:
    api_schema = model.get("api_schema") or {}
    schemas = api_schema.get("api_schemas") or []
    for item in schemas:
        if item.get("type") == "model_run" and isinstance(item.get("request_schema"), dict):
            return item["request_schema"]
    for item in schemas:
        if isinstance(item.get("request_schema"), dict):
            return item["request_schema"]
    return {}


def model_display_name(model: dict[str, Any]) -> str:
    return str(model.get("display_name") or model.get("title") or model.get("name") or model.get("model_id") or "(unknown)")


def fmt_usd(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "n/a"
    return f"${number:.6f}".rstrip("0").rstrip(".") if number else "$0"


def fetch_base_or_effective_price(key: str, model_id: str) -> dict[str, Any]:
    response = request_with_retry(
        "POST", PRICE_URL, headers=auth_headers(key, True), json_body={"model_id": model_id}, timeout=(10, 45), retries=2
    )
    payload = decode_response(response, f"Harga {model_id}")
    data = payload.get("data") or {}
    return data if isinstance(data, dict) else {}


def list_models(
    key: str,
    category: str = "all",
    effective_prices: bool = False,
    max_workers: int = 4,
) -> list[dict[str, Any]]:
    models = fetch_models(key)
    if category in {"video", "video-editing", "video-edit", "image-to-video", "image2video", "i2v", "text-to-video", "t2v"}:
        models = filter_catalog_models(models, category)
    elif category == "catalog":
        models = list(models)
    elif category != "all":
        models = [m for m in models if model_type(m) == category]
    else:
        # Preserve legacy behavior: --list-image-models defaults to T2I + I2I.
        models = [m for m in models if model_type(m) in IMAGE_TYPES]

    # Do not assume every model's base_price reflects account discounts.
    if effective_prices and models:
        log(f"Memeriksa harga efektif WaveSpeed untuk {len(models)} model...")
        with ThreadPoolExecutor(max_workers=max(1, min(max_workers, 8))) as pool:
            futures = {pool.submit(fetch_base_or_effective_price, key, str(m.get("model_id"))): m for m in models}
            for future in as_completed(futures):
                model = futures[future]
                try:
                    price_data = future.result()
                    model["_price_data"] = price_data
                    if price_data.get("discounted_price") is not None:
                        model["_effective_price"] = price_data.get("discounted_price")
                    if price_data.get("price") is not None:
                        model["_original_price"] = price_data.get("price")
                except Exception as exc:
                    model["_price_error"] = str(exc)
    return models


def sort_price(model: dict[str, Any], effective_prices: bool = False) -> float:
    value = model.get("_effective_price") if effective_prices else None
    if value is None:
        value = model.get("base_price")
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("inf")


def print_model_catalog(models: list[dict[str, Any]], effective_prices: bool = False) -> None:
    models = sorted(models, key=lambda m: (sort_price(m, effective_prices), model_display_name(m).lower()))
    checked = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    print(f"\nWaveSpeedAI Models — harga katalog per {checked}")
    print(f"Total model ditemukan: {len(models)}")
    if effective_prices:
        print("Harga utama: discounted_price akun (bila tersedia); fallback: base_price.")
    else:
        print("Harga utama: base_price dari katalog. Gunakan --effective-prices untuk diskon akun.")
    print("-" * 120)
    print(f"{'NO.':<5}{'TYPE':<18}{'PRICE':<15}{'MODEL NAME':<34}MODEL ID")
    print("-" * 120)
    for index, model in enumerate(models, 1):
        price = model.get("_effective_price") if effective_prices else None
        if price is None:
            price = model.get("base_price")
        kind = model_type(model)
        name = model_display_name(model)
        model_id = str(model.get("model_id") or "")
        print(f"{index:<5}{kind:<18}{fmt_usd(price):<15}{name[:32]:<34}{model_id}")
        if model.get("_price_error"):
            print(f"     Price API note: {model['_price_error']}")
    if not models:
        print("Tidak ada model kategori ini yang dikembalikan API untuk API key tersebut.")
    print("\nKeterangan: base_price adalah harga dasar katalog, bukan jaminan tagihan akhir.")
    print("Gunakan --estimate-price dengan input aktual untuk meminta kalkulasi parameter-spesifik.")


def _enum_values(spec: Any) -> list[Any]:
    if not isinstance(spec, dict):
        return []
    values = spec.get("enum")
    if isinstance(values, list):
        return values
    # Some published schemas express select options with oneOf/anyOf consts.
    for key in ("oneOf", "anyOf"):
        options = spec.get(key)
        if isinstance(options, list):
            found = [item.get("const") for item in options if isinstance(item, dict) and "const" in item]
            if found:
                return found
    return []


def _i2v_schema_hints(model: dict[str, Any]) -> tuple[str, str, str]:
    properties, _ = get_property_map(model)
    image_fields = [name for name in properties if re.search(r"image|frame|photo", name, re.I)]
    last_fields = [name for name in image_fields if re.search(r"last|end|ending", name, re.I)]
    first_fields = [name for name in image_fields if name not in last_fields]
    if not first_fields:
        first_fields = image_fields
    resolution_values: list[str] = []
    duration_values: list[str] = []
    for name, spec in properties.items():
        lowered = name.lower()
        if "resolution" in lowered or lowered in {"size", "video_size"}:
            resolution_values.extend(str(x) for x in _enum_values(spec))
        if "duration" in lowered or lowered in {"seconds", "length"}:
            duration_values.extend(str(x) for x in _enum_values(spec))
    # Keep display concise; schemas with free-form numeric fields still show their name.
    resolution_hint = ", ".join(dict.fromkeys(resolution_values)) or ("field available" if any("resolution" in x.lower() or x.lower() == "size" for x in properties) else "-")
    duration_hint = ", ".join(dict.fromkeys(duration_values)) or ("field available" if any("duration" in x.lower() for x in properties) else "-")
    return ",".join(first_fields) or "-", ",".join(last_fields) or "-", f"{resolution_hint} | {duration_hint}"


def print_image_to_video_catalog(models: list[dict[str, Any]], effective_prices: bool = False) -> None:
    """Print all Image-to-Video endpoints visible to the current API key."""
    rows = [m for m in models if is_image_to_video_model(m)]
    rows.sort(key=lambda m: (sort_price(m, effective_prices), model_display_name(m).lower()))
    checked = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    print(f"\nWaveSpeedAI Image-to-Video API — live catalog checked {checked}")
    print(f"Total I2V endpoints returned by this API key: {len(rows)}")
    print("Price column uses the catalog base price, or account discounted price when --effective-prices is set; billing units may differ by endpoint.")
    print("For exact resolution/duration pricing, use --check-price with a complete --input-json request.")
    print("-" * 154)
    print(f"{'NO.':<5}{'PRICE':<14}{'NAME':<31}{'IMAGE FIELD':<25}{'LAST FRAME':<20}{'RESOLUTION | DURATION':<34}MODEL ID")
    print("-" * 154)
    for index, model in enumerate(rows, 1):
        price = model.get("_effective_price") if effective_prices else None
        if price is None:
            price = model.get("base_price")
        first_fields, last_fields, options = _i2v_schema_hints(model)
        print(
            f"{index:<5}{fmt_usd(price):<14}{model_display_name(model)[:29]:<31}"
            f"{first_fields[:23]:<25}{last_fields[:18]:<20}{options[:32]:<34}{model.get('model_id', '')}"
        )
        if model.get("_price_error"):
            print(f"     price lookup warning: {model['_price_error']}")
    if not rows:
        print("Tidak ada endpoint Image-to-Video yang terdeteksi pada katalog API key ini.")
    print("\nGenerate: --model MODEL_ID --source first-frame.jpg --prompt 'motion prompt'")
    print("Last frame: tambah --last-image end-frame.jpg bila schema model mendukung field last_image/end_image.")
    print("Harga final ditentukan oleh parameter yang dikirim dan kalkulasi WaveSpeed saat submit.")


def print_video_editing_catalog(models: list[dict[str, Any]]) -> None:
    """Show the 25 curated video-editing endpoints and whether /models returns each."""
    by_id = {str(m.get("model_id") or ""): m for m in models}
    labels = {"prompt-edit": "PROMPT-BASED VIDEO EDITING", "swap": "CHARACTER / OBJECT SWAP", "post": "ERASING / POST-PRODUCTION"}
    print("\nWaveSpeedAI — curated video editing catalog (25 endpoints)")
    print("Availability is checked against the current API-key-visible /models catalog.")
    print("Not listed means the endpoint was not returned for this API key; verify with --check-model.")
    for group in ("prompt-edit", "swap", "post"):
        print(f"\n[{labels[group]}]")
        rows = [x for x in VIDEO_EDITING_CATALOG if x["group"] == group]
        for index, item in enumerate(rows, 1):
            model = by_id.get(item["model_id"])
            if model:
                status = "FOUND"
                price = fmt_usd(model.get("base_price"))
                type_name = model_type(model) or "unknown type"
            else:
                status, price, type_name = "NOT IN CATALOG", "n/a", "-"
            print(f"{status:<14} {price:<12} {item['name']}\n{'':14} {item['model_id']} ({type_name})")
    print(f"\nTotal curated endpoints: {len(VIDEO_EDITING_CATALOG)}")


def print_video_upscaler_catalog(
    models: list[dict[str, Any]] | None = None,
    effective_prices: bool = False,
    api_key: str | None = None,
) -> None:
    """Print the dated public price snapshot and optionally compare live account catalog prices."""
    by_id = {str(m.get("model_id") or ""): m for m in (models or [])}
    print(f"\nWaveSpeedAI Video Upscaler Collection — price snapshot {VIDEO_UPSCALER_PRICE_SNAPSHOT_DATE}")
    print("Prices in USD per input-video second. 'From' = collection page; 'Page base' = individual model page Generate price.")
    print("Final price can vary by input parameters; use --check-price with the actual request for a quote.")
    print("-" * 150)
    print(f"{'STATUS':<15}{'FROM/S':<12}{'PAGE BASE/S':<14}{'API BASE':<13}{'ACCOUNT':<13}{'MODEL':<36}MODEL ID")
    print("-" * 150)
    for item in sorted(VIDEO_UPSCALER_CATALOG, key=lambda row: (row["collection_from_price"], row["name"].lower())):
        model = by_id.get(item["model_id"])
        status = "SNAPSHOT ONLY" if models is None else ("FOUND" if model else "NOT IN CATALOG")
        api_base = fmt_usd(model.get("base_price")) if model and model.get("base_price") is not None else "-"
        account_price = "-"
        price_note = ""
        if effective_prices and model:
            try:
                data = fetch_base_or_effective_price(api_key or get_api_key(), item["model_id"])
                if data.get("discounted_price") is not None:
                    account_price = fmt_usd(data.get("discounted_price"))
                elif data.get("price") is not None:
                    account_price = fmt_usd(data.get("price"))
            except Exception as exc:
                price_note = f" | account-price lookup failed: {exc}"
        print(
            f"{status:<15}{fmt_usd(item['collection_from_price']):<12}"
            f"{fmt_usd(item['playground_base_price']):<14}{api_base:<13}{account_price:<13}"
            f"{item['name'][:34]:<36}{item['model_id']}"
        )
        if item.get("note"):
            print(f"{'':15}Note: {item['note']}{price_note}")
        if models is not None and not model:
            print(f"{'':15}Model not returned by this API key; public URL: {item['url']}")
    print("\nNotes:")
    print("- Starting prices from the collection page and individual-page base prices are both shown because they do not always match.")
    print("- API BASE is the base_price returned by your account-visible /models catalog when available.")
    print("- ACCOUNT is shown only when --effective-prices is requested; exact parameter-dependent quotes use --check-price MODEL_ID --input-json request.json.")
    print("- Sources: https://wavespeed.ai/video-upscaler-api and the individual model pages listed in VIDEO_UPSCALER_CATALOG.")


def export_prices_csv(models: list[dict[str, Any]], output: str, effective_prices: bool = False) -> str:
    path = Path(output).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["type", "name", "model_id", "base_price", "effective_price", "currency", "description", "i2v_detected", "image_fields", "last_frame_fields", "resolution_options", "duration_options"]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for m in sorted(models, key=lambda x: (sort_price(x, effective_prices), model_display_name(x).lower())):
            p = m.get("_price_data") or {}
            writer.writerow({
                "type": model_type(m),
                "name": model_display_name(m),
                "model_id": m.get("model_id", ""),
                "base_price": m.get("base_price", ""),
                "effective_price": p.get("discounted_price", ""),
                "currency": p.get("currency", "USD"),
                "description": m.get("description", ""),
                "i2v_detected": is_image_to_video_model(m),
                "image_fields": _i2v_schema_hints(m)[0] if is_image_to_video_model(m) else "",
                "last_frame_fields": _i2v_schema_hints(m)[1] if is_image_to_video_model(m) else "",
                "resolution_options": _i2v_schema_hints(m)[2].split(" | ", 1)[0] if is_image_to_video_model(m) else "",
                "duration_options": _i2v_schema_hints(m)[2].split(" | ", 1)[-1] if is_image_to_video_model(m) else "",
            })
    return str(path.resolve())


def print_price_snapshot() -> None:
    print(f"WaveSpeedAI — curated image price snapshot ({PRICE_SNAPSHOT_DATE})")
    print("Harga model pilihan dari halaman live WaveSpeed; bukan katalog penuh.")
    print("Harga USD, parameter/default dan jumlah referensi sesuai catatan.")
    print("-" * 112)
    for category, label in (("text-to-image", "TEXT-TO-IMAGE"), ("image-to-image", "IMAGE-TO-IMAGE")):
        print(f"\n{label}")
        rows = sorted((x for x in PRICE_SNAPSHOT if x["type"] == category), key=lambda x: x["price"])
        for i, item in enumerate(rows, 1):
            print(f"{i:>2}. {fmt_usd(item['price']):<12} {item['name']:<29} {item['note']}\n    {item['model_id']}")
    print("\nCatatan: snapshot ini contoh model kurasi. --list-image-models mengambil katalog yang tersedia untuk API key Anda.")


def read_json_object(value: str) -> dict[str, Any]:
    raw = value.lstrip()
    try:
        if raw.startswith("{"):
            obj = json.loads(value)
        else:
            candidate = Path(value).expanduser()
            if candidate.is_file():
                obj = json.loads(candidate.read_text(encoding="utf-8-sig"))
            else:
                obj = json.loads(value)
    except (OSError, json.JSONDecodeError) as exc:
        raise WaveSpeedError(f"--input-json harus berupa file JSON atau object JSON valid: {exc}") from exc
    if not isinstance(obj, dict):
        raise WaveSpeedError("Isi --input-json harus object JSON, bukan array/string.")
    # Accept either raw model input or {"input": {...}} wrappers.
    if isinstance(obj.get("input"), dict):
        return dict(obj["input"])
    return obj


def get_property_map(model: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    schema = schema_for(model)
    properties = schema.get("properties") or {}
    required = schema.get("required") or []
    return (properties if isinstance(properties, dict) else {}, required if isinstance(required, list) else [])


def default_model_input(model: dict[str, Any]) -> dict[str, Any]:
    properties, _ = get_property_map(model)
    data: dict[str, Any] = {}
    for name, spec in properties.items():
        if isinstance(spec, dict) and "default" in spec:
            data[name] = spec["default"]
    return data


def _preferred_schema_field(
    properties: dict[str, Any], required: list[str], preferred: list[str], descriptor_terms: tuple[str, ...]
) -> str | None:
    """Select a schema field, preferring required properties over optional aliases."""
    required_set = set(required)
    for name in preferred:
        if name in properties and name in required_set:
            return name
    for name in preferred:
        if name in properties:
            return name
    candidates = []
    for name, spec in properties.items():
        descriptor = f"{name} {spec.get('description', '') if isinstance(spec, dict) else ''}".lower()
        if any(term in descriptor for term in descriptor_terms):
            candidates.append(name)
    for name in candidates:
        if name in required_set:
            return name
    if len(candidates) == 1:
        return candidates[0]
    for name in candidates:
        if isinstance(properties.get(name), dict) and properties[name].get("type") == "array":
            return name
    return candidates[0] if candidates else None


def auto_image_input_field(model: dict[str, Any]) -> str:
    properties, required = get_property_map(model)
    field = _preferred_schema_field(
        properties, required,
        ["images", "first_image", "start_image", "first_frame", "start_frame", "image",
         "reference_images", "reference_image", "face_image", "character_image", "person_image",
         "image_url", "image_urls", "input_image", "image_input", "init_image", "source_image", "source_images"],
        ("image", "photo", "face", "first frame", "start frame", "initial frame"),
    )
    if field:
        return field
    raise WaveSpeedError(
        "Tidak bisa mendeteksi field gambar dari schema model. Gunakan --source-field NAMA_FIELD, "
        "--upload NAMA_FIELD=FILE, atau isi URL gambar melalui --input-json."
    )


def auto_last_image_input_field(model: dict[str, Any]) -> str:
    """Detect an optional end-frame image field from the selected model schema."""
    properties, _ = get_property_map(model)
    preferred = [
        "last_image", "end_image", "last_frame", "end_frame", "ending_image",
        "last_image_url", "end_image_url", "end_frame_url", "last_frame_url",
    ]
    for name in preferred:
        if name in properties:
            return name
    candidates = []
    for name, spec in properties.items():
        descriptor = f"{name} {spec.get('description', '') if isinstance(spec, dict) else ''}".lower()
        if any(term in descriptor for term in ("last frame", "end frame", "ending frame", "last image", "end image")):
            candidates.append(name)
    if len(candidates) == 1:
        return candidates[0]
    raise WaveSpeedError(
        "Model ini tidak mengiklankan field last/end frame pada request schema. "
        "Periksa --model-schema; jangan gunakan --last-image untuk model ini."
    )


def auto_video_input_field(model: dict[str, Any]) -> str:
    """Find the source-video field, including array fields such as `videos`."""
    properties, required = get_property_map(model)
    field = _preferred_schema_field(
        properties, required,
        ["videos", "video", "video_url", "video_urls", "input_video", "source_video", "video_input", "video_uri"],
        ("video", "clip", "footage"),
    )
    if field:
        return field
    raise WaveSpeedError(
        "Tidak bisa mendeteksi field video dari schema model. Gunakan --video-field NAMA_FIELD, "
        "--upload NAMA_FIELD=FILE, atau isi URL video melalui --input-json."
    )


def parse_upload_assignments(assignments: list[str] | None) -> dict[str, list[str]]:
    """Parse repeatable --upload FIELD=PATH arguments."""
    grouped: dict[str, list[str]] = {}
    for item in assignments or []:
        field, separator, path = item.partition("=")
        field, path = field.strip(), path.strip()
        if not separator or not field or not path:
            raise WaveSpeedError(f"Format --upload salah: {item!r}. Gunakan FIELD=PATH.")
        grouped.setdefault(field, []).append(path)
    return grouped


def upload_file(path_text: str, key: str) -> str:
    path = Path(path_text).expanduser()
    if not path.is_file():
        raise WaveSpeedError(f"File media tidak ditemukan: {path_text}")
    size = path.stat().st_size
    if size <= 0:
        raise WaveSpeedError(f"File media kosong: {path}")
    if size > MAX_UPLOAD_BYTES:
        raise WaveSpeedError(f"File melebihi batas upload WaveSpeed 200 MB: {path.name}")
    content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    ticket_body: dict[str, Any] = {"filename": path.name, "size": size}
    if content_type:
        ticket_body["content_type"] = content_type
    log(f"Upload ke WaveSpeed: {path.name} ({size / (1024 * 1024):.2f} MB)")
    ticket_response = request_with_retry(
        "POST", UPLOAD_TICKET_URL, headers=auth_headers(key, True), json_body=ticket_body, timeout=(15, 60)
    )
    ticket_data = decode_response(ticket_response, "Membuat upload ticket").get("data") or {}
    upload = ticket_data.get("upload") or {}
    upload_url = upload.get("url")
    upload_headers = upload.get("headers") or {}
    method = str(upload.get("method") or "PUT").upper()
    download_url = ticket_data.get("download_url")
    if not upload_url or not download_url:
        raise WaveSpeedError(f"Upload ticket tidak lengkap: {ticket_data}")
    # This is a pre-signed URL: do not send WaveSpeed Authorization to storage.
    put_response: requests.Response | None = None
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            # Reopen on every attempt so a retry never reuses an exhausted file handle.
            with path.open("rb") as handle:
                put_response = requests.request(
                    method, upload_url, headers=dict(upload_headers), data=handle, timeout=(30, 300)
                )
            if put_response.status_code not in TRANSIENT_HTTP:
                break
            last_error = WaveSpeedError(
                f"HTTP {put_response.status_code}: {(put_response.text or '')[:400]}"
            )
            retry_after = put_response.headers.get("Retry-After", "")
            delay = float(retry_after) if retry_after.replace(".", "", 1).isdigit() else min(20, 2 ** attempt)
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_error = exc
            delay = min(20, 2 ** attempt)
        if attempt < 3:
            log(f"  upload retry dalam {delay:.0f} detik...")
            time.sleep(delay)
    if put_response is None:
        raise WaveSpeedError(f"Upload bytes gagal: {last_error}")
    if put_response.status_code < 200 or put_response.status_code >= 300:
        raise WaveSpeedError(f"Upload bytes gagal: HTTP {put_response.status_code}: {put_response.text[:500]}")
    log(f"  uploaded: {path.name}")
    return str(download_url)


def build_input(
    model: dict[str, Any],
    prompt: str | None,
    input_json: str | None,
    source_files: list[str] | None,
    source_field: str | None,
    key: str,
    *,
    aspect: str | None = None,
    resolution: str | None = None,
    output_format: str | None = None,
    background: str | None = None,
    seed: int | None = None,
    num_images: int | None = None,
    video_file: str | list[str] | None = None,
    video_field: str | None = None,
    last_image_file: str | None = None,
    last_image_field: str | None = None,
    upload_assignments: list[str] | None = None,
) -> dict[str, Any]:
    properties, required = get_property_map(model)
    data = default_model_input(model)
    if input_json:
        data.update(read_json_object(input_json))
    if prompt:
        if "prompt" not in properties and properties:
            raise WaveSpeedError("Model ini tidak memiliki field 'prompt'. Gunakan field yang benar melalui --input-json.")
        data["prompt"] = prompt

    if aspect:
        field = "aspect_ratio" if "aspect_ratio" in properties else ("image_size" if "image_size" in properties else None)
        if not field:
            raise WaveSpeedError("Model ini tidak menunjukkan field aspect_ratio/image_size; atur melalui --input-json.")
        data[field] = aspect
    if resolution:
        field = next((name for name in ("resolution", "target_resolution", "output_resolution", "size") if name in properties), None)
        if not field:
            raise WaveSpeedError("Model ini tidak menunjukkan field resolution/size; atur melalui --input-json.")
        data[field] = resolution
    if output_format:
        if "output_format" not in properties:
            raise WaveSpeedError("Model ini tidak menunjukkan field output_format; atur melalui --input-json.")
        data["output_format"] = output_format
    if background:
        if "background" not in properties:
            raise WaveSpeedError("Model ini tidak menunjukkan dukungan parameter background; jangan mengasumsikan transparansi.")
        data["background"] = background
    if seed is not None:
        if "seed" not in properties:
            raise WaveSpeedError("Model ini tidak menunjukkan parameter seed.")
        data["seed"] = seed
    if num_images is not None:
        field = next((x for x in ("num_images", "n", "count") if x in properties), None)
        if not field:
            raise WaveSpeedError("Model ini tidak menunjukkan parameter jumlah gambar.")
        data[field] = num_images

    uploaded_fields: set[str] = set()

    def upload_to_field(field: str, paths: list[str]) -> None:
        if field not in properties:
            raise WaveSpeedError(f"Field upload '{field}' tidak ditemukan pada schema model.")
        if not paths:
            return
        if field in uploaded_fields:
            raise WaveSpeedError(f"Field '{field}' diisi lebih dari sekali. Gunakan satu metode upload per field.")
        uploaded_fields.add(field)
        uploaded = [upload_file(path, key) for path in paths]
        spec = properties.get(field, {})
        field_type = spec.get("type") if isinstance(spec, dict) else None
        is_array = field_type == "array"
        if is_array:
            min_items = spec.get("minItems") if isinstance(spec, dict) else None
            max_items = spec.get("maxItems") if isinstance(spec, dict) else None
            if isinstance(min_items, int) and len(uploaded) < min_items:
                raise WaveSpeedError(f"Field '{field}' memerlukan minimal {min_items} file; diterima {len(uploaded)}.")
            if isinstance(max_items, int) and len(uploaded) > max_items:
                raise WaveSpeedError(f"Field '{field}' menerima maksimal {max_items} file; diterima {len(uploaded)}.")
            data[field] = uploaded
        else:
            if len(uploaded) != 1:
                raise WaveSpeedError(f"Field '{field}' bersifat tunggal; kirim satu file saja atau gunakan field array sesuai schema.")
            data[field] = uploaded[0]

    # --source uploads reference images. The actual field name is schema-driven
    # (e.g. images for P-Video, image for PixVerse Swap or LTX Control).
    sources = source_files or []
    if sources:
        if model_type(model) == "text-to-image":
            raise WaveSpeedError("Model text-to-image tidak menerima --source. Gunakan model editing atau --input-json sesuai schema.")
        image_field = source_field or auto_image_input_field(model)
        upload_to_field(image_field, sources)

    # Optional ending frame for image-to-video models that publish a last/end-image field.
    if last_image_file:
        end_field = last_image_field or auto_last_image_input_field(model)
        upload_to_field(end_field, [last_image_file])

    # --video accepts one or more local clips. Models such as Auto Clip use an
    # array field `videos`; most video editors use a scalar `video` field.
    video_paths = [video_file] if isinstance(video_file, str) and video_file else list(video_file or [])
    video_paths = [path for path in video_paths if path]
    if video_paths:
        field = video_field or auto_video_input_field(model)
        upload_to_field(field, video_paths)

    # Explicit --upload FIELD=PATH handles audio references, masks, extra image
    # inputs, and any other file-valued schema property without guessing.
    explicit_uploads = parse_upload_assignments(upload_assignments)
    for field, paths in explicit_uploads.items():
        if field in {source_field, video_field} and field:
            raise WaveSpeedError(f"Field '{field}' sudah dipetakan melalui --source/--video; jangan unggah dua kali.")
        upload_to_field(field, paths)

    def is_missing(value: Any) -> bool:
        return value is None or value == "" or value == []

    missing = [field for field in required if field not in data or is_missing(data[field])]
    if missing:
        raise WaveSpeedError(
            "Parameter wajib belum tersedia: " + ", ".join(missing) + ". "
            "Periksa schema model dan lengkapi dengan --input-json, --video, atau --source."
        )
    if not data:
        raise WaveSpeedError("Input model kosong. Tambahkan --prompt atau --input-json.")
    return data


def estimate_price(key: str, model_id: str, input_data: dict[str, Any] | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"model_id": model_id}
    if input_data is not None:
        body["input"] = input_data
    response = request_with_retry(
        "POST", PRICE_URL, headers=auth_headers(key, True), json_body=body, timeout=(10, 60), retries=2
    )
    return decode_response(response, f"Estimasi harga {model_id}").get("data") or {}


def submit_task(key: str, model_id: str, input_data: dict[str, Any]) -> dict[str, Any]:
    url = f"{API_BASE}/{model_id.lstrip('/')}"
    log(f"[WaveSpeed] Submit model: {model_id}")
    # Do not automatically retry task submission. WaveSpeed warns that a retry
    # after an ambiguous failure can create a second billable prediction.
    try:
        response = request_with_retry(
            "POST", url, headers=auth_headers(key, True), json_body=input_data,
            timeout=(15, 90), retries=0,
        )
    except WaveSpeedError as exc:
        raise WaveSpeedError(
            f"Submit tidak dapat dipastikan selesai: {exc}. Periksa History/predictions WaveSpeed "
            "sebelum mencoba submit ulang agar tidak membuat tugas berbayar ganda."
        ) from exc
    payload = decode_response(response, "Submit prediction")
    data = payload.get("data") or {}
    if not isinstance(data, dict):
        raise WaveSpeedError(f"Respons submit tidak memiliki data object: {payload}")
    return data


def poll_result(key: str, task: dict[str, Any], poll_interval: float = 2.5, timeout_seconds: int = 3600) -> dict[str, Any]:
    prediction_id = task.get("id")
    if not prediction_id:
        # Synchronous result may be returned by a model/option; use it when present.
        if task.get("outputs") is not None or task.get("status") == "completed":
            return task
        raise WaveSpeedError(f"Respons submit tidak mengandung data.id: {task}")
    result_url = ((task.get("urls") or {}).get("get")) or f"{PREDICTIONS_URL}/{quote(str(prediction_id), safe='')}/result"
    started = time.monotonic()
    failures = 0
    while True:
        if timeout_seconds > 0 and time.monotonic() - started > timeout_seconds:
            raise WaveSpeedError(f"Timeout menunggu prediction {prediction_id} setelah {timeout_seconds} detik.")
        try:
            response = requests.get(result_url, headers=auth_headers(key), timeout=(15, 60))
            if response.status_code in TRANSIENT_HTTP:
                retry_after = response.headers.get("Retry-After", "")
                failures += 1
                delay = float(retry_after) if retry_after.replace(".", "", 1).isdigit() else min(30, 2 ** failures)
                log(f"  HTTP {response.status_code}; retry dalam {delay:.0f} detik")
                time.sleep(delay)
                continue
            payload = decode_response(response, "Polling prediction")
            data = payload.get("data") or {}
            status = str(data.get("status") or "").lower()
            if status == "completed":
                return data
            if status in FAILURE_STATUSES:
                raise WaveSpeedError(f"Prediction {prediction_id} berstatus {status}: {data.get('error') or data.get('message') or data}")
            elapsed = int(time.monotonic() - started)
            log(f"  status={status or 'processing'}; elapsed={elapsed}s")
            time.sleep(max(2.0, poll_interval))
        except (requests.ConnectionError, requests.Timeout) as exc:
            failures += 1
            delay = min(30, 2 ** failures)
            log(f"  koneksi polling terputus ({exc}); coba lagi dalam {delay} detik")
            time.sleep(delay)


def output_urls(outputs: Any) -> list[str]:
    found: list[str] = []
    def walk(value: Any) -> None:
        if isinstance(value, str):
            if value.startswith(("https://", "http://")) and value not in found:
                found.append(value)
        elif isinstance(value, dict):
            for key, item in value.items():
                if str(key).lower() in {"url", "image_url", "video_url", "video", "download_url", "file_url", "output_url", "output_video", "output_image"}:
                    walk(item)
                elif isinstance(item, (dict, list)):
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    walk(outputs)
    return found


def download_outputs(outputs: Any, output_dir: str) -> list[str]:
    urls = output_urls(outputs)
    if not urls:
        log("Tidak ada URL output langsung yang dapat diunduh; output JSON ditampilkan apa adanya.")
        return []
    folder = Path(output_dir).expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []
    for index, url in enumerate(urls, 1):
        name = Path(url.split("?", 1)[0]).name or f"output-{index}"
        target = folder / name
        log(f"Download output {index}/{len(urls)}: {target}")
        response = request_with_retry("GET", url, timeout=(20, 180), retries=3)
        if response.status_code >= 400:
            raise WaveSpeedError(f"Download gagal HTTP {response.status_code}: {url}")
        if not target.suffix:
            disposition = response.headers.get("Content-Disposition", "")
            match = re.search(r"filename\*?=(?:UTF-8''|\")?([^;\"]+)", disposition, re.IGNORECASE)
            if match:
                header_name = Path(match.group(1).strip().strip('\"')).name
                if Path(header_name).suffix:
                    target = target.with_name(header_name)
            if not target.suffix:
                content_type = (response.headers.get("Content-Type") or "").split(";", 1)[0].lower()
                extension = mimetypes.guess_extension(content_type) or ".bin"
                target = target.with_suffix(extension)
        if target.exists():
            target = folder / f"{target.stem}-{index}{target.suffix}"
        target.write_bytes(response.content)
        paths.append(str(target.resolve()))
    return paths


def generate_image(
    *,
    key: str,
    model_id: str,
    prompt: str = "",
    input_json: str = "",
    source_files: list[str] | None = None,
    source_field: str = "",
    video_file: str | list[str] = "",
    video_field: str = "",
    last_image_file: str = "",
    last_image_field: str = "",
    upload_assignments: list[str] | None = None,
    output_dir: str = "results/",
    no_download: bool = False,
    timeout_seconds: int = 3600,
    poll_interval: float = 2.5,
    estimate_only: bool = False,
    aspect: str = "",
    resolution: str = "",
    output_format: str = "",
    background: str = "",
    seed: int | None = None,
    num_images: int | None = None,
    print_input: bool = False,
) -> str:
    models = fetch_models(key)
    model = next((m for m in models if str(m.get("model_id", "")).lower() == model_id.lower()), None)
    if model is None:
        # Allow model name lookup only when it resolves uniquely.
        matches = [m for m in models if model_display_name(m).lower() == model_id.lower()]
        if len(matches) == 1:
            model = matches[0]
            model_id = str(model.get("model_id"))
        elif len(matches) > 1:
            raise WaveSpeedError(f"Nama model '{model_id}' tidak unik; gunakan model_id lengkap.")
        else:
            raise WaveSpeedError(f"Model ID tidak ditemukan/tersedia: {model_id}. Jalankan --search-model, --list-image-to-video, atau --list-video-models untuk mencari endpoint.")
    data = build_input(
        model=model, prompt=prompt or None, input_json=input_json or None,
        source_files=source_files, source_field=source_field or None, key=key,
        aspect=aspect or None, resolution=resolution or None,
        output_format=output_format or None, background=background or None,
        seed=seed, num_images=num_images,
        video_file=video_file or None, video_field=video_field or None,
        last_image_file=last_image_file or None, last_image_field=last_image_field or None,
        upload_assignments=upload_assignments,
    )
    if print_input:
        log("Input JSON:")
        print(json.dumps(data, ensure_ascii=False, indent=2))
    if estimate_only:
        price = estimate_price(key, model_id, data)
        print(json.dumps(price, ensure_ascii=False, indent=2))
        if price.get("discounted_price") is not None:
            log(f"Harga estimasi setelah diskon akun: {fmt_usd(price['discounted_price'])} {price.get('currency', 'USD')}")
        return json.dumps(price, ensure_ascii=False)
    # Show request-specific quote when possible, but do not block generation if pricing preview fails.
    try:
        price = estimate_price(key, model_id, data)
        if price.get("discounted_price") is not None:
            log(f"Estimasi biaya WaveSpeed: {fmt_usd(price['discounted_price'])} {price.get('currency', 'USD')}")
    except Exception as exc:
        log(f"Catatan: estimasi harga tidak tersedia sebelum submit ({exc}). WaveSpeed menghitung ulang saat submit.")
    task = submit_task(key, model_id, data)
    log(f"Prediction ID: {task.get('id', '(sync response)')}")
    result = poll_result(key, task, poll_interval=poll_interval, timeout_seconds=timeout_seconds)
    outputs = result.get("outputs", [])
    print("\nOutputs:")
    print(json.dumps(outputs, ensure_ascii=False, indent=2))
    if not no_download:
        saved = download_outputs(outputs, output_dir)
        if saved:
            print("\nSaved files:")
            for path in saved:
                print(path)
    return json.dumps(result, ensure_ascii=False)


def print_ai_guidance() -> None:
    print("WAVESPEED AI AGENT GUIDANCE — IMAGE + VIDEO")
    print("- Text-to-image: select a model with catalog type 'text-to-image'; provide a prompt.")
    print("- Image-to-image: select a model with catalog type 'image-to-image'; pass --source image(s).")
    print("- Image-to-video: run --list-image-to-video; pass the start frame with --source and optional end frame with --last-image.")
    print("- Use --effective-prices to compare account prices; use --check-price MODEL --input-json request.json for a resolution/duration-specific quote.")
    print("- Video editing / character swap: pass the source clip with --video and reference person image(s) with --source.")
    print("- Video upscaling: choose one of the IDs in VIDEO_UPSCALER_CATALOG and pass the source clip with --video.")
    print("- Video upscaler prices are parameter-dependent; use --show-video-upscaler-prices for the public snapshot and --check-price for a live input-specific quote.")
    print("- Read each model's live request_schema. Field names, image counts, durations, and options differ by model.")
    print("- Use --input-json for model-specific options such as roles, save_audio, ignore_audio, mode, and audio_mode.")
    print("- Local image/video files are uploaded using WaveSpeedAI direct upload; URLs can be supplied in --input-json.")
    print("- Price: query POST /api/v3/model/price with the exact model_id and request input; duration/resolution can affect video prices.")


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="WaveSpeedAI media CLI: image generation/editing, image-to-video, video editing/upscaling, live catalog, pricing and MCP.",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=(
            "EXAMPLES:\n"
            "  python wavespeed.py --list-image-models\n"
            "  python wavespeed.py --list-video-models\n"
            "  python wavespeed.py --list-image-to-video\n"
            "  python wavespeed.py --list-image-to-video --effective-prices --export-prices i2v-prices.csv\n"
            "  python wavespeed.py --list-all-models --export-models all-models.json\n"
            "  python wavespeed.py --list-video-editing-models\n"
            "  python wavespeed.py --list-video-upscalers\n"
            "  python wavespeed.py --show-video-upscaler-prices\n"
            "  python wavespeed.py --list-video-upscalers --effective-prices\n"
            "  python wavespeed.py --list-image-models --effective-prices\n"
            "  python wavespeed.py --search-model nano-banana\n"
            "  python wavespeed.py --check-model bytedance/seedream-v5.5/edit\n"
            "  python wavespeed.py --check-price bytedance/seedream-v5.5/edit\n"
            "  python wavespeed.py --model-schema bytedance/seedream-v5.5/edit\n"
            "  python wavespeed.py --export-models models.json\n"
            "  python wavespeed.py --model wavespeed-ai/z-image/turbo --prompt \"product photo\"\n"
            "  python wavespeed.py --model wavespeed-ai/wan-2.2/i2v-480p-ultra-fast --prompt \"Animate naturally\" --source first.jpg --estimate-price\n"
            "  python wavespeed.py --model alibaba/wan-3.0/image-to-video --prompt \"Camera push-in\" --source first.jpg --last-image last.jpg --input-json '{\"duration\":5,\"resolution\":\"720p\"}'\n"
            "  python wavespeed.py --model bytedance/seedream-v5.5/edit --prompt \"re-style this\" --source input.jpg\n"
            "  python wavespeed.py --model bytedance/seedream-v5.5/edit --prompt \"combine refs\" --source a.jpg b.jpg\n"
            "  python wavespeed.py --model bytedance/seedream-v5.5/edit --estimate-price --prompt \"retouch\" --source input.jpg\n"
            "  python wavespeed.py --model pruna-ai/p-video/replace --video input.mp4 --source character.png --resolution 720p\n"
            "  python wavespeed.py --model wavespeed-ai/openjutsu/character-swap --video input.mp4 --source person1.png person2.png --input-json '{\"roles\":[\"left person\",\"right person\"]}'\n"
            "  python wavespeed.py --mcp\n"
        ),
    )
    parser.add_argument("--model", help="WaveSpeed model_id from the model catalog")
    parser.add_argument("--prompt", help="text prompt / edit instruction")
    parser.add_argument("--input-json", help="model-specific JSON file or inline object")
    parser.add_argument("--source", "--image", nargs="+", default=[], metavar="IMAGE", help="local starting/reference image(s); for I2V this is the first frame")
    parser.add_argument("--source-field", help="override starting/reference-image input field detected from model schema")
    parser.add_argument("--last-image", metavar="IMAGE", help="optional local ending/last frame for I2V models whose live schema supports it")
    parser.add_argument("--last-image-field", help="override the last/end-frame image field detected from model schema")
    parser.add_argument("--video", nargs="+", default=[], metavar="VIDEO", help="one or more local source video files (supports array fields such as Auto Clip videos[])")
    parser.add_argument("--video-field", help="override source-video input field detected from model schema")
    parser.add_argument("--upload", action="append", default=[], metavar="FIELD=FILE", help="upload a local file to an exact schema field; repeat for arrays/audio/masks, e.g. --upload reference_audios=voice.wav")
    parser.add_argument("--aspect", help="aspect ratio; mapped only if schema supports aspect_ratio/image_size")
    parser.add_argument("--resolution", help="resolution value; maps to resolution/target_resolution/output_resolution/size when supported")
    parser.add_argument("--output-format", help="output_format value when supported by the model")
    parser.add_argument("--background", choices=["auto", "transparent", "opaque"], help="background mode only when supported by the chosen model")
    parser.add_argument("--seed", type=int, help="seed when supported by the chosen model")
    parser.add_argument("--num-images", type=int, help="number of outputs if the model schema provides n/num_images/count")
    parser.add_argument("--list-image-models", action="store_true", help="list all account-visible T2I + I2I models, sorted by price")
    parser.add_argument("--list-text-to-image", action="store_true", help="list only text-to-image models")
    parser.add_argument("--list-image-to-image", action="store_true", help="list only image-to-image models")
    parser.add_argument("--list-video-models", action="store_true", help="list all account-visible models with video types (generation/editing/upscaling)")
    parser.add_argument("--list-image-to-video", action="store_true", help="list all account-visible Image-to-Video endpoints, schema hints and prices")
    parser.add_argument("--list-text-to-video", action="store_true", help="list account-visible Text-to-Video endpoints")
    parser.add_argument("--list-all-models", action="store_true", help="list every model returned by the authenticated /models catalog")
    parser.add_argument("--list-video-editing-models", action="store_true", help="show curated editing/swap/post-production endpoints and live catalog availability")
    parser.add_argument("--list-video-upscalers", action="store_true", help="show the 15 curated video upscalers with live catalog availability and price fields")
    parser.add_argument("--show-video-upscaler-prices", action="store_true", help="show the dated public Video Upscaler Collection price snapshot (no API key required)")
    parser.add_argument("--search-model", metavar="KEYWORD", help="search live model catalog by keyword/name/model_id/description")
    parser.add_argument("--search-type", default="all", help="filter: all, video, image-to-video, text-to-video, video-editing, or an exact catalog type")
    parser.add_argument("--check-model", metavar="MODEL_ID_OR_NAME", help="check whether one model is present in the live catalog")
    parser.add_argument("--check-price", metavar="MODEL_ID_OR_NAME", help="check base price and account discount; combine with --input-json for a request-specific quote")
    parser.add_argument("--model-schema", metavar="MODEL_ID_OR_NAME", help="print required/optional input schema for a catalog model")
    parser.add_argument("--export-models", metavar="FILE", help="export the full live catalog to .json or .csv")
    parser.add_argument("--effective-prices", action="store_true", help="query account-specific discounted_price per model (more API calls)")
    parser.add_argument("--export-prices", metavar="CSV", help="export current model catalog/prices to CSV")
    parser.add_argument("--show-price-snapshot", action="store_true", help="show selected WaveSpeed image price snapshot checked on 2026-12-20 (no API call)")
    parser.add_argument("--show-agent-guidance", action="store_true", help="print image/video model selection guidance")
    parser.add_argument("--estimate-price", action="store_true", help="estimate the selected request price without generating")
    parser.add_argument("--api-key", help=f"override {API_KEY_ENV} environment variable")
    parser.add_argument("--mcp", action="store_true", help="run local MCP STDIO server for Goose/OpenCode")
    parser.add_argument("--out", default="results/", help="folder for downloaded outputs")
    parser.add_argument("--no-download", action="store_true", help="only display generated output URLs")
    parser.add_argument("--timeout", type=int, default=3600, help="maximum polling time in seconds; 0 means no client-side limit")
    parser.add_argument("--poll-interval", type=float, default=2.5, help="polling interval (minimum 2 seconds)")
    parser.add_argument("--print-input", action="store_true", help="print final input JSON sent to WaveSpeed")
    return parser


def run_mcp_server() -> None:
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise WaveSpeedError("MCP SDK belum terpasang. Jalankan: python -m pip install 'mcp>=1.30,<2'") from exc

    server = FastMCP("wavespeed-media")

    @server.tool()
    def wavespeed_list_image_models(category: str = "all", effective_prices: bool = False) -> str:
        """List current WaveSpeedAI image models, sorted by price. category: all, text-to-image, or image-to-image."""
        key = get_api_key()
        if category not in {"all", "text-to-image", "image-to-image"}:
            return "ERROR: category harus all, text-to-image, atau image-to-image. Gunakan wavespeed_list_video_models untuk video."
        try:
            models = list_models(key, category, effective_prices)
            # MCP returns concise tabular text.
            rows = [f"WaveSpeed image catalog ({len(models)} models), sorted by price:"]
            for m in sorted(models, key=lambda x: (sort_price(x, effective_prices), model_display_name(x).lower())):
                p = m.get("_effective_price") if effective_prices else None
                if p is None:
                    p = m.get("base_price")
                rows.append(f"{model_type(m)} | {fmt_usd(p)} | {model_display_name(m)} | {m.get('model_id')}")
            return "\n".join(rows)
        except Exception as exc:
            return f"ERROR WaveSpeed catalog: {exc}"

    @server.tool()
    def wavespeed_list_video_models() -> str:
        """List current WaveSpeed video models, including IDs in the curated video-editing directory, sorted by base price."""
        key = get_api_key()
        try:
            models = list_models(key, "video", False)
            rows = [f"WaveSpeed video catalog ({len(models)} models), sorted by base price:"]
            for m in sorted(models, key=lambda x: (sort_price(x, False), model_display_name(x).lower())):
                rows.append(f"{model_type(m)} | {fmt_usd(m.get('base_price'))} | {model_display_name(m)} | {m.get('model_id')}")
            return "\n".join(rows)
        except Exception as exc:
            return f"ERROR WaveSpeed video catalog: {exc}"

    @server.tool()
    def wavespeed_list_image_to_video_models(effective_prices: bool = False) -> str:
        """List every Image-to-Video endpoint returned by the live /models catalog, with prices and schema hints."""
        key = get_api_key()
        try:
            models = list_models(key, "image-to-video", effective_prices)
            rows = [f"WaveSpeed Image-to-Video catalog ({len(models)} endpoints):"]
            for model in sorted(models, key=lambda x: (sort_price(x, effective_prices), model_display_name(x).lower())):
                price = model.get("_effective_price") if effective_prices else None
                if price is None:
                    price = model.get("base_price")
                first_fields, last_fields, options = _i2v_schema_hints(model)
                rows.append(
                    f"{fmt_usd(price)} | {model_display_name(model)} | {model.get('model_id')}"
                    f" | image={first_fields} | last={last_fields} | resolution/duration={options}"
                )
            rows.append("For exact request pricing, call wavespeed_check_model_price with input_json containing actual resolution/duration parameters.")
            return "\n".join(rows)
        except Exception as exc:
            return f"ERROR WaveSpeed I2V catalog: {exc}"


    @server.tool()
    def wavespeed_list_video_editing_models() -> str:
        """Show the 25 curated video-editing/swap/post-production model IDs and live availability for this API key."""
        key = get_api_key()
        try:
            models = fetch_models(key)
            by_id = {str(m.get("model_id") or ""): m for m in models}
            rows = ["WaveSpeed curated video editing catalog:"]
            for item in VIDEO_EDITING_CATALOG:
                model = by_id.get(item["model_id"])
                status = "FOUND" if model else "NOT IN CATALOG"
                price = fmt_usd(model.get("base_price")) if model else "n/a"
                rows.append(f"{status} | {price} | {item['name']} | {item['model_id']} | {item['url']}")
            return "\n".join(rows)
        except Exception as exc:
            return f"ERROR WaveSpeed curated video catalog: {exc}"

    @server.tool()
    def wavespeed_list_video_upscalers(effective_prices: bool = False) -> str:
        """List the 15 curated WaveSpeed video-upscaler endpoints with current catalog availability and dated public price snapshots."""
        key = get_api_key()
        try:
            models = fetch_models(key)
            by_id = {str(m.get("model_id") or ""): m for m in models}
            rows = [f"WaveSpeed video upscalers — public snapshot {VIDEO_UPSCALER_PRICE_SNAPSHOT_DATE} (USD/second)"]
            for item in sorted(VIDEO_UPSCALER_CATALOG, key=lambda row: row["collection_from_price"]):
                model = by_id.get(item["model_id"])
                api_base = model.get("base_price") if model else None
                account_price = ""
                if effective_prices and model:
                    try:
                        price_data = fetch_base_or_effective_price(key, item["model_id"])
                        account_price = price_data.get("discounted_price", price_data.get("price", ""))
                    except Exception:
                        account_price = "lookup-error"
                rows.append(
                    f"{'FOUND' if model else 'NOT IN CATALOG'} | from {fmt_usd(item['collection_from_price'])}/s"
                    f" | page base {fmt_usd(item['playground_base_price'])}/s"
                    f" | API base {fmt_usd(api_base) if api_base is not None else 'n/a'}"
                    f" | account {fmt_usd(account_price) if isinstance(account_price, (int, float, str)) and account_price != '' and account_price != 'lookup-error' else account_price or 'n/a'}"
                    f" | {item['name']} | {item['model_id']} | {item['url']}"
                )
            rows.append("Prices vary by request inputs; use wavespeed_check_model_price with the exact model input for a quote.")
            return "\n".join(rows)
        except Exception as exc:
            return f"ERROR WaveSpeed video-upscaler catalog: {exc}"

    @server.tool()
    def wavespeed_search_models(query: str = "", category: str = "all") -> str:
        """Search the live WaveSpeedAI model catalog by keyword. category may be all, text-to-image, image-to-image, or another exact model type."""
        key = get_api_key()
        try:
            matches = search_catalog_models(fetch_models(key), query, category)
            rows = []
            for model in matches:
                rows.append({
                    "model_id": model.get("model_id"),
                    "name": model_display_name(model),
                    "type": model_type(model),
                    "base_price": model.get("base_price"),
                    "description": model.get("description", ""),
                })
            return json.dumps({"count": len(rows), "models": rows}, ensure_ascii=False, indent=2)
        except Exception as exc:
            return f"ERROR WaveSpeed model search: {exc}"

    @server.tool()
    def wavespeed_check_model(model_reference: str) -> str:
        """Check whether a model ID/name exists in WaveSpeed's live catalog and return its type, price, and schema."""
        key = get_api_key()
        try:
            models = fetch_models(key)
            model, matches = resolve_catalog_model(models, model_reference)
            if model:
                return json.dumps({
                    "available": True,
                    "model_id": model.get("model_id"),
                    "name": model_display_name(model),
                    "type": model_type(model),
                    "base_price": model.get("base_price"),
                    "description": model.get("description", ""),
                    "request_schema": model_request_schema(model),
                }, ensure_ascii=False, indent=2)
            suggestions = [{"model_id": m.get("model_id"), "name": model_display_name(m), "type": model_type(m)} for m in matches[:10]]
            return json.dumps({"available": False, "query": model_reference, "suggestions": suggestions}, ensure_ascii=False, indent=2)
        except Exception as exc:
            return f"ERROR WaveSpeed model availability: {exc}"

    @server.tool()
    def wavespeed_check_model_price(model_reference: str, input_json: str = "") -> str:
        """Return base price/discount when input_json is omitted, or estimate exact request price from an input JSON object/file."""
        key = get_api_key()
        try:
            model, matches = resolve_catalog_model(fetch_models(key), model_reference)
            if not model:
                return json.dumps({"available": False, "query": model_reference, "matches": [m.get("model_id") for m in matches[:10]]}, ensure_ascii=False)
            data = read_json_object(input_json) if input_json else None
            result = estimate_price(key, str(model.get("model_id")), data)
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as exc:
            return f"ERROR WaveSpeed pricing: {exc}"

    @server.tool()
    def wavespeed_get_model_schema(model_reference: str) -> str:
        """Fetch the live request schema for a WaveSpeed model, including required and optional fields."""
        key = get_api_key()
        try:
            model, matches = resolve_catalog_model(fetch_models(key), model_reference)
            if not model:
                return json.dumps({"available": False, "query": model_reference, "matches": [m.get("model_id") for m in matches[:10]]}, ensure_ascii=False)
            properties, required = get_property_map(model)
            result = {
                "model_id": model.get("model_id"),
                "name": model_display_name(model),
                "type": model_type(model),
                "required": required,
                "properties": properties,
                "request_schema": model_request_schema(model),
            }
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as exc:
            return f"ERROR WaveSpeed model schema: {exc}"

    @server.tool()
    def wavespeed_estimate_image_price(model_id: str, input_json: str = "") -> str:
        """Estimate WaveSpeedAI price. input_json may be a JSON object string or path; omit it to return base price and effective account discount."""
        key = get_api_key()
        try:
            data = read_json_object(input_json) if input_json else None
            result = estimate_price(key, model_id, data)
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as exc:
            return f"ERROR WaveSpeed pricing: {exc}"

    @server.tool()
    def wavespeed_estimate_model_price(model_id: str, input_json: str = "") -> str:
        """Estimate pricing for any WaveSpeed model (image, video, audio, or editing). input_json may be a JSON object string or file path."""
        key = get_api_key()
        try:
            data = read_json_object(input_json) if input_json else None
            result = estimate_price(key, model_id, data)
            return json.dumps(result, ensure_ascii=False, indent=2)
        except Exception as exc:
            return f"ERROR WaveSpeed model pricing: {exc}"

    @server.tool()
    def wavespeed_generate_image(
        model_id: str,
        prompt: str = "",
        input_json: str = "",
        source_files_json: str = "[]",
        source_field: str = "",
        output_dir: str = "results/",
        no_download: bool = False,
        timeout_seconds: int = 3600,
    ) -> str:
        """Generate with a WaveSpeedAI image model. source_files_json is a JSON array of local image paths. Use input_json for model-specific settings."""
        key = get_api_key()
        try:
            source_files = json.loads(source_files_json or "[]")
            if not isinstance(source_files, list) or not all(isinstance(x, str) for x in source_files):
                return "ERROR: source_files_json harus berupa JSON array string path."
            return generate_image(
                key=key, model_id=model_id, prompt=prompt, input_json=input_json,
                source_files=source_files, source_field=source_field,
                output_dir=output_dir, no_download=no_download,
                timeout_seconds=timeout_seconds,
            )
        except Exception as exc:
            return f"ERROR WaveSpeed generation: {exc}"

    @server.tool()
    def wavespeed_generate_video(
        model_id: str,
        video_file: str = "",
        video_files_json: str = "[]",
        reference_images_json: str = "[]",
        uploads_json: str = "{}",
        prompt: str = "",
        input_json: str = "",
        source_field: str = "",
        video_field: str = "",
        output_dir: str = "results/",
        no_download: bool = False,
        timeout_seconds: int = 3600,
    ) -> str:
        """Run any schema-compatible WaveSpeed video or image-to-video model. For I2V, pass the starting frame in reference_images_json and the model ID; for editors, pass video_file/video_files_json. uploads_json maps extra schema media fields (end frames, audio, masks) to local paths."""
        key = get_api_key()
        try:
            reference_images = json.loads(reference_images_json or "[]")
            video_files = json.loads(video_files_json or "[]")
            uploads_obj = json.loads(uploads_json or "{}")
            if not isinstance(video_files, list) or not all(isinstance(x, str) for x in video_files):
                return "ERROR: video_files_json harus berupa JSON array string path."
            if video_file:
                video_files = [video_file] + video_files
            if not isinstance(reference_images, list) or not all(isinstance(x, str) for x in reference_images):
                return "ERROR: reference_images_json harus berupa JSON array string path."
            if not isinstance(uploads_obj, dict):
                return "ERROR: uploads_json harus berupa object {field: path atau [paths]}."
            upload_assignments = []
            for field, paths in uploads_obj.items():
                values = paths if isinstance(paths, list) else [paths]
                if not all(isinstance(x, str) for x in values):
                    return f"ERROR: uploads_json field {field!r} harus berisi path string."
                upload_assignments.extend(f"{field}={path}" for path in values)
            return generate_image(
                key=key, model_id=model_id, prompt=prompt, input_json=input_json,
                source_files=reference_images, source_field=source_field,
                video_file=video_files, video_field=video_field, upload_assignments=upload_assignments,
                output_dir=output_dir, no_download=no_download,
                timeout_seconds=timeout_seconds,
            )
        except Exception as exc:
            return f"ERROR WaveSpeed video generation: {exc}"

    @server.tool()
    def wavespeed_generate_image_to_video(
        model_id: str,
        first_image_file: str,
        last_image_file: str = "",
        prompt: str = "",
        input_json: str = "",
        output_dir: str = "results/",
        no_download: bool = False,
        timeout_seconds: int = 3600,
    ) -> str:
        """Generate an I2V clip from a local first frame and optional last frame. Model input fields are read from the live schema."""
        key = get_api_key()
        try:
            return generate_image(
                key=key, model_id=model_id, prompt=prompt, input_json=input_json,
                source_files=[first_image_file], last_image_file=last_image_file,
                output_dir=output_dir, no_download=no_download,
                timeout_seconds=timeout_seconds,
            )
        except Exception as exc:
            return f"ERROR WaveSpeed image-to-video generation: {exc}"


    @server.tool()
    def wavespeed_image_agent_guidance() -> str:
        """Explain how to choose WaveSpeed image/video models and pass references."""
        return (
            "WaveSpeed media agent guidance:\n"
            "- T2I uses a text-to-image model and a prompt.\n"
            "- I2I uses --source for local source/reference image(s).\n"
            "- I2V: call wavespeed_list_image_to_video_models; generate with wavespeed_generate_image_to_video (first frame + optional last frame).\n"
            "- CLI I2V: --model MODEL_ID --source first.jpg --last-image last.jpg --prompt 'motion'.\n"
            "- Video editing / character swap uses --video for one or more source clips and --source for reference images.\n"
            "- Video upscale: use any ID from VIDEO_UPSCALER_CATALOG with the video_file argument / --video; inspect the live schema first.\n"
            "- Current public upscaler price snapshot: wavespeed_list_video_upscalers; check exact input cost with wavespeed_check_model_price.\n"
            "- Array-valued source fields (for example Auto Clip `videos`) are populated automatically when the schema declares an array.\n"
            "- Use repeated --upload FIELD=PATH for audio references, mask images, and any extra schema media fields.\n"
            "- Check the live request_schema before generation; use input_json for model-specific fields such as roles/audio options.\n"
            "- Video models can have strict duration, image-count, resolution, and format limits.\n"
            "- Availability: wavespeed_check_model. Schema: wavespeed_get_model_schema. Search: wavespeed_search_models.\n"
            "- Price: request an input-specific estimate with wavespeed_check_model_price and exact input JSON."
        )

    server.run(transport="stdio")


def main() -> int:
    parser = make_parser()
    args = parser.parse_args()
    if args.show_price_snapshot:
        print_price_snapshot()
        return 0
    if args.show_video_upscaler_prices:
        print_video_upscaler_catalog()
        return 0
    if args.show_agent_guidance:
        print_ai_guidance()
        return 0
    if args.mcp:
        try:
            run_mcp_server()
            return 0
        except (WaveSpeedError, OSError) as exc:
            print(f"\nERROR: {exc}", file=sys.stderr)
            return 1
    wants_discovery = any((
        args.list_image_models, args.list_text_to_image, args.list_image_to_image, args.list_video_models, args.list_image_to_video, args.list_text_to_video, args.list_all_models, args.list_video_editing_models, args.list_video_upscalers,
        args.export_prices, args.search_model, args.check_model, args.check_price,
        args.model_schema, args.export_models,
    ))
    if wants_discovery:
        try:
            key = get_api_key(args.api_key)

            if args.search_model is not None:
                matches = search_catalog_models(fetch_models(key), args.search_model, args.search_type)
                print_search_results(matches)
                return 0 if matches else 2

            if args.check_model:
                models = fetch_models(key)
                model, matches = resolve_catalog_model(models, args.check_model)
                if model:
                    print_model_check(model)
                    return 0
                print(f"STATUS: NOT FOUND / NOT AVAILABLE: {args.check_model}")
                if matches:
                    print("Model yang mungkin dimaksud:")
                    print_search_results(matches[:10])
                return 2

            if args.check_price:
                models = fetch_models(key)
                model, matches = resolve_catalog_model(models, args.check_price)
                if not model:
                    raise WaveSpeedError(
                        f"Model '{args.check_price}' tidak ditemukan secara unik di katalog. "
                        "Gunakan --search-model untuk mencari model yang benar."
                    )
                has_quote_inputs = bool(
                    args.input_json or args.prompt or args.source or args.last_image or args.video or args.upload or args.aspect or args.resolution
                    or args.output_format or args.background or args.seed is not None
                    or args.num_images is not None
                )
                quote_input = None
                if has_quote_inputs:
                    quote_input = build_input(
                        model=model,
                        prompt=args.prompt or None,
                        input_json=args.input_json or None,
                        source_files=args.source,
                        source_field=args.source_field or None,
                        key=key,
                        aspect=args.aspect or None,
                        resolution=args.resolution or None,
                        output_format=args.output_format or None,
                        background=args.background or None,
                        seed=args.seed,
                        num_images=args.num_images,
                        video_file=args.video or None,
                        video_field=args.video_field or None,
                        last_image_file=args.last_image or None,
                        last_image_field=args.last_image_field or None,
                        upload_assignments=args.upload,
                    )
                price_data = estimate_price(key, str(model.get("model_id")), quote_input)
                print(f"Model      : {model_display_name(model)}")
                print(f"Model ID   : {model.get('model_id')}")
                print(f"Tipe       : {model_type(model)}")
                print(f"Mode       : {'estimasi sesuai input' if quote_input is not None else 'harga dasar + diskon akun'}")
                print(f"Harga awal : {fmt_usd(price_data.get('price'))} {price_data.get('currency', 'USD')}")
                print(f"Harga bayar: {fmt_usd(price_data.get('discounted_price'))} {price_data.get('currency', 'USD')}")
                if price_data.get("discount_rate") is not None:
                    print(f"Discount rate: {price_data.get('discount_rate')}% dari harga normal")
                print("\nRaw pricing response:")
                print(json.dumps(price_data, ensure_ascii=False, indent=2))
                if quote_input is not None:
                    print("\nCatatan: estimasi mengikuti input yang dikirim. Parameter wajib yang belum diisi dapat membuat estimasi lebih rendah.")
                return 0

            if args.model_schema:
                models = fetch_models(key)
                model, matches = resolve_catalog_model(models, args.model_schema)
                if not model:
                    raise WaveSpeedError(
                        f"Model '{args.model_schema}' tidak ditemukan secara unik. "
                        "Gunakan --search-model untuk mencari model."
                    )
                properties, required = get_property_map(model)
                payload = {
                    "model_id": model.get("model_id"),
                    "name": model_display_name(model),
                    "type": model_type(model),
                    "required": required,
                    "properties": properties,
                    "request_schema": model_request_schema(model),
                }
                print(json.dumps(payload, ensure_ascii=False, indent=2))
                return 0

            if args.export_models:
                models = fetch_models(key)
                saved = export_models_file(models, args.export_models)
                print(f"Total model: {len(models)}\nKatalog tersimpan: {saved}")
                return 0

            if args.list_video_editing_models:
                live_models = fetch_models(key)
                print_video_editing_catalog(live_models)
                return 0

            if args.list_video_upscalers:
                live_models = fetch_models(key)
                print_video_upscaler_catalog(live_models, effective_prices=args.effective_prices, api_key=key)
                return 0

            if args.list_image_to_video:
                models = list_models(key, "image-to-video", effective_prices=args.effective_prices)
                print_image_to_video_catalog(models, args.effective_prices)
                if args.export_prices:
                    print(f"\nCSV tersimpan: {export_prices_csv(models, args.export_prices, args.effective_prices)}")
                return 0

            category = "all"
            if args.list_text_to_image:
                category = "text-to-image"
            elif args.list_image_to_image:
                category = "image-to-image"
            elif args.list_video_models:
                category = "video"
            elif args.list_text_to_video:
                category = "text-to-video"
            elif args.list_all_models:
                category = "catalog"
            models = list_models(key, category, effective_prices=args.effective_prices)
            print_model_catalog(models, args.effective_prices)
            if args.export_prices:
                print(f"\nCSV tersimpan: {export_prices_csv(models, args.export_prices, args.effective_prices)}")
            return 0
        except (WaveSpeedError, requests.RequestException, OSError) as exc:
            print(f"\nERROR: {exc}", file=sys.stderr)
            return 1
    if not args.model:
        parser.error("Gunakan --model untuk generasi, --list-image-models/--list-image-to-video/--list-video-models/--list-all-models/--list-video-editing-models/--list-video-upscalers untuk katalog, --show-video-upscaler-prices untuk snapshot harga, --search-model untuk pencarian, atau --check-model/--check-price/--model-schema untuk pemeriksaan model.")
    try:
        key = get_api_key(args.api_key)
        generate_image(
            key=key,
            model_id=args.model,
            prompt=args.prompt or "",
            input_json=args.input_json or "",
            source_files=args.source,
            source_field=args.source_field or "",
            video_file=args.video or [],
            video_field=args.video_field or "",
            last_image_file=args.last_image or "",
            last_image_field=args.last_image_field or "",
            upload_assignments=args.upload,
            output_dir=args.out,
            no_download=args.no_download,
            timeout_seconds=max(0, args.timeout),
            poll_interval=max(2.0, args.poll_interval),
            estimate_only=args.estimate_price,
            aspect=args.aspect or "",
            resolution=args.resolution or "",
            output_format=args.output_format or "",
            background=args.background or "",
            seed=args.seed,
            num_images=args.num_images,
            print_input=args.print_input,
        )
        return 0
    except (WaveSpeedError, requests.RequestException, OSError) as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nDihentikan oleh pengguna.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
