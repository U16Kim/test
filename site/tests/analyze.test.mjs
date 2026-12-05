import test from "node:test";
import assert from "node:assert/strict";
import { buildRows, drivers, sensitivity, sortRows } from "../js/analyze.js";

const items = [
  { item_id: "resident_tax", label: "住民税", kind: "amount" },
  { item_id: "nhi", label: "国保", kind: "amount" },
  { item_id: "aid", label: "助成", kind: "flag" },
];
const cell = (v) => ({ status: "confirmed", amount_yen: v });
const unk = { status: "unconfirmed", amount_yen: null };
const mk = (code, name, rt, nhi, total) => ({ muni_code: code, name, total_yen: total,
  cells: { resident_tax: rt == null ? unk : cell(rt), nhi: nhi == null ? unk : cell(nhi), aid: unk } });
const sc = (id, label, rows) => ({ scenario_id: id, label, items, rows });
const low = sc("t_low", "500万円", [mk("A", "甲市", 100, 200, 300), mk("B", "乙市", 100, 150, 250)]);
const mid = sc("t_mid", "700万円", [mk("A", "甲市", 200, 400, 600), mk("B", "乙市", 200, 300, 500), mk("C", "丙市", 200, null, null)]);

test("buildRows: 差額は基準との差、未確認の合計はnullのまま", () => {
  const rows = buildRows(mid, ["A", "B", "C"], "A");
  assert.deepEqual(rows.map((r) => [r.code, r.diff]), [["A", 0], ["B", -100], ["C", null]]);
  assert.equal(rows[2].total, null);
  assert.deepEqual(rows[1].parts.map((p) => [p.id, p.yen]), [["resident_tax", 200], ["nhi", 300]]);
});

test("buildRows: 金額項目だけを内訳にし、未確認は yen=null", () => {
  const rows = buildRows(mid, ["C"], "A");
  assert.deepEqual(rows[0].parts.map((p) => [p.id, p.yen]), [["resident_tax", 200], ["nhi", null]]);
});

test("drivers: 項目ごとの差と、差の大きい順", () => {
  const rows = buildRows(mid, ["A", "B"], "A");
  const d = drivers(rows[1], rows[0]);
  assert.deepEqual(d.map((x) => [x.id, x.delta]), [["nhi", -100], ["resident_tax", 0]]);
});

test("drivers: どちらかが未確認の項目は delta=null で末尾", () => {
  const rows = buildRows(mid, ["A", "C"], "A");
  const d = drivers(rows[1], rows[0]);
  assert.equal(d.at(-1).id, "nhi");
  assert.equal(d.at(-1).delta, null);
});

test("sensitivity: 年収ごとの差額。片方が未確認の年収は null", () => {
  const out = sensitivity([low, mid], "A", "B");
  assert.deepEqual(out.map((o) => [o.label, o.delta]), [["500万円", -50], ["700万円", -100]]);
  const out2 = sensitivity([low, mid], "A", "C");
  assert.deepEqual(out2.map((o) => o.delta), [null, null]);
});

test("sortRows: 安い順・高い順とも未確認は末尾", () => {
  const rows = buildRows(mid, ["C", "A", "B"], "A");
  assert.deepEqual(sortRows(rows, "cheap").map((r) => r.code), ["B", "A", "C"]);
  assert.deepEqual(sortRows(rows, "dear").map((r) => r.code), ["A", "B", "C"]);
});

const itemsS = [
  { item_id: "resident_tax", label: "住民税", kind: "amount", required: true },
  { item_id: "cash", label: "018サポート（月5,000円）", kind: "amount", required: false },
];
const mkS = (code, rt, cash, total) => ({ muni_code: code, name: code, total_yen: total,
  cells: { resident_tax: cell(rt), cash: cash == null ? unk : cell(cash) } });
const scS = { scenario_id: "s", label: "700万円", items: itemsS, rows: [mkS("T", 100, -30, 100), mkS("K", 100, null, 100)] };

test("buildRows: 助成を含めると合計から差し引く。未確認の助成は gap として印を付ける", () => {
  const r = buildRows(scS, ["T", "K"], "K", { support: true });
  assert.equal(r[0].total, 70);
  assert.equal(r[0].supportGap, false);
  assert.equal(r[1].total, 100);
  assert.equal(r[1].supportGap, true);
  assert.equal(r[0].diff, -30);
});

test("buildRows: 助成を含めない既定では合計は負担のみ", () => {
  const r = buildRows(scS, ["T", "K"], "K");
  assert.equal(r[0].total, 100);
  assert.equal(r[0].diff, 0);
});

test("buildRows: 内訳の見出しは括弧の補足を除く", () => {
  assert.equal(buildRows(scS, ["T"], "T", { support: true })[0].parts[1].label, "018サポート");
});

test("sensitivity: 助成を含める指定なら、助成を引いた差額を返す", () => {
  const out = sensitivity([scS], "K", "T", { support: true });
  assert.equal(out[0].delta, -30);
  assert.equal(sensitivity([scS], "K", "T")[0].delta, 0);
});
