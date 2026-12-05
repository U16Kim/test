import pandas as pd

from scripts.check_release import disclaimer_present, stale_facts

DISC = "モデル世帯の試算です。実際の金額は世帯の状況により異なります。"


def _facts(checked_on, status="confirmed"):
    return pd.DataFrame([{"muni_code": "A", "scenario_id": "s", "item_id": "i", "status": status,
                          "amount_yen": "1", "text": "", "note": "", "source_url": "https://e.jp",
                          "fiscal_year": "2026", "checked_on": checked_on}])


def test_stale_fact_older_than_max_age_is_reported():
    assert len(stale_facts(_facts("2025-11-01"), "2026-12-05")) == 1


def test_fact_within_max_age_is_ok():
    assert stale_facts(_facts("2026-01-10"), "2026-12-05") == []


def test_unconfirmed_rows_are_not_reported_as_stale():
    assert stale_facts(_facts("", status="unconfirmed"), "2026-12-05") == []


def test_disclaimer_present_requires_exact_phrase_and_checked_date_slot():
    ok = f'<p>{DISC}</p><span id="checked-on"></span>'
    assert disclaimer_present(ok) is True
    assert disclaimer_present(f"<p>{DISC}</p>") is False
    assert disclaimer_present('<span id="checked-on"></span>') is False
