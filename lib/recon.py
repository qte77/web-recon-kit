"""Gate classification for the recon runner (no browser needed)."""

from __future__ import annotations


def classify(route: str, doc_http: int | None, final_url: str) -> str:
    redirected = final_url.rstrip("/") != route.rstrip("/")
    if not redirected:
        return "public" if doc_http == 200 else f"status-{doc_http}"
    if doc_http == 200:
        return "client-side-gate"  # 200 doc, then JS bounced to /login
    return "server-middleware-gate"  # redirected before content


def landed_url(page_url: str, base: str, route: str, aborted_navs: list[str]) -> str:
    """Where `route` ended up, relative to `base` when it stays on it.

    The read-only guard aborts a top-level navigation off the target (#112), which leaves
    the page on the route. Such an aborted navigation away from the route is where a script
    tried to send the user, so it counts as the destination; one to the route itself is a
    failed load, not a bounce.
    """
    route_url = (base + route).rstrip("/")
    for url in aborted_navs:
        if url.rstrip("/") != route_url:
            return _relative(url, base)
    return _relative(page_url, base)


def _relative(url: str, base: str) -> str:
    return (url[len(base) :] if url.startswith(base) else url) or "/"
