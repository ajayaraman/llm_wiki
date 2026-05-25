---
description: Review the current session for wiki-worthy insights and propose a batch of updates to the global LLM wiki vault.
---

Run the **Sweep** operation from the `llm-wiki` skill against the current conversation.

Steps:

1. Confirm the wiki vault is in the session's working directories. If not, tell the user to run `/add-dir ~/Desktop/arvind/llmwiki` (or wherever their vault lives) and stop.
2. Scan the conversation so far for **wiki-worthy moments** using the heuristics in the skill's "Proactive suggestions" section — durable insights, new entities/concepts, contradictions with existing wiki content, non-trivial comparisons or trade-offs. Ignore routine debugging, syntax fixes, and ephemeral session state.
3. Read the vault's `index.md` to know what already exists. For any proposed update, check whether a page already covers it (prefer updating existing pages over creating new ones).
4. **Present the batch as a checklist first** — new pages, updates to existing pages, cross-references to draw. Include a 1-line rationale per item. Do not write anything yet.
5. Wait for the user to approve all, pick a subset, or skip.
6. On approval, execute the batch: write/update pages with proper YAML frontmatter and `[[wikilinks]]`, update `index.md` once, append a single `## [YYYY-MM-DD] sweep | <session topic>` entry to `log.md` summarizing what was filed.
7. If nothing is wiki-worthy, say so plainly and skip the checklist.

Optional argument: `$ARGUMENTS` — if provided, treat it as a focus hint (e.g. `/wiki-sweep authentication` means "only surface insights related to authentication").
