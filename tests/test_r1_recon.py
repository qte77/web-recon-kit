"""Wiring test for runners/r1_recon.py: guard aborts reach each recon row (#112).

Drives `main()` with a stub `polyfetch_scrape` and a fake page that stays on the route,
as it does when the read-only guard aborts what the page's scripts try.
"""

import importlib
import sys
import types
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

BASE = "https://app.example.test"


class FakeFrame:
    parent_frame = None


class FakeRequest:
    def __init__(self, method: str, url: str, failure: str, navigation: bool) -> None:
        self.method = method
        self.url = url
        self.failure = failure
        self.frame = FakeFrame()
        self.resource_type = "document" if navigation else "fetch"
        self._navigation = navigation

    def is_navigation_request(self) -> bool:
        return self._navigation


class FakeResponse:
    def __init__(self, url: str, status: int) -> None:
        self.url = url
        self.status = status
        self.request = FakeRequest("GET", url, "", True)

    def header_values(self, name: str) -> list[str]:
        return []


class FakePage:
    """Answers each route with a 200 document, then fires that route's failed requests."""

    def __init__(
        self, failures: dict[str, list[FakeRequest]], load_errors: dict[str, str] | None = None
    ) -> None:
        self.failures = failures
        self.load_errors = load_errors or {}
        self.handlers: dict[str, list[Callable[[Any], None]]] = {}
        self.url = BASE + "/"

    def on(self, event: str, handler: Callable[[Any], None]) -> None:
        self.handlers.setdefault(event, []).append(handler)

    def remove_listener(self, event: str, handler: Callable[[Any], None]) -> None:
        if handler in self.handlers.get(event, []):
            self.handlers[event].remove(handler)

    def goto(self, url: str, **_: object) -> None:
        if error := self.load_errors.get(url[len(BASE) :]):
            # No response; the page stays where it was.
            raise TimeoutError(error)
        self.url = url
        for handler in self.handlers.get("response", []):
            handler(FakeResponse(url, 200))
        for req in self.failures.get(url[len(BASE) :], []):
            for handler in self.handlers.get("requestfailed", []):
                handler(req)
            if req.is_navigation_request() and req.failure == "net::ERR_FAILED":
                # Chromium shows its error page after an aborted top-level navigation.
                self.url = "chrome-error://chromewebdata/"

    def wait_for_timeout(self, _ms: int) -> None:
        pass

    def title(self) -> str:
        return ""

    def screenshot(self, **_: object) -> None:
        pass


def run_recon(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    failures: dict[str, list[FakeRequest]],
    load_errors: dict[str, str] | None = None,
) -> dict[str, dict[str, object]]:
    page = FakePage(failures, load_errors)

    @contextmanager
    def fake_render_session(url: str, **_: object) -> Iterator[object]:
        yield types.SimpleNamespace(page=page, console_errors=[])

    fake = types.ModuleType("polyfetch_scrape")
    fake.render_session = fake_render_session  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "polyfetch_scrape", fake)
    monkeypatch.delitem(sys.modules, "runners.r1_recon", raising=False)
    r1 = importlib.import_module("runners.r1_recon")

    written: list[dict[str, object]] = []

    def fake_write_jsonl(scope: object, name: str, rows: list[dict[str, object]]) -> Path:
        written.extend(rows)
        return tmp_path / name

    monkeypatch.setattr(r1, "load_scope", lambda: {"base_url": BASE})
    monkeypatch.setattr(r1, "recon_routes", lambda scope: list(failures))
    monkeypatch.setattr(r1, "results_dir", lambda scope: tmp_path)
    monkeypatch.setattr(r1, "write_jsonl", fake_write_jsonl)

    r1.main()
    return {str(row["route"]): row for row in written}


def test_guard_aborts_reach_the_recon_rows(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    sso = "https://sso.other.test/authorize"
    rows = run_recon(
        monkeypatch,
        tmp_path,
        {
            "/bounce": [FakeRequest("GET", sso, "net::ERR_FAILED", navigation=True)],
            "/writes": [FakeRequest("POST", BASE + "/api/me", "net::ERR_FAILED", navigation=False)],
            "/form": [FakeRequest("POST", BASE + "/login", "net::ERR_FAILED", navigation=True)],
            "/download": [FakeRequest("GET", BASE + "/f.bin", "net::ERR_ABORTED", navigation=True)],
            "/plain": [],
        },
    )

    assert rows["/bounce"]["gate"] == "client-side-gate"
    assert rows["/bounce"]["final_url"] == sso
    assert rows["/writes"]["gate"] == "undetermined"
    assert rows["/writes"]["blocked_requests"] == ["POST https://app.example.test/api/me"]
    assert rows["/form"]["gate"] == "client-side-gate"
    assert rows["/form"]["final_url"] == "/login"
    assert rows["/form"]["blocked_requests"] == ["POST https://app.example.test/login"]
    assert rows["/download"]["gate"] == "public"
    assert rows["/download"]["blocked_requests"] == []
    assert rows["/plain"]["gate"] == "public"


def test_a_form_post_to_its_own_route_reads_undetermined(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    rows = run_recon(
        monkeypatch,
        tmp_path,
        {"/account": [FakeRequest("POST", BASE + "/account", "net::ERR_FAILED", navigation=True)]},
    )

    assert rows["/account"]["gate"] == "undetermined"
    assert rows["/account"]["final_url"] == "/account"
    assert rows["/account"]["blocked_requests"] == ["POST https://app.example.test/account"]


def test_a_route_that_fails_to_load_reads_load_failed_with_the_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    rows = run_recon(
        monkeypatch,
        tmp_path,
        {"/plain": [], "/slow": []},
        load_errors={"/slow": "Timeout 25000ms exceeded.\nCall log:\n  - navigating"},
    )

    assert rows["/plain"]["load_error"] is None
    assert rows["/slow"]["gate"] == "load-failed"
    assert rows["/slow"]["doc_http"] is None
    assert rows["/slow"]["load_error"] == "TimeoutError: Timeout 25000ms exceeded."
