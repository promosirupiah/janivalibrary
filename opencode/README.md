# Novita Search for OpenCode V2 — Windows

Plugin ini menambahkan provider `novita-exa` dan `novita-tavily` ke fitur `websearch` OpenCode V2. API key dibaca dari `process.env.NOVITA_API_KEY`.

## Target folder pengguna

`C:\Users\Madx-Asus\.config\opencode\`

Salin folder `plugins\novita-search` dari arsip ini ke:

`C:\Users\Madx-Asus\.config\opencode\plugins\novita-search\`

Pastikan file akhirnya berada di:

`C:\Users\Madx-Asus\.config\opencode\plugins\novita-search\index.ts`

## Daftarkan plugin

Di file:

`C:\Users\Madx-Asus\.config\opencode\opencode.json`

Tambahkan properti tingkat atas `plugins` (jangan menggandakan jika sudah ada):

```json
"plugins": [
  "C:/Users/Madx-Asus/.config/opencode/plugins/novita-search"
]
```

File konfigurasi yang diberikan pengguna belum memiliki properti `plugins`, `websearch`, atau `permissions`. Tambahkan `plugins` sebagai properti tingkat atas, dipisahkan koma dari properti sebelumnya.

## Pilih provider default (opsional)

Untuk memulai dengan Novita EXA, tambahkan:

```json
"websearch": {
  "provider": "novita-exa"
}
```

Untuk Novita Tavily, ganti dengan `"novita-tavily"`.

Untuk OpenCode Web Search dari Console, gunakan `"opencode"` (perlu akses/akun Console dan koneksi yang sesuai).

Jika `websearch` tidak disetel, OpenCode tetap dapat meminta pilihan provider pada pemakaian pertama; plugin tidak memaksakan provider default.

## Command dalam TUI

- `/search-exa` — Novita EXA
- `/search-tavily` — Novita Tavily
- `/search-opencode` — OpenCode Web Search dari Console
- `/search-exa-direct` — Exa langsung, memerlukan `EXA_API_KEY`
- `/search-tavily-direct` — Tavily langsung, memerlukan `TAVILY_API_KEY`

Command mengganti provider default untuk runtime OpenCode yang sedang berjalan. Untuk default yang tetap setelah restart, ubah `websearch.provider` di JSON.

## Environment variable

Karena `NOVITA_API_KEY` sudah dibuat dengan `setx`, tutup semua terminal/OpenCode lalu buka PowerShell baru. Periksa tanpa mencetak rahasia:

```powershell
if ($env:NOVITA_API_KEY) { "NOVITA_API_KEY tersedia" } else { "NOVITA_API_KEY belum terbaca" }
```

Jangan menaruh API key di `opencode.json` atau file plugin.

## Catatan teknis

Endpoint:
- Exa: `https://api.novita.ai/v3/exa/search`
- Tavily: `https://api.novita.ai/v3/tavily/search`

Plugin menormalkan `results[]` ke format websearch OpenCode (`url`, `title`, `content`, `time`). Exa meminta `text` dan `highlights`; Tavily memakai `search_depth: "basic"` dan `max_results: 8`.

Paket ini belum diuji memakai API key/kuota akun Novita Anda. Jika gagal, periksa pesan HTTP dari API. Error 401/403 biasanya terkait key atau izin, 429 terkait rate limit/kuota.
