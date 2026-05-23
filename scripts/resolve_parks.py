"""
Resolve a set of park names against a league cache and emit ready-to-paste
PARK_LINKS / PARK_COORDS / PARK_CROSS blocks for the template.

Usage:
    python resolve_parks.py --league <league> <Park 1> <Park 2> ...

Reads the cache at `data/<league>-parks.json` (created by parse_mymap_kml.py).
Park names must match cache keys exactly. Missing parks are reported on stderr;
you'll need to add them to the cache or hand-resolve.

Example:
    python resolve_parks.py --league myleague "Central Park" "Riverside Field"
"""
import sys
import json
import argparse
import pathlib


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog='resolve_parks.py',
                                description=__doc__.splitlines()[1])
    p.add_argument('--league', required=True,
                   help="league code (matches data/<code>-parks.json)")
    p.add_argument('parks', nargs='+', metavar='PARK',
                   help='park names exactly as they appear in EVENTS')
    args = p.parse_args(argv)

    cache_path = (pathlib.Path(__file__).parent.parent
                  / 'data' / f'{args.league.lower()}-parks.json')
    if not cache_path.exists():
        print(f"no cache for league '{args.league}' at {cache_path}", file=sys.stderr)
        return 2
    cache = json.loads(cache_path.read_text(encoding='utf-8'))
    parks = cache['parks']

    # dedupe while preserving caller order
    requested = list(dict.fromkeys(args.parks))
    found = {n: parks[n] for n in requested if n in parks}
    missing = [n for n in requested if n not in parks]

    if not found:
        print("no requested parks found in cache", file=sys.stderr)
        if missing:
            print(f"missing: {missing}", file=sys.stderr)
        return 1

    def emit(field: str, block_name: str) -> None:
        items = {n: info[field] for n, info in found.items() if info.get(field)}
        if not items:
            return
        width = max(len(json.dumps(n)) for n in items) + 2  # name + ': '
        print(f"const {block_name} = {{")
        for n, v in items.items():
            head = (json.dumps(n) + ':').ljust(width)
            print(f"  {head} {json.dumps(v)},")
        print("};")

    emit('place_url', 'PARK_LINKS')
    emit('coords',    'PARK_COORDS')
    emit('cross',     'PARK_CROSS')

    if missing:
        print(f"\n// MISSING from {args.league}-parks.json: {missing}",
              file=sys.stderr)
        print("//   add them to the cache (re-run parse_mymap_kml.py if the",
              file=sys.stderr)
        print("//   league added them to its My Maps) or hand-resolve.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
