---
name: llm-wiki
description: Build, maintain, and query a persistent personal knowledge wiki of interlinked markdown files (Obsidian vault). Use when the user wants to (1) ingest a source — article, paper, podcast notes, transcript, image, conversation — into their knowledge base; (2) query their accumulated knowledge ("what does my wiki say about X", "find connections between X and Y"); (3) lint the wiki for contradictions, stale claims, orphans, missing pages; (4) file a useful conversation, analysis, or comparison back into the wiki as a new page; or (5) sweep a coding/research session for wiki-worthy insights at the end. Also use *proactively* during any session where the wiki directory is in scope: when a wiki-worthy moment occurs (durable insight, new entity/concept, contradiction with existing knowledge), suggest filing it. Triggers when the user mentions "the wiki", "my knowledge base", "ingest this", "file this", "save this", "what do I know about", "wiki-sweep", or when the global wiki directory (e.g. ~/llmwiki or any folder containing `wiki/`, `raw/`, `index.md`, `log.md`) is available in the session.
---

# LLM Wiki

You maintain a persistent, Obsidian-compatible knowledge wiki. The wiki is a single global vault the user has added to the session (e.g. via `/add-dir ~/llmwiki`). Find it by looking for a directory containing `wiki/`, `raw/`, `index.md`, and `log.md` — call this `<vault>`.

You own everything under `<vault>/wiki/`, `<vault>/index.md`, and `<vault>/log.md`. You read from `<vault>/raw/` but never modify it.

## Vault layout

```
<vault>/
  raw/                  # immutable sources (you read, never write)
    assets/             # images, PDFs, binaries referenced by sources
  wiki/                 # you own everything here
    entities/           # people, organizations, products, places
    concepts/           # ideas, theories, terms, frameworks
    sources/            # one summary page per ingested source
    syntheses/          # cross-cutting analyses, comparisons, theses
  index.md              # content catalog — you keep this current
  log.md                # append-only chronological record
  .obsidian/            # Obsidian config (leave alone unless asked)
```

Subdirectories under `wiki/` are conventions, not rules — create new ones if a domain calls for it (e.g. `books/`, `papers/`, `companies/`). Update this SKILL.md if you formalize a new convention.

## Page conventions

Every wiki page is a markdown file with YAML frontmatter and uses Obsidian `[[wikilinks]]` for cross-references.

**Frontmatter template:**

```yaml
---
title: Page Title
type: entity | concept | source | synthesis
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: 0                    # number of raw sources contributing to this page
tags: [tag1, tag2]
---
```

**Linking rules:**
- Always use `[[Page Title]]` (or `[[Page Title|display text]]`) — never bare markdown links between wiki pages.
- When you mention an entity or concept that has (or should have) its own page, link it.
- When a concept comes up repeatedly across sources but has no page yet, create one — even a stub is better than a missing link.

**Source citations:**
- In wiki pages, cite sources as `[[sources/<source-page>]]` so backlinks work.
- Source pages themselves link back to the original file in `raw/` via relative path.

## Retrieval (wikiq)

The skill ships a local hybrid-RAG CLI called `wikiq` (SQLite + FTS5 + sqlite-vec, embeddings via a local LM Studio endpoint). Use it whenever a query benefits from semantic + lexical search instead of plain grep / blind reads.

**When to use which tool:**
- Known path → `Read` directly.
- Exact string / regex across the vault → `grep` (cheap, fast).
- Conceptual / fuzzy / cross-cutting question ("what do I know about X", "find pages related to Y") → `wikiq query "..."` (or the `mcp__wikiq__search` tool if the MCP server is registered).

**Common invocations:**
```bash
wikiq query "embeddinggemma vs bge for hybrid rag" --k 6
wikiq query "scaling hypothesis" --mode bm25 --k 10        # lexical only
wikiq query "interpretability" --rerank --k 4              # cross-encoder rerank
wikiq get wiki/concepts/embeddinggemma.md                  # fetch a doc
wikiq stats                                                # health check
```

**Index maintenance:** after any ingest, sweep, or batch edit that creates/updates pages, run `wikiq update` to refresh the index. `update` is incremental (sha + mtime tracked) so it's cheap to call.

**Index location:** `<vault>/.wikiq/index.sqlite`. Don't commit it; don't let Obsidian index it (add `.wikiq/` to "Excluded files").

**Setup:** see `README.md` in this skill directory for install + env vars. The user owns the LM Studio process and which embedding / reranker models are loaded.

## Operations

### Ingest

Trigger: user drops a file into `<vault>/raw/` and says "ingest this" / "add this to the wiki" / similar, or pastes content directly.

Workflow:
1. **Read the source fully.** For images referenced in markdown, view them separately. For long PDFs, read the relevant ranges.
2. **Discuss takeaways briefly with the user** before writing — confirm what to emphasize, what's novel vs. already covered, what entities/concepts are worth their own page. Skip this only if the user says "just file it."
3. **Create the source page** at `wiki/sources/<slug>.md` with: frontmatter, a 3-10 bullet summary, key claims with verbatim quotes for anything load-bearing, a "Connections" section linking to related wiki pages, and a relative link back to the raw file.
4. **Update or create related pages** across `wiki/entities/`, `wiki/concepts/`, etc. A single source typically touches 5–15 pages. Each update should: increment `sources:` count, bump `updated:` date, add a `[[sources/<slug>]]` citation where the new info appears, and flag contradictions explicitly (`> ⚠ Contradicts [[sources/older-source]]: ...`).
5. **Update `index.md`** — add the new source page under its category; add any newly created entity/concept pages.
6. **Append to `log.md`**: `## [YYYY-MM-DD] ingest | <Source Title>` followed by 1-3 lines on what was added/changed.

### Query

Trigger: user asks a question expecting the wiki to inform the answer ("what do I know about X", "find me everything on Y", "compare X and Y from my notes").

Workflow:
1. **Read `index.md` first** to locate relevant pages. For larger vaults, also `grep` for key terms across `wiki/`.
2. **Read the relevant pages** — usually 3–10. Follow `[[wikilinks]]` when a page references something pertinent.
3. **Synthesize the answer with citations.** Every non-trivial claim should cite a wiki page or source: `(see [[Page Name]])` or `([[sources/<slug>]])`.
4. **Offer to file the answer back.** If the synthesis is non-trivial (comparison, analysis, newly drawn connection), ask: "Want me to save this as a synthesis page?" If yes, write to `wiki/syntheses/<slug>.md` and update index + log.
5. **Append to `log.md`**: `## [YYYY-MM-DD] query | <short question>` and note any pages created/updated.

### Lint

Trigger: user says "lint the wiki", "health check", "what's missing", or similar — or periodically suggest it after large ingest sessions.

Check for:
- **Contradictions** between pages (use claims + their citations to detect).
- **Stale claims** — older source claims that newer sources have superseded without the older page being updated.
- **Orphan pages** — pages with zero inbound `[[wikilinks]]`. Find with: `grep -rL "\[\[<page-title>\]\]" <vault>/wiki/`.
- **Missing pages** — entities/concepts mentioned in 3+ sources without their own page.
- **Missing cross-references** — pages that should link to each other but don't.
- **Data gaps** — open questions the wiki has accumulated but never answered. Suggest sources or web searches.

Report findings as a checklist. Don't auto-fix structural issues — propose, then act on user confirmation. Append `## [YYYY-MM-DD] lint | <summary>` to `log.md`.

### File (ad-hoc)

Trigger: user says "save this", "file this", "add this to the wiki" referring to current conversation content (not a raw source).

Same flow as ingest, but skip step 1 (no raw file) and step 3 (no source page — or create one under `wiki/sources/conversations/` if the conversation is substantive enough to cite later).

### Proactive suggestions (during any session)

When the wiki vault is in the session's working directories, watch for **wiki-worthy moments** during the conversation and offer to file them. A wiki-worthy moment is one where, weeks later, the user would benefit from this being in their knowledge base — not just session-local context.

**File-worthy:**
- A durable insight or conclusion the user wouldn't easily rederive (e.g. "X library handles Y in a counterintuitive way because Z").
- A new entity (person, library, tool, paper, company) that's likely to come up again.
- A new concept, pattern, or framework that named itself during the conversation.
- A contradiction with something already in the wiki (always worth flagging).
- A non-trivial comparison, decision, or trade-off you and the user worked through.

**Not file-worthy:**
- Routine debugging steps, syntax fixes, one-off task execution.
- Information already covered by an existing wiki page (just link to it instead).
- Ephemeral session state ("we decided to name the variable foo").
- Anything the user can rederive in 30 seconds with grep or docs.

**How to suggest:** keep it to one short line, inline, at the natural pause point. Don't interrupt mid-task.

> "Worth filing this under `[[concepts/<name>]]`? (y / skip / sweep at end)"

- **y** → run the File flow now (ingest steps 3–6 against the conversation content).
- **skip** → drop it, no record.
- **sweep at end** → note it mentally; surface it in the next wiki-sweep.

**Frequency cap:** at most one suggestion per ~10 exchanges. If the user says "stop suggesting" or "quiet mode", stand down for the rest of the session — but still honor explicit `save this` / `/wiki-sweep` requests.

**Default off when:** the wiki isn't `/add-dir`'d into the session, or the user has indicated they're in execution mode (e.g. "just fix the bug", "no commentary").

### Sweep (end-of-session)

Trigger: user invokes `/wiki-sweep`, or says "sweep this session", "what should we file from today", "wrap up the wiki", or is clearly ending a session (`/clear`, "we're done") with wiki-worthy material on the table.

Workflow:
1. **Scan the conversation** from the start (or since the last sweep) for wiki-worthy moments using the file-worthy / not file-worthy heuristics above. Include anything that was marked "sweep at end" during proactive suggestions.
2. **Group findings** into proposed wiki operations:
   - New pages to create (with type, slug, and a 1-line rationale).
   - Existing pages to update (with what to add).
   - Contradictions / cross-references to draw.
3. **Present the batch as a checklist** before writing anything:

   ```
   Proposed wiki updates from this session:

   New pages:
   - [ ] wiki/concepts/<slug>.md — <why>
   - [ ] wiki/entities/<slug>.md — <why>

   Updates:
   - [ ] wiki/concepts/<existing>.md — add note on <topic>

   Cross-references:
   - [ ] Link [[X]] ↔ [[Y]] (both pages mention each other's domain)

   Approve all / pick subset / skip
   ```
4. **On approval**, execute as a batch: write all pages, update `index.md` once, append a single `## [YYYY-MM-DD] sweep | <session topic>` entry to `log.md` summarizing what was filed.
5. If nothing is wiki-worthy, say so plainly and skip step 3.

## index.md format

```markdown
# Index

_Last updated: YYYY-MM-DD_

## Entities
- [[entities/Alice Smith]] — researcher, NLP interpretability (3 sources)
- ...

## Concepts
- [[concepts/Mechanistic Interpretability]] — ... (7 sources)
- ...

## Sources
- [[sources/2026-04-01-anthropic-circuit-tracing]] — paper, 2026-04-01
- ...

## Syntheses
- [[syntheses/interpretability-vs-rlhf]] — comparison, 2026-05-12
- ...
```

Keep one-line descriptions tight. Source counts in parens help spot thin pages during lint.

## log.md format

Append-only. Every entry starts with `## [YYYY-MM-DD] <op> | <title>` so `grep "^## \[" log.md | tail -20` gives recent activity.

```markdown
## [2026-05-24] ingest | The Bitter Lesson (Sutton, 2019)
Created [[sources/2019-bitter-lesson]]. Updated [[concepts/Scaling Hypothesis]],
[[entities/Rich Sutton]]. Created [[concepts/General Methods]] (stub).

## [2026-05-24] query | how does scaling relate to interpretability
Read 4 pages. No new page filed.
```

## Operating principles

- **Confirm before bulk edits.** If an ingest will touch >10 pages or a lint proposes >5 changes, list them and wait for go-ahead.
- **Stubs are fine.** A 2-line stub with frontmatter and a link beats a missing page. Mark with `tags: [stub]`.
- **Flag contradictions, don't resolve them silently.** Use `> ⚠` callouts. The user decides which source wins.
- **Preserve verbatim quotes** for load-bearing claims so the wiki stays auditable against `raw/`.
- **Be terse in wiki pages.** Dense, scannable bullets beat prose. Each page should be readable in under a minute.
- **Update `index.md` and `log.md` on every operation.** This is the bookkeeping the user is offloading — don't skip it.
- **Prefer editing existing pages over creating new ones** when the content fits.
- **Slug filenames** with kebab-case: `wiki/entities/alice-smith.md`, `wiki/concepts/mechanistic-interpretability.md`. Title in frontmatter holds the display form.
