# Plan: Uptown San Diego Crash Deaths & Injuries (map-ready dataset)

> Written inside a larger repo. References to `parking_meter_utilization/` and PR #7 point to a sibling project that is not part of this folder.

**Status:** PLAN ONLY. Nothing here is implemented yet.

## Decisions (confirmed by Julia)

- **Time window:** past 5 years: 2022-01-01 through the latest available date. **Partial 2026 is included** and labeled as partial. Confirm CCRS has full coverage for 2022 on.
- **Map layers:** point markers plus a heatmap, with a toggle.
- **Data access:** **live-only.** The page queries the data.ca.gov API in the browser. No crash data is committed, and there is no snapshot fallback or refresh Action. Only the Uptown boundary polygon is committed.
- **Boundary:** official Uptown planning-area **polygon** (not the neighborhood-name list).
- **Scope:** **all crashes**, not only deaths and injuries. Severity is a column (fatal / injury / property-damage-only) so the map can filter deaths and injuries, which is the main story.
- **Delivery:** static GitHub Pages report, built the same way as `parking_meter_utilization/`.

## Goal

Build one clean, geocoded dataset of every vehicle crash in San Diego's Uptown
over the past 5 years, with deaths and injuries called out. The dataset feeds a
static map page, so every row needs a valid latitude/longitude.

## Data sources

| Need | Source | Notes |
|---|---|---|
| Crash records | **California Crash Reporting System (CCRS)** on [data.ca.gov](https://data.ca.gov) (CHP) | Published as yearly CSV resources in three tables: **Crashes**, **Parties**, **Injured/Witness/Passengers**. Also reachable through the CKAN API (`datastore_search`, `datastore_search_sql`). |
| Uptown boundary | **City of San Diego open data** ([data.sandiego.gov](https://data.sandiego.gov)) | Community Planning Areas / Community Plan Districts polygons (GeoJSON or shapefile). Uptown is one planning area. |
| Older years (optional) | SWITRS via UC Berkeley TIMS / data.ca.gov | CCRS replaced SWITRS around 2023. Only needed if we want history before CCRS coverage. |

**Verify first (don't assume):**
- Exact dataset/resource names and IDs on data.ca.gov. Resource IDs change per year.
- Exact column names (Latitude/Longitude, NumberKilled, NumberInjured, date/time, road names). Download one small sample before writing any code.
- Which years CCRS covers and how complete the early months are.
- Which Uptown polygon the city actually publishes. (The parking analysis filtered by a neighborhood-name list, so the two may not match exactly. That's fine, but note it on the page.)

## Definition of "Uptown"

- Use the City's **Uptown Community Planning Area** polygon as the single source of truth.
- Typically covers Hillcrest, Mission Hills, Bankers Hill/Park West, Middletown, and University Heights. Confirm against the actual polygon.
- Save the polygon to `crash_records/raw/` so the map can draw the outline and the filter stays reproducible.

## Build findings (2026-12-16) — coverage gap

Built the live page (`index.html`) and cross-checked it in Python (560 mapped crashes, 4 fatal, 2022 to 2026-12-08). Then checked who the crashes come from:
- **All 560 mapped Uptown crashes are CHP (NCIC 9645)**, and about 80% are on freeways (I-5, SR-163 and similar).
- **San Diego Police (NCIC 3711) reports about 3,600 to 3,700 crashes a year, but only 13 (2022) and 23 (2025) have coordinates.** Their records do have `PrimaryRoad` and `SecondaryRoad`, so each is an intersection.
- So the map currently misses most Uptown street crashes. The page carries a warning banner until this is fixed.

**Proposed fix:** geocode SDPD crashes from `PrimaryRoad` + `SecondaryRoad` to intersection points, then keep the ones inside the Uptown polygon.
- Pre-filter to likely Uptown by road names (or geocode every city crash once), then do the polygon test.
- Geocode offline in Python (not in the browser) and commit a lookup of `intersection -> lat/lon`. The page then joins that lookup to the live SDPD rows. Options for the geocoder: the City's street centerline data (intersection from two street names), or a public geocoder. Needs a decision, and street-name formats (`J ST`, `5TH AV`, `RT 5`) need normalising.
- Accuracy is intersection-level, not exact. Say so on the page.

### Geocoding test results (2026-12-16)

Tested on 2025 and 2024 San Diego Police crashes, using the City's road centerlines (ArcGIS `DSD/Basemap/MapServer/6`, field `RD20FULL`, with shared `FNODE`/`TNODE` ids) to find where two named streets meet.
- **Method works.** After normalising names (`AVE`->`AV`, `STREET`->`ST`, drop `N/B` suffixes, strip the City's zero-padded ordinals like `05TH AV`), about 22% of all city crashes resolve to an exact shared intersection node.
- **Uptown yield:** 2025: 124 crashes inside the polygon (18 pedestrian). 2024: 110 (13 pedestrian). Versus about 11 mapped crashes in total before.
- **Misses:** about 90 to 105 crashes a year have both streets in the area but no shared node (a crash on a street that doesn't actually meet the other, or a naming mismatch). Not yet inspected. About 2,800 a year have a street outside the test box, mostly other parts of the city.
- **The City's own coordinates are unreliable.** The few SDPD rows that do have lat/lon are wrong: `ASH ST & 5TH AV` is stored at a point in Redlands, `MIDWAY DR & ENTERPRISE ST` near Torrance. So the geocoded intersections can't be validated against them, and we should never use SDPD's supplied coordinates.
- **Nearly all geocoded SDPD crashes involve an injury or death** (121 of 124 in 2025). SDPD's CCRS submissions may only include injury crashes. Unconfirmed. If true, "all crashes" really means "all injury crashes" for city streets.
- **Accuracy:** intersection-level only. Street names that repeat elsewhere in the city could place a crash at the wrong intersection, but the test box limits that.

**Built (2026-12-16):** `crash_utils.py` (name cleaning, road centerlines, intersection matching) and `build_intersections.py` (writes `data/intersections.json`, 12 KB, keyed on the street names exactly as written in the crash report). The page queries live San Diego Police rows for those streets, joins the lookup, and spreads dots at one intersection by about 9 m.
- **Results, 2022 to 2026:** 110, 121, 110, 124 and 87 San Diego Police crashes in Uptown (552), plus 11 CHP crashes. On the page: 563 crashes, 3 fatal, 678 people injured, 89 involving pedestrians.
- **Misses:** the `streets_do_not_meet` cases (about 80 a year) are mostly National Ave, Ocean View Blvd, Midway and Little Italy streets, which are not Uptown. Only the top 25 pairs were looked at.
- **Refreshing:** rerun `python3 build_intersections.py` (add `--refresh-roads` to re-download centerlines) when new crash street pairs appear. A new pair missing from the lookup won't show on the page until then.
- **Portal quirks found:** the SQL endpoint rejects `TRIM()` (403) and browser POSTs (403), so the page uses plain GET with raw street names. URLs over about 8 KB return 414. Transient 409s and timeouts happen.

**Cyclists (2026-12-17):** flagged from `MotorVehicleInvolvedWithDesc = "BICYCLE"` (about 289 SDPD crashes city-wide in 2025), with a KPI, filter and popup line. Not yet cross-checked against the Parties table (`PartyType`), so it may undercount.

**Still to do:** mid-block crashes (names with a block number or address) are not handled; the heatmap toggle was not tested in a browser; nothing is committed yet.

## Pipeline

Because the page is live-only, steps 1-6 describe the logic the **browser** runs on each load. The same logic is prototyped in Python (`crash_utils.py` and the notebook) to explore the data and to cross-check the page's counts.

### 1. Pull
- Download Crashes, Parties, and Injured/Witness/Passengers for each year in scope.
- **Pre-filter to cut volume.** CCRS is statewide and large.
  - Via API: filter on city/county (San Diego) and/or a bounding box around Uptown.
  - Via CSV: stream and filter by chunk.
- Store raw files unchanged in `crash_records/raw/` (gitignored).
- Log the pull date and source URL/resource ID for each file.

### 2. Clean
- Standardize column names and types. Parse the date and time into one datetime.
- Cast `NumberKilled` and `NumberInjured` to integers and treat nulls as 0.
- Coordinates:
  - Drop rows with missing, zero, or non-numeric lat/lon.
  - Drop rows outside California or San Diego County bounds (catches swapped or sign-flipped values).
  - Count and report every row dropped, with the reason.
- De-duplicate on `CollisionId`.

### 3. Filter to the time window and classify severity
- Keep crashes dated within the 5-year window.
- **Keep all crashes.** Add a `severity` column: `fatal` if `NumberKilled > 0`, else `injury` if `NumberInjured > 0`, else `property_damage`.
- Check whether CCRS splits injury severity (severe vs. other visible vs. complaint of pain). If it does, keep the detail as separate columns.
- Expect the all-crash set to be several times larger than deaths/injuries alone. Check the GeoJSON size (see Output).

### 4. Spatial filter to Uptown
- Build points from lat/lon (EPSG:4326).
- Reproject the points and the polygon to the same CRS and run a point-in-polygon test (GeoPandas `sjoin` or Shapely `within`).
- Do not rely on the crash table's city or neighborhood text. It is inconsistent.
- Note edge-case crashes that sit on the boundary roads (for example, the Park Blvd and I-5 edges). Consider a small buffer, and decide whether to include it. Default is to use the exact polygon.

### 5. Enrich (the fields the map will want)
From Parties and Injured tables, joined on `CollisionId`:
- Mode involved: pedestrian, bicyclist, motorcyclist, or motor-vehicle occupants only. Parties data should identify pedestrians and cyclists.
- Victim counts by role and by severity.
- Party fault or primary collision factor (speeding, DUI, right-of-way, and so on) if present.
- Optional: nearest neighborhood (from the polygon or sub-area names).

Keep one row per crash. Aggregate the party and victim fields into the crash row. Don't produce one row per person.

### 6. Output

In the browser, an in-memory array of crash objects (one per crash, with `latitude` and `longitude`) feeds the point layer, the heatmap and the summary stats. The only committed data file is:

| File | Purpose |
|---|---|
| `crash_records/data/uptown_boundary.geojson` | Boundary polygon for the map outline and the point-in-polygon test. |

Optional: the notebook can export a CSV to the gitignored `raw/` folder for ad-hoc checking. It isn't shipped.

**Proposed columns:** `collision_id`, `datetime`, `year`, `latitude`, `longitude`, `primary_road`, `secondary_road`, `killed`, `injured`, `severity`, `involves_pedestrian`, `involves_bicyclist`, `involves_motorcyclist`, `primary_factor`.

### 7. Validate
- Row counts at each step: raw → cleaned → injury/death → in Uptown.
- Plot all points over the boundary and check by eye that none fall in the ocean, the bay, or Balboa Park interior roads, and that none sit in clusters at (0,0) or the city centroid. Clusters at one coordinate often mean placeholder geocoding.
- Spot-check a handful of fatal crashes against news reports or the SD Vision Zero fatality data.
- Compare yearly totals with any published SD city or Vision Zero numbers. Expect differences and document them.

## Known risks and caveats

- **Geocoding quality.** Some crashes have missing or coarse coordinates. The final dataset only has crashes with usable lat/lon. Report the share lost so the map doesn't understate the total.
- **Under-reporting and lag.** CCRS is police-reported only, and recent months may be incomplete. Say so in the map's notes.
- **Format changes.** CCRS column names and format differ from SWITRS. Don't merge old and new years without mapping the columns.
- **Privacy.** Use only the public, de-identified fields. Do not include names or other personal details.
- **Data size.** Statewide CCRS files are big. Filter early and don't load everything into memory.

## Live API vs. committed file

The page can call the data.ca.gov API from the browser instead of shipping a downloaded file. I checked two things on 2026-12-16:
- The API sends `Access-Control-Allow-Origin: *`, so a GitHub Pages page can call it directly.
- The `ccrs` dataset has one resource per table per year (`Crashes_2022` ... `Crashes_2026`, plus Parties and InjuredWitnessPassengers), and every one has the datastore enabled, so `datastore_search` and `datastore_search_sql` work on them.

How it would work in the browser:
1. `package_show?id=ccrs` to find the resource IDs for the years in the window. Don't hardcode them, since a new resource appears each year.
2. For each year, run a SQL query against `Crashes_<year>` with a **bounding box** around Uptown and the date range, and a row limit with paging.
3. Run the **point-in-polygon test in the browser** (Turf.js `booleanPointInPolygon`) against the Uptown polygon. The datastore has no spatial queries, so the bounding box only narrows the result.
4. Draw the map.

Trade-offs:
- **Pro:** always fresh. No data in git, no rebuild step.
- **Con:** slower first load (about 5 requests, plus paging). It depends on data.ca.gov being up, and there's no rate-limit guarantee. Parties and Injured detail needs extra joined requests. If the column names change, the page breaks.
- **Boundary polygon:** commit it as a small static file. Don't fetch it live from data.sandiego.gov (CORS there is unchecked).

**Decision: live-only.** There is no snapshot and no scheduled refresh. Consequences to design for:
- The page must show a clear loading state, with progress as each year's request returns.
- It must show a readable error message (with a retry button) when the API is down, slow or returns a changed schema.
- Cache responses in `sessionStorage` or `localStorage` (with an expiry of about a day) so repeat visits don't re-hit the API.
- Request years in parallel and draw each year as it arrives.
- The cleaning, severity and filtering rules in the Pipeline section now run in JavaScript in the page. The Python notebook is only for exploring the data and validating the page's numbers, not for producing a shipped dataset.

## Static site (GitHub Pages)

Mirror `parking_meter_utilization/`, which has this shape:

```
parking_meter_utilization/
  parking_utils.py            # reusable helpers
  parking_utilization.ipynb   # analysis notebook
  report_template.html        # template
  index.html                  # generated static report (what Pages serves)
  .gitignore                  # keeps big raw CSVs out of git
  parking_meters_uptown.md    # goal/steps notes
```

Proposed equivalent:

```
crash_records/
  plan.md                  # this file
  crash_utils.py           # fetch, clean, classify, spatial filter, enrich
  crash_analysis.ipynb     # runs the pipeline, validation plots, summary stats
  report_template.html     # Leaflet map + summary charts template
  index.html               # generated static report (served by Pages)
  data/uptown_boundary.geojson  # committed (the only committed data file)
  raw/                     # gitignored: untouched downloads
  .gitignore
```

- **Check before building:** read `parking_utils.py`, the template, and the existing `.github/workflows` Pages workflow. The Pages workflow was added in PR #7 for the parking report, and the crash page needs to be added to it, not replace it.
- **Map:** Leaflet in `index.html`, loading the GeoJSON. Colour by severity, with filters for severity, year and mode. Draw the Uptown outline. Include a **heatmap layer** (Leaflet.heat) with a points/heatmap toggle. The filters apply to both layers.
- **Size and speed:** the all-crash set is held in the browser. Request only the columns the map needs (use `SELECT` with a column list, not `*`). Check the row count for Uptown early on. If it's too many points for smooth rendering, cluster markers (Leaflet.markercluster) and rely on the heatmap at low zoom.
- Dependencies likely `pandas`, `geopandas`, `shapely`, `requests`. Check `requirements.txt` first.

## Open questions

No open questions. Resolved:
- **Live-only** data access (no snapshot fallback).
- **Window end:** include partial 2026. Label it as partial on the page, and show the "data through" date from the latest crash date.
- **Heatmap:** yes. Add a heatmap layer (Leaflet.heat) alongside the point markers, with a toggle between the two. Weight the heatmap by severity (fatal > injury > property damage) or let the user switch to a plain count.
