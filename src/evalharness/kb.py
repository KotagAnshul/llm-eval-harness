"""Knowledge-base loading and chunking.

The knowledge base is a folder of Markdown files, one per topic, each with a
small front-matter header::

    ---
    id: refund-policy
    title: Refund Policy
    ---
    # Refund Policy
    ...

Documents are split into *chunks* (one per Markdown section) so a retriever
can return the specific passage that answers a question rather than a whole
page. Every chunk remembers which document it came from, which is what lets
us measure retrieval recall against the golden set's source document ids.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import KB_DIR

_FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)


@dataclass(frozen=True)
class Chunk:
    doc_id: str
    chunk_id: str  # "<doc_id>#<n>"
    heading: str
    text: str


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    text: str  # body without front matter
    chunks: tuple[Chunk, ...] = field(default_factory=tuple)


def parse_document(raw: str, source: str = "<string>") -> Document:
    """Parse one Markdown file (with front matter) into a Document."""
    match = _FRONT_MATTER.match(raw)
    if not match:
        raise ValueError(f"{source}: missing front matter (--- id/title ---)")
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    for required in ("id", "title"):
        if not meta.get(required):
            raise ValueError(f"{source}: front matter needs '{required}'")
    body = raw[match.end():].strip()
    doc_id = meta["id"]
    return Document(
        id=doc_id,
        title=meta["title"],
        text=body,
        chunks=tuple(chunk_markdown(doc_id, meta["title"], body)),
    )


def chunk_markdown(doc_id: str, title: str, body: str) -> list[Chunk]:
    """Split a Markdown body on level-1/level-2 headings.

    Each chunk's text is prefixed with the document title and section heading
    so it still makes sense when read on its own (e.g. a chunk that just says
    "Price: $0" is useless without knowing it is the Free plan section).
    """
    sections: list[tuple[str, list[str]]] = []
    heading = title
    lines: list[str] = []
    for line in body.splitlines():
        m = re.match(r"^(#{1,2})\s+(.*)$", line)
        if m:
            if any(l.strip() for l in lines):
                sections.append((heading, lines))
            heading = m.group(2).strip()
            lines = []
        else:
            lines.append(line)
    if any(l.strip() for l in lines):
        sections.append((heading, lines))

    chunks = []
    for n, (head, sec_lines) in enumerate(sections):
        content = "\n".join(sec_lines).strip()
        prefix = title if head == title else f"{title} - {head}"
        chunks.append(
            Chunk(doc_id=doc_id, chunk_id=f"{doc_id}#{n}", heading=head,
                  text=f"{prefix}\n{content}")
        )
    return chunks


def load_kb(path: Path | str = KB_DIR) -> dict[str, Document]:
    """Load every ``*.md`` file in ``path`` into a dict keyed by document id."""
    path = Path(path)
    docs: dict[str, Document] = {}
    for file in sorted(path.glob("*.md")):
        doc = parse_document(file.read_text(encoding="utf-8"), source=str(file))
        if doc.id in docs:
            raise ValueError(f"duplicate document id '{doc.id}' in {file}")
        docs[doc.id] = doc
    if not docs:
        raise ValueError(f"no knowledge-base documents found in {path}")
    return docs


def all_chunks(docs: dict[str, Document]) -> list[Chunk]:
    return [chunk for doc in docs.values() for chunk in doc.chunks]
