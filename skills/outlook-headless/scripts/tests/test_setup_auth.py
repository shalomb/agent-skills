import importlib.util
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from src import setup_auth


class _FakePage:
    def __init__(self, wait_error: Exception | None = None):
        self.goto = AsyncMock()
        self.wait_for_selector = AsyncMock(side_effect=wait_error)


class _FakeContext:
    def __init__(self, page: _FakePage):
        self.pages = [page]
        self.close = AsyncMock()


class _FakeChromium:
    def __init__(self, context: _FakeContext):
        self.launch_persistent_context = AsyncMock(return_value=context)


class _FakePlaywrightCM:
    def __init__(self, context: _FakeContext):
        self.chromium = _FakeChromium(context)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return False


async def test_setup_auth_run_inbox_detected(tmp_path, monkeypatch, capsys):
    user_data_dir = tmp_path / "outlook_state" / "user_data"
    fake_chrome = "/usr/bin/fake-chrome"
    page = _FakePage()
    context = _FakeContext(page)
    pw_cm = _FakePlaywrightCM(context)

    monkeypatch.setattr(setup_auth, "USER_DATA_DIR", str(user_data_dir))
    monkeypatch.setattr(setup_auth, "CHROME_PATH", fake_chrome)
    monkeypatch.setattr(setup_auth, "async_playwright", lambda: pw_cm)

    await setup_auth.run()

    assert user_data_dir.is_dir()
    pw_cm.chromium.launch_persistent_context.assert_awaited_once_with(
        user_data_dir=str(user_data_dir),
        executable_path=fake_chrome,
        headless=False,
        viewport={"width": 1280, "height": 800},
    )
    page.goto.assert_awaited_once_with("https://outlook.office.com/mail/")
    page.wait_for_selector.assert_awaited_once_with(
        '[role="main"], [aria-label*="Mail"], .ms-List',
        timeout=120000,
    )
    context.close.assert_awaited_once()

    out = capsys.readouterr().out
    assert "Inbox detected!" in out
    assert f"Session saved to {user_data_dir}" in out


async def test_setup_auth_run_timeout_still_closes_context(tmp_path, monkeypatch, capsys):
    user_data_dir = tmp_path / "timeout_state" / "user_data"
    page = _FakePage(wait_error=TimeoutError("selector timed out"))
    context = _FakeContext(page)
    pw_cm = _FakePlaywrightCM(context)

    monkeypatch.setattr(setup_auth, "USER_DATA_DIR", str(user_data_dir))
    monkeypatch.setattr(setup_auth, "CHROME_PATH", "/usr/bin/fake-chrome")
    monkeypatch.setattr(setup_auth, "async_playwright", lambda: pw_cm)

    await setup_auth.run()

    context.close.assert_awaited_once()
    out = capsys.readouterr().out
    assert "Timeout waiting for inbox: selector timed out" in out
    assert "Proceeding anyway" in out
    assert f"Session saved to {user_data_dir}" in out


def test_setup_auth_standalone_fallback_paths(tmp_path, monkeypatch):
    """Verify standalone import fallback resolves CHROME_PATH and XDG_STATE_HOME."""
    script_path = Path(__file__).resolve().parents[1] / "src" / "setup_auth.py"
    monkeypatch.setenv("CHROME_PATH", "/custom/path/to/chrome")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setitem(sys.modules, "outlook_client", None)

    spec = importlib.util.spec_from_file_location("_standalone_setup_auth", script_path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)

    assert module.CHROME_PATH == "/custom/path/to/chrome"
    assert module.USER_DATA_DIR == os.path.join(
        str(tmp_path), "agent-skills", "outlook-headless", "user_data"
    )
