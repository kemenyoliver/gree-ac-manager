"use strict";

/* ================================================================== konstansok */
// a helyiségek a szerver /api/config válaszából jönnek (settings.json devices[] sorrendje)
let ROOMS = [];
let ROOM_LABEL = {};
let CURRENCY = "Ft";
// nyelv / language: a választás (localStorage) > settings.json "language" > a böngésző nyelve
let LANG = "en", LOC = "en-GB";
const T = (hu, en) => (LANG === "hu" ? hu : en);
function pickLang(setting) {
  let v = null;
  try { v = localStorage.getItem("acc.lang"); } catch { /* privát mód */ }
  if (v !== "hu" && v !== "en") v = setting === "hu" || setting === "en" ? setting : null;
  if (!v) v = (navigator.languages || [navigator.language || ""]).some((l) => /^hu\b/i.test(l)) ? "hu" : "en";
  LANG = v; LOC = v === "hu" ? "hu-HU" : "en-GB";
  document.documentElement.lang = v;
}
const sv = (room) => `--s-${(Math.max(0, ROOMS.indexOf(room)) % 6) + 1}`;   // helyiség -> színslot CSS-változó
const TMIN = 16, TMAX = 30;

const I = {
  away: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 13h18"/>',
  home: '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  cog: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  power: '<path d="M12 3v8M6.3 6.3a8 8 0 1 0 11.4 0"/>',
  auto: '<path d="M5 19 12 5l7 14M8 14h8"/>',
  cool: '<path d="M12 2v20M4.9 6l14.2 12M19.1 6 4.9 18M9 4l3 2 3-2M9 20l3-2 3 2"/>',
  dry: '<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/>',
  fan: '<path d="M12 12c0-4 1-8 4-8s3 4-4 8zM12 12c4 0 8 1 8 4s-4 3-8-4zM12 12c0 4-1 8-4 8s-3-4 4-8zM12 12c-4 0-8-1-8-4s4-3 8 4z"/>',
  heat: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  turbo: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
  quiet: '<path d="M11 5 6 9H3v6h3l5 4zM22 9l-6 6M16 9l6 6"/>',
  sleep: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
  health: '<path d="M11 20A7 7 0 0 1 4 13c0-6 7-9 16-9 0 9-3 16-9 16zM4 20c4-4 7-6 11-8"/>',
  light: '<path d="M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7V16h8v-1.3A7 7 0 0 0 12 2z"/>',
  wind: '<path d="M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h7"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  eco: '<path d="M2 22c2-6 6-10 14-12M7 15c-2-7 4-13 15-13 0 11-6 17-13 15"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.9 1.9 0 0 0 3.4 0"/>',
  chev: '<path d="m6 9 6 6 6-6"/>',
  cloud: '<path d="M7 18h10a4 4 0 0 0 .5-8 6 6 0 0 0-11.6 1.5A3.5 3.5 0 0 0 7 18z"/>',
  cloudsun: '<path d="M10 2v2M4.2 4.2l1.4 1.4M2 10h2M15.8 4.2l-1.4 1.4M6.5 11.5a4 4 0 0 1 7.3-3"/><path d="M9 21h8a3.5 3.5 0 0 0 .4-7 5 5 0 0 0-9.7 1.3A3 3 0 0 0 9 21z"/>',
  moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
  rain: '<path d="M7 15h10a4 4 0 0 0 .5-8 6 6 0 0 0-11.6 1.5A3.5 3.5 0 0 0 7 15z"/><path d="M8 21l1.5-3M12 21l1.5-3M16 21l1.5-3"/>',
  snow: '<path d="M7 14h10a4 4 0 0 0 .5-8 6 6 0 0 0-11.6 1.5A3.5 3.5 0 0 0 7 14z"/><path d="M8 18h.01M12 19h.01M16 18h.01M10 22h.01M14 22h.01"/>',
  sunrise: '<path d="M12 2v6M8.5 5.5 12 2l3.5 3.5M2 22h20M5 18h14M7 18a5 5 0 0 1 10 0"/>',
  sunset: '<path d="M12 8V2M8.5 4.5 12 8l3.5-3.5M2 22h20M5 18h14M7 18a5 5 0 0 1 10 0"/>',
  minmax: '<path d="M7 20V4M3.5 7.5 7 4l3.5 3.5M17 4v16M13.5 16.5 17 20l3.5-3.5"/>',
  therm: '<path d="M14 14.8V4a2 2 0 1 0-4 0v10.8a4 4 0 1 0 4 0z"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
};
const icon = (n, s = 20) => `<svg viewBox="0 0 24 24" width="${s}" height="${s}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[n]}</svg>`;

let TABS, MODES, FEATURES, DEMAND, UD, LR, KINDS, PROP_LABEL;
const FANS = [[0, "Auto"], [1, "1"], [2, "2"], [3, "3"], [4, "4"], [5, "5"]];
function initText() {
  TABS = [["home", T("Áttekintés", "Overview"), "home"], ["schedule", T("Menetrend", "Schedule"), "clock"],
    ["stats", T("Statisztika", "Statistics"), "chart"], ["system", T("Rendszer", "System"), "cog"]];
  MODES = [[0, "Auto", "auto"], [1, T("Hűtés", "Cool"), "cool"], [2, T("Szárítás", "Dry"), "dry"], [3, T("Vent.", "Fan"), "fan"], [4, T("Fűtés", "Heat"), "heat"]];
  FEATURES = [
    { key: "Tur", label: "Turbo", ic: "turbo", modes: [1, 4] },
    { key: "Quiet", label: T("Csendes", "Quiet"), ic: "quiet", on: 2, modes: [0, 1, 4] },
    { key: "SwhSlp", label: T("Alvás", "Sleep"), ic: "sleep", modes: [1, 2, 4] },
    { key: "Health", label: "Health", ic: "health" },
    { key: "Lig", label: T("Fény", "Light"), ic: "light" },
    { key: "Blo", label: "X-fan", ic: "wind", modes: [1, 2] },
    { key: "StHt", label: "8 °C", ic: "shield", modes: [4] },
    { key: "SvSt", label: T("Takarék", "Eco"), ic: "eco", modes: [1] },
    // Buzzer_ON_OFF: 1 = csendes -> a chip akkor "be", ha a hang szól (0); csak ott jelenik meg, ahol a gép ismeri
    { key: "Buzzer_ON_OFF", label: T("Hang", "Beep"), ic: "bell", invert: true, onlyIfReported: true, title: T("Hangjelzés parancsoknál (csippanás)", "Beep on commands") },
  ];
  DEMAND = {
    idle: [T("üresjárat", "idle"), T("Bent ≥2 °C-kal melegebb a beállítottnál – a kompresszor valószínűleg áll", "Indoor is ≥2 °C above the setpoint – the compressor is probably off")],
    1: [T("részterhelés", "part load"), T("Bent 1 °C-kal melegebb – minimum-moduláció / ki-be kapcsolgatás", "Indoor is 1 °C warmer – minimum modulation / cycling")],
    0: [T("tartás", "holding"), T("Bent ≈ beállított – a hőveszteséget pótolja", "Indoor ≈ setpoint – replacing the heat loss")],
    "-1": [T("felfűtés", "warming up"), T("Bent 1 °C-kal hidegebb – erősebben fűt", "Indoor is 1 °C colder – heating harder")],
    max: [T("teljes", "full"), T("Bent ≥2 °C-kal hidegebb – maximális teljesítmény", "Indoor is ≥2 °C colder – maximum power")],
    defrost: [T("leolvasztás", "defrost"), T("A kültéri egység jégmentesít – a kompresszor jár, a szoba nem kap hőt", "The outdoor unit is defrosting – the compressor runs, the room gets no heat")],
  };
  UD = LANG === "hu"
    ? ["Alap", "Teljes lengés", "Fix: legfelső", "Fix: felső-közép", "Fix: közép", "Fix: alsó-közép",
      "Fix: legalsó", "Lengés: felső", "Lengés: felső-közép", "Lengés: közép", "Lengés: alsó-közép", "Lengés: alsó"]
    : ["Default", "Full swing", "Fixed: top", "Fixed: upper-middle", "Fixed: middle", "Fixed: lower-middle",
      "Fixed: bottom", "Swing: upper", "Swing: upper-middle", "Swing: middle", "Swing: lower-middle", "Swing: lower"];
  LR = LANG === "hu"
    ? ["Alap", "Teljes lengés", "Bal", "Bal-közép", "Közép", "Jobb-közép", "Jobb"]
    : ["Default", "Full swing", "Left", "Left-centre", "Centre", "Right-centre", "Right"];
  KINDS = [["workday", T("Munkanap", "Workday")], ["weekend", T("Hétvége / ünnep", "Weekend / holiday")]];
  PROP_LABEL = { Pow: T("Be/ki", "Power"), Mod: T("Mód", "Mode"), SetTem: T("Hőfok", "Temp"), WdSpd: T("Vent.", "Fan"), Tur: "Turbo",
    Quiet: T("Csendes", "Quiet"), SwhSlp: T("Alvás", "Sleep"), Health: "Health", Lig: T("Fény", "Light"), Blo: "X-fan", StHt: "8°C",
    SvSt: T("Takarék", "Eco"), SwUpDn: T("Lamella fel-le", "Louvre up-down"), SwingLfRig: T("Lamella b-j", "Louvre left-right"),
    Buzzer_ON_OFF: T("Csendes (hang ki)", "Silent (beep off)") };
}

/* ================================================================== segédek */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const NF = {};
const fmt = (v, d = 1) => (v == null || Number.isNaN(+v) ? "–" : (NF[d] ||= new Intl.NumberFormat(LOC, { minimumFractionDigits: d, maximumFractionDigits: d })).format(v));
const hhmm = (t) => new Date(t).toLocaleTimeString(LOC, { hour: "2-digit", minute: "2-digit" });
const cssVar = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const roomColor = (r) => cssVar(sv(r));
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const isoDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const watt = (w) => (w == null ? "–" : w >= 1000 ? `${fmt(w / 1000, 2)}<small>kW</small>` : `${fmt(w, 0)}<small>W</small>`);
const ft = (kwh) => (kwh == null || !energy ? "–" : `${fmt(kwh * energy.price_ft_per_kwh, energy.price_ft_per_kwh < 10 ? 2 : 0)} ${CURRENCY}`);
const mins = (t) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };

async function api(path, opts = {}) {
  const r = await fetch(path, { cache: "no-store", ...opts, headers: { "X-Lang": LANG, ...(opts.headers || {}) } });
  let body = null;
  try { body = await r.json(); } catch { /* üres */ }
  if (!r.ok) throw new Error((body && body.detail) || `HTTP ${r.status}`);
  return body;
}
let toastTimer;
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg; t.classList.add("show");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("show"), 2600);
}

/* ================================================================== állapot */
let state = null, energy = null, sched = null, forecast = null, history = null, daily = null, model = null;
let schedDraft = null;
let viewDay = new Date();
const pendingSet = {};

/* ================================================================== navigáció */
function buildTabs() {
  const html = TABS.map(([id, l, ic]) => `<button class="tab" data-tab="${id}" title="${l}" aria-label="${l}">${icon(ic, 24)}<span>${l}</span></button>`).join("");
  $(".tabbar").innerHTML = html; $(".tabs-top").innerHTML = html;
  $$(".tab").forEach((b) => b.addEventListener("click", () => { location.hash = b.dataset.tab; }));
}
function route() {
  const id = (location.hash || "#home").slice(1);
  const tab = TABS.find((t) => t[0] === id) || TABS[0];
  $$(".view").forEach((v) => (v.hidden = v.dataset.view !== tab[0]));
  $$(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab[0]));
  window.scrollTo(0, 0);
  if (tab[0] === "stats") { loadHistory(); loadDaily(); loadForecast(); loadMeter(); }
  if (tab[0] === "schedule") loadSchedule();
  if (tab[0] === "system") loadEvents();
}

/* ================================================================== áttekintés: energia */
function renderEnergy() {
  const el = $("#energy");
  if (!energy) { el.innerHTML = `<div class="muted">${T("Fogyasztás betöltése…", "Loading consumption…")}</div>`; return; }
  const t = energy.total, r = energy.rooms;
  const monthTot = t.last30d_kwh || 0;
  const est = `<span class="chip-est" title="${T("A klímák nem küldenek fogyasztási adatot – modellből becsült érték", "The ACs do not report consumption – value estimated from a model")}${energy.calibrated ? T(`, villanyóra-leolvasásokkal kalibrálva (×${fmt(energy.scale, 2)})`, `, calibrated with meter readings (×${fmt(energy.scale, 2)})`) : ""}">${energy.calibrated ? T("kalibrált", "calibrated") : T("becslés", "estimate")}</span>`;
  // a klímák közti megoszlás csempénként egy vékony kétszínű sávban (színek = klímakártyák színjelzései)
  el.title = energy.calibrated ? T(`Becsült értékek, villanyóra-leolvasásokkal kalibrálva (×${fmt(energy.scale, 2)})`, `Estimated values, calibrated with meter readings (×${fmt(energy.scale, 2)})`)
    : T("Becsült értékek – a klímák nem küldenek fogyasztási adatot", "Estimated values – the ACs do not report consumption");
  el.innerHTML = `
    <div class="energy-grid">
      <div class="e-tile"><div class="l"><span title="${T("Pillanatnyi teljesítmény", "Current power")}" aria-label="${T("Pillanatnyi teljesítmény", "Current power")}"><i class="live-dot"></i></span>${est}</div><div class="v" data-live="total">${fmtW(lastLive.total ?? liveNow() ?? t.now_w)}</div>
        <div class="f" id="now-ft">&nbsp;</div><div class="split-bar" id="now-split">${splitBar(liveSplit(), "W")}</div></div>
      <div class="e-tile"><div class="l" title="${T("Az utolsó 24 óra", "Last 24 hours")}">24h</div><div class="v">${fmt(t.last24h_kwh, 1)}<small>kWh</small></div><div class="f">${ft(t.last24h_kwh)}</div>
        <div class="split-bar">${splitBar(ROOMS.map((x) => r[x]?.last24h_kwh), "kWh")}</div></div>
      <div class="e-tile"><div class="l" title="${T("Az utolsó 30 nap", "Last 30 days")}">30d</div><div class="v">${fmt(monthTot, monthTot >= 100 ? 0 : 1)}<small>kWh</small></div><div class="f">${ft(monthTot)}</div>
        <div class="split-bar">${splitBar(ROOMS.map((x) => r[x]?.last30d_kwh), "kWh")}</div></div>
    </div>`;
}

function splitBar(values, unit) {
  const tot = values.reduce((a, v) => a + (v || 0), 0);
  if (!(tot > 0)) return "";
  return ROOMS.map((room, i) => {
    const v = values[i] || 0;
    if (v <= 0) return "";
    const txt = `${ROOM_LABEL[room]}: ${unit === "W" ? fmtW(v) : `${fmt(v, 1)} kWh`} (${fmt((100 * v) / tot, 0)}%)`;
    return `<span style="width:${(100 * v) / tot}%;background:var(${sv(room)})" title="${esc(txt)}" aria-label="${esc(txt)}"></span>`;
  }).join("");
}
const liveSplit = () => ROOMS.map((x) => { const s = state?.rooms?.[x]; return s?.online ? s.est_w : 0; });

/* ================================================================== áttekintés: időjárás */
function wxCondition(w) {
  // ikon + szöveg az előrejelzés aktuális órájából (felhőzet, csapadék-valószínűség) és a napkelte/-nyugtából
  const h = forecast?.hourly?.[0], d = forecast?.daily, now = Date.now();
  const night = d?.sunrise?.[0] && d?.sunset?.[0] ? now < Date.parse(d.sunrise[0] + "Z") || now > Date.parse(d.sunset[0] + "Z") : false;
  const cloud = h ? h[3] : null, pp = h ? h[4] : null;
  if (pp != null && pp >= 50) return w.temp_c <= 0.5 ? ["snow", T("havazás valószínű", "snow likely")] : ["rain", T("eső valószínű", "rain likely")];
  if (cloud != null && cloud >= 75) return ["cloud", T("borult", "overcast")];
  if (night) return ["moon", cloud != null && cloud >= 30 ? T("éjszaka, részben felhős", "night, partly cloudy") : T("derült éjszaka", "clear night")];
  if (cloud != null && cloud >= 30) return ["cloudsun", T("részben felhős", "partly cloudy")];
  return ["heat", T("napos", "sunny")];
}

function renderWeather() {
  const w = state?.weather, now = $("#wx-now"), strip = $("#wx-strip");
  if (!w) { now.hidden = strip.hidden = true; return; }
  const d = forecast?.daily;
  const [ic, cond] = wxCondition(w);
  now.hidden = strip.hidden = false;
  now.title = `${T("Kint", "Outdoor")} ${fmt(w.temp_c, 1)} °C, ${cond}${d ? ` · ${T("napkelte", "sunrise")} ${hhmm(d.sunrise[0] + "Z")}, ${T("napnyugta", "sunset")} ${hhmm(d.sunset[0] + "Z")}` : ""} · ${hhmm(w.ts_utc)} · Open-Meteo`;
  now.innerHTML = `${icon(ic, 22)}<b>${fmt(w.temp_c, 1)}°</b>`;
  const chip = (icn, val, title) => `<span class="wx-c" title="${esc(title)}" aria-label="${esc(title)}">${icon(icn, 14)}${val}</span>`;
  const items = [
    chip("dry", `${fmt(w.rh_pct, 0)}%`, T("Páratartalom", "Humidity")),
    chip("wind", `${fmt(w.wind_kmh, 0)} km/h`, T("Szél", "Wind")),
    chip("heat", `${fmt(w.shortwave_wm2, 0)} W/m²`, T("Napsugárzás", "Solar radiation")),
  ];
  if (d) {
    items.push(chip("minmax", `${fmt(d.temperature_2m_min[0], 0)}° / ${fmt(d.temperature_2m_max[0], 0)}°`, T("Mai minimum / maximum", "Today's min / max")));
    items.push(chip("sunrise", hhmm(d.sunrise[0] + "Z"), T("Napkelte", "Sunrise")));
    items.push(chip("sunset", hhmm(d.sunset[0] + "Z"), T("Napnyugta", "Sunset")));
  }
  strip.innerHTML = items.join("");
}

/* ================================================================== áttekintés: szobák */
function arcPath(cx, cy, r, a0, a1) {
  const p = (a) => [cx + r * Math.cos((a * Math.PI) / 180), cy + r * Math.sin((a * Math.PI) / 180)];
  const [x0, y0] = p(a0), [x1, y1] = p(a1);
  return `M${x0.toFixed(2)},${y0.toFixed(2)} A${r},${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1.toFixed(2)},${y1.toFixed(2)}`;
}
const angOf = (v) => 135 + (270 * (Math.max(TMIN, Math.min(TMAX, v)) - TMIN)) / (TMAX - TMIN);

function dialSVG(room, set, tin, mode, on, mini = false) {
  // mini: ugyanaz a tárcsa kicsiben (becsukott kártya) – vastagabb ív, nincs 16°/30° felirat
  const gid = `g-${room}${mini ? "-m" : ""}`;
  const sw = mini ? 22 : 14, mr = mini ? 13 : 7, ms = mini ? 7 : 3;
  const [c1, c2] = !on ? ["var(--neutral-ring)", "var(--neutral-ring)"] : mode === 4 ? ["var(--heat-2)", "var(--heat)"] : mode === 1 ? ["var(--cool-2)", "var(--cool)"] : ["var(--neutral-ring)", "var(--text-2)"];
  const track = arcPath(100, 100, 84, 135, 405);
  const prog = set != null ? arcPath(100, 100, 84, 135, Math.max(136, angOf(set))) : "";
  let marker = "";
  if (tin != null) {
    const a = (angOf(tin) * Math.PI) / 180;
    marker = `<circle cx="${100 + 84 * Math.cos(a)}" cy="${100 + 84 * Math.sin(a)}" r="${mr}" fill="var(--surface)" stroke="var(--text)" stroke-width="${ms}"/>`;
  }
  return `<svg viewBox="0 0 200 200" aria-hidden="true"><defs><linearGradient id="${gid}" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="${c1}"/><stop offset="1" stop-color="${c2}"/></linearGradient></defs>
    <path d="${track}" fill="none" stroke="var(--surface-3)" stroke-width="${sw}" stroke-linecap="round"/>
    ${prog ? `<path d="${prog}" fill="none" stroke="url(#${gid})" stroke-width="${sw}" stroke-linecap="round"/>` : ""}
    ${marker}
    ${mini ? "" : `<text x="42" y="182" font-size="11" fill="var(--text-3)" text-anchor="middle">${TMIN}°</text>
    <text x="158" y="182" font-size="11" fill="var(--text-3)" text-anchor="middle">${TMAX}°</text>`}</svg>`;
}

/* ================================================================== ma otthon vagyok / nem */
function renderPresence() {
  const el = $("#presence"), pr = state?.presence;
  if (!pr || !ROOMS.length) { el.hidden = true; return; }
  el.hidden = false;
  const away = pr.away, none = !pr.has_schedule;
  const hint = none
    ? (pr.holiday ? T(`Ma ünnepnap (${esc(pr.holiday)}) – nincs menetrend`, `Public holiday today (${esc(pr.holiday)}) – no schedule`)
      : pr.day_kind === "weekend" ? T("Ma hétvége – nincs menetrend", "Weekend today – no schedule") : T("Mára nincs menetrend", "No schedule for today"))
    : away ? T("A mai menetrend kimarad – éjfélkor magától visszaáll", "Today's schedule is skipped – resets at midnight") : T("A menetrend szerint fűt", "Heating follows the schedule");
  el.classList.toggle("away", away && !none);
  el.innerHTML = `
    <span class="pr-ic">${icon(away ? "away" : "home", 18)}</span>
    <div class="seg pr-seg" role="group" aria-label="${T("Ma otthon vagyok?", "Am I home today?")}">
      <button data-away="0" class="${away ? "" : "sel"}" aria-pressed="${!away}" ${none ? "disabled" : ""}>${T("Otthon vagyok", "I'm home")}</button>
      <button data-away="1" class="${away ? "sel" : ""}" aria-pressed="${away}" ${none ? "disabled" : ""}>${T("Nem vagyok otthon", "I'm away")}</button>
    </div>
    <span class="pr-hint muted">${hint}</span>`;
}
async function onPresenceClick(ev) {
  const b = ev.target.closest("button[data-away]");
  if (!b || b.disabled || b.classList.contains("sel")) return;
  const away = b.dataset.away === "1";
  try {
    state.presence = await api("/api/presence", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ away }) });
    renderPresence();
    toast(away ? T("Ma nem vagy otthon – a mai menetrend kimarad", "Away today – today's schedule is skipped") : T("Otthon vagy – a menetrend újra él", "You're home – the schedule is active again"));
    loadSchedule();
  } catch (e) { toast(`${T("Jelenlét", "Presence")}: ${e.message}`); }
}

function nextSchedText(room) {
  if (!sched?.config?.enabled || sched.away_today) return "";
  const n = sched.rooms?.[room]?.next?.[0];
  if (!n) return "";
  const d = new Date(n.start);
  const sameDay = isoDay(d) === isoDay(new Date());
  return `${sameDay ? "" : d.toLocaleDateString(LOC, { weekday: "short" }) + " "}${hhmm(d)} → ${n.temp}°`;
}

function renderRoom(room) {
  const host = $("#rooms");
  let c = host.querySelector(`[data-room="${room}"]`);
  if (!c) {
    // klímánként egy oszlop: kártya + közvetlenül alatta a napi fogyasztás csempéje
    // (becsukott kártya alá így rögtön felcsúszik a saját csempéje)
    const col = document.createElement("div");
    col.className = "room-col";
    c = document.createElement("article");
    c.className = "card room"; c.dataset.room = room;
    const u = document.createElement("article");
    u.className = "card usage"; u.dataset.usage = room;
    u.innerHTML = `<div class="usage-head"><span class="room-title"><span class="swatch" style="background:var(${sv(room)})"></span><b>${T("Mai fogyasztás", "Today's consumption")}</b></span>
      <span class="usage-sum"></span><span class="usage-w num"></span></div><div class="chart usage-chart"></div>`;
    col.append(c, u);
    host.append(col);
    ro.observe($(".usage-chart", u));
  }
  // nyitott legördülőt ne rajzoljunk újra
  if (c.contains(document.activeElement) && document.activeElement.tagName === "SELECT") return;
  const s = state.rooms[room], p = s.props || {}, on = !!p.Pow, mode = p.Mod;
  const pend = pendingSet[room];
  const set = pend ? pend.val : p.SetTem;
  const e = energy?.rooms?.[room] || {};
  const open = c.querySelector("details.more")?.open;
  const nxt = nextSchedText(room);
  c.classList.toggle("offline", !s.online);
  c.classList.toggle("pending", !!pend);
  const errs = [];
  if (!s.online) errs.push(T("A klíma nem válaszol – a vezérlés nem elérhető.", "The AC is not responding – control is unavailable."));
  if (p.AllErr) errs.push(`${T("Hibakód", "Error code")} (AllErr): ${p.AllErr}`);
  const collapsed = collapsedRooms.has(room);
  c.classList.toggle("collapsed", collapsed);
  c.parentElement?.classList.toggle("collapsed", collapsed);   // a mai fogyasztás csempéje vele együtt csukódik
  const uw = c.parentElement?.querySelector(".usage-w");      // becsukva a pillanatnyi fogyasztás a mai kWh alatt
  if (uw) {
    const dm0 = DEMAND[s.demand]?.[0];
    uw.innerHTML = !collapsed ? "" : on
      ? `<i class="live-dot" title="${T("Pillanatnyi teljesítmény", "Current power")}"></i><b data-live="${room}">${fmtW(lastLive[room] ?? s.est_w)}</b>${dm0 ? `<span class="muted"> · ${dm0}</span>` : ""}`
      : `<span class="muted">${T("készenlét", "standby")}</span>`;
  }
  if (collapsed) {
    // becsukva: egyetlen, csak olvasható összefoglaló sor (kattintásra kinyílik)
    const md = MODES.find((m) => m[0] === mode);
    const fanTxt = !on ? "–" : p.Tur ? "Turbo" : p.Quiet ? T("Csendes", "Quiet") : p.WdSpd ? String(p.WdSpd) : "Auto";
    c.innerHTML = `
      <button class="room-sum" data-act="collapse" aria-expanded="false" title="${T("Kinyitás", "Expand")}">
        <span class="rs-chev">${icon("chev", 18)}</span>
        <span class="rs-title"><span class="swatch" style="background:var(${sv(room)})"></span><b>${ROOM_LABEL[room]}</b>
          <span class="status-dot ${s.online ? "on" : "off"}"></span></span>
        <span class="rs-mode">${on && md ? `${icon(md[2], 15)}${md[1]}` : `${icon("power", 15)}${T("Kikapcsolva", "Off")}`}</span>
        <span class="rs-mid">
          <span class="rs-dial" title="${T("Beállított hőfok", "Setpoint")}">${dialSVG(room, set, s.temp_in, mode, on, true)}<b class="num">${on && set != null ? `${set}°` : "–"}</b></span>
          <span class="rs-in">
          <span class="rs-house num" title="${T("Benti hőmérséklet", "Indoor temperature")}"><svg viewBox="0 0 34 26" aria-hidden="true"><path class="hb" d="M6 11.2 17 3.6l11 7.6V22a2.5 2.5 0 0 1-2.5 2.5h-17A2.5 2.5 0 0 1 6 22z"/><path class="hr" d="M2.5 12.6 17 2.5l14.5 10.1"/></svg><b>${fmt(s.temp_in, 0)}°</b></span>
        <span class="rs-fan" title="${T("Ventilátor", "Fan")}: ${esc(fanTxt)}">${icon("fan", 11)}<span>${esc(fanTxt)}</span></span>
          </span>
        </span>
      </button>
      ${errs.length ? `<div class="err small-err">${esc(errs.join(" "))}</div>` : ""}`;
    return;
  }
  c.innerHTML = `
    <div class="room-head">
      <div class="room-title">
        <button class="collapse-btn" data-act="collapse" aria-expanded="true" aria-label="${T("Becsukás", "Collapse")}" title="${T("Becsukás", "Collapse")}">${icon("chev", 18)}</button>
        <span class="swatch" style="background:var(${sv(room)})"></span><h2>${ROOM_LABEL[room]}</h2>
        <span class="status-dot ${s.online ? "on" : "off"}" title="${s.online ? T("elérhető", "online") : T("nem válaszol", "not responding")}"></span>
        ${nxt ? `<span class="sched-chip" title="${T("Következő menetrend-váltás", "Next scheduled change")}">${icon("clock", 12)} ${nxt}</span>` : ""}</div>
      <button class="round power ${on ? "on" : ""}" data-act="power" aria-pressed="${on}" aria-label="${T("Be/ki", "Power")}">${icon("power", 22)}</button>
    </div>
    <div class="dial-wrap">
      <button class="step-btn" data-act="step" data-d="-1" ${on && set > TMIN ? "" : "disabled"} aria-label="${T("Hőfok le", "Temperature down")}">−</button>
      <div class="dial">${dialSVG(room, set, s.temp_in, mode, on)}
        <div class="dial-center">
          <div class="dial-set">${set ?? "–"}<sup>°</sup></div>
          <div class="dial-lbl">${on ? (MODES.find((m) => m[0] === mode)?.[1] || "") : T("kikapcsolva", "off")}</div>
          <div class="dial-in">${T("bent", "indoor")} <b>${fmt(s.temp_in, 0)}°</b></div>
        </div>
      </div>
      <button class="step-btn" data-act="step" data-d="1" ${on && set < TMAX ? "" : "disabled"} aria-label="${T("Hőfok fel", "Temperature up")}">+</button>
    </div>
    <div class="kpis">
      <div class="kpi" title="${DEMAND[s.demand]?.[1] || ""}"><span class="live-lbl">${s.online ? '<i class="live-dot"></i>' : ""}${on ? (DEMAND[s.demand]?.[0] || "") : T("ki", "off")}</span><b data-live="${room}">${on ? fmtW(lastLive[room] ?? s.est_w) : T("készenlét", "standby")}</b></div>
      <div class="kpi" title="${T("Az utolsó 24 óra", "Last 24 hours")}">24h<b>${fmt(e.last24h_kwh, 1)} kWh</b></div>
      <div class="kpi" title="${T("Az utolsó 30 nap", "Last 30 days")}">30d<b>${fmt(e.last30d_kwh, 1)} kWh</b></div>
    </div>
    <div class="sect"><span class="sect-lbl">${T("Üzemmód", "Mode")}</span>
      <div class="seg">${MODES.map(([v, l, ic]) => `<button data-act="mode" data-v="${v}" class="m${v} ${v === mode ? "sel" : ""}">${icon(ic, 20)}<span>${l}</span></button>`).join("")}</div></div>
    <div class="sect"><span class="sect-lbl">${T("Ventilátor", "Fan")}</span>
      <div class="seg fan">${FANS.map(([v, l]) => `<button data-act="fan" data-v="${v}" class="${v === p.WdSpd ? "sel" : ""}" ${on ? "" : "disabled"}>${l}</button>`).join("")}</div></div>
    <div class="sect"><span class="sect-lbl">${T("Funkciók", "Features")}</span>
      <div class="chips">${FEATURES.filter((f) => !f.onlyIfReported || p[f.key] != null).map((f) => {
        const act = f.invert ? p[f.key] === 0 : !!p[f.key], ok = !f.modes || f.modes.includes(mode);
        return `<button class="chip ${act ? "on" : ""}" data-act="feat" data-k="${f.key}" aria-pressed="${act}"${f.title ? ` title="${esc(f.title)}"` : ""} ${ok || act ? "" : "disabled"}>${icon(f.ic, 16)}${f.label}</button>`;
      }).join("")}</div></div>
    <details class="more" ${open ? "open" : ""}><summary>${T("Lamellák és részletek", "Louvres and details")}</summary>
      <div class="two">
        <label><span class="sect-lbl">${T("Fel-le", "Up-down")}</span><select data-act="ud">${UD.map((l, i) => `<option value="${i}" ${i === p.SwUpDn ? "selected" : ""}>${l}</option>`).join("")}</select></label>
        <label><span class="sect-lbl">${T("Bal-jobb", "Left-right")}</span><select data-act="lr">${LR.map((l, i) => `<option value="${i}" ${i === p.SwingLfRig ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      </div>
      <div class="kpis">
        <div class="kpi">${T("Bent–kint", "Indoor–outdoor")}<b>${state.weather && s.temp_in != null ? `${fmt(s.temp_in - state.weather.temp_c, 1)} K` : "–"}</b></div>
        <div class="kpi">COP (${T("becsl.", "est.")})<b>${on && mode === 4 && s.cop_est ? fmt(s.cop_est, 1) : "–"}</b></div>
        <div class="kpi">Wi-Fi<b>${p.rssi != null ? `${p.rssi} dBm` : "–"}</b></div>
        <div class="kpi" title="${T("CpsTem: a gép fűtésben ennyivel korrigálja a mért benti hőmérsékletet", "CpsTem: correction applied to the measured indoor temperature when heating")}">${T("Kompenzáció", "Compensation")}<b>${s.cpstem != null ? `${s.cpstem} K` : "–"}</b></div>
        <div class="kpi" title="${T("EnvTem: a kompenzált benti hőmérséklet", "EnvTem: the compensated indoor temperature")}">${T("Kompenzált bent", "Compensated indoor")}<b>${s.envtem_c != null ? `${fmt(s.envtem_c, 0)}°` : "–"}</b></div>
        <div class="kpi" title="${T("TemsSenOut – ellenőrzés alatt: lehet a kültéri egység érzékelője", "TemsSenOut – unverified: possibly the outdoor unit's sensor")}">${T("Kinti érzékelő?", "Outdoor sensor?")}<b>${s.out_sensor_c != null ? `${fmt(s.out_sensor_c, 0)}°` : "–"}</b></div>
        <div class="kpi">${T("Leolvasztás", "Defrost")}<b>${p.Defrost == null ? "–" : p.Defrost ? T("folyamatban", "in progress") : T("nincs", "no")}</b></div>
      </div>
    </details>
    ${errs.length ? `<div class="err">${esc(errs.join(" "))}</div>` : ""}`;
}

function onRoomClick(ev) {
  const b = ev.target.closest("[data-act]");
  const card = ev.target.closest("[data-room]");
  if (!b || !card || b.tagName === "SELECT") return;
  const room = card.dataset.room, p = state.rooms[room].props;
  switch (b.dataset.act) {
    case "collapse": {
      if (collapsedRooms.has(room)) collapsedRooms.delete(room); else collapsedRooms.add(room);
      saveCollapsed();
      renderRoom(room);
      renderUsage(room);
      $('[data-act="collapse"]', card)?.focus();
      return;
    }
    case "power": return send(room, { Pow: p.Pow ? 0 : 1 });
    case "step": return stepSet(room, +b.dataset.d);
    case "mode": return send(room, { Mod: +b.dataset.v });
    case "fan": return send(room, { WdSpd: +b.dataset.v });
    case "feat": {
      const f = FEATURES.find((x) => x.key === b.dataset.k);
      return send(room, { [f.key]: p[f.key] ? 0 : (f.on ?? 1) });
    }
  }
}
function onRoomChange(ev) {
  const s = ev.target.closest("select[data-act]"), card = ev.target.closest("[data-room]");
  if (!s || !card) return;
  s.blur();
  send(card.dataset.room, { [s.dataset.act === "ud" ? "SwUpDn" : "SwingLfRig"]: +s.value });
}

function stepSet(room, d) {
  const p = state.rooms[room].props;
  const val = Math.max(TMIN, Math.min(TMAX, (pendingSet[room]?.val ?? p.SetTem ?? 20) + d));
  clearTimeout(pendingSet[room]?.timer);
  pendingSet[room] = {
    val,
    timer: setTimeout(async () => {
      const v = pendingSet[room].val;
      delete pendingSet[room];
      await send(room, { SetTem: v });
    }, 900),
  };
  renderRoom(room);
}

async function send(room, props) {
  const c = $(`#rooms [data-room="${room}"]`);
  c?.classList.add("busy");
  try {
    const r = await api(`/api/rooms/${room}/set`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(props) });
    state.rooms[room].props = { ...state.rooms[room].props, ...r.props };
    toast(`${ROOM_LABEL[room]}: ${T("elküldve", "sent")} ✓`);
  } catch (e) {
    toast(`${ROOM_LABEL[room]}: ${e.message}`);
    await loadState();
  } finally {
    c?.classList.remove("busy");
    renderRoom(room);
  }
}

/* ================================================================== menetrend */
function tempColor(t) {
  // szekvenciális narancs skála 16 → 24 °C
  const a = [253, 231, 214], b = [196, 62, 12];
  const k = Math.max(0, Math.min(1, (t - 16) / 8));
  const c = a.map((x, i) => Math.round(x + (b[i] - x) * k));
  return { bg: `rgb(${c.join(",")})`, fg: k > 0.45 ? "#fff" : "#4a2412" };
}

// a szerver kódokat tárol (régebben magyar szöveget) -> a választott nyelven
function resultText(r) {
  if (r === "set" || r === "beállítva") return T("beállítva", "set");
  if (r === "skipped_not_heat" || r === "kihagyva: a gép nem fűtés módban van") return T("kihagyva: a gép nem fűtés módban van", "skipped: the unit is not in heat mode");
  return r || "";
}

function timelineHTML(rows, showNow) {
  if (!rows.length) return `<div class="muted small">${T("Nincs automatikus váltás – ezeken a napokon kézzel vezéreltek, a menetrend nem nyúl a klímához.", "No automatic changes – on these days the ACs are controlled manually; the schedule does not touch them.")}</div>`;
  const seg = [];
  const lastT = rows[rows.length - 1][1];
  let from = 0, temp = lastT;
  for (const [t, v] of rows) {
    const m = mins(t);
    if (m > from) seg.push([from, m, temp]);
    from = m; temp = v;
  }
  seg.push([from, 1440, temp]);
  const now = new Date(), nm = now.getHours() * 60 + now.getMinutes();
  return `<div class="timeline">
    <div class="tl-bar">${seg.map(([a, b, v]) => { const c = tempColor(v); return `<div style="flex:${b - a};background:${c.bg};color:${c.fg}" title="${String(Math.floor(a / 60)).padStart(2, "0")}:${String(a % 60).padStart(2, "0")}–${b === 1440 ? "24:00" : `${String(Math.floor(b / 60)).padStart(2, "0")}:${String(b % 60).padStart(2, "0")}`}: ${v} °C">${b - a >= 70 ? `${v}°` : ""}</div>`; }).join("")}</div>
    ${showNow ? `<div class="tl-now" style="left:calc(${(nm / 1440) * 100}% - 1px)"></div>` : ""}
    <div class="tl-axis"><span>0</span><span>6</span><span>12</span><span>18</span><span>24</span></div></div>`;
}

function renderSchedule() {
  if (!sched) return;
  const cfg = schedDraft || sched.config;
  const kindLbl = sched.today_kind === "workday" ? T("Munkanap", "Workday") : sched.holiday ? `${T("Ünnep", "Holiday")} · ${sched.holiday}` : T("Hétvége", "Weekend");
  const sw = (k, t, d) => `<div class="switch-row"><div><div class="t">${t}</div><div class="d">${d}</div></div>
    <label class="switch"><input type="checkbox" data-sk="${k}" ${cfg[k] ? "checked" : ""}><span></span></label></div>`;
  $("#sched-head").innerHTML = `
    <div class="card-head"><h2>${T("Fűtési menetrend", "Heating schedule")}</h2><span class="daytype">${icon("clock", 14)} ${T("Ma", "Today")}: ${esc(kindLbl)}</span></div>
    ${sw("enabled", T("Menetrend aktív", "Schedule active"), T("A váltási időpontokban beállítja a hőfokot. Kézi állítás a következő váltásig megmarad.", "Sets the temperature at each change time. A manual change lasts until the next change."))}
    ${sw("power_on", T("Váltáskor be is kapcsol", "Also power on at changes"), T("Kikapcsolva: kikapcsolt gépnek is elküldi a hőfokot, de nem kapcsolja be.", "When off: the temperature is still sent to a switched-off unit, but it is not turned on."))}
    ${sw("holidays_as_weekend", T("Ünnepnap = hétvége", "Public holiday = weekend"), `${T("Következő", "Next")}: ${sched.next_holidays.map(([d, n]) => `${LANG === "hu" ? `${d.slice(5).replace("-", ".")}.` : new Date(d + "T12:00").toLocaleDateString(LOC, { day: "numeric", month: "short" })} ${n}`).join(", ")}`)}
    <div class="switch-row"><div><div class="t">${T("Minden váltáskor", "At every change")}</div><div class="d">${T("Turbo, Csendes, Alvás: ki", "Turbo, Quiet, Sleep: off")}</div></div></div>
    <div class="two">
      <label><span class="sect-lbl">${T("Ventilátor", "Fan")}</span><select data-common="WdSpd">${FANS.map(([v, l]) => `<option value="${v}" ${v === cfg.common.WdSpd ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      <label><span class="sect-lbl">${T("Lamella fel-le", "Louvre up-down")}</span><select data-common="SwUpDn">${UD.map((l, i) => `<option value="${i}" ${i === cfg.common.SwUpDn ? "selected" : ""}>${l}</option>`).join("")}</select></label>
    </div>`;

  $("#sched-rooms").innerHTML = ROOMS.map((room) => {
    const info = sched.rooms[room] || {};
    const cur = info.current, nx = info.next?.[0], ap = info.applied;
    const rc = cfg.rooms[room] || { workday: [], weekend: [] };
    return `<article class="card" data-sroom="${room}">
      <div class="room-head"><div class="room-title"><span class="swatch" style="background:var(${sv(room)})"></span><h2>${ROOM_LABEL[room]}</h2></div></div>
      <div class="sched-status">
        ${cur ? `<span>${T("Most", "Now")}: <b>${cur.temp} °C</b> · ${T(`${hhmm(cur.start)} óta`, `since ${hhmm(cur.start)}`)}</span>` : ""}
        ${nx ? `<span>${T("Következő", "Next")}: <b>${new Date(nx.start).toLocaleDateString(LOC, { weekday: "short" })} ${hhmm(nx.start)} → ${nx.temp} °C</b></span>` : ""}
        ${ap ? `<span>${T("Utoljára", "Last")}: ${new Date(ap.at).toLocaleString(LOC, { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" })} · ${ap.temp} °C · ${esc(resultText(ap.result))}</span>` : ""}
      </div>
      ${KINDS.map(([k, l]) => `
        <div class="tl-title"><b>${l}</b><span class="muted small">${rc[k].length} ${T("váltás", rc[k].length === 1 ? "change" : "changes")}</span></div>
        ${timelineHTML(rc[k], k === sched.today_kind)}
        <div class="rows">${rc[k].map(([t, v], i) => `
          <div class="row" data-kind="${k}" data-i="${i}">
            <input type="time" value="${t}" data-f="time" aria-label="${T("Időpont", "Time")}">
            <div class="tstep"><button data-f="dec" aria-label="${T("Hidegebb", "Colder")}">−</button><span>${v}°</span><button data-f="inc" aria-label="${T("Melegebb", "Warmer")}">+</button></div>
            <button class="del" data-f="del" aria-label="${T("Törlés", "Delete")}">${icon("trash", 18)}</button>
          </div>`).join("")}</div>
        <button class="btn ghost small add-row" data-add="${k}">${icon("plus", 14)} ${T("Új váltás", "Add change")}</button>`).join("")}
    </article>`;
  }).join("");
  $("#savebar").hidden = !schedDraft;
}

function draft() {
  if (!schedDraft) schedDraft = JSON.parse(JSON.stringify(sched.config));
  return schedDraft;
}
function onSchedEvent(ev) {
  const t = ev.target;
  if (t.matches("input[data-sk], select[data-common]")) {
    if (ev.type !== "change") return;
    if (t.dataset.sk) draft()[t.dataset.sk] = t.checked;
    else draft().common[t.dataset.common] = +t.value;
    return renderSchedule();
  }
  const card = t.closest("[data-sroom]");
  if (!card) return;
  const room = card.dataset.sroom;
  const add = t.closest("[data-add]");
  if (add && ev.type === "click") {
    const rows = draft().rooms[room][add.dataset.add];
    const last = rows[rows.length - 1];
    let m = last ? Math.min(1439, mins(last[0]) + 60) : 360;
    while (rows.some((r) => mins(r[0]) === m)) m = (m + 1) % 1440;
    rows.push([`${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`, last ? last[1] : 20]);
    rows.sort((a, b) => mins(a[0]) - mins(b[0]));
    return renderSchedule();
  }
  const rowEl = t.closest(".row");
  const f = t.closest("[data-f]")?.dataset.f;
  if (!rowEl || !f) return;
  const rows = draft().rooms[room][rowEl.dataset.kind];
  const row = rows[+rowEl.dataset.i];
  if (f === "time" && ev.type === "change") {
    if (!t.value) return;
    if (rows.some((r) => r !== row && r[0] === t.value)) { toast(T("Ez az időpont már szerepel", "This time is already in the list")); return renderSchedule(); }
    row[0] = t.value;
    rows.sort((a, b) => mins(a[0]) - mins(b[0]));
  } else if (ev.type === "click" && f === "inc") row[1] = Math.min(TMAX, row[1] + 1);
  else if (ev.type === "click" && f === "dec") row[1] = Math.max(TMIN, row[1] - 1);
  else if (ev.type === "click" && f === "del") rows.splice(+rowEl.dataset.i, 1);
  else return;
  renderSchedule();
}
async function saveSchedule() {
  try {
    sched = await api("/api/schedule", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(schedDraft) });
    schedDraft = null;
    renderSchedule();
    ROOMS.forEach((r) => state && renderRoom(r));
    toast(T("Menetrend mentve ✓ – az aktuális sávot 20 mp-en belül alkalmazza", "Schedule saved ✓ – the current slot is applied within 20 s"));
  } catch (e) { toast(`${T("Mentés sikertelen", "Save failed")}: ${e.message}`); }
}

/* ================================================================== SVG grafikon */
function niceStep(range, target) {
  const raw = range / Math.max(1, target), mag = 10 ** Math.floor(Math.log10(raw));
  for (const m of [1, 2, 2.5, 5, 10]) if (raw <= m * mag) return m * mag;
  return 10 * mag;
}
function drawChart(el, cfg) {
  el._cfg = cfg;
  const W = el.clientWidth, H = el.clientHeight;
  if (!W || !H) return;
  // spark: tengely és rács nélküli mini grafikon (becsukott csempe)
  const m = cfg.spark ? { l: 1, r: 1, t: 3, b: 2 } : { l: 40, r: 10, t: cfg.yUnit ? 20 : 8, b: 22 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const bars = cfg.bars;
  const pts = bars ? cfg.totals.map((v, i) => [i, v]) : cfg.series.flatMap((s) => s.data.filter((d) => d[1] != null));
  if (!pts.length) { el.innerHTML = `<svg><text x="${W / 2}" y="${H / 2}" text-anchor="middle" fill="currentColor" opacity=".5" font-size="13">${T("nincs adat", "no data")}</text></svg>`; return; }
  let xMin = bars ? -0.5 : cfg.xMin ?? Math.min(...pts.map((d) => d[0]));
  let xMax = bars ? cfg.labels.length - 0.5 : cfg.xMax ?? Math.max(...pts.map((d) => d[0]));
  if (xMax === xMin) { xMin -= 1; xMax += 1; }
  let yMin = Math.min(...pts.map((d) => d[1])), yMax = Math.max(...pts.map((d) => d[1]));
  if (cfg.yMin0 || bars) yMin = Math.min(0, yMin);
  if (cfg.yMinSpan && yMax - yMin < cfg.yMinSpan) { if (cfg.yMin0 || bars) yMax = yMin + cfg.yMinSpan; else { const c = (yMax + yMin) / 2; yMin = c - cfg.yMinSpan / 2; yMax = c + cfg.yMinSpan / 2; } }
  const ys = niceStep(yMax - yMin || 1, Math.max(2, Math.round(ih / 45)));
  yMin = Math.floor(yMin / ys) * ys; yMax = Math.ceil(yMax / ys) * ys;
  if (yMax === yMin) yMax = yMin + ys;
  const X = (x) => m.l + ((x - xMin) / (xMax - xMin)) * iw;
  const Y = (y) => m.t + ih - ((y - yMin) / (yMax - yMin)) * ih;
  let g = "", ax = "";
  if (!cfg.spark) {
    for (let y = yMin; y <= yMax + 1e-9; y += ys) {
      g += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(y)}" y2="${Y(y)}"/>`;
      ax += `<text x="${m.l - 6}" y="${Y(y) + 4}" text-anchor="end">${fmt(y, ys < 1 ? 1 : 0)}</text>`;
    }
    if (cfg.yUnit) ax += `<text x="${m.l - 6}" y="10" text-anchor="end">${esc(cfg.yUnit)}</text>`;
  } else {
    g += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(yMin)}" y2="${Y(yMin)}"/>`;   // csak alapvonal
  }
  let marks = "";
  if (bars) {
    const n = cfg.labels.length, bw = Math.max(3, Math.min(28, (iw / n) * 0.7));
    const every = Math.ceil(n / Math.max(1, Math.floor(iw / 44)));
    cfg.labels.forEach((l, i) => {
      if ((n - 1 - i) % every === 0) ax += `<text x="${X(i)}" y="${H - 6}" text-anchor="middle">${esc(l)}</text>`;
      let acc = 0;
      cfg.series.forEach((s, si) => {
        const v = s.values[i] || 0;
        if (v <= 0) return;
        const y0 = Y(acc), y1 = Y(acc + v);
        const top = si === cfg.series.length - 1 || cfg.series.slice(si + 1).every((x) => !(x.values[i] > 0));
        const h = Math.max(0, y0 - y1 - (acc > 0 ? 2 : 0));
        const r = top ? Math.min(4, bw / 2, h) : 0;
        const x0 = X(i) - bw / 2, yt = y1;
        marks += r > 0
          ? `<path d="M${x0},${yt + h} V${yt + r} Q${x0},${yt} ${x0 + r},${yt} H${x0 + bw - r} Q${x0 + bw},${yt} ${x0 + bw},${yt + r} V${yt + h} Z" fill="${s.color}"/>`
          : `<rect x="${x0}" y="${yt}" width="${bw}" height="${h}" fill="${s.color}"/>`;
        acc += v;
      });
    });
  } else if (cfg.spark) {
    /* spark: nincs x-tengely felirat */
  } else if (cfg.xType === "time") {
    const span = (xMax - xMin) / 3600e3;
    const stepH = [1, 2, 3, 4, 6, 12].find((h) => (span / h) * 46 <= iw) || 24;
    const t0 = new Date(xMin); t0.setMinutes(0, 0, 0);
    for (let t = t0.getTime(); t <= xMax; t += 3600e3) {
      const d = new Date(t);
      if (t < xMin || d.getHours() % stepH) continue;
      const lbl = d.getHours() === 0 && span > 25 ? d.toLocaleDateString(LOC, { month: "2-digit", day: "2-digit" }) : `${String(d.getHours()).padStart(2, "0")}:00`;
      ax += `<text x="${X(t)}" y="${H - 6}" text-anchor="middle">${lbl}</text>`;
    }
  } else {
    const xs = niceStep(xMax - xMin, Math.max(2, Math.round(iw / 60)));
    for (let x = Math.ceil(xMin / xs) * xs; x <= xMax + 1e-9; x += xs) ax += `<text x="${X(x)}" y="${H - 6}" text-anchor="middle">${fmt(x, xs < 1 ? 1 : 0)}${cfg.xUnit || ""}</text>`;
  }
  if (!bars) for (const s of cfg.series) {
    if (s.scatter) {
      for (const d of s.data) if (d[1] != null) marks += `<circle cx="${X(d[0])}" cy="${Y(d[1])}" r="5" fill="${s.color}" stroke="var(--surface)" stroke-width="2"/>`;
      continue;
    }
    let dstr = "", prev = null, cur = null;
    const segs = [];
    for (const d of s.data) {
      if (d[1] == null) { prev = null; continue; }
      if (!prev || (cfg.gap && d[0] - prev[0] > cfg.gap)) { dstr += `M${X(d[0])},${Y(d[1])}`; cur = [d]; segs.push(cur); }
      else { dstr += s.step ? `H${X(d[0])}V${Y(d[1])}` : `L${X(d[0])},${Y(d[1])}`; cur.push(d); }
      prev = d;
    }
    if (s.area) {
      // szakaszonként külön zárt kitöltés, hogy adathiánynál ne kösse össze a szakaszokat
      const base = Y(Math.max(yMin, 0));
      for (const sg of segs) {
        const top = sg.map((d) => `L${X(d[0])},${Y(d[1])}`).join("");
        marks += `<path d="M${X(sg[0][0])},${base}${top}L${X(sg[sg.length - 1][0])},${base}Z" fill="${s.color}" opacity="${s.areaOpacity ?? 0.18}"/>`;
      }
    }
    marks += `<path d="${dstr}" fill="none" stroke="${s.color}" stroke-width="${s.width || 2}" stroke-linejoin="round" stroke-linecap="round" ${s.dash ? 'stroke-dasharray="5 4"' : ""}/>`;
    // egyetlen pontból álló szakasz (adathiány között) különben láthatatlan lenne
    for (const sg of segs) if (sg.length === 1 && !s.dash) marks += `<circle cx="${X(sg[0][0])}" cy="${Y(sg[0][1])}" r="2.5" fill="${s.color}"/>`;
  }
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(cfg.label || "")}">
    <g class="grid">${g}</g><g class="ax">${ax}</g>${marks}
    <line class="xhair" y1="${m.t}" y2="${m.t + ih}" x1="0" x2="0" visibility="hidden"/><g class="hl"></g>
    <rect x="${m.l}" y="${m.t}" width="${iw}" height="${ih}" fill="transparent" class="hit"/></svg><div class="tip" hidden></div>`;
  const svg = $("svg", el), tip = $(".tip", el), xh = $(".xhair", svg), hl = $(".hl", svg);
  const hide = () => { tip.hidden = true; xh.setAttribute("visibility", "hidden"); hl.innerHTML = ""; };
  const move = (ev) => {
    const r = svg.getBoundingClientRect(), px = ev.clientX - r.left, py = ev.clientY - r.top;
    let rows = [], tx = px, title = "";
    const yu = cfg.yUnit || "";
    if (bars) {
      const i = Math.round(xMin + ((px - m.l) / iw) * (xMax - xMin));
      if (i < 0 || i >= cfg.labels.length) return hide();
      title = cfg.titles ? cfg.titles[i] : cfg.labels[i];
      rows = cfg.series.map((s) => [s.color, s.label, `${fmt(s.values[i], cfg.yDec ?? 1)} ${yu}`]);
      rows.push(["transparent", T("Összesen", "Total"), `${fmt(cfg.totals[i], cfg.yDec ?? 1)} ${yu}`]);
      tx = X(i);
      const bw = Math.max(3, Math.min(28, (iw / cfg.labels.length) * 0.7));
      hl.innerHTML = `<rect x="${X(i) - bw / 2 - 3}" y="${m.t}" width="${bw + 6}" height="${ih}" fill="var(--text)" opacity=".05" rx="4"/>`;
    } else if (cfg.series.some((s) => s.scatter)) {
      let best = null;
      for (const s of cfg.series) for (const d of s.data) {
        if (d[1] == null) continue;
        const dd = Math.hypot(X(d[0]) - px, Y(d[1]) - py);
        if (dd < 24 && (!best || dd < best.dd)) best = { dd, s, d };
      }
      if (!best) return hide();
      title = cfg.pointTitle ? cfg.pointTitle(best.d) : "";
      rows = [[best.s.color, best.s.label, `${fmt(best.d[1], cfg.yDec ?? 1)} ${yu}`]];
      tx = X(best.d[0]);
      hl.innerHTML = `<circle cx="${X(best.d[0])}" cy="${Y(best.d[1])}" r="8" fill="none" stroke="${best.s.color}" stroke-width="2"/>`;
    } else {
      const xv = xMin + ((px - m.l) / iw) * (xMax - xMin);
      for (const s of cfg.series) {
        if (!s.data.length) continue;
        let lo = 0, hi = s.data.length - 1;
        while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (s.data[mid][0] < xv) lo = mid; else hi = mid; }
        const d = s.step ? s.data[s.data[hi][0] <= xv ? hi : lo] : Math.abs(s.data[lo][0] - xv) < Math.abs(s.data[hi][0] - xv) ? s.data[lo] : s.data[hi];
        rows.push([s.color, s.label, d[1] == null ? "–" : `${fmt(d[1], cfg.yDec ?? 1)} ${yu}`, s.dash]);
      }
      tx = X(Math.max(xMin, Math.min(xMax, xv)));
      title = new Date(xv).toLocaleString(LOC, { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
      xh.setAttribute("x1", tx); xh.setAttribute("x2", tx); xh.setAttribute("visibility", "visible");
    }
    tip.innerHTML = (title ? `<div class="muted">${esc(title)}</div>` : "") +
      rows.map(([c, l, v, dash]) => `<div class="r"><span class="sw" style="background:${c};${dash ? "opacity:.6" : ""}"></span>${esc(l)}: <b>${esc(v)}</b></div>`).join("");
    tip.hidden = false;
    const tw = tip.offsetWidth;
    tip.style.left = `${Math.min(W - tw, Math.max(0, tx + 12 + tw > W ? tx - tw - 12 : tx + 12))}px`;
    tip.style.top = `${Math.max(0, Math.min(H - tip.offsetHeight, py - 20))}px`;
  };
  const hit = $(".hit", svg);
  hit.addEventListener("pointermove", move); hit.addEventListener("pointerdown", move); hit.addEventListener("pointerleave", hide);
}
function legend(el, items) {
  el.innerHTML = items.map(([c, l, kind]) => `<span><i class="${kind || ""}" style="${kind === "dotm" || kind === "sq" ? `background:${c}` : `border-color:${c}`}"></i>${esc(l)}</span>`).join("");
}
// a fejléc magassága CSS-változóba (az áttekintés alsó igazításához)
new ResizeObserver(([e]) => document.documentElement.style.setProperty("--appbar-h", `${Math.round(e.target.getBoundingClientRect().height)}px`))
  .observe(document.querySelector(".appbar"));
const ro = new ResizeObserver((es) => es.forEach((e) => e.target._cfg && drawChart(e.target, e.target._cfg)));
$$(".chart").forEach((c) => ro.observe(c));

/* ================================================================== statisztika */
function renderHistory() {
  if (!history) return;
  const day = new Date(history.date + "T00:00:00"), x0 = day.getTime(), x1 = x0 + 864e5;
  $("#day-label").textContent = day.toLocaleDateString(LOC, { month: "short", day: "numeric", weekday: "short" });
  $("#day-next").disabled = isoDay(day) >= isoDay(new Date());
  const out = cssVar("--s-outdoor");
  const tS = [{ label: T("Kint", "Outdoor"), color: out, data: history.weather.map((w) => [Date.parse(w[0]), w[1]]) }], pS = [], leg = [[out, T("Kint", "Outdoor")]];
  for (const room of ROOMS) {
    const rows = history.rooms[room] || [], c = roomColor(room);
    tS.push({ label: `${ROOM_LABEL[room]} ${T("bent", "indoor")}`, color: c, data: rows.map((r) => [Date.parse(r[0]), r[1]]) });
    tS.push({ label: `${ROOM_LABEL[room]} ${T("beállított", "setpoint")}`, color: c, dash: true, step: true, width: 1.5, data: rows.map((r) => [Date.parse(r[0]), r[2]]) });
    pS.push({ label: ROOM_LABEL[room], color: c, data: rows.map((r) => [Date.parse(r[0]), r[5]]) });
    leg.push([c, `${ROOM_LABEL[room]} ${T("bent", "indoor")}`], [c, `${ROOM_LABEL[room]} ${T("beállított", "setpoint")}`, "dash"]);
  }
  legend($("#legend-temp"), leg);
  drawChart($("#chart-temp"), { series: tS, xType: "time", xMin: x0, xMax: x1, yUnit: "°C", gap: 5 * 60e3, yMinSpan: 6, label: T("Hőmérsékletek", "Temperatures") });
  drawChart($("#chart-power"), { series: pS, xType: "time", xMin: x0, xMax: x1, yUnit: "W", yMin0: true, yDec: 0, gap: 5 * 60e3, label: T("Becsült teljesítmény", "Estimated power") });
  drawChart($("#chart-sun"), { series: [{ label: T("Napsugárzás", "Solar radiation"), color: cssVar("--s-sun"), area: true, data: history.weather.map((w) => [Date.parse(w[0]), w[2]]) }],
    xType: "time", xMin: x0, xMax: x1, yUnit: "W/m²", yMin0: true, yDec: 0, yMinSpan: 100, label: T("Napsugárzás", "Solar radiation") });
}
function renderForecast() {
  if (!forecast) return;
  const e = forecast.est_next24h || {};
  $("#forecast-est").innerHTML = ROOMS.map((r) => {
    const x = e[r] || {};
    const basis = x.basis === "schedule" || x.basis === "menetrend" ? ` · ${T("menetrend", "schedule")}` : x.settem ? ` @ ${x.settem}°` : "";
    return `<div class="kpi">${ROOM_LABEL[r]} · 24 ${T("ó", "h")}${basis}<b>${x.kwh_24h == null ? T("nem fűt", "not heating") : `~${fmt(x.kwh_24h, 1)} kWh`}</b></div>`;
  }).join("") + `<div class="kpi">${T("Költség", "Cost")} · 24 ${T("ó", "h")}<b>~${ft(ROOMS.reduce((a, r) => a + (e[r]?.kwh_24h || 0), 0))}</b></div>`;
  drawChart($("#chart-fc"), { series: [{ label: T("Kint", "Outdoor"), color: cssVar("--s-outdoor"), data: forecast.hourly.map((h) => [Date.parse(h[0]), h[1]]) }], xType: "time", yUnit: "°C", yMinSpan: 4, label: T("Előrejelzés", "Forecast") });
}
function renderDaily() {
  if (!daily) return;
  const byDay = {};
  for (const r of daily) (byDay[r.nap] ||= {})[r.helyiseg] = r;
  const days = Object.keys(byDay).sort();
  // oszlopdiagram
  const labels = days.map((d) => (LANG === "hu" ? `${+d.slice(8)}.` : `${+d.slice(8)}`));
  const titles = days.map((d) => new Date(d + "T12:00").toLocaleDateString(LOC, { month: "short", day: "numeric", weekday: "short" }));
  const series = ROOMS.map((room) => ({ label: ROOM_LABEL[room], color: roomColor(room), values: days.map((d) => byDay[d][room]?.becsult_kwh_KALIBRALATLAN || 0) }));
  const totals = days.map((_, i) => series.reduce((a, s) => a + s.values[i], 0));
  legend($("#legend-bars"), ROOMS.map((r) => [roomColor(r), ROOM_LABEL[r], "sq"]));
  drawChart($("#chart-bars"), { bars: true, labels, titles, series, totals, yUnit: "kWh", label: T("Napi fogyasztás", "Daily consumption") });
  // táblázat
  let h = `<thead><tr><th>${T("Nap", "Day")}</th><th>${T("Kint", "Outdoor")}</th>`;
  for (const r of ROOMS) h += `<th>${ROOM_LABEL[r]}</th>`;
  h += `<th>${T("Össz.", "Total")}</th><th>${esc(CURRENCY)}</th></tr></thead><tbody>`;
  for (const d of [...days].reverse()) {
    const any = Object.values(byDay[d])[0];
    let tot = 0;
    h += `<tr><td>${LANG === "hu" ? `${d.slice(5).replace("-", ".")}.` : d.slice(5)}</td><td>${fmt(any.kint_atl_c, 1)}°</td>`;
    for (const r of ROOMS) { const x = byDay[d][r]; tot += x?.becsult_kwh_KALIBRALATLAN || 0; h += `<td>${x ? fmt(x.becsult_kwh_KALIBRALATLAN, 1) : "–"}</td>`; }
    h += `<td><b>${fmt(tot, 1)}</b></td><td>${ft(tot)}</td></tr>`;
  }
  $("#daily-table").innerHTML = h + "</tbody>";
  // szórás
  legend($("#legend-scatter"), ROOMS.map((r) => [roomColor(r), ROOM_LABEL[r], "dotm"]));
  drawChart($("#chart-scatter"), {
    series: ROOMS.map((room) => ({ label: ROOM_LABEL[room], color: roomColor(room), scatter: true,
      data: daily.filter((r) => r.helyiseg === room && r.lefedettseg_pct >= 50 && r.kint_atl_c != null).map((r) => [r.kint_atl_c, r.becsult_kwh_KALIBRALATLAN, r.nap]) })),
    xUnit: "°", yUnit: "kWh", yMin0: true, pointTitle: (d) => `${d[2]} · ${T("kint", "outdoor")} ${fmt(d[0], 1)}°`, label: T("kWh vs kinti hőmérséklet", "kWh vs outdoor temperature"),
  });
}

/* ================================================================== rendszer */
async function loadEvents() {
  try {
    const ev = await api("/api/events?limit=30");
    $("#events").innerHTML = ev.length ? ev.map((e) => {
      const p = JSON.parse(e.props_json);
      const txt = Object.entries(p).filter(([k]) => PROP_LABEL[k]).map(([k, v]) => `${PROP_LABEL[k]}=${v}`).join(", ");
      const src = e.source.startsWith("menetrend") ? T("menetrend", "schedule") : T("kézi", "manual");
      return `<li><span class="t">${new Date(e.ts_utc).toLocaleString(LOC, { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" })}</span>
        <b>${esc(ROOM_LABEL[e.room] || e.room)}</b><span class="src">${src}</span><span>${esc(txt)}</span>${e.ok ? "" : `<span class="bad">${T("nem nyugtázta", "not acknowledged")}</span>`}</li>`;
    }).join("") : `<li class="muted">${T("Még nem volt parancs.", "No commands yet.")}</li>`;
  } catch { /* nem kritikus */ }
}
function renderDevices() {
  if (!state) return;
  $("#devices").innerHTML = `<div class="dev-grid">${ROOMS.map((r) => {
    const s = state.rooms[r];
    const cloudTxt = (v) => (LANG === "hu" ? String(v || "").replace(/^cloud/, "felhő").replace("TLS gateway", "TLS-átjáró") : v);
    return `<dl><dt>${T("Helyiség", "Room")}</dt><dd><b>${ROOM_LABEL[r]}</b></dd><dt>${T("Állapot", "Status")}</dt><dd>${s.online ? T("elérhető", "online") : T("nem válaszol", "not responding")}</dd>
      <dt>IP</dt><dd>${esc(cloudTxt(s.ip))}</dd><dt>MAC</dt><dd>${esc(s.mac)}</dd><dt>Firmware</dt><dd>${esc(s.hid || "–")}</dd>
      <dt>${T("Titkosítás", "Encryption")}</dt><dd>${esc(cloudTxt(s.cipher) || "–")}</dd><dt>Wi-Fi</dt><dd>${s.props?.rssi != null ? `${s.props.rssi} dBm` : "–"}</dd>
      <dt>${T("Utolsó válasz", "Last response")}</dt><dd>${s.last_ok ? new Date(s.last_ok).toLocaleTimeString(LOC) : "–"}</dd></dl>`;
  }).join("")}</div>`;
  if (model) {
    const e = model.estimate;
    const copNow = state.weather ? fmt(e.cop_at_0c + e.cop_slope_per_k * state.weather.temp_c, 2) : "–";
    const ua = ROOMS.map((r) => `${esc(ROOM_LABEL[r])} ${e[r]?.ua_w_per_k ?? "–"} W/K`).join(", ");
    const price = `${energy ? fmt(energy.price_ft_per_kwh, energy.price_ft_per_kwh < 10 ? 2 : 0) : "–"} ${esc(CURRENCY)}/kWh`;
    $("#model-note").innerHTML = LANG === "hu" ? `A klímák nem küldenek fogyasztási adatot, ezért minden kWh és ${esc(CURRENCY)} érték <b>becslés</b>.<br><br>
      <b>Adatlap</b> (Gree platform, 3,81 kW fűtés): felvett teljesítmény ${fmt(e.min_input_w, 0)}–${fmt(e.max_input_w, 0)} W, névlegesen ${fmt(e.rated_input_w, 0)} W; COP +7 °C-on ≈ 3,85, −7 °C-on ≈ 2,5 (most ${copNow}).<br><br>
      <b>Tartási hőigény</b>: Q = UA·(beállított − kint), UA: ${ua} (alapterületből becsülve, settings.json).<br>
      <b>Üzemállapot</b> a bent − beállított különbségből: ≥ +2 K üresjárat (${fmt(e.idle_w, 0)} W) · +1 K részterhelés (${fmt(e.demand["1"] * 100, 0)}%) · 0 K tartás · −1 K felfűtés (${fmt(e.demand["-1"] * 100, 0)}%) · ≤ −2 K teljes (${fmt(e.max_input_w, 0)} W).<br>
      P = min(${fmt(e.max_input_w, 0)} W, f·Q / COP) + ${fmt(e.running_extra_w, 0)} W ventilátor; kikapcsolva ${fmt(e.standby_w, 0)} W.<br><br>
      Korlát: a TemSen egész fokos, és a beltéri egység tetején mér. A kandalló és a nap hatása az üzemállapoton keresztül jelenik meg. Ár: ${price}. Pontosítani a Statisztika lapon, villanyóra-leolvasásokkal lehet.`
      : `The ACs do not report their consumption, so every kWh and ${esc(CURRENCY)} value is an <b>estimate</b>.<br><br>
      <b>Datasheet</b> (Gree platform, 3.81 kW heating): input power ${fmt(e.min_input_w, 0)}–${fmt(e.max_input_w, 0)} W, rated ${fmt(e.rated_input_w, 0)} W; COP ≈ 3.85 at +7 °C, ≈ 2.5 at −7 °C (now ${copNow}).<br><br>
      <b>Holding heat demand</b>: Q = UA·(setpoint − outdoor), UA: ${ua} (estimated from floor area, settings.json).<br>
      <b>Operating state</b> from indoor − setpoint: ≥ +2 K idle (${fmt(e.idle_w, 0)} W) · +1 K part load (${fmt(e.demand["1"] * 100, 0)}%) · 0 K holding · −1 K warming up (${fmt(e.demand["-1"] * 100, 0)}%) · ≤ −2 K full (${fmt(e.max_input_w, 0)} W).<br>
      P = min(${fmt(e.max_input_w, 0)} W, f·Q / COP) + ${fmt(e.running_extra_w, 0)} W fan; off ${fmt(e.standby_w, 0)} W.<br><br>
      Limits: TemSen has 1-degree resolution and measures at the top of the indoor unit. Other heat sources (fireplace, sun) show up only through the operating state. Price: ${price}. Use meter readings on the Statistics tab to calibrate.`;
  }
}

/* ================================================================== élő érték + napi csempék */
const lastLive = {};   // room|"total" -> utoljára kirajzolt W (az animáció kezdőértéke)

// becsukott klímakártyák – csak ebben a böngészőben megjegyezve (kényelmi beállítás)
const collapsedRooms = (() => {
  try { return new Set(JSON.parse(localStorage.getItem("klimak.collapsed") || "[]")); } catch { return new Set(); }
})();
function saveCollapsed() {
  try { localStorage.setItem("klimak.collapsed", JSON.stringify([...collapsedRooms])); } catch { /* privát mód */ }
}
const fmtW = (w) => (w == null ? "–" : w >= 1000 ? `${fmt(w / 1000, 2)} kW` : `${fmt(w, 0)} W`);

function tweenLive(key, target) {
  const el = $(`[data-live="${key}"]`);
  if (!el || target == null) { if (target != null) lastLive[key] = target; return; }
  const from = lastLive[key] ?? target;
  lastLive[key] = target;
  if (from === target) { el.textContent = fmtW(target); return; }
  el.classList.remove("bump"); void el.offsetWidth; el.classList.add("bump");
  const t0 = performance.now(), dur = 700;
  const step = (t) => {
    const k = Math.min(1, (t - t0) / dur), e = 1 - (1 - k) ** 3;
    el.textContent = fmtW(from + (target - from) * e);
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function liveNow() {
  // pillanatnyi becslés a legfrissebb státuszból (a szerver 30 mp-enként kérdez le)
  if (!state) return null;
  const vals = ROOMS.map((r) => state.rooms[r]).filter((s) => s?.online && s.est_w != null).map((s) => s.est_w);
  return vals.length ? vals.reduce((a, b) => a + b, 0) : null;
}

function updateLive() {
  if (!state) return;
  ROOMS.forEach((r) => { const s = state.rooms[r]; if (s?.props?.Pow) tweenLive(r, s.est_w); });
  const tot = liveNow();
  tweenLive("total", tot);
  const ftEl = $("#now-ft");
  if (ftEl && tot != null && energy) ftEl.textContent = `~${fmt((tot / 1000) * energy.price_ft_per_kwh, energy.price_ft_per_kwh < 10 ? 2 : 0)} ${CURRENCY}/${T("óra", "h")}`;
  const sp = $("#now-split");
  if (sp) sp.innerHTML = splitBar(liveSplit(), "W");
}

let today = null;   // a mai /api/history válasz (a csempékhez)
function renderUsage(room) {
  const u = $(`[data-usage="${room}"]`);
  if (!u || !today) return;
  const rows = today.rooms[room] || [];
  // 5 perces átlagok (a percenkénti becslés zajos), kWh az összes percből
  const bins = new Map();
  let wh = 0;
  for (const r of rows) {
    if (r[5] == null) continue;
    wh += r[5] / 60;
    const t = Date.parse(r[0]), k = t - (t % 300e3);
    const b = bins.get(k) || [0, 0];
    b[0] += r[5]; b[1] += 1; bins.set(k, b);
  }
  const data = [...bins.entries()].sort((a, b) => a[0] - b[0]).map(([k, [s, n]]) => [k + 150e3, s / n]);
  const kwh = wh / 1000;
  const peak = data.reduce((m, d) => Math.max(m, d[1]), 0);
  const collapsed = collapsedRooms.has(room);
  $(".usage-sum", u).innerHTML = collapsed
    ? `<span class="muted">${T("Ma", "Today")}</span> <b>${fmt(kwh, 2)} kWh</b>`
    : `<b>${fmt(kwh, 2)} kWh</b> · ${ft(kwh)}${peak ? ` · ${T("csúcs", "peak")} ${fmtW(peak)}` : ""}`;
  const day = new Date(today.date + "T00:00:00").getTime();
  drawChart($(".usage-chart", u), {
    spark: collapsed,
    series: [{ label: ROOM_LABEL[room], color: roomColor(room), area: true, areaOpacity: 0.22, width: 1.75, data }],
    xType: "time", xMin: day, xMax: day + 864e5, yUnit: "W", yMin0: true, yDec: 0, yMinSpan: 200, gap: 15 * 60e3,
    label: T(`${ROOM_LABEL[room]} mai becsült teljesítménye`, `${ROOM_LABEL[room]} – today's estimated power`),
  });
}
async function loadToday() {
  try { today = await api(`/api/history?day=${isoDay(new Date())}`); ROOMS.forEach(renderUsage); } catch { /* nem kritikus */ }
}

/* ================================================================== villanyóra-kalibrálás */
let meter = null;
const localInput = (d) => {   // datetime-local mező értéke helyi időben
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
};
const dtShort = (t) => new Date(t).toLocaleString(LOC, { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });

function renderCalib() {
  const el = $("#calib");
  if (!meter) { el.innerHTML = `<div class="muted">${T("Kalibrálás betöltése…", "Loading calibration…")}</div>`; return; }
  if (el.contains(document.activeElement) && document.activeElement.matches("input, textarea")) return; // gépelés közben ne
  const cal = meter.calibration || {}, f = meter.fit || {}, sug = meter.base_suggestion;
  const last = meter.readings[0];
  const IV_MAX = 31, RD_MAX = 12;
  const ivAll = [...meter.intervals].reverse();
  const ivRows = ivAll.slice(0, IV_MAX).map((i) => {
    const other = i.model_kwh != null && f.scale != null ? i.measured_kwh - f.scale * i.model_kwh : null;
    return `<tr class="${i.usable ? "" : "muted"}"><td>${dtShort(i.from)} → ${dtShort(i.to)}</td><td>${fmt(i.days, 1)}</td>
      <td>${fmt(i.measured_kwh, 1)}</td><td>${fmt(i.per_day, 1)}</td><td>${fmt(i.model_kwh, 1)}</td><td>${other != null && i.usable ? fmt(other / i.days, 1) : "–"}</td>
      <td>${fmt(i.coverage * 100, 0)}%</td><td>${i.usable ? "✓" : esc(i.why || "")}</td></tr>`;
  }).join("");
  const rdItem = (r) => `<li><span class="t">${dtShort(r.ts_utc)}</span><b>${fmt(r.kwh, 2)} kWh</b><span class="muted">${esc(r.note || "")}</span>
        <button class="del" data-meter-del="${r.id}" aria-label="${T("Törlés", "Delete")}" style="margin-left:auto">${icon("trash", 16)}</button></li>`;
  const sugHtml = sug ? `<div class="calib-sug">
      <div><b>${T("Javasolt alapfogyasztás", "Suggested base consumption")}: ${fmt(sug.suggested_kwh_day, 1)} kWh/${T("nap", "day")}</b>
        <span class="muted">– ${T(`a legalacsonyabb havi átlag (${esc(sug.from_month)}), valószínűleg fűtés és hűtés nélküli hónap`, `the lowest monthly average (${esc(sug.from_month)}), probably a month without heating or cooling`)}</span></div>
      <div class="months">${sug.by_month.map((m) => `<span class="${m.month === sug.from_month ? "best" : ""}">${esc(m.month)} <b>${fmt(m.kwh_day, 1)}</b></span>`).join("")}</div>
      <button class="btn ghost small" data-base-take="${sug.suggested_kwh_day}">${T("Átvétel alapfogyasztásnak", "Use as base consumption")}</button>
    </div>` : "";
  el.innerHTML = `
    <div class="card-head"><h2>${T("Kalibrálás villanyórával", "Calibration with the electricity meter")}</h2>
      <span class="chip-est">${cal.applied ? `${T("kalibrálva", "calibrated")} · ×${fmt(cal.scale, 2)}` : T("nincs kalibrálva", "not calibrated")}</span></div>
    <p class="muted small">${T(`Olvasd le a villanyórát lehetőleg <b>minden nap ugyanabban az időben</b> (kWh, az 1.8.0 / összes fogyasztás). A szerver
      a mért fogyasztást összeveti a klímák modelljével, és illeszt egy korrekciós szorzót. A háztartás többi fogyasztását (hűtő, főzés…)
      alapfogyasztásként kezeli – ha ismered (pl. nyári számlából: havi kWh ÷ 30), add meg, így már 2 leolvasás is elég.`,
      `Read the electricity meter, ideally <b>at the same time every day</b> (kWh, register 1.8.0 / total import). The server
      compares the measured consumption with the AC model and fits a correction factor. The rest of the household (fridge, cooking…)
      is treated as base consumption – if you know it (e.g. from a summer bill: monthly kWh ÷ 30), enter it and 2 readings are enough.`)}</p>
    <form class="calib-form" id="meter-form">
      <label><span class="sect-lbl">${T("Időpont", "Time")}</span><input type="datetime-local" name="ts" value="${localInput(new Date())}" required></label>
      <label><span class="sect-lbl">${T("Óraállás (kWh)", "Meter reading (kWh)")}</span><input type="number" name="kwh" step="0.01" min="0" inputmode="decimal"
        placeholder="${last ? fmt(last.kwh, 1) : T("pl. 12345,6", "e.g. 12345.6")}" required></label>
      <label class="wide"><span class="sect-lbl">${T("Megjegyzés (nem kötelező)", "Note (optional)")}</span><input type="text" name="note" maxlength="200" placeholder="${T("pl. mosás volt", "e.g. laundry day")}"></label>
      <button class="btn primary" type="submit">${T("Rögzítés", "Save")}</button>
    </form>
    <form class="calib-form base" id="base-form">
      <label class="wide"><span class="sect-lbl">${T("Klímák nélküli átlagos fogyasztás (kWh/nap) – nem kötelező", "Average consumption without the ACs (kWh/day) – optional")}</span>
        <input type="number" name="base" step="0.1" min="0" max="100" inputmode="decimal" value="${cal.base_kwh_day_fixed ?? ""}" placeholder="${T("pl. 6,5", "e.g. 6.5")}"></label>
      <button class="btn ghost" type="submit">${T("Mentés", "Save")}</button>
    </form>
    ${sugHtml}
    <details class="more" ${meter.readings.length < 3 ? "open" : ""}><summary>${T("Korábbi leolvasások beillesztése (pl. Excelből)", "Paste earlier readings (e.g. from Excel)")}</summary>
      <p class="muted small">${T(`Soronként egy leolvasás: <b>dátum [időpont] ; óraállás [; megjegyzés]</b> – pontosvessző, tab vagy szóköz is jó.
        Időpont nélkül déli 12:00-nak veszi. Ha bármelyik sor hibás, semmit nem ment, és megmondja, melyik.`,
        `One reading per line: <b>date [time] ; reading [; note]</b> – semicolon, tab or space all work.
        Without a time, 12:00 noon is assumed. If any line is invalid, nothing is saved and you are told which line.`)}</p>
      <textarea id="bulk-text" rows="6" spellcheck="false" placeholder="${T("2026-06-01;10234,5&#10;2026.07.01. 08:15;10412,0;nyaralás előtt&#10;2026-08-01	10655", "2026-06-01;10234.5&#10;2026-07-01 08:15;10412.0;before holiday&#10;2026-08-01	10655")}"></textarea>
      <button class="btn primary small" data-bulk>${T("Importálás", "Import")}</button>
    </details>
    <div class="calib-fit ${f.ok ? "ok" : ""}">
      <div><b>${T("Illesztés", "Fit")}:</b> ${f.n} ${T("használható időszak", f.n === 1 ? "usable period" : "usable periods")} · ${esc(f.msg || "")}</div>
      ${f.scale != null ? `<div class="kpis">
        <div class="kpi">${T("Korrekciós szorzó", "Correction factor")}<b>×${fmt(f.scale, 2)}</b></div>
        <div class="kpi">${T("Alapfogyasztás", "Base consumption")}<b>${fmt(f.base_kwh_day, 1)} kWh/${T("nap", "day")}</b></div>
        <div class="kpi">${T("Illeszkedés", "Goodness of fit")}${f.r2 != null ? " (R²)" : ""}<b>${f.r2 != null ? fmt(f.r2, 2) : `±${fmt(f.rmse_kwh, 1)} kWh`}</b></div></div>` : ""}
      <div class="calib-actions">
        <button class="btn primary small" data-cal="apply" ${f.ok ? "" : "disabled"}>${T("Kalibráció alkalmazása", "Apply calibration")}</button>
        <button class="btn ghost small" data-cal="reset" ${cal.applied ? "" : "disabled"}>${T("Visszaállítás (×1)", "Reset (×1)")}</button>
        ${cal.applied ? `<span class="muted small">${T(`Élesítve: ${esc(cal.updated || "")}, ${cal.n} időszak alapján`, `Applied: ${esc(cal.updated || "")}, based on ${cal.n} periods`)}</span>` : ""}
      </div>
    </div>
    ${meter.intervals.length ? `<div class="table-wrap"><table>
      <thead><tr><th>${T("Időszak", "Period")}</th><th>${T("Nap", "Days")}</th><th>${T("Mért kWh", "Measured kWh")}</th><th>kWh/${T("nap", "day")}</th><th>${T("Modell klíma kWh", "Model AC kWh")}</th><th>${T("Egyéb kWh/nap", "Other kWh/day")}</th><th>${T("Adat", "Data")}</th><th></th></tr></thead>
      <tbody>${ivRows}</tbody></table></div>
      ${ivAll.length > IV_MAX ? `<p class="muted small">${T(`A legutóbbi ${IV_MAX} időszak látszik (összesen ${ivAll.length}).`, `Showing the latest ${IV_MAX} periods (${ivAll.length} in total).`)}</p>` : ""}` : ""}
    ${meter.readings.length ? `<h3>${T("Leolvasások", "Readings")} (${meter.readings.length})</h3><ul class="events">${meter.readings.slice(0, RD_MAX).map(rdItem).join("")}</ul>
      ${meter.readings.length > RD_MAX ? `<details class="more"><summary>${T("Régebbi leolvasások", "Older readings")} (${meter.readings.length - RD_MAX})</summary>
        <ul class="events">${meter.readings.slice(RD_MAX).map(rdItem).join("")}</ul></details>` : ""}` : ""}`;
}

async function loadMeter() { try { meter = await api("/api/meter"); renderCalib(); } catch (e) { toast(`${T("Kalibrálás", "Calibration")}: ${e.message}`); } }

async function onCalibEvent(ev) {
  const post = (url, body, method = "POST") => api(url, { method, headers: { "Content-Type": "application/json" }, body: body && JSON.stringify(body) });
  try {
    if (ev.type === "submit" && ev.target.id === "meter-form") {
      ev.preventDefault();
      const fd = new FormData(ev.target);
      const kwh = parseFloat(String(fd.get("kwh")).replace(",", "."));
      meter = await post("/api/meter", { ts: new Date(fd.get("ts")).toISOString(), kwh, note: fd.get("note") });
      document.activeElement?.blur(); renderCalib(); toast(T("Leolvasás rögzítve ✓", "Reading saved ✓"));
    } else if (ev.type === "submit" && ev.target.id === "base-form") {
      ev.preventDefault();
      const v = String(new FormData(ev.target).get("base")).replace(",", ".");
      meter = await post("/api/calibration", { action: "settings", base_kwh_day_fixed: v === "" ? null : parseFloat(v) });
      document.activeElement?.blur(); renderCalib(); toast(T("Alapfogyasztás mentve ✓", "Base consumption saved ✓"));
    } else if (ev.type === "click" && ev.target.closest("[data-cal]")) {
      const a = ev.target.closest("[data-cal]").dataset.cal;
      meter = await post("/api/calibration", { action: a });
      renderCalib(); toast(a === "apply" ? T("Kalibráció élesítve – a becslések újraszámolódnak ✓", "Calibration applied – estimates are recalculated ✓") : T("Kalibráció visszaállítva ✓", "Calibration reset ✓"));
      loadEnergy(); loadDaily(); loadHistory(); loadToday();
    } else if (ev.type === "click" && ev.target.closest("[data-bulk]")) {
      const text = $("#bulk-text").value;
      if (!text.trim()) return toast(T("Illeszd be a leolvasásokat", "Paste the readings first"));
      meter = await post("/api/meter/bulk", { text });
      document.activeElement?.blur(); renderCalib(); toast(T(`${meter.imported} leolvasás importálva ✓`, `${meter.imported} readings imported ✓`));
    } else if (ev.type === "click" && ev.target.closest("[data-base-take]")) {
      const v = parseFloat(ev.target.closest("[data-base-take]").dataset.baseTake);
      meter = await post("/api/calibration", { action: "settings", base_kwh_day_fixed: v });
      renderCalib(); toast(`${T("Alapfogyasztás", "Base consumption")}: ${fmt(v, 1)} kWh/${T("nap", "day")} ✓`);
    } else if (ev.type === "click" && ev.target.closest("[data-meter-del]")) {
      if (!confirm(T("Törlöd ezt a leolvasást?", "Delete this reading?"))) return;
      meter = await api(`/api/meter/${ev.target.closest("[data-meter-del]").dataset.meterDel}`, { method: "DELETE" });
      renderCalib();
    }
  } catch (e) { toast(e.message); }
}

/* ================================================================== betöltés */
async function loadState() {
  try {
    state = await api("/api/state");
    $("#home-label").textContent = state.home || T("Gree klímák", "Gree ACs");   // a Gree+ appban megadott home neve
    renderPresence();
    ROOMS.forEach(renderRoom);
    renderWeather(); renderDevices(); updateLive();
  } catch (e) { toast(`${T("Nincs kapcsolat a szerverrel", "No connection to the server")} (${e.message})`); }
}
async function loadEnergy() {
  try { energy = await api("/api/energy"); renderEnergy(); renderDevices(); if (state) ROOMS.forEach(renderRoom); updateLive(); }
  catch (e) { console.warn("energia", e); toast(`${T("Fogyasztás", "Consumption")}: ${e.message}`); }
}
async function loadSchedule() {
  try { sched = await api("/api/schedule"); if (!schedDraft) renderSchedule(); if (state) ROOMS.forEach(renderRoom); } catch (e) { toast(`${T("Menetrend", "Schedule")}: ${e.message}`); }
}
async function loadHistory() { try { history = await api(`/api/history?day=${isoDay(viewDay)}`); renderHistory(); } catch (e) { toast(`${T("Napi adat", "Daily data")}: ${e.message}`); } }
async function loadForecast() { try { forecast = await api("/api/forecast"); renderForecast(); renderWeather(); } catch { /* */ } }
async function loadDaily() { try { daily = await api("/api/daily?days=30"); renderDaily(); } catch { /* */ } }

/* ================================================================== indulás */
function setToday() {
  const d = new Date();
  const el = $("#today-label");
  el.textContent = d.toLocaleDateString(LOC, { month: "short", day: "numeric", weekday: "short" });   // pl. "dec. 6., V"
  el.title = d.toLocaleDateString(LOC, { year: "numeric", month: "long", day: "numeric", weekday: "long" });
}
// a statikus HTML szövegei: data-en / data-en-html / data-en-aria / data-en-title attribútumokból
function applyStaticText() {
  if (LANG !== "en") return;
  $$("[data-en]").forEach((el) => { el.textContent = el.dataset.en; });
  $$("[data-en-html]").forEach((el) => { el.innerHTML = el.dataset.enHtml; });
  $$("[data-en-aria]").forEach((el) => el.setAttribute("aria-label", el.dataset.enAria));
  $$("[data-en-title]").forEach((el) => el.setAttribute("title", el.dataset.enTitle));
}
function renderLangSwitch() {
  const el = $("#lang");
  el.innerHTML = `<div class="seg" role="group" aria-label="Nyelv / Language">
    <button data-lang="hu" class="${LANG === "hu" ? "sel" : ""}" aria-pressed="${LANG === "hu"}">Magyar</button>
    <button data-lang="en" class="${LANG === "en" ? "sel" : ""}" aria-pressed="${LANG === "en"}">English</button></div>`;
  el.onclick = (ev) => {
    const b = ev.target.closest("button[data-lang]");
    if (!b || b.dataset.lang === LANG) return;
    try { localStorage.setItem("acc.lang", b.dataset.lang); } catch { /* privát mód */ }
    location.reload();
  };
}

(async function init() {
  let cfg = null;
  try { cfg = await api("/api/config"); } catch (e) { /* lent jelezzük */ }
  pickLang(cfg?.language);
  initText(); applyStaticText(); renderLangSwitch();
  buildTabs(); setToday();
  const rooms = $("#rooms");
  rooms.addEventListener("click", onRoomClick);
  rooms.addEventListener("change", onRoomChange);
  const sv = $('[data-view="schedule"]');
  sv.addEventListener("click", onSchedEvent);
  sv.addEventListener("change", onSchedEvent);
  $("#sched-save").addEventListener("click", saveSchedule);
  $("#sched-discard").addEventListener("click", () => { schedDraft = null; renderSchedule(); });
  const cb = $("#calib");
  cb.addEventListener("submit", onCalibEvent);
  cb.addEventListener("click", onCalibEvent);
  $("#day-prev").addEventListener("click", () => { viewDay = new Date(viewDay.getTime() - 864e5); loadHistory(); });
  $("#day-next").addEventListener("click", () => { viewDay = new Date(viewDay.getTime() + 864e5); loadHistory(); });
  window.addEventListener("hashchange", route);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (state) ROOMS.forEach(renderRoom); ROOMS.forEach(renderUsage); renderHistory(); renderForecast(); renderDaily(); });

  if (cfg) {
    ROOMS = cfg.devices.map((d) => d.id);
    ROOM_LABEL = Object.fromEntries(cfg.devices.map((d) => [d.id, d.name]));
    CURRENCY = cfg.currency || "Ft";
  } else toast(T("Nincs kapcsolat a szerverrel", "No connection to the server"));
  if (cfg && !cfg.has_location) toast(T("Nincs megadva hely a settings.json-ban (location) – nincs időjárás és fogyasztásbecslés", "No location in settings.json (location) – no weather and no energy estimate"));
  if (!ROOMS.length) $("#rooms").innerHTML = `<article class="card muted">${T("Nincs beállított klíma – töltsd ki a <b>settings.json</b> fájlt (lásd README).", "No ACs configured – fill in <b>settings.json</b> (see the README).")}</article>`;
  $("#presence").addEventListener("click", onPresenceClick);
  model = await api("/api/model").catch(() => null);
  route();
  await loadState();
  loadEnergy(); loadSchedule(); loadForecast(); loadDaily(); loadToday();
  const vis = (v) => !document.hidden && !$(`[data-view="${v}"]`).hidden;
  setInterval(() => !document.hidden && loadState(), 10e3);   // élő "Most" érték
  setInterval(() => vis("home") && loadToday(), 60e3);         // napi csempék
  setInterval(() => !document.hidden && loadEnergy(), 60e3);
  setInterval(() => !document.hidden && !schedDraft && loadSchedule(), 60e3);
  setInterval(() => vis("stats") && isoDay(viewDay) === isoDay(new Date()) && loadHistory(), 120e3);
  setInterval(() => !document.hidden && loadForecast(), 30 * 60e3);
  setInterval(() => !document.hidden && loadDaily(), 10 * 60e3);
  setInterval(setToday, 60e3);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { loadState(); loadEnergy(); } });
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
})();
