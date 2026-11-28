"""Веганские и безглютеновые места в Порту, Матозиньюше и Гае.

Источник — OpenStreetMap (Overpass API, бесплатно) + ваш ручной список
config/cafes_manual.txt. Раз в неделю список из OSM запрашивается заново
и сравнивается с прошлым (память — data/cafes_state.json):
  «новое»              — появилось в OSM за последние 30 дней;
  «возможно, закрылось» — пропало из OSM или помечено там как пустующее.
"""
import json
import time
from datetime import date, timedelta
from pathlib import Path

from collector.common import get

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "data" / "cafes_state.json"
MANUAL = ROOT / "config" / "cafes_manual.txt"
OVERPASS = "https://overpass-api.de/api/interpreter"
CITIES = {"Порту": "Porto", "Матозиньюш": "Matosinhos", "Гая": "Vila Nova de Gaia"}
KINDS = {"restaurant": "ресторан", "cafe": "кафе", "fast_food": "фастфуд", "bakery": "пекарня",
         "ice_cream": "мороженое", "pastry": "кондитерская", "bar": "бар", "deli": "магазин", "supermarket": "магазин"}
REFRESH_DAYS = 7      # как часто спрашивать OSM заново
NEW_DAYS = 30         # сколько дней держать метку «новое»
FORGET_DAYS = 60      # через сколько дней убрать «возможно, закрылось» совсем


def _query(osm_city):
    q = f"""[out:json][timeout:90];
area["name"="{osm_city}"]["admin_level"="7"]->.a;
(
  nwr(area.a)["diet:vegan"~"^(yes|only|limited)$"];
  nwr(area.a)["diet:gluten_free"~"^(yes|only|limited)$"];
);
out center tags;"""
    r = get(OVERPASS, params={"data": q}, timeout=120)
    r.raise_for_status()
    return r.json()["elements"]


def _from_osm(el, city):
    t = el.get("tags", {})
    kind = t.get("amenity") or t.get("shop") or ""
    lat = el.get("lat") or el.get("center", {}).get("lat")
    lon = el.get("lon") or el.get("center", {}).get("lon")
    vacant = kind == "vacant" or any(k.startswith(("disused:", "was:", "abandoned:")) for k in t)
    return {
        "id": f"{el['type']}/{el['id']}",
        "name": t.get("name") or "(без названия)",
        "kind": KINDS.get(kind, kind or "заведение"),
        "city": city,
        "vegan": t.get("diet:vegan"), "gluten_free": t.get("diet:gluten_free"),
        "website": t.get("website") or t.get("contact:website") or "",
        "hours": t.get("opening_hours", ""),
        "checked": t.get("check_date") or t.get("survey:date") or "",
        "lat": lat, "lon": lon, "vacant": vacant,
    }


def _load_state():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"baseline": None, "last_query": None, "places": {}}


def _manual():
    """Строки: Название | город | веган / без глютена / оба | ссылка | заметка"""
    out = []
    if not MANUAL.exists():
        return out
    for line in MANUAL.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        p = [x.strip() for x in line.split("|")] + [""] * 5
        diet = p[2].lower()
        out.append({
            "id": "manual/" + p[0].lower(), "name": p[0], "city": p[1] or "Порту", "kind": "из вашего списка",
            "vegan": "yes" if ("веган" in diet or "оба" in diet) else None,
            "gluten_free": "yes" if ("глютен" in diet or "оба" in diet) else None,
            "website": p[3], "note": p[4], "manual": True,
            "closed_manual": "закрыл" in p[4].lower(),
        })
    return out


def collect(cfg):
    """Возвращает (список мест для страницы, текст ошибки или '')."""
    state, today, error = _load_state(), date.today(), ""
    last = date.fromisoformat(state["last_query"]) if state["last_query"] else None
    if not last or (today - last).days >= REFRESH_DAYS:
        try:
            seen = {}
            for city, osm_city in CITIES.items():
                for el in _query(osm_city):
                    p = _from_osm(el, city)
                    seen[p["id"]] = p
                time.sleep(5)  # бережём бесплатный сервер
            for pid, p in seen.items():
                old = state["places"].get(pid, {})
                p["first_seen"] = old.get("first_seen") or today.isoformat()
                p["last_seen"] = today.isoformat()
                state["places"][pid] = p
            state["last_query"] = today.isoformat()
            state["baseline"] = state["baseline"] or today.isoformat()
            # пропавшие из OSM держим ещё FORGET_DAYS дней с пометкой
            state["places"] = {k: v for k, v in state["places"].items()
                               if (today - date.fromisoformat(v["last_seen"])).days <= FORGET_DAYS}
            STATE.parent.mkdir(exist_ok=True)
            STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        except Exception as e:
            error = f"OpenStreetMap не ответил ({e}); показан список от {state['last_query'] or '—'}"

    places = []
    for p in state["places"].values():
        p = dict(p)
        p["new"] = bool(state["baseline"] and p["first_seen"] > state["baseline"]
                        and (today - date.fromisoformat(p["first_seen"])).days <= NEW_DAYS)
        p["maybe_closed"] = p.get("vacant") or p["last_seen"] != state["last_query"]
        places.append(p)
    names = {p["name"].lower(): p for p in places}
    for m in _manual():
        if m["name"].lower() in names:          # есть и в OSM — просто отмечаем
            twin = names[m["name"].lower()]
            twin["manual"], twin["note"] = True, m["note"]
            twin["maybe_closed"] = twin["maybe_closed"] or m["closed_manual"]
        else:
            m["maybe_closed"] = m["closed_manual"]
            places.append(m)
    places.sort(key=lambda p: (p.get("maybe_closed", False), p.get("vegan") != "only", p["city"], p["name"].lower()))
    return places, error, state["last_query"]
