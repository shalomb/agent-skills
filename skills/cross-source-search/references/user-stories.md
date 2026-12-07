# xsearch: user stories and empathy maps

This file records who calls xsearch, in which situation, and what they need. Use it to test design choices.

## Product position

xsearch has two layers:

1. **Engine.** The script runs a search plan and returns hits with a source label, a rank and the fallbacks it used. It does not guess intent. Higher-order skills give it the plan.
2. **Default oracle.** When the caller gives no plan, the script makes one from the shape of the term. An ID goes direct. A file name goes to the near zones first. An error string goes to an exact contents search.

The engine returns evidence. The caller decides which hit is the answer.

## Personas

### P1: Calling skill

A higher-order skill, for example a request-triage skill, a troubleshooting skill or a session-resume command. It knows what it holds and why it searches.

| Says | Does |
|---|---|
| "Find the owner of application 12345." | Sends a term, the zones and the ranking. |
| "Only search the repo and GitHub code." | Reads the hits as data. Does not read prose. |

| Thinks | Feels |
|---|---|
| "I already know the intent. Do not guess it again." | Blocked when a search runs longer than its budget. |

- **Pains:** prose output, a changing output format, a hidden fallback, no time limit.
- **Gains:** a stable output contract, one source label for each hit, a time budget it can set.

### P2: Direct user

An agent in the middle of a task, or an engineer at a terminal. It holds only a fragment.

| Says | Does |
|---|---|
| "Where is the STS policy HCL?" | Types one or two words. |
| "I had that file somewhere." | Opens the first hit that looks right. |

| Thinks | Feels |
|---|---|
| "It is near here, I think." | Lost when the hits are noise or a stale index. |

- **Pains:** dependency and cache noise, a stale locate index, a slow crawl, a login request.
- **Gains:** the right hit in the top three, in less than 2 s, with no setup.

## Situations

Each story has a tag for the direction in which the search must zoom out:

- **proximity:** near to far
- **authority:** from the most trusted source down
- **recency:** newest and own work first

| ID | Story | Persona | Axis | Time |
|---|---|---|---|---|
| A | As an agent in the middle of a task, when I hold a part of a name, I want a path or URL that I can open, so that I can continue the task. | P2 | proximity | < 2 s |
| B | As a request-triage skill, when a ticket gives an application ID, a bucket or a role, I want the repo, workspace, issue or ticket that owns it, so that I find the owner. | P1 | authority | few s |
| C | As an engineer, before I write new Terraform or a new skill, I want a PR, ADR, module or skill that did this before, so that I do not do the work again. | P1, P2 | authority | few s |
| D | As a session-resume command, when a session starts, I want the worktree, hand-off, session or stash for a topic, so that work continues where it stopped. | P1 | recency | < 2 s |
| E | As an engineer who troubleshoots, when I have an error string or a resource name, I want the code or configuration that makes it, so that I find the cause. | P1, P2 | authority | few s |
| F | As an engineer at a terminal, when I know that a file exists, I want its path on disk, so that I can open it. | P2 | proximity | < 2 s |

## Decisions that follow

1. The engine takes a plan: zones, ranking axis and budget. This keeps the engine testable without intent.
2. The default plan comes from the shape of the term. IDs are already routed direct.
3. The output is a contract that other skills use. It must have a schema and tests.
4. The next zones to add are authority sources, for example GitHub code search and ADRs. Indexes for other operating systems wait for a P2 user on macOS or Windows.
5. Remote sources stay opt-in. Tests never use the network.
