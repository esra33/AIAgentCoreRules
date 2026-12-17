# Create syntax-style output templates for conversational responses

- **Priority:** Low
- **Effort:** Medium
- **Lane:** small_task
- **Status:** Open

## Problem

Basically this would allow the user to create syntax output templates that the agent would use for its conversational outputs.

For example a syntax style would be the one used in Warhammer 40k by the servitors and cogitators.

Another would be the one from the Fallout games and series.

And so on.

## Build

- Add a new `Rules/SyntaxStyles/` directory, one file per template (e.g. `Warhammer40k.md`,
  `Fallout.md`), each tagged `## apply: on-demand` like [[BacklogFormat]] and [[InvestigationMode]]
  — loaded only while a style is active, never always-on.
- Each style file defines the flavor text wrapper only: vocabulary, sentence cadence, framing
  devices (e.g. "COGITATION COMPLETE // ADEPTUS MECHANICUS" headers, Pip-Boy-style status
  readouts). It must not redefine content rules — it decorates the same information the agent
  would otherwise report.
- Add a toggle, e.g. a `/syntax-style <name|off>` skill/command, modeled on how existing
  commands like `/start-session` set session state via
  `Tools/session-lifecycle/session_lifecycle.py` — store the active style (if any) as part of
  the session's tracked state so it is visible in the session folder, not hidden process state.
- Default is off at the start of every session; nothing persists across sessions unless the
  engineer explicitly re-invokes the command.
- Scope the effect strictly to ordinary conversational prose. It must never alter: code,
  file contents, commit messages, PR descriptions, backlog items, or any structured
  human-facing report covered by [[Reporting]]'s `[REPORT]` tag — those keep their own format
  regardless of the active syntax style.
- Ship at least the two styles named in the Problem section (Warhammer 40k servitor/cogitator,
  Fallout Pip-Boy) as the initial template set, plus a short README in `Rules/SyntaxStyles/`
  explaining how to add a new one.
- Document the command and the available styles in `Documentation/` alongside the other
  command write-ups.

## Acceptance criteria

- `/syntax-style <name>` switches the agent's conversational flavor text to that template for
  the remainder of the session; `/syntax-style off` reverts to plain output. Both take effect
  within the same turn they're requested.
- At least two style templates exist as separate files under `Rules/SyntaxStyles/`, each
  loaded on-demand per [[MetaRouter]]'s loading conventions — not part of the always-loaded
  CLAUDE.md chain.
- With a style active, code blocks, file contents, commit messages, and any [[Reporting]]
  structured report remain byte-for-byte unaffected by the style — only ordinary chat prose
  changes.
- A new session starts with no style active (default off) unless the engineer sets one.
- Adding a new style requires only a new file under `Rules/SyntaxStyles/` plus a README entry
  — no changes to the toggle mechanism itself.
