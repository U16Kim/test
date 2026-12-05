// 比較データの分析用の純粋関数（画面に依存しない）。
// 差額は「基準の自治体との差」。負が安い（支援が大きい）。未確認は null のまま扱い、0 に丸めない。

const amountItems = (scenario) => scenario.items.filter((i) => i.kind === "amount");

export function buildRows(scenario, codes, baselineCode) {
  const byCode = new Map(scenario.rows.map((r) => [r.muni_code, r]));
  const base = byCode.get(baselineCode);
  return codes.map((code) => {
    const r = byCode.get(code);
    const total = r?.total_yen ?? null;
    const parts = amountItems(scenario).map((it) => {
      const c = r?.cells?.[it.item_id];
      return { id: it.item_id, label: it.label.replace(/（.*?）/g, ""), yen: c && c.status === "confirmed" ? c.amount_yen : null };
    });
    const diff = total == null || base?.total_yen == null ? null : total - base.total_yen;
    return { code, name: r?.name ?? code, total, diff, parts };
  });
}

export function drivers(row, baseRow) {
  const out = row.parts.map((p, i) => {
    const b = baseRow.parts[i]?.yen;
    return { id: p.id, label: p.label, delta: p.yen == null || b == null ? null : p.yen - b };
  });
  const key = (d) => (d.delta == null ? -1 : Math.abs(d.delta));
  return out.sort((a, b) => key(b) - key(a));
}

export function sensitivity(scenarios, codeA, codeB) {
  return scenarios.map((sc) => {
    const get = (c) => sc.rows.find((r) => r.muni_code === c)?.total_yen ?? null;
    const a = get(codeA), b = get(codeB);
    return { label: sc.label, delta: a == null || b == null ? null : b - a };
  });
}

export function sortRows(rows, mode) {
  const sign = mode === "dear" ? -1 : 1;
  return [...rows].sort((a, b) => {
    if (a.total == null && b.total == null) return 0;
    if (a.total == null) return 1;
    if (b.total == null) return -1;
    return sign * (a.total - b.total);
  });
}
