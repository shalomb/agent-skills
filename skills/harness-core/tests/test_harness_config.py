"""Behaviour of scripts/harness_config.py (offline, temporary HOME)."""

import subprocess
import sys
from pathlib import Path

import pytest

import harness_config as hc

SCRIPT = Path(hc.__file__)
ENV_KEYS = [
    "HARNESS_ACCOUNT_ID", "HARNESS_API_KEY", "HARNESS_ORG_ID",
    "HARNESS_PROJECT_ID", "HARNESS_BASE_URL", "HARNESS_PROFILE",
]


@pytest.fixture
def home(tmp_path, monkeypatch):
    for k in ENV_KEYS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    cfg_dir = tmp_path / ".config" / "harness"
    cfg_dir.mkdir(parents=True)
    return cfg_dir


def test_missing_credentials_raise_and_name_what_is_missing(home):
    with pytest.raises(ValueError) as exc:
        hc.load_harness_config()
    assert "HARNESS_ACCOUNT_ID" in str(exc.value) and "HARNESS_API_KEY" in str(exc.value)


def test_environment_values_are_used_and_trimmed(home, monkeypatch):
    monkeypatch.setenv("HARNESS_ACCOUNT_ID", " acc ")
    monkeypatch.setenv("HARNESS_API_KEY", "key")
    monkeypatch.setenv("HARNESS_BASE_URL", "https://h.example.com/")
    cfg = hc.load_harness_config()
    assert (cfg.account_id, cfg.api_key) == ("acc", "key")
    assert cfg.base_url == "https://h.example.com"
    assert cfg.source == "environment"
    assert cfg.org_id is None and cfg.project_id is None


def test_default_base_url(home, monkeypatch):
    monkeypatch.setenv("HARNESS_ACCOUNT_ID", "a")
    monkeypatch.setenv("HARNESS_API_KEY", "k")
    assert hc.load_harness_config().base_url == "https://app.harness.io"


def test_explicit_args_beat_env_beat_file(home, monkeypatch):
    (home / "default").write_text("account_id: file-acc\napi_key: file-key\norg_id: file-org\n")
    monkeypatch.setenv("HARNESS_ACCOUNT_ID", "env-acc")
    cfg = hc.load_harness_config(api_key="arg-key")
    assert cfg.account_id == "env-acc"
    assert cfg.api_key == "arg-key"
    assert cfg.org_id == "file-org"
    assert cfg.source == "file:~/.config/harness/default"


def test_named_profile_selected_by_argument_and_env(home, monkeypatch):
    (home / "prod").write_text("harness_account_id: pa\nharness_api_key: pk\nproject_id: pp\n")
    (home / "default").write_text("account_id: da\napi_key: dk\n")
    assert hc.load_harness_config(profile="prod").account_id == "pa"
    monkeypatch.setenv("HARNESS_PROFILE", "prod")
    cfg = hc.load_harness_config()
    assert cfg.project_id == "pp" and cfg.source.endswith("/prod")


def test_single_profile_without_default_is_picked(home):
    (home / "only").write_text("account_id: oa\napi_key: ok\n")
    (home / ".hidden").write_text("account_id: x\napi_key: y\n")
    cfg = hc.load_harness_config()
    assert cfg.account_id == "oa" and cfg.source.endswith("/only")


def test_several_profiles_without_default_are_not_guessed(home):
    (home / "a").write_text("account_id: a\napi_key: a\n")
    (home / "b").write_text("account_id: b\napi_key: b\n")
    with pytest.raises(ValueError):
        hc.load_harness_config()


def test_malformed_profile_is_ignored(home, monkeypatch):
    (home / "default").write_text(": : not [yaml")
    monkeypatch.setenv("HARNESS_ACCOUNT_ID", "a")
    monkeypatch.setenv("HARNESS_API_KEY", "k")
    assert hc.load_harness_config().source == "file:~/.config/harness/default"


def test_headers_carry_api_key():
    cfg = hc.HarnessConfig(account_id="a", api_key="secret")
    assert cfg.headers()["x-api-key"] == "secret"


def _run(tmp_path, **env):
    full = {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}
    full.update(env)
    return subprocess.run([sys.executable, str(SCRIPT)], env=full, capture_output=True, text=True)


def test_cli_masks_the_api_key(tmp_path):
    r = _run(tmp_path, HARNESS_ACCOUNT_ID="acc", HARNESS_API_KEY="ABCDEFGH" + "12345678" + "WXYZ")
    assert r.returncode == 0
    assert "ABCDEFGH...WXYZ" in r.stdout and "12345678" not in r.stdout


def test_cli_fails_without_credentials(tmp_path):
    r = _run(tmp_path)
    assert r.returncode == 1
    assert "Configuration error" in r.stderr
