#!/usr/bin/env python3
"""
Cosine-similarity ranking over a semantic-search index (_semantic_index_engine.py's
"aiagentcorerules-semantic-index-v1" format). CLI entry point for lookup.sh; every function
here is also directly importable for tests, with embed_fn injectable so a test never needs a
real Ollama service.

Usage
  _lookup_engine.py --index INDEX --model M --base-url URL "<natural language query>"
"""

import argparse
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _semantic_index_engine as engine  # noqa: E402

REQUIRED_CHUNK_KEYS = {"source_path", "chunk_id", "text", "embedding"}


def cosine_similarity(left, right):
    if len(left) != len(right):
        raise engine.EngineError("embedding dimension mismatch between query and index")
    numerator = sum(a * b for a, b in zip(left, right))
    left_magnitude = math.sqrt(sum(a * a for a in left))
    right_magnitude = math.sqrt(sum(b * b for b in right))
    if left_magnitude == 0 or right_magnitude == 0:
        return 0.0
    return numerator / (left_magnitude * right_magnitude)


def load_index(index_file):
    try:
        payload = json.loads(index_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise engine.EngineError(f"index file is invalid JSON: {error}") from error
    if payload.get("index_format") != engine.INDEX_FORMAT:
        raise engine.EngineError("unsupported index format")
    chunks = payload.get("chunks")
    if not isinstance(chunks, list) or not chunks:
        raise engine.EngineError("index file does not contain any chunks")
    return payload


def rank(payload, query_embedding, top_k):
    matches = []
    for chunk in payload["chunks"]:
        if not isinstance(chunk, dict) or set(chunk.keys()) != REQUIRED_CHUNK_KEYS:
            raise engine.EngineError("index chunk entry does not match the expected format")
        score = cosine_similarity(query_embedding, chunk["embedding"])
        matches.append({
            "source_path": chunk["source_path"], "chunk_id": chunk["chunk_id"],
            "score": score, "excerpt": chunk["text"],
        })
    matches.sort(key=lambda item: item["score"], reverse=True)
    trimmed = []
    for match in matches[:top_k]:
        excerpt = match["excerpt"].strip()
        if len(excerpt) > 240:
            excerpt = excerpt[:240].rstrip() + "..."
        trimmed.append({
            "source_path": match["source_path"], "chunk_id": match["chunk_id"],
            "score": round(match["score"], 6), "excerpt": excerpt,
        })
    return trimmed


def lookup(index_file, query, model, base_url, top_k, embed_fn=engine.embed_texts):
    payload = load_index(index_file)
    embeddings = embed_fn(base_url, model, [query])
    return {
        "query": query,
        "model": model,
        "index_model": payload.get("model"),
        "top_matches": rank(payload, embeddings[0], top_k),
    }


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--index", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("query")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    index_file = Path(args.index)
    if not index_file.is_file():
        print(f"error: index file not found: {index_file}", file=sys.stderr)
        return 1
    try:
        result = lookup(index_file, args.query, args.model, args.base_url.rstrip("/"), args.top_k)
    except engine.EngineError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
