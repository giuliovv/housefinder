# Sales (buy) data collection

Started 2026-12-04. **Collection only**: nothing in the site reads this data yet.

- **What:** the for-sale search pages of the agencies we already scrape for lettings (61 agencies on the estatetrack, expertagent, propertyhive, estatesit, themed and starberry platforms). `scraper/sales_agencies.py` holds the URLs; each platform's normal parser is reused (estatetrack and starberry now also accept `/property-for-sale/` links).
- **When:** `.github/workflows/refresh-sales.yml`, daily at 20:41 UTC, in its own concurrency group. It skips the night if the lettings refresh is running, so no agency is hit by both at once. No deploy, no embeddings.
- **Where:** `analytics/sales/listings.json` (same row format as lettings), `analytics/sales/history.json` (first/last seen, price changes) and `analytics/sales/last-run.json` in the site bucket. `analytics/` is outside the deploy's prune list. Like the lettings history it is publicly readable through CloudFront.
- **Price field:** in sales mode every parser still writes the asking price into `price_pcm` (`scraper/price.py` `MARKET = "sales"`). Plausibility is £20k–£150M. "Sold" / "Sold STC" shown only in the price line becomes the status, so sold homes go off-market.
- **New attributes** (on top of the usual ones): `tenure` (freehold / leasehold / share of freehold), `lease_years`, `service_charge`, `ground_rent`, where the page states them. `floor_area_sqft` gives price per m².
- **Not yet covered:** Homeflow agencies and Foxtons (need the dev host's browser), Acquaint agencies (sales menu id differs per agency), May & Co (no listings on its sales page). Re-check URLs with `PYTHONPATH=. python scripts/discover_sales_urls.py [agency …]`.
- **Run by hand:** `python -m scraper.refresh --market sales --listings work/sales/listings.json --history work/sales/history.json`. Use `--platform x --per-agency 3 --max-pages 1` for a small test.
- **Politeness:** the first runs fetch each new listing's page, capped per agency per run (`DEFAULT_MAX_DETAILS_PER_RUN`), so the full catalogue arrives over several nights.
- **Alerts:** the health watcher does not look at sales yet; check `analytics/sales/last-run.json`.
- **Stirling Ackroyd** is collected by the Ireland worker only (`{"market": "sales"}`), invoked by the sales workflow: its own 48h cooldown, never within 24h of its lettings attempt. See `infra/stirling-worker/README.md`.
