"""Tests for lib.recon: gate classification and where a route ended up (#112)."""

import pytest

from lib.recon import classify, landed_url

BASE = "https://app.example.test"


@pytest.mark.parametrize(
    ("doc_http", "final_url", "expected"),
    [
        (200, "/dashboard", "public"),
        (404, "/dashboard", "status-404"),
        (200, "/login", "client-side-gate"),
        (302, "/login", "server-middleware-gate"),
        (None, "/login", "server-middleware-gate"),
    ],
)
def test_classify(doc_http: int | None, final_url: str, expected: str) -> None:
    assert classify("/dashboard", doc_http, final_url) == expected


def test_landed_url_is_the_page_url_relative_to_base() -> None:
    assert landed_url(BASE + "/login", BASE, "/dashboard", []) == "/login"
    assert landed_url(BASE, BASE, "/", []) == "/"


def test_script_bounce_to_another_host_aborted_by_the_guard_is_still_a_gate() -> None:
    # The read-only guard aborts the cross-host navigation, so the page stays on the
    # route with a 200 document; without the aborted navigation this reads as public.
    sso = "https://sso.other.test/authorize?client_id=x"
    final_url = landed_url(BASE + "/dashboard", BASE, "/dashboard", [sso])

    assert final_url == sso
    assert classify("/dashboard", 200, final_url) == "client-side-gate"


def test_a_failed_navigation_to_the_route_itself_is_not_a_bounce() -> None:
    final_url = landed_url(BASE + "/dashboard", BASE, "/dashboard", [BASE + "/dashboard/"])

    assert final_url == "/dashboard"
    assert classify("/dashboard", 200, final_url) == "public"
