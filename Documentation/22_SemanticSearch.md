# Semantic Search

`Tools/semantic-search/` is a local, Ollama-backed meaning-match fallback for when an exact
`codeindex.py`/`usages.py`/`grep` query for a *concept* — not a known symbol name — comes up
empty. "What handles checkpoint-resume logic" has no exact string to search for; this embeds
the question and ranks indexed chunks by cosine similarity instead. No cloud dependency: the
embedding model runs locally through [Ollama](https://ollama.com).

This is the single place this tool's routing is documented, pointed at from
`Rules/CoreTags.md`'s `[TRIM]` tag (which `Rules/MetaRouter.md` already loads unconditionally)
— not a second routing table.

## Requirements

- Local `ollama` CLI + service, with an embedding model pulled (default
  `qwen3-embedding:0.6b`, matching the reference implementation this was modeled on so a
  machine that already has it pulled elsewhere doesn't need a second download).
- Stock `python3` for everything else — no third-party packages.

Check readiness any time with `python3 Tools/semantic-search/ollama_setup.py check`, or set it
up with `python3 Tools/semantic-search/ollama_setup.py install` (prompts on a real terminal;
`--yes`/`--no` for scripts). `Tools/setup/install.py`'s installer offers the same install step
once, interactively, only when Ollama isn't already ready — declining or running
non-interactively with no `--semantic-search` flag skips it silently, the same as any other
runtime dependency install.py doesn't otherwise track.

## Building an index

```bash
python3 Tools/semantic-search/index_build.py Rules Processes Documentation Skills Tools
python3 Tools/semantic-search/index_build.py --incremental Rules Processes   # reuse unchanged files' embeddings
```

Defaults to `.md`/`.py`/`.sh` files; add more with `--include-suffix`, or start from nothing
with `--clear-default-suffixes`. `.md`/`.txt` chunk by paragraph; everything else chunks by
line groups sized to `--chunk-chars` (default 1200). Writes to
`<project root>/GitIgnoreReports/SemanticSearch/index.json` by default (the project root is
found the same way `install.py`/`session_lifecycle.py` find it — git, never the raw shell cwd)
— override with `--output`.

## Querying

```bash
Tools/semantic-search/lookup.sh "checkpoint-resume logic"
Tools/semantic-search/lookup.sh --top-k 8 "how does the doc-drift loop decide what's stale"
```

Returns JSON: `query`, `model`, `index_model`, and `top_matches` (`source_path`, `chunk_id`,
`score`, `excerpt` per match, ranked highest-first). Resolves `--index` to the same default
`index_build.py` writes to when omitted.

## How it's built

- `_semantic_index_engine.py` — chunking, content-hash incremental reuse, the Ollama
  `/api/embed` HTTP call, and the index JSON format (`"aiagentcorerules-semantic-index-v1"`).
- `index_build.py` — CLI over the engine.
- `_lookup_engine.py` — cosine-similarity ranking over an index; CLI entry for `lookup.sh`.
- `ollama_setup.py` — the one place readiness is checked and (optionally) installed; shared by
  `index_build.py`, `lookup.sh`, and the installer's optional step.

Every embed call is injectable (`embed_fn`), so `Tools/semantic-search/tests/` proves the
chunking, hashing, incremental-reuse and ranking logic — including a test that a query sharing
*zero* literal words with the right chunk still outranks a chunk that *does* share a literal
word but is off-topic, the exact thing a plain grep cannot do — against a tiny local fake
Ollama server, never a real network call or a real Ollama install.

## Current verification status

Built and unit-tested without a live Ollama instance (none was available where this was built).
The mechanism — chunking, hashing, incremental reuse, cosine-similarity ranking, and the
installer's optional setup step — is proven by the test suite above. What is **not yet**
verified is a real natural-language query against a real embedding model on this repo's actual
content. That run is the engineer's to do once, on a machine with Ollama set up:

```bash
python3 Tools/semantic-search/ollama_setup.py install        # or let the installer offer it
python3 Tools/semantic-search/index_build.py Rules Processes Documentation Skills Tools
Tools/semantic-search/lookup.sh "<a concept query a grep for its words would miss>"
```

Update this section (and `Backlog/0006_local-semantic-search.md`'s resolution) once that run
has happened and the result is known.

---

← [[21_DocDrift|Doc Drift Tool]] · [[00_Overview|Overview]]
