"""Unit tests for agilquest_reservations.lib.logging.

Fast and hermetic — captures stdout/stderr via pytest capsys.
"""

import json

from agilquest_reservations.lib.logging import log_result


class TestLogResult:

    def test_success_prints_json_stdout_and_summary_stderr(self, capsys):
        payload = {
            "status": "success",
            "asset_id": "343",
            "target_date": "2026-07-06",
            "reservation_id": "98765",
            "message": "Booked successfully",
        }

        log_result(payload)
        captured = capsys.readouterr()

        assert json.loads(captured.out) == payload
        assert captured.err.strip() == "RESULT: success asset=343 date=2026-07-06 id=98765"

    def test_already_exists_uses_id_fallback_and_omits_message(self, capsys):
        payload = {
            "status": "already_exists",
            "id": "555",
            "message": "Already booked",
        }

        log_result(payload)
        captured = capsys.readouterr()

        assert json.loads(captured.out) == payload
        assert captured.err.strip() == "RESULT: already_exists id=555"

    def test_ok_status_omits_message(self, capsys):
        payload = {"status": "ok", "message": "All good"}

        log_result(payload)
        captured = capsys.readouterr()

        assert captured.err.strip() == "RESULT: ok"

    def test_error_includes_first_line_of_message_only(self, capsys):
        payload = {
            "status": "error",
            "asset_id": "257",
            "target_date": "2026-07-07",
            "message": "First failure line\nSecond detail line",
        }

        log_result(payload)
        captured = capsys.readouterr()

        assert json.loads(captured.out) == payload
        assert captured.err.strip() == (
            "RESULT: error asset=257 date=2026-07-07 — First failure line"
        )

    def test_missing_status_defaults_to_unknown(self, capsys):
        log_result({"message": "Unexpected payload"})
        captured = capsys.readouterr()

        assert captured.err.strip() == "RESULT: unknown — Unexpected payload"
