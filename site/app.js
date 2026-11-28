// Рисует страницу из данных сборщика (site/data.js → window.AFISHA).
// Логика отбора та же, что раньше; здесь только показ.
(function () {
  const D = window.AFISHA;
  if (!D) {
    document.querySelector("main").innerHTML = '<p class="note">Нет данных. Запустите «Обновить афишу.command».</p>';
    return;
  }

  // ── помощники ──
  const WD = ["вс", "пн", "вт", "ср", "чт", "пт", "сб"];
  const MON = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];
  const MONTHS_FULL = ["январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре", "декабре"];
  const toDate = (s) => new Date(s + "T12:00:00");
  const fmt = (s) => { const d = toDate(s); return `${WD[d.getDay()]} ${d.getDate()} ${MON[d.getMonth()]}`; };
  const short = (s) => { const d = toDate(s); return `${d.getDate()} ${MON[d.getMonth()]}`; };
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pad = (n) => String(n).padStart(2, "0");
  const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const today = new Date(); today.setHours(12, 0, 0, 0);
  const plus = (n) => iso(new Date(today.getTime() + n * 864e5));
  const todayIso = iso(today), weekEnd = plus(6), monthEnd = plus(35);
  const daysBetween = (a, b) => Math.round((toDate(b) - toDate(a)) / 864e5);
  const daysTo = (d) => Math.round((d - today) / 864e5);
  const isWeekend = (s) => [0, 6].includes(toDate(s).getDay());
  const byTime = (a, b) => (a.date + (a.time || "")).localeCompare(b.date + (b.time || ""));
  const link = (url, text) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(text)}</a>` : esc(text);
  const $ = (id) => document.getElementById(id);
  const drive = (m) => m >= 60 ? `≈${Math.floor(m / 60)} ч${m % 60 ? " " + (m % 60) + " мин" : ""}` : `≈${m} мин`;

  // короткая надстрочная метка категории
  const CAT = {
    "Музыка": ["музыка", ""], "Вечеринки": ["вечеринка", "c-party"], "Квир и лесби": ["квир", "c-queer"],
    "Фестивали": ["фестиваль", "c-fest"], "Выставки и искусство": ["искусство", ""], "Экскурсии": ["экскурсия", ""],
    "Кино": ["кино", ""], "Сцена": ["сцена", ""], "Лекции": ["лекция", ""], "Маркеты и воркшопы": ["воркшоп", ""],
    "Игры и квизы": ["игры", ""],
  };
  const cat = (t) => CAT[t] ? `<sup class="cat ${CAT[t][1]}">${CAT[t][0]}</sup>` : "";

  // «ещё: сб 19 дек» — для регулярных событий
  const moreDates = (e) => {
    const rest = (e.dates || []).filter((d) => d.date >= todayIso && d.date !== e.date);
    if (!rest.length) return "";
    const list = rest.slice(0, 5).map((d) => fmt(d.date) + (d.time ? " " + d.time : "")).join(", ");
    return `ещё: ${list}${rest.length > 5 ? " и ещё " + (rest.length - 5) : ""}`;
  };

  const rainy = {};
  (D.weather || []).forEach((w) => { rainy[w.date] = w.rainy; });

  function tags(e, noStar) {
    const t = [];
    if (e.must_see && !noStar) t.push(`<span class="tag star">★ ${esc(e.must_see.join(", "))}</span>`);
    if (e.sold_out) t.push('<span class="tag sold">sold out</span>');
    if (e.outdoor && rainy[e.date]) t.push('<span class="tag rain">на улице · дождь</span>');
    return t.join("");
  }

  // одна строка события: слева дата, по центру название с меткой и местом, справа — приглушённая причина
  function row(e, opt = {}) {
    const place = [opt.place ?? e.place, e.price, moreDates(e)].filter(Boolean).map(esc).join(" · ");
    const why = opt.why ?? (e.reasons || []).join("; ");
    return `<li class="${e.sold_out ? "sold" : ""}">
      <div class="when">${fmt(e.date)}${e.time ? `<br><b>${esc(e.time)}</b>` : ""}</div>
      <div class="main">
        <div class="title">${link(e.url, e.title)}${cat(e.type)}${tags(e, opt.noStar)}</div>
        ${place ? `<div class="place">${place}</div>` : ""}
      </div>
      <div class="why">${esc(why)}</div>
      ${opt.extra || ""}
    </li>`;
  }

  // ── шапка ──
  $("updated").textContent = "обновлено " + new Date(D.generated).toLocaleString("ru-RU", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
  $("weather").innerHTML = (D.weather || []).map((w) => {
    const d = toDate(w.date);
    return `<div class="d ${w.rainy ? "rainy" : ""}" title="${esc(w.label)} · вероятность дождя ${w.rain_prob}%">
      <div class="dn">${WD[d.getDay()]} ${d.getDate()}</div>
      <div class="t">${w.tmax}°<span class="r"> ${w.tmin}°</span></div>
      <div class="r">${w.rain_mm > 0 ? (w.rainy ? "☂ " : "") + String(w.rain_mm).replace(".", ",") + " мм" : "сухо"}</div>
    </div>`;
  }).join("");

  // ── ★ Ваши артисты: крестик «увидела» ──
  // Скрытое возвращается один раз: новая дата / лайн-ап / новость о билетах, или когда до события ≤ 14 дней.
  const LS = "afisha_seen_v1";
  const loadSeen = () => { try { return JSON.parse(localStorage.getItem(LS)) || {}; } catch (_) { return {}; } };
  const saveSeen = (o) => { try { localStorage.setItem(LS, JSON.stringify(o)); } catch (_) { /* браузер не даёт хранить — просто не запоминаем */ } };
  const hash = (s) => { let h = 0; for (const c of String(s || "")) h = (h * 31 + c.charCodeAt(0)) | 0; return h; };
  const keyOf = (e) => (e.must_see || []).join(",") + "|" + e.title.toLowerCase().replace(/\W+/g, "");
  const sigOf = (e) => [e.date, (e.dates || []).map((d) => d.date).join(","),
    e.type === "Фестивали" ? hash(e.description) : ""].join("|");

  function mustState(e, seen) {
    const s = seen[keyOf(e)];
    if (!s) return { show: true };
    const [oldDate, oldDates, oldLineup] = (s.sig || "").split("|");
    const [newDate, newDates, newLineup] = sigOf(e).split("|");
    if (oldDate !== newDate) return { show: true, why: "новость: новая дата" };
    if (oldDates !== newDates) return { show: true, why: "новость: добавились даты" };
    if (oldLineup !== newLineup) return { show: true, why: "новость: обновился лайн-ап" };
    const names = (e.must_see || []).map((n) => n.toLowerCase());
    const ticket = (D.posts || []).find((p) => p.tickets && p.posted > s.at && names.some((n) => p.text.toLowerCase().includes(n)));
    if (ticket) return { show: true, why: "новость о билетах: " + ticket.title };
    const left = daysBetween(todayIso, e.date);
    if (left <= 14 && !s.near) return { show: true, why: `до события ${left} дн.` };
    return { show: false };
  }

  function renderMust() {
    const seen = loadSeen();
    const all = D.events.filter((e) => e.must_see && e.date >= todayIso).sort(byTime);
    const visible = all.map((e) => ({ e, st: mustState(e, seen) })).filter((x) => x.st.show);
    const hidden = all.length - visible.length;
    $("must-section").hidden = !all.length;
    $("must").innerHTML = visible.map(({ e, st }) => row(e, {
      place: e.area === "away" ? [e.town, e.place].filter(Boolean).join(" · ") : e.place,
      why: st.why || (e.reasons || [])[0] || "", noStar: true,
      extra: `<button class="x" data-k="${esc(keyOf(e))}" title="Увидела — скрыть до новостей" aria-label="Скрыть">×</button>`,
    })).join("") || '<li class="empty">Всё просмотрено. Вернётся, если появятся новости или до события останется 14 дней.</li>';
    const r = $("must-restore");
    r.hidden = !hidden;
    r.textContent = `скрыто ${hidden} — показать снова`;
  }
  $("must").addEventListener("click", (ev) => {
    const b = ev.target.closest(".x"); if (!b) return;
    const e = D.events.find((x) => x.must_see && keyOf(x) === b.dataset.k);
    const seen = loadSeen();
    seen[b.dataset.k] = { at: todayIso, sig: sigOf(e), near: daysBetween(todayIso, e.date) <= 14 };
    saveSeen(seen); renderMust();
  });
  $("must-restore").addEventListener("click", () => {
    const seen = loadSeen();
    D.events.filter((e) => e.must_see).forEach((e) => delete seen[keyOf(e)]);
    saveSeen(seen); renderMust();
  });
  renderMust();

  // ── 01 Неделя ──
  const local = D.events.filter((e) => e.area === "home" && !e.trips_only && e.date >= todayIso && e.date <= monthEnd);
  const types = [...new Set(local.map((e) => e.type))].sort();
  const state = { type: "все", day: "все", showAll: false };
  function chips(id, options, key, onChange) {
    const el = $(id);
    el.innerHTML = options.map((o) => `<button data-v="${esc(o)}">${esc(o)}</button>`).join("");
    el.addEventListener("click", (ev) => {
      const b = ev.target.closest("button"); if (!b) return;
      state[key] = b.dataset.v; state.showAll = false; onChange();
    });
  }
  const pass = (e) => (state.type === "все" || e.type === state.type) &&
    (state.day === "все" || (state.day === "выходные") === isWeekend(e.date));
  $("week-range").textContent = `${short(todayIso)} — ${short(weekEnd)}`;

  function feat(e) {
    return `<article class="feat ${e.sold_out ? "sold" : ""}">
      <div class="when">${fmt(e.date)}${e.time ? " · " + esc(e.time) : ""}</div>
      <div class="title">${link(e.url, e.title)}${cat(e.type)}${tags(e)}</div>
      <div class="place">${esc([e.place, e.price, moreDates(e)].filter(Boolean).join(" · "))}</div>
      <div class="why">${esc((e.reasons || []).join("; "))}</div>
    </article>`;
  }

  function renderWeekMonth() {
    for (const [id, key] of [["type-filter", "type"], ["day-filter", "day"]])
      document.querySelectorAll(`#${id} button`).forEach((b) => b.classList.toggle("on", b.dataset.v === state[key]));

    const week = local.filter((e) => e.date <= weekEnd && pass(e))
      .sort((a, b) => (!!a.sold_out - !!b.sold_out) || (b.score - a.score) || byTime(a, b));
    // главное — карточками: 6 самых подходящих (две ровные строки по три)
    const top = week.filter((e) => !e.sold_out && e.score > 0).slice(0, 6);
    const rest = week.filter((e) => !top.includes(e));
    const limit = Math.max((D.week_limit || 15) - top.length, 0);
    $("featured").innerHTML = top.map(feat).join("");
    $("featured").hidden = !top.length;
    $("week-rows").innerHTML = (state.showAll ? rest : rest.slice(0, limit)).map((e) => row(e)).join("") ||
      (top.length ? "" : '<li class="empty">На этой неделе под эти фильтры ничего нет.</li>');
    const more = $("week-more");
    more.hidden = rest.length <= limit;
    more.textContent = state.showAll ? "свернуть" : `показать ещё ${rest.length - limit} →`;

    // 03 Месяц: после этой недели, по неделям, только подходящее
    const month = local.filter((e) => e.date > weekEnd && e.score > 0 && pass(e)).sort(byTime);
    const groups = {};
    for (const e of month) {
      const d = toDate(e.date); const mon = new Date(d); mon.setDate(d.getDate() - ((d.getDay() + 6) % 7));
      (groups[iso(mon)] = groups[iso(mon)] || []).push(e);
    }
    $("month-body").innerHTML = Object.keys(groups).sort().map((m) =>
      `<h3 class="wk">${short(m)} — ${short(iso(new Date(toDate(m).getTime() + 6 * 864e5)))}</h3>
       <ul class="rows compact">${groups[m].map((e) => row(e)).join("")}</ul>`
    ).join("") || '<p class="note">Пока ничего подходящего.</p>';
  }
  chips("type-filter", ["все", ...types], "type", renderWeekMonth);
  chips("day-filter", ["все", "будни", "выходные"], "day", renderWeekMonth);
  $("week-more").addEventListener("click", () => { state.showAll = !state.showAll; renderWeekMonth(); });
  renderWeekMonth();

  // ── 02 Выставки сейчас ──
  const ex = (D.exhibitions || [])
    .filter((x) => x.permanent || (x.start && x.end && x.start <= todayIso && x.end >= todayIso))
    .sort((a, b) => (a.area < b.area) - (a.area > b.area) || (a.permanent - b.permanent) || (a.end || "").localeCompare(b.end || ""));
  const exRow = (x) => {
    const t = [];
    if (!x.permanent && daysBetween(x.start, todayIso) <= 7) t.push('<span class="tag new">новое</span>');
    if (!x.permanent && daysBetween(todayIso, x.end) <= 10) t.push('<span class="tag soon">скоро закроется</span>');
    return `<li class="${x.area === "away" ? "dim" : ""}">
      <div class="when">${x.permanent ? "постоянно" : "до " + short(x.end)}</div>
      <div class="main">
        <div class="title">${link(x.url, x.title)}${t.join("")}</div>
        <div class="place">${esc([x.place, x.area === "away" ? "другой город" : "", x.source].filter(Boolean).join(" · "))}</div>
      </div>
      <div class="why">${x.permanent ? "постоянная экспозиция" : short(x.start) + " — " + short(x.end)}</div>
    </li>`;
  };
  const exHome = ex.filter((x) => x.area !== "away");
  let exAll = false;
  const renderEx = () => {
    const list = exAll ? ex : exHome.slice(0, 12);
    $("exh-rows").innerHTML = list.map(exRow).join("") || '<li class="empty">Нет данных о выставках.</li>';
    const b = $("exh-more");
    b.hidden = ex.length <= list.length && !exAll;
    b.textContent = exAll ? "свернуть" : `все выставки, включая другие города (${ex.length}) →`;
  };
  $("exh-more").addEventListener("click", () => { exAll = !exAll; renderEx(); });
  renderEx();

  // ── 04 Поездки и природа ──
  const T = D.trips || { max_drive_minutes: 135, min_score: 30, days_ahead: 60 };
  const notable = (e) => e.type === "Фестивали" || e.trips_only || e.must_see || e.favorite || e.score >= T.min_score;
  const trips = D.events.filter((e) => e.area === "away" && e.drive && e.drive <= T.max_drive_minutes &&
    e.date >= todayIso && e.date <= plus(T.days_ahead) && notable(e)).sort(byTime);
  $("trip-rows").innerHTML = trips.map((e) => row(e, {
    place: [e.town, drive(e.drive), e.place].filter(Boolean).join(" · "),
    why: [...(e.reasons || []), e.medieval_note ? "⚔ " + e.medieval_note : ""].filter(Boolean).join("; "),
  })).join("") || '<li class="empty">Ничего крупного рядом в ближайшие два месяца.</li>';

  const window_ = (s) => {
    const y = today.getFullYear();
    for (const yy of [y - 1, y, y + 1]) {
      const st = toDate(`${yy}-${s.start}`); let en = toDate(`${yy}-${s.end}`);
      if (en < st) en = toDate(`${yy + 1}-${s.end}`);
      if (en >= today) return [st, en];
    }
  };
  const season = (D.seasonal || []).map((s) => { const [st, en] = window_(s); return { s, st, en, n: daysTo(st) }; })
    .filter((x) => x.n <= (D.season_remind_days || 21)).sort((a, b) => a.st - b.st);
  $("season").innerHTML = season.map(({ s, en, n }) => `<li>
      <div class="when">${n <= 0 ? "сейчас" : "через " + n + " дн."}</div>
      <div class="main"><div class="title">${esc(s.name)}${n <= 0 ? '<span class="tag new">до ' + short(iso(en)) + "</span>" : ""}</div>
        <div class="place">${esc(s.where)}</div></div>
      <div class="why">${esc(s.tip || "")}</div></li>`).join("") ||
    '<li class="empty">Ближайшие три недели — без особых сезонных явлений.</li>';

  const dry = (D.weather || []).filter((w) => !w.rainy && w.rain_prob < 40);
  $("dry-days").textContent = dry.length ? "сухо: " + dry.map((w) => fmt(w.date)).join(", ") : "на неделе дожди — лучше отложить";
  const routeRow = (r) => `<li>
      <div class="when">${drive(r.drive)}</div>
      <div class="main">
        <div class="title"><a href="https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(r.name + " " + r.where)}" target="_blank" rel="noopener">${esc(r.name)}</a><sup class="cat">${esc(r.difficulty)}</sup></div>
        <div class="place">${esc(r.where)} · ${esc(r.length)}</div>
      </div>
      <div class="why">${r.dog === "не знаю" ? "с собакой — проверить" : "с собакой: " + esc(r.dog)}. ${esc(r.note || "")}</div></li>`;
  const routes = D.routes || [];
  const doy = Math.floor((today - new Date(today.getFullYear(), 0, 0)) / 864e5);
  const picks = dry.length ? [0, 1, 2].map((i) => routes[(doy + i * 3) % routes.length]).filter(Boolean) : [];
  $("routes").innerHTML = picks.map(routeRow).join("");
  $("routes-all").innerHTML = routes.map(routeRow).join("");

  // ── 05 Анонсы ──
  const big = (e) => e.must_see || e.favorite || (e.type === "Фестивали" && e.score >= 40) || e.score >= 60;
  const reachable = (e) => e.area === "home" || (e.drive && e.drive <= T.max_drive_minutes) || e.must_see || e.favorite;
  const ann = D.events.filter((e) => e.date > monthEnd && big(e) && reachable(e)).sort(byTime);
  $("announce-rows").innerHTML = ann.map((e) => row(e, {
    place: e.area === "home" ? (e.place || "Порту") : [e.town, e.place].filter(Boolean).join(" · "),
  })).join("") || '<li class="empty">Пока ничего крупного дальше месяца.</li>';

  const fr = (D.festivals || []).map((f) => {
    let d = new Date(today.getFullYear(), f.month - 1, f.day || 1, 12);
    if (new Date(today.getFullYear(), f.month, 0, 12) < today) d = new Date(today.getFullYear() + 1, f.month - 1, f.day || 1, 12);
    return { f, d, n: daysTo(d) };
  }).filter((x) => x.n > 0 && x.n <= (D.festival_remind_days || 75)).sort((a, b) => a.d - b.d);
  $("fest-remind").innerHTML = fr.map(({ f, n }) => {
    const url = f.url || "https://www.google.com/search?q=" + encodeURIComponent(f.name);
    return `<li><div class="when">через ${n} дн.</div>
      <div class="main"><div class="title">${link(url, f.name)}<sup class="cat c-fest">фестиваль</sup></div>
        <div class="place">${esc(f.where)} · обычно в ${MONTHS_FULL[f.month - 1]}${f.day ? ", " + f.day + "-го" : ""}</div></div>
      <div class="why">${esc(f.style || "")}</div></li>`;
  }).join("") || '<li class="empty">В ближайшие 2,5 месяца больших ежегодных фестивалей нет.</li>';

  const tk = (D.posts || []).filter((p) => p.tickets).sort((a, b) => b.posted.localeCompare(a.posted));
  $("tickets-wrap").hidden = !tk.length;
  $("tickets").innerHTML = tk.map((p) => `<li><div class="when">пост ${short(p.posted)}</div>
    <div class="main"><div class="title">${link(p.url, p.title)}</div></div><div class="why">${esc(p.channel)}</div></li>`).join("");

  // ── 06 Кафе ──
  const C = D.cafes || [];
  const cs = { diet: "все", city: "все", all: false };
  const DIETS = { "все": () => true, "только веган": (p) => p.vegan === "only",
    "есть веганское": (p) => p.vegan === "yes" || p.vegan === "limited", "без глютена": (p) => !!p.gluten_free };
  const cafeChips = (id, opts, key) => {
    $(id).innerHTML = opts.map((o) => `<button data-v="${esc(o)}">${esc(o)}</button>`).join("");
    $(id).addEventListener("click", (ev) => { const b = ev.target.closest("button"); if (!b) return; cs[key] = b.dataset.v; cs.all = false; renderCafes(); });
  };
  cafeChips("cafe-diet", Object.keys(DIETS), "diet");
  cafeChips("cafe-city", ["все", ...[...new Set(C.map((p) => p.city))].sort()], "city");
  $("cafes-hint").textContent = `${C.length} мест из OpenStreetMap и вашего списка. Сверка раз в неделю` +
    (D.cafes_checked ? `, последняя — ${short(D.cafes_checked)}` : "") +
    `. Новых: ${C.filter((p) => p.new).length}, возможно закрылись: ${C.filter((p) => p.maybe_closed).length}.`;
  function renderCafes() {
    for (const [id, key] of [["cafe-diet", "diet"], ["cafe-city", "city"]])
      document.querySelectorAll(`#${id} button`).forEach((b) => b.classList.toggle("on", b.dataset.v === cs[key]));
    const list = C.filter((p) => DIETS[cs.diet](p) && (cs.city === "все" || p.city === cs.city));
    $("cafe-rows").innerHTML = (cs.all ? list : list.slice(0, 20)).map((p) => {
      const t = [];
      if (p.vegan === "only") t.push('<span class="tag new">100% веган</span>');
      if (p.gluten_free) t.push('<span class="tag rain">без глютена</span>');
      if (p.new) t.push('<span class="tag star">новое</span>');
      if (p.maybe_closed) t.push('<span class="tag soon">возможно, закрылось</span>');
      if (p.manual) t.push('<span class="tag muted">ваш список</span>');
      const map = p.lat ? `https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.lon}#map=18/${p.lat}/${p.lon}`
        : "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(p.name + " " + p.city);
      return `<li class="plain ${p.maybe_closed ? "dim" : ""}">
        <div class="main"><div class="title">${link(p.website || map, p.name)}<sup class="cat">${esc(p.kind)}</sup>${t.join("")}</div>
          <div class="place">${esc([p.city, p.vegan === "yes" ? "есть веганское" : p.vegan === "limited" ? "немного веганского" : "", p.hours].filter(Boolean).join(" · "))}</div></div>
        <div class="why">${p.note ? esc(p.note) + " · " : ""}<a href="${esc(map)}" target="_blank" rel="noopener">на карте ↗</a></div></li>`;
    }).join("") || '<li class="empty">Под эти фильтры ничего нет.</li>';
    $("cafes-more").hidden = list.length <= 20;
    $("cafes-more").textContent = cs.all ? "свернуть" : `показать все ${list.length} →`;
  }
  $("cafes-more").addEventListener("click", () => { cs.all = !cs.all; renderCafes(); });
  renderCafes();

  // ── служебное ──
  const unclear = D.events.filter((e) => e.area === "unknown" && e.date >= todayIso).sort(byTime);
  $("unclear-section").hidden = !unclear.length;
  $("unclear").innerHTML = unclear.map((e) => row(e, { place: "", why: e.source })).join("");
  $("posts").innerHTML = (D.posts || []).slice().sort((a, b) => b.posted.localeCompare(a.posted)).map((p) => `
    <li><div class="when">${short(p.posted)}</div><div class="main"><div class="title">${link(p.url, p.title)}${p.must_see ? `<span class="tag star">★ ${esc(p.must_see.join(", "))}</span>` : ""}</div></div>
    <div class="why">${esc(p.channel)}</div></li>`).join("") || '<li class="empty">Свежих постов нет.</li>';
  const NAMES = { cafes: "Кафе (OpenStreetMap)", manual: "Ручные события", weather: "Погода (Open-Meteo)", serralves: "Serralves",
    casadamusica: "Casa da Música", agenda_porto: "Agenda Porto", feeds: "Songkick, Viral Agenda, Eventbrite, Meetup", fienta: "Fienta (в т. ч. Nope Bar)", telegram: "Telegram" };
  $("status").innerHTML = (D.status || []).map((s) =>
    `<li class="${s.ok ? "" : "bad"}">${s.ok ? "✓" : "⚠"} ${NAMES[s.source] || s.source}: ${s.count}${s.message ? " — " + esc(s.message) : ""}</li>`).join("");
  const hid = Object.entries(D.hidden || {}).map(([r, n]) => `${r}: ${n}`).join(", ");
  $("hidden-note").textContent = hid ? "Скрыто по вашим исключениям — " + hid + "." : "";

  // ── меню: подсвечиваем раздел, который сейчас на экране ──
  const links = [...document.querySelectorAll(".nav a")];
  if ("IntersectionObserver" in window) {
    const obs = new IntersectionObserver((entries) => {
      entries.forEach((en) => {
        if (en.isIntersecting) links.forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#" + en.target.id));
      });
    }, { rootMargin: "-45% 0px -50% 0px" });
    links.forEach((a) => { const s = document.querySelector(a.getAttribute("href")); if (s) obs.observe(s); });
  }
})();
