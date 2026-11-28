"""Общие помощники: аккуратная загрузка страниц и разбор португальских дат."""
import calendar
import re
import time
import urllib.robotparser
from datetime import date
from urllib.parse import urlparse

import requests

USER_AGENT = "PortoAfishaBot/0.1 (personal daily digest, 1 request/day)"
_robots_cache = {}


def allowed_by_robots(url):
    """Проверяем robots.txt сайта: можно ли нам читать эту страницу."""
    parts = urlparse(url)
    root = f"{parts.scheme}://{parts.netloc}"
    if root not in _robots_cache:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = requests.get(root + "/robots.txt", headers={"User-Agent": USER_AGENT}, timeout=20)
            if r.status_code == 200:
                rp.parse(r.text.splitlines())
            else:
                rp.parse([])  # нет robots.txt — значит, ограничений нет
        except requests.RequestException:
            rp.parse([])
        _robots_cache[root] = rp
    return _robots_cache[root].can_fetch(USER_AGENT, url)


def get(url, **kw):
    """requests.get с тремя попытками: сайты иногда отвечают не с первого раза."""
    last, timeout = None, kw.pop("timeout", 30)
    for attempt in range(3):
        try:
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout, **kw)
            if r.status_code < 500:
                return r
            last = requests.HTTPError(f"{r.status_code} от {url}")
        except requests.RequestException as e:
            last = e
        time.sleep(5 * (attempt + 1))
    raise last


def fetch(url, pause=1.0):
    """Скачать страницу. Между запросами — пауза, чтобы не нагружать сайт."""
    if not allowed_by_robots(url):
        raise RuntimeError(f"robots.txt запрещает читать {url}")
    time.sleep(pause)
    r = get(url)
    r.raise_for_status()
    # Некоторые сайты не указывают кодировку — тогда считаем, что это UTF-8
    if "charset" not in r.headers.get("Content-Type", "").lower():
        r.encoding = "utf-8"
    return r.text


PT_MONTHS = {"JAN": 1, "FEV": 2, "MAR": 3, "ABR": 4, "MAI": 5, "JUN": 6,
             "JUL": 7, "AGO": 8, "SET": 9, "OUT": 10, "NOV": 11, "DEZ": 12}
_PART = re.compile(r"^(?:(\d{1,2})\s+)?(?:([A-ZÇ]{3})\w*\s*)?(\d{4})?$")


def _parse_part(text):
    m = _PART.match(text.strip().upper())
    if not m or not (m.group(2) or m.group(3)):
        return None
    day = int(m.group(1)) if m.group(1) else None
    month = PT_MONTHS.get(m.group(2)) if m.group(2) else None
    year = int(m.group(3)) if m.group(3) else None
    if m.group(2) and month is None:
        return None
    return day, month, year


def parse_pt_range(text):
    """'16 OUT 2026 – MAR 2027' → (date(2026,10,16), date(2027,3,31)).
    Возвращает None, если строка не похожа на период."""
    pieces = re.split(r"\s*[–—-]\s*", text.strip())
    if len(pieces) != 2:
        return None
    a, b = _parse_part(pieces[0]), _parse_part(pieces[1])
    if not a or not b or not b[2]:
        return None
    ed, em, ey = b
    em = em or 12
    ed = ed or calendar.monthrange(ey, em)[1]
    end = date(ey, em, ed)
    sd, sm, sy = a
    sm = sm or em
    sd = sd or 1
    sy = sy or ey
    start = date(sy, sm, sd)
    if start > end and not a[2]:
        start = date(sy - 1, sm, sd)
    return start, end


def parse_pt_day(text):
    """'28 NOV 2026' → date(2026, 11, 28)."""
    m = re.match(r"^(\d{1,2})\s+([A-ZÇ]{3})\w*\s+(\d{4})$", text.strip().upper())
    if not m or m.group(2) not in PT_MONTHS:
        return None
    return date(int(m.group(3)), PT_MONTHS[m.group(2)], int(m.group(1)))


# ── Аккуратные названия ──
TRUNCATED = re.compile(r"\s*(\.\.\.|…)\s*$")


def clip(text, limit):
    """Обрезать по границе слова и поставить «…», а не рубить посреди слова."""
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:—-–(")
    return cut + "…"


_TITLE_CACHE_FILE = None
_title_cache = None


def _cache():
    global _title_cache, _TITLE_CACHE_FILE
    if _title_cache is None:
        import json
        from pathlib import Path
        _TITLE_CACHE_FILE = Path(__file__).resolve().parent.parent / "data" / "title_cache.json"
        _title_cache = json.loads(_TITLE_CACHE_FILE.read_text(encoding="utf-8")) if _TITLE_CACHE_FILE.exists() else {}
    return _title_cache


def save_title_cache():
    import json
    if _title_cache is not None:
        _TITLE_CACHE_FILE.parent.mkdir(exist_ok=True)
        _TITLE_CACHE_FILE.write_text(json.dumps(_title_cache, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def full_title(title, url):
    """Если сайт сам обрезал название («…»), берём полное со страницы события.
    Каждая страница открывается один раз — дальше название берётся из памяти
    (data/title_cache.json). Если не вышло — обрезаем аккуратно по слову."""
    if not TRUNCATED.search(title or "") or not url:
        return title
    cache = _cache()
    if url not in cache:
        cache[url] = None
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(fetch(url, pause=0.5), "html.parser")
            og = soup.find("meta", property="og:title")
            cand = og["content"] if og and og.get("content") else (soup.h1.get_text(" ", strip=True) if soup.h1 else "")
            cand = re.sub(r"\s*[|–—-]\s*(Agenda Porto|Serralves|Fundação de Serralves).*$", "", cand).strip()
            head = TRUNCATED.sub("", title).strip()[:15].lower()
            if cand and cand.lower().startswith(head):
                cache[url] = cand
        except Exception:
            pass
    if cache[url]:
        return cache[url]
    stem = TRUNCATED.sub("", title).strip()
    return (stem.rsplit(" ", 1)[0] if " " in stem else stem).rstrip(" ,;:—-–(") + "…"
