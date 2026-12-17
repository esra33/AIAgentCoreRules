# 0031 — Investigate using batch API calls

- **Priority:** Medium
- **Effort:** Small
- **Lane:** investigation
- **Depends on:** none
- **Status:** Open

## Problem

Investigate how we can leverage batch calls
(`https://platform.claude.com/docs/en/build-with-claude/batch-processing`) in our current tools
to improve performance and reduce costs, and research if there is an equivalent in Codex.

Confirmed against the live tooling: nothing in this repo calls the Anthropic or OpenAI APIs
directly today. An exhaustive grep for `anthropic`, `openai`, `ANTHROPIC_API_KEY`,
`OPENAI_API_KEY`, `messages.create`, `batches.create`, `client.messages`, and
`import anthropic`/`import openai` across every `.py`/`.js`/`.ts`/`.sh`/`.json`/`.md` file
returns zero hits, including in `Documentation/`. Every place this repo "calls an LLM" is CLI
subprocess invocation through one chokepoint, `Tools/session-lifecycle/resume_launch.py`'s
`build_command()` (`command = ["codex"] if agent == "codex" else ["claude"]`, optional
`--model <name>`, prompt appended as the final argv element) — reused by
`Tools/dashboard/agent_launch.py`, `Tools/dashboard/dashboard_server.py`,
`Tools/session-lifecycle/launch_config.py`, `Tools/doc-review/project_server.py`,
`Tools/new-session/new_session.py`, `Tools/setup/install.py`, and
`Tools/session-support/session_monitor.py`. `spawn_terminal` opens a macOS `Terminal.app` window
via AppleScript and runs the CLI as an interactive, multi-turn, tool-using agent session — not a
single programmatic completion call. `Tools/semantic-search/` is the one place with its own HTTP
client, but it POSTs to a local Ollama instance (`/api/embed` on `http://localhost:11434`), which
has no bearing on Anthropic's or OpenAI's batch APIs. "Batch" elsewhere in this repo
(`Skills/publish-batch`, `Tools/feature-state/feature_state.py`) means grouping file/PR work, not
an LLM batch API.

This matters because the Anthropic Message Batches API (and OpenAI's analogous Batch API) are
built for asynchronous, non-interactive, single-turn requests submitted in bulk (e.g.
classification, summarization, embedding jobs) with up to a 24-hour turnaround in exchange for a
cost discount — not for the interactive, tool-using, multi-turn agent sessions every `claude`/
`codex` invocation in this repo actually is. There is no existing high-volume loop of discrete,
independent, single-turn API calls anywhere in the codebase for a batch API to attach to; the
closest candidate is `agent_launch.py`'s `compliment_backlog()` (which produced this very file),
but that spawns a full interactive agentic session per item, which batch APIs do not support.

## Build

- Answer, with citations, whether any current or reasonably near-future workload in this repo is
  actually shaped like a batch job: a set of independent, single-turn, non-interactive prompts
  (not an agentic session) issued in bulk. Check candidates already touching repeated/bulk LLM
  work even though they don't call an API directly today — e.g. `compliment_backlog()`
  (`Tools/dashboard/agent_launch.py`), the MetaReview process's per-session retro synthesis
  (`Processes/MetaReview.md`), and `Skills/pr-comment-intake`'s classification step (confirm
  whether that classification is already purely rule-based via `classify_bucket()` in
  `Tools/doc-review/pr_notes.py`, which Backlog 0005's resolution suggests it is).
- If no current workload fits, say so plainly and record what *would* have to change for one to
  fit — e.g. a tool that needs to call the Anthropic SDK directly for bulk, non-agentic work
  (classification, summarization, embedding) rather than spawning a `claude`/`codex` CLI session
  per item.
- Research the Anthropic Message Batches API's actual constraints (turnaround time, supported
  request shape, pricing discount, whether tool use / multi-turn conversations are supported at
  all) directly from the docs link in the Problem statement, not from memory.
- Research whether Codex (the OpenAI Codex CLI this repo already shells out to, distinct from
  OpenAI's general Batch API for Chat Completions/Responses) has an equivalent bulk/async
  submission mode, and whether that equivalent is reachable from a CLI-driven workflow the way
  this repo uses Codex today, or only via direct OpenAI API access this repo doesn't have.
- Produce the recommendation as an Investigation Mode output document under
  `Assets/GitIgnoreAssets/DesignDocuments/` (resolve the exact root via
  `Tools/setup/project_config.py --project <project-root> get design_documents`), per
  `Rules/InvestigationMode.md` — not code, and not a rewrite of this backlog item's own Problem
  section.

## Acceptance criteria

- The output document states a clear adopt-now / not-yet-applicable verdict, grounded in the
  finding that this repo currently has no direct LLM SDK call sites — it does not recommend
  adopting a batch API against a workload that doesn't exist.
- If any workload is identified as a plausible future fit, the document names it specifically
  (file/function) and states what would need to change (CLI-spawned agent session → direct SDK
  call) before batching would even be applicable there.
- The document states the Anthropic Message Batches API's turnaround and request-shape
  constraints, and whether Codex has a usable equivalent reachable from this repo's existing
  Codex CLI usage, each cited to its source (docs URL or `--help` output), not asserted from
  memory.
- A trigger condition is named for revisiting this later (e.g. "if a tool starts calling the
  Anthropic/OpenAI SDK directly for bulk non-agentic work"), consistent with how Backlog 0009
  closed out its own "not yet" recommendation.
