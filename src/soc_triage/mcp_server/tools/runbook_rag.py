"""Retrieve relevant runbook passages for an alert.

MVP: BM25 (lexical) over runbook markdown — catches technique names/IDs that
embeddings miss. Upgrade path (see docs/architecture.md): add dense vectors +
reciprocal-rank fusion, then a cross-encoder reranker (biggest quality jump).
"""

from __future__ import annotations

from pathlib import Path

from rank_bm25 import BM25Okapi

from soc_triage.utils.logger import get_logger

logger = get_logger("runbook_rag")


class RunbookIndex:
    def __init__(self, runbook_dir: Path) -> None:
        self.docs: list[dict] = []
        for md in sorted(Path(runbook_dir).glob("*.md")):
            text = md.read_text(encoding="utf-8")
            self.docs.append({"id": md.stem, "text": text})
        corpus = [d["text"].lower().split() for d in self.docs] or [[""]]
        self.bm25 = BM25Okapi(corpus)
        logger.info("Indexed %d runbooks from %s", len(self.docs), runbook_dir)

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        if not self.docs:
            return []
        scores = self.bm25.get_scores(query.lower().split())
        pairs = zip(self.docs, scores, strict=False)
        ranked = sorted(pairs, key=lambda x: x[1], reverse=True)
        return [
            {"id": d["id"], "score": float(s), "snippet": d["text"][:400]}
            for d, s in ranked[:top_k]
            if s > 0
        ]
