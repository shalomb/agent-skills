"""Tests for scripts/xsearch.py: one term, fanned out to disk, GitHub and Jira.

External tools are replaced by stub executables on PATH. Each stub logs its argv
and prints one canned line, so the tests check the queries we send and the
labels we print, without network or a locate database.
"""
import os
import stat
import re
import subprocess
import sys
import time
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "xsearch.py"
CONFIG = {"XSEARCH_GITHUB_ORG": "acme", "XSEARCH_JIRA_PROJECTS": "ABC"}


def stub(bindir, name, output, exit_code=0):
    p = bindir / name
    p.write_text(
        "#!/bin/sh\n"
        f'printf "%s\\n" "$*" >> "{bindir}/{name}.argv"\n'
        f"printf '%s\\n' '{output}'\n"
        f"exit {exit_code}\n"
    )
    p.chmod(p.stat().st_mode | stat.S_IEXEC)


def run(tmp_path, *args, tools=("plocate", "gh", "jira")):
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    canned = {
        "plocate": "/home/u/Downloads/team-x-dev-policy.hcl",
        "gh": "widgets#42 open Vault 403",
        "jira": "ABC-1\tDone\tVault policy",
    }
    for t in tools:
        stub(bindir, t, canned[t])
    env = {"PATH": str(bindir), "HOME": str(tmp_path), **CONFIG}  # stubs only, no real tools
    res = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, env=env, timeout=30,
    )
    argv = {t: (bindir / f"{t}.argv").read_text() if (bindir / f"{t}.argv").exists() else ""
            for t in ("plocate", "gh", "jira")}
    return res, argv


def test_fans_out_to_every_source_and_labels_each_hit(tmp_path):
    res, _ = run(tmp_path, "team-x")
    assert res.returncode == 0, res.stderr
    assert "[disk] /home/u/Downloads/team-x-dev-policy.hcl" in res.stdout
    assert "[github] widgets#42 open Vault 403" in res.stdout
    assert "[jira:ABC] ABC-1\tDone\tVault policy" in res.stdout


def test_github_search_is_server_side_and_scoped_to_the_org(tmp_path):
    _, argv = run(tmp_path, "team-x", "--org", "acme")
    assert "search/issues" in argv["gh"]
    assert 'q=org:acme "team-x"' in argv["gh"]


def test_disk_search_uses_the_locate_index_case_insensitive(tmp_path):
    _, argv = run(tmp_path, "team-x")
    assert argv["plocate"].split()[:1] == ["-i"]
    assert "team-x" in argv["plocate"]


def test_jira_runs_one_text_query_per_project(tmp_path):
    _, argv = run(tmp_path, "vault policy", "--jira-projects", "ABC,XYZ")
    calls = argv["jira"].splitlines()
    assert len(calls) == 2
    assert any("-p ABC" in c for c in calls)
    assert any("-p XYZ" in c for c in calls)
    assert all('text ~ "vault policy"' in c for c in calls)


def test_sources_flag_limits_the_fan_out(tmp_path):
    res, argv = run(tmp_path, "x", "--sources", "github")
    assert "[github]" in res.stdout
    assert argv["plocate"] == "" and argv["jira"] == ""


def test_a_missing_tool_is_reported_and_does_not_fail_the_run(tmp_path):
    res, _ = run(tmp_path, "x", tools=("gh",))
    assert res.returncode == 0
    assert "[github]" in res.stdout
    assert "skipped" in res.stderr and "jira" in res.stderr


def test_a_failing_source_is_reported_on_stderr(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    stub(bindir, "gh", "HTTP 401", exit_code=1)
    res, _ = run(tmp_path, "x", "--sources", "github", tools=())
    assert res.returncode == 0
    assert "github" in res.stderr and "exit 1" in res.stderr


def test_locate_exit_1_with_no_output_means_no_hits_not_an_error(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "plocate").write_text("#!/bin/sh\nexit 1\n")
    (bindir / "plocate").chmod(0o755)
    res, _ = run(tmp_path, "x", "--sources", "disk", tools=())
    assert res.returncode == 0
    assert "exit 1" not in res.stderr
    assert "disk: no hits" in res.stderr


def test_a_term_with_a_double_quote_is_rejected_before_any_search(tmp_path):
    res, argv = run(tmp_path, 'say "hi"')
    assert res.returncode == 2
    assert "double quote" in res.stderr
    assert argv == {"plocate": "", "gh": "", "jira": ""}


def test_limit_is_capped_at_the_api_maximum_of_100(tmp_path):
    _, argv = run(tmp_path, "x", "--limit", "500")
    assert "per_page=100" in argv["gh"]
    assert "0:100" in argv["jira"]


# --- disk noise, ranking and limit ---

def run_disk(tmp_path, paths, *args, term="needle", cwd=None):
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    stub(bindir, "plocate", "\n".join(paths))
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    env = {"PATH": str(bindir), "HOME": str(home), **CONFIG}
    res = subprocess.run(
        [sys.executable, str(SCRIPT), term, "--sources", "disk", *args],
        capture_output=True, text=True, env=env, timeout=30,
        cwd=str(cwd) if cwd else None,
    )
    argv = (bindir / "plocate.argv").read_text()
    return res, argv, tmp_path / "home"


def disk_lines(res):
    return [l[len("[disk] "):] for l in res.stdout.splitlines() if l.startswith("[disk] ")]


def test_disk_noise_paths_are_dropped(tmp_path):
    home = tmp_path / "home"
    noisy = [
        "/w/p/node_modules/x/needle.js",
        "/w/p/.venv/lib/needle.py",
        "/w/p/.terraform/needle.tf",
        "/w/p/.git/needle",
        "/w/p/__pycache__/needle.pyc",
        f"{home}/.cache/needle.txt",
    ]
    good = "/w/p/src/needle.txt"
    res, _, _ = run_disk(tmp_path, noisy + [good])
    assert res.returncode == 0, res.stderr
    assert disk_lines(res) == [good]


def test_worktree_dupe_dropped_when_twin_exists(tmp_path):
    r = "/w/repo"
    res, _, _ = run_disk(tmp_path, [f"{r}/.worktrees/x/a/needle.txt", f"{r}/a/needle.txt"])
    assert disk_lines(res) == [f"{r}/a/needle.txt"]


def test_worktree_dupe_kept_without_twin(tmp_path):
    p = "/w/repo/.worktrees/x/a/needle.txt"
    res, _, _ = run_disk(tmp_path, [p])
    assert disk_lines(res) == [p]


def test_disk_rank_basename_match_before_folder_match(tmp_path):
    folder = "/w/needle-dir/readme.md"
    base = "/w/other/needle.md"
    res, _, _ = run_disk(tmp_path, [folder, base])
    assert disk_lines(res) == [base, folder]


def test_disk_rank_nearer_to_cwd_first(tmp_path):
    cwd = tmp_path / "home" / "proj"
    cwd.mkdir(parents=True)
    far = f"{tmp_path}/home/elsewhere/needle.txt"
    near = f"{cwd}/sub/needle.txt"
    res, _, _ = run_disk(tmp_path, [far, near], cwd=cwd)
    assert disk_lines(res) == [near, far]


def test_disk_rank_limit_applies_after_ranking(tmp_path):
    paths = [f"/w/needle-dir{i}/f{i}.md" for i in range(29)] + ["/w/z/needle.md"]
    res, argv, _ = run_disk(tmp_path, paths, "--limit", "5")
    lines = disk_lines(res)
    assert len(lines) == 5
    assert "/w/z/needle.md" in lines
    n = int(argv.split()[argv.split().index("-l") + 1])
    assert n >= 1000


def test_a_term_that_starts_with_a_dash_is_a_pattern_not_a_plocate_option(tmp_path):
    _, argv = run(tmp_path, "--sources", "disk", "--", "-x")
    words = argv["plocate"].split()
    assert "--" in words and words.index("--") < words.index("-x")


def test_an_empty_or_blank_term_is_rejected_before_any_search(tmp_path):
    for term in ("", "   "):
        res, argv = run(tmp_path, term)
        assert res.returncode == 2
        assert "term" in res.stderr
        assert argv == {"plocate": "", "gh": "", "jira": ""}


def test_a_backslash_in_the_term_is_escaped_in_the_jql(tmp_path):
    _, argv = run(tmp_path, "--sources", "jira", "--jira-projects", "ABC", "--", "a\\b")
    assert 'text ~ "a\\\\b"' in argv["jira"]


def test_jira_no_result_message_means_no_hits_not_an_error(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "jira").write_text(
        "#!/bin/sh\n"
        "printf '\\033[0;31m✗\\033[0m No result found for given query in project \"ABC\"\\n' >&2\n"
        "exit 1\n"
    )
    (bindir / "jira").chmod(0o755)
    res = subprocess.run(
        [sys.executable, str(SCRIPT), "zzz", "--sources", "jira", "--jira-projects", "ABC"],
        capture_output=True, text=True, env={"PATH": str(bindir), "HOME": str(tmp_path), **CONFIG}, timeout=30,
    )
    assert res.returncode == 0
    assert "jira:ABC: no hits" in res.stderr
    assert "exit 1" not in res.stderr


def test_a_limit_below_one_is_rejected_not_silently_raised(tmp_path):
    for n in ("0", "-5"):
        res, argv = run(tmp_path, "needle", "--limit", n)
        assert res.returncode == 2
        assert "--limit" in res.stderr
        assert argv == {"plocate": "", "gh": "", "jira": ""}


def test_empty_sources_or_only_unconfigured_sources_give_a_usage_error(tmp_path):
    res, argv = run(tmp_path, "needle", "--sources", "")
    assert res.returncode == 2 and "--sources" in res.stderr
    res, argv = run(tmp_path, "needle", "--sources", "jira", "--jira-projects", "")
    assert res.returncode == 2 and "--jira-projects" in res.stderr
    assert argv["jira"] == ""


def test_empty_jira_projects_is_fine_when_jira_is_not_searched(tmp_path):
    res, _ = run(tmp_path, "needle", "--sources", "disk", "--jira-projects", "")
    assert res.returncode == 0


# --- zones, fallback, routing, broad term ---

def xrun(tmp_path, args, tools=None, cwd=None):
    """Run xsearch with stub tools. tools maps name -> output text (or full sh body via ('sh', body)).
    Returns (result, argv-by-tool reader)."""
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    for name, out in (tools or {}).items():
        if isinstance(out, tuple):
            p = bindir / name
            p.write_text("#!/bin/sh\n" f'printf "%s\\n" "$*" >> "{bindir}/{name}.argv"\n' + out[1])
            p.chmod(0o755)
        else:
            stub(bindir, name, out)
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    work = cwd or (tmp_path / "work")
    work.mkdir(exist_ok=True)
    env = {"PATH": str(bindir), "HOME": str(home), **CONFIG}
    res = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True,
                         text=True, env=env, timeout=60, cwd=str(work))

    def argv(name):
        f = bindir / f"{name}.argv"
        return f.read_text() if f.exists() else ""
    return res, argv


def repo_dir(tmp_path):
    d = tmp_path / "work"
    (d / ".git").mkdir(parents=True, exist_ok=True)
    return d


GIT_SH = ("sh", 'case "$1" in\n'
          "ls-files) printf '%s\\n' docs/needle-dir/x.md src/needle.md ;;\n"
          "grep) printf '%s\\n' 'src/app.py:3:uses needle here' ;;\n"
          "esac\n")


def test_multi_term_plocate_gets_every_term_as_its_own_pattern(tmp_path):
    res, argv = xrun(tmp_path, ["vault", "policy", "--sources", "disk"], {"plocate": "/a/vault-policy"})
    assert res.returncode == 0, res.stderr
    words = argv("plocate").split()
    assert "vault" in words and "policy" in words


def test_multi_term_github_and_jira_quote_each_term_and_and_them(tmp_path):
    res, argv = xrun(tmp_path, ["vault", "policy", "--jira-projects", "ABC", "--sources", "github,jira"],
                     {"gh": "r#1 open t", "jira": "ABC-1\tDone\tx"})
    assert res.returncode == 0, res.stderr
    assert 'q=org:acme "vault" "policy"' in argv("gh")
    assert 'text ~ "vault" AND text ~ "policy"' in argv("jira")


def test_mandatory_term_is_sent_without_the_plus_and_is_required(tmp_path):
    res, argv = xrun(tmp_path, ["vault", "+policy", "--jira-projects", "ABC"],
                     {"plocate": "/a/vault-policy", "gh": "r#1 open t", "jira": "ABC-1\tDone\tx"})
    assert res.returncode == 0, res.stderr
    assert "policy" in argv("plocate").split() and "+policy" not in argv("plocate")
    assert '"vault" "policy"' in argv("gh") and "+policy" not in argv("gh")
    assert 'text ~ "vault" AND text ~ "policy"' in argv("jira")


def test_mandatory_term_hits_that_lack_it_are_dropped(tmp_path):
    res, _ = xrun(tmp_path, ["needle", "+policy", "--sources", "disk"],
                  {"plocate": "/w/needle-policy.md\n/w/needle-only.md"})
    assert disk_lines(res) == ["/w/needle-policy.md"]


def test_id_route_jira_key_is_viewed_not_searched(tmp_path):
    res, argv = xrun(tmp_path, ["ABC-12"], {"jira": "ABC-12 Vault policy", "gh": "x", "plocate": "/x"})
    assert res.returncode == 0, res.stderr
    assert "issue view ABC-12" in argv("jira")
    assert "issue list" not in argv("jira")
    assert argv("gh") == "" and argv("plocate") == ""
    assert "ABC-12 Vault policy" in res.stdout


def test_id_route_github_ref_with_repo_is_viewed_in_that_repo(tmp_path):
    res, argv = xrun(tmp_path, ["owner/repo#12"], {"gh": "title of 12", "jira": "x", "plocate": "/x"})
    assert res.returncode == 0, res.stderr
    assert "issue view 12" in argv("gh") and "owner/repo" in argv("gh")
    assert "search/issues" not in argv("gh")
    assert argv("jira") == "" and argv("plocate") == ""


def test_id_route_bare_hash_number_is_viewed_in_the_current_repo(tmp_path):
    res, argv = xrun(tmp_path, ["#12"], {"gh": "title of 12", "jira": "x", "plocate": "/x"})
    assert res.returncode == 0, res.stderr
    assert "issue view 12" in argv("gh") and "-R" not in argv("gh").split()
    assert argv("jira") == ""


def test_id_route_a_lowercase_key_like_word_is_still_searched(tmp_path):
    res, argv = xrun(tmp_path, ["vault-12", "--jira-projects", "ABC"], {"jira": "x", "gh": "y"})
    assert "issue view" not in argv("jira")
    assert "issue list" in argv("jira") and "search/issues" in argv("gh")


def test_repo_source_lists_file_names_with_git_ls_files_nearest_name_first(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"], {"git": GIT_SH}, cwd=repo_dir(tmp_path))
    assert res.returncode == 0, res.stderr
    assert "ls-files -co --exclude-standard" in argv("git")
    lines = [l for l in res.stdout.splitlines() if "needle" in l]
    assert lines.index(next(l for l in lines if l.endswith("src/needle.md"))) < \
        lines.index(next(l for l in lines if l.endswith("docs/needle-dir/x.md")))


def test_repo_source_searches_contents_with_git_grep(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"], {"git": GIT_SH}, cwd=repo_dir(tmp_path))
    assert res.returncode == 0, res.stderr
    assert "grep" in argv("git").split() and "needle" in argv("git")
    assert "src/app.py:3:uses needle here" in res.stdout


def test_repo_source_is_not_used_outside_a_git_repo(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"], {"git": GIT_SH, "plocate": "/w/needle.md"})
    assert res.returncode == 0, res.stderr
    assert argv("git") == ""
    assert "/w/needle.md" in res.stdout


# zones
def test_zone_0_outside_a_repo_uses_fd_with_hidden_files(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"], {"fd": "src/needle.md"})
    assert res.returncode == 0, res.stderr
    assert "-H" in argv("fd").split() and "needle" in argv("fd")
    assert "src/needle.md" in res.stdout


def test_zone_3_uses_plocate_and_a_zone_0_hit_ranks_before_a_better_name_match(tmp_path):
    res, _ = xrun(tmp_path, ["needle", "--sources", "disk"],
                  {"git": GIT_SH, "plocate": "/far/away/needle.md"}, cwd=repo_dir(tmp_path))
    out = res.stdout
    assert "/far/away/needle.md" in out
    assert out.index("docs/needle-dir/x.md") < out.index("/far/away/needle.md")


def test_zone_live_tool_hit_missing_from_plocate_still_shows(tmp_path):
    res, _ = xrun(tmp_path, ["needle", "--sources", "disk"],
                  {"fd": "fresh/needle.new", "plocate": "/old/needle.old"})
    assert "fresh/needle.new" in res.stdout and "/old/needle.old" in res.stdout


def test_zone_3_use_prints_the_locate_database_date_on_stderr(tmp_path):
    res, _ = xrun(tmp_path, ["needle", "--sources", "disk"], {"plocate": "/old/needle.old"})
    assert "locate database" in res.stderr


def test_zone_stale_line_is_absent_when_zone_3_is_not_used(tmp_path):
    res, _ = xrun(tmp_path, ["needle", "--sources", "github"], {"gh": "r#1 open t"})
    assert res.returncode == 0 and "locate database" not in res.stderr


def test_zone_ignored_hint_offers_all_when_plocate_finds_more_than_fd(tmp_path):
    res, _ = xrun(tmp_path, ["needle", "--sources", "disk"],
                  {"fd": "a/needle.md", "plocate": "%s/work/a/needle.md\n%s/work/.hidden/needle.md" % (tmp_path, tmp_path)})
    assert "--all" in res.stderr


# fallback chain
def test_fallback_git_missing_in_a_repo_uses_fd_and_says_so(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"], {"fd": "src/needle.md"}, cwd=repo_dir(tmp_path))
    assert res.returncode == 0, res.stderr
    assert "-H" in argv("fd").split()
    assert "git ls-files" in res.stderr and "fd" in res.stderr


def test_fallback_fd_missing_uses_coreutils_find_and_says_so(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"], {"find": "./src/needle.md"})
    assert res.returncode == 0, res.stderr
    assert "needle" in argv("find")
    assert "./src/needle.md" in res.stdout
    assert "fd" in res.stderr and "find" in res.stderr


def test_fallback_find_never_starts_from_root_or_home(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"], {"find": "./a/needle.md"})
    starts = [l.split()[0] for l in argv("find").splitlines() if l.strip()]
    assert starts, "find was not used"
    assert all(s in (".", str(tmp_path / "work")) for s in starts)


def test_fallback_plocate_missing_is_reported_and_no_crawl_follows(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"], {"fd": "a/needle.md"})
    assert res.returncode == 0, res.stderr
    assert "plocate" in res.stderr
    assert "a/needle.md" in res.stdout


def test_fallback_git_grep_missing_uses_rg_then_says_so(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"],
                     {"fd": "a/f.md", "rg": "src/app.py:3:needle"}, cwd=repo_dir(tmp_path))
    assert "needle" in argv("rg")
    assert "git grep" in res.stderr and "rg" in res.stderr


def test_fallback_rg_missing_uses_grep_r_and_says_so(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"],
                     {"fd": "a/f.md", "grep": "src/app.py:3:needle"}, cwd=repo_dir(tmp_path))
    assert "-r" in argv("grep").split() or any(w.startswith("-") and "r" in w for w in argv("grep").split())
    assert "rg" in res.stderr and "grep -r" in res.stderr


# broad term and scope
CAP_SH = ("sh", 'n=1; p=""\nfor a in "$@"; do [ "$p" = "-l" ] && n=$a; p=$a; done\n'
          "i=0\nwhile [ $i -lt $n ]; do\n"
          '  case $((i % 10)) in 0|1|2|3) d=alpha;; 4|5|6) d=beta;; 7|8) d=gamma;; *) d=delta;; esac\n'
          '  printf "/w/%s/needle%s.txt\\n" $d $i\n  i=$((i+1))\ndone\n')


def test_broad_term_cap_reached_prints_hint_with_steps_and_top_three_folders(tmp_path):
    res, _ = xrun(tmp_path, ["needle", "--sources", "disk"], {"plocate": CAP_SH})
    assert res.returncode == 0, res.stderr
    err = res.stderr
    assert "broad" in err and "--under" in err
    assert "/w/alpha" in err and "/w/beta" in err and "/w/gamma" in err
    assert "/w/delta" not in err


def test_broad_term_mostly_pruned_hits_print_the_hint(tmp_path):
    paths = ["/w/node_modules/p%d/needle.js" % i for i in range(9)] + ["/w/src/needle.js"]
    res, _ = xrun(tmp_path, ["needle", "--sources", "disk"], {"plocate": "\n".join(paths)})
    assert disk_lines(res) == ["/w/src/needle.js"]
    assert "broad" in res.stderr


def test_broad_term_hint_is_absent_for_a_narrow_term(tmp_path):
    res, _ = xrun(tmp_path, ["needle", "--sources", "disk"],
                  {"plocate": "/w/a/needle.md\n/w/b/needle.md\n/w/node_modules/needle.md"})
    assert res.returncode == 0, res.stderr
    assert "/w/a/needle.md" in res.stdout and "broad" not in res.stderr


def test_under_scope_runs_one_scoped_zone_and_no_unscoped_plocate(tmp_path):
    scope = tmp_path / "proj"
    scope.mkdir()
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk", "--under", str(scope)],
                     {"fd": f"{scope}/a/needle.md", "plocate": "/far/needle.md"})
    assert res.returncode == 0, res.stderr
    assert str(scope) in argv("fd")
    assert argv("plocate") == ""
    assert "/far/needle.md" not in res.stdout and "a/needle.md" in res.stdout


# --- zone budget and broad-term sample ---

SLOW_LIVE_FD = ("sh", 'for a in "$@"; do last=$a; done\n'
                'case "$*" in *--max-depth*) exec /bin/sleep 6 ;; esac\n'
                '[ "$last" = "." ] && { printf "%s\\n" a/needle.md; exit 0; }\n'
                "exec /bin/sleep 6\n")


def slow_zone_run(tmp_path, *extra):
    (tmp_path / "home").mkdir(exist_ok=True)
    (tmp_path / "home" / "Downloads").mkdir(exist_ok=True)
    start = time.monotonic()
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk", "--timeout", "30", *extra],
                     {"fd": SLOW_LIVE_FD, "plocate": "/far/needle-other.md"})
    return res, argv, time.monotonic() - start


def test_zone_budget_cuts_a_slow_live_zone_off_within_four_seconds(tmp_path):
    res, _, wall = slow_zone_run(tmp_path)
    assert res.returncode == 0, res.stderr
    assert wall < 4.5, f"a live zone ran {wall:.1f}s although its budget is 3s"


def test_zone_budget_timed_out_zones_are_reported_and_other_hits_still_print(tmp_path):
    res, _, _ = slow_zone_run(tmp_path)
    assert re.search(r"(zone 2|disk:2).*timed out", res.stderr), res.stderr
    assert re.search(r"(zone 1|disk:1).*timed out", res.stderr), res.stderr
    assert "a/needle.md" in res.stdout and "/far/needle-other.md" in res.stdout


def test_zone_budget_is_at_most_three_seconds_for_both_live_zones(tmp_path):
    res, _, _ = slow_zone_run(tmp_path)
    for zone in ("1", "2"):
        m = re.search(rf"(?:zone {zone}|disk:{zone}).*timed out after (\d+(?:\.\d+)?)s", res.stderr)
        assert m, res.stderr
        assert float(m.group(1)) <= 3


def test_zone_budget_zone_2_matches_the_file_name_not_the_whole_path(tmp_path):
    _, argv, _ = slow_zone_run(tmp_path)
    hot = [l.split() for l in argv("fd").splitlines() if "--max-depth" in l]
    assert hot, "zone 2 fd call not found"
    assert "-p" not in hot[0] and "--full-path" not in hot[0]


def paths_in(tmp_path, n):
    return [f"{tmp_path}/work/a/needle{i}.md" for i in range(n)]


def echo_paths_sh(paths):
    return ("sh", "printf '%s\\n' " + " ".join(paths) + "\n")


def test_broad_term_small_fetch_of_zone_0_duplicates_prints_no_hint(tmp_path):
    paths = paths_in(tmp_path, 9)
    rel = [p.split("/work/", 1)[1] for p in paths]
    res, _ = xrun(tmp_path, ["needle", "--sources", "disk"],
                  {"fd": echo_paths_sh(rel), "plocate": "\n".join(paths)})
    assert res.returncode == 0, res.stderr
    assert len(disk_lines(res)) == 9
    assert "broad" not in res.stderr, res.stderr


def test_broad_term_large_fetch_mostly_duplicates_not_noise_prints_no_hint(tmp_path):
    paths = paths_in(tmp_path, 150)
    rel = [p.split("/work/", 1)[1] for p in paths[:130]]
    res, _ = xrun(tmp_path, ["needle", "--sources", "disk"],
                  {"fd": echo_paths_sh(rel), "plocate": "\n".join(paths)})
    assert res.returncode == 0, res.stderr
    assert "broad" not in res.stderr, res.stderr



# --- option order: options before the lone `--`, pattern and paths after it ---

def _split_at_separator(line):
    words = line.split()
    assert words.count("--") == 1, f"need exactly one -- in: {line}"
    i = words.index("--")
    return words[:i], words[i + 1:]


def _all_zone_fd_lines(tmp_path, extra):
    (tmp_path / "home").mkdir(exist_ok=True)
    (tmp_path / "home" / "Downloads").mkdir(exist_ok=True)
    work = tmp_path / "work" / "sub"
    work.mkdir(parents=True, exist_ok=True)
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk", *extra],
                     {"fd": "x/needle.md", "plocate": "/far/needle.md"}, cwd=work)
    assert res.returncode == 0, res.stderr
    return argv("fd").splitlines()


def test_zone_option_order_fd_options_precede_the_separator(tmp_path):
    for extra in ([], ["--all"]):
        sub = tmp_path / ("all" if extra else "plain")
        sub.mkdir()
        lines = _all_zone_fd_lines(sub, extra)
        assert len(lines) >= 3, lines  # zones 0, 1 and 2
        for line in lines:
            before, after = _split_at_separator(line)
            assert after[0] == "needle", line
            assert not any(w.startswith("-") for w in after), line
            assert all(w.startswith(("/", ".")) for w in after[1:]), line
            assert all(
                w.startswith("-") or not w.isdigit() or before[i - 1] == "--max-depth"
                for i, w in enumerate(before)
            ), line


def test_zone_option_order_zone_2_max_depth_and_value_precede_the_separator(tmp_path):
    lines = _all_zone_fd_lines(tmp_path, [])
    hot = [l for l in lines if "--max-depth" in l.split()]
    assert hot, f"zone 2 fd call not found: {lines}"
    before, after = _split_at_separator(hot[0])
    assert "--max-depth" in before, hot[0]
    assert before[before.index("--max-depth") + 1].isdigit(), hot[0]
    assert "--max-depth" not in after and not any(w.isdigit() for w in after), hot[0]


def test_zone_option_order_plocate(tmp_path):
    res, argv = xrun(tmp_path, ["needle", "--sources", "disk"], {"plocate": "/far/needle.md"})
    assert res.returncode == 0, res.stderr
    lines = argv("plocate").splitlines()
    assert lines
    for line in lines:
        before, after = _split_at_separator(line)
        assert before and all(w.startswith("-") or w.isdigit() for w in before), line
        assert not any(w.startswith("-") for w in after), line


# --- configuration: no built-in org or Jira projects ---
def unconfigured_run(tmp_path, *args):
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    for t, out in (("plocate", "/x/needle"), ("gh", "r#1 open t"), ("jira", "K-1\tDone\tt")):
        stub(bindir, t, out)
    res = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                         env={"PATH": str(bindir), "HOME": str(tmp_path)}, timeout=30)
    return res, bindir


def test_github_and_jira_are_skipped_with_a_hint_when_not_configured(tmp_path):
    res, bindir = unconfigured_run(tmp_path, "needle")
    assert res.returncode == 0, res.stderr
    assert "[disk] /x/needle" in res.stdout
    assert "github: skipped" in res.stderr and "XSEARCH_GITHUB_ORG" in res.stderr
    assert "jira: skipped" in res.stderr and "XSEARCH_JIRA_PROJECTS" in res.stderr
    assert not (bindir / "gh.argv").exists() and not (bindir / "jira.argv").exists()


def test_flags_configure_github_and_jira_without_env(tmp_path):
    res, bindir = unconfigured_run(tmp_path, "needle", "--org", "acme", "--jira-projects", "K")
    assert 'q=org:acme "needle"' in (bindir / "gh.argv").read_text()
    assert "-p K" in (bindir / "jira.argv").read_text()


def test_env_configures_github_and_jira(tmp_path):
    res, argv = run(tmp_path, "needle", "--sources", "github,jira")
    assert 'q=org:acme "needle"' in argv["gh"]
    assert "-p ABC" in argv["jira"]
