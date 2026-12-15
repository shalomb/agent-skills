"""Shared fakes: a recording `requests` replacement and a ready-made config."""

import sys
from pathlib import Path

import pytest

from .fakes import FakeHttp

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))


@pytest.fixture
def http(monkeypatch):
    return FakeHttp()


@pytest.fixture
def cfg():
    import harness_config
    return harness_config.HarnessConfig(
        account_id="acc", api_key="key", org_id="org1", project_id="proj1",
        base_url="https://h.test", source="test",
    )


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    for k in ["HARNESS_ACCOUNT_ID", "HARNESS_API_KEY", "HARNESS_ORG_ID",
              "HARNESS_PROJECT_ID", "HARNESS_BASE_URL", "HARNESS_PROFILE"]:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
