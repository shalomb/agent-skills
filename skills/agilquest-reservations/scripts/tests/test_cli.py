"""Unit tests for agilquest_reservations.cli.

Fast and hermetic — exercises argument parsing and all `aq` subcommands offline.
"""

import json
import sys
from contextlib import contextmanager
from datetime import datetime, timezone

import pytest

from agilquest_reservations import cli, ensure_reservation, setup_auth


class TestArgumentParser:

    def test_parses_all_subcommands_with_defaults_and_flags(self):
        parser = cli.build_parser()

        a_checkin = parser.parse_args(["checkin", "--skip-book", "--assets", "343"])
        assert a_checkin.command == "checkin"
        assert a_checkin.skip_book is True
        assert a_checkin.skip_checkin is False
        assert a_checkin.assets == "343"

        a_book = parser.parse_args(["book", "2026-07-06", "--prestage"])
        assert a_book.command == "book"
        assert a_book.date == "2026-07-06"
        assert a_book.prestage is True

        a_status = parser.parse_args(["status", "--days", "7"])
        assert a_status.command == "status"
        assert a_status.days == 7

        assert parser.parse_args(["setup-auth"]).command == "setup-auth"
        assert parser.parse_args(["ensure"]).command == "ensure"


class TestCmdStatus:

    def test_returns_zero_when_cache_exists(self, monkeypatch, capsys):
        cache_data = {
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "reservations": [],
        }
        monkeypatch.setattr(cli, "load_reservations", lambda: cache_data)

        args = cli.build_parser().parse_args(["status", "--days", "7"])
        rc = cli.cmd_status(args)

        out = capsys.readouterr().out
        assert rc == 0
        assert "Legend:" in out
        assert "[N]=today" in out

    def test_returns_one_when_cache_missing(self, monkeypatch, capsys):
        monkeypatch.setattr(cli, "load_reservations", lambda: None)

        args = cli.build_parser().parse_args(["status"])
        rc = cli.cmd_status(args)

        out = capsys.readouterr().out
        assert rc == 1
        assert "No cached reservation data yet." in out


class TestCmdBook:

    def test_returns_zero_on_success(self, monkeypatch, capsys):
        monkeypatch.setattr(
            cli,
            "book_with_fallbacks",
            lambda **kw: {"status": "success", "asset_id": "343", "target_date": "2026-07-06"},
        )

        args = cli.build_parser().parse_args(["book", "2026-07-06", "--assets", "343,257"])
        rc = cli.cmd_book(args)

        assert rc == 0
        assert json.loads(capsys.readouterr().out)["status"] == "success"

    def test_returns_zero_on_booking_window_closed_and_one_on_error(self, monkeypatch, capsys):
        monkeypatch.setattr(
            cli,
            "book_with_fallbacks",
            lambda **kw: (_ for _ in ()).throw(RuntimeError("booking_window_closed: too early")),
        )
        args = cli.build_parser().parse_args(["book", "2026-07-06"])
        assert cli.cmd_book(args) == 0
        assert json.loads(capsys.readouterr().out)["status"] == "booking_window_closed"

        monkeypatch.setattr(
            cli,
            "book_with_fallbacks",
            lambda **kw: (_ for _ in ()).throw(RuntimeError("unexpected boom")),
        )
        assert cli.cmd_book(args) == 1
        assert json.loads(capsys.readouterr().out)["status"] == "error"


class TestCmdCheckin:

    def test_checkin_books_ahead_when_needed(self, monkeypatch, capsys):
        monkeypatch.setattr(
            cli,
            "run_checkin_and_book",
            lambda args: {
                "checkin_result": {"status": "checked_in"},
                "book_result": None,
                "needs_booking": True,
            },
        )
        monkeypatch.setattr(
            cli,
            "book_ahead",
            lambda assets, start, end: {"status": "booked", "asset_id": "343"},
        )

        args = cli.build_parser().parse_args(["checkin"])
        rc = cli.cmd_checkin(args)

        assert rc == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["checkin"]["status"] == "checked_in"
        assert payload["book_ahead"]["status"] == "booked"

    def test_checkin_retries_after_reauth_and_fails_on_book_error(self, monkeypatch, capsys):
        outcomes = iter([
            None,
            {
                "checkin_result": {"status": "no_reservation_today"},
                "book_result": None,
                "needs_booking": True,
            },
        ])
        monkeypatch.setattr(cli, "run_checkin_and_book", lambda args: next(outcomes))
        monkeypatch.setattr(cli, "trigger_reauth_and_wait", lambda p: True)
        monkeypatch.setattr(
            cli,
            "book_ahead",
            lambda assets, start, end: {"status": "book_failed"},
        )

        @contextmanager
        def fake_sync_playwright():
            yield object()

        import playwright.sync_api as pw_sync

        monkeypatch.setattr(pw_sync, "sync_playwright", fake_sync_playwright)

        args = cli.build_parser().parse_args(["checkin"])
        assert cli.cmd_checkin(args) == 1


class TestCmdEnsureAndSetupAuth:

    def test_ensure_delegates_to_run_checks_and_report(self, monkeypatch):
        monkeypatch.setattr(
            ensure_reservation,
            "run_checks",
            lambda: {"status": "ok", "target_date": "2026-07-06", "reservation": {"id": "1"}},
        )
        monkeypatch.setattr(ensure_reservation, "report", lambda res: 0)

        args = cli.build_parser().parse_args(["ensure"])
        assert cli.cmd_ensure(args) == 0

    def test_ensure_retries_on_auth_required(self, monkeypatch):
        results = iter([
            {"status": "auth_required"},
            {"status": "ok", "target_date": "2026-07-06", "reservation": {"id": "1"}},
        ])
        monkeypatch.setattr(ensure_reservation, "run_checks", lambda: next(results))
        monkeypatch.setattr(ensure_reservation, "report", lambda res: 0)
        monkeypatch.setattr(cli, "trigger_reauth_and_wait", lambda p: True)

        @contextmanager
        def fake_sync_playwright():
            yield object()

        import playwright.sync_api as pw_sync

        monkeypatch.setattr(pw_sync, "sync_playwright", fake_sync_playwright)

        args = cli.build_parser().parse_args(["ensure"])
        assert cli.cmd_ensure(args) == 0

    def test_setup_auth_delegates_to_setup_auth_main(self, monkeypatch):
        called = []
        monkeypatch.setattr(setup_auth, "main", lambda: called.append(True))

        args = cli.build_parser().parse_args(["setup-auth"])
        assert cli.cmd_setup_auth(args) == 0
        assert called == [True]

    def test_main_exits_with_subcommand_return_code(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["aq", "status"])
        monkeypatch.setattr(cli, "load_reservations", lambda: None)

        with pytest.raises(SystemExit) as exc:
            cli.main()
        assert exc.value.code == 1
