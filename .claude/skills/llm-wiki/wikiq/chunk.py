"""Markdown-aware chunking. Splits on H1/H2/H3, then packs to a target char budget."""
from __future__ import annotations
import re
from dataclasses import dataclass

from .config import CHUNK_TARGET_CHARS, CHUNK_OVERLAP_CHARS


_HEADING_RE = re.compile(r"^(#{1,3})\s+(.*)$", re.MULTILINE)


@dataclass
class Chunk:
    ord: int
    text: str
    heading: str  # heading breadcrumb, e.g. "Top > Section > Subsection"


def _strip_frontmatter(md: str) -> tuple[str, str]:
    if md.startswith("---\n"):
        end = md.find("\n---\n", 4)
        if end != -1:
            return md[4:end], md[end + 5 :]
    return "", md


def _title_from_frontmatter(fm: str) -> str | None:
    for line in fm.splitlines():
        if line.startswith("title:"):
            return line.split(":", 1)[1].strip().strip('"').strip("'")
    return None


def split_sections(md: str) -> list[tuple[str, str]]:
    """Return list of (heading_breadcrumb, body) covering the whole doc."""
    matches = list(_HEADING_RE.finditer(md))
    if not matches:
        return [("", md.strip())]

    sections: list[tuple[str, str]] = []
    breadcrumb: list[str] = []  # one slot per level
    # Prelude before first heading
    if matches[0].start() > 0:
        prelude = md[: matches[0].start()].strip()
        if prelude:
            sections.append(("", prelude))

    for i, m in enumerate(matches):
        level = len(m.group(1))
        title = m.group(2).strip()
        # Resize breadcrumb to current level
        while len(breadcrumb) >= level:
            breadcrumb.pop()
        breadcrumb.append(title)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(md)
        body = md[start:end].strip()
        sections.append((" > ".join(breadcrumb), body))
    return sections


def pack(sections: list[tuple[str, str]]) -> list[Chunk]:
    """Greedy pack sections into chunks of ~CHUNK_TARGET_CHARS with overlap."""
    chunks: list[Chunk] = []
    ord_ = 0
    for heading, body in sections:
        if not body:
            continue
        # Split overlong section by paragraph then by sentence as fallback.
        units = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        if not units:
            continue
        # Further split paragraphs that exceed the target.
        flat: list[str] = []
        for u in units:
            if len(u) <= CHUNK_TARGET_CHARS:
                flat.append(u)
                continue
            # Sentence-ish split.
            for s in re.split(r"(?<=[.!?])\s+", u):
                s = s.strip()
                if not s:
                    continue
                if len(s) > CHUNK_TARGET_CHARS:
                    # Hard-split very long sentence.
                    for k in range(0, len(s), CHUNK_TARGET_CHARS):
                        flat.append(s[k : k + CHUNK_TARGET_CHARS])
                else:
                    flat.append(s)

        buf = ""
        for u in flat:
            if buf and len(buf) + 2 + len(u) > CHUNK_TARGET_CHARS:
                chunks.append(Chunk(ord_, buf, heading))
                ord_ += 1
                tail = buf[-CHUNK_OVERLAP_CHARS:] if CHUNK_OVERLAP_CHARS else ""
                buf = (tail + "\n\n" + u).strip() if tail else u
            else:
                buf = (buf + "\n\n" + u).strip() if buf else u
        if buf:
            chunks.append(Chunk(ord_, buf, heading))
            ord_ += 1
    return chunks


def chunk_markdown(md: str) -> tuple[str | None, list[Chunk]]:
    """Return (title, chunks) for a markdown document."""
    fm, body = _strip_frontmatter(md)
    title = _title_from_frontmatter(fm) if fm else None
    sections = split_sections(body)
    return title, pack(sections)
