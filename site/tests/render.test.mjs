import test from "node:test";
import assert from "node:assert/strict";
import { escapeHtml, formatYen, renderComparison } from "../js/render.js";

const cell = (amount) => ({ status: "confirmed", amount_yen: amount, text: "", note: "", source_url: "https://example.jp/a", fiscal_year: "2026", checked_on: "2026-12-01" });
const unconf = { status: "unconfirmed", amount_yen: null, text: "", note: "", source_url: "", fiscal_year: "", checked_on: "" };
const scenario = {
  scenario_id: "s1", persona_id: "toddler", persona_label: "幼児がいる家庭", label: "3歳と0歳",
  items: [{ item_id: "tax", label: "住民税", kind: "amount" }],
  rows: [
    { muni_code: "A", name: "甲市", total_yen: 600000, cells: { tax: cell(600000) } },
    { muni_code: "B", name: "乙区", total_yen: 650000, cells: { tax: cell(650000) } },
    { muni_code: "C", name: "丙町", total_yen: null, cells: { tax: unconf } },
    { muni_code: "X", name: "<img src=x onerror=alert(1)>", total_yen: 500000, cells: { tax: cell(500000) } },
  ],
};
const M = (code, name) => ({ code, name, pref: "p", collected: true });
const base = (over = {}) => ({
  scenario, baselineCode: "A", shown: [M("A", "甲市"), M("B", "乙区"), M("C", "丙町")],
  unsupported: [], note: "ok", generatedOn: "2026-12-05", officialUrls: {}, ...over,
});

test("escapeHtml は < > & \" ' を変換する", () => {
  assert.equal(escapeHtml(`<>&"'`), "&lt;&gt;&amp;&quot;&#39;");
});

test("formatYen は万円単位と円単位を使い分ける", () => {
  assert.equal(formatYen(650000), "65万円");
  assert.equal(formatYen(-50000), "-5万円");
  assert.equal(formatYen(8000), "8,000円");
  assert.equal(formatYen(125000), "12.5万円");
});

test("自治体名の <img src=x onerror=alert(1)> は出力に生のまま現れない", () => {
  const html = renderComparison(base({ shown: [M("A", "甲市"), M("X", "<img src=x onerror=alert(1)>")] }));
  assert.ok(!html.includes("<img src=x"));
  assert.ok(html.includes("&lt;img src=x onerror=alert(1)&gt;"));
});

test("total_yen が null の行は「—（一部未確認）」と表示され、年間差額の欄は空", () => {
  const html = renderComparison(base());
  assert.ok(html.includes("—（一部未確認）"));
  assert.ok(html.includes('data-muni="C"'));
  assert.match(html, /data-muni="C"[\s\S]*?data-diff=""/);
});

test("年間差額は 基準自治体の total との差で、基準の行は「基準」と表示", () => {
  const html = renderComparison(base());
  assert.match(html, /data-muni="A"[\s\S]*?data-diff="基準"/);
  assert.match(html, /data-muni="B"[\s\S]*?data-diff="\+5万円"/);
});

test("total が null の行はランキング順に含まれない", () => {
  const html = renderComparison(base());
  const ranks = [...html.matchAll(/data-rank="(\d+)" data-muni="(\w+)"/g)].map((m) => m[2]);
  assert.deepEqual(ranks, ["A", "B"]);
});

test("unsupported の自治体は「未対応」と名前を出し、officialUrls があればリンク、なければリンクなし", () => {
  const html = renderComparison(base({
    unsupported: [M("U1", "丁市"), M("U2", "戊市")],
    officialUrls: { U1: "https://u1.example.jp/" },
  }));
  assert.ok(html.includes("丁市") && html.includes("戊市") && html.includes("未対応"));
  assert.ok(html.includes('href="https://u1.example.jp/"'));
  assert.ok(!html.includes('u2.example'));
  assert.equal((html.match(/class="unsupported-link"/g) || []).length, 1);
});

test("出力にはモデル世帯の試算である旨の免責文と generatedOn の確認日が含まれる", () => {
  const html = renderComparison(base());
  assert.ok(html.includes("モデル世帯の試算です。実際の金額は世帯の状況により異なります。"));
  assert.ok(html.includes("2026-12-05"));
});

test("note が no-collected-neighbors のとき「周辺に比較できる収集済み自治体がありません」を表示", () => {
  const html = renderComparison(base({ shown: [], note: "no-collected-neighbors" }));
  assert.ok(html.includes("周辺に比較できる収集済み自治体がありません"));
});
