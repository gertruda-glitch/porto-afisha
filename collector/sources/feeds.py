"""Сайты-агрегаторы, которые встраивают в страницу машиночитаемые данные
о событиях (стандарт schema.org/Event): Songkick, Viral Agenda, Eventbrite, Meetup.

Один модуль на все такие сайты. Новый подобный сайт добавляется в
config/interests.yaml → sources → feeds, без программирования.
"""
import json
import re
from datetime import date

from bs4 import BeautifulSoup

from collector.common import fetch


def _walk(x):
    """Находим все объекты-события в любой вложенности."""
    if isinstance(x, list):
        for i in x:
            yield from _walk(i)
    elif isinstance(x, dict):
        t = x.get("@type", "")
        if isinstance(t, str) and t.endswith("Event"):
            yield x
        for k in ("@graph", "itemListElement", "item", "event", "events", "subEvent"):
            if k in x:
                yield from _walk(x[k])


def _first(x):
    return x[0] if isinstance(x, list) and x else (x if isinstance(x, dict) else {})


def parse(html, feed_name):
    soup = BeautifulSoup(html, "html.parser")
    result = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except ValueError:
            continue
        for e in _walk(data):
            start = str(e.get("startDate") or "")
            if not re.match(r"\d{4}-\d{2}-\d{2}", start):
                continue
            if start[:4] > str(date.today().year + 1):  # «2030-12-31» — заглушка вместо даты
                continue
            if "Online" in str(e.get("eventAttendanceMode", "")) or "Cancelled" in str(e.get("eventStatus", "")):
                continue
            loc = _first(e.get("location"))
            addr = _first(loc.get("address")) if loc else {}
            venue = (loc.get("name") or "").strip()
            city = (addr.get("addressLocality") or "").strip()
            name = re.sub(r"\s+", " ", e.get("name") or "").strip()
            if feed_name == "Songkick":
                name = re.sub(r"\s+@\s+[^@]+$", "", name)  # «Артист @ Площадка» → «Артист»
            performers = [p.get("name", "") for p in (e.get("performer") or []) if isinstance(p, dict)]
            genres = [g for p in (e.get("performer") or []) if isinstance(p, dict)
                      for g in (p.get("genre") or [])]
            desc = " ".join(filter(None, [
                ", ".join(performers), " ".join(genres).replace("_", " "),
                BeautifulSoup(e.get("description") or "", "html.parser").get_text(" ")[:400],
            ]))
            time_ = start[11:16] if len(start) >= 16 and start[11:16] != "00:00" else None
            result.append({
                "title": name, "date": start[:10], "time": time_,
                "place": venue + (f", {city}" if city and city.lower() not in venue.lower() else "") if venue else city,
                "description": desc, "url": (e.get("url") or "").split("?utm")[0], "city": city,
                "source": feed_name,
            })
    return result


def collect(cfg):
    events, errors = [], []
    for feed in cfg["sources"]["feeds"].get("list", []):
        if not feed.get("enabled", True):
            continue
        got = []
        try:
            for url in feed["urls"]:
                got.extend(parse(fetch(url, pause=2), feed["name"]))
            if not got:
                errors.append(f"{feed['name']}: страница открылась, но событий не нашлось")
        except Exception as e:  # один сайт сломался — остальные работают
            errors.append(f"{feed['name']}: {e}")
        # один и тот же сеанс может встретиться на двух страницах
        seen = set()
        for ev in got:
            k = (ev["url"], ev["date"])
            if k not in seen:
                seen.add(k)
                events.append(ev)
    return {"events": events, "errors": errors}
