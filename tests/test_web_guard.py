"""The web chat answers only its own page on this computer (security audit F-470b8591fc, F-83bf5388ac)."""
import pytest

from brain import Mary
from web import create_app


@pytest.fixture
def mary(tmp_path):
    return Mary(client=object(), data_dir=tmp_path)  # these tests never call the model


@pytest.fixture
def web(mary):
    return create_app(mary).test_client()


def test_a_request_for_another_host_name_is_refused(web):
    # DNS rebinding: an outside site points its own name at 127.0.0.1 and calls Mary under that name.
    r = web.get("/api/cases", headers={"Host": "evil.example:5000"})
    assert r.status_code == 403


@pytest.mark.parametrize("host", ["localhost:5000", "127.0.0.1:5000", "127.0.0.1"])
def test_the_owner_on_this_computer_is_served(web, host):
    assert web.get("/api/cases", headers={"Host": host}).status_code == 200


def test_a_button_pressed_from_another_site_is_refused(mary, web):
    marco = mary.cases.create("Marco")

    for method, path in [("post", "/api/reset"), ("post", "/api/drafts/1/approve"),
                         ("post", "/api/drafts/1/sent"), ("post", "/api/drafts/1/discard"),
                         ("patch", f"/api/cases/{marco['id']}"), ("delete", "/api/memory/1")]:
        r = getattr(web, method)(path, headers={"Origin": "https://evil.example"})
        assert r.status_code == 403, path


def test_a_button_pressed_on_marys_own_page_works(mary, web):
    marco = mary.cases.create("Marco")
    r = web.patch(f"/api/cases/{marco['id']}", json={"city": "Rome"},
                  headers={"Host": "127.0.0.1:5000", "Origin": "http://127.0.0.1:5000"})
    assert r.status_code == 200
    assert web.post("/api/reset", headers={"Host": "localhost:5000", "Origin": "http://localhost:5000",
                                           "Sec-Fetch-Site": "same-origin"}).status_code == 200


def test_a_cross_site_request_without_origin_is_refused(web):
    assert web.post("/api/reset", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
