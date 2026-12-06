"""TEMPORARY: explicitly migrate one active version-1 feature to workflow version 2.

Remove this tool and its launcher when no active version-1 features need migration.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

from feature_state import StateError, atomic_write, load_state, render_progress, state_lock, validate_state

PHASE_MAP = {
    "1_intake": "1_intake", "2_discovery": "2_discovery_design",
    "3_design": "2_discovery_design", "4_implementation": "3_implementation",
    "5_unit_tests": "3_implementation", "6_integration": "3_implementation",
    "7_verification": "4_verification_learning", "8_retrospective": "4_verification_learning",
}
CLOSED = {"complete", "abandoned", "superseded", "on_hold"}
BACKUP = "workflow-v1-backup"


def snapshot(directory):
    result = {}
    for path in sorted(directory.rglob("*")):
        if not path.is_file() or BACKUP in path.parts or path.name in {".feature-state.lock", ".workflow-v2-pending"}:
            continue
        result[str(path.relative_to(directory))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def fingerprint(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def category_blocks(use_cases):
    headings = list(re.finditer(r"^#{2,3} (Category\s+[^\n]+)$", use_cases, re.M | re.I))
    blocks = []
    for index, heading in enumerate(headings):
        body = use_cases[heading.end():headings[index + 1].start() if index + 1 < len(headings) else len(use_cases)].strip()
        blocks.append("<details>\n<summary>" + heading.group(1) + "</summary>\n\n" + body + "\n\n</details>")
    return blocks


def convert_document(path, kind, unresolved, use_cases=""):
    original = path.read_text()
    changed = original
    if kind == "tdd":
        changed = changed.replace("| Use Cases |", "| Related Use Case |")
        if not re.search(r"^## Use Cases\s*$", changed, re.M):
            blocks = category_blocks(use_cases)
            if not blocks:
                unresolved.append("UseCases categories cannot be converted into TDD blocks")
            insertion = "\n## Use Cases\n\nCanonical source: `" + path.stem.replace("_TDD", "_UseCases") + ".md`.\n\n" + "\n\n".join(blocks) + "\n"
            match = re.search(r"^## Development plan\b", changed, re.M | re.I)
            if match:
                changed = changed[:match.start()] + insertion + "\n" + changed[match.start():]
            else:
                unresolved.append("TDD has no Development plan anchor for Use Cases")
        if "Future Work — Integration Tests" not in changed:
            changed += "\n<details>\n<summary>Future Work — Integration Tests</summary>\n\nReview integration permutations, environment, and deferral reason.\n\n</details>\n"
    elif kind == "tasks":
        changed = changed.replace("| Use Cases |", "| Related Use Case |")
        changed = re.sub(r"\buse_cases\s*:", "related_use_case:", changed)
    elif kind == "uses":
        for label, pattern in (("inputs/preconditions", r"Inputs|Preconditions"),
                               ("action", r"Action|Trigger"),
                               ("expected outcome", r"Expected|Outcome"),
                               ("unit/integration classification", r"Test Class|Test Type|Classification")):
            if not re.search(pattern, changed, re.I):
                unresolved.append(f"UseCases lacks explicit {label}; engineer must supply permutations")
        if not re.search(r"(?:^## |<summary>).*?(?:Category|Use Case)", changed, re.M | re.I):
            unresolved.append("UseCases categories cannot be derived reliably")
    return changed


def plan(directory):
    directory = Path(directory).resolve()
    state = load_state(directory)
    if state.get("workflow_version", 1) == 2:
        return {"status": "already migrated", "feature": directory.name}
    if state["status"] in CLOSED:
        raise StateError("completed or closed features remain on version 1")
    if state.get("workflow_version", 1) != 1 or state["current_phase"] not in PHASE_MAP:
        raise StateError("ambiguous workflow version or phase")
    if (directory / ".workflow-v2-pending").exists():
        raise StateError("interrupted apply detected; restore from workflow-v1-backup before retrying")
    if (directory / BACKUP).exists():
        raise StateError("existing workflow-v1-backup requires inspection")
    files = snapshot(directory)
    edits = {}
    unresolved = []
    use_path = directory / f"{directory.name}_UseCases.md"
    use_cases = use_path.read_text() if use_path.exists() else ""
    for suffix, kind in (("TDD", "tdd"), ("TaskList", "tasks"), ("UseCases", "uses")):
        path = directory / f"{directory.name}_{suffix}.md"
        if path.exists():
            text = convert_document(path, kind, unresolved, use_cases)
            if text != path.read_text():
                edits[path.name] = text
        elif state["current_phase"] != "1_intake":
            unresolved.append(f"missing {suffix} document")
    # Existing gates, reports and approvals stay in history; the new phase requires its own gate.
    new_state = copy.deepcopy(state)
    old_phase = state["current_phase"]
    new_state["workflow_version"] = 2
    new_state["current_phase"] = PHASE_MAP[old_phase]
    new_state["status"] = "in_progress"
    new_state["workflow_migration"] = {"from_phase": old_phase, "phase_mapping": PHASE_MAP,
                                       "remaining_gate_requires_approval": True,
                                       "unresolved_items": unresolved}
    for gate in new_state["gates"]:
        gate["legacy_history"] = True
    for task in new_state["tasks"]:
        if "use_cases" in task and "related_use_case" not in task:
            task["related_use_case"] = task["use_cases"]
    new_state.setdefault("optional_section_reasons", {})
    new_state["revision"] += 1
    validate_state(new_state)
    edits["state.json"] = json.dumps(new_state, indent=2, ensure_ascii=False) + "\n"
    edits[f"{directory.name}_Progress.md"] = render_progress(new_state)
    return {"status": "ready", "feature": directory.name, "old_phase": old_phase,
            "new_phase": new_state["current_phase"], "phase_mapping": PHASE_MAP,
            "document_edits": sorted(edits), "unresolved_items": unresolved,
            "backups": [str(Path(BACKUP) / name) for name in sorted(edits)],
            "fingerprint": fingerprint(files), "_edits": edits, "_snapshot": files}


def apply(directory, expected, force=False):
    directory = Path(directory).resolve()
    with state_lock(directory):
        result = plan(directory)
        if result["status"] == "already migrated":
            return result
        if result["fingerprint"] != expected:
            raise StateError("inputs changed since plan; rerun plan")
        if result["unresolved_items"] and not force:
            raise StateError("ambiguous conversion; resolve unresolved items before apply")
        edits = result.pop("_edits")
        before = {name: (directory / name).read_bytes() for name in edits}
        backup = directory / BACKUP
        backup.mkdir()
        try:
            for name, content in before.items():
                atomic_write(backup / name, content)
            atomic_write(directory / ".workflow-v2-pending", expected + "\n")
            if result["_snapshot"] != snapshot(directory):
                raise StateError("inputs changed during apply")
            for name, content in edits.items():
                atomic_write(directory / name, content)
        except Exception:
            for name, content in before.items():
                atomic_write(directory / name, content)
            (directory / ".workflow-v2-pending").unlink(missing_ok=True)
            shutil.rmtree(backup)
            raise
        (directory / ".workflow-v2-pending").unlink()
        result.pop("_snapshot")
        result["status"] = "migrated"
        return result


def rollback(directory):
    """Restore an apply interrupted after the pending marker was written."""
    directory = Path(directory).resolve()
    with state_lock(directory):
        pending = directory / ".workflow-v2-pending"
        backup = directory / BACKUP
        if not pending.is_file() or not backup.is_dir():
            raise StateError("no interrupted workflow-v2 apply to roll back")
        files = sorted(path for path in backup.rglob("*") if path.is_file())
        if not files:
            raise StateError("empty backup; inspect manually")
        for path in files:
            destination = directory / path.relative_to(backup)
            destination.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(destination, path.read_bytes())
        pending.unlink()
        shutil.rmtree(backup)
        return {"status": "rolled back", "feature": directory.name, "restored": len(files)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "apply", "rollback"))
    parser.add_argument("feature_dir", type=Path)
    parser.add_argument("--expected-fingerprint")
    parser.add_argument("--force", action="store_true", help="Apply despite unresolved document conversion items")
    args = parser.parse_args()
    try:
        if args.command == "apply" and not args.expected_fingerprint:
            raise StateError("apply requires --expected-fingerprint")
        result = (apply(args.feature_dir, args.expected_fingerprint, args.force) if args.command == "apply" else
                  rollback(args.feature_dir) if args.command == "rollback" else plan(args.feature_dir))
        result.pop("_edits", None)
        result.pop("_snapshot", None)
        print(json.dumps(result, indent=2))
    except (StateError, OSError, ValueError) as error:
        print(json.dumps({"status": "blocked", "error": str(error)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
