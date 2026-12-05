import json

import geopandas as gpd
from shapely.geometry import box, mapping

from kmachi.geo import (DESIGNATED_CITY_CODES, build_adjacency, build_geojson,
                        build_master, load_boundaries, ward_neighbors)


def _gdf(rows):
    return gpd.GeoDataFrame(
        {"muni_code": [r[0] for r in rows], "name": [r[1] for r in rows], "pref": ["東京都"] * len(rows)},
        geometry=[r[2] for r in rows], crs="EPSG:6677")


def test_designated_city_codes_pinned():
    assert DESIGNATED_CITY_CODES["横浜市"] == "14100"
    assert DESIGNATED_CITY_CODES["川崎市"] == "14130"
    assert DESIGNATED_CITY_CODES["相模原市"] == "14150"
    assert DESIGNATED_CITY_CODES["さいたま市"] == "11100"
    assert DESIGNATED_CITY_CODES["千葉市"] == "12100"


def test_wards_of_designated_city_are_dissolved_to_one_city(tmp_path):
    def feat(code, ward, poly):
        return {"type": "Feature", "geometry": mapping(poly),
                "properties": {"N03_001": "神奈川県", "N03_002": None, "N03_003": "横浜市",
                               "N03_004": ward, "N03_007": code}}
    fc = {"type": "FeatureCollection", "features": [
        feat("14101", "鶴見区", box(139.0, 35.0, 139.1, 35.1)),
        feat("14102", "神奈川区", box(139.1, 35.0, 139.2, 35.1))]}
    p = tmp_path / "n03.json"
    p.write_text(json.dumps(fc), encoding="utf-8")
    gdf = load_boundaries(str(p))
    assert list(gdf["muni_code"]) == ["14100"]
    assert list(gdf["name"]) == ["横浜市"]
    assert list(gdf["pref"]) == ["神奈川県"]
    assert build_master(gdf) == [{"code": "14100", "name": "横浜市", "pref": "神奈川県",
                                  "wards": ["鶴見区", "神奈川区"]}]


def test_adjacency_uses_shared_boundary_length_and_ignores_corner_touch():
    a, b, c = box(0, 0, 10, 10), box(10, 0, 20, 10), box(10, 10, 20, 20)
    adj = build_adjacency(_gdf([("00001", "A", a), ("00002", "B", b), ("00003", "C", c)]))
    assert adj["00001"] == [{"code": "00002", "shared_m": 10.0}]  # C は角だけで接する


def test_adjacency_sorted_by_shared_length_desc():
    a, b, d = box(0, 0, 30, 10), box(0, 10, 30, 20), box(30, 0, 40, 10)
    adj = build_adjacency(_gdf([("00001", "A", a), ("00002", "B", b), ("00004", "D", d)]))
    assert adj["00001"] == [{"code": "00002", "shared_m": 30.0}, {"code": "00004", "shared_m": 10.0}]


def test_ward_neighbors_excludes_wards_and_dedups():
    adj = {"13101": [{"code": "13102", "shared_m": 5.0}, {"code": "11203", "shared_m": 3.0}],
           "13102": [{"code": "13101", "shared_m": 5.0}, {"code": "11203", "shared_m": 2.0}]}
    assert ward_neighbors(adj, ["13101", "13102"]) == ["11203"]


def test_build_geojson_keeps_only_requested_codes_in_wgs84():
    gdf = _gdf([("00001", "A", box(0, 0, 10, 10)), ("00002", "B", box(10, 0, 20, 10))])
    fc = build_geojson(gdf, ["00002"], tolerance_m=1.0)
    assert fc["type"] == "FeatureCollection"
    assert [f["properties"]["code"] for f in fc["features"]] == ["00002"]
    lon, lat = fc["features"][0]["geometry"]["coordinates"][0][0]
    assert 120 < lon < 150 and 20 < lat < 50


def test_designated_city_without_registered_code_derives_it_from_ward_codes(tmp_path):
    def feat(code, ward, poly):
        return {"type": "Feature", "geometry": mapping(poly),
                "properties": {"N03_001": "大阪府", "N03_002": None, "N03_003": "大阪市",
                               "N03_004": ward, "N03_007": code}}
    fc = {"type": "FeatureCollection", "features": [
        feat("27103", "福島区", box(135.0, 34.0, 135.1, 34.1)),
        feat("27102", "此花区", box(135.1, 34.0, 135.2, 34.1))]}
    p = tmp_path / "osaka.json"
    p.write_text(json.dumps(fc), encoding="utf-8")
    assert list(load_boundaries(str(p))["muni_code"]) == ["27100"]
