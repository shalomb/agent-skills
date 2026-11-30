---
name: skill-manager
description: Discover, audit, update and organise installed skills across all agent skill directories. Use when asked to list installed skills, find duplicates or broken symlinks, audit skill quality, update a skill with session learnings, or promote a project skill to the personal collection. Triggers on "list skills", "skill audit", "skill health check", "update skill", "promote skill", "skill inventory", "sync skills". Not for writing a new skill or rewriting one, which skill-creator does.
---

# Skill Manager

Higher-order skill that wraps `skill-creator` for new skills and adds
discovery, audit, and update workflows across all skill installation locations.

## Skill topology

Skills live at two levels:

1. **Personal (L1)** — `{SKILLS_DIR}/` (canonical). Other agents symlink here:
   - `~/.claude/skills → {SKILLS_DIR}`
   - `~/.gemini/skills → {SKILLS_DIR}`
   - `~/.kiro/skills → {SKILLS_DIR}`

2. **Project (L2)** — `.github/skills/` in each repo. Scoped to that project.

Personal skills come from multiple sources via symlinks:
- `~/shalomb/agent-skills/skills/` — personal, git-tracked (sharable)
- `~/projects/obra/superpowers/skills/` — obra's superpowers (upstream)
- Local dirs in `{SKILLS_DIR}/` — not symlinked (codemap, _common)

## Workflows

### 1. Inventory

```bash
# Count by source
fd -t l -d 1 . {SKILLS_DIR} -x readlink {} | rg -o '^.*/' | sort | uniq -c | sort -rn
# Local (not symlinked) skills
fd -t d -d 1 . {SKILLS_DIR} -x basename {}
# Project skills in this repo
fd -t d -d 1 . .github/skills 2>/dev/null
```

### 2. Audit

Links and files first, then quality. Quality is the skill-creator validator, not judgement:

```bash
# Broken symlinks and folders without SKILL.md
fd -L -t l -d 1 . {SKILLS_DIR}   # with -L only broken links stay type l
for d in {SKILLS_DIR}/*/; do [ -f "$d/SKILL.md" ] || echo "MISSING SKILL.md: $d"; done

# Quality: one line per finding, then counts per rule
V={SKILLS_DIR}/skill-creator/scripts/quick_validate.py
uv run "$V" {SKILLS_DIR}/*/ > /tmp/skill-audit.txt
rg -o ': (error|advice) ([a-z-]+)' -r '$1 $2' /tmp/skill-audit.txt | sort | uniq -c | sort -rn
```

Report the counts, then the skills with errors. Fix errors first: broken links, `code-without-tests` and `script-untested`. Run `--run-tests` on a skill you change. Treat advice as a backlog, most-used skills first.

### 3. Update a skill from session learnings

When a session reveals new knowledge (gotchas, patterns, workflows):

1. **Identify the skill** — which skill's domain does the learning belong to?
2. **Decide the scope** — does it go in SKILL.md body or a reference file?
   - Core workflow change → SKILL.md
   - Service-specific gotcha → `references/{topic}.md`
   - Cross-reference to another skill → one-liner in References section
3. **Edit and verify** — read the skill-creator SKILL.md for progressive
   disclosure principles. Keep SKILL.md under 500 lines and about 5,000 tokens; aim lower (principle 6).
4. **Validate** — `uv run {SKILLS_DIR}/skill-creator/scripts/quick_validate.py <skill> --run-tests`
   reaches zero errors. A changed script needs a changed test.
5. **Commit** — if the skill is in a git-tracked location, follow the Atomic
   Commit Protocol (ACP): one logical change per commit, code + tests + docs
   together. Use the `git-commit-formatter` skill.

Key principle: **add what you fumbled with**. If you had to discover something
through trial and error that wasn't in the skill, that's exactly what should
be added.

### 4. Promote a project skill to personal

When a `.github/skills/` skill is generic enough to share:

```bash
SKILL="terraform-plan-parser"
SOURCE=".github/skills/$SKILL"
TARGET="$HOME/shalomb/agent-skills/skills/$SKILL"

# 1. Copy, stripping org-specific references
cp -r "$SOURCE" "$TARGET"

# 2. Audit for org-specific content
rg -ni 'company-name|your-org' "$TARGET/"

# 3. Replace hardcoded paths with env vars or placeholders
#    e.g. ~/company/repo → $REPO_ROOT or {REPO_PATH}

# 4. Symlink from pi skills
ln -sf "$TARGET" "$SKILLS_DIR/$SKILL"

# 5. Commit to agent-skills repo
cd ~/shalomb/agent-skills && git add "skills/$SKILL" && git commit -m "feat($SKILL): promote from project skills"
```

### 5. Create a new skill

Delegate to `skill-creator`:

```bash
# Read the skill-creator SKILL.md first for full guidance
python3 {SKILLS_DIR}/skill-creator/scripts/init_skill.py <name> --path ~/shalomb/agent-skills/skills
```

Then symlink: `ln -sf ~/shalomb/agent-skills/skills/<name> {SKILLS_DIR}/<name>`

## Decision: where does a skill live?

| Criterion | Personal (agent-skills) | Project (.github/skills/) |
|-----------|------------------------|--------------------------|
| Org-specific references (ARNs, team names, internal URLs) | ✗ | ✓ |
| Reusable across orgs | ✓ | ✗ |
| Depends on project codebase layout | ✗ | ✓ |
| Generic tool/workflow (plan parser, git patterns) | ✓ | ✗ |

When in doubt: start in `.github/skills/`, promote later after stripping
org-specific content.

## Gotchas

- A symlinked skill edited through `{SKILLS_DIR}` changes the git repo it points to. Commit there.
- The validator reads frontmatter strictly: a description with `<` or `>` is an error.
- `_common/` holds shared scripts and has no SKILL.md; the validator reports it as a usage error. Skip it.

## References

- `skill-creator` skill — principles (`references/principles.md`), validator, init and package scripts
- See `references/skill-update-checklist.md` for the post-session update procedure
