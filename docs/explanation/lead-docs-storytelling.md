# Lead docs that tell a story: ideas

> Draft, unvalidated. Ideas only, nothing built. Written after reviewing the
> request-resolution brief
> (http://idun/r/docs/brief/2026-11-14-connecting-product-teams-to-platform-work/index.html).
> Applies to `/doc`, `skills/lead-docs` and the `web-presentation` builder.

## 1. What is wrong with the brief today

It is correct, but it reads like the design notes it came from. The reader has
to assemble the story.

| Symptom | Where | Effect on the reader |
|---|---|---|
| Opens on our method ("we looked at 42 items"), not on the reader's pain | §1 | A senior reader does not see why it matters to them on the first screen |
| The glossary is section 2 | §2 | Nine definitions before the first idea. Readers stop here |
| The request flow is ASCII in a code block | §3 | The most important picture is the hardest to read |
| The label table sits in the main story | §4 | Engineers need it; managers do not |
| The decisions come last | §6 | The ask is why the doc exists, and it is buried |
| No before and after | throughout | Nobody can picture what changes on Monday for a requester, a PO or an engineer |
| One voice for two audiences | throughout | Too detailed for a senior reader, too abstract to rally the team |

The core problem: **no story spine**. There is no sentence of tension and
release ("today X hurts; after this, Y"), and no person we follow through it.

## 2. Principles for every /doc

1. **Answer first.** Lead with the ask and why now. Method and evidence follow (Minto pyramid).
2. **One spine.** Situation, complication, resolution, ask: four short lines at the top of every doc.
3. **Show a person.** Follow one real request through, before and after. Use roles, not names.
4. **Two depths, one file.** A two-minute top layer for senior readers; a "For engineers" fold in each section. Never two documents that drift apart.
5. **Pictures carry structure, prose carries argument.** Flows, topologies and timelines are diagrams. Comparisons are tables. Reasons are sentences.
6. **Reference goes to the appendix.** Glossary, label lists, raw data: linked, not inline.
7. **Calm tone.** No emojis, exclamation marks, capitals for emphasis, or "critical". State confidence with a label: "tested on 32 requests", "assumption".
8. **Every number has a comparison.** "63%" says little; "63%, below the 75% kill line" tells a story.
9. **End with names and dates.** Each ask has an owner and a decide-by date.
10. **Headings are statements.** "Most requests are not Mode 1", not "The problem".

## 3. One fixed page template for all kinds

```
+--------------------------------------------------------------+
| eyebrow: kind · status label · date · owner                  |
| Title: the outcome, not the topic                            |
| Lede (two lines): what changes, for whom                     |
+-------------------+------------------+-----------------------+
| KPI tile          | KPI tile         | Ask tile              |
+-------------------+------------------+-----------------------+
| Spine: Situation · Complication · Resolution · Ask           |
+--------------------------------------------------------------+
| Before / after (one persona, side by side)                   |
+--------------------------------------------------------------+
| Sections, each with a "For engineers" fold                   |
+--------------------------------------------------------------+
| Decision cards (owner, decide by, recommendation)            |
| Appendix: glossary (terms hover-linked), data, sources       |
+--------------------------------------------------------------+
```

The seven kinds (six-pager, one-pager, status, decision, deck, report,
workshop) keep this frame and differ only in the middle.

## 4. Light-weight widgets

Authored in Markdown, rendered by the builder, no framework, no CDN, one HTML
file. Every page reads fully with JavaScript off and prints cleanly.

| Widget | Authoring | Renders as | Used for |
|---|---|---|---|
| KPI tiles | ` ```kpi ` lines: `97% \| fit after redirect \| was 63%` | 3-4 tiles with a delta | Headline numbers |
| Spine | ` ```spine ` four labelled lines | Four-column band | Top of every doc |
| Before / after | ` ```compare ` two lists | Side-by-side panels | Persona change |
| Status label | `[status: approved]`, `[assumption]`, `[tested: 32]` | Muted pill | Confidence |
| Callout | existing `[RISK — ...]`, `[CHECK — ...]` | Left-ruled aside, neutral colours | Risks, checks |
| Glossary term | `{{Mode 1}}` | Dotted underline, hover definition, link to appendix | Removes the inline glossary |
| Fold | `::: engineers` | Collapsed "For engineers" (`<details>`) | Labels, edge cases |
| Tabs | `::: tabs` | One tab per option or audience | Comparing options |
| Decision card | ` ```decision ` id, question, recommendation, owner, by | Card with owner and date | The ask |
| Timeline | ` ```timeline ` | Phases with a "now" marker | Roadmaps, rollout |
| Table filter | automatic over 12 rows | Search box above the table | Registers |
| Section link | automatic on headings | Anchor on hover | Sharing a section in chat |

Rule: a widget must earn its place. At most one interactive element per screen.

## 5. Diagrams

- **Themed Mermaid.** `theme: base` with `themeVariables` from the palette
  below, one font, thin lines, no default purple. Pre-render to inline SVG with
  `mmdc` so pages work offline, print and do not flash; fall back to
  client-side rendering when `mmdc` is missing.
- **Kinds that pay off:** swimlane flowchart (who does what), sequence
  (handoffs), timeline or gantt (rollout), quadrant (value against effort),
  simple C4-style boxes (topology).
- **Rules:** at most nine nodes in the first diagram; edges labelled with
  verbs; the happy path in the accent colour, the rest muted; a one-line
  caption saying what to notice.
- In the brief, a swimlane (requester, triage skill, PO, POD, bicycle) would
  replace the ASCII flow.

## 6. Palette and type

Calm, corporate, colour-blind safe. Colour encodes meaning, never decoration.

| Role | Colour | Use |
|---|---|---|
| Ink | #1d2433 | Body text |
| Muted | #5b6475 | Captions, meta |
| Rule | #e3e6eb | Lines, borders |
| Surface | #f7f8fa | Tiles, folds |
| Accent | #0f5f73 (teal, as theme.css today) | Links, happy path, "now" |
| Positive | #2e7d5b | Passed, done |
| Caution | #a86a12 | Assumption, at risk |
| Negative | #a33a3a | Failed, blocked; sparingly |

Type: serif titles (as now), sans body, tabular numerals in tables and KPIs,
68-75 characters a line, generous whitespace.

## 7. Two audiences, one document

| Reader | Needs | Reads |
|---|---|---|
| Manager's manager | Why it matters, cost, what to decide | Title, lede, KPIs, spine, decision cards: two minutes |
| PO or POD lead | What changes for my team, and when | Before / after, timeline, their decision rows |
| Engineer | How it works, what to build, edge cases | Diagrams, folds, appendix |

A `#exec` view could collapse every fold and hide the appendix for a forwarded
link: same file, no second copy.

## 8. Changes to /doc and lead-docs

1. **Ask before rendering.** `/doc` gets (or infers and confirms) the audience,
   the one ask, the persona and the before/after. No spine, no six-pager.
2. **Story check** in the builder, reporting rather than blocking: ask on the
   first screen; no glossary before the first idea; no emojis or shouting;
   numbers compared; decisions with owner and date; no ASCII diagrams; headings
   are statements.
3. **Templates rewritten around the frame** in section 3.
4. **Widgets in `web-presentation`,** so decks and docs share them.
5. **`/doc reframe <entry> --for exec|team`** writes a new version of an
   existing doc (the old one stays in `versions/`).
6. **Library meta gains `audience` and `status`,** shown as labels on the hub cards.

## 9. Worked example: the brief, reshaped

- **Title:** No product-team request lost, no POD disrupted.
- **Lede:** One way in (DDTTPE); each POD claims its own part; agents propose and POs decide. The RTE and STE need to make two decisions.
- **KPIs:** 97% of real requests fit (was 63%) · no lead POD · 2- and 5-day fallbacks · 6 open decisions.
- **Spine:** requests arrive through four doors and get lost or copied → one intake, claims by POD, shared labels → decide OD-1 and OD-2 by a date.
- **Before / after:** "A PIC engineer needs an S3 bucket", today and with the model.
- **Diagram:** swimlane, happy path in the accent colour.
- **Folds:** labels table, hypotheses H1-H4, desk-test detail.
- **Appendix:** glossary, hover-linked from the text.

## 10. Open questions

- Pre-render Mermaid (needs `mmdc` and a headless browser) or render client-side?
- How much interactivity before a page stops emailing and printing well?
- Exec view as a URL switch, or as a separately rendered page?
- Does the story check belong to `/doc` or to `web-presentation` for every artefact?

## 11. Smallest first step, when we act

Re-render the request-resolution brief by hand with the spine, KPI tiles, one
themed swimlane and folds. Show it to one senior reader and one engineer. Then
generalise into templates and builder widgets.
