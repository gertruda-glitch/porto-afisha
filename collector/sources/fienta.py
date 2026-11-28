"""Fienta — продажа билетов; у неё открытое API без ключа:
https://fienta.com/api/v1/public/events (там же, например, Nope Bar).

Берём все события Португалии: какие из них в Порту, а какие — поездки,
дальше решает общая оценка (по адресу).
"""
import re
from datetime import date

from bs4 import BeautifulSoup

from collector.common import clip, get

API = "https://fienta.com/api/v1/public/events"
# категории Fienta → подсказка типа для общей оценки
CATEGORY_HINT = {"music": "concert", "theatre": "show", "dance": "dance", "tour": "tour",
                 "conference": "talk", "family": "families", "food": "fair"}


def collect(cfg):
    conf = cfg["sources"]["fienta"]
    events, page = [], 1
    while page <= conf.get("max_pages", 5):
        r = get(API, params={"country": conf.get("country", "PT"), "per_page": 100, "page": page})
        r.raise_for_status()
        batch = r.json().get("events", [])
        for e in batch:
            if e.get("attendance_mode") == "online" or e.get("event_status") == "cancelled":
                continue
            start, end = e["starts_at_local"][:10], (e.get("ends_at_local") or e["starts_at_local"])[:10]
            today = date.today().isoformat()
            if end < today:
                continue
            addr = e.get("address") or ""
            # «R. de Passos Manuel 71, 4000-226 Porto, Porto» → «Porto»
            city = re.sub(r"^\d{4}-\d{3}\s*", "", addr.split(",")[-1].strip()) if addr else ""
            cats = e.get("categories") or []
            sold = e.get("sale_status") == "soldOut"
            events.append({
                "title": e["title"].strip(),
                "date": max(start, today),
                "time": e["starts_at_local"][11:16] if start >= today else None,
                "place": e.get("venue") or "",
                "city": city,
                "description": clip(BeautifulSoup(e.get("description") or "", "html.parser").get_text(" "), 400),
                "type_hint": " ".join(CATEGORY_HINT.get(c, "") for c in cats).strip(),
                "price": "sold out" if sold else (e.get("price_from_string") or None),
                "url": e.get("url") or "",
                "source": "Fienta",
            })
        if len(batch) < 100:
            break
        page += 1
    return {"events": events}
