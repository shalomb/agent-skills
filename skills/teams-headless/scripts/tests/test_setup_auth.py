"""Offline unit tests for src/setup_auth.py."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from src import setup_auth


class _FakePlaywrightCM:
    def __init__(self, playwright_obj):
        self._pw = playwright_obj

    async def __aenter__(self):
        return self._pw

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return False


def _make_playwright_mock(wait_side_effect=None):
    page = MagicMock()
    page.goto = AsyncMock()
    page.wait_for_selector = AsyncMock(side_effect=wait_side_effect)

    context = MagicMock()
    context.pages = [page]
    context.close = AsyncMock()

    chromium = MagicMock()
    chromium.launch_persistent_context = AsyncMock(return_value=context)

    pw = MagicMock()
    pw.chromium = chromium
    return pw, context, page


async def test_run_launches_visible_browser_and_saves_session(monkeypatch, tmp_path, capsys):
    user_data_dir = tmp_path / "teams_user_data"
    chrome_path = "/opt/example/chrome"
    pw, context, page = _make_playwright_mock()

    monkeypatch.setattr(setup_auth, "USER_DATA_DIR", str(user_data_dir))
    monkeypatch.setattr(setup_auth, "CHROME_PATH", chrome_path)
    monkeypatch.setattr(setup_auth, "async_playwright", lambda: _FakePlaywrightCM(pw))

    await setup_auth.run()

    assert user_data_dir.is_dir()
    pw.chromium.launch_persistent_context.assert_awaited_once_with(
        user_data_dir=str(user_data_dir),
        executable_path=chrome_path,
        headless=False,
        viewport={"width": 1280, "height": 900},
    )
    page.goto.assert_awaited_once_with("https://teams.microsoft.com/v2/")
    page.wait_for_selector.assert_awaited_once()
    context.close.assert_awaited_once()

    out = capsys.readouterr().out
    assert "Teams loaded!" in out
    assert str(user_data_dir) in out


async def test_run_closes_context_even_on_selector_timeout(monkeypatch, tmp_path, capsys):
    user_data_dir = tmp_path / "teams_timeout_data"
    pw, context, page = _make_playwright_mock(wait_side_effect=TimeoutError("timed out"))

    monkeypatch.setattr(setup_auth, "USER_DATA_DIR", str(user_data_dir))
    monkeypatch.setattr(setup_auth, "CHROME_PATH", "/opt/example/chrome")
    monkeypatch.setattr(setup_auth, "async_playwright", lambda: _FakePlaywrightCM(pw))

    await setup_auth.run()

    page.goto.assert_awaited_once_with("https://teams.microsoft.com/v2/")
    context.close.assert_awaited_once()

    out = capsys.readouterr().out
    assert "Timeout waiting for Teams" in out
    assert "Session saved" in out
