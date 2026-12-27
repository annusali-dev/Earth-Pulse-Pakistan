const $ = (id) => document.getElementById(id);
const esc = (v) => (v === null || v === undefined) ? "-" :
  String(v).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const num = (v, d = 1) => (v === null || v === undefined) ? "-" : Number(v).toFixed(d);
const when = (v) => v ? new Date(v).toLocaleString() : "-";
const lvl = (text) => text ? `<span class="lvl ${esc(text)}">${esc(text)}</span>` : "-";

async function getJSON(url) {
  const reply = await fetch(url);
  if (!reply.ok) throw new Error(`HTTP ${reply.status}`);
  return reply.json();
}
function table(headers, rows) {
  if (!rows.length) return '<p class="muted">No records yet.</p>';
  return `<table><tr>${headers.map((h) => `<th>${h}</th>`).join("")}</tr>` +
    rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("") + "</table>";
}
const card = (value, label, extra = "") => `<div class="card"><b>${value}</b><small>${label}</small>${extra}</div>`;

// each loader returns HTML; show() adds the error state
async function show(id, loader) {
  try { $(id).innerHTML = await loader(); }
  catch (e) { $(id).innerHTML = `<p class="error">Could not load this section (${esc(e.message)}).</p>`; }
}

let summaryCache = null;
async function loadSummary() { summaryCache = await getJSON("/api/summary"); return summaryCache; }

function overview(s) {
  const c = s.counts;
  $("last-update").textContent = s.latest_update ? "Latest data: " + when(s.latest_update) : "No data stored yet";
  return card(c.fires, "fire hotspots") + card(c.earthquakes, "earthquakes") + card(c.disasters, "disaster alerts") +
    card(c.weather, "weather observations") + card(c.air_quality, "air-quality observations");
}
function weather(s) {
  if (!s.latest_weather.length) return '<p class="muted">No weather data yet.</p>';
  return s.latest_weather.map((w) => card(num(w.temperature_c) + " C", esc(w.city),
    `<small>feels ${num(w.feels_like_c)} C, humidity ${num(w.humidity, 0)}%</small>` +
    `<small>${num(w.pressure, 0)} hPa, wind ${num(w.wind_speed_ms)} m/s</small><small>${esc(w.weather_description)}</small>`)).join("");
}
function air(s) {
  const bad = s.latest_air_quality.filter((a) => a.aqi >= 4);
  $("aq-alerts").innerHTML = bad.map((a) => `<div class="alert">Air quality alert: ${esc(a.city)} is ${esc(a.aqi_level)}</div>`).join("");
  if (!s.latest_air_quality.length) return '<p class="muted">No air-quality data yet.</p>';
  return s.latest_air_quality.map((a) => card(esc(a.aqi), esc(a.city) + " " + lvl(a.aqi_level),
    `<small>PM2.5 ${num(a.pm25)} / PM10 ${num(a.pm10)}</small><small>CO ${num(a.co, 0)} NO2 ${num(a.no2)} SO2 ${num(a.so2)} O3 ${num(a.o3)}</small>`)).join("");
}
async function loadFires() {
  const d = await getJSON("/api/fires?limit=15");
  return table(["Time", "Latitude", "Longitude", "Brightness", "Confidence", "FRP"],
    d.items.map((r) => [when(r.acquisition_time), num(r.latitude, 3), num(r.longitude, 3), num(r.brightness), esc(r.confidence), num(r.frp)]));
}
async function loadQuakes() {
  const d = await getJSON("/api/earthquakes?limit=15");
  return table(["Time", "Magnitude", "Depth km", "Location", "Latitude", "Longitude"],
    d.items.map((r) => [when(r.occurred_at), num(r.magnitude), num(r.depth_km), esc(r.location), num(r.latitude, 2), num(r.longitude, 2)]));
}
async function loadDisasters() {
  const d = await getJSON("/api/disasters?limit=15");
  return table(["Type", "Level", "Event", "Country", "Start", "Description"],
    d.items.map((r) => [esc(r.disaster_type), lvl(r.alert_level), esc(r.event_name), esc(r.country), when(r.start_time), `<span class="desc">${esc(r.description)}</span>`]));
}
async function loadSystem() {
  const [sys, svc] = await Promise.all([getJSON("/api/system"), getJSON("/health/services")]);
  const b = sys.batches || {};
  const ing = (sys.latest_ingestion || []).map((i) => `${esc(i.source)}: ${esc(i.status)}`).join(", ") || "-";
  return card(svc.postgres, "PostgreSQL") + card(svc.rabbitmq, "RabbitMQ") + card(svc.redis, "Redis") +
    card(esc(sys.queue_depth), "queue depth") + card(esc(sys.dlq_count), "dead-letter queue") +
    card(esc(sys.active_workers_last_10_min), "workers active (10 min)") + card(esc(b.done || 0), "batches done") +
    card(esc(sys.processing_errors_last_hour), "retries/failures (1 h)") + card(esc(sys.websocket_clients), "live clients") +
    `<div class="card"><small>Latest ingestion</small>${ing}</div>`;
}

async function loadSummarySections() {
  try {
    const s = await loadSummary();
    $("overview").innerHTML = overview(s); $("weather").innerHTML = weather(s); $("air").innerHTML = air(s);
  } catch (e) {
    for (const id of ["overview", "weather", "air"]) $(id).innerHTML = `<p class="error">Could not load (${esc(e.message)}).</p>`;
  }
}
const loaders = {
  summary: loadSummarySections,
  fires: () => show("fires", loadFires), earthquakes: () => show("earthquakes", loadQuakes),
  disasters: () => show("disasters", loadDisasters), system: () => show("system", loadSystem),
};
function loadAll() { Object.values(loaders).forEach((f) => f()); }

// debounce: many messages in a burst cause one reload of that section
const timers = {};
function refresh(name) { clearTimeout(timers[name]); timers[name] = setTimeout(loaders[name], 800); }

const CHANNEL_SECTIONS = {
  "earthpulse.fires": ["fires", "summary"], "earthpulse.earthquakes": ["earthquakes", "summary"],
  "earthpulse.disasters": ["disasters", "summary"], "earthpulse.weather": ["summary"],
  "earthpulse.air_quality": ["summary"], "earthpulse.system": ["system"],
};
function addActivity(msg) {
  const e = msg.event || {};
  const text = msg.channel === "earthpulse.system"
    ? `system: ${e.event}${e.source ? " (" + e.source + ", " + e.stored + " stored, " + e.rejected + " rejected)" : ""}`
    : `${e.category}: ${e.update_type} ${e.record_id}`;
  const li = document.createElement("li");
  li.textContent = new Date().toLocaleTimeString() + "  " + text;   // textContent: safe
  const feed = $("activity");
  if (feed.firstChild && feed.firstChild.classList.contains("muted")) feed.innerHTML = "";
  feed.prepend(li);
  while (feed.children.length > 40) feed.removeChild(feed.lastChild);
}

loadAll();
setInterval(() => refresh("system"), 10000);
connectLive(
  (msg) => { addActivity(msg); (CHANNEL_SECTIONS[msg.channel] || []).forEach(refresh); },
  (on) => { const p = $("ws-status"); p.textContent = on ? "live" : "reconnecting..."; p.className = "pill " + (on ? "on" : "off"); },
  loadAll,
);
