"""scripts/bootstrap_schemas.py wires the GitOps specs into harness-core (offline)."""

import bootstrap_schemas as bs

BASE = "https://raw.githubusercontent.com/api-evangelist/harness/main/openapi"
EXPECTED = {
    "harness-applications-api.yaml": f"{BASE}/harness-applications-api-openapi.yml",
    "harness-agents-api.yaml": f"{BASE}/harness-agents-api-openapi.yml",
}


class FakeResp:
    def __init__(self, body=b"openapi: 3.0.0\n"):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.body


def _stub(monkeypatch, tmp_path, fake):
    monkeypatch.setattr(bs, "SCHEMAS_DIR", tmp_path)
    monkeypatch.setattr(bs.schema_bootstrap.urllib.request, "urlopen", fake)


def test_schema_names_and_urls_are_preserved():
    assert bs.SCHEMAS == EXPECTED
    assert bs.SCHEMAS_DIR.name == "schemas"


def test_files_land_in_target_dir_from_declared_urls(monkeypatch, tmp_path):
    requested = []

    def fake(req, timeout):
        requested.append(req.full_url)
        return FakeResp()

    _stub(monkeypatch, tmp_path, fake)
    assert bs.ensure_schemas() == []
    assert sorted(requested) == sorted(EXPECTED.values())
    for name in EXPECTED:
        assert (tmp_path / name).read_bytes() == b"openapi: 3.0.0\n"


def test_cached_files_are_skipped_unless_force(monkeypatch, tmp_path):
    calls = []
    _stub(monkeypatch, tmp_path, lambda req, timeout: calls.append(req.full_url) or FakeResp(b"new"))
    for name in EXPECTED:
        (tmp_path / name).write_bytes(b"old")
    bs.ensure_schemas()
    assert calls == []
    assert (tmp_path / "harness-agents-api.yaml").read_bytes() == b"old"
    bs.ensure_schemas(force=True)
    assert len(calls) == 2
    assert (tmp_path / "harness-agents-api.yaml").read_bytes() == b"new"


def test_cli_force_flag_refetches(monkeypatch, tmp_path, capsys):
    calls = []
    _stub(monkeypatch, tmp_path, lambda req, timeout: calls.append(1) or FakeResp(b"x"))
    for name in EXPECTED:
        (tmp_path / name).write_bytes(b"old")
    rc = bs.schema_bootstrap.run_cli(bs.SCHEMAS_DIR, bs.SCHEMAS, "done", argv=["--force"])
    assert rc == 0 and len(calls) == 2
    assert "done" in capsys.readouterr().out


def test_failure_is_reported_on_stderr(monkeypatch, tmp_path, capsys):
    def boom(req, timeout):
        raise OSError("offline")

    _stub(monkeypatch, tmp_path, boom)
    failed = bs.ensure_schemas()
    assert sorted(failed) == sorted(EXPECTED)
    err = capsys.readouterr().err
    assert "harness-applications-api.yaml" in err and "offline" in err
    assert not list(tmp_path.iterdir())
