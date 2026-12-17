"""Helpers for placing San Diego Police crashes on the map.

CCRS gives coordinates for CHP crashes but not for San Diego Police (NCIC 3711) crashes.
SDPD rows do have two street names, so we find where those two streets meet using the City's
road centerlines (shared FNODE/TNODE ids), keep intersections inside the Uptown polygon, and
write a lookup the page joins to the live data.

Usage:  python3 build_intersections.py
"""
from __future__ import annotations

import collections
import json
import math
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "raw"
CCRS = "https://data.ca.gov/api/3/action/"
ROADS_URL = "https://webmaps.sandiego.gov/arcgis/rest/services/DSD/Basemap/MapServer/6/query"
SDPD_NCIC = "3711"
BOX = (-117.22, 32.70, -117.10, 32.79)   # generous box around Uptown (lon/lat)

# Must stay in step with FREEWAY_NAME in index.html.
FREEWAY_NAME = re.compile(r"\b(I-?\s?\d{1,3}|SR-?\s?\d{1,3}|STATE ROUTE|RT\.?\s?\d{1,3}|ROUTE \d{1,3}|CABRILLO|FREEWAY|FWY)\b", re.I)


def get_json(url: str, tries: int = 4) -> dict:
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.load(r)
        except Exception as e:  # the data portal throws occasional 409/timeouts
            print("  retry:", str(e)[:80])
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"gave up on {url[:100]}")


# ---------- street names -------------------------------------------------------------------
_SUFFIX = {"AVE": "AV", "AVENUE": "AV", "STREET": "ST", "BLVD": "BL", "BOULEVARD": "BL", "DRIVE": "DR",
           "ROAD": "RD", "PLACE": "PL", "LANE": "LN", "WAY": "WY", "COURT": "CT", "TERRACE": "TER",
           "PARKWAY": "PY", "HIGHWAY": "HY"}
_DIRS = re.compile(r"(?:\s+(?:N/B|S/B|E/B|W/B|NB|SB|EB|WB|NORTHBOUND|SOUTHBOUND|EASTBOUND|WESTBOUND))+$")


def norm(name: str | None) -> str | None:
    """Make crash-record names and City road names comparable."""
    if not name:
        return None
    n = name.upper().strip().replace(".", "").replace(",", "")
    n = re.sub(r"\(.*?\)", "", n).strip()
    n = _DIRS.sub("", n)
    n = re.sub(r"\b0(\d(?:ST|ND|RD|TH))\b", r"\1", n)      # City pads ordinals: 05TH AV
    n = " ".join(_SUFFIX.get(w, w) for w in n.split())
    return n or None


# ---------- geometry ---------------------------------------------------------------------
def haversine(a, b) -> float:
    R = 6371000
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    dl, dp = math.radians(b[0] - a[0]), p2 - p1
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def _in_ring(x, y, ring) -> bool:
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        (xi, yi), (xj, yj) = ring[i], ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def in_polygon(x, y, rings) -> bool:
    return _in_ring(x, y, rings[0]) and not any(_in_ring(x, y, h) for h in rings[1:])


def load_boundary():
    gj = json.loads((HERE / "data" / "uptown_boundary.geojson").read_text())
    return gj["features"][0]["geometry"]["coordinates"]


# ---------- City road centerlines -----------------------------------------------------------
def load_roads(refresh: bool = False) -> list:
    cache = RAW / "roads.json"
    if cache.exists() and not refresh:
        return json.loads(cache.read_text())
    roads, offset = [], 0
    while True:
        params = dict(where="RD20FULL IS NOT NULL", geometry=",".join(map(str, BOX)),
                      geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects",
                      outFields="RD20FULL,FNODE,TNODE,FUNCLASS", outSR=4326, returnGeometry="true",
                      resultOffset=offset, resultRecordCount=2000, f="json")
        j = get_json(ROADS_URL + "?" + urllib.parse.urlencode(params))
        feats = j.get("features", [])
        roads += feats
        if not j.get("exceededTransferLimit"):
            break
        offset += len(feats)
    RAW.mkdir(exist_ok=True)
    cache.write_text(json.dumps(roads))
    return roads


def build_nodes(roads: list) -> dict:
    """name -> {node id: (lon, lat)} for the ends of every segment of that street."""
    nodes: dict = collections.defaultdict(dict)
    for f in roads:
        a, paths = f["attributes"], f["geometry"]["paths"]
        name = norm(a["RD20FULL"])
        if name:
            nodes[name][a["FNODE"]] = tuple(paths[0][0])
            nodes[name][a["TNODE"]] = tuple(paths[-1][-1])
    return nodes


def locate(nodes: dict, road1: str | None, road2: str | None, near_m: float = 60):
    """Return ((lon, lat), how) for where two streets meet, or (None, why)."""
    a, b = norm(road1), norm(road2)
    if not a or not b or a == b:
        return None, "no_second_street"
    if a not in nodes or b not in nodes:
        return None, "street_not_in_area"
    shared = set(nodes[a]) & set(nodes[b])
    if shared:
        pts = [nodes[a][n] for n in shared]
        if max(haversine(pts[0], p) for p in pts) < 150:
            return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)), "node"
        return None, "ambiguous"
    near = [(haversine(p, q), p, q) for p in nodes[a].values() for q in nodes[b].values() if haversine(p, q) < near_m]
    if near:
        _, p, q = min(near)
        return ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), "near"
    return None, "streets_do_not_meet"


# ---------- SDPD crash rows --------------------------------------------------------------
def resource_ids() -> dict:
    res = get_json(CCRS + "package_show?id=ccrs")["result"]["resources"]
    return {r["name"]: r["id"] for r in res}


def sdpd_rows(resource_id: str) -> list:
    sql = (f'SELECT "Collision Id" AS id, "PrimaryRoad" AS r1, "SecondaryRoad" AS r2, "IsDeleted" AS del '
           f'FROM "{resource_id}" WHERE "NCIC Code"=\'{SDPD_NCIC}\' LIMIT 30000')
    return get_json(CCRS + "datastore_search_sql?sql=" + urllib.parse.quote(sql))["result"]["records"]
