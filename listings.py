"""Reading a Listing's public page (Airbnb or Booking.com) so Mary can study it."""
import re
from urllib.parse import urlparse

_AIRBNB_HOST = re.compile(r"(^|\.)airbnb\.(com|[a-z]{2}|co\.[a-z]{2}|com\.[a-z]{2})$")
_BOOKING_HOST = re.compile(r"(^|\.)booking\.com$")
_BLOCKED_SIGNS = re.compile(r"captcha|verify you are (a )?human|are you a robot|access denied", re.IGNORECASE)
MIN_CHARS = 200


_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def _tidy(text):
    """Drop images and link targets: Mary needs the words, not the addresses."""
    text = _IMAGE.sub("", text)
    text = _LINK.sub(r"\1", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


class ListingBlocked(Exception):
    """The page could not be read; Mary asks the Owner to paste the listing text instead."""


def platform_of(url):
    parts = urlparse(url.strip())
    host = (parts.hostname or "").lower()
    if parts.scheme in ("http", "https"):
        if _AIRBNB_HOST.search(host):
            return "airbnb"
        if _BOOKING_HOST.search(host):
            return "booking"
    raise ValueError(f"not an Airbnb or Booking.com listing link: {url!r}")


class ListingReader:
    def __init__(self, fetch, max_chars=30_000):
        self.fetch = fetch  # url -> page text (markdown)
        self.max_chars = max_chars

    def read(self, url):
        platform = platform_of(url)
        try:
            text = self.fetch(url) or ""
        except Exception as e:  # any fetch failure means: ask the Owner for the text
            raise ListingBlocked(f"could not read the page ({e})") from e
        if len(text.strip()) < MIN_CHARS or _BLOCKED_SIGNS.search(text[:2000]):
            raise ListingBlocked("the page was empty or blocked by the platform")
        text = _tidy(text)
        if len(text) > self.max_chars:
            text = text[: self.max_chars] + "\n\n[... page cut here to keep it short ...]"
        return {"url": url.strip(), "platform": platform, "text": text}


def firecrawl_fetch(api_key=None):
    """The real fetcher: Firecrawl turns the page into markdown (works keyless, rate-limited)."""
    from firecrawl import Firecrawl

    client = Firecrawl(api_key=api_key or None)

    def fetch(url):
        return client.scrape(url, formats=["markdown"], only_main_content=True).markdown

    return fetch
