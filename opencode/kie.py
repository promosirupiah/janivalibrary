#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kie.py - universal KIE.ai CLI + MCP server for Media and LLM.

MODES:
  - media (default): image/video/audio Market tasks, upload, polling, download.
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

MEDIA EXAMPLES:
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
import json
import mimetypes
import os
import re
import sys
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

try:
    import requests
except ImportError:
    raise SystemExit("Library 'requests' belum terpasang. Jalankan: python -m pip install requests")

API_BASE = "https://api.kie.ai"
UPLOAD_BASE = "https://kieai.redpandaai.co"
CREATE_URL = f"{API_BASE}/api/v1/jobs/createTask"
STATUS_URL = f"{API_BASE}/api/v1/jobs/recordInfo"
UPLOAD_URL = f"{UPLOAD_BASE}/api/file-stream-upload"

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
        if args.background == "transparent" and variant != "economy":
            if resolution != "1K" or out_format not in ("png", "webp", "gif"):
                raise KieError("GPT Image 2.6 transparent untuk Flare/Sunburst hanya 1K dan png/webp/gif")
        return model, inp

    raise KieError(f"Preset tidak dikenal: {args.preset}")


def print_presets() -> None:
    print("Preset siap pakai:")
    for name, item in PRESETS.items():
        print(f"  {name:<8} {item['description']}")
    print("\nModel lain: gunakan --model MODEL_ID --input-json input.json")
    print("Market: https://kie.ai/market")
    print("Dokumentasi: https://docs.kie.ai/market/quickstart")


def print_examples() -> None:
    examples = {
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
    print("  python kie.py --model seedream/5-5-text-to-image --input-json seedream55.json")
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
        input_json: str,
        output_dir: str = "results/",
        no_download: bool = False,
        timeout_seconds: int = 3600,
        poll_interval: float = 3.0,
    ) -> str:
        """Run a KIE Market image/video/audio task. input_json must follow that model's documented input schema; @file:path uploads local files."""
        key = os.environ.get("KIE_API_KEY", "").strip()
        if not key:
            return "ERROR: KIE_API_KEY environment variable is not set."
        try:
            input_data = read_json_arg(input_json)
            return run_media_generic(
                key=key,
                model=model,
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
            "\nCek model dan harga:\n"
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
    parser.add_argument("--input-json", help="path JSON atau JSON inline untuk mode media")
    parser.add_argument("--prompt", help="prompt untuk preset/media atau pesan user pada mode chat")
    parser.add_argument("--source", nargs="*", default=[], metavar="FILE", help="file lokal untuk media preset atau --source-field mode universal")
    parser.add_argument("--source-field", default="image_urls", help="nama field input JSON untuk --source mode media")
    parser.add_argument("--mask", help="file mask lokal untuk preset yang mendukungnya")
    parser.add_argument("--markup", help="file atau URL markup untuk GPT Image 2.6")
    parser.add_argument("--variant", choices=["sunburst", "flare", "economy"], help="varian GPT Image preset")
    parser.add_argument("--aspect", help="aspect ratio; aturan mengikuti model media")
    parser.add_argument("--resolution", choices=["1K", "2K", "4K"], help="resolusi media; aturan mengikuti model")
    parser.add_argument("--quality", choices=["low", "medium", "high", "xhigh", "max", "auto"], help="quality GPT Image 2.6")
    parser.add_argument("--background", choices=["opaque", "transparent", "auto"], help="background jika didukung model media")
    parser.add_argument("--output-format", choices=["png", "jpeg", "webp", "gif", "svg"], help="format output jika didukung model media")
    parser.add_argument("--width", type=int, help="width khusus FLUX 3")
    parser.add_argument("--height", type=int, help="height khusus FLUX 3")
    parser.add_argument("--num-images", type=int, help="jumlah gambar FLUX 3 (1-4)")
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

    if args.list_presets:
        print_presets()
        return 0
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

        # Media mode: preserve the original preset and generic Market workflow.
        file_cache: dict[str, str] = {}
        if args.preset:
            if not args.prompt:
                raise KieError("--prompt wajib untuk preset")
            uploaded = [upload_file(path, key) for path in args.source]
            args.key = key
            model, input_data = build_preset_input(args, uploaded)
        else:
            if not args.model:
                parser.error("mode media membutuhkan --preset atau --model (atau gunakan --list-presets)")
            if not args.input_json:
                parser.error("mode media dengan --model membutuhkan --input-json")
            input_data = read_json_arg(args.input_json)
            if args.prompt is not None:
                input_data["prompt"] = args.prompt
            if args.source:
                uploaded = [upload_file(path, key) for path in args.source]
                old_value = input_data.get(args.source_field)
                if old_value is None:
                    input_data[args.source_field] = uploaded
                elif isinstance(old_value, list):
                    input_data[args.source_field] = old_value + uploaded
                else:
                    raise KieError(f"Field {args.source_field} pada JSON harus berupa array agar --source bisa ditambahkan")
            input_data = resolve_file_placeholders(input_data, key, file_cache)
            model = args.model.strip()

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
