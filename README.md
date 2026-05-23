# Baseball Schedule Page — a Claude Code skill

A skill that turns a youth baseball team's TeamSnap schedule into a polished,
mobile-friendly single-page schedule site — parents open it on their phones,
see every game and practice as a vintage ticket-stub card, with map pins,
one-tap directions, and an auto-jump to the next upcoming event. Ready to
drag-and-drop onto Netlify.

**Live demo:** [demo-baseball-schedule.netlify.app](https://demo-baseball-schedule.netlify.app/)

## What you give it

For an MLB-named team in a league you've already cached (see "Adding a new
league" below):

- TeamSnap schedule export — PDF or screenshots of the Schedule view
- Team identity — name, division, league, season year
- TeamSnap team-page URL (optional)

That's it. **Brand colors, park map pins, intersections, and the team logo are
all resolved automatically** for MLB-named teams. For non-MLB names or leagues
without a cached map, the skill asks for what's missing.

## What you get

- A self-contained `index.html` with every event as a ticket-stub card, grouped
  by month, with a pulsing **NEXT UP** flag on the upcoming event and a working
  pin + Directions link for every location
- A multi-resolution favicon set generated from the team logo
  (`favicon.ico`, `favicon-32.png`, `favicon.png`, `apple-touch-icon.png`)
- A clean `deploy/` folder ready to drag onto
  [app.netlify.com/drop](https://app.netlify.com/drop)

## Installing as a Claude Code skill

Clone this repo into your Claude Code skills directory:

```bash
# Global (available in every project)
git clone <this-repo-url> ~/.claude/skills/baseball-schedule-page

# Or, project-local
git clone <this-repo-url> .claude/skills/baseball-schedule-page
```

Then in a Claude Code session, ask something like *"make a schedule page for
the 10U Orioles"* — the skill activates and walks through the build. See
[`SKILL.md`](SKILL.md) and [`references/workflow.md`](references/workflow.md)
for the full procedure.

## Dependencies

- **Python 3.10+** — all helper scripts use the standard library only
- **Pillow** — required only for generating the favicon set
  (`pip install Pillow`)
- **Netlify free tier** is enough for the deploy; drag-and-drop works without
  any CLI

## Repo layout

The repo *is* the skill — clone it into your skills directory and SKILL.md sits
at the top where Claude Code expects it.

```
.
├── SKILL.md                   skill manifest + high-level process
├── README.md                  this file
├── LICENSE
├── assets/
│   └── template.html          worked Red Sox HTML — copy + customize per team
├── references/
│   └── workflow.md            detailed step-by-step procedure
├── data/
│   ├── <league>-parks.json    per-league park cache you build (see below)
│   └── mlb-teams.json         30 MLB teams: aliases, brand colors, logo overrides
└── scripts/                   Python helpers (stdlib only)
    ├── parse_mymap_kml.py     Google My Maps → parks JSON
    ├── resolve_parks.py       cache lookup → ready-to-paste JS blocks
    ├── lookup_park.py         OSM Nominatim fallback for parks not in cache
    ├── fetch_team_logo.py     Wikipedia/Commons → team-logo PNG
    └── resolve_map_link.py    last-resort resolver for single share links
```

Your built team sites land under `teams/<league>-<year>-<division>-<team>/`
(per workflow §0). That folder is gitignored by default so your own builds
don't get pushed back to the public skill repo.

## Adding a league (one-time per league)

The skill ships without any pre-cached league. To set yours up:

1. Get the public link to your league's Google My Maps with all park pins
2. Build the cache:
   ```
   python scripts/parse_mymap_kml.py \
       "<my-maps-url>" \
       --region "<City>, <State/Province>, <Country>" \
       --out data/<league>-parks.json
   ```
3. Optionally hand-fill `cross` (nearest-intersection) fields for the parks you
   know. Future teams in that league will get zero-touch park resolution.

If your league doesn't publish a My Maps, the skill falls back to
`lookup_park.py` (OpenStreetMap Nominatim search) and then to
`resolve_map_link.py` (parent-supplied share links). See
[`workflow.md` §3](references/workflow.md).

## Notes on third-party content

This skill is intended for parents and coaches building a personal,
non-commercial schedule page for their own kid's team. It does **not** bundle
or redistribute copyrighted assets:

- **MLB team logos** are fetched on demand from Wikipedia (where they are
  hosted under fair-use). Using them on an unaffiliated youth-team schedule
  page falls within personal/fair-use boundaries in most jurisdictions; check
  your local rules and your league's branding guidance if unsure.
- **TeamSnap PDF exports** are your own data — nothing leaves your machine.
- **Park data** for any league you cache comes from a publicly shared
  Google My Maps maintained by that league.

This project is not affiliated with MLB, TeamSnap, Google, Netlify, or any
league. All trademarks are the property of their respective owners.

## License

[MIT](LICENSE).
