# 0006 — Local semantic/fuzzy search tool

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none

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
