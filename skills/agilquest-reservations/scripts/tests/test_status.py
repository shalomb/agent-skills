"""Unit tests for agilquest_reservations.lib.status.

Fast and hermetic — pure offline calendar and status rendering.
"""

from datetime import datetime, timedelta, timezone

from agilquest_reservations.lib import status


class TestDateParsingAndIndexing:

    def test_parse_start_date_extracts_calendar_date(self):
        parsed = status._parse_start_date("September 02, 2026 - 08:51 AM GMT+2")
        assert parsed == datetime(2026, 9, 2)

    def test_parse_start_date_returns_none_for_invalid_input(self):
        assert status._parse_start_date("") is None
        assert status._parse_start_date("not a date") is None
        assert status._parse_start_date("Notamonth 99, 2026 - 09:00 AM") is None

    def test_index_by_date_keeps_first_match_and_skips_invalid(self):
        reservations = [
            {"id": "1", "start": "September 02, 2026 - 09:00 AM GMT+0", "status": "Checked In"},
            {"id": "2", "start": "September 02, 2026 - 01:00 PM GMT+0", "status": "Cancelled"},
            {"id": "3", "start": "bad-date", "status": "Awaiting Check In"},
            {"id": "4", "start": "September 05, 2026 - 09:00 AM GMT+0", "status": "Awaiting Check In"},
        ]

        indexed = status.index_by_date(reservations)

        assert set(indexed.keys()) == {"2026-09-02", "2026-09-05"}
        assert indexed["2026-09-02"]["id"] == "1"
        assert indexed["2026-09-05"]["id"] == "4"


class TestHumanizeAge:

    def test_formats_seconds_minutes_hours_and_days(self):
        assert status._humanize_age(timedelta(seconds=42)) == "42s"
        assert status._humanize_age(timedelta(minutes=15)) == "15m"
        assert status._humanize_age(timedelta(hours=5)) == "5h"
        assert status._humanize_age(timedelta(hours=47)) == "47h"
        assert status._humanize_age(timedelta(hours=48)) == "2d"
        assert status._humanize_age(timedelta(days=5)) == "5d"


class TestRenderStatus:

    def test_render_status_when_cache_is_none(self):
        rendered = status.render_status(None)

        assert "No cached reservation data yet." in rendered
        assert "`aq checkin`" in rendered

    def test_render_status_fresh_cache_with_glyphs_and_today_bracket(self):
        today = datetime(2026, 9, 2, 10, 0)
        fresh_ts = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
        cache_data = {
            "fetched_at": fresh_ts,
            "reservations": [
                {
                    "id": "101",
                    "asset": "DESK-A",
                    "start": "September 02, 2026 - 09:00 AM GMT+0",
                    "status": "Checked In",
                },
                {
                    "id": "102",
                    "asset": "DESK-B",
                    "start": "September 03, 2026 - 09:00 AM GMT+0",
                    "status": "Awaiting Check In",
                },
                {
                    "id": "103",
                    "asset": "DESK-C",
                    "start": "September 04, 2026 - 09:00 AM GMT+0",
                    "status": "Cancelled",
                },
                {
                    "id": "104",
                    "asset": "DESK-D",
                    "start": "September 05, 2026 - 09:00 AM GMT+0",
                    "status": "Pending",
                },
                {
                    "id": "105",
                    "asset": "DESK-E",
                    "start": "September 25, 2026 - 09:00 AM GMT+0",
                    "status": "Awaiting Check In",
                },
            ],
        }

        rendered = status.render_status(cache_data, days_ahead=14, today=today)

        assert "Today (Wed 02 Sep 2026): Checked In (DESK-A, id 101)" in rendered
        assert "(cache updated " in rendered
        assert "⚠" not in rendered
        assert "September 2026" in rendered
        assert "[ 2]" in rendered
        assert " 3b " in rendered
        assert " 4x " in rendered
        assert " 5? " in rendered
        # Day 25 is outside the 14-day window (Sep 2..Sep 15), so no glyph.
        assert "25b " not in rendered

    def test_render_status_warns_when_cache_is_stale(self):
        today = datetime(2026, 9, 2, 10, 0)
        stale_ts = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
        cache_data = {"fetched_at": stale_ts, "reservations": []}

        rendered = status.render_status(cache_data, days_ahead=7, today=today)

        assert "Today (Wed 02 Sep 2026): no reservation" in rendered
        assert "⚠ cache is 25h old" in rendered

    def test_render_status_handles_invalid_timestamp_and_year_rollover(self):
        today = datetime(2026, 12, 28, 9, 0)
        cache_data = {"fetched_at": "corrupt-timestamp", "reservations": []}

        rendered = status.render_status(cache_data, days_ahead=10, today=today)

        assert "⚠ cache is unknown old" in rendered
        assert "December 2026" in rendered
        assert "January 2027" in rendered
