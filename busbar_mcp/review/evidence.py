"""Chunk and retrieve cited synthetic evidence with an offline vector option."""

import hashlib
import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

import httpx

DOCUMENTS = Path(__file__).resolve().parents[2] / "fixtures/review_documents.json"


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def offline_vector(text):
    vector = [0.0] * 128
    for token, count in Counter(words(text)).items():
        digest = hashlib.blake2b(token.encode(), digest_size=2).digest()
        vector[int.from_bytes(digest, "big") % len(vector)] += count
    return vector


def cosine(a, b):
    norm = math.sqrt(sum(x*x for x in a) * sum(y*y for y in b))
    return sum(x*y for x, y in zip(a, b, strict=True)) / norm if norm else 0.0


@lru_cache(maxsize=4)
def chunks(path):
    result = []
    for doc in json.loads(Path(path).read_text(encoding="utf-8")):
        tokens = doc["text"].split()
        for offset in range(0, len(tokens), 60):
            result.append({
                **doc, "text": " ".join(tokens[offset:offset+75]),
                "citation": f'{doc["id"]} Rev {doc["revision"]} · {doc["section"]} · passage {offset//60+1}',
            })
    return result


def retrieve(query, scope, embed=None, path=DOCUMENTS):
    candidates = [c for c in chunks(path) if c["scope"] in (scope, "all")]
    if not candidates:
        return []
    vectors = (embed or (lambda batch: [offline_vector(t) for t in batch]))(
        [query, *[c["text"] for c in candidates]]
    )
    query_words = set(words(query))
    ranked = []
    for candidate, vector in zip(candidates, vectors[1:], strict=True):
        passage = set(words(candidate["text"]))
        lexical = len(query_words & passage) / max(1, len(query_words))
        semantic = cosine(vectors[0], vector)
        if lexical or semantic > 0:
            ranked.append((0.55*lexical + 0.45*semantic, candidate))
    # Prefer change-specific evidence in reranking so conflicting records stay visible.
    ranked.sort(key=lambda item: (item[1]["scope"] == scope, item[0]), reverse=True)
    return [{"citation": c["citation"], "excerpt": c["text"][:500]}
            for _, c in ranked[:3]]


class Models:
    """OpenAI-compatible local or hosted endpoints configured independently."""

    def __init__(self, env):
        self.env = env

    def call(self, role, route, body):
        prefix = f"BUSBAR_{role}"
        model = self.env.get(f"{prefix}_MODEL")
        if not model:
            return None
        base = self.env[f"{prefix}_URL"].rstrip("/")
        key = self.env.get(f"{prefix}_KEY")
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        response = httpx.post(f"{base}/{route}", json={"model": model, **body},
                              headers=headers, timeout=12)
        response.raise_for_status()
        return response.json()

    def chat(self, role, instruction, payload):
        result = self.call(role, "chat/completions", {"messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": json.dumps(payload)},
        ]})
        return json.loads(result["choices"][0]["message"]["content"]) if result else None

    def embeddings(self, texts):
        result = self.call("EMBED", "embeddings", {"input": texts})
        if result is None:
            return [offline_vector(text) for text in texts]
        return [item["embedding"] for item in sorted(result["data"], key=lambda item: item["index"])]
