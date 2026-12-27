"""Tests for lib.browser's optional-import guard (no real polyfetch_scrape needed)."""

import sys
import types
from typing import cast

import pytest

from lib.browser import require_render_session


def test_require_render_session_exits_2_with_actionable_hint(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(sys.modules, "polyfetch_scrape", None)

    with pytest.raises(SystemExit) as excinfo:
        require_render_session()

    assert excinfo.value.code == 2
    err = capsys.readouterr().err
    assert "uv sync --extra browser" in err
    assert "patchright install chromium" in err
    assert "musllinux" in err


def test_require_render_session_opens_read_only_sessions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Both browser-tier runners get their sessions here, so the read-only guard (#112)
    # holds for every browser-tier session without each caller passing it.
    calls: list[tuple[tuple[object, ...], dict[str, object]]] = []
    sentinel = object()

    def fake_render_session(*args: object, **kwargs: object) -> object:
        calls.append((args, kwargs))
        return sentinel

    fake = types.ModuleType("polyfetch_scrape")
    fake.render_session = fake_render_session  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "polyfetch_scrape", fake)

    session = require_render_session()("https://app.example.test/")

    assert session is cast(object, sentinel)
    assert calls == [(("https://app.example.test/",), {"read_only": True})]
