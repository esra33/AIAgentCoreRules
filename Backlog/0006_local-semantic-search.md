# 0006 — Local semantic/fuzzy search tool

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none
- **Status:** Checkpoint — implemented and unit-tested, pending engineer's live Ollama
  verification run (see Resolution below)

## Problem

`Tools/unity-tools/codeindex.py` and `Tools/unity-tools/usages.py` are exact,
grep/AST-style lookups — they answer "where is type X declared" but not
"what code handles something like checkpoint-resume logic" when the exact
name isn't known.

JF (`~/Documents/Projects/JF`) has a local, Ollama-backed semantic layer:
`ollama_semantic_index_build.py` / `ollama_code_semantic_index_build.sh` /
`ollama_semantic_lookup.sh` / `ollama_doc_summarize.sh` /
`ollama_review_comment_classifier.sh` — fuzzy, meaning-based search and
classification with no cloud dependency. AIAgentCoreRules has no equivalent.

Note (from the JF audit): JF's own routing logic for these helpers is
duplicated across at least 3 places (a `session-start` skill, `AGENTS.md`,
and `task_tool_router.py`). Route this tool through `Rules/MetaRouter.md`'s
existing single router instead of replicating JF's duplication.

## Build

- `Tools/semantic-search/index_build.py` — builds a local embedding index
  (Ollama-based, matching JF's zero-cloud-dependency approach) over code and
  `Documentation/`/`Rules/`/`Processes/` content.
- `Tools/semantic-search/lookup.sh` — queries the index for a natural-language
  description, returns ranked file/line candidates.
- Reference it from `Rules/CoreTags.md`'s `[TRIM]`/`[DELEGATE]` guidance as
  the fallback when an exact `codeindex.py`/`usages.py` query comes up empty
  — a single reference point, not duplicated routing logic.
- Optionally wire as an enrichment step in `Skills/audit` and
  `Skills/pr-review` for "does something like this already exist elsewhere"
  checks.

## Acceptance criteria

- `lookup.sh` given a natural-language query (not an exact symbol name)
  returns relevant file/line candidates that a plain `grep`/`codeindex.py`
  query for the same intent would miss.
- The only place this tool's routing is documented is
  `Rules/MetaRouter.md` (or a rule file it points to) — no duplicate routing
  table introduced elsewhere.

## Resolution — checkpoint, not closed (2026-12-11)

**Status: Implemented and unit-tested; pending the engineer's live verification run on a
machine with Ollama installed.** Not set to Resolved — this is a deliberate checkpoint per the
engineer's explicit request mid-task (no permission to install Ollama on this machine; wants to
finish the live verification on their own machine via Codex).

Built, all stdlib-only, no third-party packages:

- `Tools/semantic-search/_semantic_index_engine.py` — chunking (paragraph for `.md`/`.txt`, line
  groups elsewhere), content-hash incremental reuse, the Ollama `/api/embed` HTTP call, index
  JSON format `aiagentcorerules-semantic-index-v1`.
- `Tools/semantic-search/index_build.py` — CLI over the engine.
- `Tools/semantic-search/_lookup_engine.py` — cosine-similarity ranking.
- `Tools/semantic-search/lookup.sh` — query entry point.
- `Tools/semantic-search/ollama_setup.py` — the one shared place readiness is checked and
  (optionally, interactively) installed; used by `index_build.py`, `lookup.sh`, and
  `Tools/setup/install.py`'s new `--semantic-search yes|no` installer step (silent by default —
  skipped with no effect unless the engineer opts in, preserving the installer's existing
  idempotence guarantees).
- Full test suite (`Tools/semantic-search/tests/`, 46 tests; `Tools/setup/test_install_semantic_search.py`,
  5 tests) — all passing, run with every embed call dependency-injected against a real local
  `FakeOllamaServer` HTTP double, never a mocked-out internals or a real Ollama install.
- Docs: `Documentation/22_SemanticSearch.md` (new page), linked from `00_Overview.md` and
  `01_Setup.md`; single routing reference added to `Rules/CoreTags.md`'s `[TRIM]` tag (which
  `Rules/MetaRouter.md` already loads unconditionally) — no second routing table.
- `Tools/semantic-search/README.md` added, matching the `Tools/unity-tools/README.md` shape.

**Acceptance criterion #1** (finds what grep/codeindex would miss) is proven mechanically, not
live: `Tools/semantic-search/tests/test_lookup_engine.py::RankingBeatsLiteralOverlapTests` uses a
synonym-aware fake embedding where the query and the correct chunk share **zero** literal words,
while a distractor chunk that *does* share a literal word with the query but is semantically
unrelated scores lower — the exact case a plain grep cannot handle. What has **not** been run is
a real natural-language query against a real embedding model over this repo's actual content,
because Ollama is not installed on this machine and installing it here needs permissions the
engineer doesn't currently have.

**Acceptance criterion #2** (single routing reference) is met: `Rules/CoreTags.md`'s `[TRIM]` tag
is the only place routing to this tool is documented, pointing at
`Documentation/22_SemanticSearch.md` for details — no duplicate table.

**To close this out**, on a machine where Ollama can be installed:

```bash
python3 Tools/semantic-search/ollama_setup.py install        # or let install.py's prompt offer it
python3 Tools/semantic-search/index_build.py Rules Processes Documentation Skills Tools
Tools/semantic-search/lookup.sh "<a concept query a grep for its words would miss>"
```

Then update `Documentation/22_SemanticSearch.md`'s "Current verification status" section with
the result, and flip this item's Status to Resolved.
