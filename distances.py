"""Walking distances from free OpenStreetMap services (no key needed).

Every distance is rounded up and said with "about": a check-up never promises
a walk shorter than it really is.
"""
import math
import time

GEOCODE_URL = "https://nominatim.openstreetmap.org/search"
ROUTE_URL = "https://routing.openstreetmap.de/routed-foot/route/v1/foot/{a};{b}"
SLOW_WALK_M_PER_MIN = 75  # 4.5 km/h: no route is reported faster than this


class Walker:
    def __init__(self, get):
        self.get = get  # (url, params) -> parsed JSON

    def _locate(self, place):
        found = self.get(GEOCODE_URL, {"q": place, "format": "json", "limit": 1})
        if not found:
            raise ValueError(f"could not find {place!r} on the map; try a fuller address")
        return f"{float(found[0]['lon'])},{float(found[0]['lat'])}"

    def walk(self, from_place, to_place, platform=None):
        a, b = self._locate(from_place), self._locate(to_place)
        route = self.get(ROUTE_URL.format(a=a, b=b), {"overview": "false"})
        if route.get("code") != "Ok" or not route.get("routes"):
            raise ValueError(f"no walking route found from {from_place!r} to {to_place!r}")
        meters = route["routes"][0]["distance"]
        minutes = max(route["routes"][0]["duration"] / 60, meters / SLOW_WALK_M_PER_MIN)
        minutes = max(5, math.ceil(minutes / 5) * 5)
        meters = max(100, math.ceil(meters / 100) * 100)
        approximate = platform == "airbnb"
        text = f"about {minutes} min on foot (about {meters / 1000:.1f} km)"
        if approximate:
            text += "; approximate, because Airbnb shows only an approximate location"
        return {"minutes": minutes, "meters": meters, "text": text, "approximate": approximate}


def osm_get():
    """The real getter: a generic User-Agent, and at most one map request per second."""
    import requests

    session = requests.Session()
    session.headers["User-Agent"] = "MaryAssistant/0.1 (private back-office tool)"
    last = [0.0]

    def get(url, params):
        wait = 1.0 - (time.monotonic() - last[0])
        if wait > 0:
            time.sleep(wait)
        last[0] = time.monotonic()
        resp = session.get(url, params=params, timeout=20)
        resp.raise_for_status()
        return resp.json()

    return get
