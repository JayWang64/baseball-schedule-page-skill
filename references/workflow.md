# Baseball schedule page — detailed workflow

Contents:
0. Working folder layout (one folder per team/season)
1. Collect inputs from the user
2. Parse the TeamSnap schedule PDF into EVENTS
3. Resolve park map links (PARK_LINKS, PARK_COORDS)
4. Park intersections (PARK_CROSS)
5. Fill the template — replacement checklist
6. Build and verify locally
7. Assemble the Netlify deploy folder
8. Gotchas

---

## 0. Working folder layout

Every team gets its own subfolder so seasons don't pile up at the repo root:

```
teams/
└── <league>-<year>-<division>-<team>/        e.g. <league>-2026-9u-cardinals
    ├── <source logo>.png|.svg                 the original logo the user sent
    ├── <league>-<year>-<division>-<team>-schedule.html   the working copy
    └── deploy/                                 drag THIS to app.netlify.com/drop
        ├── _headers                            short cache TTL for icons
        ├── apple-touch-icon.png                180×180, iOS home-screen
        ├── favicon-32.png                      32×32, browser tab
        ├── favicon.png                         192×192, Android / hi-DPI
        ├── favicon.ico                         multi-res 16/32/48/64, browser auto-fetch
        └── index.html                          copy of the working file

```

Use kebab-case throughout. Match the team-folder slug to the working filename so
they stay in sync. Never put working files, source PDFs, KMZs, or logo originals
inside `deploy/` — that folder is the public site only.

## 1. Collect inputs from the user

Ask for whatever is missing:
- **TeamSnap schedule PDF** — the team's exported "Schedule" page (games + practices).
- **Team identity** — team name, age division (e.g. 9U), league name, season year.
  For an MLB-named team, look up its entry in `data/mlb-teams.json` — that file
  has the canonical Wikipedia title, primary/secondary brand colors, and (when
  curated) the Commons logo filename. Don't ask the parent for colors if the
  team is in this map; pull `colors.primary` into the template's `--red` and
  `colors.secondary` into `--navy`.
- **Park map links** — a Google Maps "share" link per park. Tell the user: drop a
  pin / open the park's place page, Share, Copy link. They may send them unlabeled.
- **Park intersections** — nearest major cross-streets per park (plain text), optional
  but nice; shown as a grey subtitle under each location.
- **Team logo** — for MLB-named teams, you can usually fetch this yourself:
  ```
  python scripts/fetch_team_logo.py "<team>" --out teams/<slug>/<team>-logo.png --size 512
  ```
  Looks up the team in `data/mlb-teams.json` and pulls the primary logo from
  Wikipedia/Commons as a PNG, ready to feed the favicon-set generator (§7). Only
  ask the parent for a logo if the team isn't MLB-named or the fetched image
  isn't right.
- **Useful links** — league site, TeamSnap team page, a Google My Maps, etc.
- **Disclaimer / notes text** — who made the page, equipment, age range, etc.

If something is genuinely unknown, ask rather than guess.

## 2. Parse the TeamSnap schedule PDF into EVENTS

The PDF lists rows of Date / Time / Location. Build one `EVENTS` object per row:

```js
{mon:'June', dow:'Tue', day:2, type:'home', opp:"A's", game:1, loc:'Central Park'}
```

- `type`: `home` (row "Home vs. X"), `away` ("Away at X"), `practice` ("Practice"),
  `solo` ("Solo Practice").
- `opp` + `game`: only for home/away — opponent name and the game number.
- `mon`: full month name. `dow`: 'Mon'..'Sun'. `day`: day-of-month number.
- `loc`: the park name exactly as it should display (and as keyed in PARK_* maps).
- Keep EVENTS in chronological order; months must appear in calendar order
  (the renderer groups by first-seen month).

The template hardcodes the time string `6:30 – 8:15 PM` and `⚾ Arr. 6:15 PM`
inside `buildTicket`. If this team's times vary, add a `time` field to EVENTS and
read it in `buildTicket` instead.

## 3. Resolve park map links (PARK_LINKS, PARK_COORDS)

**Preferred path — use the league cache.** `data/<league>-parks.json` holds
name → coords + address + place_url + intersection for every park in the
league, sourced from the league's Google My Maps. When the cache exists, you
can populate `PARK_LINKS` / `PARK_COORDS` / `PARK_CROSS` with zero per-park
asks from the parent — pass the EVENTS park names to the resolver:

```
python scripts/resolve_parks.py --league <league> <Park 1> <Park 2> ...
```

It prints the three JS objects (only the parks you asked for, only the fields
that have values) ready to paste into the template. Any names that aren't in the
cache go to stderr — those need to be added to the cache (re-run
`parse_mymap_kml.py` if the league has them on their My Maps) or hand-resolved.

**If the league cache is missing or stale** — refresh it from the league's
My Maps URL:

```
python scripts/parse_mymap_kml.py <my-maps-url-or-mid> --out data/<league>-parks.json
```

The script accepts either the edit URL (`/maps/d/edit?mid=...`), the viewer URL
(`/maps/d/viewer?mid=...`), or just the raw `mid`. It fetches the public KML
(no auth required as long as the map is link-accessible) and writes a JSON
file with `parks[name] = {coords, address, place_url}`. After refreshing, hand-
fill the `cross` field for any new parks you have intersections for.

**If a park isn't in the cache** (a new diamond, or the league hasn't added it
to their My Maps yet) — try `lookup_park.py` next. It hits OpenStreetMap
Nominatim with `<name> Park, <region>` and reports a confidence score:

```
python scripts/lookup_park.py "<Park Name>" --league <league>          # report only
python scripts/lookup_park.py "<Park Name>" --league <league> --add    # add to cache
```

- `high` — OSM has it tagged as a park / pitch / playground. Use as-is.
- `medium` — display_name contains "Park" but the OSM class is something else.
  Sanity-check the coords on Google Maps before adding.
- `low` — OSM doesn't have a leisure feature by that name. Don't auto-add —
  ask the parent for a share link and use the `resolve_map_link.py` fallback.

`--add` appends `high`/`medium` matches to `data/<league>-parks.json` so the
next team in the same league gets a zero-touch resolution.

**If the league has no My Maps** — fall back to the old per-park flow with the
`resolve_map_link.py` resolver:

```
python scripts/resolve_map_link.py <url> [<url> ...]
```

For each it reports either:
- `OK place: <Name>` + `coords: lat,lng` — a real place page. Good.
- `WARN raw-coordinate link` — a manually dropped pin, no place page.

Then:
- `PARK_LINKS[park]` = the original `maps.app.goo.gl` short link (opens the pin).
- `PARK_COORDS[park]` = the `lat,lng` from the resolver (builds the directions link).
- If links arrive unlabeled, match them by the resolved place name. If a name is
  ambiguous, ask the user.
- For a `WARN raw-coordinate` link, tell the user it is not a real place page and
  ask for a proper place link; if they keep it, the pin and directions still work
  off the coordinate but there is no named place page.
- Keep PARK_LINKS and PARK_COORDS pointing at the **same** spot so the pin and the
  Directions link agree.

## 4. Park intersections (PARK_CROSS)

`PARK_CROSS[park]` = nearest major intersection as plain text, e.g.
`'Main St + 5th Ave'`. Shown in grey italics under each location. Optional —
omit a park and its line simply does not render.

## 5. Fill the template — replacement checklist

Copy `assets/template.html` to a working file, then replace every team-specific
value. Everything else (CSS, layout, render logic) stays as-is.

- [ ] `<title>` and `<meta name="description">`
- [ ] `<meta name="apple-mobile-web-app-title">`
- [ ] favicon `<link rel="icon">` and `<link rel="apple-touch-icon">` hrefs
- [ ] `:root` `--red` and `--navy` — set to the team's colours. For MLB-named
      teams, pull from `data/mlb-teams.json` `colors.primary` (→ `--red`) and
      `colors.secondary` (→ `--navy`). Verify the wordmark and "Home"/"Away"
      pills look right on the cream paper background.
- [ ] `<meta name="theme-color">` — usually the page background `--paper`
- [ ] masthead `.kicker`, `.wordmark`, `.subline`
- [ ] `.updated` — "Last updated · <today's date>"
- [ ] Disclaimer panel `<p>` text
- [ ] Notes panel `<ul>` items
- [ ] Links panel `.link-row` anchors
- [ ] `SEASON_YEAR`
- [ ] `MONTH_IDX` — every month name used in EVENTS mapped to its 0-based JS index
- [ ] `EVENTS` array
- [ ] `PARK_LINKS`, `PARK_COORDS`, `PARK_CROSS`
- [ ] `footer` summary line (event count, date range)

## 6. Build and verify locally

Serve the folder and open it (file:// is blocked for some features):

```
python -m http.server 8780
```

Check: tickets render and group by month; the next upcoming event has the pulsing
`NEXT UP` flag and the page auto-scrolls to it; each location has a working pin
link and Directions link; the three panels expand; the favicon loads (no 404).

## 7. Assemble the Netlify deploy folder

Netlify drag-and-drop publishes a folder; the homepage file MUST be `index.html`.
Build a clean folder containing ONLY the public site:

```
deploy/
├── _headers                  (Netlify directive — short cache for icons)
├── apple-touch-icon.png      (180×180, iOS home-screen)
├── favicon-32.png            (32×32, browser tab)
├── favicon.png               (192×192, Android / hi-DPI)
├── favicon.ico               (multi-resolution 16/32/48/64)
└── index.html                (the finished schedule page)
```

**Icons live at the deploy root, not in `assets/`.** Browsers auto-fetch
`/favicon.ico` regardless of `<link>` tags, and iOS expects `/apple-touch-icon.png`
at root. Use `<link rel="icon" href="/favicon.ico?v=N">` (etc.) with an integer
version query string so a new deploy busts stale cache. Bump `?v=N` on each
deploy that changes any icon.

`_headers` contents:

```
/favicon*
  Cache-Control: public, max-age=300, must-revalidate

/apple-touch-icon*
  Cache-Control: public, max-age=300, must-revalidate
```

Generate the icon set from a single square source PNG (pad transparently if the
original isn't square) using Pillow:

```python
from PIL import Image
src = Image.open('<source>.png').convert('RGBA')
side = max(src.size)
canvas = Image.new('RGBA', (side, side), (0,0,0,0))
canvas.paste(src, ((side-src.size[0])//2, (side-src.size[1])//2))
for w, name in [(180, 'deploy/apple-touch-icon.png'),
                (192, 'deploy/favicon.png'),
                (32,  'deploy/favicon-32.png')]:
    canvas.resize((w, w), Image.LANCZOS).save(name, optimize=True)
canvas.save('deploy/favicon.ico', format='ICO',
            sizes=[(16,16),(32,32),(48,48),(64,64)])
```

Do NOT include the TeamSnap PDF, KMZ files, source logo, or working HTML inside
`deploy/` — they would become public. Tell the user to drag the `deploy` folder
onto app.netlify.com/drop, then rename the site under Site configuration → Site
details.

`index.html` here is a copy of the working file — re-copy it after any edit
before re-deploying.

## 8. Gotchas

- **Place link vs raw-coordinate link** — always run the resolver; a raw-coordinate
  link has no place page. This caused a real bug once.
- **Netlify homepage** — the served file must be named `index.html`, or the site
  root 404s. Keep any descriptive filename only for the user's local archive.
- **iOS icons** — `apple-touch-icon` must be a PNG; iOS ignores SVG. The browser-tab
  favicon can be SVG.
- **Favicon cache** — if the favicon doesn't appear after a Netlify deploy, the
  browser has cached an older 404 or icon. Bump the `?v=N` query string on the
  `<link>` tags, redeploy, and hard-reload (Ctrl+Shift+R) or open in incognito.
  iOS home-screen icons are baked in at "Add to Home Screen" time — the user
  must remove and re-add the bookmark to refresh them.
- **No innerHTML** — the template builds DOM with `createElement` / `textContent`
  on purpose (a security hook blocks `innerHTML`). Keep it that way.
- **Auto-scroll** — the page finds the next event by comparing the device clock to
  `SEASON_YEAR` + the EVENTS dates; once the season is over it just stays at the top.
