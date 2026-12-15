"""scripts/bootstrap_schemas.py wires the IDP schemas into harness-core."""

import bootstrap_schemas as bs


def test_declares_idp_schemas():
    assert set(bs.SCHEMAS) == {"harness-entities-api.yaml", "backstage-catalog-schema.json"}
    assert bs.SCHEMAS_DIR.name == "schemas"


def test_ensure_schemas_downloads_without_network(monkeypatch, tmp_path):
    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b"x: 1"

    monkeypatch.setattr(bs, "SCHEMAS_DIR", tmp_path)
    monkeypatch.setattr(bs.schema_bootstrap.urllib.request, "urlopen", lambda req, timeout: FakeResp())
    assert bs.ensure_schemas() == []
    assert (tmp_path / "harness-entities-api.yaml").read_bytes() == b"x: 1"
    # second call is a cache hit: a fetch would now fail the test
    monkeypatch.setattr(bs.schema_bootstrap.urllib.request, "urlopen",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("refetched")))
    assert bs.ensure_schemas() == []
