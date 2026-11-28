"""Одно и то же событие из разных источников показываем один раз.

1) В один день и с совпадающим названием (одно содержит другое:
   «Youn Sun Nah» и «Youn Sun Nah — Misty Fest») → одно событие.
2) Пост из Telegram про то же событие, что есть на сайте
   (в тексте поста встречаются слова из названия) → оставляем сайт.
Остаётся запись из самого надёжного источника, остальные идут в «также: …».
"""
import re

from collector.scoring import norm

# Чем меньше число, тем источник надёжнее (его запись и остаётся)
RANK = ["Вручную", "Serralves", "Casa da Música", "(через Agenda Porto)", "Agenda Porto",
        "Songkick", "Fienta", "Viral Agenda", "Eventbrite", "Meetup", "Telegram"]


def rank(source):
    return next((i for i, r in enumerate(RANK) if r in source), len(RANK))


def _key(title):
    return re.sub(r"\W+", "", norm(title))


def _words(title):
    return [w for w in re.findall(r"\w+", norm(title)) if len(w) >= 4]


# Слова, которые часто встречаются в разных названиях и ничего не говорят
STOP = {"natal", "porto", "especial", "festival", "concerto", "concert", "edicao", "sessao",
        "workshop", "oficina", "mercado", "christmas", "music", "musica", "live", "porto's"}


def _same(a, b):
    ka, kb = _key(a), _key(b)
    if not ka or not kb:
        return False
    short, long_ = sorted((ka, kb), key=len)
    if short == long_ or (len(short) >= 6 and short in long_):
        return True
    wa = {w for w in re.findall(r"\w{5,}", norm(a))} - STOP
    wb = {w for w in re.findall(r"\w{5,}", norm(b))} - STOP
    return len(wa & wb) >= 2  # ≥2 общих редких слова: «Spheres Collapser … O'Malley»


def _merge(keep, other):
    keep.setdefault("also", []).append({"source": other["source"], "url": other["url"]})
    keep["also"].extend(other.get("also", []))
    for k in ("price", "description"):  # дополняем недостающее
        if not keep.get(k) and other.get(k):
            keep[k] = other[k]


def dedup(events):
    result = []
    for e in sorted(events, key=lambda e: (rank(e["source"]), e.get("time") or "")):
        same_day = [r for r in result if r["date"] == e["date"]]
        twin = next((r for r in same_day if _same(r["title"], e["title"])), None)
        if not twin and e.get("from_telegram"):
            text = norm(e["title"] + " " + (e.get("description") or ""))
            for r in same_day:
                words = _words(r["title"])
                if words and sum(w in text for w in words) / len(words) >= 0.6:
                    twin = r
                    break
        if twin:
            _merge(twin, e)
        else:
            result.append(e)
    return result


def dedup_exhibitions(items):
    result = []
    for x in sorted(items, key=lambda x: rank(x["source"])):
        twin = next((r for r in result if _same(r["title"], x["title"])), None)
        if twin:
            twin.setdefault("also", []).append({"source": x["source"], "url": x["url"]})
        else:
            result.append(x)
    return result


def group_recurring(events):
    """Одно и то же событие в одном месте в разные дни (экскурсия по Treetop Walk,
    сеансы спектакля) → одна карточка: дата — ближайшая, остальные в списке «dates»."""
    groups = {}
    for e in sorted(events, key=lambda e: (e["date"], e.get("time") or "")):
        if e.get("from_telegram"):
            groups[id(e)] = e
            continue
        k = (_key(e["title"]), _key(e.get("place", "")))
        if k in groups:
            groups[k].setdefault("dates", []).append({"date": e["date"], "time": e.get("time"), "url": e.get("url")})
        else:
            groups[k] = e
    return list(groups.values())
