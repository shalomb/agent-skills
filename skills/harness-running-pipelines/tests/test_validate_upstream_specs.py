"""Behaviour of scripts/validate_upstream_specs.py on temporary spec files."""

import sys

import yaml

import validate_upstream_specs as vus

RULES = {"title": "Harness Agents API", "min_paths": 2, "required_paths": ["/a"]}


def write(path, doc):
    path.write_text(yaml.safe_dump(doc))
    return path


def good():
    return {"openapi": "3.0.1", "info": {"title": "Harness Agents API v1"}, "paths": {"/a": {}, "/b": {}}}


def test_valid_spec_has_no_errors(tmp_path):
    errors, data = vus.validate_spec(write(tmp_path / "s.yaml", good()), RULES)
    assert errors == [] and data["openapi"] == "3.0.1"


def test_missing_and_empty_files(tmp_path):
    assert "does not exist" in vus.validate_spec(tmp_path / "nope.yaml", RULES)[0][0]
    empty = tmp_path / "e.yaml"
    empty.write_text("")
    assert "empty" in vus.validate_spec(empty, RULES)[0][0]


def test_non_mapping_and_bad_yaml(tmp_path):
    lst = tmp_path / "l.yaml"
    lst.write_text("- a\n- b\n")
    assert "not a valid YAML object" in vus.validate_spec(lst, RULES)[0][0]
    bad = tmp_path / "b.yaml"
    bad.write_text("a: [unclosed")
    assert "YAML parsing error" in vus.validate_spec(bad, RULES)[0][0]


def test_reports_version_title_paths_and_required_path_problems(tmp_path):
    doc = {"openapi": "2.0", "info": {"title": "Other"}, "paths": {"/x": {}}}
    errors, _ = vus.validate_spec(write(tmp_path / "s.yaml", doc), RULES)
    text = "\n".join(errors)
    assert "OpenAPI version" in text
    assert "Title mismatch" in text
    assert "Insufficient paths" in text
    assert "Missing required path in s.yaml: '/a'" in text


def test_paths_not_a_mapping(tmp_path):
    doc = good()
    doc["paths"] = ["x"]
    errors, _ = vus.validate_spec(write(tmp_path / "s.yaml", doc), RULES)
    assert any("invalid 'paths'" in e for e in errors)


def run_main(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["x", *args])
    return vus.main()


def test_main_missing_directory_fails(monkeypatch, tmp_path, capsys):
    assert run_main(monkeypatch, str(tmp_path / "nope")) == 1
    assert "does not exist" in capsys.readouterr().out


def test_main_passes_known_good_and_skips_unknown_files(monkeypatch, tmp_path, capsys):
    rules = vus.EXPECTATIONS["harness-agents-api.yaml"]
    doc = {"openapi": "3.0.0", "info": {"title": rules["title"]},
           "paths": {p: {} for p in rules["required_paths"] + [f"/p{i}" for i in range(rules["min_paths"])]}}
    write(tmp_path / "harness-agents-api.yaml", doc)
    write(tmp_path / "unrelated.yaml", {"junk": 1})
    assert run_main(monkeypatch, str(tmp_path)) == 0
    out = capsys.readouterr().out
    assert "harness-agents-api.yaml" in out and "passed validation" in out
    assert "unrelated" not in out


def test_main_fails_on_bad_known_spec(monkeypatch, tmp_path, capsys):
    write(tmp_path / "harness-agents-api.yaml", {"openapi": "3.0.0", "info": {}, "paths": {}})
    assert run_main(monkeypatch, str(tmp_path)) == 1
    assert "Validation failed" in capsys.readouterr().out
