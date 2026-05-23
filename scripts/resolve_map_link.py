#!/usr/bin/env python3
"""Resolve Google Maps short links for the baseball-schedule-page skill.

Google Maps "share" links (maps.app.goo.gl/...) must be resolved before
use: a link can point to a real PLACE page (good — has a name + pin
coordinates) or to a RAW COORDINATE search (a manually dropped pin, no
place page). Mixing these up caused a real bug, so this script flags it.

For each URL it prints:
  - the resolved place name, or a RAW-COORDINATE warning
  - the pin coordinates "lat,lng"  (use for PARK_COORDS / directions)
  - the final resolved URL

Usage:
  python resolve_map_link.py <short-url> [<short-url> ...]
"""
import re
import sys
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (compatible; baseball-schedule-skill/1.0)"


def resolve(url):
    """Follow redirects and return the final URL."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.geturl()


def parse(final):
    """Classify a resolved Maps URL -> (kind, name, 'lat,lng')."""
    place = re.search(r"/maps/place/([^/@]+)", final)
    coords = re.search(r"!8m2!3d(-?\d[\d.]*)!4d(-?\d[\d.]*)", final)
    if place and coords:
        name = urllib.parse.unquote(place.group(1)).replace("+", " ")
        return ("place", name, coords.group(1) + "," + coords.group(2))
    search = re.search(r"/maps/search/(-?\d[\d.]*),\+?(-?\d[\d.]*)", final)
    if search:
        return ("raw", None, search.group(1) + "," + search.group(2))
    return ("unknown", None, None)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    for url in sys.argv[1:]:
        print(url)
        try:
            final = resolve(url)
        except Exception as exc:  # noqa: BLE001
            print("  ERROR: " + str(exc) + "\n")
            continue
        kind, name, coords = parse(final)
        if kind == "place":
            print("  OK   place : " + name)
            print("       coords: " + coords)
        elif kind == "raw":
            print("  WARN raw-coordinate link (no place page) -> " + coords)
            print("       Prefer a proper Maps place link for the pin.")
        else:
            print("  WARN could not parse - inspect the link manually")
        print("       " + final + "\n")


if __name__ == "__main__":
    main()
