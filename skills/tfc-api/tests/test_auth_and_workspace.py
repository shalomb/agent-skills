"""Offline tests for auth, workspace discovery, browser opening, and branch updates."""
from __future__ import annotations

import json
from pathlib import Path

from conftest import SCRIPTS_DIR, TfcTestEnv


# ---------------------------------------------------------------------------
# auth.sh
# ---------------------------------------------------------------------------

def test_auth_uses_env_token(tfc_env: TfcTestEnv) -> None:
    auth_script = SCRIPTS_DIR / "auth.sh"
    res = tfc_env.run_bash(
        f'source "{auth_script}" && printf "%s" "$TFC_TOKEN"',
        env_overrides={"TFC_TOKEN": "env-secret-123"},
    )
    assert res.returncode == 0
    assert res.stdout == "env-secret-123"


def test_auth_falls_back_to_credentials_file(tfc_env: TfcTestEnv) -> None:
    tfc_env.write_credentials("file-token-456")
    auth_script = SCRIPTS_DIR / "auth.sh"
    res = tfc_env.run_bash(
        f'source "{auth_script}" && printf "%s" "$TFC_TOKEN"',
        env_overrides={"TFC_TOKEN": None},
    )
    assert res.returncode == 0
    assert res.stdout == "file-token-456"


def test_auth_treats_null_env_as_missing_and_fails_without_file(tfc_env: TfcTestEnv) -> None:
    auth_script = SCRIPTS_DIR / "auth.sh"
    res = tfc_env.run_bash(
        f'source "{auth_script}"',
        env_overrides={"TFC_TOKEN": "null"},
    )
    assert res.returncode == 1
    assert "TFC token not found" in res.stderr


# ---------------------------------------------------------------------------
# get-workspace-info.sh
# ---------------------------------------------------------------------------

def test_get_workspace_info_from_terraform_tf(tfc_env: TfcTestEnv) -> None:
    cfg = tfc_env.work_dir / "proj-tf"
    cfg.mkdir()
    (cfg / "terraform.tf").write_text(
        'terraform {\n'
        '  backend "remote" {\n'
        '    organization = "my-org"\n'
        '    workspaces {\n'
        '      name = "app-prod"\n'
        '    }\n'
        '  }\n'
        '}\n',
        encoding="utf-8",
    )

    res = tfc_env.run_script("get-workspace-info.sh", str(cfg))
    assert res.returncode == 0
    data = json.loads(res.stdout)
    assert data == {
        "organization": "my-org",
        "workspace": "app-prod",
        "url": "https://app.terraform.io/app/my-org/workspaces/app-prod",
    }


def test_get_workspace_info_from_tfstate_fallback(tfc_env: TfcTestEnv) -> None:
    cfg = tfc_env.work_dir / "proj-state"
    tf_dir = cfg / ".terraform"
    tf_dir.mkdir(parents=True)
    (tf_dir / "terraform.tfstate").write_text(
        json.dumps({"backend": {"config": {"organization": "my-org", "workspaces": {"name": "state-ws"}}}}),
        encoding="utf-8",
    )

    res = tfc_env.run_script("get-workspace-info.sh", str(cfg))
    assert res.returncode == 0
    data = json.loads(res.stdout)
    assert data["organization"] == "my-org"
    assert data["workspace"] == "state-ws"


def test_get_workspace_info_missing_config_exits_1(tfc_env: TfcTestEnv) -> None:
    empty_dir = tfc_env.work_dir / "empty"
    empty_dir.mkdir()
    res = tfc_env.run_script("get-workspace-info.sh", str(empty_dir))
    assert res.returncode == 1
    assert "Could not find TFC workspace configuration" in res.stderr


# ---------------------------------------------------------------------------
# open-workspace.sh
# ---------------------------------------------------------------------------

def test_open_workspace_from_tfstate(tfc_env: TfcTestEnv) -> None:
    tf_dir = tfc_env.work_dir / ".terraform"
    tf_dir.mkdir()
    (tf_dir / "terraform.tfstate").write_text(
        json.dumps({"backend": {"config": {"organization": "my-org", "workspaces": {"name": "ws-alpha"}}}}),
        encoding="utf-8",
    )

    res = tfc_env.run_script("open-workspace.sh")
    assert res.returncode == 0
    calls = tfc_env.browser_calls()
    assert len(calls) == 1
    assert calls[0]["args"] == ["https://app.terraform.io/app/my-org/workspaces/ws-alpha"]


def test_open_workspace_from_terraform_tf_fallback(tfc_env: TfcTestEnv) -> None:
    (tfc_env.work_dir / "terraform.tf").write_text(
        'terraform {\n'
        '  backend "remote" {\n'
        '    organization = "my-org"\n'
        '    workspaces {\n'
        '      name = "ws-beta"\n'
        '    }\n'
        '  }\n'
        '}\n',
        encoding="utf-8",
    )

    res = tfc_env.run_script("open-workspace.sh")
    assert res.returncode == 0
    calls = tfc_env.browser_calls()
    assert calls[-1]["args"] == ["https://app.terraform.io/app/my-org/workspaces/ws-beta"]


# ---------------------------------------------------------------------------
# open-registry.sh
# ---------------------------------------------------------------------------

def test_open_registry_terraform_aws_repo_with_tfstate_org(tfc_env: TfcTestEnv) -> None:
    tf_dir = tfc_env.work_dir / ".terraform"
    tf_dir.mkdir()
    (tf_dir / "terraform.tfstate").write_text(
        json.dumps({"backend": {"config": {"organization": "my-org"}}}),
        encoding="utf-8",
    )

    res = tfc_env.run_script(
        "open-registry.sh",
        env_overrides={"TFC_FAKE_GIT_ORIGIN": "https://github.com/example-org/terraform-aws-vpc.git"},
    )
    assert res.returncode == 0
    calls = tfc_env.browser_calls()
    assert len(calls) == 1
    assert calls[0]["args"] == [
        "https://app.terraform.io/app/my-org/registry/modules/private/my-org/vpc/aws"
    ]


def test_open_registry_derives_org_from_github_url(tfc_env: TfcTestEnv) -> None:
    res = tfc_env.run_script(
        "open-registry.sh",
        env_overrides={"TFC_FAKE_GIT_ORIGIN": "git@github.com:example-org/custom-module.git"},
    )
    assert res.returncode == 0
    calls = tfc_env.browser_calls()
    assert calls[-1]["args"] == [
        "https://app.terraform.io/app/example-org/registry/modules/private/example-org/custom-module/aws"
    ]


def test_open_registry_no_git_remote_exits_1(tfc_env: TfcTestEnv) -> None:
    res = tfc_env.run_script(
        "open-registry.sh",
        env_overrides={"TFC_FAKE_GIT_ORIGIN": ""},
    )
    assert res.returncode == 1
    assert "Not a git repository or no remote origin" in res.stderr


# ---------------------------------------------------------------------------
# find-workspace.sh
# ---------------------------------------------------------------------------

def test_find_workspace_missing_args(tfc_env: TfcTestEnv) -> None:
    res = tfc_env.run_script("find-workspace.sh")
    assert res.returncode == 1
    assert "Usage:" in res.stdout


def test_find_workspace_wildcard_and_pagination(tfc_env: TfcTestEnv) -> None:
    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces",
            "query": {"search[wildcard-name]": "*app*", "page[number]": "1"},
            "body": {
                "data": [
                    {
                        "id": "ws-111",
                        "attributes": {
                            "name": "my-app-dev",
                            "terraform-version": "1.8.0",
                            "updated-at": "2026-01-01T00:00:00Z",
                        },
                    }
                ],
                "meta": {"pagination": {"total-pages": 2}},
            },
        },
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces",
            "query": {"search[wildcard-name]": "*app*", "page[number]": "2"},
            "body": {
                "data": [
                    {
                        "id": "ws-222",
                        "attributes": {
                            "name": "my-app-prod",
                            "terraform-version": "1.8.1",
                            "updated-at": "2026-01-02T00:00:00Z",
                        },
                    }
                ],
                "meta": {"pagination": {"total-pages": 2}},
            },
        },
    ])

    res = tfc_env.run_script("find-workspace.sh", "my-org", "*app*")
    assert res.returncode == 0
    assert "ws-111" in res.stdout
    assert "ws-222" in res.stdout
    assert "showing 2 of 2" in res.stdout
    reqs = tfc_env.requests()
    assert len(reqs) == 2
    assert reqs[0]["query"]["search[wildcard-name]"] == "*app*"


def test_find_workspace_fuzzy_no_results_and_api_error(tfc_env: TfcTestEnv) -> None:
    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces",
            "query": {"search[name]": "missing"},
            "body": {"data": [], "meta": {"pagination": {"total-pages": 1}}},
        },
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces",
            "query": {"search[name]": "forbidden"},
            "body": {"errors": [{"title": "unauthorized"}]},
        },
    ])

    res_empty = tfc_env.run_script("find-workspace.sh", "my-org", "missing")
    assert res_empty.returncode == 0
    assert "No workspaces found" in res_empty.stdout

    res_err = tfc_env.run_script("find-workspace.sh", "my-org", "forbidden")
    assert res_err.returncode == 1
    assert "unauthorized" in res_err.stderr


# ---------------------------------------------------------------------------
# set-workspace-branch.sh
# ---------------------------------------------------------------------------

def test_set_workspace_branch_manual_mode(tfc_env: TfcTestEnv) -> None:
    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces/app-dev",
            "body": {"data": {"id": "ws-abc123"}},
        },
        {
            "method": "PATCH",
            "url": "https://app.terraform.io/api/v2/workspaces/ws-abc123",
            "body": {
                "data": {
                    "id": "ws-abc123",
                    "attributes": {"name": "app-dev", "vcs-repo": {"branch": "feat/new-branch"}},
                }
            },
        },
    ])

    res = tfc_env.run_script("set-workspace-branch.sh", "my-org", "app-dev", "feat/new-branch")
    assert res.returncode == 0
    assert "VCS Branch: feat/new-branch" in res.stdout
    reqs = tfc_env.requests()
    assert reqs[1]["method"] == "PATCH"
    assert reqs[1]["raw_items"]["data"]["attributes"]["vcs-repo"]["branch"] == "feat/new-branch"


def test_set_workspace_branch_auto_detect_and_errors(tfc_env: TfcTestEnv) -> None:
    (tfc_env.work_dir / "terraform.tf").write_text(
        'terraform {\n'
        '  backend "remote" {\n'
        '    organization = "my-org"\n'
        '    workspaces {\n'
        '      name = "auto-ws"\n'
        '    }\n'
        '  }\n'
        '}\n',
        encoding="utf-8",
    )
    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/workspaces/auto-ws",
            "body": {"data": {"id": "ws-auto1"}},
        },
        {
            "method": "PATCH",
            "url": "https://app.terraform.io/api/v2/workspaces/ws-auto1",
            "body": {"errors": [{"title": "unprocessable entity"}]},
        },
    ])

    res_missing = tfc_env.run_script("set-workspace-branch.sh", ".")
    assert res_missing.returncode == 1
    assert "Branch name required" in res_missing.stdout

    res_err = tfc_env.run_script("set-workspace-branch.sh", ".", "main")
    assert res_err.returncode == 1
    assert "unprocessable entity" in res_err.stdout
