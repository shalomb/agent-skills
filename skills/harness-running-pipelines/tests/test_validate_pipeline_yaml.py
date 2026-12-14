"""Tests for scripts/validate_pipeline_yaml.py.

The tests use a small fixture schema, so they run offline and do not
depend on the 3.6 MB upstream pipeline.json.
"""

import json
import sys
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))

import validate_pipeline_yaml as vpy  # noqa: E402

IDENTIFIER = {"type": "string", "pattern": "^[a-zA-Z_][0-9a-zA-Z_]{0,127}$"}
FIXTURE_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "properties": {
        "pipeline": {
            "type": "object",
            "properties": {
                "identifier": IDENTIFIER,
                "stages": {"type": "array", "minItems": 1},
            },
        }
    },
}

GOOD = """\
pipeline:
  name: Good
  identifier: good_pipeline
  projectIdentifier: proj
  orgIdentifier: org
  stages:
    - stage:
        name: Run
        identifier: run
        type: Custom
        spec:
          execution:
            steps:
              - step:
                  type: ShellScript
                  name: Echo
                  identifier: echo
                  spec:
                    shell: Bash
                    source:
                      type: Inline
                      spec:
                        script: echo <+pipeline.name>
"""


@pytest.fixture
def schema(tmp_path, monkeypatch):
    path = tmp_path / "pipeline.json"
    path.write_text(json.dumps(FIXTURE_SCHEMA))
    monkeypatch.setattr(vpy, "PIPELINE_SCHEMA_PATH", path)
    monkeypatch.setattr(vpy, "_PIPELINE_VALIDATOR", None)
    return path


@pytest.fixture
def no_schema(tmp_path, monkeypatch):
    """The schema is not cached and the download fails."""
    monkeypatch.setattr(vpy, "PIPELINE_SCHEMA_PATH", tmp_path / "missing.json")
    monkeypatch.setattr(vpy, "_PIPELINE_VALIDATOR", None)

    def failing_download(force=False):
        raise OSError("network unreachable")

    monkeypatch.setattr(vpy, "ensure_schemas", failing_download)


def write(tmp_path, text, name="pipeline.yaml"):
    path = tmp_path / name
    path.write_text(text)
    return path


def test_valid_pipeline_passes(schema, tmp_path):
    assert vpy.validate_file(write(tmp_path, GOOD)) == []


def test_starter_asset_passes(schema):
    assert vpy.validate_file(SKILL_DIR / "assets" / "starter-pipeline.yaml") == []


def test_hyphenated_identifier_is_a_schema_error(schema, tmp_path):
    errors = vpy.validate_file(
        write(tmp_path, GOOD.replace("good_pipeline", "good-pipeline"))
    )
    assert any("pipeline.identifier" in e for e in errors)


def test_unknown_jexl_prefix_is_reported(schema, tmp_path):
    errors = vpy.validate_file(
        write(tmp_path, GOOD.replace("<+pipeline.name>", "<+bogus.name>"))
    )
    assert any("<+bogus.name>" in e for e in errors)


def test_missing_schema_fails_closed(no_schema, tmp_path):
    errors = vpy.validate_file(write(tmp_path, GOOD))
    assert any("schema" in e.lower() and "unavailable" in e.lower() for e in errors)


def test_missing_schema_makes_cli_exit_nonzero(no_schema, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["validate", str(write(tmp_path, GOOD))])
    assert vpy.main() == 1
    assert "PASSED" not in capsys.readouterr().out
