# Semantic Search

Local, Ollama-backed meaning-match fallback for a concept query that an exact
`codeindex.py`/`usages.py`/`grep` query comes up empty for — "what handles checkpoint-resume
logic" has no literal string to search for; this embeds the query and ranks indexed chunks by
cosine similarity instead. No cloud dependency: the embedding model runs locally through
[Ollama](https://ollama.com).

Routing for this tool is documented in exactly one place — `Rules/CoreTags.md`'s `[TRIM]` tag —
not restated here. Full usage, requirements and current verification status:
[[22_SemanticSearch|Documentation/22_SemanticSearch.md]].

## Naming

Shared engines are prefixed `_` (`_semantic_index_engine.py`, `_lookup_engine.py`), matching the
`unity-tools/codeindex.py` → `_index_engine.py` convention. `index_build.py` and `lookup.sh` are
the CLI entry points; `ollama_setup.py` is the one shared place readiness is checked and
optionally installed.

Every script runs on stock `python3` with no third-party packages.

## Scripts

| Script | Purpose |
|---|---|
| `index_build.py` | Build/refresh a content-hash-incremental semantic index over a set of source paths |
| `lookup.sh` | Embed a natural-language query and rank the index by cosine similarity |
| `ollama_setup.py` | Check/install the local Ollama CLI, service and embedding model |
| `_semantic_index_engine.py` | Chunking, hashing, the `/api/embed` HTTP call, and the index JSON format |
| `_lookup_engine.py` | Cosine-similarity ranking over a built index |

## Running them

```bash
python3 Tools/semantic-search/ollama_setup.py check
python3 Tools/semantic-search/index_build.py Rules Processes Documentation Skills Tools
Tools/semantic-search/lookup.sh "checkpoint-resume logic"
```

## Tests

```bash
python3 -m unittest discover -s Tools/semantic-search/tests -p 'test_*.py'
```

Every embed call is dependency-injected (`embed_fn`), so the suite proves chunking, hashing,
incremental reuse, and ranking — including a fake local Ollama HTTP server for genuine
wire-format coverage — without a real network call or a real Ollama install.

---

**Source files:** `Tools/semantic-search/`
