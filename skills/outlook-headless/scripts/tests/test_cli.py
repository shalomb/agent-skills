import json
import sys

import pytest

from src import cli
from src.models import EmailMessage, SearchCriteria


class _FakeOutlookClient:
    """Offline stand-in for OutlookClient that records init and search calls."""

    def __init__(self, results):
        self.results = results
        self.init_kwargs = None
        self.search_calls = []

    def factory(self, headless: bool = True):
        self.init_kwargs = {"headless": headless}
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return False

    async def search(
        self,
        criteria: SearchCriteria,
        limit: int = 5,
        list_only: bool = False,
        raw: bool = False,
        download_images: bool = False,
        expand_forwarded: bool = True,
    ):
        self.search_calls.append(
            {
                "criteria": criteria,
                "limit": limit,
                "list_only": list_only,
                "raw": raw,
                "download_images": download_images,
                "expand_forwarded": expand_forwarded,
            }
        )
        return self.results


async def test_cli_help_exits_cleanly(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["cli.py", "--help"])
    with pytest.raises(SystemExit) as exc:
        await cli.main()
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for flag in (
        "--from",
        "--to",
        "--subject",
        "--after",
        "--before",
        "--unread",
        "--folder",
        "--importance",
        "--limit",
        "--list-only",
        "--raw",
        "--download-images",
        "--no-expand-forwarded",
        "--show-ui",
    ):
        assert flag in out


async def test_cli_invalid_limit_exits_with_error(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["cli.py", "--limit", "not-a-number"])
    with pytest.raises(SystemExit) as exc:
        await cli.main()
    assert exc.value.code == 2
    assert "invalid int value" in capsys.readouterr().err


async def test_cli_defaults_and_json_output(monkeypatch, capsys):
    fake_msg = EmailMessage(
        id="msg-1",
        subject="Quarterly Café Update",
        sender="alice@example.com",
        to=["bob@example.com"],
        timestamp="2026-01-15 10:00",
        body="See attached summary.",
        is_read=False,
    )
    fake_client = _FakeOutlookClient([fake_msg])
    monkeypatch.setattr(cli, "OutlookClient", fake_client.factory)
    monkeypatch.setattr(sys, "argv", ["cli.py", "quarterly"])

    await cli.main()

    assert fake_client.init_kwargs == {"headless": True}
    assert len(fake_client.search_calls) == 1
    call = fake_client.search_calls[0]
    assert call["criteria"] == SearchCriteria(query="quarterly")
    assert call["limit"] == 5
    assert call["list_only"] is False
    assert call["raw"] is False
    assert call["download_images"] is False
    assert call["expand_forwarded"] is True

    stdout = capsys.readouterr().out
    assert "Café" in stdout  # ensure_ascii=False preserves Unicode
    parsed = json.loads(stdout)
    assert len(parsed) == 1
    assert parsed[0]["id"] == "msg-1"
    assert parsed[0]["sender"] == "alice@example.com"


async def test_cli_all_filter_and_mode_flags(monkeypatch, capsys):
    fake_client = _FakeOutlookClient([])
    monkeypatch.setattr(cli, "OutlookClient", fake_client.factory)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cli.py",
            "budget",
            "--from",
            "alice@example.com",
            "--to",
            "bob@example.com",
            "--subject",
            "Q1 Review",
            "--after",
            "2026-01-01",
            "--before",
            "2026-01-31",
            "--unread",
            "--folder",
            "Deleted Items",
            "--importance",
            "high",
            "--limit",
            "12",
            "--list-only",
            "--raw",
            "--download-images",
            "--no-expand-forwarded",
            "--show-ui",
        ],
    )

    await cli.main()

    assert fake_client.init_kwargs == {"headless": False}
    assert len(fake_client.search_calls) == 1
    call = fake_client.search_calls[0]
    assert call["criteria"] == SearchCriteria(
        query="budget",
        from_sender="alice@example.com",
        to_recipient="bob@example.com",
        subject="Q1 Review",
        after="2026-01-01",
        before="2026-01-31",
        unread_only=True,
        folder="Deleted Items",
        importance="high",
    )
    assert call["limit"] == 12
    assert call["list_only"] is True
    assert call["raw"] is True
    assert call["download_images"] is True
    assert call["expand_forwarded"] is False
    assert json.loads(capsys.readouterr().out) == []
