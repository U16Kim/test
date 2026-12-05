"""パイロット3団体×幼児ペルソナの facts.csv / scenarios.csv を作る（計算を再現できるように残す）。
モデル世帯: 夫婦（30代・共働き・国保加入）＋3歳＋0歳。世帯年収を夫6:妻4で分ける。
概算の前提: 所得控除は基礎控除のみ、国保は各区分の百円未満切捨て、森林環境税（国税）は含めない。
使い方: PYTHONPATH=. python3 scripts/calc_pilot_facts.py
"""
import csv
import math

TODAY = "2026-12-05"
INCOMES = {"low": 5_000_000, "mid": 7_000_000, "high": 9_000_000}   # 世帯の給与収入合計
SPLIT = (0.6, 0.4)                                                   # 夫・妻
BASIC = 430_000                                                      # 住民税の基礎控除（合計所得2,400万円以下）


def salary_income(a: int) -> int:
    """令和8年度の給与所得（さいたま市 p122779 の算式）。"""
    if a <= 650_999:
        return 0
    if a <= 1_899_999:
        return a - 650_000
    b = a // 4000 * 1000          # 1,000円未満切捨て（A÷4）
    if a <= 3_599_999:
        return int(b * 4 * 0.7 - 80_000)
    if a <= 6_599_999:
        return int(b * 4 * 0.8 - 440_000)
    if a <= 8_499_999:
        return int(a * 0.9 - 1_100_000)
    return a - 1_950_000


def fl100(x: float) -> int:
    return int(math.floor(x / 100) * 100)


def earners(total: int):
    return [int(total * s) for s in SPLIT]


# ---- 住民税 ----
TAX = {  # 所得割率, 均等割(市区町村+都道府県)
    "13112": dict(rate=0.10, per_cap=4000, url="https://www.city.setagaya.lg.jp/documents/225/initially.pdf",
                  note="特別区民税6%+都民税4%、均等割3,000円+1,000円（世田谷区）"),
    "14130": dict(rate=0.10025, per_cap=4300, url="https://www.city.kawasaki.jp/230/cmsfiles/contents/0000049/49343/shiminzei.pdf",
                  note="市民税8%+県民税2.025%、均等割3,000円+1,300円（水源環境保全の上乗せ分を含む）"),
    "11100": dict(rate=0.10, per_cap=4000, url="https://www.city.saitama.lg.jp/001/153/004/002/001/001/p013654.html",
                  note="市民税8%+県民税2%、均等割3,000円+1,000円"),
}
ADJ = 2500   # 調整控除（基礎控除の差5万円×5%）。各団体の公式ページで最低額2,500円または5%の算式


def resident_tax(code: str, total: int) -> int:
    t = TAX[code]
    s = 0
    for a in earners(total):
        taxable = max(0, salary_income(a) - BASIC) // 1000 * 1000
        s += fl100(taxable * t["rate"] - ADJ) + t["per_cap"]
    return s


# ---- 国民健康保険 ----
# 区分: (所得割率, 均等割額, 上限)。子ども分の均等割は18歳以上のみ（18歳未満は全額軽減）。
NHI = {
    "13112": dict(med=(0.0751, 47600, 670000), sup=(0.0280, 17600, 260000), kid=(0.0027, 1873, 30000),
                  url="https://www.city.setagaya.lg.jp/kuhou/oshirase20260415/zei.html"),
    "14130": dict(med=(0.0826, 43261, 670000), sup=(0.0289, 15306, 260000), kid=(0.0032, 1665 + 77, 30000),
                  url="https://www.city.kawasaki.jp/350/page/0000187752.html"),
    "11100": dict(med=(0.0764, 43300, 670000), sup=(0.0273, 14900, 260000), kid=(0.0026, 1700, 30000),
                  url="https://www.city.saitama.lg.jp/001/153/002/004/p010020.html"),
}
ADULTS, UNDER_SCHOOL = 2, 2   # 未就学児は医療・支援金分の均等割が5割軽減


def nhi(code: str, total: int) -> int:
    n = NHI[code]
    base = sum(max(0, salary_income(a) - BASIC) for a in earners(total))
    if code == "14130":                      # 川崎市独自軽減: 16歳未満1人につき33万円を賦課基準額から控除
        base = max(0, base - 330_000 * UNDER_SCHOOL)
    head = ADULTS + UNDER_SCHOOL * 0.5
    out = 0
    for key, heads in (("med", head), ("sup", head), ("kid", ADULTS)):
        rate, per, cap = n[key]
        out += min(cap, fl100(base * rate + per * heads))
    return out


# ---- 保育料（0歳児・保育標準時間・第2子） ----
KAWASAKI_TIERS = [  # (市民税所得割額6%相当の下限, 第2子月額) 令和7年9月〜令和8年8月分の表
    (0, 1900), (48_600, 2450), (50_400, 3750), (60_000, 4700), (70_800, 5800), (84_600, 7050),
    (97_000, 8200), (108_600, 9450), (123_000, 10650), (138_600, 11900), (154_200, 13200),
    (169_000, 14450), (183_900, 16000), (204_600, 17400), (234_600, 18250), (258_600, 18900),
    (276_600, 19350), (301_000, 20950), (321_700, 22400), (341_200, 23350), (366_700, 23650),
    (397_000, 26050), (475_300, 26450),
]


def kawasaki_childcare(total: int) -> int:
    base = sum(fl100(max(0, salary_income(a) - BASIC) // 1000 * 1000 * 0.06) for a in earners(total))
    monthly = [m for lo, m in KAWASAKI_TIERS if base >= lo][-1]
    return monthly * 12


HOUSEHOLD = "夫婦（30代・共働き・国保加入）と3歳・0歳の子。世帯の給与収入を夫6割・妻4割とし、3歳児・0歳児とも認可保育所（標準時間）を利用"


def main():
    scen = [(f"toddler_{k}", "toddler", "幼児がいる家庭", f"世帯年収{v // 10000}万円", v, HOUSEHOLD)
            for k, v in INCOMES.items()]
    with open("data/scenarios.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario_id", "persona_id", "persona_label", "label", "annual_income_yen", "household_note"])
        w.writerows(scen)

    rows = []

    def add(code, sid, item, amount=None, text="", note="", url="", fy="2026", status="confirmed"):
        rows.append([code, sid, item, status, "" if amount is None else amount, text, note, url, fy if status == "confirmed" else "", TODAY if status == "confirmed" else ""])

    for k, v in INCOMES.items():
        sid = f"toddler_{k}"
        for code in ("13112", "14130", "11100"):
            add(code, sid, "resident_tax", resident_tax(code, v),
                note=f"{TAX[code]['note']}。所得控除は基礎控除のみ・調整控除あり・森林環境税1,000円は含めない概算。給与所得は令和8年度の算式",
                url=TAX[code]["url"])
            add(code, sid, "national_health_insurance", nhi(code, v),
                note="医療分・支援金分・子ども分の合計（介護分なし）。未就学児の均等割5割軽減、子ども分の18歳未満均等割は全額軽減。所得による均等割軽減は対象外の所得。概算（端数処理は各自治体で異なる）"
                     + ("。川崎市独自の軽減（16歳未満1人につき33万円を賦課基準額から控除）を適用" if code == "14130" else ""),
                url=NHI[code]["url"])
        add("13112", sid, "childcare_fee", 0,
            note="令和7年9月から、区内在住のすべての子どもの認可保育施設の保育料が無償（教材費・行事費・延長保育料は別）",
            url="https://www.city.setagaya.lg.jp/theme/006/001/002/d00005744.html")
        add("14130", sid, "childcare_fee", kawasaki_childcare(v),
            note="0歳児・標準時間・第2子（3歳の兄姉も認可保育所利用）の月額×12。3歳以上児は無料。階層は父母の市民税所得割額（6%相当・税額控除前）の合計で判定。表は令和7年9月〜令和8年8月分（令和8年9月以降の表は未確認）",
            url="https://www.city.kawasaki.jp/450/cmsfiles/contents/0000030/30711/hoikuryoukingakuhyou.pdf", fy="2025")
        add("11100", sid, "childcare_fee", status="unconfirmed",
            note="公式の令和8年度の保育料表（確定版）を確認できなかった")
        add("13112", sid, "child_medical_aid", text="0歳から18歳年度末まで、所得制限なし。保険診療の自己負担分と入院時の食事療養標準負担額を助成",
            url="https://www.city.setagaya.lg.jp/02413/1305.html")
        add("14130", sid, "child_medical_aid", text="令和8年9月から0歳〜高校生年代、所得制限なし、通院・調剤・入院とも全額助成（一部負担金なし）",
            url="https://www.city.kawasaki.jp/450/cmsfiles/contents/0000181/181307/kakujuu.pdf")
        add("11100", sid, "child_medical_aid", text="0歳から18歳年度末まで。保険診療分の一部負担金の全額を助成（所得制限の記載なし）",
            url="https://www.city.saitama.lg.jp/kosodate/shiritai/category3/p105031.html")

    with open("data/facts.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["muni_code", "scenario_id", "item_id", "status", "amount_yen", "text", "note", "source_url", "fiscal_year", "checked_on"])
        w.writerows(rows)


if __name__ == "__main__":
    main()
