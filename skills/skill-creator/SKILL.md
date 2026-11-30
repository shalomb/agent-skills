---
name: skill-creator
description: Create, change and validate Agent Skills (SKILL.md folders) against the spec and the authoring principles, with tests for any code a skill ships. Use when writing a new skill, rewriting or reviewing a skill, fixing a description that triggers wrongly, adding scripts to a skill, or packaging a skill as a .skill file. Not for finding, auditing or promoting installed skills, which skill-manager does.
license: Complete terms in LICENSE.txt
---

# Skill Creator

Outcome: a skill that triggers on the right requests, holds only what the agent lacks, passes `quick_validate.py` with no errors, and has passing tests for every script it ships.

Read [references/principles.md](references/principles.md) before you write a line. It is the rule set; this file is the procedure.

## Workflow

Copy this checklist and tick it as you go:

```
- [ ] 1. Gather the real expertise
- [ ] 2. Write three evaluation scenarios and run a baseline
- [ ] 3. Scaffold
- [ ] 4. Write the least content that passes the scenarios
- [ ] 5. Test the code
- [ ] 6. Validate until clean
- [ ] 7. Run the scenarios with the skill; refine from traces
```

**1. Gather the real expertise.** Get the material from the user: a task done together in this session, runbooks, review comments, fixes from git history, schemas. Ask for two or three requests that should trigger the skill and one near miss that should not. Ask few questions per message. No material, no skill: generic advice is what the agent already knows.

**2. Evaluations first.** Write three scenarios: a prompt, input files, and what a good result shows. Run them without the skill and note each failure. These failures are the skill's job. Use [evaluating skills](https://agentskills.io/skill-creation/evaluating-skills) for the layout.

**3. Scaffold.** Run:

```bash
scripts/init_skill.py <name> --path <skills-dir>            # instructions only
scripts/init_skill.py <name> --path <skills-dir> --with-scripts  # adds a script with a passing pytest-bdd test
```

It never overwrites a folder. The scaffold already passes the validator; every `TODO` is yours to replace.

**4. Write.** Fill the description first (principle 2). Then the workflow, the Gotchas, and links to references with a "read when" condition (principle 6). Cut every line that does not fix a scenario failure.

**5. Test the code.** A script is not done until a test names it and passes (principle 8). Put user-visible behaviour in `tests/features/*.feature` with steps in `tests/test_*.py`; run the script through its command line; keep tests offline; cover every exit code. Read [references/output-patterns.md](references/output-patterns.md) when the skill must produce a fixed output format, and [references/workflows.md](references/workflows.md) when it has branching steps.

**6. Validate until clean.** Run, fix, run again:

```bash
scripts/quick_validate.py <skill-dir> --run-tests
```

Errors must reach zero. Treat advice as a to-do list; use `--strict` when the skill is ready to share.

**7. Refine.** Run the scenarios with the skill, on each model you will use. Read the traces: files never opened, steps repeated, instructions that did not apply. Fix, then rerun step 6. When the user corrects the agent later, the correction goes in Gotchas.

To share outside a repo (for claude.ai upload), run `scripts/package_skill.py <skill-dir> [out-dir]`. It refuses a skill with validator errors.

## Gotchas

- The body loads only after the agent chose the skill. A "When to use" section in the body never helps the choice; put it in the description.
- A link from a reference to another reference may be read partly. Link every file from SKILL.md.
- `name` must equal the folder name, or some agents do not load the skill.
- Links and dates inside code fences are not checked: the validator treats them as examples.
- A test that does not name the script's file name does not count for it. Run the script by path in the test.
- Do not add README.md, CHANGELOG.md or install guides to a skill. They cost context and help no agent.

## Scripts

All three run with `uv run` and no setup (PEP 723). Run them; do not read them.

| Script | Does | Exit |
|---|---|---|
| `scripts/init_skill.py` | Scaffold a skill that passes the validator | 0 created, 1 exists, 2 bad name |
| `scripts/quick_validate.py` | Check spec, principles and tests, many folders at once | 0 pass, 1 findings, 2 usage |
| `scripts/package_skill.py` | Zip a valid skill into `<name>.skill` | 0 packaged, 1 errors, 2 usage |

Tests: `uv run --with pytest --with pytest-bdd --with pyyaml pytest -q tests`.

## Related skills

`skill-manager` finds, audits and promotes installed skills and calls this skill to create one. `test-driven-development` for the red-green loop on a skill's scripts.
