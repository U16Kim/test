"""公開前チェック。問題があれば内容を表示して終了コード1。
使い方: PYTHONPATH=. python3 scripts/check_release.py --today 2026-12-05
"""
import argparse
import sys
from datetime import date
from pathlib import Path

from kmachi.schema import load_table, validate_facts, validate_items

DISCLAIMER = "モデル世帯の試算です。実際の金額は世帯の状況により異なります。"


def stale_facts(facts, today: str, max_age_days: int = 366) -> list[str]:
    now = date.fromisoformat(today)
    out = []
    for n, r in enumerate(facts.itertuples(index=False), start=2):
        if r.status != "confirmed":
            continue
        age = (now - date.fromisoformat(r.checked_on)).days
        if age > max_age_days:
            out.append(f"facts {n}行目 muni_code={r.muni_code} item_id={r.item_id} 確認日 {r.checked_on} から {age} 日たっています")
    return out


def disclaimer_present(html: str) -> bool:
    return DISCLAIMER in html and 'id="checked-on"' in html


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", required=True)
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--html", default="site/index.html")
    a = ap.parse_args()
    d = Path(a.data_dir)
    items, scen, targets, facts = (load_table(str(d / f"{n}.csv")) for n in ("items", "scenarios", "targets", "facts"))
    problems = validate_items(items) + validate_facts(facts, items, scen, targets) + stale_facts(facts, a.today)
    if not disclaimer_present(Path(a.html).read_text(encoding="utf-8")):
        problems.append(f"{a.html} に免責文または確認日の欄（id=\"checked-on\"）がありません")
    for p in problems:
        print("NG:", p)
    if problems:
        sys.exit(1)
    print("OK: 公開前チェックに問題はありません")


if __name__ == "__main__":
    main()
