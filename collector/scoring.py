"""Оценка событий по интересам из config/interests.yaml.

Для каждого события считаем:
  score    — чем больше, тем выше в списке;
  reasons  — короткие причины «почему это для меня»;
  type     — тип для фильтра на странице;
  outdoor  — проходит ли под открытым небом;
  area     — 'home' (Порту/Матозиньюш/Гая), 'away' (другой город),
             'unknown' (пост из Telegram без города);
  excluded — причина, по которой событие спрятано (детское, стендап…);
  trips_only — событие пойдёт только в «Поездки» (например, метал-фестиваль);
  fado     — это фаду (для лимита «одно в месяц»).
"""
import re
import unicodedata


def norm(text):
    """Нижний регистр и без португальских диакритик (ç→c, ã→a).
    Кириллицу не трогаем, чтобы «й» не превратилась в «и»."""
    out = []
    for ch in unicodedata.normalize("NFD", (text or "").lower()):
        if unicodedata.combining(ch) and out and "a" <= out[-1] <= "z":
            continue
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out))


def has(hay, word, whole=False):
    """Есть ли слово в тексте. По умолчанию ищем начало слова:
    «выставк» найдёт «выставка». Короткие слова — только целиком."""
    w = re.escape(norm(word))
    tail = r"(?!\w)" if whole or len(word) <= 5 and " " not in word else ""
    return re.search(r"(?<!\w)" + w + tail, hay) is not None


def find_any(hay, words, whole=False):
    return next((w for w in words if has(hay, w, whole)), None)


def artists(entries):
    """Список артистов из настроек → [(имя, [варианты написания], пометка)]."""
    out = []
    for a in entries or []:
        if isinstance(a, dict):
            out.append((a["name"], a.get("match") or [a["name"]], a.get("note")))
        else:
            out.append((a, [a], None))
    return out


# ── Тип события ──
# 1) если источник сам говорит, что это (раздел/тег Agenda Porto, концертный зал, Songkick) — верим ему;
# 2) иначе ищем однозначные слова только в названии и подзаголовке;
# 3) не понятно — «Другое». Лучше честное «другое», чем неверная догадка.
SOURCE_TAGS = [  # (слово в разделе/теге источника, тип) — по порядку
    ("games", "Игры и квизы"), ("quiz", "Игры и квизы"), ("bingo", "Игры и квизы"),
    ("dj", "Вечеринки"), ("party", "Вечеринки"), ("clubbing night", "Вечеринки"),
    ("concert", "Музыка"), ("exhibition", "Выставки и искусство"), ("installation", "Выставки и искусство"),
    ("guided tour", "Экскурсии"), ("tour", "Экскурсии"), ("workshop", "Маркеты и воркшопы"),
    ("aula", "Маркеты и воркшопы"), ("fair", "Маркеты и воркшопы"), ("market", "Маркеты и воркшопы"),
    ("film", "Кино"), ("screening", "Кино"), ("talk", "Лекции"), ("lecture", "Лекции"),
    ("show", "Сцена"), ("theatre", "Сцена"), ("dance", "Сцена"), ("stage", "Сцена"),
    ("music and clubbing", "Музыка"), ("art & exhibitions", "Выставки и искусство"),
    ("families", "Другое"),
]
SECTIONS = ["music and clubbing", "art & exhibitions", "out and about", "sports and motion",
            "talks", "film", "stage", "families"]
TITLE_WORDS = [  # однозначные слова в названии/подзаголовке
    ("Игры и квизы", ["bingo", "quiz", "karaoke", "квиз"]),
    ("Фестивали", ["festival", "фестивал"]),
    ("Вечеринки", ["party", "festa", "вечеринк", "dj set", "club night"]),
    ("Кино", ["cinema", "кино", "film", "filme", "фильм", "retrospetiva", "screening", "sessão de cinema"]),
    ("Музыка", ["concert", "concerto", "концерт", "plays", "live", "recital", "orquestra", "orchestra",
                "quartet", "quarteto", "trio", "sexteto", "ensemble", "band", "tour 20", "album"]),
    ("Экскурсии", ["visita guiada", "guided tour", "экскурси", "percurso", "photowalk", "walking tour"]),
    ("Выставки и искусство", ["exposição", "exhibition", "выставк", "inauguração"]),
    ("Маркеты и воркшопы", ["workshop", "oficina", "masterclass", "мастер-класс", "воркшоп", "curso",
                            "feira de", "feira do", "feirinha", "mercadinho", "market", "маркет", "ярмарк", "барахолк"]),
    ("Сцена", ["teatro", "theatre", "peça", "спектакл", "dança", "ballet", "балет", "ópera", "опера",
               "stand-up", "comédia", "circo"]),
    ("Лекции", ["talk", "conversa", "лекци", "palestra", "debate", "conferência", "colóquio", "lançamento de livro"]),
]


def detect_type(e):
    src = e.get("source", "")
    tags = norm(str(e.get("type_hint") or ""))
    if tags:  # Agenda Porto: «Music and clubbing Free Concert», «Art & exhibitions Workshop»
        section = next((x for x in SECTIONS if tags.startswith(x)), "")
        right = tags[len(section):]          # сначала точный тег карточки (Concert, Workshop…)
        if section == "sports and motion":   # «Dance» здесь — это занятие, а не спектакль
            sub = norm(str(e.get("subtitle") or ""))
            return "Маркеты и воркшопы" if find_any(right + " " + sub, ["workshop", "aula", "aulas", "oficina"]) else "Другое"
        for text in (right, section):        # потом — раздел сайта
            for word, t in SOURCE_TAGS:
                if has(text, word):
                    return t
    head = norm(" ".join(str(e.get(k) or "") for k in ("title", "subtitle")))
    if "Casa da Música" in src or src == "Songkick":
        return "Фестивали" if find_any(head, ["festival", "fest"]) else "Музыка"
    if src == "Serralves" and "cinema" in norm(e.get("place", "")):
        return "Кино"
    for t, words in TITLE_WORDS:
        if find_any(head, words):
            return t
    return "Другое"


SOLD_OUT = ["sold out", "sold-out", "esgotado", "esgotada", "lotação esgotada", "распродан", "билетов нет"]

OUTDOOR = ["parque", "park", "jardim", "jardins", "garden", "ao ar livre", "outdoor",
           "open air", "open-air", "treetop", "praia", "beach", "ribeira", "avenida",
           "out and about", "ao fresco", "под открытым небом", "в парке", "на улице",
           "на набережной", "drones", "дрон"]


def _rule_hits(text, rule, src=""):
    """Подходит ли тема/исключение: words (+ also_words, если заданы) или источник."""
    if any(s in src for s in rule.get("sources", [])):
        return True
    if not find_any(text, rule.get("words") or []):
        return False
    return not rule.get("also_words") or bool(find_any(text, rule["also_words"]))


def score_event(e, cfg):
    W = cfg.get("weights", {})
    # место (название площадки) в оценке не участвует: «Mercado do Bolhão» — не маркет,
    # «Igreja de Cedofeita» — не религиозная музыка
    title_part = norm(" ".join(str(e.get(k) or "") for k in ("title", "subtitle", "type", "type_hint")))
    hay = norm(" ".join(str(e.get(k) or "") for k in ("title", "subtitle", "type", "description")))
    full = norm(hay + " " + str(e.get("type_hint") or ""))

    # ── sold out ──
    raw = " ".join(str(e.get(k) or "") for k in ("title", "place", "price", "type_hint", "subtitle"))
    if find_any(norm(raw), SOLD_OUT):
        e["sold_out"] = True
        e["place"] = re.sub(r"\s*(sold[ -]?out|esgotad[oa])\s*", " ", e.get("place") or "", flags=re.I).strip()
    src = e.get("source", "")
    score, reasons = 0, []

    def add(points, reason):
        nonlocal score
        score += points
        if reason and reason not in [r for _, r in reasons]:
            reasons.append((points, reason))

    def found(names):
        return any(has(hay, n, whole=True) for n in names)

    # ── артисты ──
    tier = {}  # имя → 'must' | 'fav'
    must_hits = []
    for name, names, note in artists(cfg.get("must_see")):
        tier[name] = "must"
        if found(names):
            must_hits.append(name)
            add(W.get("must_see", 100), f"★ {name} — из вашего списка" + (f" ({note})" if note else ""))
    if must_hits:
        e["must_see"] = must_hits
    fav_hits = []
    for name, names, note in artists(cfg.get("favorites")):
        tier.setdefault(name, "fav")
        if found(names):
            fav_hits.append(name)
            add(W.get("favorite", 60), f"{name} — из любимых" + (f" ({note})" if note else ""))
    if fav_hits:
        e["favorite"] = fav_hits
    for key, similar in (cfg.get("similar_artists") or {}).items():
        hit = next((s for s in similar if has(hay, s, whole=True)), None)
        if hit and key not in must_hits and key not in fav_hits:
            pts = W.get("similar_to_must_see", 50) if tier.get(key) == "must" else W.get("similar_to_favorite", 35)
            add(pts, f"{hit} — похоже на {key}")
    jazz = next((n for n in cfg.get("jazz_stars", []) if has(hay, n, whole=True)), None)
    if jazz:
        add(W.get("jazz_star", 40), f"яркий джаз: {jazz}")
    for name, pts in (cfg.get("boost_names") or {}).items():
        if has(hay, name, whole=True):
            add(pts, f"{name} — исключение из «без стендапа»")
    has_artist = bool(must_hits or fav_hits or jazz)

    e["excluded"] = None
    # ── фаду: только громкие имена ──
    fado = cfg.get("fado") or {}
    star = next((n for n in fado.get("stars", []) if has(hay, n, whole=True)), None)
    if star or find_any(hay, fado.get("words", []), whole=True):
        e["fado"] = True
        if star:
            add(W.get("fado_star", 25), f"яркий фаду: {star}")
        else:
            e["fado_minor"] = True

    # ── тип ──
    e["type"] = detect_type(e)

    # ── темы: засчитывается самая сильная; остальные дают лишь +5 (не больше +10),
    #    чтобы случайные метки не обгоняли главные жанры и артистов ──
    hits = []
    for t in cfg.get("topics", []):
        if t.get("types") and e["type"] not in t["types"]:
            continue
        if _rule_hits(hay, t, src):
            hits.append(t)
    hits.sort(key=lambda t: -t["weight"])
    for i, t in enumerate(hits):
        add(t["weight"] if i == 0 else (5 if i <= 2 else 0), t["reason"])
    if any("средневеков" in t["reason"] for t in hits):  # насколько аутентично — если понятно из описания
        if find_any(hay, ["recriação histórica", "recriacao historica", "recriadores", "reenactment", "reenactors",
                          "reconstituição", "living history", "acampamento", "реконструктор"]):
            e["medieval_note"] = "в описании — реконструкторы, похоже на аутентичное"
        elif find_any(hay, ["animação infantil", "animacao infantil", "para crianças", "espetáculos de rua"]):
            e["medieval_note"] = "в описании — шоу и детская программа"
    category = next((t["category"] for t in hits if t.get("category")), None)
    if category:
        e["type"] = category  # «Квир и лесби», «Вечеринки» — отдельные разделы фильтра

    # ── исключения ──
    # Слово в названии/типе — исключаем сразу. Слово только в длинном описании
    # («влияния фолка и джаза») — исключаем, лишь если больше ничего интересного нет.
    e["excluded"] = None
    head = norm(title_part + " " + str(e.get("type_hint") or ""))
    for rule in cfg.get("exclude", []):
        kids = "дет" in rule["reason"]
        if not rule.get("words") or not _rule_hits(full, rule):
            continue
        if find_any(full, rule.get("except_words") or []):
            continue
        if has_artist and not kids:
            continue  # любимый артист важнее жанрового исключения
        if not kids and not _rule_hits(head, rule) and score > 0:
            continue
        if find_any(full, rule.get("trips_only_words") or []):
            e["trips_only"] = rule["reason"]
            continue
        e["excluded"] = rule["reason"]
        break
    if e.get("fado_minor") and not e["excluded"]:
        e["excluded"] = "фаду (не из громких имён)"

    # ── стандартная классика ──
    sr = cfg.get("standard_repertoire") or {}
    if find_any(hay, sr.get("words") or []) and not find_any(hay, sr.get("unless_words") or []):
        add(sr.get("weight", -20), None)

    # ── улица и география ──
    e["outdoor"] = bool(find_any(title_part if not e.get("from_telegram") else hay, OUTDOOR))
    where = hay if e.get("from_telegram") else norm(e.get("place", ""))
    e["town"], e["drive"] = None, None
    towns = ((cfg.get("places") or {}).get("trips") or {}).get("towns") or {}
    for town, spec in towns.items():
        if find_any(where, [str(w) for w in spec[1:]]):
            e["town"], e["drive"] = town, spec[0]
            break
    away = e["town"] or find_any(where, cfg.get("other_places", []))
    home = cfg.get("home_area", [])
    city = norm(e.get("city") or "")
    if not away and city and not find_any(city, home):
        away = e.get("city")  # например, Барселона из Songkick
    if not away and "city" in e and not find_any(norm(e.get("place", "") + " " + (e.get("city") or "")), home):
        # агрегаторы (Songkick, Viral Agenda…) охватывают и пригороды: «Порту» — только если это сказано прямо
        away = (e.get("city") or e.get("place") or "другой город").split(",")[-1].strip()
    if away and not e["town"]:
        e["town"] = away.capitalize()
    e["area"] = "away" if away else "home"
    if e.get("from_telegram") and not away and not find_any(where, cfg.get("home_area", [])):
        e["area"] = "unknown"   # в посте не сказано, какой город

    e["score"] = score
    reasons.sort(key=lambda r: -r[0])
    e["reasons"] = [r for p, r in reasons if p >= 20][:3]  # мелкие довески (+5) не показываем
    return e


def limit_fado(events, per_month):
    """Не больше per_month фаду-событий в месяц: остаются самые высокие по очкам."""
    by_month = {}
    for e in sorted((e for e in events if e.get("fado") and not e["excluded"]), key=lambda e: -e["score"]):
        m = e["date"][:7]
        by_month[m] = by_month.get(m, 0) + 1
        if by_month[m] > per_month:
            e["excluded"] = "фаду: лимит событий в месяц"
