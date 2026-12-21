from __future__ import annotations

"""
Goose / OpenCode Multi-Provider Web Search MCP
================================================

Script ini menyediakan pencarian web melalui MCP STDIO dan bisa dipakai
bersama Goose maupun OpenCode. Tiap provider bisa dipanggil sendiri,
secara otomatis (auto), atau sebagai kumpulan provider (multi).

Komentar konfigurasi:
- Isi API key melalui file .env di folder yang sama dengan script.
- Provider tanpa key tetap bisa dipakai selama endpoint publik tersedia.
- Mode free_only tidak memanggil provider komersial berbayar. Beberapa API
  tanpa key tetap memiliki batas pemakaian/rate limit.
- Mode auto mendahulukan provider gratis/free-tier, tetapi beberapa free-tier
  memerlukan akun dan kuota dapat habis. Cek catatan harga sebelum volume besar.
- Default OpenRouter memakai model `openrouter/free` (token $0) + Parallel Basic
  ($0.005 per request search). Basic dipilih untuk dukungan bahasa yang luas termasuk
  Indonesia; Parallel Turbo lebih murah ($0.001) tetapi dokumentasinya membatasi
  ketersediaan bahasa ke Inggris dan Jepang. Atur OPENROUTER_SEARCH_MODEL/ENGINE/MODE
  di .env untuk mengganti default; konfigurasi .env lama tetap memiliki prioritas.
- Semua opsi Web Search resmi tersedia: auto/native/Exa/Firecrawl/Parallel/Perplexity,
  Exa dan Parallel modes, batas karakter, filter domain, lokasi perkiraan, dan X Search
  opsional untuk native SpaceXSI. X Search memiliki biaya per item tersendiri.

Persyaratan Python dan versi paket:
- Python 3.10 atau lebih baru (disarankan Python 3.11/3.12).
- Script ini menggunakan API MCP Python SDK v1, yaitu import:
      from mcp.server.fastmcp import FastMCP
  Karena itu WAJIB memakai paket `mcp` versi 1.x. Jangan memasang `mcp` 2.x
  untuk script ini: pada SDK 2.x, FastMCP telah diganti menjadi MCPServer dan
  modul `mcp.server.fastmcp` sudah tidak tersedia.
- Rentang versi yang disarankan:
      mcp             >=1.30,<2
      httpx           >=0.27,<1
      python-dotenv   >=1,<2
      ddgs            >=9
  Paket `ddgs` diperlukan untuk provider DDGS; `python-dotenv` diperlukan
  untuk membaca file .env. Keduanya dapat dilepas jika fiturnya tidak dipakai,
  tetapi instalasi lengkap di bawah memasang semua dependensi.

Instalasi lengkap (Windows PowerShell / CMD / Linux):
    python -m pip install --upgrade pip
    python -m pip install "mcp>=1.30,<2" "httpx>=0.27,<1" "python-dotenv>=1,<2" "ddgs>=9"

Verifikasi versi SDK MCP dan import FastMCP:
    python -c "import importlib.metadata as m; print('mcp SDK:', m.version('mcp')); from mcp.server.fastmcp import FastMCP; print('FastMCP: OK')"
  Pastikan versi yang tampil diawali angka 1, bukan 2.

Contoh pemakaian CLI:
    python goose_search_mcp_updated.py --pricing
    python goose_search_mcp_updated.py --query "AI terbaru" --provider free_only
    python goose_search_mcp_updated.py --query "AI terbaru" --provider free_tier
    python goose_search_mcp_updated.py --query "AI terbaru" --provider brave
    python goose_search_mcp_updated.py --openrouter-capabilities
    python goose_search_mcp_updated.py --check-openrouter-model x-ai/grok-4

Salin file goose_search_mcp.env.example menjadi .env, lalu isi API key yang dimiliki.
OPENROUTER_MANAGEMENT_KEY (opsional) dipakai hanya untuk membaca katalog engine/tarif
server tools OpenRouter; endpoint tersebut memerlukan Management API Key.
MCP dijalankan menggunakan transport STDIO jika script dijalankan tanpa --query.
"""

import argparse
import asyncio
import json
import os
import re
import sys
from typing import Any, Iterable
from datetime import date
from urllib.parse import quote, urlsplit, urlunsplit
from xml.etree import ElementTree

import httpx
from mcp.server.fastmcp import FastMCP

try:
    from dotenv import load_dotenv
    from pathlib import Path
    load_dotenv(Path(__file__).with_name('.env'))
except ImportError:
    pass

APP_NAME = "goose-multi-web-search"
HTTP_TIMEOUT = float(os.getenv("SEARCH_HTTP_TIMEOUT", "45"))
MAX_RESULTS_LIMIT = 20

mcp = FastMCP(APP_NAME)


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def clamp_results(value: int) -> int:
    return max(1, min(MAX_RESULTS_LIMIT, int(value)))


def clamp_provider_results(provider: str, value: int) -> int:
    """Apply provider-specific limits (OpenRouter supports 25, Perplexity 20)."""
    limit = 25 if provider == "openrouter" else MAX_RESULTS_LIMIT
    if provider == "openrouter" and env("OPENROUTER_SEARCH_ENGINE", "parallel").lower() == "perplexity":
        limit = 20
    try:
        return max(1, min(limit, int(value)))
    except (TypeError, ValueError):
        return min(8, limit)


def env_bool(name: str, default: bool = False) -> bool:
    raw = env(name)
    if not raw:
        return default
    return raw.lower() in {"1", "true", "yes", "on", "enabled"}


def safe_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value).strip()


def normalize_result(
    title: Any,
    url: Any,
    snippet: Any = "",
    published: Any = "",
    source: str = "",
) -> dict[str, str] | None:
    title_s = safe_text(title) or "Tanpa judul"
    url_s = safe_text(url)
    if not url_s.startswith(("http://", "https://")):
        return None
    return {
        "title": title_s,
        "url": url_s,
        "snippet": safe_text(snippet),
        "published": safe_text(published),
        "source": source,
    }


def normalize_url(url: str) -> str:
    try:
        parts = urlsplit(url)
        return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), parts.query, ""))
    except Exception:
        return url.lower().rstrip("/")


def render_results(
    provider: str,
    query: str,
    results: Iterable[dict[str, str]],
    answer: str = "",
    max_results: int = 8,
) -> str:
    rows = list(results)[:clamp_results(max_results)]
    out = [f"Provider: {provider}", f"Query: {query}"]
    if answer:
        out.extend(["", "Ringkasan provider:", answer.strip()])
    if not rows:
        out.extend(["", "Tidak ada hasil URL terstruktur yang dikembalikan provider."])
        return "\n".join(out)
    out.extend(["", "Hasil pencarian:"])
    for idx, item in enumerate(rows, 1):
        out.append(f"{idx}. {item.get('title') or 'Tanpa judul'}")
        out.append(f"   URL: {item.get('url', '')}")
        if item.get("published"):
            out.append(f"   Tanggal: {item['published']}")
        if item.get("snippet"):
            snippet = re.sub(r"\s+", " ", item["snippet"]).strip()
            out.append(f"   Cuplikan: {snippet[:1800]}")
    return "\n".join(out)


async def post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    provider: str,
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT, follow_redirects=True) as client:
        response = await client.post(url, json=payload, headers=headers)
        if response.is_error:
            detail = response.text[:1200]
            raise RuntimeError(f"{provider} HTTP {response.status_code}: {detail}")
        try:
            return response.json()
        except ValueError as exc:
            raise RuntimeError(f"{provider} mengembalikan respons bukan JSON") from exc


async def get_json(
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    provider: str = "Search API",
) -> dict[str, Any]:
    """GET JSON helper. Semua GET provider melewati timeout dan error handler ini."""
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT, follow_redirects=True) as client:
        response = await client.get(url, params=params, headers=headers or {})
        if response.is_error:
            raise RuntimeError(f"{provider} HTTP {response.status_code}: {response.text[:1000]}")
        try:
            payload = response.json()
        except ValueError as exc:
            raise RuntimeError(f"{provider} mengembalikan respons bukan JSON") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"{provider} mengembalikan format JSON yang tidak dikenal")
    if isinstance(payload.get("error"), dict):
        raise RuntimeError(f"{provider}: {safe_text(payload['error'].get('message') or payload['error'])[:1000]}")
    return payload


async def get_text(
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    provider: str = "Search API",
) -> str:
    """GET text/XML helper, digunakan untuk RSS Google News."""
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT, follow_redirects=True) as client:
        response = await client.get(url, params=params, headers=headers or {})
        if response.is_error:
            raise RuntimeError(f"{provider} HTTP {response.status_code}: {response.text[:1000]}")
        return response.text


async def search_ddgs(query: str, max_results: int) -> str:
    try:
        from ddgs import DDGS
    except ImportError as exc:
        raise RuntimeError("Paket ddgs belum terpasang. Jalankan pip install ddgs") from exc

    def do_search() -> list[dict[str, Any]]:
        return list(DDGS(timeout=15).text(query, max_results=clamp_results(max_results), backend="auto"))

    rows_raw = await asyncio.to_thread(do_search)
    rows = []
    for item in rows_raw:
        row = normalize_result(
            item.get("title"),
            item.get("href") or item.get("url"),
            item.get("body") or item.get("snippet"),
            item.get("date") or item.get("published"),
            "DDGS",
        )
        if row:
            rows.append(row)
    return render_results("DDGS (metasearch gratis, tanpa API key)", query, rows, max_results=max_results)


async def search_searxng(query: str, max_results: int) -> str:
    base = env("SEARXNG_URL").rstrip("/")
    if not base:
        raise RuntimeError("SEARXNG_URL belum diatur")

    url = base if base.endswith("/search") else f"{base}/search"
    params = {
        "q": query,
        "format": "json",
        "language": env("SEARXNG_LANGUAGE", "auto"),
        "safesearch": env("SEARXNG_SAFESEARCH", "1"),
    }
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT, follow_redirects=True) as client:
        response = await client.get(url, params=params)
        if response.is_error:
            raise RuntimeError(
                f"SearXNG HTTP {response.status_code}. Instance mungkin menonaktifkan format JSON: {response.text[:500]}"
            )
        data = response.json()

    rows = []
    for item in data.get("results", [])[:clamp_results(max_results)]:
        row = normalize_result(
            item.get("title"), item.get("url"), item.get("content"),
            item.get("publishedDate") or item.get("published_date"), "SearXNG"
        )
        if row:
            rows.append(row)
    return render_results("SearXNG", query, rows, max_results=max_results)


async def search_tavily(query: str, max_results: int) -> str:
    api_key = env("TAVILY_API_KEY")
    if not api_key:
        raise RuntimeError("TAVILY_API_KEY belum diatur")

    data = await post_json(
        "https://api.tavily.com/search",
        {
            "query": query,
            "search_depth": "basic",
            "topic": "general",
            "max_results": clamp_results(max_results),
            "include_answer": False,
            "include_raw_content": False,
            "include_favicon": True,
        },
        {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        "Tavily",
    )
    rows = []
    for item in data.get("results", []):
        row = normalize_result(
            item.get("title"), item.get("url"), item.get("content"),
            item.get("published_date"), "Tavily"
        )
        if row:
            rows.append(row)
    rendered = render_results("Tavily API", query, rows, answer=data.get("answer", ""), max_results=max_results)
    rendered += (
        "\n\nKeterangan biaya Tavily: paket Researcher Free menyediakan 1.000 credit/bulan tanpa kartu; "
        "basic memakai 1 credit/request. Setelah kuota habis, request berhenti kecuali akun upgrade/aktifkan PAYG. "
        "Tarif PAYG resmi $0.008/credit; pastikan pengaturan billing akun sebelum dipakai rutin."
    )
    return rendered


async def search_novita_exa(query: str, max_results: int) -> str:
    api_key = env("NOVITA_API_KEY")
    if not api_key:
        raise RuntimeError("NOVITA_API_KEY belum diatur")

    data = await post_json(
        "https://api.novita.ai/v3/exa/search",
        {
            "query": query,
            "numResults": clamp_results(max_results),
            "contents": {
                "text": {"maxCharacters": 1200, "verbosity": "compact"},
                "highlights": {"query": query, "maxCharacters": 500},
            },
        },
        {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        "Novita Exa",
    )
    rows = []
    for item in data.get("results", []):
        highlights = item.get("highlights") or []
        snippet = " ".join(safe_text(x) for x in highlights) or item.get("text") or item.get("summary") or ""
        row = normalize_result(
            item.get("title"), item.get("url"), snippet,
            item.get("publishedDate"), "Novita Exa"
        )
        if row:
            rows.append(row)
    rendered = render_results("Novita AI / Exa", query, rows, max_results=max_results)
    result_count = len(data.get("results", []))
    estimated_cost = 0.007 + (result_count * 0.001 * 2) + (max(0, result_count - 10) * 0.001)
    rendered += (
        "\n\nEstimasi biaya Novita Exa: "
        f"$0.007 request + ${result_count * 0.001:.3f} text + "
        f"${result_count * 0.001:.3f} highlights + "
        f"${max(0, result_count - 10) * 0.001:.3f} hasil tambahan = sekitar ${estimated_cost:.4f}. "
        "Perhitungan mengikuti tarif Novita yang dipublikasikan dan opsi text/highlights yang diminta script; "
        "cek usage/billing Novita untuk angka tagihan final."
    )
    return rendered


async def search_novita_tavily(query: str, max_results: int) -> str:
    api_key = env("NOVITA_API_KEY")
    if not api_key:
        raise RuntimeError("NOVITA_API_KEY belum diatur")

    data = await post_json(
        "https://api.novita.ai/v3/tavily/search",
        {
            "query": query,
            "search_depth": ["basic"],
            "max_results": clamp_results(max_results),
            "topic": ["general"],
        },
        {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        "Novita Tavily",
    )
    rows = []
    for item in data.get("results", []):
        row = normalize_result(
            item.get("title"), item.get("url"), item.get("content"),
            item.get("published_date"), "Novita Tavily"
        )
        if row:
            rows.append(row)
    rendered = render_results("Novita AI / Tavily", query, rows, answer=data.get("answer", ""), max_results=max_results)
    rendered += "\n\nKeterangan biaya Novita Tavily: mode basicSearch $0.008/request menurut halaman pricing Novita."
    return rendered


# ============================================================================
# PROVIDER TAMBAHAN: SEARCH WEB UMUM (Exa, Firecrawl, Brave, SerpApi, Linkup)
# ============================================================================

async def search_exa(query: str, max_results: int) -> str:
    """Exa direct API. Free plan currently includes recurring monthly credits."""
    api_key = env("EXA_API_KEY")
    if not api_key:
        raise RuntimeError("EXA_API_KEY belum diatur")

    # `auto` adalah tipe pencarian umum Exa; highlights menjaga hasil tetap ringkas.
    data = await post_json(
        "https://api.exa.ai/search",
        {
            "query": query,
            "type": env("EXA_SEARCH_TYPE", "auto"),
            "numResults": clamp_results(max_results),
            "contents": {
                "highlights": {"query": query, "maxCharacters": 700},
                "text": {"maxCharacters": 1200},
            },
        },
        {"x-api-key": api_key, "Content-Type": "application/json"},
        "Exa",
    )
    rows = []
    for item in data.get("results", []):
        if not isinstance(item, dict):
            continue
        highlights = item.get("highlights") or []
        snippet = " ".join(safe_text(x) for x in highlights) or item.get("text") or ""
        row = normalize_result(
            item.get("title"), item.get("url"), snippet,
            item.get("publishedDate") or item.get("published_date"), "Exa Direct",
        )
        if row:
            rows.append(row)
    rendered = render_results("Exa Direct API", query, rows, max_results=max_results)
    rendered += (
        "\n\nKeterangan biaya Exa: paket Free saat ini menyediakan $10 kredit gratis/bulan dan kredit pendaftaran. "
        "Search auto sekitar $0.007/request; Deep Search sekitar $0.012-$0.015/1.000 request. "
        "Hasil tambahan/fitur konten tertentu dapat menambah biaya. Periksa saldo dan billing pada dashboard Exa."
    )
    return rendered


async def search_firecrawl(query: str, max_results: int) -> str:
    """Firecrawl Search API. Dapat dicoba tanpa key dengan rate-limit lebih rendah."""
    api_key = env("FIRECRAWL_API_KEY")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    data = await post_json(
        "https://api.firecrawl.dev/v2/search",
        {"query": query, "limit": clamp_results(max_results), "sources": ["web"]},
        headers,
        "Firecrawl",
    )
    data_block = data.get("data") or {}
    # Response Firecrawl v2 mengelompokkan hasil berdasarkan tipe: web/news/images.
    raw_rows = data_block.get("web", []) if isinstance(data_block, dict) else []
    rows = []
    for item in raw_rows:
        if not isinstance(item, dict):
            continue
        row = normalize_result(
            item.get("title"), item.get("url"),
            item.get("description") or item.get("snippet") or item.get("markdown") or "",
            item.get("date"), "Firecrawl",
        )
        if row:
            rows.append(row)
    rendered = render_results("Firecrawl Search API", query, rows, max_results=max_results)
    result_count = len(rows)
    credits = ((result_count + 9) // 10) * 2
    rendered += (
        f"\n\nKeterangan biaya Firecrawl: Free plan menyediakan 1.000 kredit/bulan tanpa kartu. "
        f"Search memakai 2 kredit per 10 hasil (dibulatkan ke atas); hasil {result_count} ≈ {credits} kredit. "
        "Jika memakai scraping konten penuh, ada biaya kredit tambahan per halaman."
    )
    return rendered


async def search_brave(query: str, max_results: int) -> str:
    """Brave Search API. Free monthly credit requires activating a plan/card."""
    api_key = env("BRAVE_API_KEY")
    if not api_key:
        raise RuntimeError("BRAVE_API_KEY belum diatur")

    data = await get_json(
        "https://api.search.brave.com/res/v1/web/search",
        {
            "q": query,
            "count": min(20, clamp_results(max_results)),
            "country": env("BRAVE_COUNTRY", "ID"),
            "search_lang": env("BRAVE_SEARCH_LANG", "id"),
            "safesearch": env("BRAVE_SAFESEARCH", "moderate"),
        },
        {"Accept": "application/json", "X-Subscription-Token": api_key},
        "Brave Search",
    )
    web_block = data.get("web") or {}
    raw_rows = web_block.get("results", []) if isinstance(web_block, dict) else []
    rows = []
    for item in raw_rows:
        if not isinstance(item, dict):
            continue
        row = normalize_result(
            item.get("title"), item.get("url"), item.get("description"),
            item.get("page_age") or item.get("age"), "Brave Search",
        )
        if row:
            rows.append(row)
    rendered = render_results("Brave Search API", query, rows, max_results=max_results)
    rendered += (
        "\n\nKeterangan biaya Brave: Search berharga $5/1.000 request dan setiap plan mendapat $5 kredit gratis/bulan "
        "(sekitar 1.000 request Search). Aktivasi memerlukan kartu untuk verifikasi; atur batas belanja akun agar "
        "tidak terjadi biaya setelah kredit gratis habis."
    )
    return rendered


async def search_serpapi(query: str, max_results: int) -> str:
    """SerpApi Google Search. Free tier currently lists 250 searches per month."""
    api_key = env("SERPAPI_API_KEY")
    if not api_key:
        raise RuntimeError("SERPAPI_API_KEY belum diatur")

    data = await get_json(
        "https://serpapi.com/search.json",
        {
            "engine": env("SERPAPI_ENGINE", "google"),
            "q": query,
            "api_key": api_key,
            "num": min(20, clamp_results(max_results)),
            "hl": env("SERPAPI_HL", "id"),
            "gl": env("SERPAPI_GL", "id"),
        },
        provider="SerpApi",
    )
    rows = []
    for item in data.get("organic_results", []):
        if not isinstance(item, dict):
            continue
        row = normalize_result(
            item.get("title"), item.get("link"), item.get("snippet"),
            item.get("date") or item.get("date_snippet"), "SerpApi / Google",
        )
        if row:
            rows.append(row)
    rendered = render_results("SerpApi (Google Search)", query, rows, max_results=max_results)
    rendered += "\n\nKeterangan biaya SerpApi: paket Free menampilkan 250 pencarian/bulan. Setelah kuota habis perlu upgrade paket; cek dashboard untuk status dan sisa kuota."
    return rendered


def _linkup_payload(query: str, max_results: int) -> dict[str, Any]:
    """Bangun payload Linkup dan hanya kirim filter domain jika diisi."""
    include_domains = env_csv("LINKUP_INCLUDE_DOMAINS")
    exclude_domains = env_csv("LINKUP_EXCLUDE_DOMAINS")
    if include_domains and exclude_domains:
        raise RuntimeError("LINKUP_INCLUDE_DOMAINS dan LINKUP_EXCLUDE_DOMAINS tidak boleh dipakai bersamaan")
    payload: dict[str, Any] = {
        "q": query,
        "depth": env("LINKUP_DEPTH", "standard"),
        "outputType": "searchResults",
        "maxResults": clamp_results(max_results),
    }
    if include_domains:
        payload["includeDomains"] = include_domains
    if exclude_domains:
        payload["excludeDomains"] = exclude_domains
    return payload


async def search_linkup(query: str, max_results: int) -> str:
    """Linkup Search API. Free allowance is account/plan dependent; don't assume unlimited."""
    api_key = env("LINKUP_API_KEY")
    if not api_key:
        raise RuntimeError("LINKUP_API_KEY belum diatur")

    data = await post_json(
        "https://api.linkup.so/v1/search",
        _linkup_payload(query, max_results),
        {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        "Linkup",
    )
    raw_rows = data.get("results") or data.get("sources") or data.get("data") or []
    if isinstance(raw_rows, dict):
        raw_rows = raw_rows.get("results") or raw_rows.get("sources") or []
    rows = []
    for item in raw_rows if isinstance(raw_rows, list) else []:
        if not isinstance(item, dict):
            continue
        row = normalize_result(
            item.get("title") or item.get("name"),
            item.get("url") or item.get("link"),
            item.get("snippet") or item.get("content") or item.get("description"),
            item.get("publishedDate") or item.get("date"), "Linkup",
        )
        if row:
            rows.append(row)
    answer = data.get("answer") or data.get("sourcedAnswer") or ""
    rendered = render_results("Linkup Search API", query, rows, answer=safe_text(answer), max_results=max_results)
    rendered += "\n\nKeterangan biaya Linkup: perlu memeriksa paket dan kuota pada dashboard akun. Script tidak mengasumsikan kuota gratis tertentu; perhatikan batas paket sebelum penggunaan rutin."
    return rendered


# ============================================================================
# PROVIDER GRATIS TANPA KEY / DATA SPESIALIS (berita, akademik, ensiklopedia)
# ============================================================================

async def search_gdelt(query: str, max_results: int) -> str:
    """GDELT DOC 2.0: news search global, gratis dan tanpa API key."""
    data = await get_json(
        "https://api.gdeltproject.org/api/v2/doc/doc",
        {
            "query": query,
            "mode": "ArtList",
            "format": "json",
            "maxrecords": min(250, clamp_results(max_results)),
            "timespan": env("GDELT_TIMESPAN", "7d"),
            "sort": env("GDELT_SORT", "DateDesc"),
        },
        provider="GDELT DOC API",
    )
    rows = []
    for item in data.get("articles", []):
        if not isinstance(item, dict):
            continue
        row = normalize_result(
            item.get("title"), item.get("url"),
            " | ".join(filter(None, [safe_text(item.get("domain")), safe_text(item.get("sourcecountry")), safe_text(item.get("language"))])),
            item.get("seendate") or item.get("date"), "GDELT News",
        )
        if row:
            rows.append(row)
    rendered = render_results("GDELT DOC 2.0 (berita global)", query, rows, max_results=max_results)
    rendered += "\n\nKeterangan biaya GDELT: gratis tanpa API key. Khusus pencarian berita; artikel yang tersedia umumnya dibatasi pada jendela arsip berita terbaru. Hormati batas akses layanan."
    return rendered


async def search_google_news(query: str, max_results: int) -> str:
    """Google News RSS. RSS publik tidak memerlukan key; bukan API resmi ber-SLA."""
    params = {
        "q": query,
        "hl": env("GOOGLE_NEWS_HL", "id"),
        "gl": env("GOOGLE_NEWS_GL", "ID"),
        "ceid": env("GOOGLE_NEWS_CEID", "ID:id"),
    }
    xml_text = await get_text(
        "https://news.google.com/rss/search", params=params,
        headers={"User-Agent": "GooseMultiWebSearch/1.0"}, provider="Google News RSS",
    )
    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError as exc:
        raise RuntimeError("Google News RSS mengembalikan XML yang tidak valid") from exc

    rows = []
    for item in root.findall("./channel/item")[:clamp_results(max_results)]:
        def child_text(tag: str) -> str:
            node = item.find(tag)
            return (node.text or "").strip() if node is not None else ""
        row = normalize_result(child_text("title"), child_text("link"), child_text("description"), child_text("pubDate"), "Google News RSS")
        if row:
            rows.append(row)
    rendered = render_results("Google News RSS", query, rows, max_results=max_results)
    rendered += "\n\nKeterangan biaya Google News RSS: gratis tanpa API key. Ini endpoint RSS publik, bukan API komersial resmi dengan jaminan stabilitas; Google dapat mengubah format atau membatasi akses."
    return rendered


async def search_openalex(query: str, max_results: int) -> str:
    """OpenAlex academic search. No-key basic usage is free; free key raises daily budget."""
    params: dict[str, Any] = {
        "search": query,
        "per-page": clamp_results(max_results),
        "select": "id,doi,title,publication_date,publication_year,primary_location,authorships,type",
    }
    api_key = env("OPENALEX_API_KEY")
    if api_key:
        params["api_key"] = api_key
    email = env("OPENALEX_MAILTO")
    if email:
        params["mailto"] = email
    data = await get_json("https://api.openalex.org/works", params=params, provider="OpenAlex")
    rows = []
    for item in data.get("results", []):
        if not isinstance(item, dict):
            continue
        location = item.get("primary_location") or {}
        source = location.get("landing_page_url") or item.get("doi") or item.get("id")
        authors = []
        for author_item in (item.get("authorships") or [])[:3]:
            author = (author_item.get("author") or {}).get("display_name")
            if author:
                authors.append(author)
        snippet = "Penulis: " + ", ".join(authors) if authors else ""
        row = normalize_result(item.get("title"), source, snippet, item.get("publication_date"), "OpenAlex / Scholarly")
        if row:
            rows.append(row)
    rendered = render_results("OpenAlex (publikasi ilmiah)", query, rows, max_results=max_results)
    rendered += "\n\nKeterangan biaya OpenAlex: tanpa key mendapat anggaran gratis sekitar $0.10/hari; free API key memberi sekitar $1/hari. Free key tidak memerlukan metode pembayaran; penggunaan berbayar/prepaid terpisah."
    return rendered


async def search_crossref(query: str, max_results: int) -> str:
    """Crossref REST API: metadata artikel/DOI, gratis tanpa API key."""
    params: dict[str, Any] = {
        "query.bibliographic": query,
        "rows": clamp_results(max_results),
        "select": "DOI,title,URL,author,published,published-print,published-online,container-title,abstract",
    }
    email = env("CROSSREF_MAILTO")
    if email:
        params["mailto"] = email
    headers = {"User-Agent": f"GooseMultiWebSearch/1.0 (mailto:{email})"} if email else {"User-Agent": "GooseMultiWebSearch/1.0"}
    data = await get_json("https://api.crossref.org/works", params=params, headers=headers, provider="Crossref")
    message = data.get("message") or {}
    rows = []
    for item in message.get("items", []):
        if not isinstance(item, dict):
            continue
        titles = item.get("title") or []
        title = titles[0] if titles else item.get("DOI")
        pub = item.get("published-print") or item.get("published-online") or item.get("published") or {}
        date_parts = pub.get("date-parts") or [[]]
        date_values = date_parts[0] if date_parts else []
        published = "-".join(str(x).zfill(2) if i == 2 else str(x) for i, x in enumerate(date_values))
        authors = [a.get("family") or a.get("name") for a in (item.get("author") or [])[:3] if isinstance(a, dict)]
        abstract = re.sub(r"<[^>]+>", " ", item.get("abstract") or "")
        snippet = "Penulis: " + ", ".join(authors) if authors else ""
        if abstract:
            snippet += (" | " if snippet else "") + re.sub(r"\s+", " ", abstract)[:900]
        row = normalize_result(title, item.get("URL") or ("https://doi.org/" + item["DOI"] if item.get("DOI") else ""), snippet, published, "Crossref / DOI")
        if row:
            rows.append(row)
    rendered = render_results("Crossref (metadata ilmiah dan DOI)", query, rows, max_results=max_results)
    rendered += "\n\nKeterangan biaya Crossref: REST API publik gratis tanpa API key. Sertakan CROSSREF_MAILTO agar dapat menggunakan polite pool; ikuti rate limit respons API."
    return rendered


async def search_pubmed(query: str, max_results: int) -> str:
    """PubMed E-utilities: pencarian literatur biomedis, gratis tanpa key."""
    # NCBI meminta tool/email agar pemilik aplikasi dapat dihubungi bila ada masalah.
    common = {
        "db": "pubmed",
        "tool": "goose_multi_web_search",
    }
    # NCBI meminta email kontak yang valid; jangan mengirim alamat contoh/fiktif.
    ncbi_email = env("NCBI_EMAIL")
    if ncbi_email:
        common["email"] = ncbi_email
    api_key = env("NCBI_API_KEY")
    if api_key:
        common["api_key"] = api_key

    search_params = dict(common)
    search_params.update({"term": query, "retmax": clamp_results(max_results), "retmode": "json"})
    search_data = await get_json(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
        params=search_params, provider="PubMed ESearch",
    )
    ids = (search_data.get("esearchresult") or {}).get("idlist") or []
    if not ids:
        return render_results("PubMed E-utilities", query, [], max_results=max_results) + "\n\nKeterangan biaya: gratis tanpa API key."

    summary_params = dict(common)
    summary_params.update({"id": ",".join(ids), "retmode": "json"})
    # Dua request NCBI per pencarian: ESearch lalu ESummary.
    summary_data = await get_json(
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi",
        params=summary_params, provider="PubMed ESummary",
    )
    result_map = (summary_data.get("result") or {})
    rows = []
    for uid in ids:
        item = result_map.get(uid) or {}
        if not item:
            continue
        authors = [a.get("name") for a in (item.get("authors") or [])[:3] if isinstance(a, dict) and a.get("name")]
        snippet = "Penulis: " + ", ".join(authors) if authors else safe_text(item.get("fulljournalname"))
        row = normalize_result(
            item.get("title"), f"https://pubmed.ncbi.nlm.nih.gov/{uid}/", snippet,
            item.get("pubdate"), "PubMed / NCBI",
        )
        if row:
            rows.append(row)
    rendered = render_results("PubMed (literatur biomedis)", query, rows, max_results=max_results)
    rendered += "\n\nKeterangan biaya PubMed: gratis tanpa API key. NCBI merekomendasikan maksimum 3 request/detik tanpa key; script memakai 2 request per pencarian."
    return rendered


async def search_wikipedia(query: str, max_results: int) -> str:
    """Wikipedia MediaWiki REST search. Public API; no API key required."""
    language = re.sub(r"[^a-z-]", "", env("WIKIPEDIA_LANG", "id").lower()) or "id"
    base = f"https://{language}.wikipedia.org/w/rest.php/v1/search/page"
    data = await get_json(
        base,
        params={"q": query, "limit": clamp_results(max_results)},
        headers={"User-Agent": "GooseMultiWebSearch/1.0 (local MCP research tool)"},
        provider="Wikipedia REST API",
    )
    rows = []
    for item in data.get("pages", []):
        if not isinstance(item, dict):
            continue
        key = item.get("key") or item.get("title") or ""
        url = f"https://{language}.wikipedia.org/wiki/{quote(str(key).replace(' ', '_'))}" if key else ""
        snippet = item.get("description") or item.get("excerpt") or ""
        snippet = re.sub(r"<[^>]+>", " ", safe_text(snippet))
        row = normalize_result(item.get("title"), url, snippet, "", "Wikipedia")
        if row:
            rows.append(row)
    rendered = render_results(f"Wikipedia REST API ({language})", query, rows, max_results=max_results)
    rendered += "\n\nKeterangan biaya Wikipedia: gratis tanpa API key. Hasil hanya berasal dari ensiklopedia Wikipedia, bukan seluruh web."
    return rendered


def env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    """Read and clamp an integer environment setting."""
    raw = env(name)
    try:
        value = int(raw) if raw else default
    except ValueError:
        value = default
    return max(minimum, min(maximum, value))


def env_csv(name: str) -> list[str]:
    """Read a comma-separated environment setting."""
    return [part.strip() for part in env(name).split(",") if part.strip()]


def usd(value: float) -> str:
    """Format USD and optionally show an approximate IDR conversion."""
    rendered = f"${value:.4f} USD"
    raw_rate = env("OPENROUTER_USD_TO_IDR")
    if raw_rate:
        try:
            rate = float(raw_rate)
            if rate > 0:
                rendered += f" (± Rp{value * rate:,.0f})"
        except ValueError:
            pass
    return rendered


def openrouter_price_description(engine: str, mode: str = "") -> str:
    """Return documented search-only prices; model token charges are separate."""
    engine = (engine or "auto").lower()
    mode = (mode or "").lower()

    if engine == "exa":
        actual_mode = mode or "auto"
        rates = {
            "instant": 0.007,
            "fast": 0.007,
            "auto": 0.007,
            "deep-lite": 0.012,
            "deep": 0.012,
            "deep-reasoning": 0.015,
        }
        rate = rates.get(actual_mode)
        if rate is None:
            return f"Exa mode '{actual_mode}': cek tarif mode di dokumentasi OpenRouter."
        return f"Exa {actual_mode}: {usd(rate)}/request; termasuk 10 hasil pertama, lalu $0.001 per hasil tambahan."

    if engine == "parallel":
        actual_mode = mode or "basic"
        rates = {"turbo": 0.001, "fast": 0.001, "basic": 0.005, "advanced": 0.005}
        rate = rates.get(actual_mode)
        if rate is None:
            return f"Parallel mode '{actual_mode}': cek tarif mode di dokumentasi OpenRouter."
        return f"Parallel {actual_mode}: {usd(rate)}/request; termasuk 10 hasil pertama, lalu $0.001 per hasil tambahan."

    if engine == "perplexity":
        return f"Perplexity Search: {usd(0.005)}/request."

    if engine == "firecrawl":
        return f"Firecrawl: {usd(0.005)}/search + $0.0125 per hasil yang dikembalikan."

    if engine == "native":
        return "Native: mengikuti tarif provider/model (OpenAI/Anthropic/Google/Perplexity/SpaceXSI); tidak ada tarif tetap yang bisa dihitung di sini."

    if engine == "auto":
        return (
            "Auto: memakai native search jika tersedia pada provider/model (Gemini memakai Exa pada auto), selain itu memakai Exa. "
            "Biaya native mengikuti provider; fallback Exa mulai $0.007/request. "
            "Engine aktual tidak selalu dapat diketahui dari respons."
        )

    return "Tarif tidak diketahui; periksa halaman pricing provider."


def openrouter_usage_cost_note(
    data: dict[str, Any],
    engine: str,
    mode: str,
    citation_count: int,
    max_results: int,
    requested_model: str = "",
) -> str:
    """Summarize observed search usage and an explicitly limited cost estimate."""
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    details = usage.get("server_tool_use_details") if isinstance(usage.get("server_tool_use_details"), dict) else {}
    request_count = usage.get("web_search_requests", details.get("web_search_requests"))
    input_tokens = usage.get("input_tokens")
    output_tokens = usage.get("output_tokens")

    lines = ["Keterangan biaya OpenRouter:", f"- Tarif pencarian: {openrouter_price_description(engine, mode)}"]

    try:
        requests_used = int(request_count) if request_count is not None else None
    except (TypeError, ValueError):
        requests_used = None

    engine = (engine or "auto").lower()
    mode = (mode or "").lower()
    if requests_used is None:
        lines.append("- Biaya aktual pencarian: jumlah web_search_requests tidak disertakan dalam respons API; tidak dapat dihitung.")
    elif engine == "exa":
        rate = {"instant": 0.007, "fast": 0.007, "auto": 0.007, "deep-lite": 0.012, "deep": 0.012, "deep-reasoning": 0.015}.get(mode or "auto")
        if rate is not None:
            lines.append(f"- Biaya dasar terhitung: {usd(rate * requests_used)} ({requests_used} request × ${rate:.3f}).")
            if max_results > 10:
                lines.append("- max_results di atas 10: biaya tambahan $0.001 per hasil di atas 10 pada setiap pencarian yang benar-benar mengembalikan lebih dari 10 hasil; angka di atas hanya biaya dasar.")
    elif engine == "parallel":
        rate = {"turbo": 0.001, "fast": 0.001, "basic": 0.005, "advanced": 0.005}.get(mode or "basic")
        if rate is not None:
            lines.append(f"- Biaya dasar terhitung: {usd(rate * requests_used)} ({requests_used} request × ${rate:.3f}).")
            if max_results > 10:
                lines.append("- max_results di atas 10: biaya tambahan $0.001 per hasil di atas 10 pada setiap pencarian yang benar-benar mengembalikan lebih dari 10 hasil; angka di atas hanya biaya dasar.")
    elif engine == "perplexity":
        lines.append(f"- Biaya pencarian terhitung: {usd(0.005 * requests_used)} ({requests_used} request × $0.005).")
    elif engine == "firecrawl":
        lines.append(f"- Biaya dasar terhitung: {usd(0.005 * requests_used)} ({requests_used} search × $0.005), belum termasuk $0.0125 per hasil.")
        if citation_count:
            lines.append(f"- Ada {citation_count} URL sitasi unik yang ditampilkan; angka ini bukan hitungan tagihan resmi karena hasil duplikat telah digabung.")
    elif engine in ("auto", "native"):
        lines.append("- Total biaya search tidak dapat dipastikan dari engine auto/native; tarif mengikuti provider yang dipilih OpenRouter.")
    else:
        lines.append("- Biaya pencarian tidak dapat dihitung untuk engine ini.")

    if input_tokens is not None or output_tokens is not None:
        lines.append(f"- Pemakaian token model: input {input_tokens if input_tokens is not None else '?'}; output {output_tokens if output_tokens is not None else '?'}.")
    if requested_model.lower() == "openrouter/free":
        lines.append("- Biaya token model: $0 untuk Free Models Router; biaya web-search tetap berlaku sesuai engine di atas.")
    else:
        lines.append("- Biaya token model tidak termasuk estimasi di atas dan ditagihkan terpisah sesuai harga model.")
    return "\n".join(lines)


def pricing_overview() -> str:
    """Daftar harga/kuota. Kuota dan harga vendor bisa berubah; cek link resmi."""
    return "\n".join([
        "KETERANGAN HARGA DAN KUOTA SEARCH (USD; verifikasi dashboard sebelum penggunaan besar)",
        "--- GRATIS TANPA API KEY / PUBLIC ---",
        "- DDGS: gratis tanpa key; akses sumber dapat terkena rate-limit/blokir.",
        "- SearXNG: software gratis/open-source; instance publik/hosting bisa punya batas atau biaya server.",
        "- GDELT DOC API: gratis tanpa key; khusus berita dan ada batas frekuensi akses.",
        "- Google News RSS: gratis tanpa key; endpoint RSS publik tidak memiliki SLA API resmi.",
        "- OpenAlex: tanpa key sekitar $0.10 budget API/hari; free API key sekitar $1/hari (tanpa kartu).",
        "- Crossref REST API: gratis tanpa key; polite pool dengan mailto dan rate limit lebih baik.",
        "- PubMed E-utilities: gratis tanpa key; rekomendasi maksimum 3 request/detik tanpa key.",
        "- Wikipedia REST API: gratis tanpa key; khusus pencarian konten Wikipedia.",
        "--- GRATIS DENGAN KUOTA / FREE TIER ---",
        "- Exa Direct: paket Free $10 kredit/bulan + kredit pendaftaran; Search $0.007/1.000 request, Deep Search $0.012-$0.015/1.000 request.",
        "- Firecrawl: Free 1.000 kredit/bulan tanpa kartu; Search 2 kredit per 10 hasil (dibulatkan ke atas).",
        "- Brave Search: $5 kredit gratis/bulan; setara ±1.000 request Search pada tarif $5/1.000; kartu diperlukan untuk aktivasi.",
        "- SerpApi: Free 250 pencarian/bulan.",
        "- Linkup: cek paket/dashboard; script tidak mengasumsikan angka kuota gratis tertentu.",
        "- Tavily direct: paket Researcher Free 1.000 credits/bulan tanpa kartu; basic 1 credit/request. Setelah kuota habis request berhenti kecuali upgrade/aktifkan PAYG ($0.008/credit).",
        "--- BERBAYAR / KUOTA PROVIDER ---",
        "- Novita Exa (script meminta text + highlights): cek billing Novita; biaya bisa mencakup request dan konten per hasil.",
        "- Novita Tavily basicSearch: cek tarif dan saldo pada dashboard Novita.",
        "- OpenRouter Exa: $0.007/request (instant/fast/auto), $0.012 (deep-lite/deep), $0.015 (deep-reasoning); termasuk 10 hasil, lalu $0.001/hasil tambahan.",
        "- OpenRouter Parallel: $0.001/request (turbo/fast) atau $0.005/request (basic/advanced); biaya hasil tambahan dapat berlaku.",
        "- OpenRouter Perplexity: $0.005/request.",
        "- OpenRouter Firecrawl: $0.005/search + $0.0125 per hasil; menggunakan API key yang dikelola OpenRouter.",
        "- OpenRouter Free Models Router (`openrouter/free`): token model $0; model dipilih otomatis, ketersediaan dan rate-limit dapat berubah.",
        "- OpenRouter default script: Parallel Basic $0.005/request + openrouter/free $0 token model; dukungan bahasa luas termasuk Indonesia.",
        "- Parallel Turbo lebih murah ($0.001/request; maksimal 10 hasil sebelum biaya tambahan), tetapi ketersediaan bahasa yang didokumentasikan hanya Inggris dan Jepang.",
        "- OpenRouter Native/Auto: tarif mengikuti provider/model yang dipilih; token model juga ditagih terpisah.",
        "- OpenRouter X Search (SpaceXSI, opsional): sejak 21 Sep 2026, $5/1.000 post dan $10/1.000 profil yang diambil; terpisah dari web search.",
        "PENTING: kuota gratis tidak sama dengan akses tanpa batas. Pantau usage, set spending limit, dan periksa saldo vendor.",
        "Sumber utama: https://exa.ai/pricing | https://www.firecrawl.dev/pricing | https://brave.com/search/api/",
        "https://serpapi.com/pricing | https://help.openalex.org/access/pricing/ | https://www.crossref.org/documentation/retrieve-metadata/rest-api/",
        "https://eutilities.github.io/site/API_Key/usageandkey/ | https://docs.firecrawl.dev/features/search",
    ])


def _openrouter_citation(annotation: dict[str, Any]) -> dict[str, str] | None:
    """Normalize both nested and legacy/flattened OpenRouter URL annotations."""
    nested = annotation.get("url_citation")
    citation = nested if isinstance(nested, dict) else annotation

    url = citation.get("url") or annotation.get("url")
    title = citation.get("title") or annotation.get("title") or url
    content = (
        citation.get("content")
        or citation.get("snippet")
        or annotation.get("content")
        or annotation.get("snippet")
        or ""
    )
    published = (
        citation.get("published_date")
        or citation.get("published")
        or citation.get("date")
        or annotation.get("published_date")
        or annotation.get("date")
        or ""
    )
    return normalize_result(title, url, content, published, "OpenRouter")


def search_openrouter_annotations(data: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    """Extract answer text and URL citations from OpenRouter Responses output.

    OpenRouter's documented annotation shape is:
      {"type": "url_citation", "url_citation": {"url": ..., "title": ..., "content": ...}}
    The flattened form is also accepted for compatibility with older responses.
    """
    text_parts: list[str] = []
    citation_rows: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    def add_annotations(annotations: Any) -> None:
        if not isinstance(annotations, list):
            return
        for annotation in annotations:
            if not isinstance(annotation, dict):
                continue
            if annotation.get("type") not in ("url_citation", "url"):
                continue
            row = _openrouter_citation(annotation)
            if not row:
                continue
            key = normalize_url(row["url"])
            if key not in seen_urls:
                seen_urls.add(key)
                citation_rows.append(row)

    # Responses API format: output -> message -> content -> output_text.
    output_items = data.get("output", [])
    if isinstance(output_items, list):
        for output_item in output_items:
            if not isinstance(output_item, dict) or output_item.get("type") != "message":
                continue
            add_annotations(output_item.get("annotations"))
            for part in output_item.get("content", []):
                if not isinstance(part, dict):
                    continue
                if part.get("type") in ("output_text", "text") and part.get("text"):
                    text_parts.append(str(part["text"]))
                add_annotations(part.get("annotations"))

    # Also tolerate Chat Completions-shaped payloads if the endpoint response evolves.
    choices = data.get("choices", [])
    if isinstance(choices, list):
        for choice in choices:
            if not isinstance(choice, dict):
                continue
            message = choice.get("message") or {}
            if not isinstance(message, dict):
                continue
            content = message.get("content", "")
            if isinstance(content, str) and content.strip():
                text_parts.append(content)
            add_annotations(message.get("annotations"))

    return "\n".join(part.strip() for part in text_parts if part.strip()).strip(), citation_rows


async def search_openrouter(query: str, max_results: int) -> str:
    """Search using OpenRouter's agentic web-search server tool.

    Implements the documented web_search parameters: all six engines, engine
    modes, result/context limits, domain filters, approximate location, and the
    opt-in X Search parameters for SpaceXSI native search.
    """
    api_key = env("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY belum diatur")

    model = env("OPENROUTER_SEARCH_MODEL", "openrouter/free")
    engine = env("OPENROUTER_SEARCH_ENGINE", "parallel").lower()
    valid_engines = {"auto", "native", "exa", "firecrawl", "parallel", "perplexity"}
    if engine not in valid_engines:
        raise RuntimeError(
            "OPENROUTER_SEARCH_ENGINE tidak valid. Pilih: " + ", ".join(sorted(valid_engines))
        )

    requested_results = clamp_provider_results("openrouter", max_results)
    parameters: dict[str, Any] = {
        "engine": engine,
        "max_results": requested_results,
        "max_total_results": env_int("OPENROUTER_MAX_TOTAL_RESULTS", 20, 1, 100),
        "max_uses": env_int("OPENROUTER_MAX_USES", 3, 1, 30),
    }

    context_size = env("OPENROUTER_SEARCH_CONTEXT_SIZE", "medium").lower()
    if context_size not in {"low", "medium", "high"}:
        raise RuntimeError("OPENROUTER_SEARCH_CONTEXT_SIZE harus low, medium, atau high")
    parameters["search_context_size"] = context_size

    # Exact character cap (1-100,000) takes precedence over search_context_size.
    raw_max_characters = env("OPENROUTER_MAX_CHARACTERS")
    if raw_max_characters:
        try:
            max_characters = int(raw_max_characters)
        except ValueError as exc:
            raise RuntimeError("OPENROUTER_MAX_CHARACTERS harus berupa integer 1-100000") from exc
        if not 1 <= max_characters <= 100_000:
            raise RuntimeError("OPENROUTER_MAX_CHARACTERS harus berada di rentang 1-100000")
        parameters["max_characters"] = max_characters

    # `mode` is engine-specific. The API ignores it for all other engines.
    mode = env("OPENROUTER_SEARCH_MODE").lower()
    valid_modes = {
        "exa": {"instant", "fast", "auto", "deep-lite", "deep", "deep-reasoning"},
        "parallel": {"turbo", "fast", "basic", "advanced"},
    }
    if engine in valid_modes:
        # Parallel Basic has broad language support; Turbo is documented for English/Japanese.
        default_mode = "basic" if engine == "parallel" else ""
        mode = mode or default_mode
        if mode and mode not in valid_modes[engine]:
            raise RuntimeError(
                f"OPENROUTER_SEARCH_MODE tidak valid untuk {engine}. Pilih: "
                + ", ".join(sorted(valid_modes[engine]))
            )
        if mode:
            parameters["mode"] = mode
    elif mode:
        # Avoid silently implying that a mode affects native/other engines.
        mode = ""

    allowed_domains = env_csv("OPENROUTER_ALLOWED_DOMAINS")
    excluded_domains = env_csv("OPENROUTER_EXCLUDED_DOMAINS")
    mutually_exclusive_domains = {"firecrawl", "parallel", "perplexity"}
    if engine in mutually_exclusive_domains and allowed_domains and excluded_domains:
        raise RuntimeError(
            f"Engine {engine} tidak menerima allowed_domains dan excluded_domains bersamaan. "
            "Isi salah satu saja. Exa mengizinkan keduanya."
        )
    if allowed_domains:
        parameters["allowed_domains"] = allowed_domains
    if excluded_domains:
        parameters["excluded_domains"] = excluded_domains

    # Approximate location is supported only by native provider search.
    user_location: dict[str, str] = {"type": "approximate"}
    for field, variable in (
        ("city", "OPENROUTER_LOCATION_CITY"),
        ("region", "OPENROUTER_LOCATION_REGION"),
        ("country", "OPENROUTER_LOCATION_COUNTRY"),
        ("timezone", "OPENROUTER_LOCATION_TIMEZONE"),
    ):
        value = env(variable)
        if value:
            user_location[field] = value
    if len(user_location) > 1:
        parameters["user_location"] = user_location

    # Optional X/Twitter search. Only SpaceXSI native search uses this object.
    x_allowed = [x.lstrip("@").strip() for x in env_csv("OPENROUTER_X_ALLOWED_HANDLES")]
    x_excluded = [x.lstrip("@").strip() for x in env_csv("OPENROUTER_X_EXCLUDED_HANDLES")]
    x_enabled = env_bool("OPENROUTER_X_SEARCH", False) or bool(
        x_allowed or x_excluded or env("OPENROUTER_X_FROM_DATE") or env("OPENROUTER_X_TO_DATE")
        or env_bool("OPENROUTER_X_IMAGE_UNDERSTANDING", False)
        or env_bool("OPENROUTER_X_VIDEO_UNDERSTANDING", False)
    )
    if x_enabled:
        if x_allowed and x_excluded:
            raise RuntimeError(
                "OPENROUTER_X_ALLOWED_HANDLES dan OPENROUTER_X_EXCLUDED_HANDLES saling eksklusif."
            )
        if len(x_allowed) > 20 or len(x_excluded) > 20:
            raise RuntimeError("Filter handle X maksimal 20 akun.")
        x_search: dict[str, Any] = {}
        if x_allowed:
            x_search["allowed_x_handles"] = x_allowed
        if x_excluded:
            x_search["excluded_x_handles"] = x_excluded
        from_date = env("OPENROUTER_X_FROM_DATE")
        to_date = env("OPENROUTER_X_TO_DATE")
        for field, value in (("from_date", from_date), ("to_date", to_date)):
            if value:
                try:
                    date.fromisoformat(value)
                except ValueError as exc:
                    raise RuntimeError(f"Tanggal {field} harus berformat ISO YYYY-MM-DD") from exc
                x_search[field] = value
        if from_date and to_date and from_date > to_date:
            raise RuntimeError("OPENROUTER_X_FROM_DATE tidak boleh setelah OPENROUTER_X_TO_DATE")
        if env_bool("OPENROUTER_X_IMAGE_UNDERSTANDING", False):
            x_search["enable_image_understanding"] = True
        if env_bool("OPENROUTER_X_VIDEO_UNDERSTANDING", False):
            x_search["enable_video_understanding"] = True
        parameters["x_search"] = x_search

    payload: dict[str, Any] = {
        "model": model,
        "input": (
            f"Search the web for: {query}\n"
            "Give concise, factual findings in the same language as the query. "
            "Include publication dates when available, distinguish confirmed facts from inference, "
            "and use the sources returned by web search. Do not invent sources or URLs."
        ),
        "tools": [{"type": "openrouter:web_search", "parameters": parameters}],
        "max_tool_calls": env_int("OPENROUTER_MAX_TOOL_CALLS", 8, 1, 30),
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    referer = env("OPENROUTER_HTTP_REFERER")
    app_title = env("OPENROUTER_APP_TITLE", "Goose Multi Web Search")
    if referer:
        headers["HTTP-Referer"] = referer
    if app_title:
        headers["X-Title"] = app_title

    data = await post_json(
        "https://openrouter.ai/api/v1/responses",
        payload,
        headers,
        "OpenRouter Web Search",
    )

    if isinstance(data.get("error"), dict):
        error = data["error"]
        raise RuntimeError(
            "OpenRouter API error: "
            + safe_text(error.get("message") or error)[:1200]
        )

    answer, citation_rows = search_openrouter_annotations(data)
    if not answer and not citation_rows:
        raise RuntimeError(
            "OpenRouter tidak mengembalikan output teks atau sitasi. Respons: "
            + json.dumps(data, ensure_ascii=False)[:1800]
        )

    configuration = f"engine: {engine}"
    if mode:
        configuration += f", mode: {mode}"
    rendered = render_results(
        f"OpenRouter Web Search (model: {model}; {configuration})",
        query,
        citation_rows,
        answer=answer,
        max_results=requested_results,
    )
    if model.lower() == "openrouter/free":
        routed_model = safe_text(data.get("model")) or "model gratis yang tersedia"
        rendered += f"\n\nModel gratis yang dipilih OpenRouter: {routed_model}."

    if user_location and len(user_location) > 1 and engine not in {"auto", "native"}:
        rendered += "\nCatatan lokasi: user_location hanya dipakai pada native provider search; engine ini mengabaikannya."
    if x_enabled:
        rendered += (
            "\nCatatan X Search: opsi ini hanya aktif pada native search SpaceXSI. "
            "Biaya X terpisah dari web search: $5 per 1.000 post dan $10 per 1.000 profil yang diambil; "
            "jumlah item tagihan tidak dapat dihitung dari jumlah sitasi web yang ditampilkan."
        )

    if env_bool("OPENROUTER_SHOW_COST", True):
        cost_note = openrouter_usage_cost_note(
            data, engine, mode, len(citation_rows), requested_results, requested_model=model
        )
        rendered += "\n\n" + cost_note
    return rendered


async def openrouter_search_capabilities() -> str:
    """Fetch the live Web Search server-tool engine catalog and pricing from OpenRouter."""
    api_key = env("OPENROUTER_MANAGEMENT_KEY")
    if not api_key:
        raise RuntimeError(
            "OPENROUTER_MANAGEMENT_KEY belum diatur. Endpoint katalog server tools "
            "OpenRouter memerlukan Management API Key; OPENROUTER_API_KEY biasa dipakai untuk search."
        )
    data = await get_json(
        "https://openrouter.ai/api/v1/tools/openrouter:web_search",
        headers={"Authorization": f"Bearer {api_key}"},
        provider="OpenRouter Web Search capabilities",
    )
    tool_data = data.get("data") if isinstance(data.get("data"), dict) else data
    engines = tool_data.get("engines") or []
    lines = [
        "OpenRouter Web Search server tool",
        f"Status: {tool_data.get('status', 'tidak dilaporkan')}",
        f"API formats: {', '.join(tool_data.get('supported_api_formats') or []) or 'tidak dilaporkan'}",
        f"Native support: {safe_text(tool_data.get('native_support') or 'tidak dilaporkan')}",
        "Engine yang saat ini diiklankan oleh API:"
    ]
    for item in engines:
        if not isinstance(item, dict):
            continue
        engine_id = safe_text(item.get("id"))
        name = safe_text(item.get("name")) or engine_id
        regions = ", ".join(item.get("data_regions") or [])
        lines.append(f"- {engine_id} ({name}); executor={item.get('executed_by', '?')}; regions={regions or '?'}")
        for price in item.get("pricing") or []:
            if isinstance(price, dict):
                lines.append(
                    f"  pricing: {price.get('price', '?')} / {price.get('unit', '?')}"
                    + (f"; mode={price.get('mode')}" if price.get("mode") else "")
                )
    lines.append("\nCatatan: daftar ini dibaca langsung dari API; mesin dan tarif dapat berubah.")
    return "\n".join(lines)


async def check_openrouter_model_native_search(model: str) -> str:
    """Inspect a model's endpoints for the native openrouter:web_search capability."""
    model = model.strip()
    if "/" not in model:
        raise RuntimeError("Format model harus author/slug, contoh: anthropic/claude-sonnet-4")
    author, slug = model.split("/", 1)
    if not author or not slug:
        raise RuntimeError("Format model harus author/slug")
    api_key = env("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY belum diatur")
    url = (
        "https://openrouter.ai/api/v1/models/"
        + quote(author, safe="") + "/" + quote(slug, safe="") + "/endpoints"
    )
    data = await get_json(url, headers={"Authorization": f"Bearer {api_key}"}, provider="OpenRouter model endpoints")
    body = data.get("data") if isinstance(data.get("data"), dict) else data
    endpoints = body.get("endpoints") or []
    matches = []
    for endpoint in endpoints:
        if not isinstance(endpoint, dict):
            continue
        native_tools = endpoint.get("native_tools") or {}
        native_search = native_tools.get("openrouter:web_search")
        if native_search:
            matches.append((endpoint, native_search))
    if not endpoints:
        return f"Tidak ada daftar endpoint yang dikembalikan untuk {model}. Respons: {json.dumps(data, ensure_ascii=False)[:1200]}"
    lines = [f"Model: {model}", f"Total endpoint: {len(endpoints)}"]
    if matches:
        lines.append(f"Native web search tersedia pada {len(matches)} endpoint:")
        for endpoint, native_search in matches:
            lines.append(
                f"- {endpoint.get('name') or endpoint.get('provider_name') or 'endpoint'} "
                f"(provider={endpoint.get('provider_name', '?')}; tool={safe_text(native_search)})"
            )
    else:
        lines.append("Tidak ditemukan endpoint dengan native_tools['openrouter:web_search'].")
    lines.append(
        "\nPenting: native search hanya salah satu jalur. Model tool-calling tetap dapat memakai "
        "engine OpenRouter (Exa/Firecrawl/Parallel/Perplexity) walaupun endpoint-nya tidak native."
    )
    return "\n".join(lines)


# Registry semua provider. Provider akademik/news tersedia eksplisit; auto fokus web umum.
PROVIDERS = {
    # Search engine/meta search umum
    "ddgs": search_ddgs,
    "searxng": search_searxng,
    "tavily": search_tavily,
    "novita_exa": search_novita_exa,
    "novita_tavily": search_novita_tavily,
    "openrouter": search_openrouter,
    "exa": search_exa,
    "firecrawl": search_firecrawl,
    "brave": search_brave,
    "serpapi": search_serpapi,
    "linkup": search_linkup,
    # Berita dan RSS
    "gdelt": search_gdelt,
    "google_news": search_google_news,
    # Literatur ilmiah / ensiklopedia
    "openalex": search_openalex,
    "crossref": search_crossref,
    "pubmed": search_pubmed,
    "wikipedia": search_wikipedia,
}

# Auto: mulai dari opsi publik/gratis, lalu free-tier yang butuh key, terakhir provider berbayar.
# Catatan: API free-tier dapat menghabiskan kuota bulanan dan perlu dipantau.
AUTO_ORDER = (
    "ddgs", "searxng", "gdelt", "google_news",
    "firecrawl", "exa", "serpapi", "brave", "linkup",
    "tavily", "openalex", "crossref", "pubmed", "wikipedia",
    "novita_exa", "novita_tavily", "openrouter",
)

# free_only hanya memakai endpoint publik/no-key, bukan akun free-tier yang bisa dikaitkan ke billing.
# SearXNG tetap bisa memiliki biaya hosting; setiap endpoint publik punya rate limit/policy sendiri.
FREE_ONLY_ORDER = (
    "ddgs", "searxng", "gdelt", "google_news",
    "openalex", "crossref", "pubmed", "wikipedia",
)

# free_tier mengizinkan API key pada paket gratis. Jika akun diubah ke paket berbayar/PAYG,
# pemanggilan provider bisa mengikuti aturan billing akun tersebut.
FREE_TIER_ORDER = ("tavily", "exa", "firecrawl", "serpapi")


def provider_status() -> str:
    """Tampilkan status env, label biaya, dan referensi harga provider."""
    checks = {
        "ddgs": "tersedia jika paket ddgs terpasang (gratis tanpa API key)",
        "searxng": "configured" if env("SEARXNG_URL") else "belum diatur (software gratis; perlu URL instance)",
        "tavily": "configured" if env("TAVILY_API_KEY") else "belum diatur (free tier dengan kuota)",
        "novita_exa": "configured" if env("NOVITA_API_KEY") else "belum diatur (NOVITA_API_KEY)",
        "novita_tavily": "configured" if env("NOVITA_API_KEY") else "belum diatur (NOVITA_API_KEY)",
        "openrouter": "configured" if env("OPENROUTER_API_KEY") else "belum diatur (OPENROUTER_API_KEY)",
        "exa": "configured" if env("EXA_API_KEY") else "belum diatur (free credits bulanan; EXA_API_KEY)",
        "firecrawl": "configured" if env("FIRECRAWL_API_KEY") else "tanpa key dapat dicoba dengan rate limit lebih rendah; free credits bulanan tersedia",
        "brave": "configured" if env("BRAVE_API_KEY") else "belum diatur (kredit gratis bulanan; perlu aktivasi akun/kartu)",
        "serpapi": "configured" if env("SERPAPI_API_KEY") else "belum diatur (free 250 searches/bulan)",
        "linkup": "configured" if env("LINKUP_API_KEY") else "belum diatur (LINKUP_API_KEY; cek free allowance akun)",
        "gdelt": "tersedia (gratis tanpa API key; berita)",
        "google_news": "tersedia (RSS publik tanpa API key; berita)",
        "openalex": "tersedia tanpa key (budget gratis harian; OPENALEX_API_KEY opsional)",
        "crossref": "tersedia (gratis tanpa API key; DOI/metadata)",
        "pubmed": "tersedia (gratis tanpa API key; literatur biomedis)",
        "wikipedia": "tersedia (gratis tanpa API key; konten Wikipedia)",
    }
    lines = [f"- {name}: {value}" for name, value in checks.items()]
    lines.extend(["", pricing_overview()])
    return "\n".join(lines)


@mcp.tool()
async def web_search(query: str, provider: str = "auto", max_results: int = 8) -> str:
    """
    Search the web.
    provider: auto, free_only, free_tier, atau nama provider dari list_search_providers.
    free_only memakai endpoint publik/no-key. free_tier memakai akun berkuota gratis
    (Tavily, Exa, Firecrawl, SerpApi). Periksa billing jika akun pernah di-upgrade/PAYG.
    """
    query = query.strip()
    if not query:
        return "ERROR: query tidak boleh kosong."

    selected = provider.strip().lower()
    if selected in ("auto", "free_only", "free_tier"):
        if selected == "auto":
            order = AUTO_ORDER
        elif selected == "free_only":
            order = FREE_ONLY_ORDER
        else:
            order = FREE_ONLY_ORDER + FREE_TIER_ORDER
        errors = []
        for name in order:
            try:
                result = await PROVIDERS[name](query, clamp_provider_results(name, max_results))
                if "Tidak ada hasil URL terstruktur" not in result:
                    return result + f"\n\nMode {selected}: berhasil menggunakan {name}."
                errors.append(f"{name}: hasil kosong")
            except Exception as exc:
                errors.append(f"{name}: {exc}")
        return (
            f"Mode {selected}: semua provider gagal atau tidak mengembalikan hasil.\n"
            + "\n".join(errors)
        )

    if selected not in PROVIDERS:
        return "Provider tidak dikenal. Pilih: auto, free_only, free_tier, " + ", ".join(PROVIDERS.keys())
    try:
        return await PROVIDERS[selected](query, clamp_provider_results(selected, max_results))
    except Exception as exc:
        return f"ERROR dari {selected}: {exc}"


@mcp.tool()
async def web_search_multi(
    query: str,
    providers: str = "ddgs,searxng,gdelt,google_news",
    max_results: int = 5,
) -> str:
    """
    Search beberapa provider sekaligus. Isi providers dengan nama dipisahkan koma.
    Provider free-tier dapat memakai kredit bulanan; provider berbayar dapat menimbulkan biaya.
    Contoh: ddgs,searxng,gdelt,google_news,crossref,pubmed.
    """
    query = query.strip()
    if not query:
        return "ERROR: query tidak boleh kosong."

    names = [x.strip().lower() for x in providers.split(",") if x.strip()]
    names = list(dict.fromkeys(names))
    invalid = [name for name in names if name not in PROVIDERS]
    if invalid:
        return "Provider tidak dikenal: " + ", ".join(invalid) + ". Tersedia: " + ", ".join(PROVIDERS)
    if not names:
        return "ERROR: pilih minimal satu provider."

    async def run_one(name: str) -> tuple[str, str]:
        try:
            return name, await PROVIDERS[name](query, clamp_provider_results(name, max_results))
        except Exception as exc:
            return name, f"ERROR: {exc}"

    outputs = await asyncio.gather(*(run_one(name) for name in names))
    return "\n\n".join(f"========== {name.upper()} ==========\n{text}" for name, text in outputs)


@mcp.tool()
async def list_search_providers() -> str:
    """List search providers, environment configuration, free quotas, and pricing notes."""
    return provider_status()


@mcp.tool()
async def list_openrouter_web_search_engines() -> str:
    """Fetch the currently available OpenRouter web-search engines and their live pricing."""
    try:
        return await openrouter_search_capabilities()
    except Exception as exc:
        return f"ERROR OpenRouter capabilities: {exc}"


@mcp.tool()
async def check_openrouter_model_search(model: str) -> str:
    """Check whether a specific OpenRouter model has native web-search endpoints."""
    try:
        return await check_openrouter_model_native_search(model)
    except Exception as exc:
        return f"ERROR checking OpenRouter model: {exc}"


async def run_cli(query: str, provider: str, max_results: int) -> int:
    if provider == "multi":
        output = await web_search_multi(query, max_results=max_results)
    else:
        output = await web_search(query, provider=provider, max_results=max_results)
    print(output)
    failed = output.startswith("ERROR:") or "semua provider gagal" in output.lower()
    return 1 if failed else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-provider web search MCP server for Goose and OpenCode")
    parser.add_argument("--query", help="Run a one-shot search instead of starting MCP")
    parser.add_argument("--provider", default="auto", help="auto, free_only, free_tier, provider name, or multi")
    parser.add_argument("--max-results", type=int, default=8)
    parser.add_argument("--pricing", action="store_true", help="Show search provider pricing notes and exit")
    parser.add_argument("--openrouter-capabilities", action="store_true", help="Fetch live OpenRouter web-search engines and pricing")
    parser.add_argument("--check-openrouter-model", help="Check native web-search endpoints for author/model-id")
    args = parser.parse_args()

    if args.pricing:
        print(pricing_overview())
        return

    if args.openrouter_capabilities:
        try:
            print(asyncio.run(openrouter_search_capabilities()))
        except Exception as exc:
            parser.exit(1, f"ERROR: {exc}\n")
        return

    if args.check_openrouter_model:
        try:
            print(asyncio.run(check_openrouter_model_native_search(args.check_openrouter_model)))
        except Exception as exc:
            parser.exit(1, f"ERROR: {exc}\n")
        return

    if args.query:
        raise SystemExit(asyncio.run(run_cli(args.query, args.provider, args.max_results)))

    mcp.run(transport="stdio")


# Catatan: jangan commit file .env/API key ke Git. Gunakan environment variable
# atau secret manager, dan aktifkan spending limit di dashboard provider berbayar.
if __name__ == "__main__":
    main()
