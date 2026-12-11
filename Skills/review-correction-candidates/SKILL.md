---
name: review-correction-candidates
description: Scan the session transcript for correction/iteration-shaped language, fan the staged candidates out to fresh classification subagents (true positive / false positive / red herring), then present confirmed candidates for logging. Report only — never writes to session.json itself. Use from end-session's Back-fill step, or whenever the engineer asks to check the transcript for unlogged corrections.
argument-hint: "(none — resolves the current session's transcript automatically)"
---

# Review Correction Candidates

Paths are relative to the AIAgentCoreRules root (the parent of the `Rules/` folder that holds
`MetaRouter.md`).

```yaml
how_to_run:
  tool:      "python3 <core>/Tools/correction-candidates/correction_candidates.py <main-transcript.jsonl> [subagent-transcript.jsonl ...]"
  transcript: "The running session's transcript_path is in its session.json (Session tracking
               block, or `python3 <script> path`). Subagent transcripts, if any, sit in a sibling
               directory named after the session id — pass them too if you want their turns
               scanned, not just the main thread's."
  output:    "Tool prints the Markdown report to stdout and, if --out-json/--out-md are given, writes both formats to disk. Pick an output path per the 'where it lands' note below."
  rerun:     "Safe to run anytime — read-only over the transcript, writes only to its own report output path, never to session.json. Re-run after more of the session has happened to catch later corrections."
```

## Steps

1. **Run the tool** against the session's main transcript (and subagent transcripts if present),
   writing the JSON report to a scratch path (see "where it lands" below).
2. **Classify each candidate with a fresh subagent, in parallel, one per candidate (or a small
   batch per agent if there are many).** Each subagent sees only that candidate's matched turn,
   its `context_before`/`context_after`, and the matched phrase — not the rest of this
   conversation — and returns one verdict:
   - **true-positive** — a real correction or deliberate pivot that should be logged.
   - **false-positive** — the phrase matched but the turn isn't actually a correction (e.g. "that's
     wrong" referring to a bug in the code, not to the agent's prior claim or approach).
   - **red-herring** — matched language, but already covered by an existing `session.json` entry
     or by a Corrections row already drafted in this retro — do not log it again.
   Use the lowest-effort model tier available for this fan-out: the judgment is narrow
   (does this one turn, in this context, describe a rejection/retraction/pivot?), not open-ended.
3. **Present a summary table in chat**: `file:line` · kind · party · verdict · matched phrase.
   Note how many of each verdict there were.
4. **Never log a candidate yourself without the verdict.** For each `true-positive` the engineer
   confirms, log it the normal back-fill way:
   `python3 <core>/Tools/session-lifecycle/session_lifecycle.py note --kind <kind> --source retro "<what went wrong> → <root cause>"`.
   The candidate's `kind` field maps directly to `--kind`; `--source` is always `retro` here,
   regardless of the candidate's `party` (which only says whose language matched, not who is
   logging it).

## Where the report lands

- Normal session (not a background job, working in a writable checkout): write under that
  project's own reports convention if one exists, otherwise ask the engineer where to put it.
- Background job where the host project's gitignored report folders are not writable even
  through the worktree symlink: write to `$CLAUDE_JOB_DIR/tmp/correction_candidates/` instead,
  and hand off the finished report with a one-line `! cp` command for the engineer to place it
  wherever they want it kept.

## Non-goals

- Not a substitute for logging live, in the moment — see `[DELEGATE]`/`self_log` in
  `Rules/MetaRouter.md`. This is a second-pass safety net for the Back-fill step, not a
  replacement for calling `note --source agent` live when a correction happens.
- Not a keyword linter with guaranteed recall — the pattern list is a starting set of common
  rejection/retraction/pivot phrasings, not an exhaustive detector. A session with no candidates
  is not proof the session had no unlogged corrections; the engineer's own read of the transcript
  during Step 2 of `/end-session` still matters.
- Does not touch `session.json`, `retro.md`, or any transcript file itself — logging a confirmed
  candidate is a separate, explicit `note` call.
