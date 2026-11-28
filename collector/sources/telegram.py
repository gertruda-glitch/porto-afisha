"""Публичные Telegram-каналы через веб-версию t.me/s/<канал>.

Посты — свободный текст, поэтому на этапе 1 мы показываем их как «свежие
посты» и только пытаемся найти в тексте дату вида «28 ноября».
"""
import re
from datetime import date

from bs4 import BeautifulSoup

from collector.common import clip, fetch
from collector.scoring import artists

RU_MONTHS = {"январ": 1, "феврал": 2, "март": 3, "апрел": 4, "ма": 5, "июн": 6,
             "июл": 7, "август": 8, "сентябр": 9, "октябр": 10, "ноябр": 11, "декабр": 12}
DATE_RE = re.compile(r"\b(\d{1,2})(?:\s*[-–]\s*\d{1,2})?\s+(январ\w*|феврал\w*|март\w*|апрел\w*|ма[яй]\w*|июн\w*|июл\w*|август\w*|сентябр\w*|октябр\w*|ноябр\w*|декабр\w*)", re.I)


def find_date(text, posted):
    """Ищем в тексте первую дату вида «28 ноября». Год берём из даты поста."""
    m = DATE_RE.search(text)
    if not m:
        return None
    word = m.group(2).lower()
    month = next(v for k, v in RU_MONTHS.items() if word.startswith(k))
    try:
        d = date(posted.year, month, int(m.group(1)))
    except ValueError:
        return None
    if d < posted and (posted - d).days > 60:  # «10 июня» в посте от ноября → следующий год
        d = date(posted.year + 1, month, int(m.group(1)))
    return d


def channel(name, keep_words=()):
    url = f"https://t.me/s/{name}"
    soup = BeautifulSoup(fetch(url), "html.parser")
    title = soup.find("meta", property="og:title")
    msgs = soup.select(".tgme_widget_message")
    if not msgs:
        raise RuntimeError(f"канал @{name}: веб-версия пустая (возможно, владелец закрыл предпросмотр)")
    posts = []
    for m in msgs:
        tx = m.select_one(".tgme_widget_message_text")
        tm = m.select_one("time[datetime]")
        if not tx or not tm:
            continue
        text = tx.get_text("\n", strip=True)
        posted = date.fromisoformat(tm["datetime"][:10])
        # старые посты не нужны — кроме тех, где упомянут артист из списка
        if (date.today() - posted).days > 30 and not any(w.lower() in text.lower() for w in keep_words):
            continue
        lines = [l for l in text.split("\n") if len(l.strip()) > 3]
        found = find_date(text, posted)
        posts.append({
            "title": clip(lines[0] if lines else text, 140),
            "text": clip(text, 600),
            "posted": posted.isoformat(),
            "date": found.isoformat() if found else None,
            "url": "https://t.me/" + m.get("data-post", name),
            "channel": title["content"] if title else name,
            "source": f"Telegram @{name}",
        })
    return posts


# Слова, по которым понятно, что пост — про событие, а не новость
EVENT_WORDS = re.compile(
    r"концерт|выступ|выставк|фестивал|лекци|спектакл|ярмарк|маркет|вечеринк|воркшоп|"
    r"мастер-класс|показ|кинопоказ|экскурси|стендап|шоу|откроется|открывается|пройд[её]т|"
    r"гастрол|тур\b|опера|балет|перформанс|презентац|сезон\s|цветени", re.I)


def to_event(post):
    """Пост превращается в событие, только если в нём есть будущая дата
    и слова вроде «концерт», «выставка», «фестиваль»."""
    if not post["date"] or post["date"] < post["posted"]:
        return None
    if not EVENT_WORDS.search(post["text"]):
        return None
    return {
        "title": post["title"], "date": post["date"], "time": None,
        "place": "", "description": post["text"], "url": post["url"],
        "source": post["source"], "from_telegram": True,
    }


def collect(cfg):
    posts, errors = [], []
    for name in cfg["sources"]["telegram"]["channels"]:
        try:
            posts.extend(channel(name, [v for _, names, _ in artists(cfg.get("must_see")) for v in names]))
        except Exception as e:  # один канал сломался — остальные продолжают
            errors.append(str(e))
    events = [e for e in map(to_event, posts) if e]
    return {"posts": posts, "events": events, "errors": errors}
