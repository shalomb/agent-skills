"""Unit tests for agilquest_reservations.lib.cache.

Fast and hermetic — uses tmp_path for state dir, no Chrome, no network.
"""

import json
from datetime import datetime, timezone

from agilquest_reservations.lib import cache


class TestReservationCache:

    def test_cache_path_uses_state_dir(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cache, "get_state_dir", lambda: tmp_path)

        assert cache.cache_path() == tmp_path / cache.CACHE_FILE

    def test_load_returns_none_when_cache_missing(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cache, "get_state_dir", lambda: tmp_path)

        assert cache.load_reservations() is None

    def test_save_and_load_round_trip(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cache, "get_state_dir", lambda: tmp_path)
        rows = [
            {
                "id": "1001",
                "asset": "DESK-101",
                "start": "September 02, 2026 - 09:00 AM GMT+0",
                "status": "Awaiting Check In",
            }
        ]

        cache.save_reservations(rows)
        loaded = cache.load_reservations()

        assert loaded is not None
        assert loaded["reservations"] == rows
        fetched_dt = datetime.fromisoformat(loaded["fetched_at"])
        assert fetched_dt.tzinfo == timezone.utc

    def test_load_returns_none_on_corrupt_json(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cache, "get_state_dir", lambda: tmp_path)
        (tmp_path / cache.CACHE_FILE).write_text("{not valid json")

        assert cache.load_reservations() is None

    def test_save_is_best_effort_on_write_failure(self, tmp_path, monkeypatch):
        missing_parent = tmp_path / "does-not-exist"
        monkeypatch.setattr(cache, "get_state_dir", lambda: missing_parent)

        # Must not raise even when the target directory does not exist.
        cache.save_reservations([{"id": "1"}])
        assert not (missing_parent / cache.CACHE_FILE).exists()

    def test_save_writes_valid_indented_json(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cache, "get_state_dir", lambda: tmp_path)

        cache.save_reservations([])
        raw = (tmp_path / cache.CACHE_FILE).read_text()
        parsed = json.loads(raw)
        assert parsed["reservations"] == []
        assert "fetched_at" in parsed
