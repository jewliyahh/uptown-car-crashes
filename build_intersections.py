"""Build data/intersections.json: raw (PrimaryRoad|SecondaryRoad) text -> [lon, lat] inside Uptown.

Keys are the street names exactly as San Diego Police write them (primary|secondary, untrimmed), so the page can
join with a plain string match and doesn't need its own name-cleaning code.
"""
import collections
import json
import sys

import crash_utils as cu

YEARS = range(2022, 2027)


def main(refresh_roads: bool = False) -> None:
    poly = cu.load_boundary()
    nodes = cu.build_nodes(cu.load_roads(refresh_roads))
    print(f"{len(nodes)} named streets in the area")
    res = cu.resource_ids()

    lookup, why_count, misses = {}, collections.Counter(), collections.Counter()
    per_year = collections.Counter()
    for year in YEARS:
        rows = cu.sdpd_rows(res[f"Crashes_{year}"])
        print(year, len(rows), "SDPD rows")
        for r in rows:
            raw1, raw2 = r["r1"] or "", r["r2"] or ""        # keep exact text: the page matches on it
            r1, r2 = raw1.strip(), raw2.strip()
            if r["del"] == "True" or not r1 or not r2:
                why_count["missing_or_deleted"] += 1
                continue
            if cu.FREEWAY_NAME.search(f"{r1} {r2}"):
                why_count["freeway"] += 1
                continue
            pt, why = cu.locate(nodes, r1, r2)
            why_count[why] += 1
            if pt is None:
                if why == "streets_do_not_meet":
                    misses[(cu.norm(r1), cu.norm(r2))] += 1
                continue
            if cu.in_polygon(pt[0], pt[1], poly):
                lookup[f"{raw1}|{raw2}"] = [round(pt[0], 6), round(pt[1], 6)]
                per_year[year] += 1
    print("outcomes:", dict(why_count))
    print("crashes inside Uptown by year:", dict(per_year))
    print("distinct raw name pairs in lookup:", len(lookup))
    print("top 'streets do not meet' pairs:", misses.most_common(25))
    out = cu.HERE / "data" / "intersections.json"
    out.write_text(json.dumps(lookup, separators=(",", ":"), sort_keys=True))
    print("wrote", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main("--refresh-roads" in sys.argv)
