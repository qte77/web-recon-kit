"""Import guard for the optional browser tier (polyfetch-scrape + patchright)."""

from __future__ import annotations

import sys
from functools import partial
from typing import Any

BROWSER_TIER_HINT = (
    "browser tier unavailable: cannot import `polyfetch_scrape`.\n"
    "Install it: uv sync --extra browser && uv run patchright install chromium\n"
    "It is unavailable on musllinux (e.g. Alpine): run on a glibc host, or drive a "
    "system Chromium via CDP (not supported yet — see issue #31)."
)


def require_render_session() -> Any:
    """polyfetch's `render_session`, opening every session with its read-only guard.

    The guard aborts non-GET requests and top-level navigation off the start URL's scope,
    and blocks service workers (#112). It does not cover a redirect the browser follows
    after an allowed request, WebSocket traffic, or requests from a shared worker,
    which bypass the guard.
    """
    try:
        from polyfetch_scrape import render_session
    except ImportError as exc:
        print(f"{BROWSER_TIER_HINT}\n({exc})", file=sys.stderr)
        raise SystemExit(2) from exc
    return partial(render_session, read_only=True)
