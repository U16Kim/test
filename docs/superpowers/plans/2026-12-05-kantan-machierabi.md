# カンタンまちえらび フェーズ1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 引っ越し先を探す人が、4つの世帯タイプについて、対象自治体の年間負担と支援の差を比べられる公開静的サイトを作る。

**Architecture:** 収集した制度データ（CSV）を Python で検証・事前計算して JSON に書き出し、ビルド不要の静的サイト（素の HTML/JS）が読み込んで表示する。自治体の追加はデータ行の追加だけで済み、画面と計算は変えない。周辺自治体は国土数値情報の行政区域データから隣接関係を自動生成する。

**Tech Stack:** Python 3.11 (pandas, geopandas, shapely, pytest) / 素の ES modules + Node 標準の `node --test` / Leaflet（CDN）/ 静的ホスティング（公開先は Task 9 で決める）

**Spec:** https://claude.ai/artifact/SBw3bM3aTNpLSkhTmQECSJ （「20261205 自治体比較サイト 設計書（フェーズ1）」。承認済み）

## Global Constraints

- サイト名は「カンタンまちえらび」。公開主体は個人。UI は日本語。
- ペルソナは4つ: 幼児がいる家庭 / 大学受験生がいる家庭 / 高齢者夫妻 / 要介護者。
- 対象は32団体 + 23区に隣接する自治体。32団体は、東京23区、町田市、八王子市、武蔵野市、横浜市、川崎市、相模原市、さいたま市、川口市、千葉市。千葉県は千葉市と23区に隣接する自治体のみ。町村は対象外。政令市は市単位で1団体（区には分けない）。
- 23区に隣接する自治体の確定数は実装時に決まる。見込みは十数団体で、団体全体では40団体台（いずれも未検証）。
- 数値はすべて一次情報（自治体公式サイト・例規・要綱）に基づき、出典URL・対象年度・確認日を必須とする。
- 入力時の自動収集（Web検索・AI）は使わない。出典のない数値を断定的に示さない。
- 周辺自治体は、境界を接する隣接自治体とし、国土数値情報の行政区域データから自動判定する。表示は最大6団体、境界が長く接する順。未収集の隣接自治体は「未対応」と名前だけ示し、公式サイトへのリンクを付ける。
- 未収集の自治体名の記録は自治体名のみ。個人を特定する情報を含めない。
- 年1回以上データを更新する。全ページに「モデル世帯の試算で、実際の金額と異なる」旨と確認日を表示する。
- 静的サイト。計算とデータ管理は Python と CSV。画面は 390px 幅のスマホを基準に作る（このプランの判断）。

## Review Focus

1. 入力の表記ゆれ: 「世田谷」「せたがや」「世田谷区」「 世田谷区 」（全角空白）、政令市の区名「横浜市中央区」。期待: 世田谷区・横浜市に解決される。区名入力は「市単位で表示」と注記する。
2. 同名自治体: 「府中市」（東京・広島）、「北区」（東京・大阪市・京都市ほか）。期待: 黙って片方を選ばず、候補を並べて選ばせる。
3. 隣接が0件、または隣接がすべて未収集: 期待: 空白や例外にならず「周辺に比較できる収集済み自治体がありません」と表示し、未収集の隣接名を「未対応」で示す。
4. 「未確認」の項目を含む合計: 期待: 一部だけの合計を全体の合計として見せない。合計は「—（一部未確認）」と表示し、ランキングからは外す。
5. 利用者入力の HTML: `<img src=x onerror=alert(1)>` のような入力。期待: 文字として表示され、実行されない。

---

## File Structure

```
kantan-machierabi/
  pyproject.toml
  kmachi/
    schema.py        # CSV 読込と検証
    compare.py       # 事前計算
    geo.py           # 境界データ→マスタ・隣接・GeoJSON
  scripts/
    build_site_data.py   # 上記を呼んで site/data/*.json を生成
    check_release.py     # 公開前チェック
  data/
    items.csv scenarios.csv targets.csv facts.csv official_urls.csv
    raw/                 # N03 など（git 管理外）
  site/
    index.html css/style.css config.json
    js/select.js js/render.js js/request.js js/app.js
    data/                # 生成物（compare.json, municipalities.json, adjacency.json, boundaries.geojson）
    tests/*.test.mjs
  tests/
    test_schema.py test_compare.py test_geo.py test_release.py
```

### データの形（全タスク共通）

- `data/items.csv`: `item_id,label,kind,required,personas`。`kind` は `amount`（金額）か `flag`（あり/なし・条件）。`required` は `true`/`false`（合計に必須か）。`personas` は `;` 区切りの persona_id。
- `data/scenarios.csv`: `scenario_id,persona_id,persona_label,label,annual_income_yen,household_note`。
- `data/targets.csv`: `muni_code,name,status`。`muni_code` は5桁の全国地方公共団体コード（文字列）、`status` は `collected` か `pending`。
- `data/facts.csv`: `muni_code,scenario_id,item_id,status,amount_yen,text,note,source_url,fiscal_year,checked_on`。`status` は `confirmed` か `unconfirmed`。`amount_yen` は整数で、負担は正、支援（給付・助成）は負。`checked_on` は ISO 日付。
- `data/official_urls.csv`: `muni_code,url`（任意。ない自治体はリンクなしで表示）。

---

### Task 1: プロジェクト骨格とデータ検証

**Files:**
- Create: `pyproject.toml`, `kmachi/__init__.py`, `kmachi/schema.py`, `tests/test_schema.py`, `.gitignore`（`data/raw/`, `site/data/`, `__pycache__/` を除外）

**Interfaces:**
- Produces: `load_table(path: str) -> pandas.DataFrame`（全列を文字列で読む）、`validate_facts(facts, items, scenarios, targets) -> list[str]`（エラーメッセージのリスト。空なら正常）

- [ ] **Step 1: `git init`、`pyproject.toml`（pandas, geopandas, shapely, pytest）、空のパッケージを作る**

- [ ] **Step 2: 失敗するテストを書く**（`tests/test_schema.py`。fixture は最小の DataFrame を直接組み立てる）

```python
def test_confirmed_fact_without_source_is_error():
    # confirmed で source_url が空の行 → 1件のエラー、メッセージに muni_code と item_id を含む
def test_unconfirmed_fact_needs_no_source():
    # status=unconfirmed で source_url 空 → エラーなし
def test_unknown_muni_code_item_or_scenario_is_error():
    # targets / items / scenarios に存在しない値 → それぞれエラー
def test_amount_item_requires_integer_amount_and_flag_item_requires_text():
    # kind=amount で amount_yen が "abc" → エラー、kind=flag で text が空 → エラー
def test_checked_on_must_be_iso_date():
    # "2026/12/05" → エラー、"2026-12-05" → 正常
```

- [ ] **Step 3: 実行して失敗を確認** — `pytest tests/test_schema.py -v`。Expected: FAIL（`validate_facts` 未定義）

- [ ] **Step 4: `validate_facts` を実装する**。上のテストのルールをすべて検査し、見つけたエラーをまとめて返す（最初のエラーで止めない）。

- [ ] **Step 5: 実行して成功を確認** — `pytest tests/test_schema.py -v`。Expected: 5 passed

- [ ] **Step 6: Commit** — `git add -A && git commit -m "feat: project skeleton and facts validation"`

---

### Task 2: 比較データの事前計算

**Files:**
- Create: `kmachi/compare.py`, `tests/test_compare.py`

**Interfaces:**
- Consumes: Task 1 の `load_table`、データの形（上記）
- Produces: `build_compare(facts, items, scenarios, targets, generated_on: str) -> dict`。戻り値の形:

```
{"generated_on": "2026-12-05",
 "scenarios": [{"scenario_id": str, "persona_id": str, "persona_label": str, "label": str,
   "items": [{"item_id": str, "label": str, "kind": "amount"|"flag"}],
   "rows": [{"muni_code": str, "name": str, "total_yen": int|None,
             "cells": {item_id: {"status": "confirmed"|"unconfirmed", "amount_yen": int|None,
                                  "text": str|None, "note": str, "source_url": str,
                                  "fiscal_year": str, "checked_on": str}}}]}]}
```

`rows` は `targets.status == "collected"` の自治体だけ。`total_yen` は、そのシナリオのペルソナに適用される `required=true` かつ `kind=amount` の項目がすべて `confirmed` のときだけ合計し、そうでなければ `None`。

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_total_sums_signed_amounts():
    # 国保料 +300000、医療費助成 -50000、保育料 +400000（すべて required・confirmed）→ total_yen == 650000
def test_total_is_none_when_any_required_item_unconfirmed():
    # 1項目が unconfirmed → total_yen is None、その項目の cell.status == "unconfirmed"
def test_pending_municipality_is_excluded_from_rows():
    # targets.status == "pending" の自治体は rows に出ない
def test_flag_item_does_not_affect_total_but_is_in_cells():
    # kind=flag の「医療費助成の対象年齢」は total に入らず、cells に text が入る
def test_items_limited_to_persona():
    # 幼児シナリオの items に、高齢者専用項目が含まれない
```

- [ ] **Step 2: 実行して失敗を確認** — `pytest tests/test_compare.py -v`。Expected: FAIL

- [ ] **Step 3: `build_compare` を実装する**。入力は検証済みと仮定する（検証は呼び出し側）。

- [ ] **Step 4: 実行して成功を確認** — Expected: 5 passed

- [ ] **Step 5: Commit** — `git commit -am "feat: precompute comparison data"`

---

### Task 3: 境界データからマスタ・隣接・GeoJSON を作る

**Files:**
- Create: `kmachi/geo.py`, `tests/test_geo.py`
- 前提: `data/raw/N03.geojson`（国土数値情報の行政区域データ）は利用者が置く。ネットワークの制限でシェルから取得できない場合があるため、このプランでは取得を実装しない。列名（`N03_001`〜`N03_007`）は、置かれたファイルで確認してから使う。

**Interfaces:**
- Produces:
  - `DESIGNATED_CITY_CODES: dict[str, str]`（20政令市の市名 → 5桁の市コード。総務省の全国地方公共団体コード表で確認して定数化する）
  - `load_boundaries(path: str) -> geopandas.GeoDataFrame`（列 `muni_code, name, pref, geometry`。政令市の区は市に dissolve する。東京の特別区は区のまま。投影座標系 EPSG:6677 に変換する）
  - `build_master(gdf) -> list[dict]`（`{"code","name","pref"}` の全国リスト）
  - `build_adjacency(gdf, min_shared_m: float = 1.0) -> dict[str, list[dict]]`（`{code: [{"code": str, "shared_m": float}, ...]}`、`shared_m` の降順）
  - `ward_neighbors(adjacency, ward_codes: list[str]) -> list[str]`（23区のいずれかと隣接する、23区以外のコード。重複なし・昇順）
  - `build_geojson(gdf, codes: list[str], tolerance_m: float = 50.0) -> dict`（対象コードだけを単純化した GeoJSON、座標は EPSG:4326）

- [ ] **Step 1: 失敗するテストを書く**（合成ポリゴンを使う。座標は EPSG:6677 のメートル）

```python
def test_designated_city_codes_pinned():
    assert DESIGNATED_CITY_CODES["横浜市"] == "14100"
    assert DESIGNATED_CITY_CODES["川崎市"] == "14130"
    assert DESIGNATED_CITY_CODES["相模原市"] == "14150"
    assert DESIGNATED_CITY_CODES["さいたま市"] == "11100"
    assert DESIGNATED_CITY_CODES["千葉市"] == "12100"
def test_wards_of_designated_city_are_dissolved_to_one_city():
    # N03_003="横浜市" の区ポリゴン2つ → muni_code "14100" の1行
def test_adjacency_uses_shared_boundary_length_and_ignores_corner_touch():
    # A と B が長さ10m の辺で接する → A の隣接は B（shared_m == 10.0）
    # C は A と角の1点だけで接する → A の隣接に含まれない
def test_adjacency_sorted_by_shared_length_desc():
    # A に 長さ30m の B と 長さ10m の D が接する → [B, D] の順
def test_ward_neighbors_excludes_wards_and_dedups():
    # ward_codes=["13101","13102"]、隣接に 13102 と "11203" が両方あり、"11203" が2区に隣接 → ["11203"]
```

- [ ] **Step 2: 実行して失敗を確認** — `pytest tests/test_geo.py -v`。Expected: FAIL

- [ ] **Step 3: 実装する**。隣接は `geometry.intersection(other).length` を共有境界長とする（`min_shared_m` 未満は除外）。大量の組み合わせは空間インデックス（`gdf.sindex`）で絞る。

- [ ] **Step 4: 実行して成功を確認** — Expected: 5 passed

- [ ] **Step 5: 実データで確認する**（N03 が置かれている場合）。`ward_neighbors(...)` の結果を `data/raw/target_candidates.csv`（`muni_code,name`）に出力し、件数と顔ぶれを利用者に提示する。**件数が確定するのはここ**。千葉県の市川市・浦安市・松戸市が含まれていることを確認する。

- [ ] **Step 6: Commit** — `git add kmachi/geo.py tests/test_geo.py && git commit -m "feat: boundaries, adjacency and 23-ward neighbors"`

---

### Task 4: 入力の解決と周辺既定表示（フロントのロジック）

**Files:**
- Create: `site/js/select.js`, `site/tests/select.test.mjs`

**Interfaces:**
- Consumes: `municipalities.json` の要素 `Muni = {code: string, name: string, pref: string, collected: boolean}`、`adjacency.json`（Task 3 の形）
- Produces:
  - `normalizeName(s: string): string`（全角空白・前後空白の除去、カタカナ→ひらがな統一、末尾の「市・区・町・村」は残す）
  - `resolveInput(query: string, munis: Muni[]): {kind: "exact", muni: Muni, viaWard?: true} | {kind: "ambiguous", candidates: Muni[]} | {kind: "notfound"}`
  - `defaultComparisonSet(code: string, adjacency, munis: Muni[], cap = 6): {shown: Muni[], unsupported: Muni[], note: "ok" | "no-neighbors" | "no-collected-neighbors"}`

- [ ] **Step 1: 失敗するテストを書く**（`node:test`。データは小さな配列を直接書く）

```js
test("世田谷 / 世田谷区 / 全角空白つき が同じ自治体に解決される", ...)
test("横浜市中央区 は 横浜市 に解決され viaWard が true", ...)
test("府中市 が東京と広島の2件あるとき kind は ambiguous で candidates は2件", ...)
test("存在しない名前は notfound", ...)
test("隣接のうち収集済みを shown に、未収集を unsupported に分け、入力した自治体自身が shown の先頭", ...)
test("収集済みの隣接が7つあっても shown は cap の6件（入力自体を含めて6）で、shared_m の大きい順", ...)
test("隣接が空なら note は no-neighbors", ...)
test("隣接がすべて未収集なら note は no-collected-neighbors、unsupported に全件", ...)
test("入力した自治体が未収集でも、隣接の収集済みを shown に出す", ...)
```

- [ ] **Step 2: 実行して失敗を確認** — `node --test site/tests/select.test.mjs`。Expected: FAIL

- [ ] **Step 3: 上の3関数を `site/js/select.js` に実装する**（ES module、依存なし）。

- [ ] **Step 4: 実行して成功を確認** — Expected: 9 passed

- [ ] **Step 5: Commit** — `git add site && git commit -m "feat: input resolution and default neighbor set"`

---

### Task 5: 描画（純関数）と要望記録

**Files:**
- Create: `site/js/render.js`, `site/js/request.js`, `site/tests/render.test.mjs`, `site/tests/request.test.mjs`, `site/config.json`（`{"requestEndpoint": ""}`）

**Interfaces:**
- Consumes: Task 2 の `scenarios[i]`（`rows`, `items`）、Task 4 の `defaultComparisonSet` の戻り値
- Produces（`render.js`）:
  - `escapeHtml(s: string): string`
  - `formatYen(n: number): string`（例: `650000` → `"65万円"`、`-50000` → `"-5万円"`、1万円未満は `"8,000円"`）
  - `renderComparison(model: {scenario, baselineCode: string, shown: Muni[], unsupported: Muni[], note: string, generatedOn: string, officialUrls: Record<string,string>}): string`（HTML 文字列）
- Produces（`request.js`）:
  - `buildRequestPayload(muni: {code: string, name: string}, today: string): {muni_code: string, name: string, day: string}`
  - `sendRequest(payload, endpoint: string, sender = navigator.sendBeacon.bind(navigator)): boolean`（endpoint が空なら何も送らず `false`）

- [ ] **Step 1: 失敗するテストを書く**

```js
// render.test.mjs
test("escapeHtml は < > & \" ' を変換する", ...)
test("自治体名の <img src=x onerror=alert(1)> は出力に生のまま現れない", ...)
test("total_yen が null の行は「—（一部未確認）」と表示され、年間差額の欄は空", ...)
test("年間差額は 基準自治体の total との差で、基準の行は「基準」と表示", ...)
test("total が null の行はランキング順に含まれない", ...)
test("unsupported の自治体は「未対応」と名前を出し、officialUrls があればリンク、なければリンクなし", ...)
test("出力にはモデル世帯の試算である旨の免責文と generatedOn の確認日が含まれる", ...)
test("note が no-collected-neighbors のとき「周辺に比較できる収集済み自治体がありません」を表示", ...)
// request.test.mjs
test("payload は muni_code と name と day だけを持つ", ...)
test("endpoint が空なら sender は呼ばれず false", ...)
test("endpoint があれば sender が1回呼ばれ true", ...)
```

免責文の正確な文面: `モデル世帯の試算です。実際の金額は世帯の状況により異なります。`（このプランの文面。変更するなら利用者に確認）

- [ ] **Step 2: 実行して失敗を確認** — `node --test site/tests/`。Expected: FAIL

- [ ] **Step 3: `render.js` と `request.js` を実装する**。HTML への文字列は必ず `escapeHtml` を通す。

- [ ] **Step 4: 実行して成功を確認** — Expected: 11 passed

- [ ] **Step 5: Commit** — `git add site && git commit -m "feat: render functions and request logging"`

---

### Task 6: 画面（スマホ基準）と地図

**Files:**
- Create: `scripts/build_site_data.py`, `site/index.html`, `site/css/style.css`, `site/js/app.js`
- Test: Playwright によるスモークテスト（自動テストではなく検証手順）

**Interfaces:**
- Consumes: Task 2 `build_compare`、Task 3 `build_master / build_adjacency / build_geojson`、Task 4 `resolveInput / defaultComparisonSet`、Task 5 `renderComparison / sendRequest / buildRequestPayload`
- Produces: `python scripts/build_site_data.py --raw data/raw/N03.geojson --today 2026-12-05` が `site/data/{compare,municipalities,adjacency,boundaries,official_urls}.json` を出力する（`official_urls.json` は `data/official_urls.csv` を `{muni_code: url}` に変換したもの）。`municipalities.json` の `collected` は `targets.status == "collected"`。

- [ ] **Step 1: `build_site_data.py` を実装し、サンプルデータ（Task 8 のパイロット、または fixture）で実行して4つの JSON ができることを確認する**

- [ ] **Step 2: `index.html` と `app.js` を作る**。画面は上から、(1) ペルソナ選択（4つ）、(2) 自治体名の検索ボックス（`<datalist>` で収集済みの候補）、(3) 比較表と年間差額（`renderComparison`）、(4) 地図（Leaflet、`boundaries.geojson` を年間負担で色分け）、(5) ランキング、(6) 免責と確認日。周辺自治体は既定で表示し、チェックボックスで外せる。任意の自治体を足せる。未収集の自治体名が入力されたら `sendRequest` で名前だけを記録する。曖昧な入力は候補を並べて選ばせる。

- [ ] **Step 3: ローカルで配信して確認する** — `python -m http.server 8000 --directory site` を起動し、390px 幅で Playwright のスクリーンショットを撮る。Expected: ペルソナ切替、検索、周辺表示、「未対応」表示、免責が崩れず見える。コンソールエラーがない。

- [ ] **Step 4: Commit** — `git add -A && git commit -m "feat: site UI with map and ranking"`

---

### Task 7: 公開前チェック

**Files:**
- Create: `scripts/check_release.py`, `tests/test_release.py`

**Interfaces:**
- Consumes: Task 1 `validate_facts`
- Produces: `stale_facts(facts, today: str, max_age_days: int = 366) -> list[str]`（`confirmed` で `checked_on` が古い行の説明）、`disclaimer_present(html: str) -> bool`、コマンド `python scripts/check_release.py --today 2026-12-05`（問題があれば終了コード 1）

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_stale_fact_older_than_max_age_is_reported():
    # checked_on=2025-11-01, today=2026-12-05 → 1件
def test_fact_within_max_age_is_ok():
    # checked_on=2026-01-10 → 0件
def test_disclaimer_present_requires_exact_phrase_and_checked_date_slot():
    # "モデル世帯の試算です。実際の金額は世帯の状況により異なります。" と id="checked-on" を含む HTML → True、欠けたら False
```

- [ ] **Step 2: 実行して失敗を確認** — `pytest tests/test_release.py -v`。Expected: FAIL

- [ ] **Step 3: 実装する**。`check_release.py` は、Task 1 の検証エラー、古いデータ、免責の欠落を集めて表示し、1つでもあれば終了コード 1。

- [ ] **Step 4: 実行して成功を確認** — Expected: 3 passed

- [ ] **Step 5: Commit** — `git commit -am "feat: release gate checks"`

---

### Task 8: データ収集の手順書とパイロット

**Files:**
- Create: `docs/data-collection.md`、`data/items.csv`、`data/scenarios.csv`、`data/targets.csv`、`data/facts.csv`、`data/official_urls.csv`

- [ ] **Step 1: 手順書を書く**。1項目ごとに、確認する一次情報（自治体公式サイト、例規、要綱）、記録する列、`unconfirmed` にする条件（条件が複雑でモデル世帯に収まらない、一次情報が見つからない）を書く。

- [ ] **Step 2: モデル世帯の具体値を一次情報から提案し、利用者の承認を得る**。4ペルソナそれぞれの年収帯（3段階程度）、年齢、要介護度、家族構成の案を出して、利用者に確認する。**承認前は `scenarios.csv` を確定しない**（設計書の「構築担当に委ねる点」: 承認を取る）。

- [ ] **Step 3: パイロット収集**。3団体（世田谷区、川崎市、さいたま市）×幼児ペルソナで、比較項目の `facts.csv` を埋める。すべての数値の出典URLを実際に開いて確認する。

- [ ] **Step 4: 検証とビルド** — `python scripts/check_release.py --today 2026-12-05` を実行して終了コード 0（検証エラー 0）を確認。続けて `python scripts/build_site_data.py --raw data/raw/N03.geojson --today 2026-12-05` を実行し、画面（Task 6 の手順）で3団体が比較できることを確認する。

- [ ] **Step 5: Commit** — `git add data docs && git commit -m "data: pilot collection for 3 municipalities"`

---

### Task 9: 公開先の決定（利用者との確認）

- [ ] **Step 1: 公開先を利用者に提示して選んでもらう**。静的サイトを置ける候補（GitHub Pages、Cloudflare Pages など）と、要望記録の受け口（`site/config.json` の `requestEndpoint` に入れる外部フォーム等）を比べる。この選択はプランでは決めない。

- [ ] **Step 2: 選ばれた公開先に合わせて公開手順を `docs/deploy.md` に書き、公開前に `python scripts/check_release.py` を実行して終了コード 0 を確認する**

---

## このプランの範囲外

- 約40団体のデータ収集の本番作業（Task 8 のパイロット後に、手順書に沿って進める）
- 年収などを入力して計算するフェーズ2の機能
