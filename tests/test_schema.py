import pandas as pd

from kmachi.schema import validate_facts


def _df(rows, cols):
    return pd.DataFrame(rows, columns=cols, dtype=str).fillna("")


ITEM_COLS = ["item_id", "label", "kind", "required", "personas"]
SCEN_COLS = ["scenario_id", "persona_id", "persona_label", "label", "annual_income_yen", "household_note"]
TARGET_COLS = ["muni_code", "name", "status"]
FACT_COLS = ["muni_code", "scenario_id", "item_id", "status", "amount_yen", "text", "note",
             "source_url", "fiscal_year", "checked_on"]

ITEMS = _df([["hoiku", "保育料", "amount", "true", "toddler"],
             ["iryo_age", "医療費助成の対象年齢", "flag", "false", "toddler"]], ITEM_COLS)
SCENARIOS = _df([["s1", "toddler", "幼児がいる家庭", "年収600万・子2人", "6000000", ""]], SCEN_COLS)
TARGETS = _df([["13112", "世田谷区", "collected"]], TARGET_COLS)


def fact(**kw):
    base = {"muni_code": "13112", "scenario_id": "s1", "item_id": "hoiku", "status": "confirmed",
            "amount_yen": "400000", "text": "", "note": "", "source_url": "https://example.lg.jp/a",
            "fiscal_year": "2026", "checked_on": "2026-12-05"}
    base.update(kw)
    return base


def run(*facts):
    return validate_facts(_df([[f[c] for c in FACT_COLS] for f in facts], FACT_COLS),
                          ITEMS, SCENARIOS, TARGETS)


def test_confirmed_fact_without_source_is_error():
    errors = run(fact(source_url=""))
    assert len(errors) == 1
    assert "13112" in errors[0] and "hoiku" in errors[0]


def test_unconfirmed_fact_needs_no_source():
    assert run(fact(status="unconfirmed", amount_yen="", source_url="", fiscal_year="", checked_on="")) == []


def test_unknown_muni_code_item_or_scenario_is_error():
    assert len(run(fact(muni_code="99999"))) == 1
    assert len(run(fact(item_id="nothing"))) == 1
    assert len(run(fact(scenario_id="s9"))) == 1


def test_amount_item_requires_integer_amount_and_flag_item_requires_text():
    assert len(run(fact(amount_yen="abc"))) == 1
    assert len(run(fact(item_id="iryo_age", amount_yen="", text=""))) == 1
    assert run(fact(item_id="iryo_age", amount_yen="", text="中3まで")) == []


def test_checked_on_must_be_iso_date():
    assert len(run(fact(checked_on="2026/12/05"))) == 1
    assert run(fact(checked_on="2026-12-05")) == []


def test_validate_items_rejects_bad_required_and_kind():
    from kmachi.schema import validate_items
    import pandas as pd
    ok = pd.DataFrame([{"item_id": "a", "label": "x", "kind": "amount", "required": "true", "personas": "p"}])
    assert validate_items(ok) == []
    bad = pd.DataFrame([{"item_id": "a", "label": "x", "kind": "money", "required": "1", "personas": "p"}])
    errs = validate_items(bad)
    assert len(errs) == 2 and "required" in "".join(errs) and "kind" in "".join(errs)
