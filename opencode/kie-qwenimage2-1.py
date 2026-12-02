#!/usr/bin/env python
"""kie-qwenimage2-1.py - generate gambar via KIE.ai Qwen Image 2.1 (text-to-image & image-to-image).

Mode dipilih otomatis: dengan --source -> qwen2-1/image-to-image,
tanpa --source -> qwen2-1/text-to-image.
Alur: upload sumber lokal ke KIE File Upload API -> createTask -> polling recordInfo ->
download hasil.

Contoh pakai:
    # text-to-image
    python kie-qwenimage2-1.py --prompt "boneka silikon berdiri, fotografi katalog" ^
      --aspect 9:16 --out poster.png

    # image-to-image dengan referensi lokal (otomatis diupload; urutan = urutan di prompt)
    python kie-qwenimage2-1.py --source "S-01-9007/montage-S-01-9007-001.jpg" ^
      --prompt "ubah menjadi foto full body berdiri di lorong gudang, hapus stiker" ^
      --aspect 9:16 --out "S-01-9007/"

    # local edit / inpainting dengan mask (putih = area yang diubah, hitam = tetap)
    python kie-qwenimage2-1.py --source foto.png --mask mask.png ^
      --prompt "ganti gaun menjadi merah marun" --out hasil.png

    # cut-out latar transparan (png/webp saja, jangan sebut latar di prompt)
    python kie-qwenimage2-1.py --prompt "boneka silikon berdiri, seluruh badan" ^
      --background transparent --output-format png --out cutout.png

Kebutuhan: KIE_API_KEY di environment (atau --api-key), library `requests`.
Catatan penting dari dokumentasi https://kie.ai/qwen-image-2.1 :
  - ID model memakai GARIS MIRING: `qwen2-1/text-to-image`, `qwen2-1/image-to-image`
  - field referensi `image_urls` (1-10 URL; JPEG/PNG/WebP, maks 30MB & 25MP per file)
  - resolusi HANYA 1K dan 2K (4K ditolak); harga 4 kredit (1K) / 8 kredit (2K) per gambar
  - mask_url -> mode local-edit: wajib tepat 1 image_urls, rasio ikut gambar referensi,
    aspect_ratio & enhance_prompt diabaikan, tidak bisa digabung background transparent
  - background transparent -> output png/webp saja (jpeg tanpa alpha), dan prompt
    sebaiknya hanya menyebut subjek, bukan latar
  - enhance_prompt default true (prompt ditulis ulang sistem); matikan dengan --no-enhance
  - nsfw_checker default false di API (true di Playground)
  - 2K + referensi bisa sampai ~3 menit; polling timeout dinaikkan ke 420s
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
MODEL_T2I = "qwen2-1/text-to-image"
MODEL_I2I = "qwen2-1/image-to-image"

ASPECTS = ["1:1", "4:3", "3:4", "3:2", "2:3", "16:9", "9:16", "21:9", "9:21"]
RESOLUTIONS = ["1K", "2K"]
CREDITS = {"1K": 4.0, "2K": 8.0}
FORMATS = ["png", "webp", "jpeg"]
TRANSPARENT_FORMATS = ("png", "webp")

POLL_INTERVAL = 5
POLL_TIMEOUT = 420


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


def upload_file(path, key, sub):
    """Upload satu file lokal, return URL publik (berlaku 24 jam)."""
    if not os.path.isfile(path):
        die(f"File tidak ditemukan: {path}")
    if os.path.getsize(path) > 30 * 1024 * 1024:
        die(f"File melebihi 30MB: {path}")
    name = f"{uuid.uuid4().hex[:8]}-{os.path.basename(path)}".replace(" ", "-")
    with open(path, "rb") as fh:
        r = requests.post(
            f"{UPLOAD_BASE}/api/file-stream-upload",
            headers={"Authorization": f"Bearer {key}"},
            files={"file": (name, fh)},
            data={"uploadPath": f"kie-qwen21-{sub}", "fileName": name},
            timeout=120,
        )
    payload = r.json()
    if not payload.get("success") or payload.get("code") != 200:
        die(f"Upload gagal untuk {path}: {payload.get('msg')}")
    url = payload["data"]["downloadUrl"]
    print(f"  uploaded  {path}  ->  {url}")
    return url


def build_input(args, mode, image_urls, mask_url):
    inp = {"prompt": args.prompt}
    if mode == "i2i":
        inp["image_urls"] = image_urls
        if mask_url:
            inp["mask_url"] = mask_url
        if not args.local_edit:
            inp["aspect_ratio"] = args.aspect
    else:
        inp["aspect_ratio"] = args.aspect
    inp["resolution"] = args.resolution
    inp["background"] = args.background
    inp["output_format"] = args.output_format
    if not args.local_edit:
        inp["enhance_prompt"] = not args.no_enhance
    if args.seed is not None:
        inp["seed"] = args.seed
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
            path = os.path.join(out, f"qwen21-{data['taskId'][-10:]}-{i:02d}{ext}")
        else:
            path = out if len(urls) == 1 else f"{os.path.splitext(out)[0]}-{i:02d}{ext}"
        with open(path, "wb") as fh:
            fh.write(rr.content)
        print(f"  saved  {path}  ({len(rr.content) / 1024:.0f} KB)")
        saved.append(path)
    return saved


def validate(args):
    if len(args.source) > 10:
        die("Qwen Image 2.1 mendukung maksimal 10 gambar referensi")
    if len(args.source) > 4:
        print("CATATAN: >4 referensi menurunkan detail tiap gambar; "
              "untuk fidelity pakai <=4 (dokumentasi)")
    if args.mask and not args.source:
        die("--mask hanya berlaku mode image-to-image (butuh --source)")
    if args.mask and len(args.source) != 1:
        die("mode local-edit (mask) mewajibkan TEPAT 1 gambar --source")
    if args.mask and args.background == "transparent":
        die("mask_url tidak bisa digabung dengan background transparent")
    if args.background == "transparent" and args.output_format not in TRANSPARENT_FORMATS:
        die("background transparent hanya untuk output png/webp (jpeg tanpa alpha)")
    if len(args.prompt) > 5000:
        die("Prompt maksimal 5000 karakter")
    if args.seed is not None and args.seed < 0:
        die("seed harus >= 0")


def main():
    ap = argparse.ArgumentParser(
        description="Generate gambar dengan KIE.ai Qwen Image 2.1 "
                    "(mode i2i/t2i otomatis dari ada/tidaknya --source).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Contoh pakai:")[1])
    ap.add_argument("--source", nargs="*", default=[], metavar="FILE",
                    help="1-10 gambar referensi lokal (jpeg/png/webp, maks 30MB/25MP); "
                         "tanpa --source otomatis text-to-image")
    ap.add_argument("--prompt", required=True,
                    help="deskripsi/instruksi, bahasa apa pun, maks 5000 karakter")
    ap.add_argument("--mask", metavar="FILE",
                    help="mask lokal untuk local-edit/inpaint (putih=ubah, hitam=tetap; "
                         "wajib tepat 1 --source)")
    ap.add_argument("--aspect", choices=ASPECTS + ["auto"], default=None, metavar="R",
                    help="rasio; default 1:1 untuk t2i, auto untuk i2i (diabaikan saat pakai --mask)")
    ap.add_argument("--resolution", choices=RESOLUTIONS, default="1K",
                    help="1K=4 kredit (cepat), 2K=8 kredit (4x pixel, lebih lama)")
    ap.add_argument("--background", choices=["opaque", "transparent"], default="opaque",
                    help="transparent: png/webp saja, prompt hanya menyebut subjek")
    ap.add_argument("--output-format", choices=FORMATS, default="png")
    ap.add_argument("--seed", type=int, help="seed untuk hasil yang dapat direproduksi")
    ap.add_argument("--no-enhance", action="store_true",
                    help="matikan rewrite prompt otomatis (default: enhance aktif)")
    ap.add_argument("--nsfw-checker", action="store_true",
                    help="aktifkan filter konten tambahan (default API: mati)")
    ap.add_argument("--out", default="out/", metavar="PATH",
                    help="folder (akhiri /) atau nama file hasil; default out/")
    ap.add_argument("--api-key", help="override KIE_API_KEY dari environment")
    ap.add_argument("--no-download", action="store_true", help="cetak URL hasil saja")
    args = ap.parse_args()

    mode = "i2i" if args.source else "t2i"
    args.local_edit = bool(args.mask)
    if args.aspect is None:
        args.aspect = "auto" if mode == "i2i" else "1:1"
    if args.aspect == "auto" and mode == "t2i":
        die("aspect auto hanya untuk mode i2i; t2i pakai salah satu: " + ", ".join(ASPECTS))
    validate(args)

    model_name = MODEL_I2I if mode == "i2i" else MODEL_T2I
    est = CREDITS[args.resolution]
    print(f"Estimasi biaya: {est:.1f} kredit ({args.resolution})")
    extra = " [local-edit/mask]" if args.local_edit else ""
    print(f"Model: {model_name} ({'image-to-image' if mode == 'i2i' else 'text-to-image'}){extra}")

    key = get_api_key(args)
    urls = None
    mask_url = None
    if args.source:
        print(f"[1/4] Upload {len(args.source)} sumber...")
        urls = [upload_file(p, key, "refs") for p in args.source]
        if args.mask:
            mask_url = upload_file(args.mask, key, "masks")
    else:
        print("[1/4] Tidak ada sumber, lewati upload (text-to-image)")

    inp = build_input(args, mode, urls, mask_url)
    print(f"[2/4] createTask (aspect={inp.get('aspect_ratio', 'ikut referensi')}, "
          f"{args.resolution}, {args.output_format}, bg={args.background})...")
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
