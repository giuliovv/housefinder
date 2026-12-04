"""Daily refresh: re-scrape every agency and merge the result into the
existing dataset, so listings that have come off the market stop being
shown instead of lingering forever.

Per listing this tracks `first_seen`/`last_seen` dates, a `missed_runs`
counter, `off_market` and `unverified`. A listing is marked off-market when
the agency lists it as let/under offer, or when it has been absent from the
agency's search results for MISS_THRESHOLD consecutive successful runs (one
miss alone could be a flaky page). It is `unverified` when it hasn't been
seen in an agency's results within VERIFY_WINDOW_DAYS — e.g. the agency's
site is blocking us — so we can't say it's still available. Both flags only
hide a listing from Browse: its photos and embeddings are kept for the
style-swipe deck, which cares about how a place looks, not whether it's
available. Things that deliberately do NOT count as a miss: an agency whose
search failed outright, and an agency with more listings than --per-agency
(the listing may just be past the cap). Listings not seen at all for
RETENTION_DAYS are dropped (their photo URLs would be rotting by then).

Some agencies (the Homeflow ones, which need a real browser) time out when
scraped from GitHub Actions' IP ranges but work from the long-lived dev host.
So that host runs `--dump` for just those and uploads the raw result to an S3
inbox; the Actions run passes it back in with `--inject` and treats it as if
it had scraped those agencies itself (only if fresh — see MAX_INJECT_AGE_HOURS).

Usage:
    python -m scraper.refresh --listings frontend/public/data/listings.json \
        --per-agency 80 --max-pages 12
    python -m scraper.refresh --dump /tmp/homeflow.json --platform homeflow
    python -m scraper.refresh --listings ... --inject /tmp/homeflow.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import time

from .agencies import AGENCIES
from .sales_agencies import sales_agencies
from . import killswitch, history as history_mod
from . import keys
from .export import BLOCKED, REQUEST_LOG, scrape_agency
from . import price as price_mod
from .price import clean_price_text, implausible_reason

MISS_THRESHOLD = 2
VERIFY_WINDOW_DAYS = 3
# An agency that is blocking us is not a reason to hide its homes at once: its last-known listings stay in Browse, with a
# "last checked N days ago" note, for this long before they are treated as unverified.
BLOCK_GRACE_DAYS = 7
RETENTION_DAYS = 90
MAX_INJECT_AGE_HOURS = 36
BLOCK_BACKOFF_DAYS = 3
_UNAVAILABLE_STATUS = re.compile(r"^(let|let agreed|under offer|reserved|sstc|agreement signed|sold|sold stc|sold subject to contract|sale agreed|exchanged|completed)$", re.IGNORECASE)


listing_key = keys.listing_key


def _unavailable(listing: dict) -> bool:
    return bool(_UNAVAILABLE_STATUS.match((listing["summary"].get("status") or "").strip()))


def merge(
    existing: list[dict],
    scraped: dict[str, tuple[list[dict], bool]],
    today: dt.date,
    grace_agencies: frozenset[str] | set[str] = frozenset(),
) -> list[dict]:
    """`scraped` maps agency key -> (rows, truncated) for agencies whose
    search succeeded; agencies absent from it are left completely untouched."""
    by_key = {listing_key(l): l for l in existing}
    today_s = today.isoformat()
    seen_keys: set[str] = set()

    for agency, (rows, _) in scraped.items():
        for row in rows:
            key = listing_key(row)
            seen_keys.add(key)
            prev = by_key.get(key, {})
            row["first_seen"] = prev.get("first_seen", today_s)
            row["last_seen"] = today_s
            row["missed_runs"] = 0
            if _unavailable(row):
                row["off_market"] = True
                row["off_market_since"] = prev.get("off_market_since", today_s)
            else:
                row["off_market"] = False
                row.pop("off_market_since", None)
            by_key[key] = row

    for key, listing in by_key.items():
        agency = listing["summary"]["agency"]
        if key in seen_keys or agency not in scraped or scraped[agency][1]:
            continue
        listing["missed_runs"] = listing.get("missed_runs", 0) + 1
        if listing["missed_runs"] >= MISS_THRESHOLD and not listing.get("off_market"):
            listing["off_market"] = True
            listing["off_market_since"] = today_s

    verify_cutoff = today - dt.timedelta(days=VERIFY_WINDOW_DAYS)
    grace_cutoff = today - dt.timedelta(days=BLOCK_GRACE_DAYS)
    retention_cutoff = today - dt.timedelta(days=RETENTION_DAYS)
    out = []
    for l in by_key.values():
        # Listings from before this tracking existed have no dates; treat
        # today as their baseline so retention counts from now.
        l.setdefault("first_seen", today_s)
        last_seen = dt.date.fromisoformat(l["last_seen"]) if l.get("last_seen") else None
        cutoff = grace_cutoff if l["summary"].get("agency") in grace_agencies else verify_cutoff   # a blocked agency gets longer
        l["unverified"] = last_seen is None or last_seen < cutoff
        if dt.date.fromisoformat(l.get("last_seen") or l["first_seen"]) < retention_cutoff:
            continue
        out.append(l)
    return out


def refresh_amenities(existing: list[dict]) -> int:
    """Re-derive each listing's amenities from its stored description and features (no requests), so improvements to the
    detection reach homes scraped earlier. Returns how many listings changed."""
    from .attributes import detect_amenities

    changed = 0
    for row in existing:
        text = " ".join([row.get("description") or "", *(row.get("key_features") or [])])
        found = detect_amenities(text)
        attrs = row.setdefault("attributes", {})
        if found != attrs.get("amenities", []):
            if found:
                attrs["amenities"] = found
            else:
                attrs.pop("amenities", None)
            changed += 1
    return changed


def apply_price_checks(existing: list[dict]) -> int:
    """Run the price sanity check over stored rows (new scrapes already do it), so
    a fix to the rules reaches the dataset without re-requesting anything."""
    flagged = 0
    for row in existing:
        s = row["summary"]
        s["price_text"] = clean_price_text(s.get("price_text"))
        reason = implausible_reason(s.get("price_pcm"), s.get("bedrooms"))
        if reason and not s.get("price_flag"):
            s["price_pcm"] = None
            s["price_flag"] = reason
            flagged += 1
    return flagged


def not_backing_off(agencies, blocked: dict[str, str], today: dt.date):
    """Drop agencies that challenged us within BLOCK_BACKOFF_DAYS. Trying a site
    again every day after it has put up a bot check is the opposite of polite;
    a look every few days is enough to notice if it was lifted."""
    cutoff = today - dt.timedelta(days=BLOCK_BACKOFF_DAYS)
    out = []
    for cfg in agencies:
        since = blocked.get(cfg.key)
        if since and dt.date.fromisoformat(since) > cutoff:
            print(f"[{cfg.key}] blocked on {since}; backing off until {dt.date.fromisoformat(since) + dt.timedelta(days=BLOCK_BACKOFF_DAYS)}")
            continue
        out.append(cfg)
    return out


def restore_attributes(existing: list[dict], hist: dict) -> int:
    """Fill `attributes` on stored rows that lack them from the permanent history,
    so a lost/overwritten listings.json never forces re-fetching thousands of
    detail pages from the agencies just to recreate data we already have."""
    restored = 0
    for row in existing:
        if "attributes" in row:
            continue
        attrs = (hist["listings"].get(listing_key(row)) or {}).get("attrs")
        if attrs:
            row["attributes"] = dict(attrs)
            restored += 1
    return restored


def not_too_soon(agencies, hist: dict | None, today: dt.date, force: bool):
    """Agencies configured to be scraped only every N days (scrape_every_days) are skipped until N days have passed since their
    last successful scrape. Their homes stay live in between: nothing is marked missing for an agency that wasn't scraped."""
    if hist is None or force:
        return list(agencies)
    out = []
    for cfg in agencies:
        every = getattr(cfg, "scrape_every_days", 1)
        done = [d for d, counts in hist.get("runs", {}).items() if cfg.key in counts]
        if every > 1 and done and (today - dt.date.fromisoformat(max(done))).days < every:
            print(f"[{cfg.key}] scraped on {max(done)}; this agency is only scraped every {every} days")
            continue
        out.append(cfg)
    return out


def not_done_today(agencies, hist: dict | None, today: dt.date, force: bool):
    """An agency already attempted today — scraped successfully, or tried and
    failed — is left alone: extra runs (code pushes, retries after a failed
    deploy) must never mean extra requests to the same sites. Dates only, so
    this is "at most once per UTC day"."""
    if hist is None or force:
        return list(agencies)
    done = set(hist["runs"].get(today.isoformat(), {})) | {
        k for k, d in hist.get("failed", {}).items() if d == today.isoformat()
    }
    out = []
    for cfg in agencies:
        if cfg.key in done:
            print(f"[{cfg.key}] already scraped today; skipping (use --force to override)")
        else:
            out.append(cfg)
    return out


def _scrape(agencies, per_agency: int, max_pages: int, known: dict[str, dict] | None = None, deadline: float | None = None) -> dict[str, tuple[list[dict], bool]]:
    scraped: dict[str, tuple[list[dict], bool]] = {}
    for cfg in agencies:
        if deadline is not None and time.monotonic() > deadline:
            # Agencies we don't reach are simply left untouched this run (not
            # marked missing) and picked up by the next one.
            print(f"[{cfg.key}] scrape time budget reached; deferring to the next run")
            continue
        result = scrape_agency(cfg, per_agency, max_pages, known)
        if result is None:
            continue
        scraped[cfg.key] = result
        if result[1]:
            print(f"[{cfg.key}] hit the --per-agency cap; not treating unseen listings as gone")
    return scraped


def _load_injected(path: pathlib.Path, now: dt.datetime) -> dict[str, tuple[list[dict], bool]]:
    return _load_injected_payload(path, now)[0]


def _load_injected_payload(path: pathlib.Path, now: dt.datetime) -> tuple[dict[str, tuple[list[dict], bool]], dt.date | None]:
    if not path.exists():
        print(f"no injected results at {path}")
        return {}, None
    payload = json.loads(path.read_text())
    scraped_at = dt.datetime.fromisoformat(payload["scraped_at"])
    if scraped_at.tzinfo is not None:
        scraped_at = scraped_at.astimezone(dt.timezone.utc).replace(tzinfo=None)
    age = now - scraped_at
    if age < dt.timedelta(0):
        print(f"ignoring future injected results from {payload['scraped_at']}")
        return {}, None
    fresh = {}
    for key, value in payload["agencies"].items():
        max_age = 72 if key == 'stirlingackroyd' else MAX_INJECT_AGE_HOURS
        if age > dt.timedelta(hours=max_age):
            print(f"ignoring {key} results from {payload['scraped_at']} (older than {max_age}h)")
            continue
        fresh[key] = (value["rows"], value["truncated"])
    return fresh, scraped_at.date()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--listings", type=pathlib.Path, help="existing listings.json, updated in place (may not exist yet)")
    parser.add_argument("--per-agency", type=int, default=800)
    parser.add_argument("--max-pages", type=int, default=90)
    parser.add_argument("--platform", action="append", help="only scrape agencies on this platform (repeatable)")
    parser.add_argument("--dump", type=pathlib.Path, help="scrape and write the raw per-agency results here instead of merging")
    parser.add_argument("--history", type=pathlib.Path, help="permanent per-listing history file (see scraper/history.py), updated in place")
    parser.add_argument("--killswitch", type=pathlib.Path, help="killswitch.json: agencies listed there are neither scraped nor kept (scraper/killswitch.py)")
    parser.add_argument("--force", action="store_true", help="scrape agencies even if they were already scraped today")
    parser.add_argument("--max-minutes", type=float, default=None, help="stop starting new agencies after this long; the rest are deferred to the next run")
    parser.add_argument("--inject", type=pathlib.Path, action="append", help="pre-scraped results from --dump to merge in (repeatable)")
    parser.add_argument("--exclude-agency", action="append", default=[], help="never scrape this agency locally (repeatable)")
    parser.add_argument("--market", choices=["rent", "sales"], default="rent", help="sales: scrape the for-sale search pages (scraper/sales_agencies.py) into their own files; price_pcm then holds the asking price")
    parser.add_argument("--stirling-state", type=pathlib.Path, help="Lambda state file for block/failure backoff")
    args = parser.parse_args()
    if not args.dump and not args.listings:
        parser.error("--listings is required unless --dump is used")

    registry = AGENCIES
    if args.market == "sales":
        price_mod.set_market("sales")
        registry = sales_agencies()
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    disabled = killswitch.load(args.killswitch)
    if disabled:
        print(f"kill switch: not scraping {sorted(disabled)}")
    agencies = [c for c in registry.values() if (not args.platform or c.platform in args.platform) and c.key not in disabled]

    if args.dump:
        scraped = _scrape(agencies, args.per_agency, args.max_pages)
        if not scraped:
            raise SystemExit("every agency failed — not writing a dump")
        args.dump.write_text(json.dumps({
            "scraped_at": now.isoformat(),
            "agencies": {k: {"rows": r, "truncated": t} for k, (r, t) in scraped.items()},
        }, ensure_ascii=False))
        print(f"dumped {sorted(scraped)} to {args.dump}")
        return

    existing = json.loads(args.listings.read_text()) if args.listings.exists() else []
    hist = history_mod.load(args.history, now.date()) if args.history else None
    injected = {}
    injected_dates = {}
    for path in args.inject or []:
        loaded, scrape_date = _load_injected_payload(path, now)
        for key, result in loaded.items():
            if key in disabled:
                continue
            latest = max((dt.date.fromisoformat(day) for day, counts in hist.get('runs', {}).items() if key in counts), default=None) if hist else None
            if latest is not None and scrape_date <= latest:
                print(f"[{key}] inbox result from {scrape_date} already recorded; skipping")
                continue
            injected[key] = result
            injected_dates[key] = scrape_date
    blocked = hist.setdefault("blocked", {}) if hist is not None else {}

    changed = False
    kept = killswitch.purge(existing, disabled)
    if len(kept) != len(existing):
        print(f"kill switch: removed {len(existing) - len(kept)} stored listings of disabled agencies")
        existing = kept
        changed = True
    migrated = keys.migrate_rows(existing)
    if migrated:
        print(f"namespaced {migrated} stored listing ids by agency (one-off migration, no requests)")
        changed = True
    if hist is not None:
        moved = keys.migrate_history(hist)
        if moved:
            print(f"re-keyed {moved} history records by agency")
        restored = restore_attributes(existing, hist)
        if restored:
            print(f"restored attributes for {restored} listings from history (no requests made)")
            changed = True
    amenities_changed = refresh_amenities(existing)
    if amenities_changed:
        print(f"re-derived amenities for {amenities_changed} stored listings (no requests made)")
        changed = True
    flagged = apply_price_checks(existing)
    if flagged:
        print(f"flagged {flagged} stored listings with implausible prices (no requests made)")
        changed = True
    if changed:
        args.listings.write_text(json.dumps(existing, ensure_ascii=False, indent=2))

    candidates = [c for c in agencies if c.key not in injected and c.key not in args.exclude_agency]
    waiting = not_too_soon(not_backing_off(candidates, blocked, now.date()), hist, now.date(), args.force)
    to_scrape = not_done_today(waiting, hist, now.date(), args.force)
    skipped_done = len(waiting) - len(to_scrape)
    deadline = time.monotonic() + args.max_minutes * 60 if args.max_minutes else None
    scraped = _scrape(to_scrape, args.per_agency, args.max_pages, {listing_key(l): l for l in existing}, deadline) if to_scrape else {}
    scraped.update(injected)

    if hist is not None:
        failed = hist.setdefault("failed", {})
        for cfg in to_scrape:
            if cfg.key not in scraped and cfg.key not in BLOCKED:
                failed[cfg.key] = now.date().isoformat()   # tried today, didn't get through
        for key in scraped:
            failed.pop(key, None)

    # How much we asked each site for, per day, and what a block cost: the data to tune politeness from (a block at ~600 requests
    # in a day on 2026-10-08 and another after ~9 days at ~45 a day, both from Stirling Ackroyd, are what this was added for).
    if hist is not None:
        day = now.date().isoformat()
        per_day = hist.setdefault("requests", {}).setdefault(day, {})
        for key, n in REQUEST_LOG.items():
            per_day[key] = per_day.get(key, 0) + n
        for key in BLOCKED:
            week = sum(d_counts.get(key, 0) for d, d_counts in hist["requests"].items() if d >= (now.date() - dt.timedelta(days=7)).isoformat())
            hist.setdefault("block_log", {}).setdefault(key, []).append({"date": day, "requests_this_run": REQUEST_LOG.get(key, 0), "requests_last_7_days": week})
            print(f"[{key}] blocked after {REQUEST_LOG.get(key, 0)} requests this run ({week} in the last 7 days)")
    for key in BLOCKED:
        blocked[key] = now.date().isoformat()
    for key in scraped:  # got through, so any earlier block is over
        blocked.pop(key, None)

    if hist is not None and args.stirling_state and args.stirling_state.exists():
        state = json.loads(args.stirling_state.read_text())
        status = state.get('status')
        started = state.get('started_at')
        if started and status in ('blocked', 'failed'):
            attempt_day = dt.datetime.fromisoformat(started).date()
            latest_success = max((dt.date.fromisoformat(day) for day, counts in hist['runs'].items()
                                  if 'stirlingackroyd' in counts), default=None)
            if latest_success is None or attempt_day >= latest_success:
                if status == 'blocked':
                    blocked['stirlingackroyd'] = attempt_day.isoformat()
                else:
                    hist.setdefault('failed', {})['stirlingackroyd'] = attempt_day.isoformat()
                print(f"[stirlingackroyd] Lambda {status} on {attempt_day}; preserving listing grace/backoff")

    if not scraped:
        if hist is not None:
            history_mod.save(args.history, hist)       # keep the block/failure records
        if skipped_done:
            print("nothing new to scrape (the rest were already done today or are backing off); data left as is")
            return
        raise SystemExit("every agency failed — refusing to write an unchanged dataset as if it were refreshed")

    if hist is not None:
        for key, result in scraped.items():
            history_mod.update(hist, {key: result}, injected_dates.get(key, now.date()))
        history_mod.save(args.history, hist)
        ended = sum(1 for r in hist["listings"].values() if r.get("ended"))
        print(f"history: {len(hist['listings'])} listings tracked, {ended} ended; backing off from: {sorted(blocked) or 'none'}")

    grace = {k for k, d in blocked.items() if now.date() - dt.date.fromisoformat(d) <= dt.timedelta(days=BLOCK_GRACE_DAYS)}
    merged = existing
    for key in sorted(injected, key=lambda k: injected_dates[k]):
        merged = merge(merged, {key: injected[key]}, injected_dates[key], grace)
    local_scraped = {key: result for key, result in scraped.items() if key not in injected}
    merged = merge(merged, local_scraped, now.date(), grace)
    args.listings.write_text(json.dumps(merged, ensure_ascii=False, indent=2))
    live = sum(1 for l in merged if not l.get("off_market"))
    print(f"wrote {len(merged)} listings ({live} on market) to {args.listings}")
    print(f"agencies refreshed: {sorted(scraped)}; skipped: {sorted(set(registry) - set(scraped))}")


if __name__ == "__main__":
    main()
