"""Simple RAG: store and retrieve requirement snippets for generation context."""

import json
import re
from pathlib import Path
from typing import List, Optional


class RAGService:
    def __init__(self, knowledge_dir: Path):
        self.knowledge_dir = knowledge_dir
        self.knowledge_dir.mkdir(parents=True, exist_ok=True)
        self._index_path = self.knowledge_dir / "index.json"
        self._documents: List[dict] = self._load_index()

    def _load_index(self) -> List[dict]:
        if self._index_path.exists():
            with open(self._index_path, encoding="utf-8") as f:
                return json.load(f)
        return []

    def _save_index(self) -> None:
        with open(self._index_path, "w", encoding="utf-8") as f:
            json.dump(self._documents, f, indent=2)
    #tokenize the text
    def _tokenize(self, text: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]+", text.lower()))
    #add the document to the index
    def add_document(self, text: str, source: str, metadata: Optional[dict] = None) -> str:
        doc_id = f"doc_{len(self._documents) + 1}"
        entry = {
            "id": doc_id,
            "source": source,
            "text": text,
            "metadata": metadata or {},
            "tokens": list(self._tokenize(text)),
        }
        self._documents.append(entry)
        self._save_index()
        return doc_id
    #retrieve the documents from the index
    def retrieve(self, query: str, top_k: int = 3) -> List[dict]:
        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        scored = []
        for doc in self._documents:
            doc_tokens = set(doc.get("tokens", []))
            overlap = len(query_tokens & doc_tokens)
            if overlap > 0:
                scored.append((overlap, doc))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [doc for _, doc in scored[:top_k]]
    #get the context for the query
    def get_context_for_query(self, query: str, top_k: int = 3) -> str:
        docs = self.retrieve(query, top_k=top_k)
        if not docs:
            return ""
        parts = []
        for doc in docs:
            parts.append(f"[Source: {doc['source']}]\n{doc['text'][:2000]}")
        return "\n\n---\n\n".join(parts)

    def index_requirement_file(self, file_path: Path, text: str) -> str:
        return self.add_document(
            text=text,
            source=str(file_path.name),
            metadata={"path": str(file_path)},
        )
