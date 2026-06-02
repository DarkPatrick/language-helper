from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown"}


@dataclass(slots=True)
class DocumentSnippet:
    path: Path
    text: str


class DocumentRepository:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def search(self, query: str = "", *, limit: int = 5) -> list[DocumentSnippet]:
        snippets: list[DocumentSnippet] = []
        query_words = [word.lower() for word in query.split() if len(word) > 2]
        for path in sorted(self.root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            compact = " ".join(text.split())
            if not compact:
                continue
            haystack = compact.lower()
            if query_words and not any(word in haystack for word in query_words):
                continue
            snippets.append(DocumentSnippet(path=path, text=compact[:1200]))
            if len(snippets) >= limit:
                break
        return snippets

    def context_block(self, query: str = "", *, limit: int = 5) -> str:
        snippets = self.search(query, limit=limit)
        if not snippets:
            return "Пользовательские обучающие документы пока не загружены."
        return "\n\n".join(f"{snippet.path.name}: {snippet.text}" for snippet in snippets)

