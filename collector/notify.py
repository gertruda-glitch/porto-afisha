"""Уведомления в Telegram: еженедельный дайджест и срочные сообщения
про концерты артистов из главного списка.

Запускается после сборщика (берёт готовые данные из site/data.js).
Ключ бота и chat id — из секретов GitHub (переменные окружения
TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID). Память о том, что уже отправлено, —
data/notify_state.json.

Запуск вручную:
  python -m collector.notify            — как в обычный день
  FORCE_DIGEST=1 python -m collector.notify — отправить дайджест сейчас
  DRY_RUN=1 ...                         — только показать текст, ничего не отправлять
"""
import json
import os
import re
from datetime import date, timedelta
from html import escape
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "data" / "notify_state.json"
SITE_URL = "https://gertruda-glitch.github.io/porto-afisha/"
WD = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]
MON = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]


def fmt(iso):
    d = date.fromisoformat(iso)
    return f"{WD[d.weekday()]} {d.day} {MON[d.month - 1]}"


def a(url, text):
    return f'<a href="{escape(url)}">{escape(text)}</a>' if url else escape(text)


def line(e, with_reason=True):
    when = fmt(e["date"]) + (f", {e['time']}" if e.get("time") else "")
    where = e.get("place") or e.get("town") or ""
    s = f"• {when} — {a(e.get('url'), e['title'])}" + (f" · {escape(where)}" if where else "")
    if with_reason and e.get("reasons"):
        s += f"\n   <i>{escape(e['reasons'][0])}</i>"
    return s


def load_data():
    js = (ROOT / "site" / "data.js").read_text(encoding="utf-8")
    return json.loads(js.split("=", 1)[1].rstrip().rstrip(";"))


def key(e):
    return e["date"] + ":" + re.sub(r"\W+", "", e["title"].lower())[:60]


def urgent_messages(data, cfg, state):
    n = cfg.get("notify", {})
    today = date.today().isoformat()
    hits = [e for e in data["events"] if e["date"] >= today and key(e) not in state["sent"]
            and ((n.get("urgent_must_see", True) and e.get("must_see"))
                 or (n.get("urgent_favorites") and e.get("favorite")))]
    if not hits:
        return [], []
    hits.sort(key=lambda e: e["date"])
    parts = ["🔥 <b>Новый концерт из вашего списка!</b>" if len(hits) == 1 else "🔥 <b>Новые концерты из вашего списка</b>"]
    for e in hits:
        who = ", ".join(e.get("must_see") or e.get("favorite") or [])
        where = e.get("town") if e.get("area") == "away" else "Порту"
        parts.append(f"★ <b>{escape(who)}</b> — {escape(where or '')}\n" + line(e, with_reason=False))
    parts.append(a(SITE_URL, "Открыть афишу"))
    return ["\n\n".join(parts)], [key(e) for e in hits]


def digest(data, cfg):
    t = date.today()
    today, week_end = t.isoformat(), (t + timedelta(days=6)).isoformat()
    top_n = cfg.get("notify", {}).get("digest_top", 10)
    out = [f"🗓 <b>Афиша Порту: {fmt(today)} — {fmt(week_end)}</b>"]

    rain = [w for w in data.get("weather", []) if w.get("rainy")]
    dry = [w for w in data.get("weather", []) if not w.get("rainy") and w.get("rain_prob", 0) < 40]
    if data.get("weather"):
        out.append("☔ Дождь: " + (", ".join(fmt(w["date"]) for w in rain) if rain else "не обещают")
                   + ("\n🌤 Сухо: " + ", ".join(fmt(w["date"]) for w in dry) if dry else ""))

    must = [e for e in data["events"] if e.get("must_see") and e["date"] >= today]
    if must:
        out.append("★ <b>Ваши артисты</b>\n" + "\n".join(line(e, False) for e in sorted(must, key=lambda e: e["date"])))

    week = [e for e in data["events"] if e.get("area") == "home" and not e.get("trips_only")
            and today <= e["date"] <= week_end and e.get("score", 0) > 0]
    week.sort(key=lambda e: (-e["score"], e["date"]))
    if week:
        out.append("🎟 <b>Лучшее на неделе</b>\n" + "\n".join(line(e) for e in week[:top_n]))

    ex_new, ex_soon = [], []
    for x in data.get("exhibitions", []):
        if x.get("permanent") or x.get("area") == "away" or not x.get("start"):
            continue
        if x["start"] <= today <= x["end"]:
            if (t - date.fromisoformat(x["start"])).days <= 7:
                ex_new.append(x)
            if (date.fromisoformat(x["end"]) - t).days <= 10:
                ex_soon.append(x)
    if ex_new or ex_soon:
        s = ["🖼 <b>Выставки</b>"]
        s += [f"• новое: {a(x['url'], x['title'])} · {escape(x.get('place', ''))}" for x in ex_new]
        s += [f"• закрывается {fmt(x['end'])}: {a(x['url'], x['title'])}" for x in ex_soon]
        out.append("\n".join(s))

    tr = data.get("trips", {})
    trips = [e for e in data["events"] if e.get("area") == "away" and e.get("drive")
             and e["drive"] <= tr.get("max_drive_minutes", 135)
             and today <= e["date"] <= (t + timedelta(days=14)).isoformat()
             and (e.get("type") == "Фестивали" or e.get("trips_only") or e.get("must_see")
                  or e.get("score", 0) >= tr.get("min_score", 30))]
    if trips:
        out.append("🚗 <b>Поездки на 2 недели</b>\n" + "\n".join(
            f"• {fmt(e['date'])} — {a(e.get('url'), e['title'])} · {escape(e.get('town', ''))}, ≈{e['drive']} мин"
            for e in sorted(trips, key=lambda e: e["date"])))

    season = []
    for s in data.get("seasonal", []):
        for yy in (t.year - 1, t.year, t.year + 1):
            st = date.fromisoformat(f"{yy}-{s['start']}")
            en = date.fromisoformat(f"{yy}-{s['end']}")
            if en < st:
                en = date.fromisoformat(f"{yy + 1}-{s['end']}")
            if en >= t:
                n = (st - t).days
                if n <= data.get("season_remind_days", 21):
                    season.append(f"• {escape(s['name'])} — " + ("сейчас" if n <= 0 else f"через {n} дн.")
                                  + f"\n   <i>{escape(s['where'])}</i>")
                break
    if season:
        out.append("🌿 <b>Сезонное</b>\n" + "\n".join(season))

    fest = []
    for f in data.get("festivals", []):
        d = date(t.year, f["month"], f.get("day", 1))
        if d < t:
            d = date(t.year + 1, f["month"], f.get("day", 1))
        n = (d - t).days
        if 0 < n <= data.get("festival_remind_days", 75):
            fest.append(f"• {escape(f['name'])} — обычно через ~{n} дн., {escape(f['where'])} (даты уточнить)")
    if fest:
        out.append("🎪 <b>Скоро сезон фестивалей</b>\n" + "\n".join(fest))

    out.append(a(SITE_URL, "Вся афиша →"))
    return "\n\n".join(out)


def send(text):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    chunks, cur = [], ""
    for block in text.split("\n\n"):  # Telegram принимает до 4096 символов
        if len(cur) + len(block) > 3800:
            chunks.append(cur)
            cur = ""
        cur += ("\n\n" if cur else "") + block
    chunks.append(cur)
    for c in chunks:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=30, json={
            "chat_id": chat, "text": c, "parse_mode": "HTML", "disable_web_page_preview": True})
        if not r.ok:  # ключ в сообщение об ошибке не попадает
            raise RuntimeError(f"Telegram ответил {r.status_code}: {r.json().get('description', '')}")


def main():
    cfg = yaml.safe_load((ROOT / "config" / "interests.yaml").read_text(encoding="utf-8"))
    n = cfg.get("notify", {})
    dry = os.environ.get("DRY_RUN") == "1"
    if not n.get("enabled", True):
        print("Уведомления выключены в настройках.")
        return
    if not dry and not (os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID")):
        print("Секреты TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID не заданы — уведомления пропущены.")
        return
    data = load_data()
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"sent": {}, "last_digest": None}
    today = date.today()

    msgs, keys = urgent_messages(data, cfg, state)
    want_digest = os.environ.get("FORCE_DIGEST") == "1" or (
        today.isoweekday() == n.get("digest_weekday", 1) and state.get("last_digest") != today.isoformat())
    if want_digest:
        msgs.append(digest(data, cfg))

    for m in msgs:
        if dry:
            print("─" * 40 + "\n" + m)
        else:
            send(m)
    if dry:
        return
    for k in keys:
        state["sent"][k] = today.isoformat()
    if want_digest:
        state["last_digest"] = today.isoformat()
    # старые записи о прошедших событиях не храним
    state["sent"] = {k: v for k, v in state["sent"].items() if k[:10] >= (today - timedelta(days=30)).isoformat()}
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"Отправлено сообщений: {len(msgs)} (срочных событий: {len(keys)}, дайджест: {'да' if want_digest else 'нет'})")


if __name__ == "__main__":
    main()
