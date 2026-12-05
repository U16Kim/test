import test from "node:test";
import assert from "node:assert/strict";
import { renderHero, renderChart, renderDrivers, renderSensitivity, signedMan } from "../js/dashboard.js";

const sc = { persona_label: "幼児がいる家庭", label: "世帯年収700万円" };
const base = { code: "A", name: "川崎市", total: 1172700, diff: 0, parts: [] };

test("signedMan: 符号つき万円、0は±0", () => {
  assert.equal(signedMan(-159800), "−16.0万");
  assert.equal(signedMan(125300), "+12.5万");
  assert.equal(signedMan(0), "±0");
});

test("renderHero: 差額と基準・対象の名前を出す", () => {
  const t = { code: "B", name: "世田谷区", total: 1012900, diff: -159800, parts: [] };
  const h = renderHero({ base, target: t, scenario: sc });
  assert.match(h, /川崎市に住むより、世田谷区に住むと/);
  assert.match(h, /−16\.0万/);
  assert.match(h, /data-value="-159800"/);
});

test("renderHero: 対象が未確認なら差額を出さず理由を示す", () => {
  const t = { code: "C", name: "さいたま市", total: null, diff: null, parts: [] };
  const h = renderHero({ base, target: t, scenario: sc });
  assert.match(h, /未確認/);
  assert.doesNotMatch(h, /hero-num/);
});

test("renderChart: 名前は必ずエスケープし、押下状態を持つ", () => {
  const rows = [base, { code: "B", name: "<b>x</b>", total: 1, diff: -5, parts: [] }];
  const h = renderChart(rows, { baseCode: "A", targetCode: "B", mode: "diff" });
  assert.doesNotMatch(h, /<b>x<\/b>/);
  assert.match(h, /aria-pressed="true"/);
});

test("renderDrivers: 未確認の項目は『未確認』と表示する", () => {
  const h = renderDrivers([{ id: "n", label: "国保", delta: null }, { id: "r", label: "住民税", delta: 0 }]);
  assert.match(h, /未確認/);
  assert.match(h, /±0/);
});

test("renderSensitivity: 2点未満なら図を出さず説明文", () => {
  assert.match(renderSensitivity([{ label: "a", delta: null }, { label: "b", delta: -1 }], "a"), /出せません/);
  assert.match(renderSensitivity([{ label: "a", delta: -1 }, { label: "b", delta: -5 }], "a"), /<svg/);
});

test("renderChart: 助成が一部未確認の自治体には注記を出す", () => {
  const rows = [base, { code: "B", name: "乙市", total: 1, diff: -5, parts: [], supportGap: true }];
  assert.match(renderChart(rows, { baseCode: "A", targetCode: "B", mode: "diff" }), /助成未確認/);
});
