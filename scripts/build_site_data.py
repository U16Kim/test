"""site/data/*.json を作る。使い方:
PYTHONPATH=. python3 scripts/build_site_data.py --raw data/raw/N03-21_210101.json --today 2026-12-05
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from kmachi.compare import build_compare
from kmachi.geo import build_adjacency, build_geojson, build_master, load_boundaries
from kmachi.schema import load_table, validate_facts, validate_items


def build_site_data(items, scenarios, targets, facts, official_urls, gdf, today):
    errors = validate_items(items) + validate_facts(facts, items, scenarios, targets)
    if errors:
        raise ValueError("facts に誤りがあります:\n" + "\n".join(errors))
    collected = set(targets.loc[targets["status"] == "collected", "muni_code"])
    master = build_master(gdf)
    for m in master:
        m["collected"] = m["code"] in collected
    return {
        "compare": build_compare(facts, items, scenarios, targets, today),
        "municipalities": master,
        "adjacency": build_adjacency(gdf),
        "boundaries": build_geojson(gdf, sorted(collected)),
        "official_urls": dict(zip(official_urls["muni_code"], official_urls["url"])),
    }


def write_site_data(out, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, obj in out.items():
        (out_dir / f"{name}.json").write_text(
            json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", nargs="+", required=True)
    ap.add_argument("--today", required=True)
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out", default="site/data")
    a = ap.parse_args()
    d = Path(a.data_dir)
    urls_path = d / "official_urls.csv"
    urls = load_table(str(urls_path)) if urls_path.exists() else pd.DataFrame(columns=["muni_code", "url"])
    out = build_site_data(
        load_table(str(d / "items.csv")), load_table(str(d / "scenarios.csv")),
        load_table(str(d / "targets.csv")), load_table(str(d / "facts.csv")),
        urls, load_boundaries(a.raw), a.today)
    write_site_data(out, a.out)


if __name__ == "__main__":
    main()
