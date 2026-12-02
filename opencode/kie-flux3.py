#!/usr/bin/env python
"""kie-flux3.py - generate gambar via KIE.ai FLUX 3 Klein (text-to-image & edit/image-to-image).

Mode dipilih otomatis: dengan --source -> flux-3/klein-edit-image,
tanpa --source -> flux-3/klein-text-to-image.
Alur: upload sumber lokal ke KIE File Upload API -> createTask -> polling recordInfo ->
download hasil.

Contoh pakai:
    # text-to-image
    python kie-flux3.py --prompt "boneka silikon berdiri di gudang, fotografi katalog" ^
      --aspect 9:16 --out poster.png

    # edit / image-to-image dengan referensi lokal (otomatis diupload)
    python kie-flux3.py --source "S-01-9007/montage-S-01-9007-001.jpg" ^
      --prompt "ubah menjadi foto full body berdiri di lorong gudang, hapus stiker" ^
      --aspect 9:16 --out "S-01-9007/02-S-01-9007-flux.png"

    # ukuran piksel eksplisit (mengabaikan --aspect dan --resolution)
    python kie-flux3.py --prompt "banner" --width 2000 --height 800 --out banner.png

    # 4 varian sekaligus dengan seed tetap untuk iterasi
    python kie-flux3.py --prompt "..." --num-images 4 --seed 42 --out varian/

Kebutuhan: KIE_API_KEY di environment (atau --api-key), library `requests`.
Catatan penting dari dokumentasi https://kie.ai/flux-3 :
  - ID model memakai GARIS MIRING: `flux-3/klein-text-to-image`, `flux-3/klein-edit-image`
  - field gambar referensi untuk mode edit adalah `image_urls` (bukan `input_urls`
    seperti keluarga GPT Image!)
  - harga per gambar output: 1K=1.6, 2K=2.5, 4K=6.5 kredit (num_images dikalikan)
  - width+height harus berpasangan, 256-4096, rasio antara 1:2.5 s/d 2.5:1;
    jika dikirim, aspect_ratio & resolution diabaikan server
  - enhance_prompt default true (prompt ditulis ulang oleh sistem untuk kualitas);
    matikan dengan --no-enhance agar hasil persis mengikuti prompt
  - nsfw_checker default false (tanpa filter tambahan)
  - respons HTTP selalu 200; selalu periksa field `code` (402 kredit habis, 429 rate limit)
  - file upload dihapus setelah 24 jam; URL hasil dihapus setelah 14 hari (langsung didownload)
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
MODEL_T2I = "flux-3/klein-text-to-image"
MODEL_EDIT = "flux-3/klein-edit-image"

T2I_ASPECTS = ["1:1", "4:3", "3:4", "3:2", "2:3", "16:9", "9:16", "21:9", "9:21"]
EDIT_ASPECTS = T2I_ASPECTS + ["auto"]
RESOLUTIONS = ["1K", "2K", "4K"]
CREDITS_PER_IMAGE = {"1K": 1.6, "2K": 2.5, "4K": 6.5}
FORMATS = ["png", "jpeg", "webp"]

POLL_INTERVAL = 4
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
                 433: "usage sub-key melebihi limit",
                 455: "sedang maintenance",
                 500: "server error"}
        die(f"{action} gagal [code={code}] {payload.get('msg', '')} {hints.get(code, '')}".strip())
    return payload


def upload_sources(paths, key):
    """Upload file lokal, return list URL publik (berlaku 24 jam)."""
    urls = []
    for p in paths:
        if not os.path.isfile(p):
            die(f"Sumber tidak ditemukan: {p}")
        if os.path.getsize(p) > 30 * 1024 * 1024:
            die(f"File melebihi 30MB: {p}")
        name = f"{uuid.uuid4().hex[:8]}-{os.path.basename(p)}".replace(" ", "-")
        with open(p, "rb") as fh:
            r = requests.post(
                f"{UPLOAD_BASE}/api/file-stream-upload",
                headers={"Authorization": f"Bearer {key}"},
                files={"file": (name, fh)},
                data={"uploadPath": "kie-flux3-refs", "fileName": name},
                timeout=120,
            )
        payload = r.json()
        if not payload.get("success") or payload.get("code") != 200:
            die(f"Upload gagal untuk {p}: {payload.get('msg')}")
        url = payload["data"]["downloadUrl"]
        print(f"  uploaded  {p}  ->  {url}")
        urls.append(url)
    return urls


def build_input(args, mode, image_urls):
    inp = {"prompt": args.prompt}
    if mode == "edit":
        inp["image_urls"] = image_urls
    if args.width and args.height:
        inp["width"] = args.width
        inp["height"] = args.height
    else:
        inp["aspect_ratio"] = args.aspect
        inp["resolution"] = args.resolution
    inp["output_format"] = args.output_format
    inp["num_images"] = args.num_images
    if args.seed is not None:
        inp["seed"] = args.seed
    inp["enhance_prompt"] = not args.no_enhance
    if args.nsfw_checker:
        inp["nsfw_checker"] = True
    return inp


def create_task(key, model, inp):
    r = requests.post(f"{API_BASE}/api/v1/jobs/createTask",
                      headers={"Authorization": f"Bearer {key}",
                               "Content-Type": "application/json"},
                      json={"model": model, "input": inp}, timeout=60)
    payload = check_code(r.json(), "createTask")
    return payload["data"]["taskId"]


def poll_task(key, task_id):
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


def download_results(data, out):
    result = json.loads(data.get("resultJson") or "{}")
    urls = result.get("resultUrls") or []
    if not urls:
        die("Task success tapi tidak ada resultUrls")
    is_dir = out.endswith(("\\", "/")) or os.path.isdir(out)
    if is_dir:
        os.makedirs(out, exist_ok=True)
    else:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    saved = []
    for i, u in enumerate(urls, 1):
        rr = requests.get(u, timeout=300)
        rr.raise_for_status()
        ext = os.path.splitext(u.split("?")[0])[1] or ".png"
        if is_dir:
            path = os.path.join(out, f"flux3-{data['taskId'][-12:]}-{i:02d}{ext}")
        else:
            path = out if len(urls) == 1 else f"{os.path.splitext(out)[0]}-{i:02d}{ext}"
        with open(path, "wb") as fh:
            fh.write(rr.content)
        print(f"  saved  {path}  ({len(rr.content) / 1024:.0f} KB)")
        saved.append(path)
    return saved


def validate(args):
    if len(args.source) > 10:
        die("FLUX 3 edit mendukung maksimal 10 gambar sumber")
    if (args.width is None) != (args.height is None):
        die("--width dan --height harus dipakai berpasangan")
    if args.width is not None:
        for v, n in ((args.width, "width"), (args.height, "height")):
            if not 256 <= v <= 4096:
                die(f"{n} harus 256-4096 (dapat {v})")
        ratio = args.width / args.height
        if not (1 / 2.5 - 1e-9 <= ratio <= 2.5 + 1e-9):
            die(f"Rasio width:height harus antara 1:2.5 dan 2.5:1 (dapat {ratio:.2f})")
    if not 1 <= args.num_images <= 4:
        die("num_images harus 1-4")
    if args.seed is not None and not 0 <= args.seed <= 2147483647:
        die("seed harus 0-2147483647")
    if len(args.prompt) > 5000:
        die("Prompt maksimal 5000 karakter untuk FLUX 3")


def main():
    ap = argparse.ArgumentParser(
        description="Generate gambar dengan KIE.ai FLUX 3 Klein "
                    "(mode edit/t2i otomatis dari ada/tidaknya --source).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Contoh pakai:")[1])
    ap.add_argument("--source", nargs="*", default=[], metavar="FILE",
                    help="1-10 gambar sumber lokal untuk mode edit (jpeg/png/webp, maks 30MB); "
                         "tanpa --source otomatis text-to-image")
    ap.add_argument("--prompt", required=True,
                    help="deskripsi/edit, maks 5000 karakter")
    ap.add_argument("--aspect", default=None, metavar="R",
                    help="rasio: 1:1 4:3 3:4 3:2 2:3 16:9 9:16 21:9 9:21 "
                         "(+ auto untuk mode edit; default: 1:1 t2i / auto edit)")
    ap.add_argument("--resolution", choices=RESOLUTIONS, default="1K",
                    help="1K=1.6, 2K=2.5, 4K=6.5 kredit per gambar")
    ap.add_argument("--width", type=int, help="lebar px 256-4096 (pasangkan dengan --height)")
    ap.add_argument("--height", type=int, help="tinggi px 256-4096 (mengabaikan aspect/resolution)")
    ap.add_argument("--output-format", choices=FORMATS, default="png")
    ap.add_argument("--num-images", type=int, default=1, help="1-4 gambar per tugas")
    ap.add_argument("--seed", type=int, help="seed 0-2147483647 untuk hasil repeatabtle")
    ap.add_argument("--no-enhance", action="store_true",
                    help="matikan rewrite prompt otomatis (default: enhance aktif)")
    ap.add_argument("--nsfw-checker", action="store_true",
                    help="aktifkan filter konten tambahan (default: mati)")
    ap.add_argument("--out", default="out/", metavar="PATH",
                    help="folder (akhiri /) atau nama file hasil; default out/")
    ap.add_argument("--api-key", help="override KIE_API_KEY dari environment")
    ap.add_argument("--no-download", action="store_true", help="cetak URL hasil saja")
    args = ap.parse_args()

    mode = "edit" if args.source else "t2i"
    if args.aspect is None:
        args.aspect = "auto" if mode == "edit" else "1:1"
    allowed = EDIT_ASPECTS if mode == "edit" else T2I_ASPECTS
    if args.aspect not in allowed:
        die(f"Rasio '{args.aspect}' tidak valid untuk mode {mode}; "
            f"pilihan: {', '.join(allowed)}")
    validate(args)

    model_name = MODEL_EDIT if mode == "edit" else MODEL_T2I
    if args.width:
        est = CREDITS_PER_IMAGE[args.resolution] * args.num_images
        print(f"Ukuran eksplisit {args.width}x{args.height} "
              f"(aspect/resolution diabaikan server; estimasi ~{est:.1f} kredit)")
    else:
        est = CREDITS_PER_IMAGE[args.resolution] * args.num_images
        print(f"Estimasi biaya: {est:.1f} kredit "
              f"({args.resolution} x {args.num_images} gambar)")

    key = get_api_key(args)
    print(f"Model: {model_name} ({'edit/image-to-image' if mode == 'edit' else 'text-to-image'})")

    if args.source:
        print(f"[1/4] Upload {len(args.source)} sumber...")
        urls = upload_sources(args.source, key)
    else:
        print("[1/4] Tidak ada sumber, lewati upload (text-to-image)")
        urls = None

    inp = build_input(args, mode, urls)
    print(f"[2/4] createTask (format={args.output_format}, "
          f"enhance={'off' if args.no_enhance else 'on'}, "
          f"num={args.num_images})...")
    task_id = create_task(key, model_name, inp)
    print(f"  taskId = {task_id}")

    print("[3/4] Menunggu hasil...")
    data = poll_task(key, task_id)
    print(f"  success dalam {data.get('costTime', '?')}s, "
          f"kredit terpakai: {data.get('creditsConsumed', '?')}")

    print("[4/4] Mengunduh hasil...")
    if args.no_download:
        print(json.loads(data["resultJson"])["resultUrls"])
    else:
        saved = download_results(data, args.out)
        print(f"\nSelesai: {len(saved)} gambar tersimpan.")


if __name__ == "__main__":
    main()
