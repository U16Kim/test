import test from "node:test";
import assert from "node:assert/strict";
import { normalizeName, resolveInput, defaultComparisonSet } from "../js/select.js";

const M = (code, name, pref, collected = true, wards) => ({ code, name, pref, collected, ...(wards ? { wards } : {}) });
const munis = [
  M("13112", "世田谷区", "東京都"),
  M("14100", "横浜市", "神奈川県", true, ["鶴見区", "中央区"]),
  M("13206", "府中市", "東京都", false),
  M("34207", "府中市", "広島県", false),
  M("13113", "渋谷区", "東京都"),
];

test("世田谷 / 世田谷区 / 全角空白つき が同じ自治体に解決される", () => {
  for (const q of ["世田谷", "世田谷区", "　世田谷区　", " 世田谷 "]) {
    const r = resolveInput(q, munis);
    assert.equal(r.kind, "exact", q);
    assert.equal(r.muni.code, "13112", q);
  }
});

test("横浜市中央区 は 横浜市 に解決され viaWard が true", () => {
  const r = resolveInput("横浜市中央区", munis);
  assert.equal(r.kind, "exact");
  assert.equal(r.muni.code, "14100");
  assert.equal(r.viaWard, true);
});

test("府中市 が東京と広島の2件あるとき kind は ambiguous で candidates は2件", () => {
  const r = resolveInput("府中市", munis);
  assert.equal(r.kind, "ambiguous");
  assert.equal(r.candidates.length, 2);
});

test("存在しない名前は notfound", () => {
  assert.equal(resolveInput("ほげほげ市", munis).kind, "notfound");
  assert.equal(resolveInput("", munis).kind, "notfound");
});

test("normalizeName はカタカナをひらがなにし、末尾の市区町村を残す", () => {
  assert.equal(normalizeName("　シブヤ区 "), "しぶや区");
  assert.equal(normalizeName("世田谷区"), "世田谷区");
});

const N = (code, collected = true) => ({ code, name: "n" + code, pref: "p", collected });
const all = [N("A"), N("B"), N("C"), N("D"), N("E"), N("F"), N("G"), N("H")];
const adj = (list) => list.map(([code, shared_m]) => ({ code, shared_m }));

test("隣接のうち収集済みを shown に、未収集を unsupported に分け、入力した自治体自身が shown の先頭", () => {
  const ms = [N("A"), N("B"), N("C", false), N("D")];
  const r = defaultComparisonSet("A", { A: adj([["B", 100], ["C", 500], ["D", 300]]) }, ms);
  assert.deepEqual(r.shown.map((m) => m.code), ["A", "D", "B"]);
  assert.deepEqual(r.unsupported.map((m) => m.code), ["C"]);
  assert.equal(r.note, "ok");
});

test("収集済みの隣接が7つあっても shown は cap の6件（入力自体を含めて6）で、shared_m の大きい順", () => {
  const a = { A: adj([["B", 10], ["C", 70], ["D", 20], ["E", 60], ["F", 30], ["G", 50], ["H", 40]]) };
  const r = defaultComparisonSet("A", a, all);
  assert.equal(r.shown.length, 6);
  assert.deepEqual(r.shown.map((m) => m.code), ["A", "C", "E", "G", "H", "F"]);
});

test("隣接が空なら note は no-neighbors", () => {
  const r = defaultComparisonSet("A", { A: [] }, all);
  assert.equal(r.note, "no-neighbors");
  assert.deepEqual(r.shown.map((m) => m.code), ["A"]);
});

test("隣接がすべて未収集なら note は no-collected-neighbors、unsupported に全件", () => {
  const ms = [N("A"), N("B", false), N("C", false)];
  const r = defaultComparisonSet("A", { A: adj([["B", 2], ["C", 1]]) }, ms);
  assert.equal(r.note, "no-collected-neighbors");
  assert.deepEqual(r.unsupported.map((m) => m.code), ["B", "C"]);
});

test("入力した自治体が未収集でも、隣接の収集済みを shown に出す", () => {
  const ms = [N("A", false), N("B"), N("C")];
  const r = defaultComparisonSet("A", { A: adj([["B", 2], ["C", 1]]) }, ms);
  assert.deepEqual(r.shown.map((m) => m.code), ["B", "C"]);
  assert.equal(r.note, "ok");
});
