"""
Resolve a park by name + region against OpenStreetMap Nominatim — used when the
park isn't already in the league cache.

Usage:
    python lookup_park.py "<Park Name>" --league <league>
    python lookup_park.py "<Park Name>" --region "<City>, <State>, <Country>"
    python lookup_park.py "<Park Name>" --league <league> --add  # append to the cache

With --league, reads `region` from `data/<league>-parks.json`. With --region,
uses the explicit suffix. With --add, appends a confident match to the league
cache (won't overwrite an existing key; won't add low-confidence matches).

Confidence:
    high   — OSM `class=leisure` (park / pitch / playground)
    medium — display_name contains "Park" but class isn't leisure
    low    — anything else (likely the wrong place — verify by hand)

Nominatim usage policy: this script honors the 1 req/sec rate limit and sends a
descriptive User-Agent. It is intended for one-park-at-a-time lookups during
manual schedule builds, not bulk geocoding.
"""
import sys
import json
import time
import argparse
import urllib.request
import urllib.parse
import urllib.error
import pathlib


UA = "baseball-schedule-page-skill/1.0 (https://github.com)"
NOMINATIM = "https://nominatim.openstreetmap.org/search"


def http_get_json(url: str) -> list | dict:
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def nominatim_search(query: str, limit: int = 5) -> list:
    params = {
        'q':              query,
        'format':         'json',
        'limit':          limit,
        'addressdetails': 1,
    }
    url = f"{NOMINATIM}?{urllib.parse.urlencode(params)}"
    return http_get_json(url)


def confidence(hit: dict) -> tuple[str, str]:
    """Return ('high'|'medium'|'low', reason)."""
    cls = hit.get('class', '')
    typ = hit.get('type', '')
    dn  = hit.get('display_name', '')
    if cls == 'leisure' and typ in ('park', 'pitch', 'playground', 'sports_centre'):
        return 'high', f"class={cls} type={typ}"
    if cls == 'leisure' or 'park' in dn.lower():
        return 'medium', f"class={cls} type={typ} dn-has-park={'park' in dn.lower()}"
    return 'low', f"class={cls} type={typ}"


def best_match(park_name: str, region: str) -> tuple[dict, str, str] | None:
    """Return (hit, confidence, reason) or None if no results."""
    nl = park_name.strip().lower()
    # Try with "Park" suffix first if the name doesn't already include it
    queries = []
    base = f"{park_name}, {region}"
    if 'park' not in nl:
        queries.append(f"{park_name} Park, {region}")
    queries.append(base)
    seen = set()
    for q in queries:
        hits = nominatim_search(q, limit=5)
        # Prefer leisure-class results
        hits.sort(key=lambda h: (
            0 if h.get('class') == 'leisure' else 1,
            -float(h.get('importance', 0) or 0),
        ))
        for h in hits:
            key = (h.get('lat'), h.get('lon'))
            if key in seen:
                continue
            seen.add(key)
            conf, reason = confidence(h)
            if conf in ('high', 'medium'):
                return h, conf, reason
        time.sleep(1.0)  # rate limit
    # Fall back to the best low-confidence hit if nothing better
    hits = nominatim_search(base, limit=1)
    if hits:
        conf, reason = confidence(hits[0])
        return hits[0], conf, reason
    return None


_NOISE_REGIONS = {
    'York Region', 'Peel Region', 'Halton Region', 'Durham Region',
    'Niagara Region', 'Hamilton Region', 'Regional Municipality of York',
    'Greater Toronto Area', 'Golden Horseshoe',
}


def _clean_display_name(dn: str) -> str:
    """Trim Nominatim's verbose hierarchy down to a useful address."""
    import re
    parts = [p.strip() for p in dn.split(',')]
    out = []
    for p in parts:
        if p in _NOISE_REGIONS:
            continue
        if re.fullmatch(r'[A-Z]\d[A-Z][\s-]?\d[A-Z]\d', p):  # CA postal code
            continue
        out.append(p)
    return ', '.join(out)


def to_park_entry(name: str, hit: dict) -> dict:
    lat = hit['lat']
    lon = hit['lon']
    addr = hit.get('address', {}) or {}
    city  = (addr.get('city') or addr.get('town')
             or addr.get('village') or addr.get('suburb') or '')
    state = addr.get('state', '')
    cc    = (addr.get('country_code') or '').upper()
    road  = ' '.join(p for p in (addr.get('house_number'), addr.get('road')) if p)

    if road:
        address = ', '.join(p for p in (road, city, state, cc) if p)
    else:
        address = _clean_display_name(hit.get('display_name', ''))

    # For a park polygon (no street address), search by name+city — Maps lands on
    # the place page reliably. For an actual street address, search by address.
    query = address if road else (
        ', '.join(p for p in (name, city, state, cc) if p) or address
    )
    place_url = ("https://www.google.com/maps/search/?api=1&query="
                 + urllib.parse.quote(query))
    return {
        "coords":    f"{lat},{lon}",
        "address":   address,
        "place_url": place_url,
        "cross":     "",
    }


def cache_path_for(league: str) -> pathlib.Path:
    return (pathlib.Path(__file__).parent.parent
            / 'data' / f'{league.lower()}-parks.json')


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog='lookup_park.py',
                                description=__doc__.splitlines()[1])
    p.add_argument('name', help='park name as it appears in EVENTS')
    p.add_argument('--league', help='read region from data/<league>-parks.json')
    p.add_argument('--region', help='explicit region suffix (e.g. "<City>, <State/Province>, <Country>")')
    p.add_argument('--add', action='store_true',
                   help='append a high- or medium-confidence match to the league cache')
    p.add_argument('--json', action='store_true',
                   help='print the result as JSON (otherwise human-readable)')
    args = p.parse_args(argv)

    region = args.region
    cache = None
    if args.league:
        cp = cache_path_for(args.league)
        if not cp.exists():
            print(f"no cache at {cp}", file=sys.stderr)
            return 2
        cache = json.loads(cp.read_text(encoding='utf-8'))
        region = region or cache.get('region', '')
    if not region:
        print("need a region — pass --region or use --league with a cache that has it",
              file=sys.stderr)
        return 2

    result = best_match(args.name, region)
    if not result:
        print(f"no Nominatim results for {args.name!r} in {region!r}",
              file=sys.stderr)
        return 1
    hit, conf, reason = result
    entry = to_park_entry(args.name, hit)

    out = {
        "name":       args.name,
        "confidence": conf,
        "reason":     reason,
        "match":      hit.get('display_name', ''),
        **entry,
    }
    if args.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        print(f"{args.name}  [{conf}]")
        print(f"  match:     {out['match']}")
        print(f"  coords:    {entry['coords']}")
        print(f"  address:   {entry['address']}")
        print(f"  place_url: {entry['place_url']}")
        print(f"  reason:    {reason}")

    if args.add:
        if not args.league:
            print("--add requires --league", file=sys.stderr)
            return 2
        if conf == 'low':
            print(f"refusing to add low-confidence match — verify by hand",
                  file=sys.stderr)
            return 1
        if args.name in cache['parks']:
            print(f"already in cache: {args.name}", file=sys.stderr)
            return 1
        cache['parks'][args.name] = entry
        cp = cache_path_for(args.league)
        cp.write_text(json.dumps(cache, indent=2, ensure_ascii=False),
                      encoding='utf-8')
        print(f"\nadded to {cp}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
