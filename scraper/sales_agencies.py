"""Sales (for-sale) search pages of the agencies we already scrape for lettings.

This feeds a separate collector (`python -m scraper.refresh --market sales`, workflow refresh-sales.yml) that keeps its own
listings and history files and never touches the lettings data or the site. For now it only collects.

Each URL was checked on 2026-12-04 with scripts/discover_sales_urls.py: the platform's own parser finds listing cards
on it. Left out for now:
  * homeflow agencies: behind a Cloudflare challenge since 2026-10-07 (not bypassed, by policy: same as their lettings),
  * Stirling Ackroyd (only the Ireland worker may request it, see infra/stirling-worker/README.md; its sales URL is WORKER_ONLY_SALES_URLS),
  * mayandco (its sales page showed no listings).
In sales mode every parser still writes the asking price into `price_pcm` (see scraper/price.py MARKET).
"""
from __future__ import annotations

import dataclasses

from .agencies import AGENCIES, AgencyConfig

SALES_SEARCH_URLS: dict[str, str] = {
    "albanyresidential": "https://www.albanyresidential.com/properties.aspx?mode=0&menuID=4",
    "amberandco": "https://www.amberandco.co.uk/properties.aspx?mode=0&menuID=49",
    "ashdownmarks": "https://www.ashdownmarks.co.uk/properties.aspx?mode=0&menuID=3",
    "austinchambers": "https://www.austinchambers.co.uk/properties.aspx?mode=0&menuID=30",
    "bryants": "https://www.bryantsestateagents.co.uk/properties.aspx?mode=0&menuID=2",
    "homefullstop": "https://www.homefullstop.com/properties.aspx?mode=0&menuID=49",
    "johnwilcox": "https://www.johnwilcox.co.uk/properties.aspx?mode=0&menuID=39",
    "kingsaccommodation": "https://www.kingsaccommodation.co.uk/properties.aspx?mode=0&menuID=3",
    "ajrproperty": "https://ajrproperty.com/properties/for-sale",
    "allanhoward": "https://www.allanhoward.co.uk/results?querytype=7&market=1&displayperpage=12",
    "amandaroberts": "https://www.amandaroberts.co.uk/properties-for-sale",
    "andrewreeves": "https://andrewreeves.co.uk/property-search/?ar_department=residential-sales",
    "battersea9elms": "https://www.battersea9elms.co.uk/property-sales/properties-for-sale-in-london",
    "benhamandreeves": "https://www.benhams.com/properties-for-sale/",
    "bgibson": "https://www.bgibson.co.uk/results?querytype=7&market=1&displayperpage=12",
    "brianthomasestates": "https://www.brianthomasestates.com/properties-for-sale",
    "charleseden": "https://charleseden.co.uk/properties/for-sale",
    "circaproperty": "https://www.circaproperty.co.uk/properties-for-sale",
    "collinssarwar": "https://www.collins-sarwar.com/properties/for-sale",
    "comptonreeback": "https://comptonreeback.co.uk/properties/for-sale",
    "coultons": "https://www.coultons.co.uk/results?querytype=7&market=1&displayperpage=12",
    "danielsestateagents": "https://danielsestateagents.co.uk/properties/for-sale",
    "davidharris": "https://www.davidharris.co.uk/properties-for-sale",
    "dexters": "https://www.dexters.co.uk/property-sales/properties-for-sale-in-london",
    "edmund": "https://edmund.co.uk/properties/for-sale",
    "ejpr": "https://ejpr.co.uk/properties/for-sale",
    "foxtons": "https://www.foxtons.co.uk/properties-for-sale",
    "elegantpropertygroup": "https://www.elegantpropertygroup.co.uk/properties-for-sale",
    "eliteandco": "https://www.eliteandco.co.uk/properties-for-sale",
    "frostproperty": "https://www.frostproperty.co.uk/sales/properties-for-sale",
    "garethjames": "https://www.garethjames.com/results?querytype=7&market=1&displayperpage=12",
    "glenhall": "https://glenhall.co.uk/properties/for-sale",
    "goviewlondon": "https://goviewlondon.co.uk/properties/for-sale",
    "greaterlondonproperties": "https://www.greaterlondonproperties.co.uk/for-sale/",
    "hjc": "https://www.hjc.co.uk/properties-for-sale",
    "homeviewestates": "https://www.homeviewestates.com/properties/for-sale",
    "hotblackdesiato": "https://hotblackdesiato.co.uk/properties/for-sale",
    "houghtonestates": "https://www.houghtonestates.com/properties-for-sale",
    "hudsons": "https://www.hudsonsproperty.com/property-sales/",
    "jamesanderson": "https://jamesanderson.co.uk/properties/for-sale",
    "jonathanarron": "https://www.jonathanarron.com/property-sales/properties-for-sale-in-london",
    "kentonhomes": "https://www.kentonhomes.co.uk/results?querytype=7&market=1&displayperpage=12",
    "latymers": "https://www.latymers.co.uk/results?querytype=7&market=1&displayperpage=12",
    "londonestates": "https://www.london-estates.net/results?querytype=7&market=1&displayperpage=12",
    "londonwide": "https://www.londonwideestates.com/results?querytype=7&market=1&displayperpage=12",
    "lyons": "https://www.lyonslondon.co.uk/results?querytype=7&market=1&displayperpage=12",
    "messilaresidential": "https://www.messilaresidential.com/properties-for-sale",
    "mileestates": "https://www.mileestates.co.uk/properties-for-sale",
    "nathankrealestate": "https://nathankrealestate.com/properties/for-sale",
    "njestates": "https://njestates.co.uk/properties/?department=residential-sales",
    "oakhill": "https://oakhill.london/properties/?department=residential-sales",
    "oaktreewestlondon": "https://oaktreewestlondon.co.uk/find-a-property/?department=residential-sales",
    "obprivate": "https://www.obprivate.co.uk/property/property-for-sale/",
    "parkesestates": "https://parkesestates.com/properties/for-sale",
    "parkgate": "https://www.parkgate.co.uk/properties-for-sale/",
    "parkheath": "https://www.parkheath.com/sales/properties-for-sale",
    "plazaestates": "https://plazaestates.co.uk/property-for-sale/",
    "pollardmachin": "https://www.pollardmachin.co.uk/results?querytype=7&market=1&displayperpage=12",
    "properly": "https://properties.properly.space/property-search/?department=residential-sales",
    "rlmorris": "https://www.rlmorrisproperty.co.uk/?post_type=property&department=residential-sales",
    "robinsonjackson": "https://www.robinson-jackson.com/sales/properties-for-sale-in-london-and-kent",
    "salesandlettingsltd": "https://www.salesandlettingsltd.com/properties-for-sale",
    "spencermunson": "https://www.spencermunson.co.uk/propertysearch/?department=residential-sales",
    "squires": "https://squiresestates.co.uk/properties/for-sale",
    "sturges": "https://www.sturgeslondon.co.uk/?post_type=property&department=residential-sales",
    "thomasjames": "https://thomasjamesestateagents.co.uk/?post_type=property&department=residential-sales",
    "whiteestates": "https://www.white-estates.co.uk/properties-for-sale",
    "wilkinsonbyrne": "https://www.wilkinsonbyrne.com/?post_type=property&department=residential-sales",
    "wjmeade": "https://wjmeade.co.uk/properties-for-sale",
    "woodward": "https://woodward.co.uk/properties/for-sale",
}


# Requested only by the Ireland worker (ops/stirling_worker.py, event {"market": "sales"}), never by the nightly GitHub run.
WORKER_ONLY_SALES_URLS: dict[str, str] = {
    "stirlingackroyd": "https://www.stirlingackroyd.com/property-search/?department=residential-sales&view=grid",
}


def worker_sales_config(key: str) -> AgencyConfig:
    return dataclasses.replace(AGENCIES[key], search_url=WORKER_ONLY_SALES_URLS[key])


# per-agency settings that differ for sales: Foxtons' sales search lists many more homes, so it is read every second day
SALES_OVERRIDES: dict[str, dict] = {"foxtons": {"scrape_every_days": 2}}


def sales_agencies() -> dict[str, AgencyConfig]:
    """The lettings configs with their search URL swapped for the sales one (same platform, theme, politeness settings)."""
    return {key: dataclasses.replace(AGENCIES[key], search_url=url, **SALES_OVERRIDES.get(key, {})) for key, url in SALES_SEARCH_URLS.items()}
