# Uptown San Diego crash dashboard

A one-screen static dashboard of traffic crashes in San Diego's Uptown (Hillcrest, Mission Hills, Bankers Hill/Park West, Middletown, University Heights) for the past 5 years. Deaths and injuries are called out, and pedestrian and bicyclist crashes can be filtered.

It is styled after the Uptown Community Planning Group site (black, slate and green, Libre Franklin) but is an independent analysis.

## What's on the page

- **Number tiles:** crashes shown, fatal crashes, people killed, people injured, and crashes involving pedestrians and bicyclists.
- **Map:** heatmap by default (weighted by severity or by count), with a points toggle. Filters for year, severity, pedestrian and bicyclist. All filters also update the tiles and the chart.
- **Time-of-day chart:** crashes in 3-hour blocks, one smoothed line per year. Each line is that year's share of its crashes, so the partial current year compares fairly with full years.
- **About this data:** a collapsed section with the caveats below.

Published to GitHub Pages by `.github/workflows/pages.yml`, which serves `index.html` and the two files in `data/` at the site root.

## How it works

The page is **live-only**: the browser queries the California Crash Reporting System (CCRS) on data.ca.gov each time (cached in `localStorage` for a day). No crash data is committed.

- **CHP crashes** have coordinates. They are kept if they fall inside the Uptown boundary polygon.
- **San Diego Police crashes** have no usable coordinates. They are placed at the intersection of the two streets named in the report, using `data/intersections.json`. Accuracy is intersection-level only.
- Freeway crashes are left out.
- **Severity:** fatal if anyone was killed, injury if anyone was injured, otherwise property damage only.
- **Pedestrian / bicyclist:** flagged from `MotorVehicleInvolvedWithDesc` (`PEDESTRIAN`, `BICYCLE`) and `PedestrianActionDesc`. A cyclist in a crash coded "other motor vehicle" may be missed, so bicyclist counts may be understated.

## Files

| File | Purpose |
|---|---|
| `index.html` | The dashboard: Leaflet map (heatmap and points), filters, number tiles and the Chart.js time-of-day chart. |
| `data/uptown_boundary.geojson` | Uptown planning-area polygon. Used for the outline and the point-in-polygon test. |
| `data/intersections.json` | Lookup of `PrimaryRoad\|SecondaryRoad` to lon/lat for San Diego Police crashes. |
| `crash_utils.py` | Street-name cleaning, road centerlines, intersection matching. |
| `build_intersections.py` | Builds `data/intersections.json`. |
| `raw/` | Downloaded City road centerlines (about 10 MB). Gitignored. |
| `.github/workflows/pages.yml` | Deploys the page to GitHub Pages on pushes to `main` that change `index.html` or `data/`. |
| `plan.md` | Plan, decisions, build findings and known gaps. |

## Hosting on GitHub Pages

1. Put this folder at the root of its own repository (`index.html` and `.github/` at the top level) and push to `main`.
2. Free accounts need a **public** repo for Pages. Nothing here is sensitive: the crash data is public and loaded live from data.ca.gov.
3. In the repo, go to Settings, then Pages, and set **Source** to **GitHub Actions**. Without this the deploy fails with a 404 ("Ensure GitHub Pages has been enabled").
4. Push, or run the **Deploy dashboard** workflow from the Actions tab. The page is at `https://<user>.github.io/<repo>/`.

The page uses only relative paths, so it works under that `/<repo>/` subpath. To preview locally, run `python3 -m http.server` in this folder and open `http://localhost:8000`.

## Refreshing the intersection lookup

A crash street pair that isn't in the lookup won't show on the map. To pick up new pairs:

```
python3 build_intersections.py                  # reuse cached centerlines
python3 build_intersections.py --refresh-roads  # re-download centerlines first
```

Then commit the updated `data/intersections.json`. The workflow redeploys when it changes.

## Known gaps

- Mid-block crashes (street names with a block number or address) are not handled.
- San Diego Police records in CCRS seem to include mostly injury crashes, so "all crashes" may really mean injury crashes on city streets. Not confirmed.
- Crashes whose two streets don't meet in the centerline data are dropped, so counts may be understated.
- Recent months may be incomplete, and 2026 is partial.
- Checked in headless Chrome at desktop size only. Narrow screens (the layout stacks below 1000 px) have not been checked.
- Times of day are taken as written in the CCRS record (local time assumed, not confirmed).

See `plan.md` for details.
