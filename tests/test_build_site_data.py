import json

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from scripts.build_site_data import build_site_data, write_site_data


def _gdf():
    rows = [("A", "甲市", box(0, 0, 100, 100)), ("B", "乙市", box(100, 0, 200, 100)),
            ("C", "丙市", box(200, 0, 300, 100))]
    return gpd.GeoDataFrame(
        {"muni_code": [r[0] for r in rows], "name": [r[1] for r in rows], "pref": ["東京都"] * 3,
         "wards": [[], [], []]},
        geometry=[r[2] for r in rows], crs="EPSG:6677")


def _tables():
    items = pd.DataFrame([{"item_id": "tax", "label": "住民税", "kind": "amount", "required": "true", "personas": "toddler"}])
    scen = pd.DataFrame([{"scenario_id": "s1", "persona_id": "toddler", "persona_label": "幼児", "label": "x",
                          "annual_income_yen": "5000000", "household_note": ""}])
    targets = pd.DataFrame([{"muni_code": "A", "name": "甲市", "status": "collected"},
                            {"muni_code": "B", "name": "乙市", "status": "collected"},
                            {"muni_code": "C", "name": "丙市", "status": "pending"}])
    facts = pd.DataFrame([{"muni_code": c, "scenario_id": "s1", "item_id": "tax", "status": "confirmed",
                           "amount_yen": "100", "text": "", "note": "", "source_url": "https://e.jp/",
                           "fiscal_year": "2026", "checked_on": "2026-12-01"} for c in "AB"])
    urls = pd.DataFrame([{"muni_code": "C", "url": "https://c.example.jp/"}])
    return items, scen, targets, facts, urls


def test_outputs_five_json_with_collected_flags_and_only_collected_boundaries():
    out = build_site_data(*_tables(), _gdf(), "2026-12-05")
    assert set(out) == {"compare", "municipalities", "adjacency", "boundaries", "official_urls"}
    flags = {m["code"]: m["collected"] for m in out["municipalities"]}
    assert flags == {"A": True, "B": True, "C": False}
    assert out["official_urls"] == {"C": "https://c.example.jp/"}
    assert {f["properties"]["code"] for f in out["boundaries"]["features"]} == {"A", "B"}
    assert out["compare"]["generated_on"] == "2026-12-05"
    assert [n["code"] for n in out["adjacency"]["A"]] == ["B"]


def test_write_site_data_writes_files(tmp_path):
    out = build_site_data(*_tables(), _gdf(), "2026-12-05")
    write_site_data(out, tmp_path)
    assert json.loads((tmp_path / "compare.json").read_text(encoding="utf-8"))["generated_on"] == "2026-12-05"
    assert (tmp_path / "boundaries.json").exists()
