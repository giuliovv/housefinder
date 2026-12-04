"""Parse free-text UK rental price strings into a monthly GBP figure.

Agencies mix pcm ("per calendar month") and pw ("per week") freely, and some
listings just say "POA" (price on application). This is inherently lossy —
treat price_pcm as a best-effort sort/filter key, not a guaranteed-accurate
figure.
"""
from __future__ import annotations

import re

_NUMBER_RE = re.compile(r"[\d,]+(?:\.\d+)?")
_WEEKS_PER_MONTH = 52 / 12  # standard convention for pw -> pcm conversion


_STATUS_PREFIX = re.compile(r"^\s*(?:to\s+let|to\s+rent|for\s+rent|long\s+let|short\s+let|available|let)\s*[:\-–]\s*", re.IGNORECASE)


def clean_price_text(text: str | None) -> str:
    """The price as a person should read it: agencies leak their own wording into the
    price cell ("To Let: £4,616 per week", "£1,750 pw (Tenant Info)"). Idempotent."""
    t = re.sub(r"\s+", " ", text or "").strip()
    t = re.sub(r"\s*\((?:tenant info|tenancy info)\)", "", t, flags=re.IGNORECASE)
    return _STATUS_PREFIX.sub("", t).strip()


_PCM_UNIT = re.compile(r"^\s*(?:pcm|p\.c\.m|pm|p/m|per\s+(?:calendar\s+)?month|a\s+month)\b")
_PW_UNIT = re.compile(r"^\s*(?:pw|p\.w|p/w|per\s+week|/\s*week|a\s+week|weekly)\b")


# "rent" (default) or "sales": the sales collector (scraper/sales_agencies.py) reuses every parser, and each stores the
# parsed figure in `price_pcm`. In sales mode that field holds the asking price in GBP, not a monthly rent.
MARKET = "rent"
MIN_SALE_PRICE = 20_000
MAX_SALE_PRICE = 150_000_000


def set_market(market: str) -> None:
    global MARKET
    if market not in ("rent", "sales"):
        raise ValueError(market)
    MARKET = market


def parse_price_pcm(text: str | None) -> float | None:
    """Monthly rent from agency price text. When the text states both ("£26,000 pcm (£6,000 pw)") the
    monthly figure is used as written; a lone weekly figure is converted."""
    if not text:
        return None
    lowered = text.lower()
    if MARKET == "sales":
        # an asking price: the first sizeable amount ("Guide price £450,000", "£2,000,000Guide Price"); never a weekly figure
        for m in _NUMBER_RE.finditer(lowered):
            amount = float(m.group().replace(",", ""))
            if amount >= 10_000:
                return amount
        return None
    amounts = [(float(m.group().replace(",", "")), lowered[m.end() : m.end() + 24]) for m in _NUMBER_RE.finditer(lowered)]
    if not amounts:
        return None  # e.g. "POA", "Price on application"
    for amount, after in amounts:
        if _PCM_UNIT.match(after):
            return amount
    for amount, after in amounts:
        if _PW_UNIT.match(after):
            return round(amount * _WEEKS_PER_MONTH, 2)
    # no unit next to a number: fall back to any weekly wording in the text
    amount = amounts[0][0]
    if "pw" in lowered or "per week" in lowered or "/week" in lowered:
        return round(amount * _WEEKS_PER_MONTH, 2)
    return amount


# Sanity limits for a monthly rent. Deliberately wide: the aim is to catch data
# entry errors (an annual rent labelled "per week" turned a 3-bed Kensington flat
# into £273,832 pcm), not to judge genuinely extreme London rents — the priciest
# real listings seen are ~£3,750 per bedroom per week, and the error above was
# ~£21,000.
MAX_WEEKLY_PER_BEDROOM = 5000
MAX_PCM = 150_000
MIN_PCM = 250


def implausible_reason(price_pcm: float | None, bedrooms: int | None) -> str | None:
    """Why this monthly rent can't be right, or None if it looks fine. When it
    isn't plausible we'd rather show "price unknown" than a wrong number that
    wrecks sorting and the price filters."""
    if price_pcm is None:
        return None
    if MARKET == "sales":
        if price_pcm > MAX_SALE_PRICE:
            return "price too high to be a sale price"
        if price_pcm < MIN_SALE_PRICE:
            return "price too low to be a sale price"
        return None
    if price_pcm > MAX_PCM:
        return "price too high to be a monthly rent"
    if price_pcm < MIN_PCM:
        return "price too low to be a monthly rent"
    if bedrooms is None:
        return None  # can't judge per-bedroom without a bedroom count; only the absolute limits apply
    weekly = price_pcm * 12 / 52
    if weekly / max(bedrooms, 1) > MAX_WEEKLY_PER_BEDROOM:  # a studio counts as one
        return "price per bedroom is implausibly high"
    return None
