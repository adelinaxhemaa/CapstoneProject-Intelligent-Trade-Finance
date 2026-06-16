from __future__ import annotations

import hashlib
import math
import re

from .config import load_ucp_rules

_EMBED_DIM = 256


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class DeterministicEmbedder:
    name = "deterministic-hash-256"

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * _EMBED_DIM
        tokens = _tokenize(text)
        for token in tokens:
            digest = hashlib.sha1(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % _EMBED_DIM
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(component * component for component in vector))
        if norm == 0:
            return vector
        return [component / norm for component in vector]


class SentenceTransformerEmbedder:
    name = "all-MiniLM-L6-v2"

    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer("all-MiniLM-L6-v2")

    def embed(self, text: str) -> list[float]:
        return self._model.encode(text, normalize_embeddings=True).tolist()


def _build_embedder():
    try:
        return SentenceTransformerEmbedder()
    except Exception:
        return DeterministicEmbedder()


class RuleVectorStore:
    def __init__(self) -> None:
        self.embedder = _build_embedder()
        self.backend = "memory"
        self._collection = None
        self._rules = self._load_rules()
        self._init_chroma()

    def _load_rules(self) -> list[dict[str, str]]:
        rules = load_ucp_rules().get("rules", [])
        prepared = []
        for rule in rules:
            prepared.append(
                {
                    "id": rule["id"],
                    "article": rule.get("article", ""),
                    "title": rule.get("title", ""),
                    "text": " ".join(rule.get("text", "").split()),
                    "check": rule.get("check", ""),
                }
            )
        return prepared

    def _init_chroma(self) -> None:
        try:
            import chromadb

            client = chromadb.EphemeralClient()
            try:
                client.delete_collection("ucp_rules")
            except Exception:
                pass
            collection = client.create_collection(name="ucp_rules", metadata={"hnsw:space": "cosine"})
            documents = [f"{rule['title']}. {rule['text']}" for rule in self._rules]
            embeddings = [self.embedder.embed(doc) for doc in documents]
            metadatas = [
                {"article": rule["article"], "title": rule["title"], "check": rule["check"]} for rule in self._rules
            ]
            collection.add(
                ids=[rule["id"] for rule in self._rules],
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas,
            )
            self._collection = collection
            self.backend = "chromadb"
        except Exception:
            self._collection = None
            self.backend = "memory"

    def retrieve(self, query: str, k: int = 3) -> list[dict[str, str]]:
        if self._collection is not None:
            result = self._collection.query(
                query_embeddings=[self.embedder.embed(query)], n_results=min(k, len(self._rules))
            )
            ids = result.get("ids", [[]])[0]
            return [rule for rule_id in ids for rule in self._rules if rule["id"] == rule_id]
        query_vector = self.embedder.embed(query)
        scored = []
        for rule in self._rules:
            doc_vector = self.embedder.embed(f"{rule['title']}. {rule['text']}")
            score = sum(a * b for a, b in zip(query_vector, doc_vector, strict=False))
            scored.append((score, rule))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [rule for _, rule in scored[:k]]

    def rule_by_check(self, check: str) -> dict[str, str] | None:
        for rule in self._rules:
            if rule["check"] == check:
                return rule
        return None


_store: RuleVectorStore | None = None


def get_rule_store() -> RuleVectorStore:
    global _store
    if _store is None:
        _store = RuleVectorStore()
    return _store
