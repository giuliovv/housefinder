"""Parser for agency sites built on the PropertyHive WordPress plugin.

Server-rendered — plain requests + BeautifulSoup, no browser needed. This is
the cheap platform to scrape at scale; contrast with homeflow.py.

PropertyHive is a *plugin*, not a hosted platform like Homeflow — the theme
each agency runs restyles its output, and themes can diverge far enough that
one selector set doesn't cover both. Confirmed directly: properly.space's
theme wraps each listing in `.listing-a` with `.bedroom`/`.bathroom`
classes; Parkgate (parkgate.co.uk, a different real agency on the same
plugin, found via PropertyHive's own site showcase) wraps listings in
`li.property` with `.room-bedrooms .room-count` instead — different enough
that reusing the first theme's selectors on the second silently returns
nothing, not an error. So `PropertyHiveTheme` parameterises the selectors
rather than assuming "one PropertyHive parser" covers every agency on the
plugin; add a new preset here if a third theme shows up, don't guess that
an existing one will match.

Both presets verified against real, live sites — see
tests/fixtures/propertyhive_*.html (healthypixels) and
tests/fixtures/parkgate_*.html (veco).
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from . import http
from .base import PlatformScraper
from .attributes import extract_attributes
from .models import ListingDetail, ListingSummary
from .price import parse_price_pcm


def _text(node: Tag | None) -> str | None:
    return node.get_text(strip=True) if node else None


def _int(node: Tag | None) -> int | None:
    """First integer in the node's text — "4" and "5 Bedrooms" both work."""
    match = re.search(r"\d+", _text(node) or "")
    return int(match.group()) if match else None


_NUMBER_WORDS = {w: i for i, w in enumerate(
    ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"])}


def _count_before(text: str, noun_pattern: str) -> int | None:
    """"a 4 bedroom house" / "four-bedroom" / "2 double bedrooms" -> the number."""
    words = "|".join(_NUMBER_WORDS)
    m = re.search(rf"\b(\d{{1,2}}|{words})[\s-]*(?:double\s+)?{noun_pattern}\b", text, re.IGNORECASE)
    if not m:
        return None
    token = m.group(1).lower()
    return int(token) if token.isdigit() else _NUMBER_WORDS[token]


@dataclass(frozen=True)
class PropertyHiveTheme:
    name: str
    card_selector: str
    card_link_selector: str        # relative to a card
    card_address_selector: str     # relative to a card
    card_price_selector: str       # relative to a card
    card_thumb_selector: str       # relative to a card
    card_bedrooms_selector: str    # relative to a card
    card_bathrooms_selector: str   # relative to a card
    card_receptions_selector: str  # relative to a card
    card_status_selector: str      # relative to a card
    description_selector: str      # on the detail page
    features_item_selector: str    # on the detail page
    gallery_container_selector: str  # on the detail page — direct children (or their <a>/<img>) are photos
    # If set, photos are the lightbox links (<a href=...>) of elements matching
    # this selector inside the gallery container, rather than the
    # wp-content-hosted direct children above — for themes whose photos live on
    # an external CDN (e.g. assets.reapit.net) instead of under wp-content.
    gallery_item_selector: str | None = None


# properly.space's theme
HEALTHYPIXELS_THEME = PropertyHiveTheme(
    name="healthypixels",
    card_selector=".listing-a",
    card_link_selector="a[href]",
    card_address_selector=".address",
    card_price_selector=".price",
    card_thumb_selector=".thumbnail img",
    card_bedrooms_selector=".bedroom",
    card_bathrooms_selector=".bathroom",
    card_receptions_selector=".reception",
    card_status_selector=".status-badge",
    description_selector=".property-description",
    features_item_selector=".property-features li",
    gallery_container_selector=".property-gallery > div",
)

# Property Hive's own stock templates (shared by many agencies that haven't
# restyled the plugin): cards are `li.type-property` with a `.details h3 a`
# title, `.price`, and a `.rooms .room-bedrooms` block; detail pages use the
# plugin's flexslider gallery (`#slider .slides`) and `.summary-contents` /
# `.description` / `.features`. Verified against sturgeslondon.co.uk,
# thomasjamesestateagents.co.uk, wilkinsonbyrne.com, victormichael.com.
STOCK_THEME = PropertyHiveTheme(
    name="stock",
    card_selector="li.type-property",
    card_link_selector="h3 a[href], h2 a[href]",
    card_address_selector="h3 a, h2 a",
    card_price_selector=".price",
    card_thumb_selector=".thumbnail img",
    card_bedrooms_selector=".room-bedrooms",
    card_bathrooms_selector=".room-bathrooms",
    card_receptions_selector=".room-receptions",
    card_status_selector=".availability, .flag",
    description_selector=".description, .tab-content.overview, .summary-contents",
    features_item_selector=".features li",
    gallery_container_selector="#slider .slides",
    gallery_item_selector=":scope > li",
)

# stirlingackroyd.com's theme — photos come from Reapit's CDN, not wp-content
# (hence gallery_item_selector). Beds/baths/receptions are three unlabelled
# <li>s in a fixed order inside .property-residential-details.
STIRLINGACKROYD_THEME = PropertyHiveTheme(
    name="stirlingackroyd",
    card_selector="li.type-property",
    card_link_selector="h6 a[href]",
    card_address_selector="h6 a",
    card_price_selector=".price",
    card_thumb_selector=".thumbnail img",
    card_bedrooms_selector=".property-residential-details li:nth-of-type(1)",
    card_bathrooms_selector=".property-residential-details li:nth-of-type(2)",
    card_receptions_selector=".property-residential-details li:nth-of-type(3)",
    card_status_selector=".flag",
    description_selector=".summary-contents",
    features_item_selector=".property-features li",
    gallery_container_selector=".flexslider .slides",
    gallery_item_selector=":scope > li",
)

# parkgate.co.uk's theme ("veco" — per the image filename prefix, e.g.
# veco-1ff000f4-....jpg — likely a WordPress real-estate theme brand)
VECO_THEME = PropertyHiveTheme(
    name="veco",
    # NOT just "li.property" — the theme's own offcanvas nav menu has
    # <li class="property offcanvas--item menu-item ...">, a literal nav
    # link labeled "Property" that happens to share the class name. Scoping
    # to the real listings wrapper (<ul class="properties clear">) is what
    # actually excludes it — caught by the offline test finding 14 cards
    # instead of the fixture's real count of 12.
    card_selector="ul.properties li.property",
    card_link_selector="h3 a[href]",
    card_address_selector="h3 a",
    card_price_selector=".price",
    card_thumb_selector=".thumbnail img",
    card_bedrooms_selector=".room-bedrooms .room-count",
    card_bathrooms_selector=".room-bathrooms .room-count",
    card_receptions_selector=".room-receptions .room-count",
    card_status_selector=".property-card__flag",
    description_selector=".single-prop__description__inner",
    features_item_selector=".single-prop__features li",
    gallery_container_selector=".single-prop__slider",
)


# andrewreeves.co.uk after its late-2026 redesign (Bricks builder): one results page with every listing as
# `article.arm-card`, no pagination, fixed class names (`arm-*`); detail pages use `ar-sp-*` blocks and a Bricks gallery whose
# `<li>` items hold the full-size lightbox links. Verified 2026-12-11; the old `li.type-property` markup is gone.
ANDREWREEVES_THEME = PropertyHiveTheme(
    name="andrewreeves",
    card_selector="article.arm-card",
    card_link_selector=".arm-title a[href]",
    card_address_selector=".arm-title a",
    card_price_selector=".arm-price",
    card_thumb_selector="img.arm-image",
    card_bedrooms_selector=".arm-beds",
    card_bathrooms_selector=".arm-baths",
    card_receptions_selector=".arm-receptions",
    card_status_selector=".arm-status",
    description_selector=".bricks-builder-property-full-description .description-contents",
    features_item_selector=".ar-sp-features li",
    gallery_container_selector=".ar-sp-gallery",
    gallery_item_selector=":scope > li",
)


class PropertyHiveScraper(PlatformScraper):
    platform = "propertyhive"

    def __init__(self, theme: PropertyHiveTheme = HEALTHYPIXELS_THEME, user_agent: str | None = None) -> None:
        self.theme = theme
        self.user_agent = user_agent

    def search(self, agency: str, search_url: str, max_pages: int = 5) -> Iterator[ListingSummary]:
        url: str | None = search_url
        pages_fetched = 0
        while url and pages_fetched < max_pages:
            html = http.get_first_page(url, user_agent=self.user_agent) if pages_fetched == 0 else http.get(url, user_agent=self.user_agent)
            soup = BeautifulSoup(html, "html.parser")
            cards = soup.select(self.theme.card_selector)
            if self.theme.name == "stirlingackroyd" and not cards and soup.select_one(".propertyhive-views .map-view.active"):
                raise RuntimeError("Stirling Ackroyd returned map view without listing cards")
            for card in cards:
                summary = self._parse_card(agency, card)
                if summary is not None:
                    yield summary
            pages_fetched += 1
            # Same WordPress pagination convention across both known themes —
            # if a third theme breaks this, it becomes a per-theme field too.
            next_link = soup.select_one("a.next.page-numbers")
            url = urljoin(url, next_link["href"]) if next_link else None

    def _parse_card(self, agency: str, card: Tag) -> ListingSummary | None:
        t = self.theme
        link = card.select_one(t.card_link_selector)
        if link is None:
            return None
        detail_url = link["href"]
        source_id = detail_url.rstrip("/").rsplit("/", 1)[-1]

        price_text = _text(card.select_one(t.card_price_selector)) or ""
        thumb = card.select_one(t.card_thumb_selector)

        return ListingSummary(
            source_id=source_id,
            agency=agency,
            platform=self.platform,
            url=detail_url,
            address=_text(card.select_one(t.card_address_selector)) or "",
            price_text=price_text,
            price_pcm=parse_price_pcm(price_text),
            bedrooms=_int(card.select_one(t.card_bedrooms_selector)),
            bathrooms=_int(card.select_one(t.card_bathrooms_selector)),
            receptions=_int(card.select_one(t.card_receptions_selector)),
            thumbnail_url=thumb["src"] if thumb and thumb.has_attr("src") else None,
            status=_text(card.select_one(t.card_status_selector)),
        )

    def detail(self, agency: str, summary: ListingSummary) -> ListingDetail:
        t = self.theme
        html = http.get(summary.url, user_agent=self.user_agent)
        soup = BeautifulSoup(html, "html.parser")

        description_el = soup.select_one(t.description_selector)
        # Both themes put a "Key features"/"Full details"-style <h2> heading
        # inside the same container as the actual text — pull paragraph text
        # only so that heading doesn't pollute the CLIP text embedding later.
        if description_el is not None:
            paragraphs = description_el.select("p")
            description = " ".join(_text(p) or "" for p in paragraphs).strip() or _text(description_el) or ""
        else:
            description = ""

        key_features = [_text(li) for li in soup.select(t.features_item_selector)]

        photo_urls: list[str] = []
        gallery = soup.select_one(t.gallery_container_selector)
        if gallery is not None:
            # Prefer each thumbnail's full-resolution lightbox link over the
            # <img src> itself, same reasoning as the healthypixels theme;
            # fall back to <img src> directly if there's no wrapping <a>.
            if t.gallery_item_selector:
                for item in gallery.select(t.gallery_item_selector):
                    link = item.select_one("a[href]")
                    if link is not None and link["href"] not in photo_urls:
                        photo_urls.append(link["href"])
            children = [] if t.gallery_item_selector else (gallery.select(":scope > div") or [gallery])
            for child in children:
                link = child.select_one("a[href]")
                img = child.select_one("img[src]")
                if link is not None and "wp-content" in link.get("href", ""):
                    photo_urls.append(link["href"])
                elif img is not None and "wp-content" in img.get("src", ""):
                    photo_urls.append(img["src"])

        # Some themes don't show bed/bath counts on the search cards at all;
        # fall back to what the description says ("a 4 bedroom townhouse").
        # Best-effort and deliberately only fills a missing value.
        if summary.bedrooms is None or summary.bathrooms is None:
            summary = replace(
                summary,
                bedrooms=summary.bedrooms if summary.bedrooms is not None else _count_before(description, "bed(?:room)?s?"),
                bathrooms=summary.bathrooms if summary.bathrooms is not None else _count_before(description, "bath(?:room)?s?"),
            )

        key_features = [f for f in key_features if f]
        return ListingDetail(
            summary=summary,
            description=description,
            key_features=key_features,
            photo_urls=photo_urls,
            attributes=extract_attributes(soup, description=description, features=key_features, address=summary.address),
        )
