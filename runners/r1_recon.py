"""(1) Recon: render each route, classify the gate type (public / client-side /
server-middleware), capture console errors + a screenshot per route.

Browser tier: needs the optional `browser` extra (`uv sync --extra browser`
+ `uv run patchright install chromium`), then:
    uv run python runners/r1_recon.py
"""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path
from typing import TypedDict, cast

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib.browser import require_render_session  # noqa: E402
from lib.client import load_scope, recon_routes, results_dir, write_jsonl  # noqa: E402
from lib.cookies import audit_set_cookie  # noqa: E402
from lib.recon import classify, guard_abort, landed_url  # noqa: E402
from lib.types import CookieFinding  # noqa: E402

render_session = require_render_session()


class ReconRow(TypedDict):
    route: str
    doc_http: int | None
    load_error: str | None
    final_url: str
    gate: str
    title: str
    console_errors: list[str]
    cookie_findings: list[CookieFinding]
    blocked_requests: list[str]


def main() -> None:
    scope = load_scope()
    base = scope["base_url"]
    routes = recon_routes(scope)
    shots = results_dir(scope) / "screens"
    shots.mkdir(parents=True, exist_ok=True)
    rows: list[ReconRow] = []

    with render_session(base + "/") as session:
        page = session.page
        for route in routes:
            doc_status: dict[str, int | None] = {"code": None}
            set_cookie_headers: list[str] = []

            def on_resp(
                resp: object,
                route: str = route,
                ds: dict[str, int | None] = doc_status,
                sc: list[str] = set_cookie_headers,
            ) -> None:
                url = cast(str, getattr(resp, "url", ""))
                if url.rstrip("/") == (base + route).rstrip("/"):
                    ds["code"] = cast(int, getattr(resp, "status", None))
                req = getattr(resp, "request", None)
                is_document = getattr(req, "resource_type", "") == "document"
                header_values = getattr(resp, "header_values", None)
                if is_document and url.startswith(base) and header_values is not None:
                    with contextlib.suppress(Exception):
                        sc.extend(cast("list[str]", header_values("set-cookie")))

            aborted_navs: list[str] = []
            blocked: list[str] = []

            def on_failed(
                req: object, navs: list[str] = aborted_navs, writes: list[str] = blocked
            ) -> None:
                # What the read-only guard aborted (lib.recon.guard_abort): a script bounce
                # off the target, which the page's URL no longer shows
                # (lib.recon.landed_url), or a non-GET request (lib.recon.classify).
                with contextlib.suppress(Exception):
                    method = cast(str, getattr(req, "method", "GET"))
                    url = cast(str, getattr(req, "url", ""))
                    top_navigation = False
                    with contextlib.suppress(Exception):  # a worker's request has no frame
                        nav = getattr(req, "is_navigation_request", lambda: False)()
                        frame = getattr(req, "frame", None)
                        top_navigation = bool(nav) and getattr(frame, "parent_frame", None) is None
                    kind = guard_abort(method, getattr(req, "failure", None), top_navigation)
                    if kind == "write":
                        writes.append(f"{method} {url}")
                    # A top-level form POST is a bounce as well as a write.
                    if kind == "navigation" or (kind == "write" and top_navigation):
                        navs.append(url)

            page.on("response", on_resp)
            page.on("requestfailed", on_failed)
            mark = len(session.console_errors)
            load_error: str | None = None
            try:
                page.goto(base + route, wait_until="domcontentloaded", timeout=25000)
            except Exception as exc:  # one route's failure must not end the run
                # The first line only: the rest is the browser's call log.
                load_error = f"{type(exc).__name__}: {str(exc).partition(chr(10))[0]}"
            page.wait_for_timeout(2500)
            console_errors = list(session.console_errors[mark:])
            cookie_findings = audit_set_cookie(set_cookie_headers)
            final_url = landed_url(cast(str, page.url), base, route, aborted_navs)
            title = cast(str, page.title() or "")[:80]
            slug = route.strip("/").replace("/", "_") or "root"
            with contextlib.suppress(Exception):
                page.screenshot(path=str(shots / f"{slug}.png"), full_page=False)
            gate = classify(route, doc_status["code"], final_url, blocked)
            rows.append(
                {
                    "route": route,
                    "doc_http": doc_status["code"],
                    "load_error": load_error,
                    "final_url": final_url,
                    "gate": gate,
                    "title": title,
                    "console_errors": console_errors,
                    "cookie_findings": cookie_findings,
                    "blocked_requests": blocked,
                }
            )
            print(
                f"  {route:<16} doc={doc_status['code']} -> {final_url:<28} "
                f"[{gate}] errs={len(console_errors)} weak-cookies={len(cookie_findings)} "
                f"blocked={len(blocked)}"
            )
            if load_error:
                print(f"    load error: {load_error}")
            page.remove_listener("response", on_resp)
            page.remove_listener("requestfailed", on_failed)

    out = write_jsonl(scope, "recon.jsonl", rows)
    print(f"\n-> {out}  (+ screenshots in {shots}/)")


if __name__ == "__main__":
    main()
