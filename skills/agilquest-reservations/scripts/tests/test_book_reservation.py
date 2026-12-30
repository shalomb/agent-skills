"""Unit tests for agilquest_reservations.book_reservation.

Fast and hermetic — mocks Playwright and agilquest helpers, no Chrome, no network.
"""

import json
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta

import pytest

from agilquest_reservations import book_reservation


class _DummyBrowser:
    def __init__(self):
        self.closed = False
        self.page = object()

    def new_page(self):
        return self.page

    def close(self):
        self.closed = True


def _patch_playwright(monkeypatch, browser):
    @contextmanager
    def fake_sync_playwright():
        yield object()

    monkeypatch.setattr(book_reservation, "sync_playwright", fake_sync_playwright)
    monkeypatch.setattr(book_reservation, "launch_headless", lambda p: browser)


class TestDateHelpers:

    def test_parse_date_absolute(self):
        assert book_reservation.parse_date("2026-07-06") == datetime(2026, 7, 6)

    def test_parse_date_relative_and_prestage_offset(self):
        normal = book_reservation.parse_date("+7", prestage=False)
        prestaged = book_reservation.parse_date("+7", prestage=True)

        assert (prestaged.date() - normal.date()) == timedelta(days=1)

    @pytest.mark.parametrize(
        ("dt", "expected"),
        [
            (datetime(2026, 7, 1), "Wed 1st Jul, 2026"),
            (datetime(2026, 7, 2), "Thu 2nd Jul, 2026"),
            (datetime(2026, 7, 3), "Fri 3rd Jul, 2026"),
            (datetime(2026, 7, 4), "Sat 4th Jul, 2026"),
            (datetime(2026, 7, 11), "Sat 11th Jul, 2026"),
            (datetime(2026, 7, 12), "Sun 12th Jul, 2026"),
            (datetime(2026, 7, 13), "Mon 13th Jul, 2026"),
            (datetime(2026, 7, 21), "Tue 21st Jul, 2026"),
            (datetime(2026, 7, 22), "Wed 22nd Jul, 2026"),
            (datetime(2026, 7, 23), "Thu 23rd Jul, 2026"),
        ],
    )
    def test_humanize_date_ordinals(self, dt, expected):
        assert book_reservation.humanize_date(dt) == expected

    def test_trigger_reauth_logs_hint(self, capsys):
        book_reservation.trigger_reauth()
        assert "aq setup-auth" in capsys.readouterr().err


class TestBookWithFallbacks:

    def test_raises_and_closes_browser_on_auth_failure(self, monkeypatch, capsys):
        browser = _DummyBrowser()
        _patch_playwright(monkeypatch, browser)
        monkeypatch.setattr(book_reservation, "verify_auth", lambda page, context=None: False)

        with pytest.raises(RuntimeError, match="Session invalid"):
            book_reservation.book_with_fallbacks(
                ["343"], datetime(2026, 7, 6), "09:00 AM", "05:00 PM", False
            )

        assert browser.closed is True
        assert "aq setup-auth" in capsys.readouterr().err

    def test_returns_already_exists_without_staging(self, monkeypatch):
        browser = _DummyBrowser()
        _patch_playwright(monkeypatch, browser)
        monkeypatch.setattr(book_reservation, "verify_auth", lambda page, context=None: True)
        monkeypatch.setattr(book_reservation, "get_reservations", lambda page: [{"id": "777"}])
        monkeypatch.setattr(
            book_reservation,
            "find_existing",
            lambda resv, asset_id, target: {"id": "777"} if asset_id == "343" else None,
        )
        monkeypatch.setattr(
            book_reservation,
            "stage",
            lambda *a, **k: pytest.fail("stage should not be called when already booked"),
        )

        result = book_reservation.book_with_fallbacks(
            ["343", "257"], datetime(2026, 7, 6), "09:00 AM", "05:00 PM", False
        )

        assert result["status"] == "already_exists"
        assert result["asset_id"] == "343"
        assert result["reservation_id"] == "777"
        assert browser.closed is True

    def test_falls_back_to_next_asset_when_first_unavailable(self, monkeypatch):
        browser = _DummyBrowser()
        _patch_playwright(monkeypatch, browser)
        monkeypatch.setattr(book_reservation, "verify_auth", lambda page, context=None: True)
        monkeypatch.setattr(book_reservation, "get_reservations", lambda page: [])
        monkeypatch.setattr(book_reservation, "find_existing", lambda *a: None)
        monkeypatch.setattr(book_reservation, "stage", lambda page, asset_id, *a: f"when-{asset_id}")

        def fake_submit(page, asset_id, target_str, when_value, start_time, end_time):
            if asset_id == "343":
                return {"status": "asset_unavailable", "asset_id": "343"}
            return {
                "status": "success",
                "asset_id": asset_id,
                "target_date": target_str,
                "reservation_id": "888",
            }

        monkeypatch.setattr(book_reservation, "submit_with_retries", fake_submit)

        result = book_reservation.book_with_fallbacks(
            ["343", "257"], datetime(2026, 7, 6), "09:00 AM", "05:00 PM", False
        )

        assert result["status"] == "success"
        assert result["asset_id"] == "257"
        assert browser.closed is True

    def test_returns_all_unavailable_after_stage_error_and_unavailable(self, monkeypatch):
        browser = _DummyBrowser()
        _patch_playwright(monkeypatch, browser)
        monkeypatch.setattr(book_reservation, "verify_auth", lambda page, context=None: True)
        monkeypatch.setattr(book_reservation, "get_reservations", lambda page: [])
        monkeypatch.setattr(book_reservation, "find_existing", lambda *a: None)

        def fake_stage(page, asset_id, *a):
            if asset_id == "343":
                raise RuntimeError("form element missing")
            return "when-257"

        monkeypatch.setattr(book_reservation, "stage", fake_stage)
        monkeypatch.setattr(
            book_reservation,
            "submit_with_retries",
            lambda page, asset_id, *a: {"status": "asset_unavailable", "asset_id": asset_id},
        )

        result = book_reservation.book_with_fallbacks(
            ["343", "257"], datetime(2026, 7, 6), "09:00 AM", "05:00 PM", False
        )

        assert result["status"] == "all_unavailable"
        assert len(result["assets_tried"]) == 2
        assert result["assets_tried"][0]["status"] == "stage_error"
        assert result["assets_tried"][1]["status"] == "asset_unavailable"

    def test_stage_auth_required_and_booking_window_closed_abort_immediately(self, monkeypatch):
        browser = _DummyBrowser()
        _patch_playwright(monkeypatch, browser)
        monkeypatch.setattr(book_reservation, "verify_auth", lambda page, context=None: True)
        monkeypatch.setattr(book_reservation, "get_reservations", lambda page: [])
        monkeypatch.setattr(book_reservation, "find_existing", lambda *a: None)

        monkeypatch.setattr(
            book_reservation,
            "stage",
            lambda *a: (_ for _ in ()).throw(RuntimeError("auth_required")),
        )
        with pytest.raises(RuntimeError, match="Session expired mid-run"):
            book_reservation.book_with_fallbacks(
                ["343", "257"], datetime(2026, 7, 6), "09:00 AM", "05:00 PM", False
            )

        monkeypatch.setattr(
            book_reservation,
            "stage",
            lambda *a: (_ for _ in ()).throw(RuntimeError("booking_window_closed: too early")),
        )
        with pytest.raises(RuntimeError, match="booking_window_closed:"):
            book_reservation.book_with_fallbacks(
                ["343", "257"], datetime(2026, 7, 6), "09:00 AM", "05:00 PM", False
            )

    def test_prestage_sleeps_until_fire_time_for_first_asset_only(self, monkeypatch):
        browser = _DummyBrowser()
        _patch_playwright(monkeypatch, browser)
        monkeypatch.setattr(book_reservation, "verify_auth", lambda page, context=None: True)
        monkeypatch.setattr(book_reservation, "get_reservations", lambda page: [])
        monkeypatch.setattr(book_reservation, "find_existing", lambda *a: None)
        monkeypatch.setattr(book_reservation, "stage", lambda *a: "when")

        class FakeDatetime(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 7, 5, 23, 59, 50)

        slept = []
        monkeypatch.setattr(book_reservation, "datetime", FakeDatetime)
        monkeypatch.setattr(book_reservation.time, "sleep", lambda s: slept.append(s))
        monkeypatch.setattr(
            book_reservation,
            "submit_with_retries",
            lambda page, asset_id, *a: (
                {"status": "asset_unavailable", "asset_id": asset_id}
                if asset_id == "343"
                else {"status": "success", "asset_id": asset_id}
            ),
        )

        result = book_reservation.book_with_fallbacks(
            ["343", "257"], datetime(2026, 7, 6), "09:00 AM", "05:00 PM", True
        )

        assert result["status"] == "success"
        assert slept == [8.0]


class TestMainExitCodes:

    def test_main_exits_zero_on_booking_window_closed(self, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["book_reservation.py", "--date", "2026-07-06"])
        monkeypatch.setattr(
            book_reservation,
            "book_with_fallbacks",
            lambda **kw: (_ for _ in ()).throw(RuntimeError("booking_window_closed: not open")),
        )

        with pytest.raises(SystemExit) as exc:
            book_reservation.main()

        assert exc.value.code == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["status"] == "booking_window_closed"

    def test_main_exits_one_on_all_unavailable(self, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["book_reservation.py", "--date", "2026-07-06"])
        monkeypatch.setattr(
            book_reservation,
            "book_with_fallbacks",
            lambda **kw: {"status": "all_unavailable", "message": "none free"},
        )

        with pytest.raises(SystemExit) as exc:
            book_reservation.main()

        assert exc.value.code == 1
        payload = json.loads(capsys.readouterr().out)
        assert payload["status"] == "all_unavailable"
