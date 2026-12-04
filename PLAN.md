# Plan

## Vision

Scrape London rental listings, analyze photos for physical attributes
(natural light, kitchen/bathroom size, etc.) that don't show up in standard
portal filters, and learn each user's interior-design style preference from
a swipe-style like/dislike interface — then surface listings that match both
the hard filters and the learned style.

## Data sourcing — decided

Rightmove/Zoopla/SpareRoom scraping was considered and set aside as the
primary source: Rightmove and Zoopla actively fight scrapers (anti-bot +
real legal precedent for scraping at scale), and SpareRoom's `robots.txt`
explicitly disallows most of the actual search mechanics. Instead: **target
the underlying lettings-website software platform** each agency's site runs
on (Homeflow, PropertyHive, and — UK lettings-software market being
consolidated around a handful of vendors — likely Reapit/Alto/Vebra next).
One parser per platform covers many agencies at once, with a much lower
legal/technical risk profile than the big portals. See `docs/` (start at `docs/README.md`) for the
current parser status.

## Phases

1. **Data source validation — done.** See above.
2. **Ingestion & normalization — in progress.** Two platform parsers
   (Homeflow, PropertyHive) verified against real live sites, with offline
   regression tests, now pulling 250 listings from 6 agencies across 4
   themes: innercityestates.com, tatesestates.co.uk (standard theme) +
   johndwood.co.uk, aspire.co.uk (panel theme) on Homeflow; properly.space +
   parkgate.co.uk on PropertyHive. Tates/Aspire were added specifically to
   fix a real gap: johndwood's ultra-prime pricing (£14k-65k pcm) meant
   central/west London had effectively no affordable inventory in the
   dataset — tatesestates alone brought that down to ~£2,000 pcm in W14.
   Reapit Foundations and Alto were both checked and ruled out: both are
   backend CRMs that many different website vendors plug into, not a single
   shared public-facing template the way Homeflow/PropertyHive are — no one
   selector set could cover "Alto-integrated sites" the way it does for
   Homeflow/PropertyHive's own hosted templates. Vebra (now Alto) and Dezrez were checked on 2026-10-07 and
   ruled out for the same reason as Reapit/Alto: both are back-office CRMs
   whose "website" side is a data feed (an API import into whatever site the
   agency's web vendor built — their own docs describe WordPress feed
   plugins), not a shared public template, and their APIs need agent
   credentials. Agencies on them look different from each other, so there's
   no single parser to write. The useful observation: Stirling Ackroyd's
   photos come from Reapit's CDN but its *site* is Property Hive — the
   scrapable unit is the website platform, whatever CRM sits behind it.
   Added Stirling Ackroyd (Property Hive, own theme preset, truthful
   non-"bot" User-Agent because its server 403s scraper-looking ones;
   ~320 London listings). Discovery (2026-10-07, `scraper/discover.py`): OpenStreetMap lists 641
   London estate agents with websites; fingerprinting their homepages found
   49 on Property Hive, 25 Expert Agent, 10 Street, 8 Jupix, 5 Gnomen, 2
   Apex27, ~56 behind a Cloudflare challenge, 124 unreachable. Of the 49
   Property Hive sites, ~22 have a working lettings results page
   (`/?post_type=property&department=residential-lettings` is the stock
   Property Hive search URL and works on most): andrewlloyd.net, kayandco.com,
   spencermunson.co.uk, pompproperties.com, victormichael.com,
   bargets.co.uk, astonchase.com, oakhill.london, oaktreewestlondon.co.uk,
   veezedresidential.co.uk, njestates.co.uk, wdbproperty.co.uk,
   thomasjamesestateagents.co.uk, wilkinsonbyrne.com, lakinandco.com,
   sturgeslondon.co.uk, andrewreeves.co.uk, griffingroup.co.uk,
   fairfieldestates.co.uk, hiltons-estates.co.uk, aspenestateagents.co.uk,
   edward-barclay.co.uk. Several use Property Hive's stock markup
   (`li.type-property`, `.price`, `.rooms .room-bedrooms`), so one generic
   "default" theme may cover many. Built the generic `stock` theme and live-checked 21 of them (robots.txt
   allowed us on all). **Added (8):** Sturges, Thomas James, Wilkinson Byrne,
   Oak Hill, Oaktree West London, NJ Estates, Andrew Reeves, Spencer Munson
   — ~105 London listings in total (small independents; many already let).
   **Not added, and why:** pompproperties, bargets, astonchase (ultra-prime,
   £4k-40k *per week*); aspenestateagents, edward-barclay, griffingroup,
   fairfieldestates, lakinandco (Surrey/Essex/Herts/outer-London, not London
   by our filter); veezedresidential (placeholder/test data); kayandco,
   wdbproperty, andrewlloyd, hiltons-estates, victormichael (different markup
   — detail pages or cards don't parse with the stock theme; each would need
   its own preset). Where a card doesn't show beds/baths, `detail()` falls
   **Expert Agent (2026-10-08)** turned out to be a true shared website
   platform (Joomla "eapow" template, `/properties-to-let`,
   `/properties-to-let/property/<id>-slug`, offset paging via `?limitstart=N`):
   new `scraper/expertagent.py`, 17 agencies added (~240 London listings:
   Circa, W J Meade, Frost, Sales & Lettings, Messila, Houghton, White
   Estates, David Harris, Elegant, Park Heath, Mile Estates, Pollard Machin,
   Elite & Co, Brian Thomas, HJC, Amanda Roberts, May & Co). Skipped
   jamesneave.co.uk and grantallen.com (essentially no London stock); four
   more Expert Agent hits (squiresestates, collins-sarwar, griffingroup,
   homeviewestates) use a different template. London detection moved to
   `scraper/london.py` (district/borough names + postcodes), since these
   sites often write just "Mile End" or "Maida Vale". Street / Jupix hits
   from discovery were checked 2026-10-08 and **not built**: *Jupix* (ZPG
   "estateweb" sites: russellcollins, chissickestates, sintonandrews, ...) render
   results client-side via a Knockout/JS API, so they'd need Playwright and a
   bespoke parser for ~3-4 London-ish agencies; *Street* ("Spectre"/WordPress
   plugin sites: portland, payne, davies, birchills, bourne, ...) differ site
   by site, so no shared parser, and only ~1-2 are London (portland: Kensal Rise
   / Queen's Park). **Estate-Track (built 2026-10-08):** a Next.js template with
   schema.org JSON-LD on every detail page (`scraper/estatetrack.py`).
   16 agencies, ~900 London listings: Squires, Woodward, Charles Eden, Nathan
   K, Hot Black Desiato, EJPR, Compton Reeback, Parkes Estates, Edmund, GoView
   London, Glen Hall, Daniels, Collins Sarwar, Homeview, AJR Property, James
   Anderson. Rents under £300 pcm are dropped (parking spaces/garages are
   listed among lettings). Central coverage from this batch is thin (Parkes:
   Belgravia/Marylebone, Compton Reeback: St John's Wood/Maida Vale) — a
   separate hunt for Pimlico/Chelsea/City agencies is needed.
   **Starberry CMS (built 2026-10-08, found via the central-London hunt):**
   `scraper/starberry.py` — Dexters (~970 London lettings, median £5k pcm,
   Notting Hill/Kensington/Fulham/Hampstead/Westminster/Mayfair), Jonathan
   Arron (Kensington/Mayfair), Battersea & Nine Elms. Three card layouts
   across themes, weekly or monthly prices. Central hunt method: OSM
   coordinates (`discover.py` now records lat/lon) -> 193 agencies within
   Zone 1-2; 102 matched no platform, so third-party hosts on their pages were
   counted to find shared vendors: GNB Property (6: Kravens, Interlet,
   Griffins, Metropole, Michael Charles, FMJ), Acquaint CRM (3: Home
   Fullstop, Astberrys, Ashdown Marks), The Property Jungle (3: Faradays,
   Alexander Lewis, McKee), EstatesIT (3: Londonwide, City Rooms, Lyons) —
   all unchecked — **next up (agreed 2026-10-08):** check these four vendors
   (GNB Property, Acquaint CRM, The Property Jungle, EstatesIT) for a shared
   lettings template and build parsers fixture-first. Remaining central Property Hive agencies with unusual
   markup: Kay & Co, Pomp, Bargets, Aston Chase (all prime, weekly rents).
   Embedding is now 12 photos/listing for new listings, 4 parallel downloads.
3. **Image feature extraction — not started.** Room-type classification +
   cheap object-detection proxy for "big windows"/"large sink"-type
   attributes, reserving a VLM pass for a pre-filtered shortlist rather than
   every photo of every listing (cost). Explicitly *not* a prerequisite for
   Phase 4 — CLIP embeds raw photos directly, no upstream feature-extraction
   step needed (a real question that came up: it seemed like it should make
   CLIP "easier", but they're independent techniques for different
   problems — structured facts vs. learned subjective style).
4. **Style swipe & preference learning — done, first pass.** CLIP-embeds
   (via `fastembed`'s ONNX export of OpenAI's ViT-B/32 — ONNX chosen over
   PyTorch specifically for this host's tight disk/memory) every listing's
   photos + description into one shared 512-dim space. Swipe UI + preference
   vector (centroid of liked minus disliked) + match-ranked browsing all
   built and working end to end against the real 250-listing/3,004-photo
   dataset, fully client-side (no backend, swipes persist in `localStorage`
   only) — and can now be rated directly from the Browse grid too, not just
   the dedicated swipe deck. See `docs/style-matching.md` for
   the mechanic and what's been verified vs. not. Not yet validated against
   a real person's actual taste — only that the embedding space itself
   discriminates between interiors, and that discrimination margin narrowed
   noticeably as the dataset first grew more style-diverse, then held
   roughly steady on the next growth pass (worth understanding before
   leaning on match scores much more).
5. **Filter/search — in progress, first pass done.** Client-side filters on
   the Browse tab: agency, postcode area (multi-select, derived from the
   address string via `frontend/src/lib/location.ts`, pickable either from a
   plain dropdown or a Leaflet map of area centroids —
   `scraper/geocode_areas.py` + `NeighbourhoodMap.tsx`), price range,
   minimum bedrooms/bathrooms. Still to combine with Phase 3's derived
   visual attributes once those exist.
6. **Recommendations & notifications** — combine filter results + style
   ranking, notify on new matches.
7. **Joint/shared matching — deferred, not started.** Two people
   house-hunting together each swipe their own style and set their own hard
   filters, and the app surfaces what satisfies *both* — combined
   preference vector, intersected filters (e.g. the higher of two
   minimum-bedroom asks, the overlap of two price ranges). The real design
   fork: this is the first feature that can't stay pure
   localStorage-on-one-device, because "two people" almost always means
   two separate phones. Options, cheapest first: (a) both people swipe on
   the *same* device in turn, under two local profiles, combined
   client-side — no backend, but awkward in practice; (b) one person
   generates a shareable link encoding their preference vector + filters
   (base64 in the URL), the other opens it on their own device and the app
   combines it with their own local state — still no backend, but the
   vector is ~512 floats and doesn't compress small, so the link would be
   long/ugly; (c) a minimal shared-state backend (even just a small
   DynamoDB table behind an API Gateway/Lambda) that both devices read
   from — the most natural UX, but the project's first real backend,
   which is the same fork Phase 8 below (agency outreach) already flags as
   a bigger decision than it looks. Worth deciding (b) vs (c) once this is
   actually prioritized rather than guessing now.
8. **Agency outreach automation — deferred, not started.** A "reach out"
   button that has an agent email the agency and follow up to schedule a
   viewing, gated as a premium feature. Deliberately not building this yet
   — it's a different tier of feature from everything else here: the first
   one that needs a real backend, the first that takes a real-world action
   on a third party (an actual email to an actual agency, potentially
   repeated follow-ups), and "premium" implies accounts + payments, a
   genuine architecture shift from the current no-backend/single-user/
   localStorage design. Open questions to resolve before building any of
   it: (a) personal tool vs. actual paid multi-user product — very
   different builds, and PLAN.md's "personal tool vs. eventually-multi-user"
   question below is now blocking, not academic; (b) how autonomous should
   "follows up" be — one inquiry email vs. an agent that reads replies and
   negotiates viewing times, the latter being a much bigger, more
   failure-prone system; (c) tone/disclosure, so this doesn't read as spam
   or misrepresent the user to an agency they might actually want to rent
   from.

   **Bot challenges and back-off (2026-10-08):** `http.get` raises `Blocked`
   on captcha/challenge responses; `refresh.py` records the agency in
   `history.json -> blocked` and skips it for 3 days, then tries once more
   (steady-state runs are ~45 search-page requests per big agency, details are
   fetched for new listings only). Stirling Ackroyd got a SiteGround captcha
   after ~600 requests in a day during testing; it stays in the list under this
   policy, with the permission email still the real fix.
9. **Market analytics — data collection started 2026-10-08.** Goal: learn
   how long different kinds of property stay on the market, how often rents
   are cut, and how supply moves, by area / bedrooms / agency. Collection
   can't be back-filled, so it comes first; analysis later. `scraper/history.py`
   keeps a permanent per-listing record in `s3://…/analytics/history.json`
   (separate from the pruned `listings.json`): first/last seen (flagged
   *exact* only if the agency had been scraped before, so a new agency's
   inventory doesn't fake "listed today"), every price and status change, the
   date the agency first showed it let/under offer, the date it vanished (two
   consecutive misses from a successfully scraped agency), relist count,
   area/beds/baths, plus a per-day count of what each agency returned (so
   agency outages show up as gaps, not as mass disappearances). *Gone is not
   let*: disappearance can be a withdrawal, so "let agreed" status dates are
   the better time-to-let signal where an agency shows them (most do not —
   many just delete the listing). Also collected now (`scraper/attributes.py`, per
   listing under `attrs` in the history): property type (flat/house/studio/
   room/maisonette/bungalow), furnished (furnished/unfurnished/part/optional),
   deposit, available-from date ("now" or ISO), floor area in sq ft (parsed
   from descriptions, either unit, sanity-bounded), EPC letter, council tax
   band, full postcode where the listing gives one (otherwise the outward
   code, e.g. SW1P, is always kept as `area` for weighting by district),
   amenity flags (garden/balcony/parking/lift/concierge), lat/lon where the
   site exposes them (Estate-Track), photo count. Every field is optional —
   missing means the site didn't say. Existing listings are re-fetched once to
   backfill these. Still to add if wanted: a derived "price reduced" flag
   (computable from price_history at analysis time, so no collection needed).
   Caveats to keep in mind when reading results: listing ages are only exact
   for listings first seen after their agency's first run; all Homeflow
   listings are frozen (blocked), so they carry no market signal; Dexters/
   Estate-Track/Expert Agent inventory skews central/west and prime.

   **Style data size (2026-10-08):** `embeddings.json` (all photos' full
   vectors) had grown to 154MB, which every visitor downloaded. It is now the
   *working store* only (`s3://…/work/embeddings.json`, never shipped), and
   `scraper/export_embeddings.py` builds the site files: `ranking.bin` (every
   photo of every browseable listing as int8 + scale, 9.7MB), `ranking-index.json`
   and `deck.json` (1,500-photo sample incl. let/unverified listings, for the
   swipe deck); first load ~12MB instead of ~155MB. Measured on simulated
   users before choosing: an averaged vector per listing keeps only ~15-20% of
   today's top 20; 5 representative vectors ~40-55%; PCA-reduced vectors or
   6-10 diverse photos per listing ~30-90% — all rejected. Full-dimension int8
   for every photo is essentially exact (rank correlation 0.9996; the page's
   match % differs from the unquantised calculation by <1 point, i.e. display
   rounding). Swipes now store their own vector in localStorage (v2), so a
   taste profile survives listings expiring; v1 swipes migrate when their photo
   is still in the data.

   **Dead photos (2026-10-09):** agencies delete a let listing's photos while our
   embeddings (and the swipe deck) live on; the CDN then serves an "Awaiting image"
   placeholder, often with a 404 status, which browsers draw happily (3.7% of the
   deck, mostly Homeflow's image servers). `scraper/photo_health.py` probes photo URLs
   (HEAD; alive = 200 + image type + not a stub), cached in
   `analytics/photo-health.json` (alive re-checked after 14 days, dead after 30); the
   exporter drops dead photos from `ranking.bin`/`deck.json` (the deck takes the next
   photo in line) and writes `dead-photos.json`, which listing cards filter on. The
   deck also skips any image that fails to load or arrives as a speck, and the
   embedding step refuses tiny, blank or known-placeholder images (md5 list in
   `embeddings.py`). First run probes ~4,500 photos (~5 min), later runs a rolling slice.

   **Listing identity and alerts (2026-10-09):** keys are now `platform:source_id`
   with the agency baked into `source_id` for platforms whose ids are only unique per
   site (Property Hive, Expert Agent, Estate-Track, Starberry) — 6 cross-agency id
   collisions had been silently overwriting listings. Stored listings, history and
   embeddings migrate on load (idempotent; embeddings re-keyed by alias and only reused
   if the photos belong to the listing), so nothing is re-downloaded; the collided
   listings reappear at the next real scrape. Failure alerts: see README "Alerts (ops)".

   **Non-property photos (2026-10-09):** feedback flagged the odd London Eye / skyline
   in the swipe deck. `scraper/photo_classes.py` classifies every stored photo vector
   zero-shot with CLIP text prompts (interior / exterior / junk: views, landmarks, EPC
   charts, floor plans, maps, logos) — no downloads, prompt vectors committed so CI needs
   no text model. Checked on contact sheets of 28k real photos (junk ~0.8%, near-pure).
   The deck shows only clear rooms (p_interior >= 0.8, ~79% of photos); junk is left out
   of the ranking (so it can't be rated or influence scores) but stays visible in listing
   cards — floor plans and views are useful to renters. A per-device "Not a room? Skip"
   link covers misses. Crowd-sourced "mark as not relevant" flags were deliberately not
   built: they need the project's first write backend plus abuse protection/accounts for
   a ~1% problem the classifier already handles; revisit when a backend exists for
   notifications/joint search. The deck order is shuffled per browser (random seed in
   localStorage; "start over" reseeds).

## Infra

- `frontend/` (Vite/React) + `infra/` (CDK: S3 + CloudFront) — done, deployed
  to Giulio's personal AWS account. Live at
  https://d1kri12g86gqhh.cloudfront.net.
- **AWS vs. moving to something free like Vercel — decided: stay on AWS.**
  Current spend is already near-zero at this traffic (S3 + CloudFront for a
  few MB of data, plus a few cents per one-off temp-EC2 scrape/embed job —
  see `infra/README.md`'s "one-off heavy jobs" section), so migrating
  wouldn't meaningfully save money. It would also throw away a working,
  tested CDK stack (including a custom-domain setup in progress) for real
  migration effort and cutover risk. The actual appeal of Vercel here isn't
  "free," it's "git push and it's live" — but that ergonomic is available
  on the *current* AWS setup too, via a GitHub Action that runs the
  existing `cdk deploy` on push, no migration needed (see below). Vercel
  would only be a clear win if the goal were "stop touching CDK/
  CloudFormation entirely," and even then its serverless functions aren't
  suited to the scraping/embedding pipeline (execution-time limits far
  below the multi-minute Playwright + fastembed jobs this needs) — that
  compute would have to live somewhere else regardless (GitHub Actions
  runners are the natural fit, see below), so a Vercel migration would only
  ever cover the static frontend, not the actual automation this section is
  about. Worth re-opening if the project ever needs paid/commercial hosting
  (Vercel's free Hobby tier is personal-use-only per its own ToS, which
  would matter if Phase 8's "premium" agency-outreach feature ever ships).
- **Scraping/embedding automation — built, with one known gap.**
  `.github/workflows/refresh-and-deploy.yml` runs daily (05:00 UTC), on manual
  dispatch, and on pushes touching `frontend/`, `infra/` or `scraper/` (a
  push only scrapes if its commit message contains `[refresh]`; otherwise it
  just redeploys with the current data). It authenticates to AWS with GitHub
  OIDC (role `housefinder-github-deploy`, defined in `infra/lib/ci-stack.ts`,
  main branch of this repo only — no stored keys), pulls the live data from
  S3, runs `scraper.refresh` -> incremental `scraper.embeddings` ->
  `geocode_areas`, builds, and `cdk deploy`s. `scraper/refresh.py` tracks
  `first_seen`/`last_seen`/`off_market` per listing: let/under-offer status or
  two consecutive misses marks it off-market (hidden in the UI, pruned after
  14 days); an agency whose search failed, or that exceeded the per-agency
  cap, never counts as a miss. Verified end to end on 2026-10-07 (deploy
  path, and a scrape run). **Known gap — Homeflow is now behind a Cloudflare challenge:** as of
2026-10-07 all four Homeflow agencies (innercityestates, johndwood,
tatesestates, aspire) answer plain requests with a Cloudflare "Just a
moment..." challenge (HTTP 403) — from GitHub runners *and* from the dev
host, where the same scrape worked weeks earlier. That's active bot
protection, which this project's stance is not to defeat, so those agencies
can no longer be refreshed. Their ~164 live listings are left untouched
(never wrongly expired by a failed scrape) but can't be verified as still
available; PropertyHive agencies refresh fine. `scraper.refresh` has
`--dump`/`--inject` (scrape on one host, merge on another) from an attempt to
route around IP-based throttling; it's not needed unless that returns. Open
decision: how long to keep unverifiable Homeflow listings visible, and
whether to replace them with agencies on other platforms.

## Open questions (unresolved, revisit later)

- Does the style-matching actually feel right against a real person's taste,
  not just "the embedding space discriminates between interiors" (verified,
  though a shrinking margin as the dataset diversifies is now a real open
  question too — see README's "Known gaps") vs. "this surfaces flats I'd
  actually like" (not yet tried by a human).
- Swipe-deck diversity — currently only the 6 existing agencies' actual
  photos; may need a curated non-listing seed set if that turns out too
  narrow/repetitive once someone actually swipes through it.
- Geographic/volume scope beyond the current 6-agency demo dataset.
- Budget appetite for VLM calls per listing (main recurring cost driver for
  Phase 3).
- Personal tool vs. eventually-multi-user — affects how seriously the
  scraping legal question needs revisiting.

## More agencies, round 3 (2026-10-09)

Re-scanned the 475 OSM candidates that matched no platform (homepage third-party hosts, generator tags) and counted vendors:
GNB Property 22 sites, Property Jungle (tpjfb/thepropertyjungle) ~19, EstatesIT 14, Acquaint 10, Starberry 11, Estate-Track 16 (all done).
**Added (14, ~190 more London listings):** Acquaint: John Wilcox (Holland Park/Kensington, prime), Amber & Co, Bryants, Austin Chambers,
Kings Accommodation, Albany Residential. EstatesIT: London Estates (Putney/Kensington/Fulham), Latymers (Hammersmith/Kensington), Gareth James,
Allan Howard, B Gibson (Highgate), Coultons, Kenton Homes (Orpington). Starberry "nurtur" 4th card layout: Robinson Jackson.
Property Hive stock: R L Morris. Fixes found on the way: `parse_price_pcm` now reads "£26,000 pcm (£6,000 pw)" as the monthly figure (it
converted the *weekly* one wrongly and flagged a genuine £26k Holland Park rent as implausible); Acquaint titles that contain "Price £..."
no longer leak into the address.
**Not added:** EstatesIT cityrooms (room lets), alexneil/jasonoliver (no results); 17 of the 19 further Property Hive hits (no stock lettings
markup); Starberry gibbs-gillespie / acorn-john-payne (Herts/Kent, differing card markup); Property Hive hits that are really sales-only.
**GNB Property re-check:** the earlier "skip" was premature: pages ARE server-rendered (prices appear as `&#163;` entities, cards
`.property_div > .fe_price`, detail `/property/<id>-slug`), but each site has its own template (`estate_template_*`), the lettings page only
shows ~10-17 featured cards and 17 of 22 sites have no `.fe_price` markup — so per-site presets for ~5 small outer-London independents. Not built.
**Scheduler:** GitHub dropped the 2026-10-09 05:23 UTC cron (the only scheduled run ever seen was 2026-10-08 11:40). Added fallback crons at
11:47 and 17:13 UTC behind a `check` job that exits if today's scrape is already recorded in analytics/history.json.

## Foxtons, central London only (2026-10-09) — owner-accepted risk, with a kill switch

Foxtons' search pages are Next.js server-rendered (`__NEXT_DATA__` carries up to 20 results with photos, price, beds, baths, lat/lon,
floor area), so no detail pages are needed. Their robots.txt allows `/properties-to-rent/<area>` and `?page=N` but disallows `/api/` and
`?order_by=/?prop_type=/...`; we never touch those. Their website terms prohibit reuse of content for commercial purposes and incorporation
in other websites: **the owner decided (2026-10-09) to accept that risk for this non-commercial project, limited to central London.**
Safeguards, all in code: central areas only (30 Foxtons area slugs, central postcode districts only); robots.txt re-fetched and every URL
checked (wildcards included) each run, stop if disallowed; one request per 3 s, ~100 page requests/day, no detail requests, identifying UA,
stop at the first challenge; recently-let rows skipped (about 3 of 4 rows on their pages). **Kill switch:** `python3 ops/killswitch.py off foxtons "reason"`
writes `s3://…/killswitch.json` (outside the deploy's prune) and invalidates it on CloudFront: the website hides the agency's listings and swipe
photos within seconds without a deploy, the next workflow run (scrape or deploy-only) removes its rows from listings.json, and the scraper skips it.
`on` re-enables. If Foxtons ever objects or blocks us: `off`, and consider emailing them for permission/a feed.

## Match scoring: centred Rocchio (2026-10)

Observation: scores read ~90% while only likes existed, then fell to ~20% once dislikes arrived ("stronger results with fewer swipes").
Cause: all CLIP photo vectors share a large common component; with likes-only the preference vector *is* that component.
Fix (literature: Rocchio feedback; mean-centring as in All-but-the-Top / CLIP mean-shift): subtract the catalogue's mean photo vector
before comparing and weight dislikes at 0.5 (`computeCenteredPreference`, `embeddingStore.scoreListings`).
Simulated users (real photos, style-label tastes, 10% mistaps), ranking AUC current -> centred+0.5: 5/0 swipes .68->.75, 8/4 .73->.76,
20/10 .79->.81, 40/40 .81->.82; top-10 raw score now 55-69% at any swipe count instead of 95% -> 26%.
Rejected: tier badges ("Strong match") — wrong confidence if the person disagrees; multi-centroid / nearest-neighbour scoring (bigger raw
scores, worse ranking); textbook gamma=0.15 without centring (worse ranking, all scores ~95%).
Untouched on purpose: `preferenceVector` (uncentred) still drives the style-words, `tasteRead` calibration.

## Central London agency hunt, round 4 (2026-10-10)

Scanned the 204 reachable OSM agencies inside central London (lat 51.475-51.56, lon -0.23 to -0.04) that we don't cover: homepage -> lettings
link -> count price strings (outside <select>/<option>, which fake "£1,000 pcm" filters) and property links. ~55 have a server-rendered
lettings page; almost all are one-off WordPress/custom sites, so a shared-platform parser doesn't exist. Built `scraper/themed.py`: a
selector-config scraper (`Theme` in `scraper/themes.py`: card/address/price/beds selectors; next page by rel/text; photos found by the
`og:image` folder heuristic) so a new site is ~6 config lines plus a fixture test. **Added:** Greater London Properties (Soho/West End,
~295 rows, ~50 available) and Plaza Estates (Knightsbridge/Chelsea ultra-prime, weekly rents, ~78 available).
**Checked, not added (low yield / needs more work):** T&K (Hampstead, 131 rows, 9 available), Foundation Estates (81 London, 9 available),
Bargets (ultra-prime, 15 available), Hudsons (Marylebone, card markup unclear), Estateology (Kensington, big page, unfinished),
Benham & Reeves (Reapit site, 36 links), Burghleys, Johns & Co (Battersea), Lurot Brand (Property Hive variant, 0 results with stock theme),
Naylius McKenzie / Paul Lee (the same "streeten" vendor, 0 results with stock theme), KFH / Martin & Co (Gatsby / franchise).
Foxtons/Savills/Hamptons/Chestertons: see above (Foxtons added; the others robots-blocked or behind bot protection).
- 2026-10-13: added OB Private (obprivate.co.uk; Mayfair/Hyde Park/Notting Hill/Chelsea prime lettings, ~164 rows) through the selector scraper
  (`obprivate` theme: `PropertyCard` blocks, unit in the price label, paging by `/page/N/` because their "next" link leads to a different
  results list, photos named after one reference through an image CDN). Photo gathering also reads image URLs from the raw HTML now.
- 2026-10-14: added Benham & Reeves (benhams.com; ~168 lettings across London, mostly zones 2-3 plus some Chelsea/Kensington; paging by `?page=N`, photos
  named after the Reapit reference) and Hudsons (Marylebone/Bloomsbury, ~10 homes, one page). **Estateology skipped:** 2 MB pages that time out when
  asked for more than 10 rows, and 9 of every 10 rows are already let (1 available). Knight Frank: the lettings pages are an empty shell filled by their
  private API (`api-v2.web.prd-knightfrank.com`, returns an error to an honest client): not pursued, same stance as Savills.

## Features from photos (2026-10-14)
Idea from the user: the "your style so far" words already surface "garden" when you swipe right on gardens. Those labels only rank
*within* the taste direction, they are not a detector (raw cosine to "Private garden" vs the text-derived garden flag: AUC 0.48). A proper
zero-shot detector (garden/terrace/balcony prompt sets vs the interior/exterior prompts, softmax, best photo per listing) reaches AUC
0.79 / 0.66 / 0.76 against the text flags, and on contact sheets of homes whose text did not mention it: gardens at p>=0.6 were 20/20 real,
terraces at 0.9 were 9/9 (0.6 was ~60%), balconies at 0.7 only ~50% (interiors with French doors), so terrace and balcony need 0.9.
Implemented in `scraper/photo_classes.outdoor_features` and stored in each listing's `attributes.seen_in_photos` by
`export_embeddings`; the Browse "Must have" filter uses text amenities OR photo-seen. On the live data: 361 gardens, 144 terraces, 26 balconies
seen in photos. Weak spots: communal gardens and parks count as gardens; balcony detection is conservative.

## Notes 2026-10-14 (price history, agencies, Homeflow)
- Price history IS recorded (`analytics/history.json`: per listing dated prices and statuses, first/last seen, relisted). 4,746 homes tracked
  since 2026-10-08; 67 real price changes so far (+9 sub-2% moves that are weekly/monthly rounding or the parser fix). It is private:
  the site can't show "price dropped" yet. **Idea: publish a slim `price-changes.json` and badge cards ("Price dropped £100").**
- Agency sweep of 243 non-central OSM agencies: little left worth building. Winkworth (UK-wide, 14 results/page, robots forbids the paging
  params, commercial + non-London mixed): skip. Lexingtons / Charmill / Braithwait share the `wp-property-feed` plugin (`article.wppf_property_item*`)
  but are N11/N12: one theme would cover three agencies if ever wanted. The rest are bespoke sites, mostly-let pages or non-London.
  The real remaining gap is behind bot protection / private APIs (Hamptons, Chestertons, Knight Frank, Savills): needs permission emails.

- Homeflow (John D Wood, Inner City, Tates, Aspire; ~164 homes) are still unverified/hidden: Cloudflare challenge also from this host (the 2026-10-07
  dump timed out). Not bypassed, by policy.
- iOS Safari zoom-out on swipe right: the dragged card widened the page (scrollWidth 536 vs 390); fixed with `overflow-x: clip` on html/body/#root/.app.
- 2026-10-14: price drops shipped. `scraper/price_changes.py` writes the slim public `price-history.json` (homes with a real >=2% change) on every
  scraping run; cards show "↓ £100" and a step chart (first and latest price labelled, one series, one axis); Filters > Must have > "Price dropped".
  67 of the first 73 changes were downwards (Stirling Ackroyd 29, Dexters 15): plausible (unlet homes get reduced) but worth watching for parser artefacts.

## Chestertons recheck (2026-10-19)

- Chestertons advertises London lettings on branch/location pages (for example
  `/branches/putney/lettings?page=1`), and its public pages reference Homeflow
  assets. That is a platform hint, **not** proof that either existing Homeflow
  parser theme fits its search cards or pagination.
- A single identifying HTTP request to `robots.txt` and a single request to a
  lettings page both returned Cloudflare `403` challenges from this host. One
  normal Playwright Chromium navigation to the lettings page also returned
  `403 Just a moment...` with zero cards. We did not solve the challenge,
  rotate IPs, or probe private APIs.
- Do not add Chestertons to `AGENCIES` yet: the daily workflow would only
  record failures. Ask Chestertons for a permitted listing feed/API or explicit
  crawl access. If granted, capture a real search/detail fixture, verify
  pagination and photos, then add a bounded adapter and tests before activation.
- 2026-10-19 one-page FlareSolverr experiment: an isolated eu-west-1 Spot
  instance ran FlareSolverr 3.5.2 against the Putney lettings page. It reported
  `Challenge solved!`, HTTP 200, and ~1.09 MB of HTML containing a lettings
  marker. This establishes possible technical access, **not** a validated
  Chestertons parser: the test did not save a card/detail fixture, confirm
  listing counts, inspect pagination, or test repeated collection. The response
  also contained a generic challenge-related string, so future tests must
  confirm actual listing DOM rather than trusting the tool's success message.
  No scheduled scraper or persistent FlareSolverr service was deployed. Using
  challenge solving for collection would change this project's current
  no-challenge-bypass policy and should be a deliberate decision.

## First-load weight (2026-10-16)
A new visitor used to download ~30 MB before the first photo: `listings.json` 15 MB (CloudFront only compresses files up to 10 MB, so it went out
uncompressed; it gzips to 1.8 MB) and `ranking.bin` 14 MB. Now: the first view needs `deck.json` only (~0.9 MB). `browse.json` (slim copy of the live
listings built by `export_embeddings.build_browse`: 3,035 rows, 4.9 MB raw / 0.56 MB compressed) and the ranking matrix load once the visitor opens
Browse/Saved or has swiped 10 photos (`EmbeddingStore.ensureRanking`; `rankingReady` gates match scores). The frontend falls back to `listings.json`
if `browse.json` is missing. Still to do: `ranking.bin` (14 MB, binary, above the compression limit) could be split in two or trimmed.

## Domain: houseswipe.uk (2026-10-18)
Bought at Squarespace. Plan: DNS in a Route 53 hosted zone (`Z04695232HWJDPQPMVGTX`, ~$0.50/month; the Squarespace domain's nameservers are
pointed at it, because Squarespace's apex ALIAS records are unreliable with external hosts), ACM cert in us-east-1
`e030faef-0528-4ae1-b4a6-01fb2ee6d618` for houseswipe.uk + www + houseswipe.giuliovaccari.it (DNS validation records for the .uk names already in the
zone; the old domain's validation record already exists in Google DNS). CDK change written (`infra/lib/infra-stack.ts`: `domainNames` context, alias A/AAAA for
apex and www, a CloudFront Function that 301s every non-canonical host to houseswipe.uk keeping path and query, so old links and `?board=` shared lists
keep working). **Not yet applied:** the new `cdk.json` context is in /tmp/cdk.json.new (domainNames, certificateArn, canonicalZoneId); apply it and push only
after the nameservers are delegated and the cert shows ISSUED, otherwise the old domain would redirect to a name that doesn't resolve. Afterwards update
canonical/og:url/og:image in index.html, sitemap.xml, robots.txt to houseswipe.uk. Domain email later: add MX/SPF/DKIM records to the Route 53 zone.

## Politeness, request accounting and block grace (2026-10-19)
Stirling Ackroyd (SiteGround captcha) blocked us again on 2026-10-16: the first block was on 2026-10-08 after ~600 requests in one day (repeated full test
scrapes, lifted after a day), the second after ~9 days of ~45 requests a day (a ~430-request first scrape on day 1, then ~27-45 search pages + ~10 new-listing pages
daily; the page also answers from this host's IP). Among 76 agencies probed on 2026-10-18 only SA challenges us, so it is specific to their protection.
**Decision: we do not rotate IPs or otherwise get past a challenge.** Instead: (1) per-host request counters; `analytics/history.json` now has `requests[day][agency]`
and `block_log[agency]` (requests that run and over 7 days at the time of each block) so thresholds can be learned; (2) `AgencyConfig.delay_seconds`,
`scrape_every_days`, `max_details_per_run` (default 150 new pages per agency per run: a big new agency is onboarded over days, not in one burst); Stirling Ackroyd:
5 s between requests, every 2 days, 60 pages per run; (3) a blocked agency's homes stay in Browse for 7 days (`BLOCK_GRACE_DAYS`) with "Last checked N days ago"
on the card instead of vanishing after 3; (4) the agency can be asked to allowlist us once the domain email exists.

## Future features (parked ideas, not scheduled)
Add to this list; move an item into its own dated section when work starts.

- **"Room to negotiate" signal (parked 2026-11-01, waiting for data).** Estimate whether a home can be negotiated down from how long it has been on the market,
  whether its rent has already dropped, and other signals, by comparing homes whose price dropped with comparable ones whose price did not.
  Why parked: we only have ~3.5 weeks of history (from 2026-10-08). Only 989 of 5,572 homes were first seen after we started watching their agency
  (`first_seen_exact`), so everyone else's age is a lower bound (median exact age 11 days); most homes haven't had time to drop; we never see the price a
  home actually let for (closest: the last advertised price before it left); and some "drops" are artefacts (weekly/monthly price mix-ups, agencies
  correcting a price in the first few days). Revisit with ~2-3 months of history.
  Plan when revisited: (1) clean the price history of artefacts; (2) descriptive stats: chance of a cut by age band, by price vs area median, by agency,
  after a previous cut, and time-to-let with vs without a cut, re-run weekly; (3) a plain Low/Medium/High signal with reasons ("5 weeks on the market,
  already cut once, 12% above similar 2-beds nearby"), no invented pound figure, shown only once the data supports it; (4) later, a model for the chance of a
  cut in the next two weeks.
- **Price-rise badge** next to the price-drop one (needs the weekly/monthly price clean-up first, or a wrong "up" badge looks bad).
- **Area pages built from our own aggregates** (median rent by area and size, new and dropped counts) for SEO: no agency photos or listings copied.
- **Click-through measurement:** total clicks per day and which result position was clicked (top 3, 4-10, 11+, by sort), to check the ranking puts good homes first.
- **Permission/feed requests to blocked agencies** (Homeflow four, Chase Apartments, Stirling Ackroyd, others) once `hello@houseswipe.uk` is in use.

## Notes 2026-12-04 (buy-side data collection)
- Sales collector added (`scraper.refresh --market sales`, `.github/workflows/refresh-sales.yml`, docs/sales.md): 70 agencies plus Stirling via the Ireland worker (own 48h cooldown, staggered 24h from lettings). Collection only, nothing on the site reads it.
- Foxtons for-sale pages added on the owner's explicit say-so ("Yes to all", 2026-12-04): the 2026-10-09 accepted risk (website terms restrict reuse) is extended to the sales search pages, with every existing safeguard kept (kill switch, robots check per URL, central London only, 3 s delay, no detail pages), read every second day.
- Homeflow agencies remain uncollectable (Cloudflare challenge, not bypassed by policy) for sales as for lettings.
