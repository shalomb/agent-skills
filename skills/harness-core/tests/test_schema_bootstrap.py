"""Behaviour of scripts/schema_bootstrap.py with an injected fetcher (no network)."""

import schema_bootstrap as sb

SCHEMAS = {"a.json": "https://x/a.json", "b.yaml": "https://x/b.yaml"}


def fake_fetch_factory(calls, fail=()):
    def fetch(url):
        calls.append(url)
        if url in fail:
            raise OSError("boom")
        return url.encode()
    return fetch


def test_downloads_every_schema_into_a_new_directory(tmp_path):
    calls = []
    target = tmp_path / "nested" / "schemas"
    failed = sb.ensure_schemas(target, SCHEMAS, fetch=fake_fetch_factory(calls))
    assert failed == []
    assert (target / "a.json").read_bytes() == b"https://x/a.json"
    assert calls == list(SCHEMAS.values())


def test_cached_files_are_not_fetched_again(tmp_path):
    (tmp_path / "a.json").write_text("cached")
    calls = []
    sb.ensure_schemas(tmp_path, SCHEMAS, fetch=fake_fetch_factory(calls))
    assert calls == ["https://x/b.yaml"]
    assert (tmp_path / "a.json").read_text() == "cached"


def test_empty_cache_file_is_refetched(tmp_path):
    (tmp_path / "a.json").write_text("")
    calls = []
    sb.ensure_schemas(tmp_path, {"a.json": "https://x/a.json"}, fetch=fake_fetch_factory(calls))
    assert calls == ["https://x/a.json"]


def test_force_overwrites_cache(tmp_path):
    (tmp_path / "a.json").write_text("old")
    sb.ensure_schemas(tmp_path, {"a.json": "u"}, force=True, fetch=fake_fetch_factory([]))
    assert (tmp_path / "a.json").read_bytes() == b"u"


def test_failures_are_reported_not_raised(tmp_path, capsys):
    failed = sb.ensure_schemas(tmp_path, SCHEMAS, fetch=fake_fetch_factory([], fail={"https://x/a.json"}))
    assert failed == ["a.json"]
    assert not (tmp_path / "a.json").exists()
    assert (tmp_path / "b.yaml").exists()
    assert "Failed to download a.json" in capsys.readouterr().err


def test_run_cli_passes_force_flag(tmp_path, monkeypatch, capsys):
    seen = {}
    monkeypatch.setattr(sb, "ensure_schemas", lambda d, s, force=False: seen.update(force=force))
    assert sb.run_cli(tmp_path, SCHEMAS, "done!", argv=["--force"]) == 0
    assert seen["force"] is True and "done!" in capsys.readouterr().out
    sb.run_cli(tmp_path, SCHEMAS, "done!", argv=[])
    assert seen["force"] is False
