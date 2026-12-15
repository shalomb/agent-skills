# Skill authoring principles

Read this before you write or change a skill. Each principle has a test. `scripts/quick_validate.py` runs the tests marked **[checked]**. A human or an evaluation run does the rest.

Sources, merged on 2026-11-30: [agentskills.io best practices](https://agentskills.io/skill-creation/best-practices), [Anthropic skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices), [Agent Skills specification](https://agentskills.io/specification). When this file and a source disagree, the source wins. Fix this file.

## Contents

1. Add only what the agent lacks
2. The description is the trigger
3. Gotchas are the payload
4. Defaults, not menus
5. Control matches fragility
6. Disclose in steps, one level deep
7. Scripts do the deterministic work
8. Code in a skill has executable tests
9. Validate before you move on
10. Evaluations before prose
11. Refine from traces
12. Nothing goes stale
13. Skills compose

## 1. Add only what the agent lacks

Ask of each line: would the agent get this wrong without it? If no, cut it. Do not explain what a PDF, HTTP or a migration is. Base the skill on real material: a task you did with the agent, runbooks, review comments, incident fixes. Not on generic advice.

A fact that has an owner (a spec, a template repo, a policy) is linked, not copied. If you must copy for offline use, state the source and the date.

*Test:* delete the line and run the evaluation. If nothing gets worse, the line goes.

## 2. The description is the trigger

The agent sees only `name` and `description` until the skill loads. The description says, in the third person:

- what the skill does, with the key terms a user will type;
- `Use when …`, with concrete triggers;
- `Not for …`, naming the nearby skill that does it instead, when a near miss is likely.

Put no "when to use" section in the body. The body loads after the choice is made.

Name: lowercase, digits and hyphens, at most 64 characters, the same as the folder ([specification](https://agentskills.io/specification)). No reserved words (`anthropic`, `claude`), no vague names (`helper`, `utils`, `tools`) and no overly generic ones (`documents`, `data`, `files`).

Use a gerund phrase that names the activity: `processing-pdfs`, `reviewing-code`, `managing-jira-issues` ([Anthropic naming conventions](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices#naming-conventions)). A family of skills that share code through a `<family>-core` library keeps the family prefix first: `harness-running-pipelines`, with shared code in `harness-core`. Skills stay flat, one folder each. Existing names change gradually, when a skill is next changed substantially ([ADR 0008](../../../docs/adr/0008-skill-naming-gerund-with-family-prefix.md)).

*Test* **[checked]**: frontmatter rules, name matches folder, `Use when` (or `Triggers on`) present, `Not for` advised. Trigger quality: run should-trigger and should-not-trigger queries ([optimizing descriptions](https://agentskills.io/skill-creation/optimizing-descriptions)).

## 3. Gotchas are the payload

The most valuable lines are facts that defy a reasonable assumption: the soft-deleted table, the endpoint that returns 200 while the database is down. Keep them in a `## Gotchas` section in `SKILL.md`, where the agent reads them before it meets the trap.

Each time you correct the agent, add the correction here.

*Test* **[checked]**: a `Gotchas` section exists (advice).

## 4. Defaults, not menus

Name one tool or path. Give one alternative, with the case that calls for it. "Use pdfplumber. For scanned PDFs use pdf2image with pytesseract." Not "you can use pypdf, pdfplumber, PyMuPDF or …".

## 5. Control matches fragility

- Open field (many valid paths): say what to look for and why. Trust the agent.
- Narrow bridge (fragile, ordered, destructive): give the exact command. Say "do not change the command".

Calibrate each step on its own. Most skills mix both.

## 6. Disclose in steps, one level deep

- `SKILL.md` body: at most 500 lines and about 5,000 tokens. Only what every run needs.
- Every reference file is linked from `SKILL.md` with the condition to read it: "Read `references/errors.md` when the API returns a non-200 status." Not "see references/".
- References do not link to other references. The agent may only skim a file it reached through another file.
- A reference over 100 lines starts with a `Contents` list.
- Name files for their content (`form-validation-rules.md`, not `doc2.md`). Use forward slashes.

*Test* **[checked]**: line limit, links resolve, no nested reference links, contents list on long references, no backslash paths.

## 7. Scripts do the deterministic work

When the agent writes the same code on every run, put it in `scripts/`. A script:

- handles its errors and says what to do next ("field `x` not found; fields are: a, b, c"), so the agent does not have to guess;
- explains each constant ("20 s: the registry API answers in under 5 s");
- has `--help`, never prompts, and prints output a program can parse;
- declares its dependencies (Python: a PEP 723 header so `uv run` works with no setup);
- uses defined exit codes and documents them.

In `SKILL.md`, say whether the agent **runs** the script or **reads** it as a reference. Running is the default.

## 8. Code in a skill has executable tests

A skill that ships code ships tests for it. LLM judgement does not prove that code works.

- Tests live in `tests/` (or `scripts/tests/`) in the skill folder.
- Behaviour that a user or the agent relies on is an acceptance test: a pytest-bdd `.feature` file in `tests/features/` with steps in `tests/`, or plain pytest that runs the script through its command line.
- Every script in `scripts/` is named in at least one test or feature file. A script with no test is not done.
- Tests run offline. Put the network behind a hook (an environment variable that points to a saved response, a fake binary on `PATH`).
- Cover the exit codes, not only the happy path.

Run them with `uv run --with pytest --with pytest-bdd pytest <skill>/tests`.

*Test* **[checked]**: code without tests fails. A script not named in any test fails. `--run-tests` runs the suite.

## 9. Validate before you move on

For any output that can be checked, the workflow is: do, validate, fix, repeat. For batch or destructive work: write a plan file, validate it against the source of truth, then execute. Give a copyable checklist for a long workflow.

## 10. Evaluations before prose

1. Run the task without the skill. Write down where the agent fails.
2. Write three scenarios that hit those failures.
3. Write the least text that makes them pass.
4. Compare with the no-skill baseline. Test with every model you will use: a small model needs more guidance, a large one less.

See [evaluating skills](https://agentskills.io/skill-creation/evaluating-skills).

## 11. Refine from traces

Read what the agent did, not only what it produced. A file it never opens is unneeded or badly signposted. A file it opens every run belongs in `SKILL.md`. Wasted steps mean an instruction is vague, does not apply, or offers too many options.

## 12. Nothing goes stale

- No `before August 2025, do X`. Put old ways under an `Old patterns` heading.
- Copied content states its source and date (principle 1).
- One term for one meaning in the whole skill.

*Test* **[checked]**: dated conditionals are flagged (advice).

## 13. Skills compose

One skill is one coherent job, like a function. Too narrow, and several load for one task. Too broad, and it triggers on the wrong things. Name the neighbouring skills and hand off to them. Use fully qualified MCP tool names (`Server:tool`). Do not assume a tool is installed: name it in `compatibility` or give the install command.
