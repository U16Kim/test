"""行政区域データ（国土数値情報 N03 形式）から、マスタ・隣接関係・地図用 GeoJSON を作る。"""
from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd

PROJECTED_CRS = "EPSG:6677"  # JGD2011 平面直角座標系 IX 系（関東）。長さをメートルで測る

# 政令市の名前（N03_003 に入る）。区を市に束ねる対象。
DESIGNATED_CITY_NAMES = frozenset([
    "札幌市", "仙台市", "さいたま市", "千葉市", "横浜市", "川崎市", "相模原市", "新潟市", "静岡市", "浜松市",
    "名古屋市", "京都市", "大阪市", "堺市", "神戸市", "岡山市", "広島市", "北九州市", "福岡市", "熊本市"])

# 市コード。実データで確認済みのもの。ここにない政令市は、区コードの最小値の下1桁を0にして求める
# （例: 大阪市の区 27102〜 → 27100。全国地方公共団体コードの付番規則）。
DESIGNATED_CITY_CODES = {
    "さいたま市": "11100", "千葉市": "12100", "横浜市": "14100", "川崎市": "14130", "相模原市": "14150"}


def load_boundaries(paths: str | list[str]) -> gpd.GeoDataFrame:
    """N03 形式の GeoJSON を読み、政令市の区を市に束ねる。列は muni_code, name, pref, geometry。"""
    if isinstance(paths, str):
        paths = [paths]
    raw = pd.concat([gpd.read_file(p) for p in paths], ignore_index=True)
    raw = gpd.GeoDataFrame(raw, geometry="geometry", crs=gpd.read_file(paths[0]).crs or "EPSG:4326")
    city = raw["N03_003"].where(raw["N03_003"].isin(DESIGNATED_CITY_NAMES))
    derived = raw.groupby(city)["N03_007"].min().map(lambda c: c[:-1] + "0").to_dict()
    codes = {name: DESIGNATED_CITY_CODES.get(name, derived[name]) for name in derived}
    wards = raw.groupby(city)["N03_004"].agg(list).to_dict()
    out = gpd.GeoDataFrame({
        "muni_code": [codes[c] if isinstance(c, str) else code
                      for c, code in zip(city, raw["N03_007"])],
        "name": [c if isinstance(c, str) else n for c, n in zip(city, raw["N03_004"])],
        "pref": raw["N03_001"],
        "wards": [wards[c] if isinstance(c, str) else [] for c in city]},
        geometry=raw.geometry, crs=raw.crs)
    out = out.dissolve(by="muni_code", aggfunc="first").reset_index()
    return out.to_crs(PROJECTED_CRS)[["muni_code", "name", "pref", "wards", "geometry"]]


def build_master(gdf: gpd.GeoDataFrame) -> list[dict]:
    """全国の自治体リスト。政令市には、区の名前（wards）も付ける。"""
    out = []
    for r in gdf.sort_values("muni_code").itertuples(index=False):
        item = {"code": r.muni_code, "name": r.name, "pref": r.pref}
        if r.wards:
            item["wards"] = list(r.wards)
        out.append(item)
    return out


def build_adjacency(gdf: gpd.GeoDataFrame, min_shared_m: float = 1.0) -> dict[str, list[dict]]:
    """境界を min_shared_m 以上の長さで接する自治体を、接する長さの降順で返す（角だけの接触は除く）。"""
    codes = list(gdf["muni_code"])
    geoms = list(gdf.geometry)
    boundaries = [g.boundary for g in geoms]
    index = gdf.sindex
    adj: dict[str, list[dict]] = {}
    for i, g in enumerate(geoms):
        found = []
        for j in index.query(g, predicate="intersects"):
            if j == i:
                continue
            length = boundaries[i].intersection(boundaries[j]).length
            if length >= min_shared_m:
                found.append({"code": codes[j], "shared_m": round(float(length), 1)})
        found.sort(key=lambda d: (-d["shared_m"], d["code"]))
        adj[codes[i]] = found
    return adj


def ward_neighbors(adjacency: dict[str, list[dict]], ward_codes: list[str]) -> list[str]:
    wards = set(ward_codes)
    found = {n["code"] for w in ward_codes for n in adjacency.get(w, [])}
    return sorted(found - wards)


def build_geojson(gdf: gpd.GeoDataFrame, codes: list[str], tolerance_m: float = 50.0) -> dict:
    """指定コードだけを単純化し、緯度経度（EPSG:4326）の FeatureCollection にする。"""
    sub = gdf[gdf["muni_code"].isin(codes)].copy()
    sub["geometry"] = sub.geometry.simplify(tolerance_m, preserve_topology=True)
    sub = sub.rename(columns={"muni_code": "code"})[["code", "name", "pref", "geometry"]].to_crs("EPSG:4326")
    return json.loads(sub.to_json())
