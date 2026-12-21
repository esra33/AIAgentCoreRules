"""Record backlog progress and decisions without changing the planning backlogs."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
STATUSES = ("in_progress", "blocked", "on_hold", "done")


def catalog(root: Path) -> list[dict[str, Any]]:
    features: list[dict[str, Any]] = []
    for name in ("backlog.json", "a-la-carte-backlog.json"):
        data = json.loads((root / name).read_text(encoding="utf-8"))
        features.extend(data["features"])
    ids = [feature["id"] for feature in features]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate feature IDs across backlogs")
    return features


def load_progress(root: Path) -> dict[str, Any]:
    data = json.loads((root / "progress.json").read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("events"), list):
        raise ValueError("Unsupported progress format")
    if data.get("revision") != len(data["events"]):
        raise ValueError("Progress revision does not match event count")
    features = catalog(root)
    prior: list[dict[str, Any]] = []
    for number, event in enumerate(data["events"], 1):
        if event.get("event_id") != f"T-{number:04d}" or not event.get("at"):
            raise ValueError(f"Invalid progress event at position {number}")
        validate_event(event, features, prior)
        prior.append(event)
    return data


def current_state(features: list[dict[str, Any]], events: list[dict[str, Any]]) -> dict[str, Any]:
    statuses = {feature["id"]: "not_started" for feature in features}
    latest_status_events: dict[str, dict[str, Any]] = {}
    decisions: list[dict[str, Any]] = []
    superseded: set[str] = set()
    for event in events:
        if event["kind"] == "status":
            statuses[event["item_id"]] = event["status"]
            latest_status_events[event["item_id"]] = event
        elif event["kind"] == "decision":
            decisions.append(event)
            if event.get("supersedes"):
                superseded.add(event["supersedes"])
    return {"statuses": statuses, "latest_status_events": latest_status_events, "decisions": decisions, "superseded": superseded}


def validate_event(event: dict[str, Any], features: list[dict[str, Any]], events: list[dict[str, Any]]) -> None:
    ids = {feature["id"] for feature in features}
    item_id = event["item_id"]
    if item_id not in ids and not (event["kind"] == "decision" and item_id == "architecture"):
        raise ValueError(f"Unknown backlog item: {item_id}")
    if not event["actor"].strip():
        raise ValueError("An attributed actor is required")
    if event["kind"] == "status":
        if event["status"] not in STATUSES:
            raise ValueError(f"Invalid status: {event['status']}")
        if event["status"] == "done" and not event["evidence"]:
            raise ValueError("Done requires at least one evidence reference")
    elif event["kind"] == "decision":
        if not all(event[key].strip() for key in ("question", "outcome", "rationale")):
            raise ValueError("A decision requires a question, outcome, and rationale")
        prior = [entry for entry in events if entry["kind"] == "decision" and entry["item_id"] == item_id]
        superseded = {entry.get("supersedes") for entry in prior}
        same_question = [entry for entry in prior if entry["question"].casefold() == event["question"].casefold() and entry["event_id"] not in superseded]
        target = event.get("supersedes")
        if target:
            if target not in {entry["event_id"] for entry in same_question}:
                raise ValueError("Supersedes must name the current decision for the same item and question")
        elif same_question:
            raise ValueError(f"An active decision already answers this question; supersede {same_question[-1]['event_id']}")
    else:
        raise ValueError(f"Invalid event kind: {event['kind']}")


def append_event(root: Path, event: dict[str, Any], expected_revision: int | None = None) -> dict[str, Any]:
    root = root.resolve()
    with (root / "progress.lock").open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            features = catalog(root)
            data = load_progress(root)
            if expected_revision is not None and data["revision"] != expected_revision:
                raise ValueError(f"Revision conflict: current revision is {data['revision']}")
            validate_event(event, features, data["events"])
            recorded = dict(event)
            recorded["event_id"] = f"T-{data['revision'] + 1:04d}"
            recorded["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            data["events"].append(recorded)
            data["revision"] += 1
            temporary_path: Path | None = None
            try:
                with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=root, prefix=".progress-", suffix=".json", delete=False) as temporary:
                    temporary_path = Path(temporary.name)
                    json.dump(data, temporary, ensure_ascii=False, indent=2)
                    temporary.write("\n")
                    temporary.flush()
                    os.fsync(temporary.fileno())
                os.replace(temporary_path, root / "progress.json")
            finally:
                if temporary_path is not None and temporary_path.exists():
                    temporary_path.unlink()
            return recorded
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    commands = parser.add_subparsers(dest="command", required=True)
    show = commands.add_parser("show", help="Show current statuses and decisions")
    show.add_argument("--json", action="store_true")
    status = commands.add_parser("status", help="Record a status change")
    status.add_argument("item_id")
    status.add_argument("status", choices=STATUSES)
    status.add_argument("--actor", required=True)
    status.add_argument("--note", default="")
    status.add_argument("--evidence", action="append", default=[])
    status.add_argument("--expected-revision", type=int)
    decision = commands.add_parser("decision", help="Record or supersede a decision")
    decision.add_argument("item_id", help="Feature ID or architecture")
    decision.add_argument("--question", required=True)
    decision.add_argument("--outcome", required=True)
    decision.add_argument("--rationale", required=True)
    decision.add_argument("--actor", required=True)
    decision.add_argument("--evidence", action="append", default=[])
    decision.add_argument("--supersedes")
    decision.add_argument("--expected-revision", type=int)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = args.root.resolve()
    if args.command == "show":
        data = load_progress(root)
        state = current_state(catalog(root), data["events"])
        if args.json:
            print(json.dumps({"revision": data["revision"], **state, "superseded": sorted(state["superseded"])}, ensure_ascii=False, indent=2))
        else:
            print(f"Revision {data['revision']}")
            for feature in catalog(root):
                print(f"{feature['id']}: {state['statuses'][feature['id']]} — {feature['title']}")
            for event in state["decisions"]:
                marker = "superseded" if event["event_id"] in state["superseded"] else "current"
                print(f"{event['event_id']} [{marker}] {event['item_id']}: {event['question']} → {event['outcome']}")
        return
    common = {"item_id": args.item_id, "actor": args.actor.strip(), "evidence": args.evidence}
    if args.command == "status":
        event = {"kind": "status", **common, "status": args.status, "note": args.note}
    else:
        event = {"kind": "decision", **common, "question": args.question, "outcome": args.outcome, "rationale": args.rationale, "supersedes": args.supersedes}
    recorded = append_event(root, event, args.expected_revision)
    if root == ROOT:
        from render_backlog import main as render

        render()
    print(f"Recorded {recorded['event_id']} for {recorded['item_id']}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        raise SystemExit(str(error)) from error
