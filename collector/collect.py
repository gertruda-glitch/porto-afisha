"""Главный сборщик: обходит все включённые источники и сохраняет результат
в site/data.js (его читает страница).

Запуск:  python -m collector.collect
"""
import json
import traceback
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from collector import cafes
from collector.common import save_title_cache
from collector.dedup import dedup, dedup_exhibitions, group_recurring
from collector.scoring import artists, find_any, limit_fado, norm, score_event
from collector.sources import agenda_porto, casadamusica, feeds, fienta, manual, serralves, telegram, weather

ROOT = Path(__file__).resolve().parent.parent
SOURCES = {  # имя в настройках → модуль
    "weather": weather,
    "serralves": serralves,
    "casadamusica": casadamusica,
    "agenda_porto": agenda_porto,
    "feeds": feeds,
    "fienta": fienta,
    "manual": manual,
    "telegram": telegram,
}


def main():
    cfg = yaml.safe_load((ROOT / "config" / "interests.yaml").read_text(encoding="utf-8"))
    cfg["places"] = yaml.safe_load((ROOT / "config" / "places.yaml").read_text(encoding="utf-8"))
    tz = ZoneInfo(cfg["city"]["timezone"])
    data = {"generated": datetime.now(tz).isoformat(timespec="minutes"),
            "weather": [], "events": [], "exhibitions": [], "posts": [], "status": []}

    for name, module in SOURCES.items():
        if not cfg["sources"].get(name, {}).get("enabled", False):
            continue
        try:
            out = module.collect(cfg)
            if name == "weather":
                data["weather"] = out
                count = len(out)
            else:
                for key in ("events", "exhibitions", "posts"):
                    data[key].extend(out.get(key, []))
                count = sum(len(out.get(k, [])) for k in ("events", "exhibitions", "posts"))
            errors = out.get("errors", []) if isinstance(out, dict) else []
            data["status"].append({"source": name, "ok": not errors, "count": count,
                                   "message": "; ".join(errors)})
            print(f"✓ {name}: {count} записей" + (f"  (проблемы: {'; '.join(errors)})" if errors else ""))
        except Exception as e:
            traceback.print_exc()
            data["status"].append({"source": name, "ok": False, "count": 0, "message": str(e)})
            print(f"✗ {name}: не ответил — {e}")

    # Убираем дубли, оцениваем по интересам, прячем исключённое
    events = [score_event(e, cfg) for e in group_recurring(dedup(data["events"]))]
    limit_fado(events, (cfg.get("fado") or {}).get("max_per_month", 1))
    hidden = [e for e in events if e["excluded"]]
    data["events"] = [e for e in events if not e["excluded"]]
    data["hidden"] = {}
    for e in hidden:
        data["hidden"][e["excluded"]] = data["hidden"].get(e["excluded"], 0) + 1
    print("Скрыто:", data["hidden"] or "ничего")
    data["exhibitions"] = dedup_exhibitions(data["exhibitions"])
    for x in data["exhibitions"]:
        town_words = [str(w) for spec in cfg["places"]["trips"]["towns"].values() for w in spec[1:]]
        x["area"] = "away" if find_any(norm(x.get("place", "") + " " + x["title"]),
                                       cfg.get("other_places", []) + town_words) else "home"
    for p in data["posts"]:
        must = [n for n, names, _ in artists(cfg.get("must_see")) if any(v.lower() in p["text"].lower() for v in names)]
        if must:
            p["must_see"] = must
    data["week_limit"] = cfg.get("week_limit", 15)

    # Поездки, фестивали по году, природа — страница сама решает, что показать сегодня
    places = cfg["places"]
    data["trips"] = {k: places["trips"][k] for k in ("max_drive_minutes", "min_score", "days_ahead")}
    data["festivals"] = places.get("festivals", [])
    data["festival_remind_days"] = places.get("festival_remind_days", 75)
    data["seasonal"] = places.get("seasonal", [])
    data["season_remind_days"] = places.get("season_remind_days", 21)
    data["routes"] = places.get("routes", [])

    # Кафе: OpenStreetMap раз в неделю + ручной список
    try:
        data["cafes"], err, data["cafes_checked"] = cafes.collect(cfg)
        data["status"].append({"source": "cafes", "ok": not err, "count": len(data["cafes"]), "message": err})
        print(f"{'✓' if not err else '⚠'} cafes: {len(data['cafes'])} мест" + (f" ({err})" if err else ""))
    except Exception as e:
        traceback.print_exc()
        data["cafes"] = []
        data["status"].append({"source": "cafes", "ok": False, "count": 0, "message": str(e)})

    # Посты про начало продаж билетов → в «Анонсы»
    ticket_words = ["билет", "продаж", "on sale", "bilhetes", "pré-venda", "presale", "sold out", "sold-out"]
    for p in data["posts"]:
        if find_any(norm(p["text"]), ticket_words):
            p["tickets"] = True

    save_title_cache()
    js = "window.AFISHA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n"
    (ROOT / "site" / "data.js").write_text(js, encoding="utf-8")
    print(f"Готово: site/data.js ({len(data['events'])} событий, "
          f"{len(data['exhibitions'])} выставок, {len(data['posts'])} постов)")


if __name__ == "__main__":
    main()
