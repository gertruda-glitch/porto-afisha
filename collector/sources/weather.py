"""Погода на 7 дней из Open-Meteo (бесплатно, без ключа)."""
import json

import requests

from collector.common import USER_AGENT

# Коды погоды Open-Meteo → короткое описание и значок
CODES = {
    0: ("ясно", "☀️"), 1: ("почти ясно", "🌤"), 2: ("переменная облачность", "⛅"),
    3: ("пасмурно", "☁️"), 45: ("туман", "🌫"), 48: ("туман", "🌫"),
    51: ("морось", "🌦"), 53: ("морось", "🌦"), 55: ("морось", "🌦"),
    61: ("дождь", "🌧"), 63: ("дождь", "🌧"), 65: ("сильный дождь", "🌧"),
    66: ("ледяной дождь", "🌧"), 67: ("ледяной дождь", "🌧"),
    71: ("снег", "🌨"), 73: ("снег", "🌨"), 75: ("снег", "🌨"),
    80: ("ливни", "🌦"), 81: ("ливни", "🌧"), 82: ("сильные ливни", "⛈"),
    95: ("гроза", "⛈"), 96: ("гроза с градом", "⛈"), 99: ("гроза с градом", "⛈"),
}


def collect(cfg):
    city = cfg["city"]
    r = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": city["latitude"], "longitude": city["longitude"],
            "timezone": city["timezone"], "forecast_days": 7,
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                     "precipitation_sum,precipitation_probability_max",
        },
        headers={"User-Agent": USER_AGENT}, timeout=30,
    )
    r.raise_for_status()
    d = r.json()["daily"]
    days = []
    for i, day in enumerate(d["time"]):
        code = d["weather_code"][i]
        label, icon = CODES.get(code, ("", "·"))
        prob = d["precipitation_probability_max"][i] or 0
        mm = d["precipitation_sum"][i] or 0
        days.append({
            "date": day, "tmax": round(d["temperature_2m_max"][i]),
            "tmin": round(d["temperature_2m_min"][i]),
            "rain_mm": round(mm, 1), "rain_prob": prob,
            # «дождливый день» — вероятность от 50% и хотя бы 1 мм
            "rainy": prob >= 50 and mm >= 1,
            "label": label, "icon": icon,
        })
    return days
