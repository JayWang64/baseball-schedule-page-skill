---
name: baseball-schedule-page
description: Builds a polished, mobile-friendly single-page HTML season schedule website for a youth baseball team, from a TeamSnap schedule PDF export plus park and team details, and prepares it for Netlify deployment. Use when the user wants to create, update, or re-skin a team schedule webpage, has a TeamSnap PDF to turn into a shareable site, or wants to repeat this build for another team or division.
---

# Baseball schedule page

Turn a youth baseball team's TeamSnap schedule export into a single self-contained
HTML page that parents can open on their phones: every game and practice as a
vintage ticket-stub card, grouped by month, with map pins, one-tap directions,
and an auto-jump to the next upcoming event.

## Skill files

- `assets/template.html` — the complete page (a worked example). All layout,
  CSS, and render logic is reusable as-is; only the data and identity values
  change per team. The file's top comment lists what to replace.
- `references/workflow.md` — the full step-by-step procedure and the replacement
  checklist. **Read it before starting.**
- `data/<league>-parks.json` — cached per-league park database (name → coords,
  address, place_url, intersection). Build with `parse_mymap_kml.py`; see
  workflow §3.
- `data/mlb-teams.json` — short-name + alias → canonical Wikipedia article
  title, primary/secondary brand colors, and (optionally) a `logo_file`
  override. Used by `fetch_team_logo.py` and read directly for `--red`/`--navy`
  in the template's `:root`.
- `scripts/parse_mymap_kml.py` — fetches a Google My Maps export and emits a
  parks JSON. Used to refresh / seed the league cache.
- `scripts/resolve_parks.py` — given a league code and a list of park names from
  EVENTS, prints ready-to-paste `PARK_LINKS` / `PARK_COORDS` / `PARK_CROSS` JS
  blocks. The fast path — no per-park asks for cached leagues.
- `scripts/lookup_park.py` — for parks missing from the cache, resolves via
  OpenStreetMap Nominatim with a confidence score. `--add` appends a confident
  match to the league cache so the next team gets it for free.
- `scripts/fetch_team_logo.py` — downloads a team's primary logo as a PNG via
  Wikipedia/Commons (server-side SVG render, no local rasterizer needed). Used
  to skip asking the parent for a logo when the team is MLB-named.
- `scripts/resolve_map_link.py` — fallback resolver for one-off share links when
  the league has no My Maps.

## Process

Follow `references/workflow.md` for the detail. In short:

1. **Collect inputs** — TeamSnap schedule PDF (or screenshots); team name,
   division, league, season year; useful links; disclaimer/notes text. For
   MLB-named teams in a cached league, parks and logo can be resolved without
   asking the parent — see workflow §1, §3, and `scripts/fetch_team_logo.py`.
   Ask for anything still missing rather than guessing.
2. **Parse the PDF** into the `EVENTS` array — one object per game/practice.
3. **Resolve park links** — prefer the league cache at `data/<league>-parks.json`
   (zero parent asks for known parks). Refresh from My Maps with
   `scripts/parse_mymap_kml.py` if stale; fall back to `scripts/resolve_map_link.py`
   for one-off shares. `PARK_LINKS` (the pin) and `PARK_COORDS` (directions) must
   point to the same spot.
4. **Fill the template** — copy `assets/template.html`, work through the
   replacement checklist in `references/workflow.md` (title, icons, colours,
   masthead, panels, `EVENTS`, `PARK_*`, `SEASON_YEAR`, `MONTH_IDX`, footer).
5. **Verify locally** — serve with `python -m http.server` and check rendering,
   links, panels, and the next-event highlight in a browser.
6. **Prepare for Netlify** — work inside `teams/<league>-<year>-<division>-<team>/`
   (one folder per team/season; see workflow §0). Build a clean `deploy/` subfolder
   with `index.html`, a multi-file favicon set at root (`favicon.ico`, `favicon.png`,
   `favicon-32.png`, `apple-touch-icon.png`), and a `_headers` file for short icon
   cache TTL. Never include the source PDF, KMZ, working HTML, or logo originals
   inside `deploy/`.

## Critical reminders

- The Netlify homepage file **must be named `index.html`**, or the site root 404s.
- Always run `resolve_map_link.py` — a "raw-coordinate" link is not a real place
  page; use a proper place link for the pin.
- `apple-touch-icon` must be a **PNG** (iOS ignores SVG); the favicon may be SVG.
- Favicons live at the **deploy root** (`/favicon.ico`, `/apple-touch-icon.png`),
  not under `assets/` — browsers auto-fetch from root. Cache-bust the `<link>`
  hrefs with `?v=N` and bump N on each icon change.
- The template builds its DOM with `createElement` / `textContent` — never switch
  to `innerHTML`.
- Verify the result in a browser before claiming it works.
