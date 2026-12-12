#!/usr/bin/env python3
"""Scan a session transcript for correction/iteration-shaped language and stage candidates
for review before /end-session's manual back-fill (Skills/end-session/SKILL.md, "Back-fill").

Never writes to the transcript or to session.json — output is a report only. Confirming a
candidate and actually logging it is a separate step:
`session_lifecycle.py note --kind <kind> --source retro "<text>"`.

Wrapped by the `review-correction-candidates` skill
(../../Skills/review-correction-candidates/SKILL.md), which fans the staged candidates out to
classification subagents before any of them get logged. This README-less module documents the
underlying CLI for direct runs; see that skill for the reviewed workflow.
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

# (regex, kind, party, role) — kind/role mirror session_lifecycle.py's `note --kind` choices
# and transcript entry `type`; party is who the matched language belongs to (not the `note
# --source` to use when logging, which is always "retro" for anything staged here).
CORRECTION_PATTERNS = [
    (re.compile(r"\bno,?\s+that'?s (?:wrong|not right|incorrect)\b", re.I), "inaccuracy", "engineer", "user"),
    (re.compile(r"\bdon'?t do that\b", re.I), "inaccuracy", "engineer", "user"),
    (re.compile(r"\bthat'?s not what i (?:asked|meant|wanted)\b", re.I), "inaccuracy", "engineer", "user"),
    (re.compile(r"\brevert (?:that|this|it)\b", re.I), "inaccuracy", "engineer", "user"),
    (re.compile(r"\bundo (?:that|this|it)\b", re.I), "inaccuracy", "engineer", "user"),
    (re.compile(r"\byou'?re wrong\b", re.I), "inaccuracy", "engineer", "user"),
    (re.compile(r"\bthat'?s (?:a )?mistake\b", re.I), "inaccuracy", "engineer", "user"),
    (re.compile(r"\bscratch that\b", re.I), "inaccuracy", "engineer", "user"),
    (re.compile(r"\bnever ?mind\b", re.I), "inaccuracy", "engineer", "user"),
    (re.compile(r"\bi was wrong\b", re.I), "inaccuracy", "agent", "assistant"),
    (re.compile(r"\bi made a mistake\b", re.I), "inaccuracy", "agent", "assistant"),
    (re.compile(r"\blet me correct (?:myself|that)\b", re.I), "inaccuracy", "agent", "assistant"),
    (re.compile(r"\bi (?:need to |should )?retract\b", re.I), "inaccuracy", "agent", "assistant"),
    (re.compile(r"\bthat was incorrect\b", re.I), "inaccuracy", "agent", "assistant"),
    (re.compile(r"\bmy mistake\b", re.I), "inaccuracy", "agent", "assistant"),
    (re.compile(r"\bi misspoke\b", re.I), "inaccuracy", "agent", "assistant"),
    (re.compile(r"\bon second thought\b", re.I), "iteration", "engineer", "user"),
    (re.compile(r"\bactually,? let'?s (?:instead|try)\b", re.I), "iteration", "engineer", "user"),
    (re.compile(r"\bwait,? let'?s (?:change|switch)\b", re.I), "iteration", "engineer", "user"),
    (re.compile(r"\blet'?s pivot\b", re.I), "iteration", "engineer", "user"),
    (re.compile(r"\bchange of (?:direction|approach|plan)\b", re.I), "iteration", "engineer", "user"),
]

CONTEXT_EXCERPT_CHARS = 200


@dataclass
class Turn:
    role: str       # "user" or "assistant"
    text: str
    file: str
    line: int        # 1-based line number in the transcript file


@dataclass
class Candidate:
    text: str
    file: str
    line: int
    role: str                        # "user" or "assistant"
    kind: str                        # "inaccuracy" or "iteration" (note --kind)
    party: str                       # "engineer" or "agent" — whose language matched
    matched_phrase: str
    context_before: Optional[str] = None
    context_after: Optional[str] = None


def _extract_text(content) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [block.get("text", "") for block in content
                 if isinstance(block, dict) and block.get("type") == "text"]
        return " ".join(p.strip() for p in parts if p.strip())
    return ""


def gather_turns(transcript_path: Path) -> List[Turn]:
    """User and assistant text turns, in order — tool_use/tool_result blocks and meta entries
    excluded, matching session_lifecycle.py's user_turns() filter."""
    turns: List[Turn] = []
    with transcript_path.open(encoding="utf-8", errors="replace") as handle:
        for line_no, raw_line in enumerate(handle, start=1):
            try:
                entry = json.loads(raw_line)
            except ValueError:
                continue
            role = entry.get("type")
            if role not in ("user", "assistant") or entry.get("isMeta"):
                continue
            text = _extract_text((entry.get("message") or {}).get("content"))
            if not text:
                continue
            turns.append(Turn(role=role, text=text, file=str(transcript_path), line=line_no))
    return turns


def find_candidates(turns: List[Turn]) -> List[Candidate]:
    """One candidate per matching turn (first pattern that matches wins), with the adjacent
    turns' text attached so a reviewer (human or classification subagent) has enough context
    to judge true positive vs. false positive without re-reading the whole transcript."""
    candidates: List[Candidate] = []
    for position, turn in enumerate(turns):
        for pattern, kind, party, role in CORRECTION_PATTERNS:
            if turn.role != role:
                continue
            match = pattern.search(turn.text)
            if not match:
                continue
            candidates.append(Candidate(
                text=turn.text,
                file=turn.file,
                line=turn.line,
                role=turn.role,
                kind=kind,
                party=party,
                matched_phrase=match.group(0),
                context_before=turns[position - 1].text if position > 0 else None,
                context_after=turns[position + 1].text if position + 1 < len(turns) else None,
            ))
            break
    return candidates


def build_candidates(transcript_paths: List[Path]) -> List[Candidate]:
    candidates: List[Candidate] = []
    for path in transcript_paths:
        candidates.extend(find_candidates(gather_turns(path)))
    return candidates


def candidates_to_dict(candidates: List[Candidate]) -> dict:
    return {
        "candidates": [
            {
                "text": c.text,
                "file": c.file,
                "line": c.line,
                "role": c.role,
                "kind": c.kind,
                "party": c.party,
                "matched_phrase": c.matched_phrase,
                "context_before": c.context_before,
                "context_after": c.context_after,
            }
            for c in candidates
        ]
    }


def _excerpt(text: Optional[str], limit: int = CONTEXT_EXCERPT_CHARS) -> str:
    if not text:
        return "(none)"
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def render_markdown(candidates: List[Candidate]) -> str:
    lines = ["# Correction candidates report", ""]
    if not candidates:
        lines.append("No correction/iteration-shaped language found.")
        return "\n".join(lines)

    lines.append(f"{len(candidates)} candidate(s) staged for review — none logged yet.")
    lines.append("")
    lines.append(
        "This is a staged proposal only — nothing here has been written to session.json. "
        "Confirm each candidate is a real correction (not a false positive or red herring) "
        "before logging it with `note --kind <kind> --source retro`."
    )

    for c in candidates:
        lines.append("")
        lines.append(f"## `{c.file}:{c.line}` — {c.kind} ({c.role}, matched as {c.party}-shaped)")
        lines.append(f"> matched phrase: \"{c.matched_phrase}\"")
        lines.append("")
        lines.append(f"**Turn:** {_excerpt(c.text)}")
        lines.append(f"**Before:** {_excerpt(c.context_before)}")
        lines.append(f"**After:** {_excerpt(c.context_after)}")
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", help="Transcript JSONL file(s) to scan — the "
                         "session's main transcript, and optionally its subagent transcripts.")
    parser.add_argument("--out-json", default=None, help="Optional path to write the JSON report.")
    parser.add_argument("--out-md", default=None, help="Optional path to write the Markdown report.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    files = [Path(f) for f in args.files]
    missing = [str(f) for f in files if not f.is_file()]
    if missing:
        print("Transcript file(s) not found: " + ", ".join(missing), file=sys.stderr)
        return 1

    candidates = build_candidates(files)
    report_dict = candidates_to_dict(candidates)
    markdown = render_markdown(candidates)

    if args.out_json:
        Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_json).write_text(json.dumps(report_dict, indent=2), encoding="utf-8")
    if args.out_md:
        Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_md).write_text(markdown, encoding="utf-8")

    print(markdown)
    return 0


if __name__ == "__main__":
    sys.exit(main())
