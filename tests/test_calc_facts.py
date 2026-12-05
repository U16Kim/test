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


# ---- 高齢者夫妻（70代前半・年金のみ・国保・第1号介護保険料） ----
def test_pension_income_65plus_brackets():
    assert c.pension_income(1_100_000) == 0            # 110万円まで全額控除
    assert c.pension_income(1_900_000) == 800_000
    assert c.pension_income(3_300_000) == 2_200_000    # 330万円まで控除は110万円
    assert c.pension_income(3_900_000) == 2_650_000    # 330万円超は 収入×25%+27.5万円を控除
    assert c.pension_income(4_100_000) == 2_800_000


def test_senior_incomes_split_wife_fixed():
    assert c.senior_incomes(3_000_000) == (800_000, 0)
    assert c.senior_incomes(5_000_000) == (2_650_000, 0)


def test_resident_tax_senior_setagaya_three_tiers():
    assert c.resident_tax_senior("13112", 3_000_000) == 0          # 夫の所得80万円 ≦ 非課税限度101万円
    assert c.resident_tax_senior("13112", 4_000_000) == 95_500     # 課税所得99万円×10%−調整控除7,500+均等割4,000
    assert c.resident_tax_senior("13112", 5_000_000) == 180_500


def test_resident_tax_senior_kawasaki_uses_its_rate_and_per_capita():
    assert c.resident_tax_senior("14130", 4_000_000) == 96_000     # 10.025%、均等割4,300円


def test_nhi_reduction_rate_boundaries():
    # 判定所得 ≦ 43万円(7割) / 43万円+31万円×2人(5割) / 43万円+57万円×2人(2割)。年金所得者等の数が2以上なら+10万円×(数−1)
    assert c.nhi_reduction_rate(430_000, 1, 2) == 0.7
    assert c.nhi_reduction_rate(430_001, 1, 2) == 0.5
    assert c.nhi_reduction_rate(1_050_000, 1, 2) == 0.5
    assert c.nhi_reduction_rate(1_050_001, 1, 2) == 0.2
    assert c.nhi_reduction_rate(1_570_000, 1, 2) == 0.2
    assert c.nhi_reduction_rate(1_570_001, 1, 2) == 0


def test_nhi_senior_setagaya_three_tiers():
    assert c.nhi_senior("13112", 3_000_000) == 106_000   # 均等割5割軽減
    assert c.nhi_senior("13112", 4_000_000) == 278_900   # 軽減なし
    assert c.nhi_senior("13112", 5_000_000) == 368_900


def test_care1_premium_confirmed_and_unconfirmed():
    assert c.care1_premium("13112", 3_000_000) == 36_550 + 48_984   # 妻=第2段階相当、夫=第3段階相当
    # 夫は第6段階以上で年金所得を含む合計所得（180万円・265万円）で判定する → 世田谷は第7・第8段階
    assert c.care1_premium("13112", 4_000_000) == 75_360 + 94_200
    assert c.care1_premium("13112", 5_000_000) == 75_360 + 105_504
    assert c.care1_premium("14100", 4_000_000) == 79_440 + 100_880  # 横浜 第9段階（160〜210万円）
    assert c.care1_premium("14100", 5_000_000) == 79_440 + 123_130  # 横浜 第11段階（250〜320万円）
    assert c.care1_premium("13101", 4_000_000) == 67_200 + 87_300   # 千代田区
    assert c.care1_premium("13121", 4_000_000) is None               # 足立区は未確認


def test_care1_table_is_ordered_and_complete():
    # 段階が上がるほど保険料は高い（取り違えの検出）
    for code, v in c.CARE1.items():
        wl, hl, wm, hm_mid, hm_high = v[:5]
        assert wl < hl, code
        assert wm < wm + hm_mid < wm + hm_high, code
        assert hm_mid < hm_high, code
        assert v[5].startswith("http") and v[6], code
    assert len(c.CARE1) == 25 and "13121" not in c.CARE1


def test_generated_senior_facts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    c.main()
    rows = list(csv.DictReader(open("data/facts.csv", encoding="utf-8")))
    senior = [r for r in rows if r["scenario_id"].startswith("senior_")]
    keys = [(r["muni_code"], r["scenario_id"], r["item_id"]) for r in senior]
    assert len(keys) == len(set(keys))
    for item in ("resident_tax", "national_health_insurance", "long_term_care_premium_1"):
        assert len([r for r in senior if r["item_id"] == item]) == 26 * 3
    by = {(r["muni_code"], r["scenario_id"], r["item_id"]): r for r in senior}
    assert by[("13112", "senior_mid", "long_term_care_premium_1")]["amount_yen"] == "169560"
    assert by[("13121", "senior_mid", "long_term_care_premium_1")]["status"] == "unconfirmed"
    assert by[("13121", "senior_mid", "long_term_care_premium_1")]["amount_yen"] == ""
    assert len([r for r in senior if r["item_id"] == "long_term_care_premium_1" and r["status"] == "unconfirmed"]) == 3
    for r in senior:
        if r["status"] == "confirmed":
            assert r["source_url"].startswith("http") and r["fiscal_year"] and r["checked_on"]
