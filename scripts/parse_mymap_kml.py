"""
Fetch and parse a Google My Maps export into a flat JSON dict of parks.

Usage:
    python parse_mymap_kml.py <my-maps-url-or-id> [--out parks.json]

Accepts any of:
    https://www.google.com/maps/d/viewer?mid=<id>
    https://www.google.com/maps/d/edit?mid=<id>&...
    <id>           # the raw mid

Output JSON shape:
    {
      "source_url": "...",
      "fetched":    "YYYY-MM-DD",
      "title":      "<map title from KML>",
      "parks": {
        "<Park Name>": {
          "coords":    "<lat>,<lng>",
          "address":   "<address string or empty>",
          "place_url": "https://www.google.com/maps/search/?api=1&query=<encoded address or coords>"
        },
        ...
      }
    }

The skill's workflow §3 reads this JSON to skip per-park map-link prompts.
"""
import sys
import re
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path


MID_RE = re.compile(r'[?&]mid=([^&]+)')


def extract_mid(url_or_id: str) -> str:
    """Pull the `mid` from a My Maps URL, or return as-is if it already looks like an id."""
    m = MID_RE.search(url_or_id)
    if m:
        return m.group(1)
    # raw id: no slashes, no query chars
    if '/' not in url_or_id and '?' not in url_or_id:
        return url_or_id
    raise ValueError(f"could not find a `mid=` in: {url_or_id}")


def fetch_kml(mid: str) -> bytes:
    url = f"https://www.google.com/maps/d/kml?mid={mid}&forcekml=1"
    with urllib.request.urlopen(url, timeout=15) as r:
        return r.read()


def parse_kml(data: bytes) -> dict:
    text = data.decode('utf-8', errors='replace')
    # Strip default namespace so XPath is simple
    text = re.sub(r' xmlns="[^"]+"', '', text, count=1)
    root = ET.fromstring(text)
    title = (root.findtext('.//Document/name') or '').strip()
    parks: dict[str, dict] = {}
    for p in root.findall('.//Placemark'):
        name = (p.findtext('name') or '').strip()
        coords = (p.findtext('.//Point/coordinates') or '').strip()
        if not name or not coords:
            continue
        # KML coords are "lng,lat[,alt]"; flip to "lat,lng"
        parts = coords.split(',')
        if len(parts) < 2:
            continue
        lng, lat = parts[0].strip(), parts[1].strip()
        address = (p.findtext('description') or '').strip()
        query = address if address else f"{lat},{lng}"
        place_url = "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(query)
        parks[name] = {
            "coords":    f"{lat},{lng}",
            "address":   address,
            "place_url": place_url,
        }
    return {"title": title, "parks": parks}


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] in ('-h', '--help'):
        print(__doc__)
        return 0
    url = argv[1]
    out_path = None
    region = ''
    if '--out' in argv:
        i = argv.index('--out')
        out_path = Path(argv[i + 1])
    if '--region' in argv:
        i = argv.index('--region')
        region = argv[i + 1]

    mid = extract_mid(url)
    kml = fetch_kml(mid)
    parsed = parse_kml(kml)
    parsed["source_url"] = url
    parsed["fetched"] = date.today().isoformat()
    if region:
        parsed["region"] = region

    blob = json.dumps(parsed, indent=2, ensure_ascii=False)
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(blob, encoding='utf-8')
        print(f"wrote {out_path} ({len(parsed['parks'])} parks)")
    else:
        print(blob)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
