"""The sales (for-sale) collector: asking-price parsing, plausibility, status, and the registry."""
import pytest

from scraper import price
from scraper.agencies import AGENCIES
from scraper.export import _status_from_price_text
from scraper.models import ListingSummary
from scraper.sales_agencies import SALES_SEARCH_URLS, sales_agencies


@pytest.fixture
def sales_market():
    price.set_market("sales")
    yield
    price.set_market("rent")


@pytest.mark.parametrize(
    "text, expected",
    [
        ("£875,000", 875000.0),
        ("Offers in excess of £145,000", 145000.0),
        ("£2,000,000Guide Price", 2000000.0),
        ("Sold STC - Guide Price £1,195,000", 1195000.0),
        ("£479,999 Share of Freehold", 479999.0),
        ("Price on application", None),
        ("£450,000 (ground rent £250 pw)", 450000.0),  # never read as a weekly rent
    ],
)
def test_sales_price_is_the_asking_price(sales_market, text, expected) -> None:
    assert price.parse_price_pcm(text) == expected


def test_rent_parsing_is_unchanged_by_default() -> None:
    assert price.MARKET == "rent"
    assert price.parse_price_pcm("£750 pw") == pytest.approx(3250.0)


def test_sales_plausibility_bounds(sales_market) -> None:
    assert price.implausible_reason(450_000, 2) is None
    assert price.implausible_reason(20_000_000, 8) is None
    assert price.implausible_reason(900, 2) == "price too low to be a sale price"
    assert price.implausible_reason(900_000_000, 2) == "price too high to be a sale price"


def _summary(price_text: str, status: str | None = None) -> ListingSummary:
    return ListingSummary(source_id="1", agency="a", platform="starberry", url="https://x/1", address="x", price_text=price_text,
                          price_pcm=1.0, bedrooms=2, bathrooms=1, receptions=1, thumbnail_url=None, status=status)


def test_sold_in_the_price_line_becomes_a_status(sales_market) -> None:
    assert _status_from_price_text(_summary("Sold: Asking price £8,950,000")).status == "Sold"
    assert _status_from_price_text(_summary("Sold STC - £1,000,000")).status == "Sold Stc"
    assert _status_from_price_text(_summary("For Sale: Asking price £3,950,000")).status is None
    assert _status_from_price_text(_summary("Sold: £1", status="Under offer")).status == "Under offer"


def test_status_is_left_alone_for_lettings() -> None:
    assert _status_from_price_text(_summary("Sold: Asking price £8,950,000")).status is None


def test_registry_reuses_the_lettings_config_with_a_sales_url() -> None:
    agencies = sales_agencies()
    assert set(agencies) == set(SALES_SEARCH_URLS)
    assert "stirlingackroyd" not in agencies  # only the Ireland worker may request it
    for key, cfg in agencies.items():
        assert cfg.platform == AGENCIES[key].platform
        assert cfg.search_url != AGENCIES[key].search_url
        assert cfg.search_url.startswith("https://")


def test_estatetrack_reads_sale_cards() -> None:
    from bs4 import BeautifulSoup

    from scraper.estatetrack import EstateTrackScraper, _cards

    html = ('<div><div class="group"><a href="/property-for-sale/rowsley-avenue-london-nw4-2"><h2>Rowsley Avenue, London NW4</h2></a>'
            '<span>£1,050,000</span><span class="font-bold">3</span><span class="font-bold">2</span><span class="font-bold">1</span></div></div>')
    cards = _cards(BeautifulSoup(html, "html.parser"))
    assert len(cards) == 1
    summary = EstateTrackScraper()._parse_card("squires", cards[0], "https://squiresestates.co.uk/properties/for-sale")
    assert summary is not None
    assert summary.source_id == "rowsley-avenue-london-nw4-2"
    assert summary.url == "https://squiresestates.co.uk/property-for-sale/rowsley-avenue-london-nw4-2"


def _foxtons_item(**over):
    item = {"instructionType": "sale", "class": "instruction", "canWebAdvertise": 1, "postcodeShort": "SW1P", "propertyReference": "chpk4337010",
            "priceFrom": "2280000", "pricePcm": 9880000, "bedrooms": 3, "bathrooms": 2, "streetName": "John Islip Street", "locationName": "Westminster",
            "isRecentSold": False, "isUnderOffer": False}
    item.update(over)
    return item


def test_foxtons_sale_uses_the_asking_price_and_sales_url() -> None:
    from scraper.foxtons import to_summary

    summary = to_summary("foxtons", _foxtons_item(), sales=True)
    assert summary is not None
    assert summary.price_pcm == 2280000.0 and summary.price_text == "£2,280,000"
    assert summary.url == "https://www.foxtons.co.uk/properties-for-sale/sw1p/chpk4337010"


def test_foxtons_sales_skips_sold_developments_and_non_central() -> None:
    from scraper.foxtons import to_summary

    assert to_summary("foxtons", _foxtons_item(isRecentSold=True), sales=True) is None
    assert to_summary("foxtons", _foxtons_item(**{"class": "category"}), sales=True) is None
    assert to_summary("foxtons", _foxtons_item(postcodeShort="N1"), sales=True) is None
    assert to_summary("foxtons", _foxtons_item(instructionType="letting"), sales=True) is None
    assert to_summary("foxtons", _foxtons_item(priceFrom=None), sales=True) is None


def test_foxtons_lettings_are_unchanged() -> None:
    from scraper.foxtons import to_summary

    rent = to_summary("foxtons", {"instructionType": "letting", "canWebAdvertise": 1, "postcodeShort": "SW7", "propertyReference": "x1", "pricePcm": 3000})
    assert rent is not None and rent.price_text == "£3,000 pcm" and "/properties-to-rent/" in rent.url


def test_foxtons_sales_is_read_every_second_day() -> None:
    assert sales_agencies()["foxtons"].scrape_every_days == 2
    assert "acquaint" in {c.platform for c in sales_agencies().values()}
