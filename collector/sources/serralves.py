"""Serralves: выставки (с главной страницы) и мероприятия (со страницы «Agenda»)."""
import re

from bs4 import BeautifulSoup

from collector.common import clip, fetch, full_title, parse_pt_day, parse_pt_range

BASE = "https://www.serralves.pt/"


def _abs(href):
    return href if href.startswith("http") else BASE + href.lstrip("/")


def exhibitions():
    soup = BeautifulSoup(fetch(BASE), "html.parser")
    result, seen = [], set()
    for a in soup.find_all("a", href=re.compile(r"ciclo-serralves/")):
        url = _abs(a["href"])
        parts = list(a.stripped_strings)
        if url in seen or len(parts) < 2:
            continue
        item = {"title": full_title(parts[0], url), "url": url, "source": "Serralves",
                "start": None, "end": None, "permanent": False}
        rest = []
        for p in parts[1:]:
            rng = parse_pt_range(p)
            if rng:
                item["start"], item["end"] = rng[0].isoformat(), rng[1].isoformat()
            elif "PERMANENTE" in p.upper():
                item["permanent"] = True
            else:
                rest.append(p)
        if not (item["start"] or item["permanent"]):
            continue  # это не выставка (например, ссылка на раздел)
        # последний текстовый кусок — место, остальное — подзаголовок
        item["place"] = rest[-1] if rest else "Serralves"
        item["subtitle"] = " · ".join(rest[:-1])
        seen.add(url)
        result.append(item)
    return result


def events():
    soup = BeautifulSoup(fetch(BASE + "agenda-serralves/"), "html.parser")
    result, seen = [], set()
    for a in soup.find_all("a", href=re.compile(r"atividades-serralves/")):
        url = _abs(a["href"])
        parts = [p for p in a.stripped_strings
                 if p.upper() not in ("PRÓXIMAS", "SABER MAIS", "COMPRAR")]
        # дата и время приходят одной строкой: '28 NOV 2026 | 11:00'
        day_idx = next((i for i, p in enumerate(parts) if parse_pt_day(p.split("|")[0])), None)
        if url in seen or day_idx is None or day_idx < 2:
            continue
        when = parts[day_idx].split("|")
        parts[day_idx] = when[0]
        time_ = when[1].strip() if len(when) > 1 and re.match(r"^\s*\d{1,2}:\d{2}\s*$", when[1]) else None
        seen.add(url)
        result.append({
            "title": full_title(parts[0].title() if parts[0].isupper() else parts[0], url),
            "subtitle": clip(" · ".join(parts[1:day_idx - 1]), 160),
            "place": parts[day_idx - 1],
            "date": parse_pt_day(parts[day_idx]).isoformat(),
            "time": time_,
            "type": "Serralves",
            "url": url, "source": "Serralves",
        })
    return result


def collect(cfg):
    return {"events": events(), "exhibitions": exhibitions()}
