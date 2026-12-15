"""Opt-in live smoke test: create, run, inspect and delete a hello-world pipeline.

Run with:
    HARNESS_PROFILE=<profile> HARNESS_PROJECT_ID=<project> \
        uv run --project skills/harness-pipeline pytest -m live
Assumes nothing about the account: org/project come from config, the test skips
when credentials, a project, or a connected delegate are missing.
"""

import os
import tempfile
import uuid
from pathlib import Path

import pytest
import yaml

import create_pipeline
import delete_pipeline
import execute_pipeline
import get_execution
import validate_pipeline_yaml
from harness_config import load_harness_config

pytestmark = pytest.mark.live

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "hello_world.yaml"


@pytest.fixture(scope="module")
def cfg():
    if not (os.environ.get("HARNESS_PROFILE") or os.environ.get("HARNESS_API_KEY")):
        pytest.skip("set HARNESS_PROFILE or HARNESS_API_KEY to run live tests")
    try:
        cfg = load_harness_config()
    except Exception as e:
        pytest.skip(f"harness config unavailable: {e}")
    if not cfg.project_id:
        pytest.skip("no project resolved: set HARNESS_PROJECT_ID or use a profile with a project")
    if not cfg.org_id:
        pytest.skip("no org resolved: set HARNESS_ORG_ID or use a profile with an org")
    return cfg


@pytest.fixture
def pipeline(cfg):
    try:
        if not get_execution.connected_delegates(cfg=cfg):
            pytest.skip("no connected delegate in this project")
    except RuntimeError as e:
        pytest.skip(f"delegate preflight failed: {e}")

    ident = f"hello_world_{uuid.uuid4().hex[:8]}"
    doc = yaml.safe_load(FIXTURE.read_text())
    doc["pipeline"].update(
        {"name": ident, "identifier": ident,
         "orgIdentifier": cfg.org_id, "projectIdentifier": cfg.project_id})
    text = yaml.safe_dump(doc, sort_keys=False)
    try:
        yield ident, text
    finally:
        delete_pipeline.delete_pipeline(ident, cfg=cfg)


def test_create_run_inspect_delete(cfg, pipeline):
    ident, text = pipeline
    with tempfile.NamedTemporaryFile("w", suffix=".yaml") as f:
        f.write(text)
        f.flush()
        assert validate_pipeline_yaml.validate_file(Path(f.name)) == []

    assert create_pipeline.create_pipeline(text, cfg=cfg) == ident

    greeting = f"hi{uuid.uuid4().hex[:8]}"
    target = f"t{uuid.uuid4().hex[:8]}"
    inputs = {"pipeline": {"identifier": ident, "variables": [
        {"name": "greeting", "type": "String", "value": greeting},
        {"name": "target", "type": "String", "value": target},
    ]}}
    execute_pipeline.trigger_pipeline(ident, cfg.org_id, cfg.project_id, inputs=inputs, cfg=cfg)

    plan_id = get_execution.latest_execution_id(ident, cfg=cfg)
    result = get_execution.wait_for_execution(plan_id, cfg=cfg, timeout=180, interval=5)

    assert get_execution.execution_status(result) == "Success", get_execution.step_results(result)
    script = get_execution.step_parameters(result, "say")["spec"]["source"]["spec"]["script"]
    assert greeting in script and target in script
