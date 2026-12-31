"""Gate classification for the recon runner (no browser needed)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

# How polyfetch's read-only guard aborts a request: net::ERR_FAILED in v0.12.0 (the
# pinned release), net::ERR_BLOCKED_BY_CLIENT from v0.13.0.
GUARD_FAILURES = frozenset({"net::ERR_FAILED", "net::ERR_BLOCKED_BY_CLIENT"})
# Where Chromium lands after a top-level navigation fails.
CHROME_ERROR_PAGE = "chrome-error://"


def classify(route: str, doc_http: int | None, final_url: str, blocked: Sequence[str] = ()) -> str:
    """The route's gate type.

    With no document status the route is `load-failed`, wherever the page ended up: a
    timeout or a refused connection is not evidence of a gate (#110).

    `blocked` lists the non-GET requests the read-only guard aborted on the route. A route
    that would read as public but sent one is `undetermined`: the request might have
    answered 401 and sent the page to a login (#112).
    """
    if doc_http is None:
        return "load-failed"
    redirected = final_url.rstrip("/") != route.rstrip("/")
    if not redirected:
        if doc_http != 200:
            return f"status-{doc_http}"
        return "undetermined" if blocked else "public"
    if doc_http == 200:
        return "client-side-gate"  # 200 doc, then JS bounced to /login
    return "server-middleware-gate"  # redirected before content


def guard_abort(
    method: str, failure: str | None, top_navigation: bool
) -> Literal["navigation", "write"] | None:
    """What the read-only guard stopped, judged from a failed request.

    `"write"` is a non-GET request, which the guard always aborts. `"navigation"` is a
    top-level GET navigation off the target. Anything else, such as a download
    (net::ERR_ABORTED), a CORS-blocked GET (also net::ERR_FAILED) or a network error,
    is not the guard's doing.
    """
    if failure not in GUARD_FAILURES:
        return None
    if method.upper() != "GET":
        return "write"
    return "navigation" if top_navigation else None


def landed_url(page_url: str, base: str, route: str, aborted_navs: list[str]) -> str:
    """Where `route` ended up, relative to `base` when it stays on it.

    The read-only guard aborts a top-level navigation off the target (#112). The page then
    stays on the route or ends on Chromium's error page (chrome-error://chromewebdata/),
    so its URL no longer shows the bounce. Such an aborted navigation away from the route is
    where a script tried to send the user, so it counts as the destination. One to the
    route itself, such as a form POST to its own URL, is not counted as a bounce: when
    Chromium then shows its error page, the route is reported as where the page ended.
    That includes a page that first moved elsewhere (e.g. to /login) and then posted back
    to the route. The error page with no such abort is a failed load and is left as it
    is; `classify` reads it as `load-failed` when no document status came back.
    """
    route_url = (base + route).rstrip("/")
    stayed = False
    for url in aborted_navs:
        if url.rstrip("/") != route_url:
            return _relative(url, base)
        stayed = True
    if stayed and page_url.startswith(CHROME_ERROR_PAGE):
        return _relative(base + route, base)
    return _relative(page_url, base)


def _relative(url: str, base: str) -> str:
    return (url[len(base) :] if url.startswith(base) else url) or "/"
