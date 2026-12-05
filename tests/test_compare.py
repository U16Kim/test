import pandas as pd

from kmachi.compare import build_compare

FACT_COLS = ["muni_code", "scenario_id", "item_id", "status", "amount_yen", "text", "note",
             "source_url", "fiscal_year", "checked_on"]


def _df(rows, cols):
    return pd.DataFrame(rows, columns=cols, dtype=str).fillna("")


ITEMS = _df([
    ["kokuho", "国保料", "amount", "true", "toddler;senior"],
    ["iryo_josei", "医療費助成", "amount", "true", "toddler"],
    ["hoiku", "保育料", "amount", "true", "toddler"],
    ["iryo_age", "医療費助成の対象年齢", "flag", "false", "toddler"],
    ["kaigo", "介護保険料", "amount", "true", "senior"],
], ["item_id", "label", "kind", "required", "personas"])
SCENARIOS = _df([
    ["s_toddler", "toddler", "幼児がいる家庭", "年収600万・子2人", "6000000", ""],
    ["s_senior", "senior", "高齢者夫妻", "年金400万", "4000000", ""],
], ["scenario_id", "persona_id", "persona_label", "label", "annual_income_yen", "household_note"])
TARGETS = _df([
    ["13112", "世田谷区", "collected"],
    ["14130", "川崎市", "collected"],
    ["11100", "さいたま市", "pending"],
], ["muni_code", "name", "status"])


def f(muni, item, amount="", text="", status="confirmed"):
    return [muni, "s_toddler", item, status, amount, text, "", "https://example.lg.jp/x", "2026", "2026-12-05"]


FACTS = _df([
    f("13112", "kokuho", "300000"), f("13112", "iryo_josei", "-50000"), f("13112", "hoiku", "400000"),
    f("13112", "iryo_age", text="中3まで"),
    f("14130", "kokuho", "280000"), f("14130", "hoiku", "", status="unconfirmed"),
], FACT_COLS)


def toddler_rows():
    out = build_compare(FACTS, ITEMS, SCENARIOS, TARGETS, "2026-12-05")
    sc = next(s for s in out["scenarios"] if s["scenario_id"] == "s_toddler")
    return sc, {r["muni_code"]: r for r in sc["rows"]}


def test_total_sums_signed_amounts():
    _, rows = toddler_rows()
    assert rows["13112"]["total_yen"] == 650000


def test_total_is_none_when_any_required_item_unconfirmed():
    _, rows = toddler_rows()
    assert rows["14130"]["total_yen"] is None
    assert rows["14130"]["cells"]["hoiku"]["status"] == "unconfirmed"
    assert rows["14130"]["cells"]["iryo_josei"]["status"] == "unconfirmed"  # 行がない項目も未確認


def test_pending_municipality_is_excluded_from_rows():
    _, rows = toddler_rows()
    assert "11100" not in rows


def test_flag_item_does_not_affect_total_but_is_in_cells():
    _, rows = toddler_rows()
    assert rows["13112"]["cells"]["iryo_age"]["text"] == "中3まで"
    assert rows["13112"]["total_yen"] == 650000


def test_items_limited_to_persona():
    sc, _ = toddler_rows()
    assert [i["item_id"] for i in sc["items"]] == ["kokuho", "iryo_josei", "hoiku", "iryo_age"]


def test_items_expose_required_flag_so_ui_can_tell_support_from_burden():
    out = build_compare(FACTS, ITEMS, SCENARIOS, TARGETS, "2026-12-05")
    toddler = next(s for s in out["scenarios"] if s["scenario_id"] == "s_toddler")
    req = {i["item_id"]: i["required"] for i in toddler["items"]}
    assert req == {"kokuho": True, "iryo_josei": True, "hoiku": True, "iryo_age": False}
