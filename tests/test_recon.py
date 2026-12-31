"""Tests for lib.recon: gate classification and where a route ended up (#112)."""

import pytest

from lib.recon import classify, guard_abort, landed_url

BASE = "https://app.example.test"


@pytest.mark.parametrize(
    ("doc_http", "final_url", "expected"),
    [
        (200, "/dashboard", "public"),
        (404, "/dashboard", "status-404"),
        (200, "/login", "client-side-gate"),
        (302, "/login", "server-middleware-gate"),
        # No document status is a failed load on both branches, never a gate (#110).
        (None, "/login", "load-failed"),
        (None, "chrome-error://chromewebdata/", "load-failed"),
        (None, "/dashboard", "load-failed"),
    ],
)
def test_classify(doc_http: int | None, final_url: str, expected: str) -> None:
    assert classify("/dashboard", doc_http, final_url) == expected


def test_a_would_be_public_route_that_tried_a_blocked_write_is_undetermined() -> None:
    # The guard aborted a non-GET the page sent, e.g. a session check that would have
    # answered 401 and bounced to /login; without it the route might not be public.
    assert classify("/dashboard", 200, "/dashboard", ["POST https://app.example.test/api/me"]) == (
        "undetermined"
    )


@pytest.mark.parametrize(
    ("doc_http", "final_url", "expected"),
    [
        (200, "/login", "client-side-gate"),
        (302, "/login", "server-middleware-gate"),
        (404, "/dashboard", "status-404"),
    ],
)
def test_blocked_writes_change_only_a_public_verdict(
    doc_http: int | None, final_url: str, expected: str
) -> None:
    assert classify("/dashboard", doc_http, final_url, ["POST /api/me"]) == expected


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


def test_an_aborted_bounce_wins_over_the_chromium_error_page() -> None:
    # A delayed bounce the guard aborts can leave the page on chrome-error://chromewebdata/.
    sso = "https://sso.other.test/authorize"
    assert landed_url("chrome-error://chromewebdata/", BASE, "/dashboard", [sso]) == sso


def test_a_failed_navigation_to_the_route_itself_is_not_a_bounce() -> None:
    final_url = landed_url(BASE + "/dashboard", BASE, "/dashboard", [BASE + "/dashboard/"])

    assert final_url == "/dashboard"
    assert classify("/dashboard", 200, final_url) == "public"


def test_a_blocked_form_post_to_the_route_itself_stays_on_the_route() -> None:
    # The guard aborts the POST and Chromium shows its error page, but the page never left.
    route_url = BASE + "/account"
    final_url = landed_url("chrome-error://chromewebdata/", BASE, "/account", [route_url])

    assert final_url == "/account"
    assert classify("/account", 200, final_url, ["POST " + route_url]) == "undetermined"


def test_the_error_page_without_a_guard_abort_is_left_as_it_is() -> None:
    # A load failure such as a closed port is not a bounce the guard caused (see classify).
    error_page = "chrome-error://chromewebdata/"

    assert landed_url(error_page, BASE, "/account", []) == error_page


@pytest.mark.parametrize(
    ("method", "failure", "top_navigation", "expected"),
    [
        # polyfetch v0.12.0 aborts with net::ERR_FAILED; v0.13.0 and later with
        # net::ERR_BLOCKED_BY_CLIENT.
        ("GET", "net::ERR_FAILED", True, "navigation"),
        ("GET", "net::ERR_BLOCKED_BY_CLIENT", True, "navigation"),
        ("POST", "net::ERR_FAILED", False, "write"),
        ("PUT", "net::ERR_BLOCKED_BY_CLIENT", False, "write"),
        # A form POST is a navigation and a write; the write is what the guard stopped.
        ("POST", "net::ERR_FAILED", True, "write"),
        # A download ends the navigation with ERR_ABORTED; the guard did not act.
        ("GET", "net::ERR_ABORTED", True, None),
        # A CORS-blocked GET also fails with ERR_FAILED, guard or not.
        ("GET", "net::ERR_FAILED", False, None),
        # Network failures are not guard aborts.
        ("POST", "net::ERR_CONNECTION_REFUSED", False, None),
        ("GET", "net::ERR_NAME_NOT_RESOLVED", True, None),
        ("POST", None, False, None),
    ],
)
def test_guard_abort_counts_only_what_the_read_only_guard_stopped(
    method: str, failure: str | None, top_navigation: bool, expected: str | None
) -> None:
    assert guard_abort(method, failure, top_navigation) == expected
