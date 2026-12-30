"""Offline tests for projects, teams, team-project access, and registry module scripts."""
from __future__ import annotations

import json

from conftest import TfcTestEnv


def _team_project_record(record_id: str, team_id: str, access: str) -> dict:
    return {
        "id": record_id,
        "relationships": {"team": {"data": {"id": team_id}}},
        "attributes": {
            "access": access,
            "project-access": {
                "settings": "update" if access == "admin" else "read",
                "teams": "manage" if access == "admin" else "none",
                "variable-sets": "write" if access == "admin" else "read",
            },
            "workspace-access": {
                "runs": "apply" if access == "admin" else "plan",
                "variables": "write",
                "state-versions": "write",
                "create": access == "admin",
                "delete": access == "admin",
                "move": access == "admin",
                "locking": True,
                "run-tasks": access == "admin",
                "sentinel-mocks": "read",
            },
        },
    }


# ---------------------------------------------------------------------------
# find-project.sh
# ---------------------------------------------------------------------------

def test_find_project_paginates_and_matches(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("find-project.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/projects",
            "query": {"page[number]": "1"},
            "body": {
                "data": [
                    {"id": "prj-111", "attributes": {"name": "alpha-core", "workspace-count": 4, "team-count": 2}},
                    {"id": "prj-222", "attributes": {"name": "beta-other", "workspace-count": 1, "team-count": 1}},
                ],
                "meta": {"pagination": {"total-pages": 2}},
            },
        },
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/projects",
            "query": {"page[number]": "2"},
            "body": {
                "data": [
                    {"id": "prj-333", "attributes": {"name": "alpha-data", "workspace-count": 7, "team-count": 3}},
                ],
                "meta": {"pagination": {"total-pages": 2}},
            },
        },
    ])

    res = tfc_env.run_script("find-project.sh", "my-org", "alpha")
    assert res.returncode == 0
    assert "prj-111" in res.stdout
    assert "prj-333" in res.stdout
    assert "prj-222" not in res.stdout
    assert "Found: 2 project(s)" in res.stdout

    res_none = tfc_env.run_script("find-project.sh", "my-org", "nonexistent")
    assert res_none.returncode == 1
    assert "No projects found" in res_none.stdout


# ---------------------------------------------------------------------------
# find-team.sh
# ---------------------------------------------------------------------------

def test_find_team_paginates_and_handles_errors(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("find-team.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/teams",
            "query": {"q": "platform", "page[number]": "1"},
            "body": {
                "data": [
                    {"id": "team-111", "attributes": {"name": "platform-eng", "users-count": 6}},
                ],
                "meta": {"pagination": {"total-pages": 1}},
            },
        },
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/teams",
            "query": {"q": "empty", "page[number]": "1"},
            "body": {"data": [], "meta": {"pagination": {"total-pages": 1}}},
        },
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/teams",
            "query": {"q": "denied", "page[number]": "1"},
            "body": {"errors": [{"title": "forbidden"}]},
        },
    ])

    res = tfc_env.run_script("find-team.sh", "my-org", "platform")
    assert res.returncode == 0
    assert "team-111" in res.stdout
    assert "members=6" in res.stdout

    res_none = tfc_env.run_script("find-team.sh", "my-org", "empty")
    assert res_none.returncode == 1
    assert "No teams found" in res_none.stdout

    res_err = tfc_env.run_script("find-team.sh", "my-org", "denied")
    assert res_err.returncode == 1
    assert "forbidden" in res_err.stderr


# ---------------------------------------------------------------------------
# list-team-project-access.sh
# ---------------------------------------------------------------------------

def test_list_team_project_access(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("list-team-project-access.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/team-projects",
            "query": {"filter[project][id]": "prj-100"},
            "body": {
                "data": [
                    _team_project_record("tprj-1", "team-aaa", "admin"),
                    _team_project_record("tprj-2", "team-bbb", "write"),
                ]
            },
        },
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/team-projects",
            "query": {"filter[project][id]": "prj-empty"},
            "body": {"data": []},
        },
    ])

    res = tfc_env.run_script("list-team-project-access.sh", "my-org", "prj-100")
    assert res.returncode == 0
    assert "team-aaa" in res.stdout
    assert "team-bbb" in res.stdout
    assert "Total: 2 team access entries" in res.stdout

    res_empty = tfc_env.run_script("list-team-project-access.sh", "my-org", "prj-empty")
    assert res_empty.returncode == 0
    assert "No team access entries found" in res_empty.stdout


# ---------------------------------------------------------------------------
# get-team-project-access.sh
# ---------------------------------------------------------------------------

def test_get_team_project_access(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("get-team-project-access.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/team-projects",
            "query": {"filter[project][id]": "prj-100"},
            "body": {"data": [_team_project_record("tprj-1", "team-aaa", "admin")]},
        }
    ])

    res = tfc_env.run_script("get-team-project-access.sh", "prj-100", "team-aaa")
    assert res.returncode == 0
    parsed = json.loads(res.stdout)
    assert parsed["record_id"] == "tprj-1"
    assert parsed["team_id"] == "team-aaa"
    assert parsed["access"] == "admin"

    res_missing = tfc_env.run_script("get-team-project-access.sh", "prj-100", "team-zzz")
    assert res_missing.returncode == 1
    assert "No access record found" in res_missing.stdout


# ---------------------------------------------------------------------------
# compare-team-project-access.sh
# ---------------------------------------------------------------------------

def test_compare_team_project_access_identical_and_differ(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("compare-team-project-access.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/team-projects",
            "query": {"filter[project][id]": "prj-a"},
            "body": {"data": [_team_project_record("tprj-a", "team-a", "admin")]},
        },
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/team-projects",
            "query": {"filter[project][id]": "prj-b"},
            "body": {
                "data": [
                    _team_project_record("tprj-b1", "team-b-same", "admin"),
                    _team_project_record("tprj-b2", "team-b-diff", "write"),
                ]
            },
        },
    ])

    res_same = tfc_env.run_script(
        "compare-team-project-access.sh", "prj-a", "team-a", "prj-b", "team-b-same"
    )
    assert res_same.returncode == 0
    assert "Permissions are IDENTICAL" in res_same.stdout

    res_diff = tfc_env.run_script(
        "compare-team-project-access.sh", "prj-a", "team-a", "prj-b", "team-b-diff"
    )
    assert "Permissions DIFFER:" in res_diff.stdout
    assert "A:" in res_diff.stdout
    assert "B:" in res_diff.stdout

    res_missing = tfc_env.run_script(
        "compare-team-project-access.sh", "prj-a", "team-a", "prj-b", "team-missing"
    )
    assert res_missing.returncode == 1
    assert "No record found" in res_missing.stdout


# ---------------------------------------------------------------------------
# set-team-project-access.sh
# ---------------------------------------------------------------------------

def test_set_team_project_access(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("set-team-project-access.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    res_invalid = tfc_env.run_script("set-team-project-access.sh", "prj-100", "team-aaa", "superuser")
    assert res_invalid.returncode == 1
    assert "Invalid access level" in res_invalid.stdout

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/team-projects",
            "query": {"filter[project][id]": "prj-100"},
            "body": {"data": [_team_project_record("tprj-1", "team-aaa", "read")]},
        },
        {
            "method": "PATCH",
            "url": "https://app.terraform.io/api/v2/team-projects/tprj-1",
            "body": {"data": _team_project_record("tprj-1", "team-aaa", "admin")},
        },
    ])

    res_ok = tfc_env.run_script("set-team-project-access.sh", "prj-100", "team-aaa", "admin")
    assert res_ok.returncode == 0
    assert "Access updated successfully to: admin" in res_ok.stdout
    patch_req = tfc_env.requests()[1]
    assert patch_req["method"] == "PATCH"
    assert patch_req["raw_items"]["data"]["attributes"]["access"] == "admin"

    res_missing = tfc_env.run_script("set-team-project-access.sh", "prj-100", "team-missing", "write")
    assert res_missing.returncode == 1
    assert "No existing access record" in res_missing.stdout


# ---------------------------------------------------------------------------
# check-registry-module-status.sh
# ---------------------------------------------------------------------------

def test_check_registry_module_status(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("check-registry-module-status.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/registry-modules/private/my-org/vpc/aws",
            "body": {
                "data": {
                    "attributes": {
                        "name": "vpc",
                        "status": "setup_complete",
                        "publishing_mechanism": "git_tag",
                        "vcs_repo": {"identifier": "my-org/terraform-aws-vpc"},
                        "created_at": "2026-01-01T00:00:00Z",
                        "updated_at": "2026-01-02T00:00:00Z",
                        "published_at": "2026-01-03T00:00:00Z",
                    }
                }
            },
        },
        {
            "method": "GET",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/registry-modules/private/my-org/missing/aws",
            "body": {"errors": [{"status": "404", "title": "not found"}]},
        },
    ])

    res_ok = tfc_env.run_script("check-registry-module-status.sh", "my-org", "my-org", "vpc", "aws")
    assert res_ok.returncode == 0
    assert "Status: setup_complete" in res_ok.stdout
    assert "VCS Repository: my-org/terraform-aws-vpc" in res_ok.stdout

    res_err = tfc_env.run_script("check-registry-module-status.sh", "my-org", "my-org", "missing", "aws")
    assert res_err.returncode == 1
    assert "Error retrieving module status" in res_err.stdout


# ---------------------------------------------------------------------------
# delete-registry-module.sh
# ---------------------------------------------------------------------------

def test_delete_registry_module(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("delete-registry-module.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    tfc_env.set_routes([
        {
            "method": "DELETE",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/registry-modules/private/my-org/vpc/aws",
            "body": "",
        },
        {
            "method": "DELETE",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/registry-modules/private/my-org/locked/aws",
            "body": {"errors": [{"detail": "module cannot be deleted"}]},
        },
    ])

    res_ok = tfc_env.run_script("delete-registry-module.sh", "my-org", "my-org", "vpc", "aws")
    assert res_ok.returncode == 0
    assert "Module deleted successfully" in res_ok.stdout

    res_err = tfc_env.run_script("delete-registry-module.sh", "my-org", "my-org", "locked", "aws")
    assert res_err.returncode == 1
    assert "Error deleting module" in res_err.stdout


# ---------------------------------------------------------------------------
# publish-registry-module-vcs.sh
# ---------------------------------------------------------------------------

def test_publish_registry_module_vcs(tfc_env: TfcTestEnv) -> None:
    res_usage = tfc_env.run_script("publish-registry-module-vcs.sh")
    assert res_usage.returncode == 1
    assert "Usage:" in res_usage.stdout

    res_bad_oauth = tfc_env.run_script(
        "publish-registry-module-vcs.sh", "my-org", "my-org/terraform-aws-vpc", "bad-token"
    )
    assert res_bad_oauth.returncode == 1
    assert "should start with 'ot-'" in res_bad_oauth.stdout

    tfc_env.set_routes([
        {
            "method": "POST",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/registry-modules/vcs",
            "body": {
                "data": {
                    "id": "mod-12345",
                    "attributes": {
                        "status": "pending",
                        "publishing_mechanism": "git_tag",
                        "vcs_repo": {"identifier": "my-org/terraform-aws-vpc"},
                    },
                }
            },
        }
    ])

    res_ok = tfc_env.run_script(
        "publish-registry-module-vcs.sh",
        "my-org",
        "my-org/terraform-aws-vpc",
        "ot-example123",
        "custom/vpc",
    )
    assert res_ok.returncode == 0
    assert "Module published successfully" in res_ok.stdout
    assert "ID: mod-12345" in res_ok.stdout
    post_req = tfc_env.requests()[0]
    assert post_req["stdin_json"]["data"]["attributes"]["vcs-repo"]["oauth-token-id"] == "ot-example123"
    assert post_req["stdin_json"]["data"]["attributes"]["vcs-repo"]["display-identifier"] == "custom/vpc"


def test_publish_registry_module_vcs_api_error_and_missing_token(tfc_env: TfcTestEnv) -> None:
    res_no_token = tfc_env.run_script(
        "publish-registry-module-vcs.sh",
        "my-org",
        "my-org/terraform-aws-vpc",
        "ot-example123",
        env_overrides={"TFC_TOKEN": None},
    )
    assert res_no_token.returncode == 1
    assert "TFC token not found" in res_no_token.stdout

    tfc_env.set_routes([
        {
            "method": "POST",
            "url": "https://app.terraform.io/api/v2/organizations/my-org/registry-modules/vcs",
            "body": {"errors": [{"detail": "repository already published"}]},
        }
    ])
    res_err = tfc_env.run_script(
        "publish-registry-module-vcs.sh", "my-org", "my-org/terraform-aws-vpc", "ot-example123"
    )
    assert res_err.returncode == 1
    assert "Error publishing module" in res_err.stdout
