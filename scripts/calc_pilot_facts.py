"""パイロット3団体×幼児ペルソナの facts.csv / scenarios.csv を作る（計算を再現できるように残す）。
モデル世帯: 夫婦（30代・共働き・国保加入）＋3歳＋0歳。世帯年収を夫6:妻4で分ける。
概算の前提: 所得控除は基礎控除のみ、国保は各区分の百円未満切捨て、森林環境税（国税）は含めない。
使い方: PYTHONPATH=. python3 scripts/calc_pilot_facts.py
"""
import csv
import math

TODAY = "2026-12-05"
INCOMES = {"vlow": 3_000_000, "low": 5_000_000, "mid": 7_000_000, "high": 9_000_000}   # 世帯の給与収入合計
EXAM_INCOMES = {"low": 7_000_000, "mid": 9_000_000, "high": 11_000_000}   # 受験生世帯（親は40代後半〜50代）
SPLIT = (0.6, 0.4)                                                   # 夫・妻
BASIC = 430_000                                                      # 住民税の基礎控除（合計所得2,400万円以下）
CHILDREN = 2                                                         # 幼児ペルソナの子の数（3歳・0歳）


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
    "14100": dict(rate=0.10025, per_cap=5200,
                  url="https://www.city.yokohama.lg.jp/kurashi/koseki-zei-hoken/zeikin/y-shizei/kojin-shiminzei-kenminzei/kojin-shiminzei-shosai/kojin.html",
                  note="市民税8%+県民税2.025%、均等割 市3,900円（横浜みどり税900円を含む）+県1,300円（水源環境保全300円を含む）"),
}
WARD_CODES = [f"131{n:02d}" for n in range(1, 24) if n != 12]   # 世田谷区(13112)は先行収集済み
WARD_NAMES = {"13101": "千代田区", "13102": "中央区", "13103": "港区", "13104": "新宿区", "13105": "文京区",
              "13106": "台東区", "13107": "墨田区", "13108": "江東区", "13109": "品川区", "13110": "目黒区",
              "13111": "大田区", "13113": "渋谷区", "13114": "中野区", "13115": "杉並区", "13116": "豊島区",
              "13117": "北区", "13118": "荒川区", "13119": "板橋区", "13120": "練馬区", "13121": "足立区",
              "13122": "葛飾区", "13123": "江戸川区"}
for _c in WARD_CODES:   # 特別区は都税の仕組みが共通（特別区民税6%+都民税4%）
    TAX[_c] = dict(rate=0.10, per_cap=4000, url="https://www.tax.metro.tokyo.lg.jp/kazei/life/kojin_ju",
                   note="特別区民税6%+都民税4%、均等割3,000円+1,000円（東京都主税局の個人住民税の解説）")
ADJ = 2500   # 調整控除（基礎控除の差5万円×5%）。各団体の公式ページで最低額2,500円または5%の算式


DEPENDENT = 330_000   # 16歳以上19歳未満の扶養控除（住民税・一般扶養）
ADJ_DEPENDENT = 2500  # 扶養控除の差5万円（所得税38万円−住民税33万円）×5%


def nontax_limit(persons: int) -> int:
    """均等割・所得割がともにかからない合計所得の上限（1級地: 35万円×人数＋10万円、扶養等がいれば＋21万円）。"""
    return 350_000 * persons + 100_000 + (210_000 if persons > 1 else 0)


def exempt_flags(total: int, dependents: int = 0, kids: int = 0):
    """[夫, 妻] が住民税非課税か。夫の人数は本人＋同一生計配偶者（妻の所得58万円以下）＋扶養親族（16歳未満の子を含む）。
    妻は夫の控除対象配偶者でも、自分の判定は本人のみ（45万円）で行う。"""
    inc = [salary_income(a) for a in earners(total)]
    persons = 1 + (1 if inc[1] <= 580_000 else 0) + dependents + kids
    return [inc[0] <= nontax_limit(persons), inc[1] <= nontax_limit(1)]


def resident_tax(code: str, total: int, dependents: int = 0, kids: int = 0) -> int:
    """dependents は16〜18歳の扶養親族の数（扶養控除を受ける）。kids は16歳未満の子の数（控除はないが非課税判定の人数に入る）。
    収入の多い方（夫）が扶養控除を受けるとして計算する。非課税の人は0円。"""
    t = TAX[code]
    s = 0
    ex = exempt_flags(total, dependents, kids)
    for i, a in enumerate(earners(total)):
        if ex[i]:
            continue
        d = dependents if i == 0 else 0
        taxable = max(0, salary_income(a) - BASIC - DEPENDENT * d) // 1000 * 1000
        s += fl100(taxable * t["rate"] - ADJ - ADJ_DEPENDENT * d) + t["per_cap"]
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
    "14100": dict(med=(0.0833, 40870, 670000), sup=(0.0262, 13380, 260000), kid=(0.0034, 1770, 30000),
                  url="https://www.city.yokohama.lg.jp/kurashi/koseki-zei-hoken/kokuho/hokenryo/r7hokennryouritu.html"),
}
_UNIFIED = dict(med=(0.0751, 47600, 670000), sup=(0.0280, 17600, 260000), kid=(0.0027, 1873, 30000),
                url="https://www.city.suginami.tokyo.jp/s035/news/24763.html")   # 特別区統一保険料率（杉並区の公表ページ）
for _c in WARD_CODES:
    NHI[_c] = dict(_UNIFIED)
NHI["13114"] = dict(med=(0.0803, 47100, 670000), sup=(0.0294, 17400, 260000), kid=(0.0027, 1873, 30000),
                    url="http://www.city.tokyo-nakano.lg.jp/kurashi/hoken/hokenryo/keisan.html")
NHI["13123"] = dict(med=(0.0783, 48900, 670000), sup=(0.0284, 17400, 260000), kid=(0.0027, 1870, 30000),
                    url="https://www.city.edogawa.tokyo.jp/e053/kurashi/iryohoken/kokuho/hokenryou/keisan/hokenryo_kimarikata.html")
ADULTS, UNDER_SCHOOL = 2, 2   # 未就学児は医療・支援金分の均等割が5割軽減


def nhi_cut(total: int, under_school: int = UNDER_SCHOOL, school_age: int = 0) -> float:
    """均等割の7割・5割・2割軽減の率。判定は世帯の総所得金額等（基礎控除前）、被保険者は夫婦＋子。"""
    judge = sum(salary_income(a) for a in earners(total))
    n_earners = sum(1 for a in earners(total) if salary_income(a) > 0)
    return nhi_reduction_rate(judge, n_earners, ADULTS + under_school + school_age)


def nhi(code: str, total: int, under_school: int = UNDER_SCHOOL, school_age: int = 0) -> int:
    """under_school=未就学児の数、school_age=就学児（18歳以下）の数。子ども分の均等割は18歳以下が全額軽減。
    所得による均等割の軽減（7割・5割・2割）は、未就学児の5割軽減の前に適用する。"""
    n = NHI[code]
    base = sum(max(0, salary_income(a) - BASIC) for a in earners(total))
    if code == "14130":                      # 川崎市独自軽減: 16歳未満1人につき33万円を賦課基準額から控除
        base = max(0, base - 330_000 * under_school)
    keep = 1 - nhi_cut(total, under_school, school_age)
    head = (ADULTS + under_school * 0.5 + school_age) * keep
    out = 0
    for key, heads in (("med", head), ("sup", head), ("kid", ADULTS * keep)):
        rate, per, cap = n[key]
        out += min(cap, fl100(base * rate + per * heads))
    return out


# ---- 国保の介護分（40〜64歳の夫婦2人。所得割は賦課基準額に、均等割は2人分） ----
_C_UNI = ("https://www.city.suginami.tokyo.jp/s035/news/24763.html")
CARE = {  # (所得割率, 均等割額, 上限, 出典)
    "13112": (0.0243, 17800, 170000, "https://www.city.setagaya.lg.jp/documents/31618/1-1.pdf"),
    "14130": (0.0267, 15828, 170000, "https://www.city.kawasaki.jp/350/page/0000187752.html"),
    "11100": (0.0237, 16100, 170000, "https://www.city.saitama.lg.jp/001/153/002/004/p010020.html"),
    "14100": (0.0284, 16200, 170000, "https://www.city.yokohama.lg.jp/kurashi/koseki-zei-hoken/kokuho/hokenryo/r7hokennryouritu.html"),
}
for _c in WARD_CODES:
    CARE[_c] = (0.0243, 17800, 170000, _C_UNI)
CARE["13114"] = (0.0253, 17700, 170000, NHI["13114"]["url"])
CARE["13123"] = (0.0245, 17400, 170000, NHI["13123"]["url"])


def care_premium(code: str, total: int) -> int:
    rate, per, cap, _ = CARE[code]
    base = sum(max(0, salary_income(a) - BASIC) for a in earners(total))
    return min(cap, fl100(base * rate + per * ADULTS))


# ---- 保育料（0歳児・保育標準時間・第2子） ----
KAWASAKI_TIERS = [  # (市民税所得割額6%相当の下限, 第2子月額) 令和7年9月〜令和8年8月分の表
    (0, 1900), (48_600, 2450), (50_400, 3750), (60_000, 4700), (70_800, 5800), (84_600, 7050),
    (97_000, 8200), (108_600, 9450), (123_000, 10650), (138_600, 11900), (154_200, 13200),
    (169_000, 14450), (183_900, 16000), (204_600, 17400), (234_600, 18250), (258_600, 18900),
    (276_600, 19350), (301_000, 20950), (321_700, 22400), (341_200, 23350), (366_700, 23650),
    (397_000, 26050), (475_300, 26450),
]


def childcare_base(total: int) -> int:
    """父母の市民税所得割額（6%相当・税額控除前）の合計。住民税非課税の人は0円。"""
    ex = exempt_flags(total, kids=CHILDREN)
    return sum(0 if ex[i] else fl100(max(0, salary_income(a) - BASIC) // 1000 * 1000 * 0.06)
               for i, a in enumerate(earners(total)))


def kawasaki_childcare(total: int) -> int:
    base = childcare_base(total)
    monthly = [m for lo, m in KAWASAKI_TIERS if base >= lo][-1]
    return monthly * 12


YOKOHAMA_TIERS = [  # (市民税所得割額6%相当の下限, 第2子月額) 横浜市規則 別表第2・施設・保育標準時間。C階層(0円)・D1〜D27
    (0, 2300), (1, 2900), (10_001, 3500), (48_601, 4400), (50_401, 5100), (57_701, 5800), (77_101, 7100),
    (97_001, 8800), (102_601, 10200), (120_601, 11900), (138_601, 13300), (169_001, 14500), (174_901, 15600),
    (192_901, 21400), (211_201, 22600), (228_901, 23900), (246_701, 24800), (255_701, 25700), (264_701, 26800),
    (273_701, 27900), (282_701, 29000), (291_701, 30100), (301_001, 33100), (309_701, 36200), (335_801, 39300),
    (361_301, 39700), (387_701, 40000), (397_001, 42600),
]


def yokohama_monthly(base: int) -> int:
    return [m for lo, m in YOKOHAMA_TIERS if base >= lo][-1]


def yokohama_childcare(total: int) -> int:
    base = childcare_base(total)
    return yokohama_monthly(base) * 12


# ---- 高齢者夫妻（70代前半・年金のみ・国保） ----
SENIOR_PENSIONS = {"low": 3_000_000, "mid": 4_000_000, "high": 5_000_000}   # 夫婦の公的年金収入の合計
SENIOR_WIFE = 1_100_000        # 妻の年金収入（国民年金＋少額の厚生年金を想定）。残りを夫が受け取る
SPOUSE_ELDER = 380_000         # 住民税の老人控除対象配偶者（妻70歳以上・夫の合計所得900万円以下）
SENIOR_ADJ = 7_500             # 調整控除=(基礎控除の差5万円+配偶者控除の差10万円)×5%
URL_PENSION = "https://www.nenkin.go.jp/denshibenri_kojin/denshibenri_rorei/denshi_fuyo/shinsei_fuyo.files/fuyotebiki_kd20225.pdf"
URL_NONTAX = "https://www.city.minato.tokyo.jp/kazei/2025_zeiseikaisei_01.html"
SENIOR_HOUSEHOLD = ("夫婦（ともに70代前半・年金のみ・国保加入）。妻の年金収入は110万円（所得0円）、残りを夫が受け取る。"
                    "夫は65歳以上の公的年金等控除を受け、妻を老人控除対象配偶者とする。介護保険は第1号被保険者として夫婦それぞれに保険料がかかる")


def pension_income(a: int) -> int:
    """65歳以上・年金のみの雑所得（公的年金等控除は330万円まで110万円、330〜410万円は収入×25%+27.5万円）。"""
    if a <= 3_300_000:
        return max(0, a - 1_100_000)
    return int(a * 0.75 - 275_000)


def senior_incomes(total: int):
    return pension_income(total - SENIOR_WIFE), pension_income(SENIOR_WIFE)


def resident_tax_senior(code: str, total: int) -> int:
    t = TAX[code]
    h, w = senior_incomes(total)
    s = 0
    if h > 350_000 * 2 + 100_000 + 210_000:      # 夫は配偶者がいるため非課税限度101万円
        taxable = max(0, h - BASIC - SPOUSE_ELDER) // 1000 * 1000
        s += fl100(taxable * t["rate"] - SENIOR_ADJ) + t["per_cap"]
    if w > 450_000:                             # 妻の非課税限度45万円
        s += fl100(max(0, w - BASIC) // 1000 * 1000 * t["rate"] - 2500) + t["per_cap"]
    return s


def nhi_reduction_rate(judge: int, pension_earners: int, insured: int = 2) -> float:
    """均等割の7割・5割・2割軽減（令和8年度の判定基準）。judge=軽減判定所得。"""
    extra = 100_000 * max(0, pension_earners - 1)
    if judge <= 430_000 + extra:
        return 0.7
    if judge <= 430_000 + extra + 310_000 * insured:
        return 0.5
    if judge <= 430_000 + extra + 570_000 * insured:
        return 0.2
    return 0


def nhi_senior(code: str, total: int) -> int:
    n = NHI[code]
    h, w = senior_incomes(total)
    base = max(0, h - BASIC) + max(0, w - BASIC)
    judge = max(0, h - 150_000) + max(0, w - 150_000)       # 65歳以上は公的年金所得から15万円を引いて判定
    earners = sum(1 for a in (total - SENIOR_WIFE, SENIOR_WIFE) if a > 1_250_000)
    cut = nhi_reduction_rate(judge, earners)
    out = 0
    for key in ("med", "sup", "kid"):
        rate, per, cap = n[key]
        out += min(cap, fl100(base * rate + per * ADULTS * (1 - cut)))
    return out


# 第1号介護保険料（令和6〜8年度・年額）。
# (妻・低, 夫・低, 妻・中高, 夫・中, 夫・高, 出典, 年度, 補足)
#  低   = 世帯全員非課税（妻は年金等が82.65万円超120万円以下 → 第2段階相当、夫は120万円超 → 第3段階相当）
#  中高 = 妻は本人非課税で世帯に課税者あり（第5段階相当）
#  夫・中 = 夫の合計所得180万円、夫・高 = 同265万円。第6段階以上は年金所得を含む合計所得金額で判定するため、
#          各区の段階表で180万円・265万円が入る段階の金額を使う（区ごとに区分が違う）
CARE1 = {
    "13112": (36550, 48984, 75360, 94200, 105504, "https://www.city.setagaya.lg.jp/02061/2285.html", "2026", "夫は第7段階（180万円）・第8段階（265万円）"),
    "13102": (33960, 49080, 75600, 92280, 109680, "https://www.city.chuo.lg.jp/documents/3517/2026hokenryou.pdf", "2026", "夫は第7段階（180万円）・第8段階（265万円）"),
    "13103": (34560, 46080, 76800, 84480, 107520, "https://www.city.minato.tokyo.jp/kaigohoken/kenko/fukushi/kaigo/hokenryo.html", "2026",
              "夫は第7段階（125〜190万円）・第9段階（250〜350万円）"),
    "13104": (27720, 51480, 79200, 95040, 110880, "https://www.city.shinjuku.lg.jp/fukushi/file07_02_00006.html", "2026", "夫は第7段階（180万円）・第8段階（265万円）"),
    "13105": (31600, 50300, 73300, 91700, 102700, "https://www.city.bunkyo.lg.jp/tetsuzuki/kaigo/hokensyou/hokenryou/hokenryougaku.html", "2026", "夫は第7段階（180万円）・第8段階（265万円）"),
    "13111": (31680, 51480, 79200, 99000, 126720, "https://www.city.ota.tokyo.jp/seikatsu/fukushi/kaigo/kaigohoken.html", "2026", "夫は第7段階（180万円）・第9段階（260〜320万円）"),
    "13113": (20000, 35600, 60000, 92600, 111100, "https://www.city.shibuya.tokyo.jp/kenko/kaigo/kaigo-hoken/kaigo_hokenryo.html", "2026",
              "渋谷区は区の公費投入で低所得段階が大きく軽減されている。夫は第7段階（180万円）・第8段階（250〜375万円）"),
    "13117": (31324, 52836, 75500, 101900, 120800, "https://www.city.kita.lg.jp/socialcare-health/nursing/1001813/1001814.html", "2025",
              "出典ページは令和7年度の表（同じ計画期間の料率）。令和8年度の表示は未照合。夫は第7段階（125〜200万円）・第8段階（200〜300万円）"),
    "13118": (37368, 56883, 83040, 107952, 128712, "https://www.city.arakawa.tokyo.jp/a029/kaigo/kaigohokenryo/hokenryo.html", "2026",
              "夫は第7段階（125〜200万円）・第8段階（200〜350万円）"),
    "13119": (34000, 53500, 78200, 97800, 113400, "https://www.city.itabashi.tokyo.jp/kenko/kaigo/1003680/1003681.html", "2026",
              "妻の第5段階は基準額（月額6,520円×12、100円未満切捨て）から算出（取得できた表に行がなかった）。夫は第7段階・第8段階"),
    "14100": (27000, 46470, 79440, 100880, 123130, "https://www.city.yokohama.lg.jp/kenko-iryo-fukushi/fukushi-kaigo/koreisha-kaigo/kaigo-hoken/kaigo-hoken-hiyo/kaigohokenryo.html", "2026",
              "横浜市は第6段階が基準額で、段階番号は他市と異なる。夫は第9段階（160〜210万円）・第11段階（250〜320万円）"),
    "14130": (30210, 52990, 79090, 98870, 118640, "https://www.city.kawasaki.jp/350/cmsfiles/contents/0000125/125684/hokenryoudankai202408.pdf", "2026",
              "段階番号は表の崩れで特定できず、料率で対応づけた。夫は125〜200万円・200〜300万円の段階"),
    "11100": (30700, 52600, 76800, 99900, 115300, "https://www.city.saitama.lg.jp/002/003/003/001/001/p002553.html", "2026", "夫は第7段階（180万円）・第8段階（265万円）"),
    "13101": (32500, 46000, 67200, 87300, 100800, "https://www.city.chiyoda.lg.jp/koho/kurashi/hoken/riyosha/nofu/hokenryo-65.html", "2026",
              "夫は第7段階（120〜210万円）・第8段階（210〜320万円）"),
    "13106": (33900, 53400, 82800, 103500, 132500, "https://www.city.taito.lg.jp/kenkohukusi/korei/kaigohokenseido/shikumi/hokenryou.html", "2026",
              "夫は第7段階（125〜200万円）・第8段階（200〜300万円）"),
    "13110": (26040, 48360, 74400, 89280, 104160, "https://www.city.meguro.tokyo.jp/kaigohoken/kenkoufukushi/koureisha/65ijo.html", "2026",
              "夫は第7段階（125〜210万円）・第8段階（210〜320万円）"),
    "13116": (32364, 50964, 74400, 89280, 111600, "https://www.city.toshima.lg.jp/196/kenko/kaigo/kaigo/2108300935.html", "2026",
              "夫は第7段階（120〜210万円）・第8段階（210〜320万円）"),
    "13107": (29304, 54252, 79200, 99000, 132660, "https://www.city.sumida.lg.jp/kenko_fukushi/koureisya_kaigohoken/kaigo_riyou_houhou/kaigohokennryo.files/kaigohokenryoujapan.pdf", "2026",
              "夫は第7段階（125〜190万円）・第9段階（250〜350万円）。低所得段階の金額は軽減後かどうかページに明記がない"),
    "13120": (25680, 49680, 80040, 104160, 120120, "https://www.city.nerima.tokyo.jp/hokenfukushi/kaigohoken/hokenryo/65hokenryo.html", "2026",
              "夫は第7段階（120〜210万円）・第8段階（210〜320万円）"),
    "13122": (27165, 55977, 82320, 107016, 135828, "https://www.city.katsushika.lg.jp/kenkou/1000051/1002105/1002111.html", "2026",
              "夫は第7段階（125〜200万円）・第8段階（200〜300万円）"),
    "13123": (35520, 50160, 73200, 95160, 109800, "https://www.kaigo.city.edogawa.tokyo.jp/what/insurance-fee/", "2026",
              "夫は第7段階（120〜210万円）・第8段階（210〜320万円）"),
    "13115": (30720, 52680, 76800, 91440, 107520, "https://www.city.suginami.tokyo.jp/s040/1938.html", "2026",
              "夫は第7段階（125〜210万円）・第8段階（210〜320万円）"),
    "13114": (26300, 48900, 75200, 101600, 112900, "https://www.city.tokyo-nakano.lg.jp/reiki/reiki_honbun/q600RG00000578.html", "2026",
              "出典は中野区介護保険条例の別表。夫は第8項（150〜200万円）・第9項（200〜350万円）"),
    "13108": (29760, 48360, 74400, 96720, 119040, "https://www.city.koto.lg.jp/212101/fukushi/kaigohoken/sedo/documents/documents/r6tebikijapanese.pdf", "2026",
              "出典は第9期（令和6〜8年度）の手引き。夫は第7段階（125〜200万円）・第8段階（200〜300万円）"),
    "13121": (39360, 55560, 81000, 105360, 121560, "https://www.city.adachi.tokyo.jp/documents/75525/r8kaigohokenryou.pdf", "2026",
              "足立区は第5段階が基準額（月額6,750円）。夫は第7段階（120〜210万円）・第8段階（210〜320万円）。低所得段階は申請による区独自の軽減でさらに下がる場合があるが、申請なしの金額を使った"),
    "13109": (23400, 50700, 78000, 97500, 113100, "https://www.city.shinagawa.tokyo.jp/ct/pdf/20240515113026_5.pdf", "2026",
              "出典は月額の表で、年額は月額×12の算出値。妻は第3段階、夫は第4段階（低所得）、中高は妻が第6段階・夫が第8段階（180万円）・第9段階（265万円）"),
}

_LOW_NOTE = "世帯全員が住民税非課税の段階（妻は年金等82.65万円超120万円以下、夫は120万円超）"


def care1_premium(code: str, total: int):
    """夫婦2人分の年額。自治体の表が未確認なら None。"""
    if code not in CARE1:
        return None
    wl, hl, wm, hm_mid, hm_high = CARE1[code][:5]
    h, _w = senior_incomes(total)
    if h <= 1_010_000:
        return wl + hl
    return wm + (hm_mid if h <= 2_000_000 else hm_high)


EXAM_HOUSEHOLD = ("夫婦（40代後半〜50代・共働き・国保加入）と、高校3年生の子1人（17歳。受験生）。世帯の給与収入を夫6割・妻4割とし、"
                  "扶養控除は収入の多い夫が受ける。夫婦とも40〜64歳のため国保の介護分がかかる")
HOUSEHOLD = "夫婦（30代・共働き・国保加入）と3歳・0歳の子。世帯の給与収入を夫6割・妻4割とし、3歳児・0歳児とも認可保育所（標準時間）を利用"

UNIFIED_WARDS = [c for c in WARD_CODES if c not in ("13114", "13123")]

_FREE = "令和7年9月から東京都の第1子無償化により、認可保育施設の基本保育料が全員無償（0歳児が第2子のモデル世帯は以前から無償）。延長保育料・実費は別"
WARD_CHILDCARE = {   # code -> (note, 出典URL)
    "13101": (_FREE, "https://www.city.chiyoda.lg.jp/koho/kosodate/hoiku/hoikuryo.html"),
    "13102": (_FREE, "https://www.city.chuo.lg.jp/a0021/kosodate/kosodate/hoikuen/hoiku/ninkahoiku/hoikuryosansyutu.html"),
    "13103": (_FREE, "https://www.city.minato.tokyo.jp/kodomo/kodomo/kodomo/hoikuen/27hoikuryo.html"),
    "13104": (_FREE, "https://www.city.shinjuku.lg.jp/kodomo/hoiku01_000002.html"),
    "13105": (_FREE, "https://www.city.bunkyo.lg.jp/b023/p001766.html"),
    "13106": (_FREE, "https://www.city.taito.lg.jp/kosodatekyouiku/kosodate/mokutei/hoiku_youjikyouiku/hoikutakuji/youji_mushou/ninkamusyouka.html"),
    "13107": (_FREE, "https://www.city.sumida.lg.jp/kosodate_kyouiku/kosodate_site/azukeru/hoikuen/zaien/zaienchuunotebiki.files/R8zaientebiki.pdf"),
    "13108": (_FREE, "https://www.city.koto.lg.jp/280308/daiissimusyouka.html"),
    "13109": (_FREE, "https://www.city.shinagawa.tokyo.jp/PC/kodomo/kodomo-hoyou/kodomo-hoyou-hoikuen/hpg000028019.html"),
    "13110": (_FREE, "https://www.city.meguro.tokyo.jp/hoiku/kosodatekyouiku/hoikuennado/hoikuryo.html"),
    "13111": (_FREE, "https://www.city.ota.tokyo.jp/seikatsu/kodomo/hoiku/hoikuryo/ketteihouhou.html"),
    "13113": (_FREE, "https://www.city.shibuya.tokyo.jp/kodomo/hoiku/hoikuryo/hoikuryo.html"),
    "13114": (_FREE, "https://www.city.tokyo-nakano.lg.jp/kosodate/kosodatesite_ohirune/mokuteki/hoikuen/hoikuen/hoikuryohojyo/hoikryo.html"),
    "13115": (_FREE, "https://www.city.suginami.tokyo.jp/s058/1071.html"),
    "13116": (_FREE, "https://www.city.toshima.lg.jp/260/kosodate/kosodate/hoikuen/nyuen/hoikuryo/004470.html"),
    "13117": ("北区は0〜2歳児の第2子以降の基本保育料が無償（0歳児が第2子のモデル世帯は0円）。第1子の扱いは区公式ページで要確認。延長保育料・実費は別",
              "https://www.city.kita.tokyo.jp/k-hoiku/kosodate/hoikuen/hoikuen/moshikomi/hoikuryo/index.html"),
    "13118": (_FREE, "https://www.city.arakawa.tokyo.jp/a037/kosodate/hoikuen/hoikuryo.html"),
    "13119": (_FREE, "https://www.city.itabashi.tokyo.jp/kosodate/azukeru/ninka/1004133.html"),
    "13120": (_FREE, "https://www.city.nerima.tokyo.jp/kosodatekyoiku/kodomo/hoiku/hoikuen/zaien/hoikuryou/hoikuryou.html"),
    "13121": (_FREE, "https://www.city.adachi.tokyo.jp/kodomo-unei/k-kyoiku/kosodate/hoikuen-hoikuryo.html"),
    "13122": (_FREE, "https://www.city.katsushika.lg.jp/kosodate/1000056/1002333/1039584.html"),
    "13123": (_FREE, "https://www.city.edogawa.tokyo.jp/e048/qa/kosodate/kosodate/hoiku/hoikuryo.html"),
}

_AGE = "0歳から18歳に達した日以降の最初の3月31日まで。保険診療の自己負担分を助成"
WARD_MEDICAL = {   # code -> (text, 出典URL)。所得制限は公式ページに記載があるものだけ「なし」と書く
    "13101": (_AGE + "（所得制限の記載なし）", "https://www.city.chiyoda.lg.jp/koho/kosodate/teate/kodomoiryo.html"),
    "13102": (_AGE + "。所得制限なし。入院時の食事療養標準負担額も助成", "https://www.city.chuo.lg.jp/a0020/kosodate/kosodate/teatejosei/iryouhijosei/akimoto.html"),
    "13103": (_AGE + "。入院時の食事療養標準負担額も助成（所得制限の記載なし）", "https://www.city.minato.tokyo.jp/kosodatesien/kodomo/kate/kodomoiryo.html"),
    "13104": ("0歳から18歳年度末までの子どもの医療費（保険診療の自己負担分）を助成。詳細は区公式ページ", "https://www.city.shinjuku.lg.jp/kodomo/file03_04_00003.html"),
    "13105": (_AGE + "（所得制限の記載なし）", "https://www.city.bunkyo.lg.jp/b022/p001459/index.html"),
    "13106": (_AGE + "（所得制限の記載なし）", "https://www.city.taito.lg.jp/kosodatekyouiku/kosodate/mokutei/teate_josei/iryohijosei/annai.html"),
    "13107": (_AGE + "（所得制限の記載なし）", "https://www.city.sumida.lg.jp/kosodate_kyouiku/kosodate_site/teate_jyosei_shien/teate_zyosei/jyosei/nyuuyouji_iryouhi.html"),
    "13108": (_AGE + "。保護者の所得制限なし", "https://www.city.koto.lg.jp/281011/kodomo/kosodate/teate/5844.html"),
    "13109": (_AGE + "。入院時の食事代も助成（所得制限の記載なし）", "https://www.city.shinagawa.tokyo.jp/PC/kodomo/kodomo-iryohizyosei/hpg000017744.html"),
    "13110": (_AGE + "。入院時の食事療養標準負担額も助成（所得制限の記載なし）", "https://www.city.meguro.tokyo.jp/kosodateshien/kosodatekyouiku/kosodate/toha.html"),
    "13111": (_AGE + "。入院時の食事療養標準負担額も助成（所得制限の記載なし）", "https://www.city.ota.tokyo.jp/seikatsu/kodomo/teate/kodomonyuui.html"),
    "13113": (_AGE + "。保護者の所得制限なし", "https://www.city.shibuya.tokyo.jp/kodomo/kodomo-teate-josei/iryo-josei/kodomo_ij.html"),
    "13114": (_AGE + "。所得制限なし", "http://www.city.tokyo-nakano.lg.jp/kosodate/kosodatesite_ohirune/mokuteki/teate/iryohijyosei/kodomoiryojyosei.html"),
    "13115": (_AGE + "。入院時の食事療養標準負担額は対象外（所得制限の記載なし）", "https://www.city.suginami.tokyo.jp/s053/1043.html"),
    "13116": (_AGE + "。保護者の所得制限なし", "https://www.city.toshima.lg.jp/261/kosodate/kosodate/teate-jose/015729.html"),
    "13117": (_AGE + "。保護者の所得制限なし。入院時の食事療養費は対象外", "https://www.city.kita.tokyo.jp/k-mirai/kosodate/teate/kodomo/gaiyo.html"),
    "13118": (_AGE + "。所得制限なし。入院時の食事療養標準負担額は対象外", "https://www.city.arakawa.tokyo.jp/a035/kosodate/teate/iryohijyosei.html"),
    "13119": (_AGE + "。入院時の食事療養標準負担額は対象外（所得制限の記載なし）", "https://www.city.itabashi.tokyo.jp/kosodate/teate/iryohi/1053428/1053072.html"),
    "13120": (_AGE + "。入院時の食事代も助成。保護者の所得制限なし", "https://www.city.nerima.tokyo.jp/kosodatekyoiku/kodomo/teateiryo/josei.html"),
    "13121": (_AGE + "。保護者の所得制限なし。入院時の食事代は令和7年10月から還付申請で助成", "https://www.city.adachi.tokyo.jp/oyako/k-kyoiku/kosodate/teate-iryohijose.html"),
    "13122": (_AGE + "。保護者の所得制限なし", "https://www.city.katsushika.lg.jp/faq/1030278/1007663/1008612/1008694.html"),
    "13123": (_AGE + "。保護者の所得制限なし。入院時の食事代も助成", "https://www.city.edogawa.tokyo.jp/e049/kosodate/kosodate/teateshien/iryoujosei.html"),
}


URL_018 = "https://www.fukushi.metro.tokyo.lg.jp/kodomo/kosodate/018/index.html"
URL_BABYFIRST = "https://www.fukushi.metro.tokyo.lg.jp/kodomo/shussan/tokyo_shussankosodateouen"
PERINATAL_TOKYO = ("東京都出産・子育て応援事業（赤ちゃんファースト）：令和8年度生まれは育児用品等と交換できる10万円相当のギフト、"
                   "令和8年1月以降の出生はさらに3万円相当（赤ちゃんファースト＋）。区独自の出産祝い等は未調査")


def main():
    scen = [(f"toddler_{k}", "toddler", "幼児がいる家庭", f"世帯年収{v // 10000}万円", v, HOUSEHOLD)
            for k, v in INCOMES.items()]
    scen += [(f"exam_{k}", "exam", "大学受験生がいる家庭", f"世帯年収{v // 10000}万円", v, EXAM_HOUSEHOLD)
             for k, v in EXAM_INCOMES.items()]
    scen += [(f"senior_{k}", "senior", "高齢者夫妻", f"年金収入{v // 10000}万円（夫婦合計）", v, SENIOR_HOUSEHOLD)
             for k, v in SENIOR_PENSIONS.items()]
    with open("data/scenarios.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario_id", "persona_id", "persona_label", "label", "annual_income_yen", "household_note"])
        w.writerows(scen)

    rows = []

    def add(code, sid, item, amount=None, text="", note="", url="", fy="2026", status="confirmed"):
        rows.append([code, sid, item, status, "" if amount is None else amount, text, note, url, fy if status == "confirmed" else "", TODAY if status == "confirmed" else ""])

    for k, v in INCOMES.items():
        sid = f"toddler_{k}"
        for code in ("13112", "14130", "11100", "14100", *WARD_CODES):
            ex = exempt_flags(v, kids=CHILDREN)
            add(code, sid, "resident_tax", resident_tax(code, v, kids=CHILDREN),
                note=f"{TAX[code]['note']}。所得控除は基礎控除のみ・調整控除あり・森林環境税1,000円は含めない概算。給与所得は令和8年度の算式"
                     + ("。夫は合計所得が非課税限度（本人・妻・子2人の4人で171万円）以下のため住民税がかからない想定（妻の所得が58万円以下で同一生計配偶者）" if ex[0] else ""),
                url=TAX[code]["url"])
            add(code, sid, "national_health_insurance", nhi(code, v),
                note="医療分・支援金分・子ども分の合計（介護分なし）。未就学児の均等割5割軽減、子ども分の18歳未満均等割は全額軽減。"
                     + (f"世帯の総所得金額等が基準以下のため、均等割の{int(nhi_cut(v) * 10)}割軽減を先に適用（子ども分にも適用した想定で、自治体の運用は未照合）。" if nhi_cut(v) else "所得による均等割軽減は対象外の所得。")
                     + "概算（端数処理は各自治体で異なる）"
                     + ("。川崎市独自の軽減（16歳未満1人につき33万円を賦課基準額から控除）を適用" if code == "14130" else "")
                     + ("。特別区の統一保険料率（区長会で統一）。出典は杉並区の公表ページ、他区の個別ページとの照合は未実施" if code in UNIFIED_WARDS else ""),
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

        add("14100", sid, "childcare_fee", yokohama_childcare(v),
            note="3歳・0歳とも認可保育所（施設型・標準時間）。0歳児は第2子の月額×12、3歳以上児は無料。階層は父母の市民税所得割額（6%相当）の合計で判定。階層の境目は横浜市規則 別表第2（令和8年度）。所得割額の算定は税額控除前として試算（横浜市の算定細則は規則本文に記載がなく、境目付近の世帯では階層が変わる場合がある）",
            url="https://cgi.city.yokohama.lg.jp/somu/reiki/reiki_honbun/g202RG00001826.html", fy="2026")
        add("14100", sid, "child_medical_aid", text="0歳から18歳年度末まで、通院・入院とも全額助成、所得制限なし（令和8年6月から）",
            url="https://www.city.yokohama.lg.jp/kenko-iryo-fukushi/kenko-iryo/iryohijosei/shoni/child.html")
        for code in WARD_CODES:
            add(code, sid, "childcare_fee", 0, note=WARD_CHILDCARE[code][0], url=WARD_CHILDCARE[code][1])
            add(code, sid, "child_medical_aid", text=WARD_MEDICAL[code][0], url=WARD_MEDICAL[code][1])

        for code in ("13112", *WARD_CODES):
            add(code, sid, "child_cash_support", -60000 * CHILDREN,
                note=f"都内在住の0〜18歳に月額5,000円（年6万円）、所得制限なし。モデル世帯は子{CHILDREN}人（3歳・0歳）で年間満額として計算。令和8年度の子育て応援+（0〜14歳に11,000円を1回）は一時給付のため含めない",
                url=URL_018)
            add(code, sid, "perinatal_gift", text=PERINATAL_TOKYO, url=URL_BABYFIRST)
        for code in ("14130", "11100", "14100"):
            add(code, sid, "child_cash_support", status="unconfirmed",
                note="東京都の018サポートに相当する継続的な定額給付は、公式資料で確認できていない（国の児童手当は全国共通のため比べていない）")
            add(code, sid, "perinatal_gift", status="unconfirmed",
                note="国の妊婦のための支援給付（全国共通）以外の市独自の出産時給付は、確認できていない")

    medical = {(r[0]): r for r in rows if r[1] == "toddler_mid" and r[2] == "child_medical_aid"}
    for k, v in EXAM_INCOMES.items():
        sid = f"exam_{k}"
        for code in ("13112", "14130", "11100", "14100", *WARD_CODES):
            add(code, sid, "resident_tax", resident_tax(code, v, dependents=1),
                note=f"{TAX[code]['note']}。扶養控除（16〜18歳・33万円）を収入の多い夫が受け、調整控除に扶養分を加算。その他の所得控除は基礎控除のみ・森林環境税は含めない概算。給与所得は令和8年度の算式",
                url=TAX[code]["url"])
            add(code, sid, "national_health_insurance", nhi(code, v, under_school=0, school_age=1),
                note="医療分・支援金分・子ども分の合計（介護分は別項目）。夫婦と17歳の子の3人で均等割。子ども分の均等割は18歳以下が全額軽減のため夫婦2人分。所得による均等割軽減は対象外の所得。概算（端数処理は各自治体で異なる）"
                     + ("。特別区の統一保険料率（出典は杉並区の公表ページ、他区の個別ページとの照合は未実施）" if code in UNIFIED_WARDS or code == "13112" else ""),
                url=NHI[code]["url"])
            rate, per, cap, url = CARE[code]
            add(code, sid, "long_term_care_premium", care_premium(code, v),
                note=f"国保の介護納付金分（40〜64歳）。所得割{rate * 100:.2f}%（賦課基準額）＋均等割{per:,}円×夫婦2人、上限{cap:,}円。概算"
                     + ("。横浜市は出典ページが令和7年度の料率表で、令和8年度の改定は未確認" if code == "14100" else "")
                     + ("。中野区の率は事業概要（令和8年度）の表の列を読み替えたもので、計算方法ページでの照合は未実施" if code == "13114" else ""),
                url=url)
            if code in medical:
                add(code, sid, "child_medical_aid", text=medical[code][5], url=medical[code][7])
            if code in ("13112", *WARD_CODES):
                add(code, sid, "child_cash_support", -60000,
                    note="都内在住の0〜18歳に月額5,000円（年6万円）、所得制限なし。モデル世帯は子1人（17歳）で年間満額として計算",
                    url=URL_018)
            else:
                add(code, sid, "child_cash_support", status="unconfirmed",
                    note="東京都の018サポートに相当する継続的な定額給付は、公式資料で確認できていない（国の児童手当は全国共通のため比べていない）")

    for k, v in SENIOR_PENSIONS.items():
        sid = f"senior_{k}"
        for code in ("13112", "14130", "11100", "14100", *WARD_CODES):
            add(code, sid, "resident_tax", resident_tax_senior(code, v),
                note=f"{TAX[code]['note']}。夫は公的年金等控除後の所得に基礎控除と老人控除対象配偶者控除（38万円）、調整控除あり。夫の所得が101万円以下、妻が45万円以下なら非課税。社会保険料控除など他の控除は含めない概算。森林環境税は含めない",
                url=TAX[code]["url"])
            add(code, sid, "national_health_insurance", nhi_senior(code, v),
                note="医療分・支援金分・子ども分の合計（65〜74歳は介護分なし）。賦課基準額は年金所得−43万円。均等割は低所得の軽減（7割・5割・2割）を適用（子ども分にも適用した想定で、自治体の運用は未照合）。概算（端数処理は各自治体で異なる）"
                     + ("。特別区の統一保険料率（出典は杉並区の公表ページ、他区の個別ページとの照合は未実施）" if code in UNIFIED_WARDS or code == "13112" else ""),
                url=NHI[code]["url"])
            amt = care1_premium(code, v)
            if amt is None:
                add(code, sid, "long_term_care_premium_1", status="unconfirmed",
                    note="第1号介護保険料（令和6〜8年度）の段階表を、公式ページでまだ確認できていない")
            else:
                info = CARE1[code]
                low = amt == info[0] + info[1]
                add(code, sid, "long_term_care_premium_1", amt,
                    note="第1号介護保険料（夫婦2人分・年額）。" + (_LOW_NOTE if low else "妻は本人非課税で世帯に課税者がいる段階。夫は本人課税で、年金所得を含む合計所得金額で判定")
                         + ("。" + info[7] if info[7] and not low else ""),
                    url=info[5], fy=info[6])

    with open("data/facts.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["muni_code", "scenario_id", "item_id", "status", "amount_yen", "text", "note", "source_url", "fiscal_year", "checked_on"])
        w.writerows(rows)


if __name__ == "__main__":
    main()
