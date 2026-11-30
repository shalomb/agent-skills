# How to structure a skill

Where each file goes, and the limits that apply. The rules and their reasons: [skill authoring principles](../../skills/skill-creator/references/principles.md). Start a skill with `skills/skill-creator/scripts/init_skill.py NAME --path skills [--with-scripts]`; the scaffold already follows this layout.

## Layout

```
skill-name/                     # same as `name` in the frontmatter
├── SKILL.md                    # required: frontmatter + procedure, at most 500 lines
├── references/                 # optional: loaded when SKILL.md says "read X when Y"
│   └── error-codes.md          # name files for their content
├── scripts/                    # optional: run by the agent, not read
│   └── check_form.py           # PEP 723 header, --help, defined exit codes
├── tests/                      # required when scripts/ has code
│   ├── features/
│   │   └── check_form.feature  # acceptance: what a user or the agent relies on
│   └── test_check_form.py      # pytest-bdd steps; run the script by path
└── assets/                     # optional: files copied into output, never loaded
    └── report-template.md
```

## What goes where

| Content | Place | Why |
|---|---|---|
| What the skill does, when to use it, when not | `description` | The only text the agent sees before it picks the skill |
| Steps every run needs, Gotchas | `SKILL.md` body | Loaded on every activation |
| Detail for one branch of the work (a provider, an error class) | `references/<topic>.md` | Loaded only when that branch happens |
| Code the agent would rewrite each run | `scripts/` | Runs without entering the context; deterministic |
| Proof that the code works | `tests/` | The validator fails code with no tests |
| Templates, images, boilerplate | `assets/` | Copied into output, never read into context |

## Limits

- Link every reference from `SKILL.md`, with the condition to read it. References do not link to other references.
- A reference over 100 lines starts with a `Contents` list.
- No README.md, CHANGELOG.md or install guide inside a skill.
- Use forward slashes in paths.

## Check it

```bash
uv run skills/skill-creator/scripts/quick_validate.py skills/<name> --run-tests
```

Zero errors before you commit. Advice is a to-do list; `--strict` makes it fail.

**Related**: [Create your first skill](./quickstart.md) · [Use scripts](./using-scripts.md) · [Frontmatter reference](../reference/frontmatter.md)
