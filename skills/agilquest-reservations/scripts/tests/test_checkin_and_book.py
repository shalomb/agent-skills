"""Unit tests for agilquest_reservations.checkin_and_book.

Fast and hermetic — mocks Playwright and agilquest helpers, no Chrome, no network.
"""

import argparse
import json
import sys
from contextlib import contextmanager

import pytest

from agilquest_reservations import checkin_and_book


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

    monkeypatch.setattr(checkin_and_book, "sync_playwright", fake_sync_playwright)
    monkeypatch.setattr(checkin_and_book, "launch_headless", lambda p: browser)


class TestRunCheckin:

    def test_no_reservation_today(self, monkeypatch):
        monkeypatch.setattr(checkin_and_book, "get_reservations", lambda page: [])
        monkeypatch.setattr(checkin_and_book, "find_today", lambda resv, today: None)

        result = checkin_and_book.run_checkin(object())
        assert result["status"] == "no_reservation_today"

    def test_already_checked_in_is_noop(self, monkeypatch):
        monkeypatch.setattr(checkin_and_book, "get_reservations", lambda page: [])
        monkeypatch.setattr(
            checkin_and_book,
            "find_today",
            lambda resv, today: {"id": "42", "status": "Checked In"},
        )

        result = checkin_and_book.run_checkin(object())
        assert result["status"] == "already_checked_in"
        assert result["reservation_id"] == "42"

    def test_missing_checkbox_returns_error(self, monkeypatch):
        monkeypatch.setattr(checkin_and_book, "get_reservations", lambda page: [])
        monkeypatch.setattr(
            checkin_and_book,
            "find_today",
            lambda resv, today: {"id": "43", "status": "Awaiting Check In"},
        )

        result = checkin_and_book.run_checkin(object())
        assert result["status"] == "error"
        assert result["reservation_id"] == "43"

    def test_delegates_to_check_in_when_awaiting_with_checkbox(self, monkeypatch):
        today_resv = {
            "id": "44",
            "status": "Awaiting Check In",
            "checkin_checkbox_id": "chk-44",
        }
        monkeypatch.setattr(checkin_and_book, "get_reservations", lambda page: [today_resv])
        monkeypatch.setattr(checkin_and_book, "find_today", lambda resv, today: today_resv)
        monkeypatch.setattr(
            checkin_and_book,
            "check_in",
            lambda page, resv: {"status": "checked_in", "reservation_id": resv["id"]},
        )

        result = checkin_and_book.run_checkin(object())
        assert result == {"status": "checked_in", "reservation_id": "44"}


class TestBookAhead:

    def test_check_book_ahead_needed_returns_existing_when_found(self, monkeypatch):
        monkeypatch.setattr(checkin_and_book, "get_reservations", lambda page: [{"id": "90"}])
        monkeypatch.setattr(
            checkin_and_book,
            "find_existing",
            lambda resv, asset_id, target: {"id": "90"} if asset_id == "257" else None,
        )

        result = checkin_and_book.check_book_ahead_needed(object(), "343, 257")
        assert result is not None
        assert result["status"] == "already_exists"
        assert result["asset_id"] == "257"
        assert result["reservation_id"] == "90"

    def test_check_book_ahead_needed_returns_none_when_missing(self, monkeypatch):
        monkeypatch.setattr(checkin_and_book, "get_reservations", lambda page: [])
        monkeypatch.setattr(checkin_and_book, "find_existing", lambda *a: None)

        assert checkin_and_book.check_book_ahead_needed(object(), "343,257") is None

    def test_book_ahead_maps_success_to_booked_and_failure_to_book_failed(self, monkeypatch):
        monkeypatch.setattr(
            checkin_and_book,
            "book_with_fallbacks",
            lambda **kw: {"status": "success", "asset_id": "343"},
        )
        ok = checkin_and_book.book_ahead("343,257", "09:00 AM", "05:00 PM")
        assert ok["status"] == "booked"

        monkeypatch.setattr(
            checkin_and_book,
            "book_with_fallbacks",
            lambda **kw: {"status": "all_unavailable"},
        )
        failed = checkin_and_book.book_ahead("343,257", "09:00 AM", "05:00 PM")
        assert failed["status"] == "book_failed"


class TestRunCheckinAndBook:

    def test_returns_none_when_auth_fails(self, monkeypatch):
        browser = _DummyBrowser()
        _patch_playwright(monkeypatch, browser)
        monkeypatch.setattr(checkin_and_book, "verify_auth", lambda page, context=None: False)

        args = argparse.Namespace(skip_checkin=False, skip_book=False, assets="343")
        assert checkin_and_book.run_checkin_and_book(args) is None
        assert browser.closed is True

    def test_runs_both_steps_and_respects_skip_flags(self, monkeypatch):
        browser = _DummyBrowser()
        _patch_playwright(monkeypatch, browser)
        monkeypatch.setattr(checkin_and_book, "verify_auth", lambda page, context=None: True)
        monkeypatch.setattr(
            checkin_and_book, "run_checkin", lambda page: {"status": "checked_in"}
        )
        monkeypatch.setattr(
            checkin_and_book, "check_book_ahead_needed", lambda page, assets: None
        )

        args = argparse.Namespace(skip_checkin=False, skip_book=False, assets="343")
        outcome = checkin_and_book.run_checkin_and_book(args)
        assert outcome == {
            "checkin_result": {"status": "checked_in"},
            "book_result": None,
            "needs_booking": True,
        }

        skip_args = argparse.Namespace(skip_checkin=True, skip_book=True, assets="343")
        skipped = checkin_and_book.run_checkin_and_book(skip_args)
        assert skipped == {
            "checkin_result": None,
            "book_result": None,
            "needs_booking": False,
        }


class TestMainWorkflow:

    def test_main_reauths_and_books_when_needed(self, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["checkin_and_book.py"])
        calls = iter([
            None,
            {"checkin_result": {"status": "checked_in"}, "book_result": None, "needs_booking": True},
        ])
        monkeypatch.setattr(checkin_and_book, "run_checkin_and_book", lambda args: next(calls))

        @contextmanager
        def fake_sync_playwright():
            yield object()

        monkeypatch.setattr(checkin_and_book, "sync_playwright", fake_sync_playwright)
        monkeypatch.setattr(checkin_and_book, "trigger_reauth_and_wait", lambda p: True)
        monkeypatch.setattr(
            checkin_and_book,
            "book_ahead",
            lambda assets, start, end: {"status": "booked", "asset_id": "343"},
        )

        with pytest.raises(SystemExit) as exc:
            checkin_and_book.main()

        assert exc.value.code == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["status"] == "ok"
        assert payload["book_ahead"]["status"] == "booked"

    def test_main_exits_one_when_reauth_fails(self, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["checkin_and_book.py"])
        monkeypatch.setattr(checkin_and_book, "run_checkin_and_book", lambda args: None)

        @contextmanager
        def fake_sync_playwright():
            yield object()

        monkeypatch.setattr(checkin_and_book, "sync_playwright", fake_sync_playwright)
        monkeypatch.setattr(checkin_and_book, "trigger_reauth_and_wait", lambda p: False)

        with pytest.raises(SystemExit) as exc:
            checkin_and_book.main()

        assert exc.value.code == 1
        payload = json.loads(capsys.readouterr().out)
        assert payload["status"] == "error"
