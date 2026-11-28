"""Ручные события из config/manual_events.txt — по одному на строку:
    дата [время] | место | название | ссылка | описание
"""
import re
from datetime import date
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "config" / "manual_events.txt"


def collect(cfg):
    events, errors = [], []
    if not FILE.exists():
        return {"events": [], "errors": []}
    for n, line in enumerate(FILE.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        m = re.match(r"^(\d{4}-\d{2}-\d{2})(?:\s+(\d{1,2}:\d{2}))?$", parts[0])
        if not m or len(parts) < 3 or not parts[2]:
            errors.append(f"строка {n} не понята: «{line[:60]}» — нужно «дата | место | название»")
            continue
        try:
            date.fromisoformat(m.group(1))
        except ValueError:
            errors.append(f"строка {n}: такой даты нет ({m.group(1)})")
            continue
        events.append({
            "title": parts[2], "date": m.group(1), "time": m.group(2),
            "place": parts[1], "url": parts[3] if len(parts) > 3 else "",
            "description": parts[4] if len(parts) > 4 else "",
            "source": "Вручную",
        })
    return {"events": events, "errors": errors}
