#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wavespeed.py - WaveSpeedAI Text-to-Image and Image-to-Image CLI + MCP.

WaveSpeedAI only. This script does not call KIE.ai or any other image provider.

INSTALL:
    python -m pip install requests
    # Optional MCP support for Goose / OpenCode (Python 3.10+):
    python -m pip install "mcp>=1.30,<2"

API KEY (Windows PowerShell):
    $env:WAVESPEED_API_KEY = "YOUR_WAVESPEED_API_KEY"
    setx WAVESPEED_API_KEY "YOUR_WAVESPEED_API_KEY"

CATALOG / SEARCH / PRICING:
    python wavespeed.py --list-image-models
    python wavespeed.py --list-image-models --effective-prices
    python wavespeed.py --search-model nano-banana
    python wavespeed.py --search-model seedream --search-type image-to-image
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

PRICE ESTIMATE:
    python wavespeed.py --model bytedance/seedream-v5.5/edit --estimate-price --prompt "retouch portrait" --source input.jpg
    python wavespeed.py --model bytedance/seedream-v5.5 --estimate-price --prompt "product photo" --input-json options.json

RAW JSON:
    python wavespeed.py --model MODEL_ID --input-json request.json
    # For model-specific/advanced parameters, use the exact request schema from the model page.

MCP:
    python wavespeed.py --mcp

Notes:
- Model catalog and prices are fetched from WaveSpeedAI when you run discovery commands.
- Search, availability checks, and schema inspection use the live model catalog.
- The pricing API returns the base price and account discount; an input object requests a parameter-specific estimate.
- Base price is not always the final charge; dynamic inputs can affect the price.
- For image-to-image, local files are uploaded using WaveSpeedAI's direct-upload API.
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


def filter_catalog_models(models: list[dict[str, Any]], category: str = "all") -> list[dict[str, Any]]:
    """Filter the live catalog by exact model type; 'all' keeps every type."""
    selected = (category or "all").strip().lower()
    if selected == "all":
        return list(models)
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
    if model_type(model) not in IMAGE_TYPES:
        print("Catatan   : Model tersedia, tetapi bukan endpoint T2I/I2I yang dijalankan oleh script gambar ini.")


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
    if category != "all":
        models = [m for m in models if model_type(m) == category]
    else:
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
    print(f"\nWaveSpeedAI Image Models — harga katalog per {checked}")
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


def export_prices_csv(models: list[dict[str, Any]], output: str, effective_prices: bool = False) -> str:
    path = Path(output).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["type", "name", "model_id", "base_price", "effective_price", "currency", "description"]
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


def auto_image_input_field(model: dict[str, Any]) -> str:
    properties, _ = get_property_map(model)
    preferred = [
        "images", "image", "image_url", "image_urls", "input_image", "image_input",
        "reference_images", "reference_image", "init_image", "source_image", "source_images",
    ]
    for name in preferred:
        if name in properties:
            return name
    # Fallback to a schema property whose name/description suggests an image input.
    candidates = []
    for name, spec in properties.items():
        descriptor = f"{name} {spec.get('description', '') if isinstance(spec, dict) else ''}".lower()
        if "image" in descriptor or "photo" in descriptor:
            candidates.append(name)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        # Prefer arrays, then the first stable schema field.
        for name in candidates:
            if isinstance(properties.get(name), dict) and properties[name].get("type") == "array":
                return name
        return candidates[0]
    raise WaveSpeedError(
        "Tidak bisa mendeteksi field gambar dari schema model. Gunakan --source-field NAMA_FIELD "
        "atau kirim URL gambar melalui --input-json."
    )


def upload_file(path_text: str, key: str) -> str:
    path = Path(path_text).expanduser()
    if not path.is_file():
        raise WaveSpeedError(f"File gambar tidak ditemukan: {path_text}")
    size = path.stat().st_size
    if size <= 0:
        raise WaveSpeedError(f"File gambar kosong: {path}")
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
) -> dict[str, Any]:
    properties, required = get_property_map(model)
    data = default_model_input(model)
    if input_json:
        data.update(read_json_object(input_json))
    if prompt:
        data["prompt"] = prompt

    if aspect:
        field = "aspect_ratio" if "aspect_ratio" in properties else ("image_size" if "image_size" in properties else None)
        if not field:
            raise WaveSpeedError("Model ini tidak menunjukkan field aspect_ratio/image_size; atur melalui --input-json.")
        data[field] = aspect
    if resolution:
        field = "resolution" if "resolution" in properties else ("size" if "size" in properties else None)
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

    sources = source_files or []
    if sources:
        if model_type(model) != "image-to-image":
            raise WaveSpeedError(
                f"Model {model.get('model_id')} bertipe {model_type(model)}, bukan image-to-image. "
                "Jangan kirim --source ke endpoint text-to-image."
            )
        field = source_field or auto_image_input_field(model)
        if field not in properties:
            raise WaveSpeedError(f"Field --source-field '{field}' tidak ada pada schema model.")
        uploaded = [upload_file(p, key) for p in sources]
        field_type = properties[field].get("type") if isinstance(properties[field], dict) else None
        if field_type == "array" or field in {"images", "image_urls", "reference_images", "source_images"}:
            data[field] = uploaded
        else:
            if len(uploaded) != 1:
                raise WaveSpeedError(f"Field gambar '{field}' bersifat tunggal; model hanya menerima satu file --source.")
            data[field] = uploaded[0]

    missing = [field for field in required if field not in data or data[field] in (None, "")]
    if model_type(model) == "image-to-image":
        image_field = source_field or next(
            (name for name in ("images", "image", "image_url", "image_urls", "input_image", "image_input", "reference_images", "reference_image", "init_image", "source_image") if name in properties),
            None,
        )
        if image_field:
            image_value = data.get(image_field)
            no_reference = image_value in (None, "", [])
            if no_reference:
                raise WaveSpeedError(
                    f"Model image-to-image memerlukan gambar referensi pada field '{image_field}'. "
                    "Gunakan --source file1.jpg atau isi URL gambar pada --input-json."
                )
    if missing:
        raise WaveSpeedError(
            "Parameter wajib belum tersedia: " + ", ".join(missing) + ". "
            "Periksa schema model dan lengkapi dengan --input-json/--source."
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
    response = request_with_retry(
        "POST", url, headers=auth_headers(key, True), json_body=input_data, timeout=(15, 90), retries=2
    )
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
                if str(key).lower() in {"url", "image_url", "download_url", "file_url", "output_url"}:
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
        name = Path(url.split("?", 1)[0]).name or f"image-{index}.png"
        if not Path(name).suffix:
            name += ".png"
        target = folder / name
        if target.exists():
            target = folder / f"{target.stem}-{index}{target.suffix}"
        log(f"Download output {index}/{len(urls)}: {target}")
        response = request_with_retry("GET", url, timeout=(20, 180), retries=3)
        if response.status_code >= 400:
            raise WaveSpeedError(f"Download gagal HTTP {response.status_code}: {url}")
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
            raise WaveSpeedError(f"Model ID tidak ditemukan/tersedia: {model_id}. Jalankan --list-image-models.")
    if model_type(model) not in IMAGE_TYPES:
        raise WaveSpeedError(f"Model {model_id} bertipe {model_type(model)!r}; script ini khusus text-to-image dan image-to-image.")
    data = build_input(
        model=model, prompt=prompt or None, input_json=input_json or None,
        source_files=source_files, source_field=source_field or None, key=key,
        aspect=aspect or None, resolution=resolution or None,
        output_format=output_format or None, background=background or None,
        seed=seed, num_images=num_images,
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
    print("WAVESPEED AI AGENT GUIDANCE — IMAGE GENERATION")
    print("- Text-to-image: use a model with catalog type 'text-to-image'; requires a descriptive prompt.")
    print("- Image-to-image: use a model with catalog type 'image-to-image'; pass at least one source image.")
    print("- Multiple references: only send multiple images when the selected model schema allows an array/multiple files.")
    print("- Read each model's request_schema; image field names and resolution/quality parameters differ by model.")
    print("- Transparent background: only use background='transparent' when the model schema/docs explicitly support it; request PNG where supported. Prompt wording alone does not guarantee an alpha channel.")
    print("- Price: query POST /api/v3/model/price using the complete model_id and exact input parameters. Base price can differ from the final charge.")


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="WaveSpeedAI-only image generation CLI: Text-to-Image, Image-to-Image, live catalog, pricing and MCP.",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=(
            "EXAMPLES:\n"
            "  python wavespeed.py --list-image-models\n"
            "  python wavespeed.py --list-image-models --effective-prices\n"
            "  python wavespeed.py --search-model nano-banana\n"
            "  python wavespeed.py --check-model bytedance/seedream-v5.5/edit\n"
            "  python wavespeed.py --check-price bytedance/seedream-v5.5/edit\n"
            "  python wavespeed.py --model-schema bytedance/seedream-v5.5/edit\n"
            "  python wavespeed.py --export-models models.json\n"
            "  python wavespeed.py --model wavespeed-ai/z-image/turbo --prompt \"product photo\"\n"
            "  python wavespeed.py --model bytedance/seedream-v5.5/edit --prompt \"re-style this\" --source input.jpg\n"
            "  python wavespeed.py --model bytedance/seedream-v5.5/edit --prompt \"combine refs\" --source a.jpg b.jpg\n"
            "  python wavespeed.py --model bytedance/seedream-v5.5/edit --estimate-price --prompt \"retouch\" --source input.jpg\n"
            "  python wavespeed.py --mcp\n"
        ),
    )
    parser.add_argument("--model", help="WaveSpeed model_id from the model catalog")
    parser.add_argument("--prompt", help="text prompt / edit instruction")
    parser.add_argument("--input-json", help="model-specific JSON file or inline object")
    parser.add_argument("--source", nargs="+", default=[], metavar="IMAGE", help="local image file(s) for image-to-image models")
    parser.add_argument("--source-field", help="override image input field detected from model schema")
    parser.add_argument("--aspect", help="aspect ratio; mapped only if schema supports aspect_ratio/image_size")
    parser.add_argument("--resolution", help="resolution value as required by the model schema (for example 1k, 2k, 1024*1024)")
    parser.add_argument("--output-format", help="output_format value when supported by the model")
    parser.add_argument("--background", choices=["auto", "transparent", "opaque"], help="background mode only when supported by the chosen model")
    parser.add_argument("--seed", type=int, help="seed when supported by the chosen model")
    parser.add_argument("--num-images", type=int, help="number of outputs if the model schema provides n/num_images/count")
    parser.add_argument("--list-image-models", action="store_true", help="list all account-visible T2I + I2I models, sorted by price")
    parser.add_argument("--list-text-to-image", action="store_true", help="list only text-to-image models")
    parser.add_argument("--list-image-to-image", action="store_true", help="list only image-to-image models")
    parser.add_argument("--search-model", metavar="KEYWORD", help="search live model catalog by keyword/name/model_id/description")
    parser.add_argument("--search-type", default="all", help="optional exact model type filter; e.g. all, text-to-image, image-to-image, text-to-video")
    parser.add_argument("--check-model", metavar="MODEL_ID_OR_NAME", help="check whether one model is present in the live catalog")
    parser.add_argument("--check-price", metavar="MODEL_ID_OR_NAME", help="check base price and account discount; combine with --input-json for a request-specific quote")
    parser.add_argument("--model-schema", metavar="MODEL_ID_OR_NAME", help="print required/optional input schema for a catalog model")
    parser.add_argument("--export-models", metavar="FILE", help="export the full live catalog to .json or .csv")
    parser.add_argument("--effective-prices", action="store_true", help="query account-specific discounted_price per model (more API calls)")
    parser.add_argument("--export-prices", metavar="CSV", help="export current model catalog/prices to CSV")
    parser.add_argument("--show-price-snapshot", action="store_true", help="show selected WaveSpeed image prices checked on 2026-12-20 (no API call)")
    parser.add_argument("--show-agent-guidance", action="store_true", help="print image-model selection and transparent-background rules")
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

    server = FastMCP("wavespeed-image")

    @server.tool()
    def wavespeed_list_image_models(category: str = "all", effective_prices: bool = False) -> str:
        """List current WaveSpeedAI text-to-image and image-to-image models, sorted by price. category: all, text-to-image, or image-to-image."""
        key = get_api_key()
        if category not in {"all", "text-to-image", "image-to-image"}:
            return "ERROR: category harus all, text-to-image, atau image-to-image."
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
        """Generate with a WaveSpeedAI T2I or I2I model. For I2I, source_files_json is a JSON array of local image paths. Use input_json for model-specific settings."""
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
    def wavespeed_image_agent_guidance() -> str:
        """Explain how to choose WaveSpeed text-to-image vs image-to-image and when transparency is safe to request."""
        return (
            "WaveSpeed image agent guidance:\n"
            "- T2I uses catalog type text-to-image and prompt.\n"
            "- I2I uses catalog type image-to-image, prompt and local source file(s).\n"
            "- Read the selected model's request_schema; source field names and supported parameters differ.\n"
            "- Transparent background must be supported by the model; background='transparent' is not universal. Prompt wording alone does not create alpha.\n"
            "- Search: use wavespeed_search_models with a keyword and optional exact catalog type.\n"
            "- Availability: use wavespeed_check_model before selecting a model.\n"
            "- Schema: use wavespeed_get_model_schema to inspect required and optional parameters.\n"
            "- Price: use wavespeed_check_model_price without input_json for base price/discount, or with exact input_json for a dynamic quote. Base price can differ from the final charge."
        )

    server.run(transport="stdio")


def main() -> int:
    parser = make_parser()
    args = parser.parse_args()
    if args.show_price_snapshot:
        print_price_snapshot()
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
        args.list_image_models, args.list_text_to_image, args.list_image_to_image,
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
                    args.input_json or args.prompt or args.source or args.aspect or args.resolution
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

            category = "all"
            if args.list_text_to_image:
                category = "text-to-image"
            elif args.list_image_to_image:
                category = "image-to-image"
            models = list_models(key, category, effective_prices=args.effective_prices)
            print_model_catalog(models, args.effective_prices)
            if args.export_prices:
                print(f"\nCSV tersimpan: {export_prices_csv(models, args.export_prices, args.effective_prices)}")
            return 0
        except (WaveSpeedError, requests.RequestException, OSError) as exc:
            print(f"\nERROR: {exc}", file=sys.stderr)
            return 1
    if not args.model:
        parser.error("Gunakan --model untuk generasi, --list-image-models untuk katalog, --search-model untuk pencarian, atau --check-model/--check-price/--model-schema untuk pemeriksaan model.")
    try:
        key = get_api_key(args.api_key)
        generate_image(
            key=key,
            model_id=args.model,
            prompt=args.prompt or "",
            input_json=args.input_json or "",
            source_files=args.source,
            source_field=args.source_field or "",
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
