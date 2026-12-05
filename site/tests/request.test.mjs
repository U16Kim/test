import test from "node:test";
import assert from "node:assert/strict";
import { buildRequestPayload, sendRequest } from "../js/request.js";

test("payload は muni_code と name と day だけを持つ", () => {
  const p = buildRequestPayload({ code: "13112", name: "世田谷区", pref: "東京都" }, "2026-12-05");
  assert.deepEqual(p, { muni_code: "13112", name: "世田谷区", day: "2026-12-05" });
});

test("endpoint が空なら sender は呼ばれず false", () => {
  let n = 0;
  assert.equal(sendRequest({ a: 1 }, "", () => { n++; return true; }), false);
  assert.equal(n, 0);
});

test("endpoint があれば sender が1回呼ばれ true", () => {
  const calls = [];
  const ok = sendRequest({ a: 1 }, "https://x.example/log", (url, body) => { calls.push([url, body]); return true; });
  assert.equal(ok, true);
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "https://x.example/log");
});
