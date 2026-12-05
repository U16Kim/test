"""23区に隣接する自治体の候補を、境界データから作って data/target_candidates.csv に書く。"""
import argparse
import csv

from kmachi.geo import build_adjacency, load_boundaries, ward_neighbors

WARDS = [f"131{n:02d}" for n in range(1, 24)]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", nargs="+", required=True)
    ap.add_argument("--out", default="data/target_candidates.csv")
    a = ap.parse_args()
    gdf = load_boundaries(a.raw)
    names = dict(zip(gdf["muni_code"], gdf["name"]))
    prefs = dict(zip(gdf["muni_code"], gdf["pref"]))
    codes = ward_neighbors(build_adjacency(gdf), WARDS)
    with open(a.out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["muni_code", "name", "pref"])
        for c in codes:
            w.writerow([c, names[c], prefs[c]])
    print(len(codes), "団体")
    for c in codes:
        print(c, prefs[c], names[c])
