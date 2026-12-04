"""One-off helper: for each agency, try the usual sales-search URL for its platform and report whether the
platform's own parser finds listing cards there (one page, one request per candidate, normal politeness).

Usage: PYTHONPATH=. python scripts/discover_sales_urls.py [agency ...]
"""
from __future__ import annotations

import dataclasses
import re
import sys

from scraper.agencies import AGENCIES
from scraper.cli import build_scraper


def candidates(cfg) -> list[str]:
    u = cfg.search_url
    out: list[str] = []
    p = cfg.platform
    if p == "expertagent":
        out += [u.replace("properties-to-let", "properties-for-sale"), u.replace("/lettings/properties-to-let", "/sales/properties-for-sale")]
    elif p == "estatetrack":
        out += [u.replace("/properties/to-rent", "/properties/for-sale")]
    elif p == "estatesit":
        out += [u.replace("querytype=8", f"querytype={q}") for q in (7, 1, 2)]
    elif p == "propertyhive":
        v = u.replace("residential-lettings", "residential-sales").replace("&instruction_type=letting", "")
        out += [v, u.replace("properties-for-rent", "properties-for-sale")]
    elif p == "starberry":
        out += [re.sub(r"property-lettings/properties-(?:available-)?to-rent-in-(london[a-z-]*)", r"property-sales/properties-for-sale-in-\1", u),
                u.replace("lettings/properties-available-to-rent-in-london-and-kent", "sales/properties-for-sale-in-london-and-kent")]
    elif p == "acquaint":
        # mode=0 is sales, mode=1 lettings; the sales menu id is usually one below the lettings one
        m = re.search(r"menuID=(\d+)", u)
        base = u.split("?")[0]
        if m:
            out += [f"{base}?mode=0&menuID={int(m.group(1)) - 1}", f"{base}?mode=0&menuID={m.group(1)}"]
        out += [f"{base}?mode=0"]
    elif p == "themed":
        out += [u.replace("/property-to-rent/", "/property-for-sale/").replace("/properties-to-rent/", "/properties-for-sale/").replace("/to-rent/", "/for-sale/").replace("property-lettings", "property-sales").replace("/property/property-to-rent/", "/property/property-for-sale/")]
    return [c for i, c in enumerate(out) if c != u and c not in out[:i]]


def main() -> None:
    keys = sys.argv[1:] or sorted(AGENCIES)
    for key in keys:
        cfg = AGENCIES[key]
        if cfg.platform in ("homeflow", "foxtons"):
            print(f"{key}\t{cfg.platform}\tSKIP (needs a real browser / own handling)")
            continue
        found = None
        for url in candidates(cfg):
            try:
                scraper = build_scraper(cfg)
                rows = list(scraper.search(key, url, max_pages=1))
            except Exception as exc:  # noqa: BLE001
                print(f"{key}\t{cfg.platform}\t{url}\tERR {type(exc).__name__}: {str(exc)[:80]}")
                continue
            if rows:
                prices = [r.price_text for r in rows[:3]]
                print(f"{key}\t{cfg.platform}\t{url}\tOK {len(rows)} cards {prices}")
                found = url
                break
            print(f"{key}\t{cfg.platform}\t{url}\tNO CARDS")
        if not found:
            print(f"{key}\t{cfg.platform}\tNONE")


if __name__ == "__main__":
    main()
