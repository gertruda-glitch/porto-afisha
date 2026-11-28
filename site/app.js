// Рисует страницу из данных, которые собрал сборщик (site/data.js → window.AFISHA)
(function () {
  const D = window.AFISHA;
  if (!D) {
    document.querySelector("main").innerHTML =
      '<p class="empty">Нет данных. Запустите «Обновить афишу.command».</p>';
    return;
  }

  // ── помощники для дат и текста ──
  const WD = ["вс", "пн", "вт", "ср", "чт", "пт", "сб"];
  const MON = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];
  const toDate = (s) => new Date(s + "T12:00:00");
  const fmt = (s) => { const d = toDate(s); return `${WD[d.getDay()]}, ${d.getDate()} ${MON[d.getMonth()]}`; };
  const short = (s) => { const d = toDate(s); return `${d.getDate()} ${MON[d.getMonth()]}`; };
  const esc = (s) => String(s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pad = (n) => String(n).padStart(2, "0");
  const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const today = new Date(); today.setHours(12, 0, 0, 0);
  const plus = (n) => iso(new Date(today.getTime() + n * 864e5));
  const todayIso = iso(today), weekEnd = plus(6), monthEnd = plus(35);
  const daysBetween = (a, b) => Math.round((toDate(b) - toDate(a)) / 864e5);
  const isWeekend = (s) => [0, 6].includes(toDate(s).getDay());
  const byTime = (a, b) => (a.date + (a.time || "")).localeCompare(b.date + (b.time || ""));
  // «ещё: сб 19 дек, сб 26 дек» — для регулярных событий
  const moreDates = (e) => {
    const rest = (e.dates || []).filter((d) => d.date >= todayIso && d.date !== e.date);
    if (!rest.length) return "";
    const list = rest.slice(0, 6).map((d) => fmt(d.date) + (d.time ? " " + d.time : "")).join("; ");
    return ` <span class="also-dates">· ещё: ${esc(list)}${rest.length > 6 ? " и ещё " + (rest.length - 6) : ""}</span>`;
  };
  const link = (url, text) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(text)}</a>` : esc(text);

  document.getElementById("updated").textContent =
    "Обновлено: " + new Date(D.generated).toLocaleString("ru-RU", { dateStyle: "long", timeStyle: "short" });

  // ── ★ артисты из вашего списка (любая дата в будущем) ──
  const must = D.events.filter((e) => e.must_see && e.date >= todayIso).sort(byTime);
  if (must.length) {
    document.getElementById("must-section").hidden = false;
    document.getElementById("must").innerHTML = "<strong>★ Ваши артисты</strong>" + must.map((e) =>
      `<div>${esc(e.must_see.join(", "))}: ${link(e.url, e.title)} — ${fmt(e.date)}${e.area === "away" ? " (не в Порту)" : ""}</div>`
    ).join("");
  }

  // ── погода ──
  const rainy = {};
  document.getElementById("weather").innerHTML = D.weather.map((w) => {
    rainy[w.date] = w.rainy;
    return `<div class="day ${w.rainy ? "rainy" : ""}" title="${esc(w.label)}">
      <div class="name">${w.date === todayIso ? "сегодня" : WD[toDate(w.date).getDay()]}</div>
      <div class="meta">${short(w.date)}</div>
      <div class="icon">${w.icon}</div>
      <div class="temp">${w.tmax}° <span class="meta">/ ${w.tmin}°</span></div>
      <div class="rain">${w.rain_mm > 0 ? `💧 ${w.rain_mm} мм · ${w.rain_prob}%` : "без дождя"}</div>
    </div>`;
  }).join("") || '<p class="empty">Погода сегодня не загрузилась.</p>';

  // ── фильтры ──
  // в недельный и месячный списки: только Порту/Матозиньюш/Гая, без «только для поездок»
  const local = D.events.filter((e) => e.area === "home" && !e.trips_only && e.date >= todayIso && e.date <= monthEnd);
  const types = [...new Set(local.map((e) => e.type))].sort();
  const state = { type: "все", day: "все", showAll: false };
  function chips(id, options, key) {
    const el = document.getElementById(id);
    el.innerHTML = options.map((o) => `<button data-v="${esc(o)}">${esc(o)}</button>`).join("");
    el.addEventListener("click", (ev) => {
      const b = ev.target.closest("button"); if (!b) return;
      state[key] = b.dataset.v; state.showAll = false; render();
    });
  }
  chips("type-filter", ["все", ...types], "type");
  chips("day-filter", ["все", "будни", "выходные"], "day");
  const pass = (e) => (state.type === "все" || e.type === state.type) &&
    (state.day === "все" || (state.day === "выходные") === isWeekend(e.date));

  function card(e) {
    const tags = [];
    if (e.must_see) tags.push(`<span class="tag star">★ ${esc(e.must_see.join(", "))}</span>`);
    if (e.outdoor && rainy[e.date]) tags.push('<span class="tag rain">на улице, а обещают дождь</span>');
    if (e.sold_out) tags.push('<span class="tag soon">sold out</span>');
    const meta = [e.place, e.type, e.price].filter(Boolean).map(esc).join(" · ");
    const also = (e.also || []).map((a) => link(a.url, a.source)).join(", ");
    return `<li class="card ${e.must_see ? "star" : ""} ${e.sold_out ? "sold" : ""}">
      <div class="when">${fmt(e.date)}${e.time ? ", " + e.time : ""}${moreDates(e)}</div>
      <div class="title">${link(e.url, e.title)} ${tags.join("")}</div>
      <div class="meta">${meta}</div>
      ${e.reasons && e.reasons.length ? `<div class="why">Почему: ${esc(e.reasons.join("; "))}</div>` : ""}
      <div class="src">${esc(e.source)}${also ? " · также: " + also : ""}</div>
    </li>`;
  }

  function render() {
    for (const [id, key] of [["type-filter", "type"], ["day-filter", "day"]])
      document.querySelectorAll(`#${id} button`).forEach((b) => b.classList.toggle("on", b.dataset.v === state[key]));

    // Эта неделя: сначала самые подходящие
    const week = local.filter((e) => e.date <= weekEnd && pass(e))
      .sort((a, b) => (!!a.sold_out - !!b.sold_out) || (b.score - a.score) || byTime(a, b));
    const limit = D.week_limit || 15;
    const shown = state.showAll ? week : week.slice(0, limit);
    document.getElementById("week").innerHTML = shown.map(card).join("") ||
      '<li class="empty">На этой неделе под эти фильтры ничего нет.</li>';
    const more = document.getElementById("week-more");
    more.hidden = week.length <= limit;
    more.textContent = state.showAll ? "свернуть" : `показать ещё ${week.length - limit}`;

    // Ближайший месяц: после этой недели, по неделям
    const month = local.filter((e) => e.date > weekEnd && e.score > 0 && pass(e)).sort(byTime);
    const groups = {};
    for (const e of month) {
      const d = toDate(e.date); const mon = new Date(d); mon.setDate(d.getDate() - ((d.getDay() + 6) % 7));
      (groups[iso(mon)] = groups[iso(mon)] || []).push(e);
    }
    document.getElementById("month").innerHTML = Object.keys(groups).sort().map((m) => {
      const sun = iso(new Date(toDate(m).getTime() + 6 * 864e5));
      return `<h3 class="wk">${short(m)} — ${short(sun)}</h3><ul class="compact">` + groups[m].map((e) =>
        `<li><span class="d">${fmt(e.date)}</span> ${link(e.url, e.title)}${e.must_see ? ' <span class="tag star">★</span>' : ""}${e.sold_out ? ' <span class="tag soon">sold out</span>' : ""} <span class="p">${esc(e.place || e.source)}${moreDates(e)}</span></li>`
      ).join("") + "</ul>";
    }).join("") || '<p class="empty">Пока ничего подходящего.</p>';
  }
  document.getElementById("week-more").addEventListener("click", () => { state.showAll = !state.showAll; render(); });
  render();

  // ── выставки (видны всегда, фильтры на них не действуют) ──
  const ex = D.exhibitions
    .filter((x) => x.permanent || (x.start && x.end && x.start <= todayIso && x.end >= todayIso))
    .sort((a, b) => (a.area < b.area) - (a.area > b.area) || (a.permanent - b.permanent) || (a.end || "").localeCompare(b.end || ""));
  document.getElementById("exhibitions").innerHTML = ex.map((x) => {
    let tags = "";
    if (!x.permanent && daysBetween(x.start, todayIso) <= 7) tags += '<span class="tag new">новое</span>';
    if (!x.permanent && daysBetween(todayIso, x.end) <= 10) tags += '<span class="tag soon">скоро закрывается</span>';
    return `<li class="${x.area === "away" ? "away" : ""}">
      <div>${link(x.url, x.title)}${tags}
        <div class="place">${esc(x.source)} · ${esc(x.place)}${x.area === "away" ? " (другой город)" : ""}</div></div>
      <div class="dates">${x.permanent ? "постоянная экспозиция" : short(x.start) + " — " + short(x.end)}</div>
    </li>`;
  }).join("") || '<li class="empty">Нет данных о выставках.</li>';

  // ── Telegram ──
  document.getElementById("posts").innerHTML = D.posts.slice().sort((a, b) => b.posted.localeCompare(a.posted)).map((p) => `
    <li>${link(p.url, p.title)}${p.must_see ? ` <span class="tag star">★ ${esc(p.must_see.join(", "))}</span>` : ""}
      <div class="meta">${esc(p.channel)} · пост от ${short(p.posted)}</div></li>`).join("") ||
    '<li class="empty">Свежих постов нет.</li>';

  // ── Поездки на день ──
  const T = D.trips || { max_drive_minutes: 135, min_score: 40, days_ahead: 60 };
  const notable = (e) => e.type === "Фестивали" || e.trips_only || e.must_see || e.favorite || e.score >= T.min_score;
  const trips = D.events.filter((e) => e.area === "away" && e.drive && e.drive <= T.max_drive_minutes &&
    e.date >= todayIso && e.date <= plus(T.days_ahead) && notable(e)).sort(byTime);
  document.getElementById("trips").innerHTML = trips.map((e) => `<li>
      <span class="d">${fmt(e.date)}</span> ${link(e.url, e.title)}${e.must_see ? ' <span class="tag star">★</span>' : ""}
      <span class="p">${esc(e.town)} · ≈${e.drive >= 60 ? Math.floor(e.drive / 60) + " ч " + (e.drive % 60 ? e.drive % 60 + " мин" : "") : e.drive + " мин"}${e.place ? " · " + esc(e.place) : ""}</span>
      ${e.reasons && e.reasons.length ? `<div class="why-s">${esc(e.reasons.join("; "))}</div>` : ""}
      ${e.medieval_note ? `<div class="why-s">⚔ ${esc(e.medieval_note)}</div>` : ""}
    </li>`).join("") || '<li class="empty">Ничего крупного рядом в ближайшие два месяца.</li>';

  // ── Природа: сезонные явления ──
  const MONTHS_FULL = ["январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре", "декабре"];
  const window_ = (s) => {  // ближайшее окно (start, end) для 'MM-DD' — с учётом перехода через Новый год
    const y = today.getFullYear();
    for (const yy of [y - 1, y, y + 1]) {
      const st = toDate(`${yy}-${s.start}`);
      let en = toDate(`${yy}-${s.end}`);
      if (en < st) en = toDate(`${yy + 1}-${s.end}`);
      if (en >= today) return [st, en];
    }
  };
  const daysTo = (d) => Math.round((d - today) / 864e5);
  const season = (D.seasonal || []).map((s) => { const [st, en] = window_(s); return { s, st, en, in: daysTo(st) }; })
    .filter((x) => x.in <= (D.season_remind_days || 21)).sort((a, b) => a.st - b.st);
  document.getElementById("season").innerHTML = season.map(({ s, en, in: n }) => `
    <div class="season ${n <= 0 ? "now" : ""}">
      <div><strong>${esc(s.name)}</strong> <span class="tag ${n <= 0 ? "new" : "soon"}">${n <= 0 ? "сейчас, до " + short(iso(en)) : "через " + n + " дн."}</span></div>
      <div class="meta">Куда: ${esc(s.where)}</div>
      ${s.tip ? `<div class="meta">${esc(s.tip)}</div>` : ""}
    </div>`).join("") || '<p class="empty">Ближайшие три недели — без особых сезонных явлений.</p>';

  // ── Природа: маршруты на сухие дни ──
  const dry = D.weather.filter((w) => !w.rainy && w.rain_prob < 40);
  document.getElementById("dry-days").textContent = dry.length
    ? "Сухие дни на неделе: " + dry.map((w) => fmt(w.date)).join("; ") + "."
    : "На этой неделе дожди — прогулки лучше отложить.";
  const routeLi = (r) => `<li>
      <a href="https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(r.name + " " + r.where)}" target="_blank" rel="noopener">${esc(r.name)}</a>
      <span class="p">${esc(r.where)} · ≈${r.drive} мин · ${esc(r.difficulty)} · ${esc(r.length)}</span>
      <div class="why-s">🐕 ${r.dog === "не знаю" ? "с собакой — проверить" : "с собакой: " + esc(r.dog)}. ${esc(r.note || "")}</div>
    </li>`;
  const routes = D.routes || [];
  const doy = Math.floor((today - new Date(today.getFullYear(), 0, 0)) / 864e5);
  const picks = dry.length ? [0, 1, 2].map((i) => routes[(doy + i * 3) % routes.length]).filter(Boolean) : [];
  document.getElementById("routes").innerHTML = picks.map(routeLi).join("");
  document.getElementById("routes-all").innerHTML = routes.map(routeLi).join("");

  // ── Анонсы ──
  const farFrom = plus(35);
  const big = (e) => e.must_see || e.favorite || (e.type === "Фестивали" && e.score >= 40) || e.score >= 60;
  const reachable = (e) => e.area === "home" || (e.drive && e.drive <= T.max_drive_minutes) || e.must_see || e.favorite;
  const ann = D.events.filter((e) => e.date > farFrom && big(e) && reachable(e)).sort(byTime);
  document.getElementById("announce").innerHTML = ann.map((e) => `<li>
      <span class="d">${fmt(e.date)}</span> ${link(e.url, e.title)}${e.must_see ? ' <span class="tag star">★</span>' : ""}
      <span class="p">${esc(e.area === "home" ? (e.place || "Порту") : (e.town || "") + (e.place ? " · " + e.place : ""))}</span>
      ${e.reasons && e.reasons.length ? `<div class="why-s">${esc(e.reasons.join("; "))}</div>` : ""}
    </li>`).join("") || '<li class="empty">Пока ничего крупного дальше месяца.</li>';

  // фестивали по году: напоминание заранее до обычного месяца
  const fr = (D.festivals || []).map((f) => {
    let d = new Date(today.getFullYear(), f.month - 1, f.day || 1, 12);
    const endOfMonth = new Date(today.getFullYear(), f.month, 0, 12);
    if (endOfMonth < today) d = new Date(today.getFullYear() + 1, f.month - 1, f.day || 1, 12);
    return { f, d, n: daysTo(d) };
  }).filter((x) => x.n > 0 && x.n <= (D.festival_remind_days || 75)).sort((a, b) => a.d - b.d);
  document.getElementById("fest-remind").innerHTML = fr.map(({ f, n }) => {
    const url = f.url || "https://www.google.com/search?q=" + encodeURIComponent(f.name + " " + (today.getFullYear() + (n > 300 ? 1 : 0)));
    return `<li><span class="d">через ${n} дн.</span> ${link(url, f.name)}
      <span class="p">${esc(f.where)} · обычно в ${MONTHS_FULL[f.month - 1]}${f.day ? ", " + f.day + "-го" : ""} — даты уточнить</span>
      <div class="why-s">${esc(f.style || "")}</div></li>`;
  }).join("") || '<li class="empty">В ближайшие 2,5 месяца больших ежегодных фестивалей нет.</li>';

  const tk = (D.posts || []).filter((p) => p.tickets).sort((a, b) => b.posted.localeCompare(a.posted));
  if (tk.length) {
    document.getElementById("tickets-wrap").hidden = false;
    document.getElementById("tickets").innerHTML = tk.map((p) =>
      `<li><span class="d">пост ${short(p.posted)}</span> ${link(p.url, p.title)} <span class="p">${esc(p.channel)}</span></li>`).join("");
  }

  // ── Кафе ──
  const C = D.cafes || [];
  const cs = { diet: "все", city: "все", all: false };
  const DIETS = { "все": () => true, "только веган": (p) => p.vegan === "only",
    "есть веганское": (p) => p.vegan === "yes" || p.vegan === "limited", "без глютена": (p) => !!p.gluten_free };
  const cityList = ["все", ...[...new Set(C.map((p) => p.city))].sort()];
  const cafeChips = (id, opts, key) => {
    const el = document.getElementById(id);
    el.innerHTML = opts.map((o) => `<button data-v="${esc(o)}">${esc(o)}</button>`).join("");
    el.addEventListener("click", (ev) => { const b = ev.target.closest("button"); if (!b) return; cs[key] = b.dataset.v; cs.all = false; renderCafes(); });
  };
  cafeChips("cafe-diet", Object.keys(DIETS), "diet");
  cafeChips("cafe-city", cityList, "city");
  const nNew = C.filter((p) => p.new).length, nClosed = C.filter((p) => p.maybe_closed).length;
  document.getElementById("cafes-hint").textContent =
    `${C.length} мест из OpenStreetMap и вашего списка (config/cafes_manual.txt). Сверка с OpenStreetMap раз в неделю` +
    (D.cafes_checked ? `, последняя — ${short(D.cafes_checked)}` : "") + `. Новых: ${nNew}, возможно закрылись: ${nClosed}.`;
  function renderCafes() {
    for (const [id, key] of [["cafe-diet", "diet"], ["cafe-city", "city"]])
      document.querySelectorAll(`#${id} button`).forEach((b) => b.classList.toggle("on", b.dataset.v === cs[key]));
    const list = C.filter((p) => DIETS[cs.diet](p) && (cs.city === "все" || p.city === cs.city));
    const shown = cs.all ? list : list.slice(0, 20);
    document.getElementById("cafes").innerHTML = shown.map((p) => {
      const tags = [];
      if (p.vegan === "only") tags.push('<span class="tag new">100% веган</span>');
      if (p.gluten_free) tags.push('<span class="tag rain">без глютена</span>');
      if (p.new) tags.push('<span class="tag star">новое</span>');
      if (p.maybe_closed) tags.push('<span class="tag soon">возможно, закрылось</span>');
      if (p.manual) tags.push('<span class="tag">из вашего списка</span>');
      const map = p.lat ? `https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.lon}#map=18/${p.lat}/${p.lon}`
        : "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(p.name + " " + p.city);
      const bits = [p.kind, p.city, p.vegan === "yes" ? "есть веганское" : p.vegan === "limited" ? "немного веганского" : ""]
        .filter(Boolean).map(esc).join(" · ");
      return `<li class="${p.maybe_closed ? "closed" : ""}">${link(p.website || map, p.name)} ${tags.join("")}
        <span class="p">${bits}${p.hours ? " · " + esc(p.hours) : ""}${p.note ? " · " + esc(p.note) : ""}
        · <a href="${esc(map)}" target="_blank" rel="noopener">на карте</a></span></li>`;
    }).join("") || '<li class="empty">Под эти фильтры ничего нет.</li>';
    const more = document.getElementById("cafes-more");
    more.hidden = list.length <= 20;
    more.textContent = cs.all ? "свернуть" : `показать все ${list.length}`;
  }
  document.getElementById("cafes-more").addEventListener("click", () => { cs.all = !cs.all; renderCafes(); });
  renderCafes();

  // ── Telegram-события без города ──
  const unclear = D.events.filter((e) => e.area === "unknown" && e.date >= todayIso).sort(byTime);
  if (unclear.length) {
    document.getElementById("unclear-section").hidden = false;
    document.getElementById("unclear").innerHTML = unclear.map((e) =>
      `<li><span class="d">${fmt(e.date)}</span> ${link(e.url, e.title)} <span class="p">${esc(e.source)}</span></li>`).join("");
  }

  // ── статус источников ──
  const NAMES = { cafes: "Кафе (OpenStreetMap)", manual: "Ручные события (config/manual_events.txt)", weather: "Погода (Open-Meteo)", serralves: "Serralves", casadamusica: "Casa da Música",
    agenda_porto: "Agenda Porto (весь город + Bar of Soap)", feeds: "Songkick, Viral Agenda, Eventbrite, Meetup", telegram: "Telegram" };
  document.getElementById("status").innerHTML = D.status.map((s) =>
    `<li class="${s.ok ? "" : "bad"}">${s.ok ? "✓" : "⚠"} ${NAMES[s.source] || s.source}: ${s.count}${s.message ? " — " + esc(s.message) : ""}</li>`
  ).join("");
  const hid = Object.entries(D.hidden || {}).map(([r, n]) => `${r}: ${n}`).join(", ");
  document.getElementById("hidden-note").textContent = hid ? "Скрыто по вашим исключениям — " + hid + "." : "";
})();
