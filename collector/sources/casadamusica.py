"""Casa da Música: афиша концертов (страницы agenda/, agenda/page/2/ …)."""
from bs4 import BeautifulSoup

from collector.common import fetch

BASE = "https://www.casadamusica.com/en/agenda/"


def collect(cfg):
    max_pages = cfg["sources"]["casadamusica"].get("max_pages", 6)
    result, seen = [], set()
    for page in range(1, max_pages + 1):
        url = BASE if page == 1 else f"{BASE}page/{page}/"
        soup = BeautifulSoup(fetch(url), "html.parser")
        cards = soup.select('[itemtype="https://schema.org/Event"]')
        if not cards:
            break
        for c in cards:
            name = c.select_one('[itemprop="name"]')
            t = c.select_one("time[datetime]")
            if not name or not t:
                continue
            link = name.get("href", "").split("?")[0]
            dt = t["datetime"]  # '2026-11-28 15:00:00'
            key = (link, dt)
            if key in seen:
                continue
            seen.add(key)
            hall = t.find_parent("div").find_next_sibling("div")
            cat = name.find_parent("h2").find_next_sibling("div")
            if cat and (cat.get("itemprop") == "description" or len(cat.get_text(strip=True)) > 80):
                cat = None  # у карточки нет строки с типом — это уже описание
            desc = c.select_one('[itemprop="description"]')
            result.append({
                "title": name.get_text(strip=True),
                "date": dt[:10], "time": dt[11:16],
                "place": "Casa da Música" + (f" · {hall.get_text(' ', strip=True).title()}" if hall and hall.get_text(strip=True) else ""),
                "type": cat.get_text(" ", strip=True).title() if cat else "Концерт",
                "description": desc.get_text(" ", strip=True)[:300] if desc else "",
                "url": link, "source": "Casa da Música",
            })
    return {"events": result}
