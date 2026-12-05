#!/usr/bin/env python
"""kie-gpt-image-2-5-image2image.py - generate gambar via KIE.ai GPT Image 2.5 image-to-image.

Alur: upload gambar sumber lokal ke KIE File Upload API -> buat task
gpt-image-2-5-{sunburst|flare}-image-to-image -> polling recordInfo ->
download hasil ke folder output.

Contoh pakai:
    # image-to-image (dengan --source)
    python kie-gpt-image-2-5-image2image.py ^
      --source "S-01-9001/01-Porcelain Doll in Burgundy Sparkles.png" ^
               "S-01-9001/02-Mannequin Doll in a Warehouse.png" ^
      --prompt "buat foto 1:1 full body berdiri di gudang pose kaku seperti boneka" ^
      --aspect 1:1 --resolution 1K --out S-01-9001/

    # text-to-image (tanpa --source, otomatis)
    python kie-gpt-image-2-5-image2image.py ^
      --prompt "poster boneka silikon dengan gaun merah marun" --aspect 9:16 --out poster.png

    # varian cepat + banner lebar 2K
    python kie-gpt-image-2-5-image2image.py --source ref.png ^
      --prompt "spanduk lebar produk" --model flare --aspect 16:9 --resolution 2K --out banner.png

Kebutuhan: KIE_API_KEY di environment (atau --api-key), library `requests`.
Catatan penting dari dokumentasi KIE:
  - parameter referensi WAJIB `input_urls` (bukan image_urls; image_urls diam-diam diabaikan)
  - respons HTTP selalu 200; periksa field `code` di body (402 kredit habis, 429 rate limit)
  - file upload dihapus setelah 24 jam; URL hasil dihapus setelah 14 hari (script langsung download)
"""

import argparse
import json
import os
import sys
import time
import uuid

try:
    import requests
except ImportError:
    sys.exit("Library 'requests' belum terpasang. Jalankan: pip install requests")

API_BASE = "https://api.kie.ai"
UPLOAD_BASE = "https://kieai.redpandaai.co"
MODELS = {
    "sunburst": {
        "i2i": "gpt-image-2-5-sunburst-image-to-image",
        "t2i": "gpt-image-2-5-sunburst-text-to-image",
    },
    "flare": {
        "i2i": "gpt-image-2-5-flare-image-to-image",
        "t2i": "gpt-image-2-5-flare-text-to-image",
    },
}
# Daftar lengkap sesuai https://kie.ai/gpt-image-2-5 (playground + OpenAPI docs).
# Rasio dalam 1K_ONLY hanya tersedia untuk resolusi 1K.
ASPECTS = ["auto", "1:1",
           "2:1", "1:2", "3:1", "1:3",
           "3:2", "2:3", "4:3", "3:4",
           "5:4", "4:5", "16:9", "9:16",
           "21:9", "9:21", "27:16", "16:27", "9:8", "8:9"]
ONE_K_ONLY = ("27:16", "16:27", "9:8", "8:9", "9:21")
RESOLUTION_CREDITS = {"1K": 6, "2K": 10, "4K": 16}
POLL_INTERVAL = 5
POLL_TIMEOUT = 600


def die(msg):
    sys.exit(f"ERROR: {msg}")


def get_api_key(args):
    key = args.api_key or os.environ.get("KIE_API_KEY")
    if not key:
        die("KIE_API_KEY tidak ditemukan di environment. Set dengan `setx KIE_API_KEY <key>` "
            "atau pakai --api-key.")
    return key


def check_code(payload, action):
    code = payload.get("code")
    if code != 200:
        hints = {401: "API key salah/tidak berizin",
                 402: "kredit tidak cukup (cek: GET /api/v1/chat/credit)",
                 429: "rate limit terlampaui, coba lagi beberapa detik",
                 422: "parameter tidak valid",
                 455: "sedang maintenance",
                 500: "server error"}
        hint = hints.get(code, "")
        die(f"{action} gagal [code={code}] {payload.get('msg', '')} {hint}".strip())
    return payload


def upload_sources(paths, key):
    """Upload file lokal, return list URL publik (berlaku 24 jam)."""
    urls = []
    for p in paths:
        if not os.path.isfile(p):
            die(f"Sumber tidak ditemukan: {p}")
        size = os.path.getsize(p)
        if size > 30 * 1024 * 1024:
            die(f"File melebihi 30MB: {p}")
        name = f"{uuid.uuid4().hex[:8]}-{os.path.basename(p)}".replace(" ", "-")
        with open(p, "rb") as fh:
            r = requests.post(
                f"{UPLOAD_BASE}/api/file-stream-upload",
                headers={"Authorization": f"Bearer {key}"},
                files={"file": (name, fh)},
                data={"uploadPath": "kie-i2i-refs", "fileName": name},
                timeout=120,
            )
        payload = r.json()
        if not payload.get("success") or payload.get("code") != 200:
            die(f"Upload gagal untuk {p}: {payload.get('msg')}")
        url = payload["data"]["downloadUrl"]
        print(f"  uploaded  {p}  ->  {url}")
        urls.append(url)
    return urls


def create_task(key, model, prompt, input_urls, aspect, resolution, background):
    body = {
        "model": model,
        "input": {
            "prompt": prompt,
            "aspect_ratio": aspect,
            "resolution": resolution,
        },
    }
    if input_urls:
        body["input"]["input_urls"] = input_urls
    if background:
        body["input"]["background"] = background
    r = requests.post(f"{API_BASE}/api/v1/jobs/createTask",
                      headers={"Authorization": f"Bearer {key}",
                               "Content-Type": "application/json"},
                      json=body, timeout=60)
    payload = check_code(r.json(), "createTask")
    return payload["data"]["taskId"]


def poll_task(key, task_id):
    """Tunggu sampai success/fail; return dict data rekaman tugas."""
    t0 = time.time()
    state = ""
    while time.time() - t0 < POLL_TIMEOUT:
        r = requests.get(f"{API_BASE}/api/v1/jobs/recordInfo",
                         headers={"Authorization": f"Bearer {key}"},
                         params={"taskId": task_id}, timeout=60)
        payload = check_code(r.json(), "recordInfo")
        data = payload["data"]
        state = data.get("state", "")
        if state == "success":
            return data
        if state == "fail":
            die(f"Task gagal: failCode={data.get('failCode')} failMsg={data.get('failMsg')}")
        print(f"  state={state or 'waiting'}  ({time.time() - t0:.0f}s)", flush=True)
        time.sleep(POLL_INTERVAL)
    die(f"Task {task_id} timeout setelah {POLL_TIMEOUT}s (state terakhir: {state})")


def download_results(key, data, out):
    result = json.loads(data.get("resultJson") or "{}")
    urls = result.get("resultUrls") or []
    if not urls:
        die("Task success tapi tidak ada resultUrls")
    os.makedirs(out if os.path.isdir(out) or out.endswith(("\\", "/")) else os.path.dirname(out) or ".", exist_ok=True)
    is_dir = out.endswith(("\\", "/")) or os.path.isdir(out)
    saved = []
    for i, u in enumerate(urls, 1):
        rr = requests.get(u, timeout=300)
        rr.raise_for_status()
        ext = os.path.splitext(u.split("?")[0])[1] or ".png"
        if is_dir:
            path = os.path.join(out, f"kie-{data['taskId'][:8]}-{i:02d}{ext}")
        else:
            path = out if len(urls) == 1 else f"{os.path.splitext(out)[0]}-{i:02d}{ext}"
        with open(path, "wb") as fh:
            fh.write(rr.content)
        print(f"  saved  {path}  ({len(rr.content) / 1024:.0f} KB)")
        saved.append(path)
    return saved


def main():
    ap = argparse.ArgumentParser(
        description="Generate gambar dengan KIE.ai GPT Image 2.5 image-to-image "
                    "(referensi dari file lokal, otomatis diupload dulu).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Contoh pakai:")[1])
    ap.add_argument("--source", nargs="*", default=[], metavar="FILE",
                    help="1-16 gambar sumber lokal (JPEG/PNG/WEBP, maks 30MB/file); "
                         "tanpa --source otomatis mode text-to-image")
    ap.add_argument("--prompt", required=True, help="Prompt dalam bahasa apa pun, maks 20000 karakter")
    ap.add_argument("--model", choices=sorted(MODELS), default="sunburst",
                    help="sunburst=kualitas (default), flare=lebih cepat; "
                         "mode i2i/t2i dipilih otomatis dari ada/tidaknya --source")
    ap.add_argument("--aspect", choices=ASPECTS, default="auto", metavar="R",
                    help="rasio aspek: auto, 1:1, 2:1, 1:2, 3:1, 1:3, 3:2, 2:3, 4:3, 3:4, "
                         "5:4, 4:5, 16:9, 9:16, 21:9, 9:21, 27:16, 16:27, 9:8, 8:9 "
                         "(27:16/16:27/9:8/8:9/9:21 hanya untuk 1K)")
    ap.add_argument("--resolution", choices=["1K", "2K", "4K"], default="1K", metavar="N",
                    help="resolusi: 1K=6 kredit, 2K=10 kredit, 4K=16 kredit per gambar")
    ap.add_argument("--background", choices=["transparent", "opaque", "auto"],
                    help="transparan hanya didukung di 1K")
    ap.add_argument("--out", default="out/", metavar="PATH",
                    help="folder (akhiri /) atau nama file hasil; default out/")
    ap.add_argument("--api-key", help="override KIE_API_KEY dari environment")
    ap.add_argument("--no-download", action="store_true",
                    help="hanya cetak URL hasil, jangan unduh")
    args = ap.parse_args()

    if len(args.source) > 16:
        die("Maksimal 16 gambar sumber")
    if args.aspect in ONE_K_ONLY and args.resolution != "1K":
        die(f"Rasio {args.aspect} hanya tersedia untuk resolusi 1K "
            f"(dokumentasi: 2K/4K akan gagal dengan error 'overloaded')")
    est = RESOLUTION_CREDITS[args.resolution]
    print(f"Estimasi biaya: {est} kredit/gambar ({args.resolution})")

    key = get_api_key(args)
    mode = "i2i" if args.source else "t2i"
    model_name = MODELS[args.model][mode]
    print(f"Mode: {mode} ({'image-to-image' if args.source else 'text-to-image'}) "
          f"-> {model_name}")

    if args.source:
        print(f"[1/4] Upload {len(args.source)} sumber...")
        urls = upload_sources(args.source, key)
    else:
        print("[1/4] Tidak ada sumber, lewati upload (text-to-image)")
        urls = None

    print(f"[2/4] createTask ({model_name}, {args.aspect}, {args.resolution})...")
    task_id = create_task(key, model_name, args.prompt, urls,
                          args.aspect, args.resolution, args.background)
    print(f"  taskId = {task_id}")

    print("[3/4] Menunggu hasil...")
    data = poll_task(key, task_id)
    print(f"  success dalam {data.get('costTime', '?')}s, "
          f"kredit terpakai: {data.get('creditsConsumed', '?')}")

    print("[4/4] Mengunduh hasil...")
    if args.no_download:
        print(json.loads(data["resultJson"])["resultUrls"])
    else:
        saved = download_results(key, data, args.out)
        print(f"\nSelesai: {len(saved)} gambar tersimpan.")


if __name__ == "__main__":
    main()
