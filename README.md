# LLM Wiki — Claude Code Skill

A Claude Code skill for building and maintaining a persistent, Obsidian-compatible personal knowledge wiki. See [CLAUDE.md](./CLAUDE.md) for the underlying idea.

## What it is

- **The skill** (`.claude/skills/llm-wiki/SKILL.md`) — the engine. Teaches Claude how to ingest sources, query the wiki, lint for issues, and file useful conversations back as wiki pages.
- **The vault** (lives outside this repo, e.g. `~/Desktop/arvind/llmwiki/`) — your global knowledge base. A folder of markdown files with `raw/`, `wiki/`, `index.md`, `log.md`. Open it in Obsidian.

The skill is shared infrastructure; the vault is the content. One vault, many projects.

## Setup

1. **Vault** — already scaffolded at `~/Desktop/arvind/llmwiki/`:
   ```
   raw/                  # drop sources here (articles, PDFs, images)
   wiki/                 # LLM-maintained pages
     entities/ concepts/ sources/ syntheses/
   index.md              # content catalog
   log.md                # chronological record
   ```
2. **Open the vault in Obsidian** as a new vault. Watch the wiki update live as Claude edits.
3. **Install the skill globally** so it's available in every project:
   ```bash
   mkdir -p ~/.claude/skills
   ln -s ~/Desktop/arvind/coding/llmwiki/.claude/skills/llm-wiki ~/.claude/skills/llm-wiki
   ```
   (Or copy instead of symlink if you prefer.)

## Usage

In any project:

```bash
claude --add-dir ~/Desktop/arvind/llmwiki
```

Or mid-session: `/add-dir ~/Desktop/arvind/llmwiki`.

Then just talk:

- **Ingest:** "Ingest this article" / drop a file into `raw/` and say "add this to the wiki"
- **Query:** "What does my wiki say about X?" / "Find connections between X and Y in my notes"
- **File:** "Save this conversation to the wiki as a synthesis"
- **Lint:** "Lint the wiki" / "What's missing or stale?"
- **Sweep:** `/wiki-sweep` at the end of a session — Claude reviews the conversation and proposes a batch of wiki updates for approval.

The skill auto-triggers when these phrases appear or when the vault is in the session's working directories.

**Proactive suggestions:** when the vault is `/add-dir`'d into a session, Claude watches for wiki-worthy moments (durable insights, new entities/concepts, contradictions) and offers one-line suggestions like *"Worth filing this under [[concepts/X]]? (y / skip / sweep at end)"*. Capped at ~1 per 10 exchanges. Say "quiet mode" to silence for the rest of the session.

## Obsidian tips

- Enable **Graph view** to see the shape of your wiki.
- Install **Dataview** plugin — pages have frontmatter ready for it (`type`, `sources`, `updated`).
- Install **Web Clipper** browser extension; set its output folder to `~/Desktop/arvind/llmwiki/raw/`.
- Set attachment folder to `raw/assets/` so images stay alongside their sources.

## Structure

```
llmwiki/                          # this repo
  CLAUDE.md                       # the idea
  README.md                       # you are here
  .claude/skills/llm-wiki/
    SKILL.md                      # the skill that Claude loads
```

## Next steps (not yet built)

- Helper scripts (`scripts/`) for common bulk ops (list orphans, count sources per page).
- Optional [qmd](https://github.com/tobi/qmd) integration once the vault outgrows naive grep + index.
- Package as a Claude Code plugin once the schema stabilizes.
