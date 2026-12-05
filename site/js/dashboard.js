// 分析画面のHTMLを作る純粋な関数。外から来る文字列は必ず escapeHtml を通す。
import { escapeHtml, formatYen } from "./render.js";

export const PART_COLORS = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)"];

export const man = (n) => `${(Math.round((Math.abs(n) / 10000) * 10) / 10).toFixed(1)}万`;
export const signedMan = (n) => (n === 0 ? "±0" : `${n < 0 ? "−" : "+"}${man(n)}`);

export function renderHero({ base, target, scenario }) {
  const head = `${escapeHtml(scenario.persona_label)}・${escapeHtml(scenario.label)}`;
  if (!target || target.code === base.code) {
    return `<p class="hero-lead">${head}</p><p class="hero-empty">下のグラフで、比べたい自治体をタップしてください。</p>`;
  }
  if (target.diff == null) {
    return `<p class="hero-lead">${escapeHtml(base.name)}に住むより、${escapeHtml(target.name)}に住むと</p>
<p class="hero-empty">一部の項目が未確認のため、差額は出せません。</p>`;
  }
  const cls = target.diff < 0 ? "less" : target.diff > 0 ? "more" : "";
  return `<p class="hero-lead">${escapeHtml(base.name)}に住むより、${escapeHtml(target.name)}に住むと</p>
<p class="hero-num ${cls}" data-value="${target.diff}"><span class="n">${signedMan(target.diff)}</span><small>円／年</small></p>
<p class="hero-sub">${head}の合計（${formatYen(base.total)}→${formatYen(target.total)}）</p>`;
}

export function renderChart(rows, { baseCode, targetCode, mode }) {
  const diffs = rows.map((r) => Math.abs(r.diff ?? 0));
  const maxDiff = Math.max(1, ...diffs);
  const maxTotal = Math.max(1, ...rows.map((r) => r.total ?? 0));
  const body = rows.map((r) => {
    const isBase = r.code === baseCode;
    const cls = ["row", isBase ? "is-base" : "", r.code === targetCode ? "is-target" : ""].join(" ");
    const sub = isBase ? `<small>基準${r.supportGap ? "・助成未確認" : ""}</small>` : "";
    let track, val;
    if (mode === "stack") {
      const segs = r.parts.filter((p) => p.yen != null && p.yen > 0).map((p, i) =>
        `<i style="width:${(p.yen / maxTotal) * 100}%;background:${PART_COLORS[r.parts.indexOf(p) % 4]}" title="${escapeHtml(p.label)}"></i>`).join("");
      track = `<div class="track stack">${segs}</div>`;
      val = r.total == null ? `<span class="val unconf">未確認あり</span>` : `<span class="val">${man(r.total)}</span>`;
    } else {
      const w = r.diff == null ? 0 : (Math.abs(r.diff) / maxDiff) * 48;
      const side = r.diff == null || r.diff === 0 ? "" : r.diff < 0 ? `style="right:50%;width:${w}%" data-side="less"` : `style="left:50%;width:${w}%" data-side="more"`;
      track = `<div class="track diverge">${side ? `<span class="bar" ${side}></span>` : ""}</div>`;
      if (isBase) val = `<span class="val">${man(r.total ?? 0)}</span>`;
      else if (r.diff == null) val = `<span class="val unconf">未確認あり</span>`;
      else val = `<span class="val ${r.diff < 0 ? "less" : r.diff > 0 ? "more" : ""}">${signedMan(r.diff)}${r.supportGap ? '<small class="gap">助成未確認</small>' : ""}</span>`;
    }
    return `<li><button type="button" class="${cls}" data-code="${escapeHtml(r.code)}" aria-pressed="${r.code === targetCode}">
<span class="nm">${escapeHtml(r.name)}${sub}</span>${track}${val}</button></li>`;
  }).join("");
  return `<ul class="chart" data-mode="${escapeHtml(mode)}">${body}</ul>`;
}

export function renderDrivers(list) {
  const known = list.filter((d) => d.delta != null);
  const max = Math.max(1, ...known.map((d) => Math.abs(d.delta)));
  const li = list.map((d) => {
    if (d.delta == null) return `<li><span>${escapeHtml(d.label)}</span><span class="track diverge"></span><span class="val unconf">未確認</span></li>`;
    const w = (Math.abs(d.delta) / max) * 48;
    const bar = d.delta === 0 ? "" : `<span class="bar" data-side="${d.delta < 0 ? "less" : "more"}" style="${d.delta < 0 ? "right" : "left"}:50%;width:${w}%"></span>`;
    return `<li><span>${escapeHtml(d.label)}</span><span class="track diverge">${bar}</span><span class="val ${d.delta < 0 ? "less" : d.delta > 0 ? "more" : ""}">${signedMan(d.delta)}</span></li>`;
  }).join("");
  return `<ul class="drivers">${li}</ul>`;
}

export function renderSensitivity(points, activeLabel) {
  const vals = points.map((p) => p.delta).filter((v) => v != null);
  if (vals.length < 2) return `<p class="note">年収ごとの差は、未確認の項目があるため出せません。</p>`;
  const W = 300, H = 96, padX = 34, padY = 18;
  const lo = Math.min(0, ...vals), hi = Math.max(0, ...vals), span = hi - lo || 1;
  const x = (i) => padX + (i * (W - padX * 2)) / Math.max(1, points.length - 1);
  const y = (v) => padY + ((hi - v) / span) * (H - padY * 2);
  const pts = points.map((p, i) => (p.delta == null ? null : [x(i), y(p.delta)]));
  const path = pts.filter(Boolean).map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  const dots = points.map((p, i) => pts[i]
    ? `<circle cx="${pts[i][0].toFixed(1)}" cy="${pts[i][1].toFixed(1)}" r="${p.label === activeLabel ? 6 : 4}" class="${p.label === activeLabel ? "on" : ""}"/>
<text x="${pts[i][0].toFixed(1)}" y="${(pts[i][1] - 10).toFixed(1)}" text-anchor="middle">${signedMan(p.delta)}</text>` : "").join("");
  const labels = points.map((p, i) => `<text x="${x(i)}" y="${H - 2}" text-anchor="middle" class="ax">${escapeHtml(p.label.replace("世帯年収", ""))}</text>`).join("");
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="年収ごとの差額の推移" class="sens"><line x1="${padX - 10}" x2="${W - padX + 10}" y1="${y(0)}" y2="${y(0)}" class="zero"/><path d="${path}"/>${dots}${labels}</svg>`;
}

export function renderLegend(parts) {
  return `<ul class="legend">${parts.map((p, i) => `<li><i style="background:${PART_COLORS[i % 4]}"></i>${escapeHtml(p.label)}</li>`).join("")}</ul>`;
}
