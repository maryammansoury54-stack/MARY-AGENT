"""Walking distances measured on OpenStreetMap, always rounded up and said with 'about'."""
import pytest

from distances import Walker

PLACES = {
    "Via della Lungaretta 10, Rome": {"lat": "41.889", "lon": "12.470"},
    "Colosseum, Rome": {"lat": "41.890", "lon": "12.492"},
}


def fake_map(meters=2340.0, seconds=1600.0, places=PLACES):
    asked = []

    def get(url, params):
        asked.append((url, params))
        if "nominatim" in url:
            place = places.get(params["q"])
            return [place] if place else []
        return {"code": "Ok", "routes": [{"distance": meters, "duration": seconds}]}

    get.asked = asked
    return get


def test_a_walk_is_rounded_up_and_always_said_with_about():
    walk = Walker(fake_map(meters=2340, seconds=1900)).walk(
        "Via della Lungaretta 10, Rome", "Colosseum, Rome")

    assert walk["minutes"] == 35          # 31.7 minutes -> next 5 minutes
    assert walk["meters"] == 2400         # 2340 m -> next 100 m
    assert walk["text"] == "about 35 min on foot (about 2.4 km)"
    assert walk["approximate"] is False


def test_a_route_faster_than_a_slow_walk_is_slowed_down():
    walk = Walker(fake_map(meters=1500, seconds=600)).walk(
        "Via della Lungaretta 10, Rome", "Colosseum, Rome")

    assert walk["minutes"] == 20          # 1.5 km at 4.5 km/h = 20 min, not 10


def test_an_airbnb_location_makes_the_walk_approximate():
    walk = Walker(fake_map()).walk("Via della Lungaretta 10, Rome", "Colosseum, Rome", platform="airbnb")

    assert walk["approximate"] is True
    assert "approximate" in walk["text"]


def test_a_place_not_on_the_map_gives_a_clear_error():
    with pytest.raises(ValueError, match="Atlantis"):
        Walker(fake_map()).walk("Via della Lungaretta 10, Rome", "Atlantis")


def test_no_walking_route_gives_a_clear_error():
    def get(url, params):
        if "nominatim" in url:
            return [{"lat": "41.0", "lon": "12.0"}]
        return {"code": "NoRoute", "routes": []}

    with pytest.raises(ValueError, match="route"):
        Walker(get).walk("A", "B")
