#!/usr/bin/env python
"""kie-gpt-image-2-6.py - generate gambar via KIE.ai GPT Image 2.6 (flare/sunburst/economy).

Mode dipilih otomatis: dengan --source -> image-to-image, tanpa --source -> text-to-image.
Alur: upload sumber lokal ke KIE File Upload API -> createTask -> polling recordInfo ->
download hasil.

Contoh pakai:
    # i2i sunburst (default) dengan referensi produk
    python kie-gpt-image-2-6.py ^
      --source "S-01-9001/01-Porcelain Doll in Burgundy Sparkles.png" ^
      --prompt "buat foto 2:3 full body berdiri di gudang pose kaku seperti boneka" ^
      --aspect 2:3 --out S-01-9001/

    # t2i murni, varian economy (paling murah, 1K saja)
    python kie-gpt-image-2-6.py --model economy ^
      --prompt "poster boneka silikon, teks \"Realistic Series\"" --aspect 9:16 --out poster.png

    # i2i flare 4K kualitas tinggi
    python kie-gpt-image-2-6.py --model flare --source ref.png ^
      --prompt "restyle jadi katalog studio" --resolution 4K --quality high --out big.png

    # GIF animasi (flare/sunburst)
    python kie-gpt-image-2-6.py --source ref.png --prompt "a waving flag" ^
      --output-format gif --frame-count 9 --out anim.gif

Kebutuhan: KIE_API_KEY di environment (atau --api-key), library `requests`.
Catatan penting dari dokumentasi https://kie.ai/gpt-image-2-6 :
  - ID model memakai GARIS MIRING, contoh `gpt-image-2-6/economy-image-to-image`
  - Penagihan BERBASIS TOKEN (bukan per gambar): image output 5.400 kredit/1M token;
    total kredit tiap tugas tercantum di output script (creditsConsumed)
  - Economy: hanya 1K, rasio terbatas (auto,1:1,16:9,9:16,3:2,2:3,21:9,4:3), output png
  - Flare/Sunburst: parameter sama; background transparent hanya di 1K + png/webp/gif
  - `input_urls` (bukan image_urls); respons HTTP selalu 200, selalu cek field `code`
  - File upload dihapus setelah 24 jam; URL hasil dihapus setelah 14 hari (langsung didownload)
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

VARIANTS = ("flare", "sunburst", "economy")
MODELS = {
    v: {"i2i": f"gpt-image-2-6/{v}-image-to-image",
        "t2i": f"gpt-image-2-6/{v}-text-to-image"}
    for v in VARIANTS
}

# rasio penuh flare/sunburst (dokumen OpenAPI 2.6)
FULL_ASPECTS = ["auto", "1:1", "3:2", "2:3", "4:3", "3:4", "5:4", "4:5",
                "16:9", "9:16", "2:1", "1:2", "21:9", "9:21", "3:1", "1:3"]
# economy hanya mendukung sebagian rasio, tanpa parameter resolution (1K saja)
ECONOMY_ASPECTS = ["auto", "1:1", "16:9", "9:16", "3:2", "2:3", "21:9", "4:3"]
QUALITIES = ["low", "medium", "high", "xhigh", "max", "auto"]
BACKGROUNDS = ["transparent", "opaque", "auto"]
TRANSPARENT_FORMATS = ("png", "webp", "gif")
SVG_MODELS = ["gpt-5.6-luna", "gpt-6-sol", "gpt-5.6-terra"]

POLL_INTERVAL = 5
POLL_TIMEOUT = 900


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


def build_input(args, mode, input_urls):
    inp = {"prompt": args.prompt}
    if input_urls:
        inp["input_urls"] = input_urls
    inp["aspect_ratio"] = args.aspect
    if args.mask:
        inp["mask_url"] = args.mask
    if args.markup:
        inp["markup"] = args.markup
    if args.background:
        inp["background"] = args.background
    if args.output_format != "png":
        inp["output_format"] = args.output_format
    if args.output_format == "gif":
        inp["frame_count"] = args.frame_count
        inp["frame_duration_ms"] = args.frame_duration
    if args.output_format == "svg":
        inp["svg"] = {"model": args.svg_model}
    if args.output_format in ("jpeg", "webp") and args.output_compression is not None:
        inp["output_compression"] = args.output_compression
    if args.variant != "economy":
        inp["resolution"] = args.resolution
        if args.quality != "medium":
            inp["quality"] = args.quality
        if args.complexity:
            inp["complexity"] = args.complexity
        if args.moderation:
            inp["moderation"] = args.moderation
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
            path = os.path.join(out, f"kie26-{data['taskId'][:8]}-{i:02d}{ext}")
        else:
            path = out if len(urls) == 1 else f"{os.path.splitext(out)[0]}-{i:02d}{ext}"
        with open(path, "wb") as fh:
            fh.write(rr.content)
        print(f"  saved  {path}  ({len(rr.content) / 1024:.0f} KB)")
        saved.append(path)
    usage = result.get("usage") or {}
    if usage:
        print(f"  token usage: in={usage.get('input_tokens')} "
              f"out={usage.get('output_tokens')} total={usage.get('total_tokens')}")
    return saved


def validate(args):
    if len(args.source) > 16:
        die("Maksimal 16 gambar sumber")
    if args.variant == "economy":
        if args.aspect not in ECONOMY_ASPECTS:
            die(f"Economy hanya mendukung rasio {', '.join(ECONOMY_ASPECTS)} "
                f"(bukan {args.aspect}); pakai --variant flare/sunburst untuk rasio lain")
        if args.output_format != "png":
            die("Economy hanya mendukung output png (dokumentasi)")
        if args.resolution != "1K":
            die("Economy hanya menghasilkan 1K; parameter resolution tidak dikirim")
    if args.aspect in ("27:16", "16:27", "9:8", "8:9") and args.variant != "economy":
        # rasio warisan 2.5; di 2.6 tidak ada di enum -> tolak lebih awal
        die(f"Rasio {args.aspect} tidak ada di GPT Image 2.6; gunakan salah satu: "
            f"{', '.join(FULL_ASPECTS)}")
    if args.background == "transparent":
        if args.variant != "economy" and (args.resolution != "1K"
                                          or args.output_format not in TRANSPARENT_FORMATS):
            die("background transparent hanya didukung pada 1K dengan output png/webp/gif")
        if args.variant == "economy" and args.output_format not in TRANSPARENT_FORMATS:
            die("background transparent hanya untuk png/webp/gif")
    if args.mask and args.markup:
        die("mask_url dan markup tidak bisa dipakai bersamaan")
    if args.output_format in ("gif", "svg") and (args.mask or args.markup):
        die(f"mask/markup tidak boleh dipakai dengan output_format={args.output_format}")
    if args.output_format == "gif" and args.variant == "economy":
        die("GIF hanya untuk flare/sunburst (economy i2i hanya png)")


def main():
    ap = argparse.ArgumentParser(
        description="Generate gambar dengan KIE.ai GPT Image 2.6 "
                    "(flare/sunburst/economy; mode i2i/t2i otomatis dari --source).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Contoh pakai:")[1])
    ap.add_argument("--source", nargs="*", default=[], metavar="FILE",
                    help="1-16 gambar sumber lokal (JPEG/PNG/WEBP, maks 30MB/file); "
                         "tanpa --source otomatis text-to-image")
    ap.add_argument("--prompt", required=True,
                    help="prompt, maks 32000 karakter (economy: 20000); teks dalam gambar pakai tanda kutip")
    ap.add_argument("--variant", choices=VARIANTS, default="sunburst",
                    help="sunburst=konsistensi edit (default), flare=cepat+layout, economy=murah+1K saja")
    ap.add_argument("--aspect", choices=FULL_ASPECTS, default="auto", metavar="R",
                    help=f"rasio aspek; economy hanya: {', '.join(ECONOMY_ASPECTS)}")
    ap.add_argument("--resolution", choices=["1K", "2K", "4K"], default="1K",
                    help="resolusi (flare/sunburst; economy selalu 1K)")
    ap.add_argument("--quality", choices=QUALITIES, default="medium",
                    help="kualitas render (flare/sunburst)")
    ap.add_argument("--background", choices=BACKGROUNDS,
                    help="transparent hanya 1K + png/webp/gif")
    ap.add_argument("--output-format", choices=["png", "jpeg", "webp", "gif", "svg"],
                    default="png", help="format output (economy: png saja)")
    ap.add_argument("--mask", metavar="URL", help="URL mask untuk inpaint (png/jpeg/webp)")
    ap.add_argument("--markup", metavar="URL", help="URL PNG markup di atas gambar pertama")
    ap.add_argument("--frame-count", type=int, default=9, help="jumlah frame GIF, 2-16")
    ap.add_argument("--frame-duration", type=int, default=200,
                    help="durasi per frame GIF dalam ms (min 20, dibulatkan ke 10)")
    ap.add_argument("--svg-model", choices=SVG_MODELS, default="gpt-5.6-luna",
                    help="model penulis SVG saat output-format=svg")
    ap.add_argument("--output-compression", type=int, metavar="0-100",
                    help="kompresi jpeg/webp")
    ap.add_argument("--complexity", choices=["low", "medium", "high"],
                    help="planning complexity (flare/sunburst)")
    ap.add_argument("--moderation", choices=["auto", "low"],
                    help="intensitas audit (flare/sunburst)")
    ap.add_argument("--out", default="out/", metavar="PATH",
                    help="folder (akhiri /) atau nama file hasil; default out/")
    ap.add_argument("--api-key", help="override KIE_API_KEY dari environment")
    ap.add_argument("--no-download", action="store_true", help="cetak URL hasil saja")
    args = ap.parse_args()

    if args.variant == "economy":
        args.aspect = "auto" if args.aspect == "auto" else args.aspect
    validate(args)

    key = get_api_key(args)
    mode = "i2i" if args.source else "t2i"
    model_name = MODELS[args.variant][mode]
    print(f"Model: {model_name} ({'image-to-image' if args.source else 'text-to-image'})")
    if args.variant != "economy":
        print(f"Resolusi: {args.resolution}, kualitas: {args.quality}, "
              f"format: {args.output_format}")
    else:
        print(f"Resolusi: 1K (economy), format: png")
    print("Penagihan 2.6 berbasis token; kredit final tercantum setelah tugas selesai.")

    if args.source:
        print(f"[1/4] Upload {len(args.source)} sumber...")
        urls = upload_sources(args.source, key)
    else:
        print("[1/4] Tidak ada sumber, lewati upload (text-to-image)")
        urls = None

    inp = build_input(args, mode, urls)
    print(f"[2/4] createTask (aspect={args.aspect}, format={args.output_format})...")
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
