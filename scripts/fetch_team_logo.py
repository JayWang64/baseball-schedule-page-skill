"""
Fetch a team's primary logo from Wikimedia and save it as a PNG.

Usage:
    python fetch_team_logo.py "Blue Jays" --out <path>.png [--size 512]
    python fetch_team_logo.py "Boston Red Sox" --out logo.png --size 1024

Looks up the team in data/mlb-teams.json (short-name + alias map). If the entry
has a curated `logo_file` (Wikimedia Commons filename), the script asks
Commons to render that SVG at the requested width — Wikimedia does the
rasterization server-side, so no local SVG library is needed. If no curated
file, the script falls back to Wikipedia's pageimages API for the team's
article. The resulting PNG feeds the favicon-set generator in workflow §7.

Intended for the user's own non-commercial youth-team schedule page (fair use).
This script does not bundle or redistribute any logo files itself.
"""
import sys
import json
import argparse
import urllib.request
import urllib.parse
import pathlib


UA = "baseball-schedule-page-skill/1.0 (https://github.com)"


def load_mapping() -> dict:
    p = pathlib.Path(__file__).parent.parent / 'data' / 'mlb-teams.json'
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding='utf-8')).get('teams', {})


def find_team(name: str, mapping: dict):
    """Return (canonical_title, info_dict) for a name or alias, case-insensitive."""
    nl = name.strip().lower()
    for canonical, info in mapping.items():
        names = {canonical.lower()} | {a.lower() for a in info.get('aliases', [])}
        if nl in names:
            return canonical, info
    return None, None


def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def fetch_via_filepath(filename: str, size: int) -> bytes | None:
    """Try Commons first, then English Wikipedia's local upload (non-free files)."""
    encoded = urllib.parse.quote(filename)
    for host in ('commons.wikimedia.org', 'en.wikipedia.org'):
        url = f"https://{host}/wiki/Special:FilePath/{encoded}?width={size}"
        try:
            return http_get(url)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            raise
    return None


def fetch_via_wikipedia_pageimage(title: str, size: int) -> bytes | None:
    """Look up an article's representative image. pilicense=any allows non-free
    (most MLB logos are non-free fair-use uploads on en.wikipedia)."""
    api = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
        'action':       'query',
        'format':       'json',
        'titles':       title,
        'prop':         'pageimages',
        'piprop':       'thumbnail|name',
        'pithumbsize':  size,
        'pilicense':    'any',
        'redirects':    1,
    })
    data = json.loads(http_get(api))
    for _, page in data.get('query', {}).get('pages', {}).items():
        thumb = page.get('thumbnail', {}).get('source')
        if thumb:
            return http_get(thumb)
    return None


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog='fetch_team_logo.py',
                                description=__doc__.splitlines()[1])
    p.add_argument('team', help='team short or full name (e.g. "Blue Jays")')
    p.add_argument('--out', required=True, help='output PNG path')
    p.add_argument('--size', type=int, default=512,
                   help='rendered width in pixels (default 512)')
    args = p.parse_args(argv)

    mapping = load_mapping()
    canonical, info = find_team(args.team, mapping)

    data = None
    source = None
    if info and info.get('logo_file'):
        data = fetch_via_filepath(info['logo_file'], args.size)
        source = f"override File:{info['logo_file']}"
    if not data:
        title = canonical or args.team
        data = fetch_via_wikipedia_pageimage(title, args.size)
        source = f"Wikipedia pageimage of {title}"
        if not canonical:
            source += " (unmapped — add to mlb-teams.json if wrong)"

    if not data:
        print(f"no logo found for {args.team!r}", file=sys.stderr)
        print("  add an entry to data/mlb-teams.json with a `logo_file`",
              file=sys.stderr)
        return 1

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"wrote {out} ({len(data)} bytes) ← {source}")
    if info and info.get('colors'):
        c = info['colors']
        print(f"  colors: primary={c.get('primary')} secondary={c.get('secondary')}")
        print(f"  (--red ← primary, --navy ← secondary in the template)")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
