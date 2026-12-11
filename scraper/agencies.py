"""Registry of known agencies: which platform they run on and their lettings
search URL. Adding a new agency running on an already-supported platform is
just one entry here — no new parser code.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgencyConfig:
    key: str
    name: str
    platform: str  # "homeflow" | "propertyhive"
    search_url: str
    # Only meaningful for platform="propertyhive" — PropertyHive is a
    # WordPress *plugin*, and different agencies' themes restyle its output
    # differently enough that one selector set doesn't cover all of them
    # (see scraper/propertyhive.py). Matches a key in
    # scraper/cli.py's PROPERTYHIVE_THEMES. Defaults to "healthypixels".
    propertyhive_theme: str = "healthypixels"
    # Only meaningful for platform="homeflow" — Homeflow is fully hosted but
    # still offers bespoke themes to bigger clients, structurally different
    # enough (not just class names) that they need separate parsing code
    # paths (see scraper/homeflow.py). "standard" | "panel".
    homeflow_theme: str = "standard"
    # Override the default identifying User-Agent (scraper/http.py) — only for
    # a site whose server rejects it. Still truthful about what we are; never
    # a browser impersonation. Currently only used by propertyhive agencies.
    user_agent: str | None = None
    # Drop listings whose address isn't recognisably in London (see
    # scraper/export.py:is_london) — for agencies whose search covers outside
    # London too (e.g. Surrey/Berkshire branches).
    london_only: bool = False
    # Only meaningful for platform="themed": the key of a selector config in scraper/themes.py.
    theme: str | None = None
    # Politeness knobs for sites that push back: seconds between requests to this host (default scraper/http.py MIN_DELAY_SECONDS),
    # scrape only every N days (the daily history keeps the listings alive in between), and how many *new* listings' pages
    # may be fetched in one run (default export.DEFAULT_MAX_DETAILS_PER_RUN; the rest follow on later runs).
    delay_seconds: float | None = None
    scrape_every_days: int = 1
    max_details_per_run: int | None = None


AGENCIES: dict[str, AgencyConfig] = {
    "innercityestates": AgencyConfig(
        key="innercityestates",
        name="Inner City Estates",
        platform="homeflow",
        search_url="https://www.innercityestates.com/properties/lettings",
        homeflow_theme="standard",
    ),
    "johndwood": AgencyConfig(
        key="johndwood",
        name="John D Wood & Co.",
        platform="homeflow",
        search_url="https://www.johndwood.co.uk/properties-to-rent/london/london",
        homeflow_theme="panel",
    ),
    "properly": AgencyConfig(
        key="properly",
        name="Properly",
        platform="propertyhive",
        search_url=(
            "https://properties.properly.space/property-search/"
            "?department=residential-lettings&instruction_type=letting"
        ),
        propertyhive_theme="healthypixels",
    ),
    "parkgate": AgencyConfig(
        key="parkgate",
        name="Parkgate",
        platform="propertyhive",
        search_url="https://www.parkgate.co.uk/properties-for-rent/",
        propertyhive_theme="veco",
    ),
    # Added specifically to counter johndwood's ultra-prime price skew in
    # central/west London (£14k-65k pcm) — tatesestates covers W14 (West
    # Kensington) at normal-market prices (~£2,000-2,700 pcm seen live),
    # same "standard" theme as innercityestates, no new parser code needed.
    "tatesestates": AgencyConfig(
        key="tatesestates",
        name="Tates Estate Agents",
        platform="homeflow",
        search_url="https://www.tatesestates.co.uk/london/lettings/tag-flat/",
        homeflow_theme="standard",
    ),
    # Same "panel" theme as johndwood (verified live, not assumed) — covers
    # SW6/SW19/SW2/SW9 at a wide price spread (£4.2k-14k pcm seen live),
    # still cheaper than johndwood's range but not as affordable as
    # tatesestates.
    "aspire": AgencyConfig(
        key="aspire",
        name="Aspire",
        platform="homeflow",
        search_url="https://www.aspire.co.uk/properties/lettings",
        homeflow_theme="panel",
    ),
    # Property Hive plugin on a bespoke theme ("stirlingackroyd" preset);
    # photos come from Reapit's CDN. Central/north London. robots.txt only
    # disallows a list of named generic crawlers (not us), but the server 403s
    # scraper-looking User-Agents, so this agency uses a plain truthful UA. On
    # 2026-10-08, after ~600 requests in a day (repeated full test scrapes), it
    # began answering with a SiteGround captcha. It is kept in the list because
    # steady-state runs only read the ~45 search pages (details are fetched for
    # new listings only) — and if it challenges us again, http.Blocked + the
    # 3-day back-off in refresh.py stop us trying. We never get past a challenge.
    "stirlingackroyd": AgencyConfig(
        key="stirlingackroyd",
        name="Stirling Ackroyd",
        platform="propertyhive",
        search_url="https://www.stirlingackroyd.com/property-search/?department=residential-lettings&view=grid",
        propertyhive_theme="stirlingackroyd",
        user_agent="house-finder/0.1 (personal rental search; not for resale)",
        london_only=True,
        delay_seconds=5.0,        # slower than the default 1.5 s: this site pushes back (SiteGround captcha)
        scrape_every_days=2,      # its stock moves slowly; homes stay live between scrapes
        max_details_per_run=60,
    ),
    # --- Property Hive agencies on the plugin's stock templates (found via
    # scraper/discover.py, each live-checked: robots.txt allows us, our
    # User-Agent isn't refused, London lettings, photos + description parse).
    # Candidates that failed that check are listed in PLAN.md.
    "sturges": AgencyConfig(
        key="sturges", name="Sturges", platform="propertyhive",
        search_url="https://www.sturgeslondon.co.uk/?post_type=property&department=residential-lettings",
        propertyhive_theme="stock", london_only=True,
    ),
    "thomasjames": AgencyConfig(
        key="thomasjames", name="Thomas James", platform="propertyhive",
        search_url="https://thomasjamesestateagents.co.uk/?post_type=property&department=residential-lettings",
        propertyhive_theme="stock", london_only=True,
    ),
    "wilkinsonbyrne": AgencyConfig(
        key="wilkinsonbyrne", name="Wilkinson Byrne", platform="propertyhive",
        search_url="https://www.wilkinsonbyrne.com/?post_type=property&department=residential-lettings",
        propertyhive_theme="stock", london_only=True,
    ),
    "oakhill": AgencyConfig(
        key="oakhill", name="Oak Hill", platform="propertyhive",
        search_url="https://oakhill.london/properties/?department=residential-lettings",
        propertyhive_theme="stock", london_only=True,
    ),
    "oaktreewestlondon": AgencyConfig(
        key="oaktreewestlondon", name="Oaktree West London", platform="propertyhive",
        search_url="https://oaktreewestlondon.co.uk/find-a-property/?department=residential-lettings",
        propertyhive_theme="stock", london_only=True,
    ),
    "njestates": AgencyConfig(
        key="njestates", name="NJ Estates", platform="propertyhive",
        search_url="https://njestates.co.uk/properties/?department=residential-lettings",
        propertyhive_theme="stock", london_only=True,
    ),
    "andrewreeves": AgencyConfig(
        key="andrewreeves", name="Andrew Reeves", platform="propertyhive",
        search_url="https://andrewreeves.co.uk/property-search/?ar_department=residential-lettings",
        propertyhive_theme="andrewreeves", london_only=True,
    ),
    "spencermunson": AgencyConfig(
        key="spencermunson", name="Spencer Munson", platform="propertyhive",
        search_url="https://www.spencermunson.co.uk/propertysearch/?department=residential-lettings",
        propertyhive_theme="stock", london_only=True,
    ),
    # --- Expert Agent platform agencies (found via scraper/discover.py, each
    # live-checked: robots.txt allows us, our User-Agent isn't refused, listings
    # + photos + description parse). london_only because several also cover
    # Surrey/Essex/Herts. Skipped: jamesneave.co.uk, grantallen.com (essentially
    # no London listings).
    "circaproperty": AgencyConfig(
        key="circaproperty", name="Circa Property", platform="expertagent",
        search_url="https://www.circaproperty.co.uk/properties-to-let", london_only=True,
    ),
    "wjmeade": AgencyConfig(
        key="wjmeade", name="W J Meade", platform="expertagent",
        search_url="https://wjmeade.co.uk/properties-to-let", london_only=True,
    ),
    "frostproperty": AgencyConfig(
        key="frostproperty", name="Frost Property", platform="expertagent",
        search_url="https://www.frostproperty.co.uk/lettings/properties-to-let", london_only=True,
    ),
    "salesandlettingsltd": AgencyConfig(
        key="salesandlettingsltd", name="Sales & Lettings Ltd", platform="expertagent",
        search_url="https://www.salesandlettingsltd.com/properties-to-let", london_only=True,
    ),
    "messilaresidential": AgencyConfig(
        key="messilaresidential", name="Messila Residential", platform="expertagent",
        search_url="https://www.messilaresidential.com/properties-to-let", london_only=True,
    ),
    "houghtonestates": AgencyConfig(
        key="houghtonestates", name="Houghton Estates", platform="expertagent",
        search_url="https://www.houghtonestates.com/properties-to-let", london_only=True,
    ),
    "whiteestates": AgencyConfig(
        key="whiteestates", name="White Estates", platform="expertagent",
        search_url="https://www.white-estates.co.uk/properties-to-let", london_only=True,
    ),
    "davidharris": AgencyConfig(
        key="davidharris", name="David Harris", platform="expertagent",
        search_url="https://www.davidharris.co.uk/properties-to-let", london_only=True,
    ),
    "elegantpropertygroup": AgencyConfig(
        key="elegantpropertygroup", name="Elegant Property Group", platform="expertagent",
        search_url="https://www.elegantpropertygroup.co.uk/properties-to-let", london_only=True,
    ),
    "parkheath": AgencyConfig(
        key="parkheath", name="Park Heath", platform="expertagent",
        search_url="https://www.parkheath.com/lettings/properties-to-let", london_only=True,
    ),
    "mileestates": AgencyConfig(
        key="mileestates", name="Mile Estates", platform="expertagent",
        search_url="https://www.mileestates.co.uk/properties-to-let", london_only=True,
    ),
    # Pollard Machin moved to the EstatesIT platform in late October 2026 (the Expert Agent parser found 0 homes).
    "pollardmachin": AgencyConfig(
        key="pollardmachin", name="Pollard Machin", platform="estatesit",
        search_url="https://www.pollardmachin.co.uk/results?querytype=8&market=1&displayperpage=12", london_only=True,
    ),
    "eliteandco": AgencyConfig(
        key="eliteandco", name="Elite & Co", platform="expertagent",
        search_url="https://www.eliteandco.co.uk/properties-to-let", london_only=True,
    ),
    "brianthomasestates": AgencyConfig(
        key="brianthomasestates", name="Brian Thomas Estates", platform="expertagent",
        search_url="https://www.brianthomasestates.com/properties-to-let", london_only=True,
    ),
    "hjc": AgencyConfig(
        key="hjc", name="HJC", platform="expertagent",
        search_url="https://www.hjc.co.uk/properties-to-let", london_only=True,
    ),
    "amandaroberts": AgencyConfig(
        key="amandaroberts", name="Amanda Roberts", platform="expertagent",
        search_url="https://www.amandaroberts.co.uk/properties-to-let", london_only=True,
    ),
    "mayandco": AgencyConfig(
        key="mayandco", name="May & Co", platform="expertagent",
        search_url="https://www.mayandco.co.uk/properties-to-let", london_only=True,
    ),
    # --- Estate-Track (Next.js template) agencies; see scraper/estatetrack.py.
    "squires": AgencyConfig(
        key="squires", name="Squires", platform="estatetrack",
        search_url="https://squiresestates.co.uk/properties/to-rent", london_only=True,
    ),
    "woodward": AgencyConfig(
        key="woodward", name="Woodward", platform="estatetrack",
        search_url="https://woodward.co.uk/properties/to-rent", london_only=True,
    ),
    "charleseden": AgencyConfig(
        key="charleseden", name="Charles Eden", platform="estatetrack",
        search_url="https://charleseden.co.uk/properties/to-rent", london_only=True,
    ),
    "nathankrealestate": AgencyConfig(
        key="nathankrealestate", name="Nathan K Real Estate", platform="estatetrack",
        search_url="https://nathankrealestate.com/properties/to-rent", london_only=True,
    ),
    "hotblackdesiato": AgencyConfig(
        key="hotblackdesiato", name="Hot Black Desiato", platform="estatetrack",
        search_url="https://hotblackdesiato.co.uk/properties/to-rent", london_only=True,
    ),
    "ejpr": AgencyConfig(
        key="ejpr", name="EJPR", platform="estatetrack",
        search_url="https://ejpr.co.uk/properties/to-rent", london_only=True,
    ),
    "comptonreeback": AgencyConfig(
        key="comptonreeback", name="Compton Reeback", platform="estatetrack",
        search_url="https://comptonreeback.co.uk/properties/to-rent", london_only=True,
    ),
    "parkesestates": AgencyConfig(
        key="parkesestates", name="Parkes Estates", platform="estatetrack",
        search_url="https://parkesestates.com/properties/to-rent", london_only=True,
    ),
    "edmund": AgencyConfig(
        key="edmund", name="Edmund", platform="estatetrack",
        search_url="https://edmund.co.uk/properties/to-rent", london_only=True,
    ),
    "goviewlondon": AgencyConfig(
        key="goviewlondon", name="GoView London", platform="estatetrack",
        search_url="https://goviewlondon.co.uk/properties/to-rent", london_only=True,
    ),
    "glenhall": AgencyConfig(
        key="glenhall", name="Glen Hall", platform="estatetrack",
        search_url="https://glenhall.co.uk/properties/to-rent", london_only=True,
    ),
    "danielsestateagents": AgencyConfig(
        key="danielsestateagents", name="Daniels Estate Agents", platform="estatetrack",
        search_url="https://danielsestateagents.co.uk/properties/to-rent", london_only=True,
    ),
    "collinssarwar": AgencyConfig(
        key="collinssarwar", name="Collins Sarwar", platform="estatetrack",
        search_url="https://www.collins-sarwar.com/properties/to-rent", london_only=True,
    ),
    "homeviewestates": AgencyConfig(
        key="homeviewestates", name="Homeview Estates", platform="estatetrack",
        search_url="https://www.homeviewestates.com/properties/to-rent", london_only=True,
    ),
    "ajrproperty": AgencyConfig(
        key="ajrproperty", name="AJR Property", platform="estatetrack",
        search_url="https://ajrproperty.com/properties/to-rent", london_only=True,
    ),
    "jamesanderson": AgencyConfig(
        key="jamesanderson", name="James Anderson", platform="estatetrack",
        search_url="https://jamesanderson.co.uk/properties/to-rent", london_only=True,
    ),
    # --- Starberry CMS agencies; see scraper/starberry.py.
    "dexters": AgencyConfig(
        key="dexters", name="Dexters", platform="starberry",
        search_url="https://www.dexters.co.uk/property-lettings/properties-to-rent-in-london", london_only=True,
    ),
    "jonathanarron": AgencyConfig(
        key="jonathanarron", name="Jonathan Arron", platform="starberry",
        search_url="https://www.jonathanarron.com/property-lettings/properties-to-rent-in-london", london_only=True,
    ),
    "battersea9elms": AgencyConfig(
        key="battersea9elms", name="Battersea & Nine Elms", platform="starberry",
        search_url="https://www.battersea9elms.co.uk/property-lettings/properties-available-to-rent-in-london", london_only=True,
    ),
    # --- Acquaint CRM website template (ASP.NET); see scraper/acquaint.py. Central:
    # Knightsbridge / Chelsea / Cadogan area; rents mostly weekly.
    "ashdownmarks": AgencyConfig(
        key="ashdownmarks", name="Ashdown Marks", platform="acquaint",
        search_url="https://www.ashdownmarks.co.uk/properties.aspx?mode=1&menuID=4", london_only=True,
    ),
    "homefullstop": AgencyConfig(
        key="homefullstop", name="Home Fullstop", platform="acquaint",
        search_url="https://www.homefullstop.com/properties.aspx?mode=1&menuID=50", london_only=True,
    ),
    "johnwilcox": AgencyConfig(
        key="johnwilcox", name="John Wilcox", platform="acquaint",
        search_url="https://www.johnwilcox.co.uk/properties.aspx?mode=1&menuID=40", london_only=True,
    ),
    "amberandco": AgencyConfig(
        key="amberandco", name="Amber & Co", platform="acquaint",
        search_url="https://www.amberandco.co.uk/properties.aspx?mode=1&menuID=50", london_only=True,
    ),
    "bryants": AgencyConfig(
        key="bryants", name="Bryants", platform="acquaint",
        search_url="https://www.bryantsestateagents.co.uk/properties.aspx?mode=1&menuID=3", london_only=True,
    ),
    "austinchambers": AgencyConfig(
        key="austinchambers", name="Austin Chambers", platform="acquaint",
        search_url="https://www.austinchambers.co.uk/properties.aspx?mode=1&menuID=31", london_only=True,
    ),
    "kingsaccommodation": AgencyConfig(
        key="kingsaccommodation", name="Kings Accommodation", platform="acquaint",
        search_url="https://www.kingsaccommodation.co.uk/properties.aspx?mode=1&menuID=4", london_only=True,
    ),
    "albanyresidential": AgencyConfig(
        key="albanyresidential", name="Albany Residential", platform="acquaint",
        search_url="https://www.albanyresidential.com/properties.aspx?mode=1&menuID=5", london_only=True,
    ),
    # --- EstatesIT website platform; see scraper/estatesit.py.
    "lyons": AgencyConfig(
        key="lyons", name="Lyons", platform="estatesit",
        search_url="https://www.lyonslondon.co.uk/results?querytype=8&market=1&displayperpage=12", london_only=True,
    ),
    "londonwide": AgencyConfig(
        key="londonwide", name="Londonwide Estates", platform="estatesit",
        search_url="https://www.londonwideestates.com/results?querytype=8&market=1&displayperpage=12", london_only=True,
    ),
    "londonestates": AgencyConfig(
        key="londonestates", name="London Estates", platform="estatesit",
        search_url="https://www.london-estates.net/results?querytype=8&market=1&displayperpage=12", london_only=True,
    ),
    "latymers": AgencyConfig(
        key="latymers", name="Latymers", platform="estatesit",
        search_url="https://www.latymers.co.uk/results?querytype=8&market=1&displayperpage=12", london_only=True,
    ),
    "garethjames": AgencyConfig(
        key="garethjames", name="Gareth James", platform="estatesit",
        search_url="https://www.garethjames.com/results?querytype=8&market=1&displayperpage=12", london_only=True,
    ),
    "allanhoward": AgencyConfig(
        key="allanhoward", name="Allan Howard", platform="estatesit",
        search_url="https://www.allanhoward.co.uk/results?querytype=8&market=1&displayperpage=12", london_only=True,
    ),
    "bgibson": AgencyConfig(
        key="bgibson", name="B Gibson", platform="estatesit",
        search_url="https://www.bgibson.co.uk/results?querytype=8&market=1&displayperpage=12", london_only=True,
    ),
    "coultons": AgencyConfig(
        key="coultons", name="Coultons", platform="estatesit",
        search_url="https://www.coultons.co.uk/results?querytype=8&market=1&displayperpage=12", london_only=True,
    ),
    "kentonhomes": AgencyConfig(
        key="kentonhomes", name="Kenton Homes", platform="estatesit",
        search_url="https://www.kentonhomes.co.uk/results?querytype=8&market=1&displayperpage=12", london_only=True,
    ),
    # --- Starberry / Property Hive additions
    "robinsonjackson": AgencyConfig(
        key="robinsonjackson", name="Robinson Jackson", platform="starberry",
        search_url="https://www.robinson-jackson.com/lettings/properties-available-to-rent-in-london-and-kent", london_only=True,
    ),
    "rlmorris": AgencyConfig(
        key="rlmorris", name="R L Morris", platform="propertyhive", propertyhive_theme="stock",
        search_url="https://www.rlmorrisproperty.co.uk/?post_type=property&department=residential-lettings", london_only=True,
    ),
    # --- Foxtons, central London only, behind the kill switch (scraper/foxtons.py, ops/killswitch.py).
    "foxtons": AgencyConfig(
        key="foxtons", name="Foxtons", platform="foxtons",
        search_url="https://www.foxtons.co.uk/properties-to-rent", london_only=True,
    ),
    # --- Bespoke sites handled by selector config (scraper/themed.py, scraper/themes.py)
    "greaterlondonproperties": AgencyConfig(
        key="greaterlondonproperties", name="Greater London Properties", platform="themed", theme="glp",
        search_url="https://www.greaterlondonproperties.co.uk/to-rent/", london_only=True,
    ),
    "plazaestates": AgencyConfig(
        key="plazaestates", name="Plaza Estates", platform="themed", theme="plaza",
        search_url="https://plazaestates.co.uk/property-to-rent/", london_only=True,
    ),
    "obprivate": AgencyConfig(
        key="obprivate", name="OB Private", platform="themed", theme="obprivate",
        search_url="https://www.obprivate.co.uk/property/property-to-rent/", london_only=True,
    ),
    "benhamandreeves": AgencyConfig(
        key="benhamandreeves", name="Benham & Reeves", platform="themed", theme="benhams",
        search_url="https://www.benhams.com/properties-to-rent/", london_only=True,
    ),
    "hudsons": AgencyConfig(
        key="hudsons", name="Hudsons Property", platform="themed", theme="hudsons",
        search_url="https://www.hudsonsproperty.com/property-lettings/", london_only=True,
    ),
}
