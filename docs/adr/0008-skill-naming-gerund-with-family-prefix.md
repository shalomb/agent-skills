# 0008. Skills are named with a gerund phrase; families keep a shared prefix

- Status: Accepted
- Date: 2026-12-15
- Context: the collection mixes noun phrases (`git-commit-formatter`), product names (`harness-pipeline`) and verb forms (`implement`), so a name does not reliably say what the skill does.

| Y-statement | |
| :-- | :-- |
| In the context of | naming new skills and renaming existing ones in this collection |
| facing | the Agent Skills specification, which fixes only the format, and Anthropic's authoring guidance, which prefers gerund names (`processing-pdfs`) but has no notion of a family of skills that share code |
| we decided for | a gerund phrase for every skill (`processing-pdfs`, `reviewing-code`); a skill that belongs to a family of skills that share code starts with the family prefix, then the gerund phrase (`harness-running-pipelines`); the family's shared library is `<family>-core` |
| and neglected | noun phrases for everything (today's majority, but they name a thing rather than an activity); gerund first for families too (`running-harness-pipelines`), which scatters a family across the sorted list; nested folders per family, which the specification does not allow |
| to achieve | names that say what the skill does, follow industry guidance, and still keep the members of a family next to each other |
| accepting that | the collection is mixed until the gradual renames finish; each rename breaks installed links and cross-references once |
| because | the owner wants one clear convention that matches the specification and Anthropic's guidance, adopted gradually |
| revisit when | the specification adds namespaces or nested skills |

## Rules

- A new skill MUST follow this convention. An existing skill is renamed when it is next changed substantially, not in a bulk rename.
- A family is two or more skills that share code through a `<family>-core` skill. Only families get a prefix; a single skill about a product puts the product after the gerund (`managing-jira-issues`).
- `<family>-core` is a library, not an activity, so it keeps the noun `core`.
- The harness family is the one deliberate bulk rename, done on request; all other skills keep their names until next changed substantially.
- A rename updates every reference in the same commit: imports by sibling path, `skills/README.md`, links in other skills and docs.

## Consequences

- The per-skill config file is named after the skill, so `harness-idp.env` becomes `harness-managing-idp-workflows.env`; users rename it by hand. `skill-config.sh` still accepts the old `harness-idp` name.
- The harness family is renamed first, on its own branch: `harness-pipeline` to `harness-running-pipelines`, `harness-idp` to `harness-managing-idp-workflows`, `harness-gitops` to `harness-managing-gitops`; `harness-core` holds the shared config loader and schema bootstrap used by all three.
- `skills/skill-creator/references/principles.md` states the rule; a validator warning for non-gerund names is future work.
