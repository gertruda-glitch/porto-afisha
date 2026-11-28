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
    const meta = [e.place, e.type, e.price].filter(Boolean).map(esc).join(" · ");
    const also = (e.also || []).map((a) => link(a.url, a.source)).join(", ");
    return `<li class="card ${e.must_see ? "star" : ""}">
      <div class="when">${fmt(e.date)}${e.time ? ", " + e.time : ""}</div>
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
      .sort((a, b) => (b.score - a.score) || byTime(a, b));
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
        `<li><span class="d">${fmt(e.date)}</span> ${link(e.url, e.title)}${e.must_see ? ' <span class="tag star">★</span>' : ""} <span class="p">${esc(e.place || e.source)}</span></li>`
      ).join("") + "</ul>";
    }).join("") || '<p class="empty">Пока ничего подходящего.</p>';
  }
  document.getElementById("week-more").addEventListener("click", () => { state.showAll = !state.showAll; render(); });
  render();

  // ── выставки (видны всегда, фильтры на них не действуют) ──
  const ex = D.exhibitions
    .filter((x) => x.permanent || (x.start <= todayIso && x.end >= todayIso))
    .sort((a, b) => (a.area < b.area) - (a.area > b.area) || (a.permanent - b.permanent) || (a.end || "").localeCompare(b.end || ""));
  document.getElementById("exhibitions").innerHTML = ex.map((x) => {
    let tags = "";
    if (!x.permanent && daysBetween(x.start, todayIso) <= 7) tags += '<span class="tag new">новое</span>';
    if (!x.permanent && daysBetween(todayIso, x.end) <= 10) tags += '<span class="tag soon">скоро закрывается</span>';
    return `<li class="${x.area === "away" ? "away" : ""}">
      <div>${link(x.url, x.title)}${tags}
        <div class="place">${esc(x.source)} · ${esc(x.place)}${x.area === "away" ? " (другой город)" : ""}</div></div>
      <div class="dates">${x.permanent ? "постоянная" : "до " + short(x.end)}</div>
    </li>`;
  }).join("") || '<li class="empty">Нет данных о выставках.</li>';

  // ── Telegram ──
  document.getElementById("posts").innerHTML = D.posts.slice().sort((a, b) => b.posted.localeCompare(a.posted)).map((p) => `
    <li>${link(p.url, p.title)}${p.must_see ? ` <span class="tag star">★ ${esc(p.must_see.join(", "))}</span>` : ""}
      <div class="meta">${esc(p.channel)} · пост от ${short(p.posted)}</div></li>`).join("") ||
    '<li class="empty">Свежих постов нет.</li>';

  // ── Telegram-события без города ──
  const unclear = D.events.filter((e) => e.area === "unknown" && e.date >= todayIso).sort(byTime);
  if (unclear.length) {
    document.getElementById("unclear-section").hidden = false;
    document.getElementById("unclear").innerHTML = unclear.map((e) =>
      `<li><span class="d">${fmt(e.date)}</span> ${link(e.url, e.title)} <span class="p">${esc(e.source)}</span></li>`).join("");
  }

  // ── статус источников ──
  const NAMES = { manual: "Ручные события (config/manual_events.txt)", weather: "Погода (Open-Meteo)", serralves: "Serralves", casadamusica: "Casa da Música",
    agenda_porto: "Agenda Porto (весь город + Bar of Soap)", feeds: "Songkick, Viral Agenda, Eventbrite, Meetup", telegram: "Telegram" };
  document.getElementById("status").innerHTML = D.status.map((s) =>
    `<li class="${s.ok ? "" : "bad"}">${s.ok ? "✓" : "⚠"} ${NAMES[s.source] || s.source}: ${s.count}${s.message ? " — " + esc(s.message) : ""}</li>`
  ).join("");
  const hid = Object.entries(D.hidden || {}).map(([r, n]) => `${r}: ${n}`).join(", ");
  document.getElementById("hidden-note").textContent = hid ? "Скрыто по вашим исключениям — " + hid + "." : "";
})();
