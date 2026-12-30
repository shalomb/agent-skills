import json
import sys

import pytest

from src import scanner
from src.models import EmailMessage, SearchCriteria


class _FakeOutlookClient:
    """Offline stand-in for OutlookClient used by scanner.py."""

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

    async def search(self, criteria: SearchCriteria, limit: int = 5):
        self.search_calls.append({"criteria": criteria, "limit": limit})
        return self.results


async def test_scanner_missing_query_exits_with_usage(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["scanner.py"])
    with pytest.raises(SystemExit) as exc:
        await scanner.main()
    assert exc.value.code == 1
    assert "Usage: python scanner.py '<query>' [limit]" in capsys.readouterr().out


async def test_scanner_default_limit_and_json_output(monkeypatch, capsys):
    msg = EmailMessage(
        id="scan-1",
        subject="Invoice #42",
        sender="billing@example.com",
        body="Amount due: $100",
    )
    fake_client = _FakeOutlookClient([msg])
    monkeypatch.setattr(scanner, "OutlookClient", fake_client.factory)
    monkeypatch.setattr(sys, "argv", ["scanner.py", "invoice"])

    await scanner.main()

    assert fake_client.init_kwargs == {"headless": True}
    assert fake_client.search_calls == [
        {"criteria": SearchCriteria(query="invoice"), "limit": 5}
    ]
    parsed = json.loads(capsys.readouterr().out)
    assert len(parsed) == 1
    assert parsed[0]["id"] == "scan-1"
    assert parsed[0]["subject"] == "Invoice #42"
    assert parsed[0]["sender"] == "billing@example.com"


async def test_scanner_custom_limit(monkeypatch, capsys):
    fake_client = _FakeOutlookClient([])
    monkeypatch.setattr(scanner, "OutlookClient", fake_client.factory)
    monkeypatch.setattr(sys, "argv", ["scanner.py", "from:alice@example.com", "10"])

    await scanner.main()

    assert fake_client.init_kwargs == {"headless": True}
    assert fake_client.search_calls == [
        {"criteria": SearchCriteria(query="from:alice@example.com"), "limit": 10}
    ]
    assert json.loads(capsys.readouterr().out) == []


async def test_scanner_invalid_limit_raises_value_error(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["scanner.py", "invoice", "not-an-int"])
    with pytest.raises(ValueError):
        await scanner.main()
