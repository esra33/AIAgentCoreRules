# 0008 — First-class Codex adapter parity

- **Priority:** Medium
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none

## Problem

`Tools/setup/install.py --agent codex|both` is the only Codex support today —
Codex is an installer flag, not a parallel adapter. `engineering-support-kit`
(`~/Documents/Projects/engineering-support-kit`) treats Codex, Claude, Gemini,
JetBrains, and shell as five equally-thin adapters over one shared core.

JF (`~/Documents/Projects/JF`) has a working, low-cost pattern for this:
every skill under `CodexSkills~/` ships a `SKILL.md` (structurally identical
to Claude Code's convention) plus a Codex-only `agents/openai.yaml` sibling
file (display name, default prompt, optional `allow_implicit_invocation`).
Per the JF audit, only the Codex-only side-file needs adding — the
`SKILL.md` body format doesn't need to be rewritten to port this.

## Build

- Add an optional `agents/openai.yaml` sibling to each `Skills/*/SKILL.md`
  only where Codex's invocation needs actually differ from Claude's (display
  name, default prompt, `allow_implicit_invocation`) — most skills may need
  no changes at all.
- Update `Tools/setup/install.py`'s `--agent codex` path to place these
  `agents/openai.yaml` files alongside the existing Claude wiring when
  installing into a host project, instead of just toggling a flag with no
  corresponding artifacts.

## Acceptance criteria

- At least one Skill (pick one with meaningfully different Codex invocation
  needs, e.g. one with a slash-command trigger that doesn't map cleanly to
  Codex's implicit-invocation model) has a working `agents/openai.yaml` and
  is confirmed invokable from a Codex CLI session.
- `install.py --agent codex` actually copies/symlinks the new
  `agents/openai.yaml` files into the host project, verified by inspecting
  the installed output.
