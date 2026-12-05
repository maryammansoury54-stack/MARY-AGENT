import pytest

from listings import ListingBlocked, ListingReader, platform_of

PAGE = "# Sunny loft near Trastevere\n" + "Entire rental unit in Rome. 2 guests, 1 bedroom. " * 20


def fake_fetch(page=PAGE, error=None):
    calls = []

    def fetch(url):
        calls.append(url)
        if error:
            raise error
        return page

    fetch.calls = calls
    return fetch


@pytest.mark.parametrize("url,platform", [
    ("https://www.airbnb.com/rooms/12345", "airbnb"),
    ("https://www.airbnb.it/rooms/12345?adults=2", "airbnb"),
    ("https://airbnb.co.uk/rooms/9", "airbnb"),
    ("https://www.booking.com/hotel/it/sunny-loft.html", "booking"),
])
def test_airbnb_and_booking_links_are_recognised(url, platform):
    assert platform_of(url) == platform


@pytest.mark.parametrize("url", [
    "https://www.vrbo.com/123",
    "https://airbnb.com.evil.example/rooms/1",
    "ftp://www.airbnb.com/rooms/1",
    "not a link",
])
def test_other_links_are_refused_before_anything_is_fetched(url):
    fetch = fake_fetch()
    with pytest.raises(ValueError):
        ListingReader(fetch).read(url)
    assert fetch.calls == []


def test_a_listing_page_comes_back_as_text_with_its_platform():
    page = ListingReader(fake_fetch()).read("https://www.airbnb.com/rooms/12345")

    assert page["platform"] == "airbnb"
    assert page["url"] == "https://www.airbnb.com/rooms/12345"
    assert page["text"].startswith("# Sunny loft near Trastevere")


def test_image_noise_and_tracking_parts_of_links_are_removed():
    noisy = (PAGE + "\n![](https://a0.muscache.com/im/pictures/abc.jpg?im_w=720)\n"
             "[Rated 4.87 out of 5 stars. 303 reviews](https://www.airbnb.com/rooms/1/reviews?source_impression_id=p3_x&y=1)\n")

    text = ListingReader(fake_fetch(noisy)).read("https://www.airbnb.com/rooms/1")["text"]

    assert "muscache" not in text and "![" not in text
    assert "Rated 4.87 out of 5 stars. 303 reviews" in text
    assert "source_impression_id" not in text


def test_a_very_long_page_is_cut_to_keep_the_model_cheap():
    long_page = "x" * 100_000

    page = ListingReader(fake_fetch(long_page), max_chars=30_000).read("https://www.airbnb.com/rooms/1")

    assert len(page["text"]) <= 30_000 + 100  # plus a short "cut here" marker
    assert "cut" in page["text"][-100:]


@pytest.mark.parametrize("fetch", [
    fake_fetch(error=RuntimeError("403 Forbidden")),
    fake_fetch(page="Please verify you are a human. Captcha required."),
    fake_fetch(page=""),
])
def test_a_blocked_or_empty_page_is_reported_as_blocked(fetch):
    with pytest.raises(ListingBlocked):
        ListingReader(fetch).read("https://www.booking.com/hotel/it/x.html")
