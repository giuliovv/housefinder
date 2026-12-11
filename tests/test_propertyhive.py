"""Offline tests against saved fixture HTML — no network needed, and these
keep working even if the live site changes layout later (which is when
you'd update the fixture and see exactly what broke)."""
import pathlib

from bs4 import BeautifulSoup

from scraper.propertyhive import HEALTHYPIXELS_THEME, VECO_THEME, PropertyHiveScraper

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def test_parses_search_card_healthypixels() -> None:
    html = (FIXTURES / "propertyhive_search.html").read_text()
    soup = BeautifulSoup(html, "html.parser")
    card = soup.select_one(HEALTHYPIXELS_THEME.card_selector)
    scraper = PropertyHiveScraper(theme=HEALTHYPIXELS_THEME)

    summary = scraper._parse_card("properly", card)

    assert summary is not None
    assert summary.platform == "propertyhive"
    assert summary.agency == "properly"
    assert summary.url.startswith("https://properties.properly.space/property/")
    assert summary.address
    assert summary.price_pcm is not None and summary.price_pcm > 0
    assert summary.bedrooms is not None


def test_parses_search_card_veco() -> None:
    html = (FIXTURES / "parkgate_search.html").read_text()
    soup = BeautifulSoup(html, "html.parser")
    card = soup.select_one(VECO_THEME.card_selector)
    scraper = PropertyHiveScraper(theme=VECO_THEME)

    summary = scraper._parse_card("parkgate", card)

    assert summary is not None
    assert summary.platform == "propertyhive"
    assert summary.agency == "parkgate"
    assert summary.url.startswith("https://www.parkgate.co.uk/property/")
    assert summary.address
    assert summary.price_pcm is not None and summary.price_pcm > 0
    assert summary.bedrooms is not None
    assert summary.bathrooms is not None
    assert summary.receptions is not None


def test_parses_detail_page_healthypixels() -> None:
    html = (FIXTURES / "propertyhive_detail.html").read_text()
    soup = BeautifulSoup(html, "html.parser")

    description = soup.select_one(HEALTHYPIXELS_THEME.description_selector).get_text(strip=True)
    key_features = [li.get_text(strip=True) for li in soup.select(HEALTHYPIXELS_THEME.features_item_selector)]
    photo_urls = []
    for fig in soup.select(HEALTHYPIXELS_THEME.gallery_container_selector):
        link = fig.select_one("a[href]")
        if link is not None:
            photo_urls.append(link["href"])

    assert description
    assert len(key_features) > 0
    assert len(photo_urls) > 0
    assert all(u.endswith((".jpg", ".jpeg", ".png")) for u in photo_urls)


def test_parses_detail_page_veco() -> None:
    html = (FIXTURES / "parkgate_detail.html").read_text()
    soup = BeautifulSoup(html, "html.parser")

    description_el = soup.select_one(VECO_THEME.description_selector)
    description = " ".join(p.get_text(strip=True) for p in description_el.select("p"))
    key_features = [li.get_text(strip=True) for li in soup.select(VECO_THEME.features_item_selector)]

    gallery = soup.select_one(VECO_THEME.gallery_container_selector)
    photo_urls = []
    for child in gallery.select(":scope > div"):
        link = child.select_one("a[href]")
        if link is not None and "wp-content" in link["href"]:
            photo_urls.append(link["href"])

    assert "Kingston Hill" in description or "Richmond Park" in description
    # this exact listing's h2 heading text ("FULL DETAILS") must NOT leak
    # into the extracted description — regression check for the bug this
    # theme's naive .get_text() would have hit (see propertyhive.py comment)
    assert "FULL DETAILS" not in description
    assert "Seven Bedroom House" in key_features
    assert len(photo_urls) > 0
    assert all("wp-content/uploads" in u for u in photo_urls)


def test_search_finds_all_cards_and_pagination_link_healthypixels() -> None:
    html = (FIXTURES / "propertyhive_search.html").read_text()
    soup = BeautifulSoup(html, "html.parser")

    cards = soup.select(HEALTHYPIXELS_THEME.card_selector)
    assert len(cards) == 12  # "Showing 1-12 of 40 properties" at fixture-capture time

    next_link = soup.select_one("a.next.page-numbers")
    assert next_link is not None
    assert "/page/2/" in next_link["href"]


def test_search_finds_all_cards_and_pagination_link_veco() -> None:
    html = (FIXTURES / "parkgate_search.html").read_text()
    soup = BeautifulSoup(html, "html.parser")

    cards = soup.select(VECO_THEME.card_selector)
    assert len(cards) == 12  # "Showing 1-12 of 46 properties" at fixture-capture time

    next_link = soup.select_one("a.next.page-numbers")
    assert next_link is not None
    assert "/page/2/" in next_link["href"]


def test_search_cards_andrewreeves_redesign() -> None:
    """andrewreeves.co.uk's 2026 Bricks redesign: article.arm-card cards on one page, no pagination."""
    from scraper.propertyhive import ANDREWREEVES_THEME

    scraper = PropertyHiveScraper(theme=ANDREWREEVES_THEME)
    soup = BeautifulSoup((FIXTURES / "andrewreeves_search.html").read_text(), "html.parser")
    cards = soup.select(ANDREWREEVES_THEME.card_selector)
    summaries = [s for c in cards if (s := scraper._parse_card("andrewreeves", c)) is not None]
    assert len(summaries) == 6
    first = summaries[0]
    assert first.address.startswith("Lesley Court")
    assert first.price_text == "£2,950 pcm" and first.price_pcm == 2950.0
    assert (first.bedrooms, first.bathrooms) == (2, 1)
    assert first.status == "To Let"
    assert first.url == "https://andrewreeves.co.uk/property/lesley-court-23-33-strutton-ground-london-london-sw1p/"
    assert first.source_id == "lesley-court-23-33-strutton-ground-london-london-sw1p"
    assert soup.select_one("a.next.page-numbers") is None  # one page: the search stops here


def test_parses_detail_page_andrewreeves(monkeypatch) -> None:
    from scraper import http
    from scraper.propertyhive import ANDREWREEVES_THEME

    html = (FIXTURES / "andrewreeves_detail.html").read_text()
    monkeypatch.setattr(http, "get", lambda *a, **k: html)
    scraper = PropertyHiveScraper(theme=ANDREWREEVES_THEME)
    soup = BeautifulSoup((FIXTURES / "andrewreeves_search.html").read_text(), "html.parser")
    summary = scraper._parse_card("andrewreeves", soup.select_one(ANDREWREEVES_THEME.card_selector))
    detail = scraper.detail("andrewreeves", summary)
    assert "two double bedroom apartment" in detail.description
    assert "Full Details" not in detail.description  # the section heading is not part of the text
    assert "Balcony" in detail.key_features and "3rd floor - with lift" in detail.key_features
    assert len(detail.photo_urls) == 7
    assert all(u.endswith(".jpg") and "-1024x683" not in u for u in detail.photo_urls)  # full-size lightbox links, not thumbnails
