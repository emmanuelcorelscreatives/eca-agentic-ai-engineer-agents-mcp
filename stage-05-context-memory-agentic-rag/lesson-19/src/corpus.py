"""Knowledge-base document loader and code-aware tokenizer."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")


@dataclass(frozen=True)
class Document:
    doc_id: str
    title: str
    category: str
    tags: tuple[str, ...]
    content: str
    source_path: str


def tokenize(text: str) -> list[str]:
    """Lowercase tokenizer that preserves error codes like ERR_POOL_4092 and MCP-E-301."""
    raw_tokens = TOKEN_PATTERN.findall(text.lower())
    tokens: list[str] = []
    for tok in raw_tokens:
        tokens.append(tok)
        if "-" in tok or "_" in tok:
            for part in re.split(r"[-_]", tok):
                if len(part) >= 2 and not part.isdigit():
                    tokens.append(part)
    return tokens


def default_docs_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "docs"


def load_corpus(docs_dir: Path | None = None) -> list[Document]:
    """Load all markdown runbooks and specs from data/docs/."""
    target = docs_dir or default_docs_dir()
    documents: list[Document] = []
    for path in sorted(target.glob("*.md")):
        raw = path.read_text(encoding="utf-8").strip()
        header_block, _, body = raw.partition("\n\n")
        meta: dict[str, str] = {}
        for line in header_block.splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                meta[key.strip().lower()] = val.strip()
        tags = tuple(t.strip() for t in meta.get("tags", "").split(",") if t.strip())
        documents.append(
            Document(
                doc_id=meta["id"],
                title=meta["title"],
                category=meta.get("category", "General"),
                tags=tags,
                content=body.strip(),
                source_path=path.name,
            )
        )
    documents.sort(key=lambda d: d.doc_id)
    return documents
