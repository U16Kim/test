import { resolveInput, defaultComparisonSet } from "./select.js";
import { renderComparison, escapeHtml } from "./render.js";
import { buildRequestPayload, sendRequest } from "./request.js";
import { buildRows, drivers, sensitivity, sortRows } from "./analyze.js";
import { renderHero, renderChart, renderDrivers, renderSensitivity, renderLegend } from "./dashboard.js";

const $ = (id) => document.getElementById(id);
const state = { personaId: null, scenarioId: null, inputCode: null, extras: [], neighbors: true, baseline: null, target: null, mode: "diff", sort: "cheap", support: true };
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

const COMING_SOON = ["高齢者夫妻", "要介護者がいる世帯"];

function personaScenarios() {
  return data.compare.scenarios.filter((x) => x.persona_id === state.personaId);
}

function currentScenario() {
  const list = personaScenarios();
  return list.find((x) => x.scenario_id === state.scenarioId) ?? list[Math.min(1, list.length - 1)];
}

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
  const list = personaScenarios();
  const cur = currentScenario();
  const range = $("income-range");
  range.max = String(Math.max(0, list.length - 1));
  range.value = String(Math.max(0, list.indexOf(cur)));
  $("income-out").textContent = cur ? cur.label.replace("世帯年収", "") : "";
  range.setAttribute("aria-valuetext", cur ? cur.label : "");
  $("income-ticks").innerHTML = list.map((x) => `<span>${escapeHtml(x.label.replace("世帯年収", ""))}</span>`).join("");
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
  const scenario = currentScenario();
  if (!scenario) return;
  const c = compute();
  const codes = c.shown.map((m) => m.code);
  const baseCode = codes.includes(state.baseline) ? state.baseline : c.baselineCode;
  const rows = sortRows(buildRows(scenario, codes, baseCode, { support: state.support }), state.sort);
  const base = rows.find((r) => r.code === baseCode) ?? { code: baseCode, name: "", total: null, diff: null, parts: [] };
  let target = rows.find((r) => r.code === state.target && r.code !== baseCode);
  if (!target) {
    const cands = rows.filter((r) => r.code !== baseCode && r.diff != null);
    target = cands.sort((a, b) => a.diff - b.diff)[0] ?? rows.find((r) => r.code !== baseCode) ?? base;
  }
  const hero = $("hero");
  hero.innerHTML = renderHero({ base, target, scenario });
  countUp(hero.querySelector(".hero-num"));
  $("panel").hidden = false;
  $("chart").innerHTML = renderChart(rows, { baseCode, targetCode: target.code, mode: state.mode });
  $("legend").innerHTML = state.mode === "stack" ? renderLegend(base.parts) : "";
  $("chart-hint").textContent = state.mode === "stack"
    ? "棒の長さが年間の合計。色は項目の内訳。自治体をタップすると比べる相手が変わります。"
    : "中央の線が基準。左が安く、右が高い。自治体をタップすると比べる相手が変わります。";
  const mk = $("make-base");
  mk.hidden = target.code === baseCode;
  mk.textContent = `${target.name}を基準にして比べ直す`;
  mk.dataset.code = target.code;
  $("why").hidden = target.code === baseCode;
  if (target.code !== baseCode) {
    $("drivers").innerHTML = renderDrivers(drivers(target, base));
    $("sens").innerHTML = renderSensitivity(sensitivity(personaScenarios(), baseCode, target.code, { support: state.support }), scenario.label);
  }
  $("result").innerHTML = renderComparison({
    scenario, baselineCode: baseCode, shown: c.shown, unsupported: c.unsupported, note: c.note,
    generatedOn: data.compare.generated_on, officialUrls: data.officialUrls,
  });
  $("detail").hidden = false;
  $("add").hidden = false;
  state.baseline = baseCode; state.target = target.code;
  drawMap(scenario, c.shown, target.code);
}

function countUp(el) {
  if (!el) return;
  const end = Number(el.dataset.value), n = el.querySelector(".n");
  if (!n || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const final = n.textContent, t0 = performance.now();
  const step = (t) => {
    const k = Math.min(1, (t - t0) / 600), e = 1 - Math.pow(1 - k, 3);
    if (k < 1) { n.textContent = `${end < 0 ? "−" : "+"}${(Math.abs(end) * e / 10000).toFixed(1)}万`; requestAnimationFrame(step); }
    else n.textContent = final;
  };
  requestAnimationFrame(step);
}

function choose(muni, viaWard) {
  $("choices").textContent = "";
  state.inputCode = muni.code; state.extras = []; state.baseline = null; state.target = null;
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

function drawMap(scenario, shown, targetCode) {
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
    style: (f) => ({ color: f.properties.code === targetCode ? "#2446d6" : "#12313a", weight: f.properties.code === targetCode ? 3 : 1, fillOpacity: 0.65, fillColor: color(totals.get(f.properties.code)) }),
    onEachFeature: (f, l) => { l.bindTooltip(escapeHtml(f.properties.name)); l.on("click", () => { state.target = f.properties.code; refresh(); }); },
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
  $("income-range").addEventListener("input", (e) => {
    state.scenarioId = personaScenarios()[Number(e.target.value)]?.scenario_id ?? null; renderPersonaButtons(); refresh();
  });
  $("chart").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-code]");
    if (b) { state.target = b.dataset.code; refresh(); }
  });
  for (const b of document.querySelectorAll("[data-mode]")) b.addEventListener("click", () => {
    state.mode = b.dataset.mode;
    for (const x of document.querySelectorAll("[data-mode]")) x.setAttribute("aria-pressed", String(x === b));
    refresh();
  });
  for (const b of document.querySelectorAll("[data-sort]")) b.addEventListener("click", () => {
    state.sort = b.dataset.sort;
    for (const x of document.querySelectorAll("[data-sort]")) x.setAttribute("aria-pressed", String(x === b));
    refresh();
  });
  $("make-base").addEventListener("click", (e) => { state.baseline = e.currentTarget.dataset.code; state.target = null; refresh(); });
  $("support").addEventListener("change", (e) => { state.support = e.target.checked; refresh(); });
  $("neighbors").addEventListener("change", (e) => { state.neighbors = e.target.checked; refresh(); });
}
main();
