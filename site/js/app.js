import { resolveInput, defaultComparisonSet } from "./select.js";
import { renderComparison, escapeHtml } from "./render.js";
import { buildRequestPayload, sendRequest } from "./request.js";

const $ = (id) => document.getElementById(id);
const state = { personaId: null, scenarioId: null, inputCode: null, extras: [], neighbors: true };
let data, config, byCode, map, layer;
const requested = new Set();

async function load() {
  const get = async (n) => (await fetch(n)).json();
  const [compare, munis, adjacency, boundaries, officialUrls, cfg] = await Promise.all([
    get("data/compare.json"), get("data/municipalities.json"), get("data/adjacency.json"),
    get("data/boundaries.json"), get("data/official_urls.json"), get("config.json").catch(() => ({})),
  ]);
  data = { compare, munis, adjacency, boundaries, officialUrls };
  config = cfg;
  byCode = new Map(munis.map((m) => [m.code, m]));
}

function setMessage(text, link) {
  const el = $("message");
  el.textContent = text;
  if (link) {
    el.append(" ");
    const a = document.createElement("a");
    a.href = link; a.target = "_blank"; a.rel = "noopener"; a.textContent = "公式サイトを見る";
    el.append(a);
  }
}

function personas() {
  const seen = new Map();
  for (const s of data.compare.scenarios) if (!seen.has(s.persona_id)) seen.set(s.persona_id, s);
  return [...seen.values()];
}

const COMING_SOON = ["大学受験生がいる家庭", "高齢者夫妻", "要介護者がいる世帯"];

function renderPersonaButtons() {
  const box = $("persona");
  box.textContent = "";
  for (const s of personas()) {
    const b = document.createElement("button");
    b.type = "button"; b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", String(s.persona_id === state.personaId));
    b.textContent = s.persona_label;
    b.addEventListener("click", () => { state.personaId = s.persona_id; state.scenarioId = null; renderPersonaButtons(); refresh(); });
    box.append(b);
  }
  for (const label of COMING_SOON) {
    const b = document.createElement("button");
    b.type = "button"; b.disabled = true; b.textContent = `${label}（準備中）`;
    box.append(b);
  }
  const inc = $("income");
  inc.textContent = "";
  for (const s of data.compare.scenarios.filter((x) => x.persona_id === state.personaId)) {
    const b = document.createElement("button");
    b.type = "button"; b.setAttribute("role", "radio");
    const on = (state.scenarioId ?? data.compare.scenarios.find((x) => x.persona_id === state.personaId)?.scenario_id) === s.scenario_id;
    b.setAttribute("aria-checked", String(on));
    b.textContent = s.label;
    b.addEventListener("click", () => { state.scenarioId = s.scenario_id; renderPersonaButtons(); refresh(); });
    inc.append(b);
  }
}

function compute() {
  const self = byCode.get(state.inputCode);
  let { shown, unsupported, note } = state.neighbors
    ? defaultComparisonSet(state.inputCode, data.adjacency, data.munis)
    : { shown: self && self.collected ? [self] : [], unsupported: [], note: "ok" };
  for (const c of state.extras) {
    const m = byCode.get(c);
    if (m && m.collected && !shown.some((x) => x.code === c)) shown = [...shown, m];
  }
  return { shown, unsupported, note, baselineCode: shown[0]?.code ?? state.inputCode };
}

function refresh() {
  if (!state.inputCode) return;
  const scenario = state.scenarioId
    ? data.compare.scenarios.find((s) => s.scenario_id === state.scenarioId)
    : data.compare.scenarios.find((s) => s.persona_id === state.personaId);
  if (!scenario) return;
  const c = compute();
  $("result").innerHTML = renderComparison({
    scenario, baselineCode: c.baselineCode, shown: c.shown, unsupported: c.unsupported, note: c.note,
    generatedOn: data.compare.generated_on, officialUrls: data.officialUrls,
  });
  $("add").hidden = false;
  drawMap(scenario, c.shown);
}

function choose(muni, viaWard) {
  $("choices").textContent = "";
  state.inputCode = muni.code; state.extras = [];
  if (!muni.collected) {
    setMessage(`「${muni.name}」はまだ比較できません（未対応）。ご要望として名前だけ記録します。`, data.officialUrls[muni.code]);
    if (!requested.has(muni.code)) {
      requested.add(muni.code);
      sendRequest(buildRequestPayload(muni, new Date().toISOString().slice(0, 10)), config.requestEndpoint ?? "", undefined, config.requestFields ?? null);
    }
  } else {
    setMessage(viaWard ? `政令指定都市は、市全体で比べています（${muni.name}）。` : "");
  }
  refresh();
}

function onSearch(e) {
  e.preventDefault();
  const r = resolveInput($("q").value, data.munis);
  $("choices").textContent = "";
  if (r.kind === "exact") return choose(r.muni, r.viaWard);
  if (r.kind === "notfound") return setMessage("その名前の自治体が見つかりませんでした。市区町村名で入れてください。");
  setMessage("同じ名前の自治体があります。選んでください。");
  for (const m of r.candidates) {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = `${m.pref} ${m.name}`;
    b.addEventListener("click", () => choose(m));
    $("choices").append(b);
  }
}

function onAdd(e) {
  e.preventDefault();
  const r = resolveInput($("q2").value, data.munis);
  if (r.kind !== "exact") return setMessage("追加する自治体は、名前を正確に入れてください。");
  if (!r.muni.collected) return setMessage(`「${r.muni.name}」はまだ比較できません（未対応）。`, data.officialUrls[r.muni.code]);
  if (!state.extras.includes(r.muni.code)) state.extras.push(r.muni.code);
  $("q2").value = ""; setMessage("");
  refresh();
}

function drawMap(scenario, shown) {
  if (!window.L) { $("map").hidden = true; $("map-fallback").hidden = false; return; }
  if (!map) { map = L.map("map", { zoomControl: true }); }
  if (layer) layer.remove();
  const totals = new Map(scenario.rows.map((r) => [r.muni_code, r.total_yen]));
  const codes = new Set(shown.map((m) => m.code));
  const vals = shown.map((m) => totals.get(m.code)).filter((v) => v != null);
  const lo = Math.min(...vals), hi = Math.max(...vals);
  const color = (v) => {
    if (v == null) return "#9aa5a3";
    const t = hi === lo ? 0.5 : (v - lo) / (hi - lo);
    return `hsl(${Math.round(160 - 150 * t)}, 60%, 45%)`;
  };
  layer = L.geoJSON(data.boundaries, {
    filter: (f) => codes.has(f.properties.code),
    style: (f) => ({ color: "#12313a", weight: 1, fillOpacity: 0.65, fillColor: color(totals.get(f.properties.code)) }),
    onEachFeature: (f, l) => l.bindTooltip(escapeHtml(f.properties.name)),
  }).addTo(map);
  if (layer.getBounds().isValid()) map.fitBounds(layer.getBounds());
  if (!map._tiles) {
    map._tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",
      { attribution: "© OpenStreetMap contributors", maxZoom: 15 }).addTo(map);
  }
}

async function main() {
  try { await load(); } catch (e) { setMessage("データを読み込めませんでした。時間をおいて、もう一度お試しください。"); return; }
  $("checked-on").textContent = data.compare.generated_on;
  state.personaId = personas()[0]?.persona_id ?? null;
  renderPersonaButtons();
  const list = $("muni-list");
  for (const m of data.munis.filter((x) => x.collected)) {
    const o = document.createElement("option"); o.value = m.name; list.append(o);
  }
  $("search").addEventListener("submit", onSearch);
  $("add").addEventListener("submit", onAdd);
  $("neighbors").addEventListener("change", (e) => { state.neighbors = e.target.checked; refresh(); });
}
main();
