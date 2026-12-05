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


# ---- 大学受験生がいる家庭（親は40代後半〜50代・共働き・国保、子は17歳の高校3年生） ----
def test_resident_tax_dependent_deduction_setagaya_900():
    # 手計算: 夫540万=所得388万→課税312万、扶養控除33万、調整控除5,000円 → 307,000+4,000
    #         妻360万=所得244万→課税201万、調整控除2,500円 → 198,500+4,000
    assert c.resident_tax("13112", 9_000_000, dependents=1) == 513_500
    assert c.resident_tax("13112", 9_000_000) == 549_000   # 扶養なしは従来どおり


def test_care_premium_setagaya_and_kawasaki_700():
    # 賦課基準額 3,940,000円（夫2,490,000＋妻1,450,000）、40〜64歳は夫婦2人
    assert c.care_premium("13112", 7_000_000) == 131_300   # 2.43% + 17,800円×2
    assert c.care_premium("14130", 7_000_000) == 136_800   # 2.67% + 15,828円×2


def test_care_premium_is_capped_at_170000():
    for code in c.NHI:
        assert c.care_premium(code, 30_000_000) == 170_000


def test_nhi_exam_household_has_no_kawasaki_under16_deduction():
    # 川崎市の独自軽減は16歳未満が対象。17歳の子には使わない
    assert c.nhi("14130", 7_000_000, under_school=0, school_age=1) == 630_900
    assert c.nhi("14130", 7_000_000) == 555_300   # 幼児世帯は従来どおり


def test_generated_exam_facts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    c.main()
    rows = list(csv.DictReader(open("data/facts.csv", encoding="utf-8")))
    exam = [r for r in rows if r["scenario_id"].startswith("exam_")]
    items = {r["item_id"] for r in exam}
    assert {"resident_tax", "national_health_insurance", "long_term_care_premium",
            "child_cash_support", "child_medical_aid"} <= items
    keys = [(r["muni_code"], r["scenario_id"], r["item_id"]) for r in rows]
    assert len(keys) == len(set(keys))
    care = [r for r in exam if r["item_id"] == "long_term_care_premium"]
    assert len(care) == 26 * 3 and all(r["status"] == "confirmed" and r["source_url"] for r in care)
    cash = {r["muni_code"]: r for r in exam if r["item_id"] == "child_cash_support" and r["scenario_id"] == "exam_mid"}
    assert cash["13112"]["amount_yen"] == "-60000" and cash["14100"]["status"] == "unconfirmed"
