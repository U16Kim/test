import csv

from scripts import calc_pilot_facts as c


def test_yokohama_monthly_tier_boundaries():
    # 横浜市規則 別表第2（施設・標準時間・第2子）。階層の境目は「以下／以上」を取り違えやすい
    assert c.yokohama_monthly(138_600) == 11_900   # D9 上限
    assert c.yokohama_monthly(138_601) == 13_300   # D10 下限
    assert c.yokohama_monthly(397_000) == 40_000   # D26 上限
    assert c.yokohama_monthly(397_001) == 42_600   # D27
    assert c.yokohama_monthly(0) == 2_300          # C階層（均等割のみ）


def test_yokohama_childcare_three_incomes():
    assert c.yokohama_childcare(5_000_000) == 159_600   # D10 13,300円×12
    assert c.yokohama_childcare(7_000_000) == 286_800   # D15 23,900円×12
    assert c.yokohama_childcare(9_000_000) == 434_400   # D23 36,200円×12


def test_ward_resident_tax_equals_setagaya():
    for code in c.WARD_CODES:
        for v in c.INCOMES.values():
            assert c.resident_tax(code, v) == c.resident_tax("13112", v)


def test_nhi_exceptions_nakano_edogawa_differ_from_unified():
    v = c.INCOMES["mid"]
    assert c.nhi("13114", v) != c.nhi("13101", v)
    assert c.nhi("13123", v) != c.nhi("13101", v)
    assert c.nhi("13101", v) == c.nhi("13112", v)


def test_yokohama_resident_tax_uses_5200_per_capita():
    assert c.TAX["14100"]["per_cap"] == 5200
    assert c.resident_tax("14100", c.INCOMES["low"]) > 0


def test_generated_facts_cover_all_new_municipalities(tmp_path, monkeypatch):
    monkeypatch.chdir(".")
    c.main()
    rows = list(csv.DictReader(open("data/facts.csv", encoding="utf-8")))
    codes = {r["muni_code"] for r in rows}
    assert set(c.WARD_CODES) | {"13112", "14100", "14130", "11100"} <= codes
    for r in rows:
        if r["status"] == "confirmed":
            assert r["source_url"].startswith("https://") or r["source_url"].startswith("http://")
    keys = [(r["muni_code"], r["scenario_id"], r["item_id"]) for r in rows]
    assert len(keys) == len(set(keys))
