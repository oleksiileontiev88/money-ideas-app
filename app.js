"use strict";
const $ = (s) => document.querySelector(s);
const LS = "money-ideas-tries-v1";
let DATA = {today: [], real: [], archive: [], updated: ""};
let view = "today", cat = "all";

const tries = () => { try { return JSON.parse(localStorage.getItem(LS)) || {}; } catch (e) { return {}; } };
const saveTries = (t) => localStorage.setItem(LS, JSON.stringify(t));
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const scCls = (n) => (n >= 65 ? "" : n >= 45 ? "mid" : "low");

function card(x, real) {
  const t = tries()[x.id];
  const st = t ? ({try: "🧪 пробую", won: "✅ заработал $" + (t.sum || 0), lost: "❌ не вышло"}[t.s]) : "";
  return `<div class="card ${real ? "real" : ""}">
    ${real ? '<div class="tag" style="color:var(--ok);border-color:var(--ok);display:inline-block;margin-bottom:6px">⭐ одна из самых реальных</div>' : ""}
    <p class="t">${esc(x.title)}</p>
    <div class="meta"><span class="sc ${scCls(x.score)}">${x.score}/100</span>
      <span class="tag">${esc(x.cat_name)}</span><span class="tag">${esc(x.source)}</span>${st ? `<span class="tag">${st}</span>` : ""}</div>
    ${x.why.length ? `<div class="why">${esc(x.why.join(" · "))}</div>` : ""}
    <div class="row"><a class="btn" href="${esc(x.url)}" target="_blank" rel="noopener">Читать</a>
      <button class="btn pri" data-try="${esc(x.id)}">Попробую</button></div>
  </div>`;
}

function all() {
  const seen = new Set(), out = [];
  for (const x of [...DATA.today, ...DATA.archive]) if (!seen.has(x.id)) { seen.add(x.id); out.push(x); }
  return out;
}

function renderToday() {
  const realSet = new Set(DATA.real);
  const real = DATA.today.filter((x) => realSet.has(x.id));
  const rest = DATA.today.filter((x) => !realSet.has(x.id));
  let h = "";
  if (!DATA.today.length) return '<div class="empty">Пока нет данных. Первый сбор пройдёт сегодня ночью.</div>';
  if (real.length) h += "<h2>⭐ Самые реальные сегодня</h2>" + real.map((x) => card(x, true)).join("");
  h += `<h2>Топ-${DATA.today.length} за день</h2>` + rest.map((x) => card(x, false)).join("");
  h += '<div class="note">Оценка — по открытым сигналам: обсуждают ли, названа ли сумма, сколько стоит старт, нет ли рекламы. Это не гарантия дохода. Настоящую проверку делаете вы: нажмите «Попробую» и потом отметьте результат во вкладке «Мои пробы».</div>';
  if (DATA.missing && DATA.missing.length) h += `<div class="note">Сегодня не ответили: ${esc(DATA.missing.join(", "))}.</div>`;
  return h;
}

function renderCats() {
  const list = all(), names = {};
  list.forEach((x) => (names[x.cat] = x.cat_name));
  let h = '<div class="chips"><button class="chip ' + (cat === "all" ? "on" : "") + '" data-cat="all">Все</button>';
  for (const k of Object.keys(names)) h += `<button class="chip ${cat === k ? "on" : ""}" data-cat="${k}">${esc(names[k])}</button>`;
  h += "</div>";
  const f = list.filter((x) => cat === "all" || x.cat === cat).sort((a, b) => b.score - a.score);
  return h + (f.length ? f.map((x) => card(x, false)).join("") : '<div class="empty">Здесь пока пусто.</div>');
}

function renderMine() {
  const t = tries(), byId = {};
  all().forEach((x) => (byId[x.id] = x));
  const ids = Object.keys(t);
  let won = 0, n = 0, w = 0, l = 0;
  ids.forEach((i) => { if (t[i].s === "won") { w++; won += Number(t[i].sum) || 0; } else if (t[i].s === "lost") l++; else n++; });
  let h = `<div class="card sum"><div><b>${n}</b>в работе</div><div><b>${w}</b>сработало</div><div><b>${l}</b>не вышло</div><div><b>$${won}</b>заработано</div></div>`;
  if (!ids.length) return h + '<div class="empty">Нажмите «Попробую» у идеи — она появится здесь, и вы сможете записать результат.</div>';
  for (const i of ids) {
    const x = byId[i] || {title: t[i].title || i, url: "#"};
    h += `<div class="card"><p class="t">${esc(x.title)}</p>
      <div class="row"><button class="btn" data-set="try" data-id="${esc(i)}">🧪 пробую</button>
      <button class="btn" data-set="won" data-id="${esc(i)}">✅ заработал</button>
      <button class="btn" data-set="lost" data-id="${esc(i)}">❌ не вышло</button>
      <button class="btn" data-set="del" data-id="${esc(i)}">убрать</button></div></div>`;
  }
  return h + '<div class="note">Если за 20 проверенных идей сработали единицы — значит, красивые истории из интернета на вас не работают. Это тоже полезный результат.</div>';
}

function render() {
  $("#main").innerHTML = view === "today" ? renderToday() : view === "cats" ? renderCats() : renderMine();
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b.dataset.v === view));
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.v) { view = b.dataset.v; render(); window.scrollTo(0, 0); }
  else if (b.dataset.cat) { cat = b.dataset.cat; render(); }
  else if (b.dataset.try) {
    const t = tries(), x = all().find((y) => y.id === b.dataset.try);
    t[b.dataset.try] = {s: "try", title: x ? x.title : ""};
    saveTries(t); b.textContent = "Добавлено ✓";
  } else if (b.dataset.set) {
    const t = tries(), id = b.dataset.id;
    if (b.dataset.set === "del") delete t[id];
    else if (b.dataset.set === "won") {
      const v = prompt("Сколько заработали, в долларах?", "0");
      if (v === null) return;
      t[id].s = "won"; t[id].sum = Math.max(0, Number(String(v).replace(",", ".")) || 0);
    } else t[id].s = b.dataset.set;
    saveTries(t); render();
  }
});

fetch("data/ideas.json", {cache: "no-cache"}).then((r) => r.json()).then((d) => {
  DATA = d; $("#upd").textContent = "Обновлено: " + d.updated; render();
}).catch(() => { $("#upd").textContent = "данных пока нет"; render(); });

if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js");
