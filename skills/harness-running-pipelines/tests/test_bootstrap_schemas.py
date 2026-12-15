"""scripts/bootstrap_schemas.py wires the pipeline schemas into harness-core."""

import bootstrap_schemas as bs


def test_declares_the_three_pipeline_schemas():
    assert set(bs.SCHEMAS) == {"pipeline.json", "template.json", "trigger.json"}
    assert all(u.startswith("https://") for u in bs.SCHEMAS.values())
    assert bs.SCHEMAS_DIR.name == "schemas"


def test_ensure_schemas_delegates_with_skill_mapping(monkeypatch, tmp_path):
    seen = {}

    def fake(schemas_dir, schemas, force=False):
        seen.update(dir=schemas_dir, schemas=schemas, force=force)
        return []

    monkeypatch.setattr(bs.schema_bootstrap, "ensure_schemas", fake)
    bs.ensure_schemas(force=True)
    assert seen == {"dir": bs.SCHEMAS_DIR, "schemas": bs.SCHEMAS, "force": True}


def test_ensure_schemas_downloads_into_schemas_dir_without_network(monkeypatch, tmp_path):
    class FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b"{}"

    requested = []

    def fake_urlopen(req, timeout):
        requested.append(req.full_url)
        return FakeResp()

    monkeypatch.setattr(bs, "SCHEMAS_DIR", tmp_path)
    monkeypatch.setattr(bs.schema_bootstrap.urllib.request, "urlopen", fake_urlopen)
    assert bs.ensure_schemas() == []
    assert sorted(requested) == sorted(bs.SCHEMAS.values())
    assert (tmp_path / "pipeline.json").read_bytes() == b"{}"
