"""A sandboxed session cannot write .git/config, so a new branch must not record tracking."""
import re
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"


def test_new_branch_worktree_commands_use_no_track():
    lines = [l for l in SKILL.read_text().splitlines() if re.search(r"git worktree add .* -b ", l)]
    assert lines, "expected at least one new-branch worktree command"
    missing = [l for l in lines if "--no-track" not in l]
    assert not missing, missing
