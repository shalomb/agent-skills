"""Offline unit tests for src/teams_client.py."""

import asyncio
import os
import platform
from unittest.mock import AsyncMock, MagicMock

import pytest

from src import teams_client
from src.models import ImageMetadata, TeamsMessage
from src.teams_client import TeamsClient, _cache_dir, _default_chrome_path, _state_dir


class TestPathHelpers:
    def test_default_chrome_path_prefers_env_var(self, monkeypatch):
        monkeypatch.setenv("CHROME_PATH", "/custom/bin/chrome")
        assert _default_chrome_path() == "/custom/bin/chrome"

    def test_default_chrome_path_darwin(self, monkeypatch):
        monkeypatch.delenv("CHROME_PATH", raising=False)
        monkeypatch.setattr(platform, "system", lambda: "Darwin")
        assert _default_chrome_path() == "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

    def test_default_chrome_path_linux_finds_installed_binary(self, monkeypatch):
        monkeypatch.delenv("CHROME_PATH", raising=False)
        monkeypatch.setattr(platform, "system", lambda: "Linux")
        monkeypatch.setattr(os.path, "exists", lambda p: p == "/usr/bin/chromium")
        assert _default_chrome_path() == "/usr/bin/chromium"

    def test_default_chrome_path_linux_fallback(self, monkeypatch):
        monkeypatch.delenv("CHROME_PATH", raising=False)
        monkeypatch.setattr(platform, "system", lambda: "Linux")
        monkeypatch.setattr(os.path, "exists", lambda p: False)
        assert _default_chrome_path() == "google-chrome"

    def test_state_dir_and_cache_dir_use_xdg_and_create_dirs(self, monkeypatch, tmp_path):
        monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
        monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))

        state_path = _state_dir("user_data")
        cache_path = _cache_dir("downloads")

        assert state_path == str(tmp_path / "state" / "agent-skills" / "teams-headless" / "user_data")
        assert cache_path == str(tmp_path / "cache" / "agent-skills" / "teams-headless" / "downloads")
        assert os.path.isdir(state_path)
        assert os.path.isdir(cache_path)


def _noop_sleep(monkeypatch):
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())


def _make_locator(count=0, inner_text="", inner_html="", attributes=None, all_items=None):
    attrs = attributes or {}
    loc = MagicMock()
    loc.count = AsyncMock(return_value=count)
    loc.click = AsyncMock()
    loc.fill = AsyncMock()
    loc.inner_text = AsyncMock(return_value=inner_text)
    loc.inner_html = AsyncMock(return_value=inner_html)
    loc.get_attribute = AsyncMock(side_effect=lambda name: attrs.get(name))
    loc.all = AsyncMock(return_value=all_items if all_items is not None else [])
    loc.first = loc
    loc.last = loc
    return loc


class TestTeamsClientLifecycle:
    async def test_context_manager_launches_and_closes(self, monkeypatch, tmp_path):
        context = MagicMock()
        context.close = AsyncMock()

        pw = MagicMock()
        pw.chromium.launch_persistent_context = AsyncMock(return_value=context)
        pw.stop = AsyncMock()

        launcher = MagicMock()
        launcher.start = AsyncMock(return_value=pw)

        monkeypatch.setattr(teams_client, "async_playwright", lambda: launcher)
        monkeypatch.setattr(teams_client, "USER_DATA_DIR", str(tmp_path / "ud"))
        monkeypatch.setattr(teams_client, "CHROME_PATH", "/opt/example/chrome")

        async with TeamsClient(headless=False) as client:
            assert client.context is context

        pw.chromium.launch_persistent_context.assert_awaited_once_with(
            user_data_dir=str(tmp_path / "ud"),
            executable_path="/opt/example/chrome",
            headless=False,
            viewport={"width": 1280, "height": 900},
        )
        context.close.assert_awaited_once()
        pw.stop.assert_awaited_once()

    async def test_methods_guard_uninitialized_context(self):
        client = TeamsClient()
        assert await client.is_logged_in() is False

        with pytest.raises(RuntimeError, match="Client not initialized"):
            await client.get_messages()

        with pytest.raises(RuntimeError, match="Client not initialized"):
            await client.get_meeting_recap("Weekly Sync")


class TestIsLoggedIn:
    async def test_returns_true_when_shell_selector_found(self, monkeypatch):
        _noop_sleep(monkeypatch)
        page = MagicMock()
        page.goto = AsyncMock()
        page.evaluate = AsyncMock()
        page.wait_for_selector = AsyncMock(return_value=object())

        client = TeamsClient()
        client.context = MagicMock(pages=[page])

        assert await client.is_logged_in() is True
        page.goto.assert_awaited_once_with("https://teams.microsoft.com/v2/")
        page.wait_for_selector.assert_awaited_once()

    async def test_returns_false_when_selector_times_out(self, monkeypatch):
        _noop_sleep(monkeypatch)
        page = MagicMock()
        page.goto = AsyncMock()
        page.evaluate = AsyncMock()
        page.wait_for_selector = AsyncMock(side_effect=TimeoutError("not logged in"))

        client = TeamsClient()
        client.context = MagicMock(pages=[page])

        assert await client.is_logged_in() is False


class TestSearchAndSelect:
    async def test_clicks_top_hit_and_waits_for_message_body(self, monkeypatch):
        _noop_sleep(monkeypatch)
        search_input = _make_locator()
        suggestion = _make_locator(count=1)
        top_hits = MagicMock()
        top_hits.locator = MagicMock(return_value=suggestion)

        frame = MagicMock()
        frame.locator = MagicMock(return_value=_make_locator(count=1))

        page = MagicMock()
        page.frames = [frame]

        def page_locator(selector):
            if selector == 'input[data-tid="AUTOSUGGEST_INPUT"]':
                return search_input
            if selector == 'div[data-tid="AUTOSUGGEST_GROUP_TOPHITS"]':
                return top_hits
            return _make_locator()

        page.locator = MagicMock(side_effect=page_locator)

        client = TeamsClient()
        await client._search_and_select(page, "Platform Standup")

        search_input.click.assert_awaited_once()
        search_input.fill.assert_awaited_once_with("Platform Standup")
        suggestion.click.assert_awaited_once()

    async def test_falls_back_to_listbox_option_when_no_top_hits(self, monkeypatch):
        _noop_sleep(monkeypatch)
        search_input = _make_locator()
        empty_suggestion = _make_locator(count=0)
        top_hits = MagicMock()
        top_hits.locator = MagicMock(return_value=empty_suggestion)
        fallback_option = _make_locator(count=1)

        frame = MagicMock()
        frame.locator = MagicMock(return_value=_make_locator(count=1))

        page = MagicMock()
        page.frames = [frame]

        def page_locator(selector):
            if selector == 'input[data-tid="AUTOSUGGEST_INPUT"]':
                return search_input
            if selector == 'div[data-tid="AUTOSUGGEST_GROUP_TOPHITS"]':
                return top_hits
            if selector == 'div[role="listbox"] div[role="option"]':
                return fallback_option
            return _make_locator()

        page.locator = MagicMock(side_effect=page_locator)

        client = TeamsClient()
        await client._search_and_select(page, "Release Sync")

        empty_suggestion.click.assert_not_awaited()
        fallback_option.click.assert_awaited_once()


def _make_message_element(author=None, datetime_attr=None, time_text="", body_html=None):
    el = MagicMock()

    def el_locator(selector):
        if selector == 'span[data-tid="message-author-name"]':
            return _make_locator(count=1 if author is not None else 0, inner_text=author or "")
        if selector == 'time[datetime]':
            has_ts = datetime_attr is not None or bool(time_text)
            attrs = {"datetime": datetime_attr} if datetime_attr is not None else {}
            return _make_locator(count=1 if has_ts else 0, inner_text=time_text, attributes=attrs)
        if selector == 'div[data-tid="chat-pane-message"], div[data-message-content]':
            return _make_locator(count=1 if body_html is not None else 0, inner_html=body_html or "")
        return _make_locator()

    el.locator = MagicMock(side_effect=el_locator)
    return el


class TestGetMessages:
    async def test_extracts_limited_messages_with_images_and_fallbacks(self, monkeypatch):
        _noop_sleep(monkeypatch)
        elements = [
            _make_message_element(
                author="Older Author",
                datetime_attr="2026-01-15T08:00:00Z",
                body_html="<p>Old message</p>",
            ),
            _make_message_element(
                author="Alice Example",
                datetime_attr="2026-01-15T09:00:00Z",
                body_html='<p>Check <img src="https://cdn.example.com/a.png" alt="Plot" /></p>',
            ),
            _make_message_element(
                author=None,
                datetime_attr=None,
                time_text="09:05 AM",
                body_html="<p>Anonymous follow-up</p>",
            ),
        ]

        frame = MagicMock()
        frame.locator = MagicMock(return_value=_make_locator(all_items=elements))

        page = MagicMock()
        page.goto = AsyncMock()
        page.evaluate = AsyncMock()
        page.frames = [frame]

        client = TeamsClient()
        client.context = MagicMock(pages=[page])
        client._search_and_select = AsyncMock()

        msgs = await client.get_messages(target_name="Engineering Chat", limit=2)

        client._search_and_select.assert_awaited_once_with(page, "Engineering Chat")
        assert len(msgs) == 2
        assert msgs[0].author == "Alice Example"
        assert msgs[0].timestamp == "2026-01-15T09:00:00Z"
        assert msgs[0].images == [
            ImageMetadata(alt="Plot", src="https://cdn.example.com/a.png")
        ]
        assert msgs[1].author == "Unknown"
        assert msgs[1].timestamp == "09:05 AM"
        assert msgs[1].body == "Anonymous follow-up"

    async def test_skips_search_when_target_name_is_none(self, monkeypatch):
        _noop_sleep(monkeypatch)
        frame = MagicMock()
        frame.locator = MagicMock(return_value=_make_locator(all_items=[]))

        page = MagicMock()
        page.goto = AsyncMock()
        page.evaluate = AsyncMock()
        page.frames = [frame]

        client = TeamsClient()
        client.context = MagicMock(pages=[page])
        client._search_and_select = AsyncMock()

        msgs = await client.get_messages(target_name=None)
        assert msgs == []
        client._search_and_select.assert_not_awaited()


class TestGetMeetingRecap:
    async def test_extracts_transcript_segments_from_frame(self, monkeypatch):
        _noop_sleep(monkeypatch)
        recap_btn = _make_locator(count=1)
        transcript_tab = _make_locator(count=1)

        frame = MagicMock()
        frame.evaluate = AsyncMock(
            return_value=["Alice: Welcome everyone.", "Bob: Let us review the roadmap."]
        )

        page = MagicMock()
        page.goto = AsyncMock()
        page.evaluate = AsyncMock()
        page.frames = [frame]

        def page_locator(selector):
            if selector == 'button:has-text("View recap")':
                return recap_btn
            if "Transcript" in selector:
                return transcript_tab
            return _make_locator()

        page.locator = MagicMock(side_effect=page_locator)

        client = TeamsClient()
        client.context = MagicMock(pages=[page])
        client._search_and_select = AsyncMock()

        result = await client.get_meeting_recap("Roadmap Review")

        client._search_and_select.assert_awaited_once_with(page, "Roadmap Review")
        recap_btn.click.assert_awaited_once()
        transcript_tab.click.assert_awaited_once()
        assert result == [
            TeamsMessage(
                author="Transcript",
                body="Alice: Welcome everyone.\nBob: Let us review the roadmap.",
            )
        ]

    async def test_falls_back_to_main_area_text_when_no_transcript_segments(self, monkeypatch):
        _noop_sleep(monkeypatch)
        recap_btn = _make_locator(count=1)
        transcript_tab = _make_locator(count=0)
        main_area = _make_locator(count=1, inner_text="AI Summary: Ship v2 next week.")

        frame = MagicMock()
        frame.evaluate = AsyncMock(return_value=[])

        page = MagicMock()
        page.goto = AsyncMock()
        page.evaluate = AsyncMock()
        page.frames = [frame]

        def page_locator(selector):
            if selector == 'button:has-text("View recap")':
                return recap_btn
            if "Transcript" in selector:
                return transcript_tab
            if selector == 'div[data-tid="app-layout-area--main"]':
                return main_area
            return _make_locator()

        page.locator = MagicMock(side_effect=page_locator)

        client = TeamsClient()
        client.context = MagicMock(pages=[page])
        client._search_and_select = AsyncMock()

        result = await client.get_meeting_recap("Sprint Review")
        transcript_tab.click.assert_not_awaited()
        assert result == [
            TeamsMessage(author="Recap Fallback", body="AI Summary: Ship v2 next week.")
        ]

    async def test_returns_empty_list_when_recap_button_fails(self, monkeypatch):
        _noop_sleep(monkeypatch)
        recap_btn = _make_locator(count=1)
        recap_btn.click = AsyncMock(side_effect=RuntimeError("No recap button"))

        page = MagicMock()
        page.goto = AsyncMock()
        page.evaluate = AsyncMock()
        page.frames = []
        page.locator = MagicMock(return_value=recap_btn)

        client = TeamsClient()
        client.context = MagicMock(pages=[page])
        client._search_and_select = AsyncMock()

        assert await client.get_meeting_recap("Ad-hoc Call") == []
