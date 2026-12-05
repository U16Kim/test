// 比較結果をHTML文字列にする純粋な関数。外から来る文字列は必ず escapeHtml を通す。

export const DISCLAIMER = "モデル世帯の試算です。実際の金額は世帯の状況により異なります。";

export function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

export function formatYen(n) {
  if (Math.abs(n) >= 10000) {
    const man = Math.round((n / 10000) * 10) / 10;
    return `${man}万円`;
  }
  return `${n.toLocaleString("en-US")}円`;
}

const safeUrl = (u) => (/^https?:\/\//.test(u ?? "") ? u : "");

function diffText(row, baseRow) {
  if (!baseRow || baseRow.total_yen == null || row.total_yen == null) return "";
  if (row.muni_code === baseRow.muni_code) return "基準";
  const d = row.total_yen - baseRow.total_yen;
  if (d === 0) return "±0円";
  return (d > 0 ? "+" : "") + formatYen(d);
}

function cellHtml(item, cell) {
  if (!cell || cell.status !== "confirmed") return `<span class="unconfirmed">未確認</span>`;
  const value = item.kind === "amount" ? formatYen(cell.amount_yen) : escapeHtml(cell.text);
  const url = safeUrl(cell.source_url);
  const src = url
    ? ` <a class="src" href="${escapeHtml(url)}" rel="noopener" target="_blank">出典（${escapeHtml(cell.fiscal_year)}年度・確認日${escapeHtml(cell.checked_on)}）</a>`
    : "";
  return `${value}${src}`;
}

export function renderComparison(model) {
  const { scenario, baselineCode, shown, unsupported, note, generatedOn, officialUrls } = model;
  const rowByCode = new Map(scenario.rows.map((r) => [r.muni_code, r]));
  const baseRow = rowByCode.get(baselineCode);
  const rows = shown.map((m) => rowByCode.get(m.code) ?? { muni_code: m.code, name: m.name, total_yen: null, cells: {} });

  const cards = rows.map((row) => {
    const total = row.total_yen == null ? "—（一部未確認）" : formatYen(row.total_yen);
    const items = scenario.items.map((it) =>
      `<li><span class="item-label">${escapeHtml(it.label)}</span><span class="item-value">${cellHtml(it, row.cells[it.item_id])}</span></li>`).join("");
    return `<article class="card" data-muni="${escapeHtml(row.muni_code)}" data-diff="${escapeHtml(diffText(row, baseRow))}">
<h3>${escapeHtml(row.name)}</h3><p class="total">${total}</p><p class="diff">${escapeHtml(diffText(row, baseRow))}</p><ul class="items">${items}</ul></article>`;
  }).join("\n");

  const ranked = rows.filter((r) => r.total_yen != null).sort((a, b) => a.total_yen - b.total_yen);
  const ranking = ranked.length
    ? `<ol class="ranking">${ranked.map((r, i) => `<li data-rank="${i + 1}" data-muni="${escapeHtml(r.muni_code)}">${escapeHtml(r.name)} ${formatYen(r.total_yen)}</li>`).join("")}</ol>`
    : "";

  const notes = {
    "no-neighbors": "隣接する自治体がありません。",
    "no-collected-neighbors": "周辺に比較できる収集済み自治体がありません。",
  };
  const noteHtml = notes[note] ? `<p class="note">${notes[note]}</p>` : "";

  const unsup = unsupported.length
    ? `<ul class="unsupported">${unsupported.map((m) => {
        const u = safeUrl(officialUrls[m.code]);
        const link = u ? ` <a class="unsupported-link" href="${escapeHtml(u)}" rel="noopener" target="_blank">公式サイト</a>` : "";
        return `<li>${escapeHtml(m.name)}：未対応${link}</li>`;
      }).join("")}</ul>`
    : "";

  return `<section class="comparison">
<h2>${escapeHtml(scenario.persona_label)}（${escapeHtml(scenario.label)}）</h2>
${noteHtml}
${cards}
${ranking}
${unsup}
<p class="disclaimer">${DISCLAIMER}（確認日：${escapeHtml(generatedOn)}）</p>
</section>`;
}
