"""agenda-porto.pt — официальная городская афиша Порту.

Сейчас читаем только страницы выбранных площадок (например, Bar of Soap).
Для каждого события открываем его страницу, чтобы узнать точное время.
"""
import re
from datetime import date

from bs4 import BeautifulSoup

from collector.common import clip, fetch, full_title

BASE = "https://www.agenda-porto.pt"
EN_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def _named(el, name):
    """Все тексты внутри блоков с data-bl-name=name."""
    return [" ".join(x.get_text(" ").split()) for x in el.find_all(attrs={"data-bl-name": name})]


def _event_details(url):
    soup = BeautifulSoup(fetch(BASE + url), "html.parser")
    start = soup.find(attrs={"data-bl-name": "startDate"})
    texts = [" ".join(x.get_text(" ").split()) for x in soup.find_all(attrs={"data-bl-name": "Text"})]
    time_ = next((t for t in texts if re.fullmatch(r"\d{1,2}:\d{2}", t)), None)
    price = next((t for t in texts if "€" in t or t.lower() in ("free", "grátis", "gratuito")), None)
    tags = _named(soup, "Tag2")
    return (start.get_text(strip=True)[:10] if start else None), time_, price, tags


def _card_date(block, year_text=None):
    """Блок «Start Date» / «End Date»: '28' + 'Nov' (+ год отдельно)."""
    if not block:
        return None
    parts = [t for t in _named(block, "Text") if t]
    if len(parts) < 2 or not parts[0].isdigit():
        return None
    m = EN_MONTHS.get(parts[1].lower()[:3])
    if not m:
        return None
    today = date.today()
    y = int(year_text) if year_text and year_text.isdigit() else \
        today.year + (1 if m < today.month - 1 else 0)  # «Jan» в декабре — следующий год
    return date(y, m, int(parts[0]))


def _block_text(card, name):
    el = card.find(attrs={"data-bl-name": name})
    return " ".join(el.get_text(" ").split()) if el else ""


def parse_cards(soup, details):
    """Карточки событий на любой странице agenda-porto.pt.
    details=True — открыть страницу каждого события ради точного времени и цены
    (только для отдельных площадок: событий там мало).
    Возвращает (события, выставки): долгие события раздела «Art» — это выставки."""
    events, exhibitions, seen = [], [], set()
    today = date.today()
    for card in soup.find_all(attrs={"data-bl-name": re.compile("Card Event")}):
        link = card.find("a", attrs={"data-bl-name": "Link evento"})
        title = _block_text(card, "Title")
        if not link or not title or link["href"] in seen:
            continue
        seen.add(link["href"])
        year = _block_text(card, "Year")
        start = _card_date(card.find(attrs={"data-bl-name": "Start Date"}), year)
        end = _card_date(card.find(attrs={"data-bl-name": "End Date"}), year) or start
        if not start:
            continue
        if start > end:  # год в карточке относится к концу периода
            start = start.replace(year=start.year - 1)
        section = _block_text(card, "Left")
        right = _block_text(card, "Right")
        item = {"title": full_title(title, BASE + link["href"]), "place": _block_text(card, "Local"),
                "subtitle": clip(_block_text(card, "Subtitle"), 160), "url": BASE + link["href"],
                "source": "Agenda Porto"}
        if (end - start).days > 7:
            if "art" in section.lower() and end >= today and \
                    any(w in right.lower() for w in ("exhibition", "exposição", "installation", "instalação")):
                exhibitions.append(dict(item, start=start.isoformat(), end=end.isoformat(), permanent=False))
            continue  # долгие «события» (курсы, циклы) в недельный список не берём
        if end < today:
            continue
        time_, price, tags = None, None, []
        if details:
            d, time_, price, tags = _event_details(link["href"])
        price = price or next((w for w in right.split() if "€" in w), None) or ("бесплатно" if "Free" in right else None)
        events.append(dict(item, date=max(start, today).isoformat(), time=time_, price=price,
                           type_hint=" ".join([section, right] + tags)))
    return events, exhibitions


def collect(cfg):
    conf = cfg["sources"]["agenda_porto"]
    events, exhibitions, errors = [], [], []
    if conf.get("whole_city"):
        try:
            # главная показывает только 2–3 дня, а страница поиска — около двух недель
            ev, ex = parse_cards(BeautifulSoup(fetch(BASE + "/en/pesquisa/"), "html.parser"), details=False)
            events.extend(ev)
            exhibitions.extend(ex)
        except Exception as e:
            errors.append(f"вся афиша: {e}")
    for slug in conf.get("venues", []):
        try:
            soup = BeautifulSoup(fetch(f"{BASE}/en/local/{slug}/"), "html.parser")
            for e in parse_cards(soup, details=True)[0]:
                e["source"] = f"{e['place']} (через Agenda Porto)"
                events.append(e)
        except Exception as e:
            errors.append(f"площадка {slug}: {e}")
    return {"events": events, "exhibitions": exhibitions, "errors": errors}
