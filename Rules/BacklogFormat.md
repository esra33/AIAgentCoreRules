## apply: on-demand — loaded by [[MetaRouter]]

# Backlog Item Format

Standard for documenting backlog items in this repository. Every `Backlog/*.md` file follows
this format to ensure consistency and machine-readability: metadata header, Problem section,
Build section, Acceptance criteria, and optional Resolution/Verification section once an item
is closed.

---

## Format Structure

### Metadata Header

Every backlog item begins with metadata on lines 1–6. The filename is `<number>_<slug>.md`;
the number is a zero-padded counter, and the slug is a hyphenated short title.

```markdown
# <number> — <Title (longer form)>

- **Priority:** <High|Medium|Low>
- **Effort:** <Small|Medium|Large>
- **Lane:** <lane_name>
- **Depends on:** <reference(s) or "none">
- **Status:** <Open|Resolved|Abandoned|Superseded|OnHold>
```

**Priority:** Relative urgency within the backlog. No weekly/sprint meaning — these are
accumulated ideas, not a sprint plan.

**Effort:** Rough complexity/time cost. "Small" is a few hours, "Medium" is 1–2 days,
"Large" is multi-day or multi-session.

**Lane:** Which workflow from [[MetaRouter]] the item fits (e.g., `small_task`, `large_task`,
`bug_fix`, `feature`, `investigation`).

**Depends on:** Items that must be resolved first, or "none". Reference as `0010` for a
sibling backlog item. Pairs naturally with another item can be noted (`pairs naturally
with 0002, 0003`) in the Problem section instead.

**Status:** One of `Open` (waiting to be worked), `Resolved` (completed and closed),
`Abandoned` (decided not to pursue), `Superseded` (replaced by a later item), or `OnHold`
(parked but may resume).

### Content Sections

After the metadata header, items follow this section order:

#### Problem

What needs solving, what's broken, or what's missing. State the gap, the existing limitation,
or the motivation. Reference any related files, systems, or items.

#### Build

How to solve it: what files to create/modify, what functionality to add, what integrations
to wire. Break it into concrete steps or subsections. This is NOT acceptance criteria — it
is the construction plan.

#### Acceptance criteria

Testable, verifiable success conditions. Usually a bulleted list. Phrased as "X must...",
"Y should...", or "Verify that...". One criterion per line.

#### Resolution (or Verification) — Optional, added when Status ≠ Open

Present only when the item is closed (`Status: Resolved`). Documents what was actually
built, any caveats discovered, test results, and verification that all acceptance criteria
were met. If the item is `Superseded` or `Abandoned`, briefly note why.

---

## Worked Example

Here is a real, complete backlog item from this repository:

```markdown
# 0001 — Blocking deny/ask governance hook

- **Priority:** High
- **Effort:** Large
- **Lane:** large_task
- **Depends on:** none (pairs naturally with 0002, 0003)
- **Status:** Resolved

## Problem

`Rules/CoreTags.md`'s own `[TRIM]` tag definition states the existing
`PreToolUse(Bash)` hook is "advisory only — it injects a note but
never blocks the command." There is no hook anywhere in this repo that
actually denies a dangerous tool call before it runs.

Two sibling projects both have this and AIAgentCoreRules doesn't:
- JF has a schema-driven policy
- `engineering-support-kit` has a fail-closed governance hook with
  a redacted audit log — this is the pattern to model on.

## Build

- `Tools/governance/policy.json` — canonical deny/ask rules as data.
- `Tools/governance/policy_hook.py` — a `PreToolUse` hook that
  actually blocks on `deny` and prompts on `ask`.
- `Tools/governance/audit.py` — writes a redacted audit log.
- Register the hook in `Tools/setup/settings.core.json`.
- New `Rules/GovernancePolicy.md` documenting the deny/ask semantics.
- Add `[GOV]` tag to `Rules/CoreTags.md`.

## Acceptance criteria

- A tool call matching a `deny` rule is actually blocked.
- A tool call matching an `ask` rule prompts the user.
- Killing `policy_hook.py` mid-check results in a deny (fail closed).
- The audit log never contains file contents or a raw session id.
- `Rules/MetaRouter.md` lists `Rules/GovernancePolicy.md` as
  always-loaded.

## Resolution

The Bash governance hook introduced in commit 15cee0b uses the
canonical deny/ask policy and runs alongside the advisory hooks.
Closure removed raw commands and working directories from audit
entries. The dashboard shows decision outcomes and timestamps.

Verified in Claude Code 2.1.308:
- The deny rule blocked a read of a `.env` fixture.
- The ask rule prompted before a recursive delete.
- Killing the policy process mid-check blocked the pending call.
- Generated audit logs had mode `0600` and excluded file contents.
- MetaRouter lists GovernancePolicy as always-loaded.

All 23 governance tests and 80 dashboard tests passed.
```

---

## Notes

- **Numbering:** Items are numbered sequentially starting at 0001. Never reuse a number,
  even if an item is abandoned.
- **Title slug:** Hyphenated, reflects the top-level problem or feature name. Keep it short
  (~6 words).
- **Linking:** Refer to related items as `0010`, `0014`, etc. Within the same repository,
  backlog items can be [[cross-referenced|0001]] using wikilink syntax for doc-review and
  dashboard rendering.
- **Resolution section is permanent:** Once Status is set to `Resolved`, the section stays in
  the file and is never removed or archived. Future sessions can re-read why something was done.
