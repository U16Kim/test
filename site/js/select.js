// 入力の解決と、周辺自治体の既定表示を決める（画面に依存しない純粋な関数）

const SUFFIXES = ["市", "区", "町", "村"];

export function normalizeName(s) {
  return String(s ?? "")
    .normalize("NFKC")
    .replace(/\s+/g, "")
    .replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60));
}

export function resolveInput(query, munis) {
  const q = normalizeName(query);
  if (!q) return { kind: "notfound" };

  // 政令市の区名つき入力（例: 横浜市中央区）は、市に解決する
  for (const m of munis) {
    const city = normalizeName(m.name);
    if (m.wards && q.startsWith(city) && q.length > city.length) {
      const rest = q.slice(city.length);
      if (m.wards.some((w) => normalizeName(w) === rest)) {
        return { kind: "exact", muni: m, viaWard: true };
      }
    }
  }

  let hits = munis.filter((m) => normalizeName(m.name) === q);
  if (!hits.length) {
    // 末尾の市区町村を省いた入力（例: 世田谷）
    hits = munis.filter((m) => SUFFIXES.some((s) => normalizeName(m.name) === q + s));
  }
  if (hits.length === 1) return { kind: "exact", muni: hits[0] };
  if (hits.length > 1) return { kind: "ambiguous", candidates: hits };
  return { kind: "notfound" };
}

export function defaultComparisonSet(code, adjacency, munis, cap = 6) {
  const byCode = new Map(munis.map((m) => [m.code, m]));
  const self = byCode.get(code);
  const neighbors = [...(adjacency[code] ?? [])]
    .sort((a, b) => b.shared_m - a.shared_m)
    .map((n) => byCode.get(n.code))
    .filter(Boolean);

  const collected = neighbors.filter((m) => m.collected);
  const unsupported = neighbors.filter((m) => !m.collected);
  const head = self && self.collected ? [self] : [];
  const shown = [...head, ...collected].slice(0, cap);

  let note = "ok";
  if (neighbors.length === 0) note = "no-neighbors";
  else if (collected.length === 0) note = "no-collected-neighbors";
  return { shown, unsupported, note };
}
