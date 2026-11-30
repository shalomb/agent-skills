---
name: docs-authoring
description: |
  Write documents people act on: decisions (RFC-style), reports, status
  updates, workshop packs and decks, at 1, 6 or 20 pages. Covers who reads it
  and what they must do, the shape for each purpose, takeaways, citations,
  links, opening quotes and how to mark doubt, plus the principles every
  document follows (cite every claim, label measured, derived or judged, state
  unknowns, mark your recommendation, no hype) and when to use the templates
  (epicmap, readout, decision). Writing guidance: in pi, /doc and the
  doc_publish tool render, check, file and link the result.
  Triggers on "/doc", "write a decision", "RFC", "one-pager", "six-pager",
  "status report", "write up the findings", "make a deck", "workshop pack",
  "brief for", "make this formal".
metadata:
  version: 1.1.0
---

# Docs authoring

A document exists so that a named reader can **do** something: decide,
understand, track, take part or be persuaded. Settle that first; the shape,
length and tone follow from it.

## 1. Two questions pick everything

**Who reads it?** Name the role (the PO, the staffing panel, the platform team).
**What must they do after reading?** That is the purpose.

| Purpose | Reader must… | Default depth | Skeleton |
|---|---|---|---|
| `decision` | choose between options | 1 page | [skeletons/decision.md](skeletons/decision.md) |
| `report` | understand findings and trust them | 6 pages | [skeletons/report.md](skeletons/report.md) |
| `status` | track progress, unblock asks | 1 page | [skeletons/status.md](skeletons/status.md) |
| `workshop` | arrive prepared, leave with outputs | 1 page + pre-reads | [skeletons/workshop.md](skeletons/workshop.md) |
| `deck` | be persuaded live | one idea per slide | [skeletons/deck.md](skeletons/deck.md) |

Aliases: *RFC*, *ADR proposal*, *options paper* → `decision`. *Brief*,
*analysis*, *findings* → `report`. *Update* → `status`.

When the purpose is not stated, read it from the work: open options or a stuck
choice → `decision`; data pulled and findings made → `report`; work finished
over a period → `status`; questions that need people together → `workshop`.

## 2. Depth is layered, not a different document

Every document is built in three layers, so one source can be cut at any depth.

| Depth | Contains | For |
|---|---|---|
| **1 page** | Title, ask, takeaways, the decision or next step | readers who were not involved; seniors |
| **6 pages** | 1 page + the argument in numbered sections + method and limits | the people who must act |
| **20 pages** | 6 pages + appendices: full data, the record, every item | reviewers and later reference |

- Reading stops after page 1 for most readers. It must stand alone.
- A 20-pager is a 6-pager plus appendices, never a longer argument.
- "Deeper" adds the next layer; "shorter" removes the outermost one.

## 3. Rules for every document

1. **Title states the outcome, not the topic.** "Run work halves if we automate
   renewals", not "DevSecOps load". A decision's title is the question.
2. **The ask in one sentence**, directly under the meta lines:
   `**The ask in one sentence:** …` (for a report: `**In one sentence:**`).
3. **Takeaways first.** `## Takeaways`: 3–5 numbered claims. Each is a full
   sentence with its figure and a link to the section that proves it:
   `1. Run work is 42% of commits ([§2](#evidence))[^git].`
   A takeaway nobody can trace is cut.
4. **Cite every figure** (and every other claim: see section 7). Footnote citations `[^id]`, defined under
   `## Sources` as links to the query, commit range, dashboard, ticket or file.
   Add the snapshot date as a meta field: `**Data to:** 30 Oct 2026`.
5. **Link, don't repeat.** Cross-reference sections with `[§3](#risks)`;
   link tickets, PRs, ADRs and earlier documents instead of restating them.
6. **Mark doubt inline**: `[RISK — …]`, `[CHECK — …]`, `[OPEN — …]`. Gather the
   open ones into the decisions or asks section.
7. **Every number has a comparison**: "63%, below the 75% kill line", not "63%".
8. **Headings are statements** where they carry a finding ("Most requests are
   not Mode 1"); numbered (`## 1. …`) in the argument.
9. **Pictures and tables before prose.** Flows and timelines are diagrams,
   comparisons are tables, reasons are sentences.
10. **Calm tone.** No emoji, exclamation marks, "critical" or capitals for
    emphasis. State confidence with a label: *tested on 32 requests*, *assumption*.
11. **End with names and dates.** Each ask has an owner and a decide-by date.
12. **Keep out** secrets, personal data and raw ticket text: filed documents are
    served on the tailnet.

### Opening quote (optional)

One line before the takeaways, as a blockquote, only when it sharpens the ask:
the reader's own words, or the one fact that frames the problem.

> "We fixed the same certificate renewal four times this quarter." — platform engineer

Never decorative, never a famous-person quote, never more than one.

## 4. Audience and style

| Reader | Style | Do |
|---|---|---|
| Your team, the PO | house | plain, dense, link to the record |
| Outside the work, management, other departments | formal | define terms, more context, brand stylesheet |

Style is a render choice (`formal` applies the brand); it does not change the
structure. Write for the reader's vocabulary and what they already know.

## 5. Workflow

1. **Gather** the facts already in front of you: files read, commands run,
   tickets, data. Ask only for decisions, never for facts you can read.
2. **State assumptions** in one line at the top of your reply (not in the
   document): *Assumed: decision for the PO, 1 page, from the token conflict
   above. Say deeper, shorter, for <who> or formal to change.*
3. **Write the Markdown** from the purpose's skeleton, next to the work it
   describes (for example `docs/decisions/<topic>.md`); otherwise in a scratch
   folder outside the repo.
4. **Publish.** In pi, call `doc_publish` with the source, purpose and style. It
   renders, checks these rules, copies to ~/Downloads, files it in the library
   and returns the URLs. Fix what its findings flag, then publish again (earlier
   renders are kept). Outside pi, hand over the Markdown.
5. **Report** the document URL and one line on what it asks.

A decision that settles a lasting technical choice becomes an ADR once decided:
the RFC is the proposal, the ADR is the record.

## 6. Markdown the renderer understands

- `# Title` once; `## N. Section` for the argument; `##` sections become slides
  in a deck, `---` inside a section starts a continuation slide.
- Meta lines `**Owner:** …`, `**Status:** …`, `**Data to:** …` render as a meta block.
- GitHub-flavoured Markdown: tables, footnotes, fenced code, task lists.
- Explicit anchors when a heading is long: `## 2. Evidence {#evidence}`.

## 7. Principles the checks and templates share

The `/doc` checks and the three templates (section 8) enforce these five rules. Follow them in a
Markdown document too, so the checks have nothing to say.

1. **Cite every claim.** A number, a status, a cause or a recommendation names its source: a footnote `[^id]`
   in Markdown, a reference `[r1]` in a template. A claim with no source says it is *judged*.
2. **Label the basis.** Say whether each takeaway is *measured* (a tool produced it), *derived* (computed from
   measured data by a rule you state) or *judged* (your reading). Write the label in the takeaway:
   `1. Run work is 42% of commits (measured) ([§2](#evidence))[^git].` Colour, red-amber-green status lights and
   rankings count as judged unless you print the rule that sets them.
3. **State what you do not know.** List unknowns as unknowns under a heading of their own, or inline as
   `[OPEN — …]`. Do not fill a gap with a guess, and mark a suggestion nobody has tried `(untested)`.
4. **Mark your recommendation as yours.** Name one option, write `Recommended (judged): B`, give the one reason
   that decides it, and say what would change your mind.
5. **No hype, and explain jargon.** Words the checks reject: seamless, leverage, synergy, robust, cutting-edge,
   game-changing, revolutionary, best-in-class, powerful, blazing, world-class, awesome, amazing. Say what a thing
   does instead. Define a term of art at first use as `term (plain meaning)`, for example "RAG (red, amber, green status)".

## 8. Templates for structured documents

When the content already has the shape of a template, prefer a template to Markdown: it prints the fixed pieces for you
(the line "Nothing here is approved.", numbered references, a measured, derived or judged label on every
number, and a recipe for rebuilding the page) and refuses what breaks the rules above. Use Markdown for a
narrative.

| Template | Use it when | Files as | Input |
|---|---|---|---|
| `epicmap` | you map what blocks and depends on one Jira epic | `status` | a local Jira cache folder and the epic key; nothing is fetched |
| `readout` | you report where one request stands: layers, conflicts, open options, needs, risks | `report` | layers, nodes, choices with options, needs and risks |
| `decision` | one decision has a deadline: options, one recommendation, who must answer by when | `decision` | dates, options (one marked recommended), needs, an optional draft reply |

How to use one:

1. Call `doc_template` with the type. It returns the purpose, a valid example input and where the rules live.
2. Write the input as JSON in a temporary folder outside any git repo. Never put brand, theme, css or colour
   keys in it: the renderer rejects them, and the brand comes from the publish step.
3. Call `doc_publish` with `template=<type>` and `source=<that file>`. Fix any `error: <field>` it reports and publish again.
4. References are `[r1]`, `[r2]` in the input's text fields; each needs an entry under `refs`.

