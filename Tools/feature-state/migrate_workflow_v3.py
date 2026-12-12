"""Plan or apply an explicit migration of one active CreateFeature v2 feature."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

from feature_state import CLOSED, WORKFLOWS, WORKFLOW_V3_PENDING, StateError, atomic_write, load_state, now, phase_name, save_state, state_lock, validate_state

BACKUP = "workflow-v2-backup"
PENDING = WORKFLOW_V3_PENDING


def inputs(directory):
    names = ("state.json", f"{directory.name}_Progress.md")
    return {name: (directory / name).read_bytes() if (directory / name).is_file() else None
            for name in names}


def fingerprint(files):
    hashes = {name: hashlib.sha256(content).hexdigest() if content is not None else None
              for name, content in files.items()}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def prepare(directory):
    if (directory / PENDING).exists():
        raise StateError("interrupted v3 migration; run rollback before retrying")
    files = inputs(directory)
    state = load_state(directory)
    if inputs(directory) != files:
        raise StateError("inputs changed while planning; rerun plan")
    if state["workflow_version"] == 3:
        return {"status": "already migrated", "feature": directory.name}, state, {}
    if state["workflow_version"] != 2 or state["status"] in CLOSED:
        raise StateError("migration requires an active workflow-v2 feature")

    phase = state["current_phase"]
    early = phase in WORKFLOWS[2][:2]
    result = {"status": "ready", "feature": directory.name, "old_phase": phase,
              "new_phase": WORKFLOWS[3][0] if early else phase,
              "gate_history": [], "fingerprint": fingerprint(files)}
    migration = {"from_version": 2, "from_phase": phase, "from_status": state["status"]}
    if early:
        migration["previous_checkpoint"] = state["checkpoint"]
        migration["previous_step_status"] = state["step_status"]
        state["checkpoint"] = {"next": "Confirm the GDD and review discovery findings and representative inputs at Gate 1",
                               "context_notes": [
                                   "See workflow_v3_migration for the prior v2 checkpoint.",
                                   "Recheck representative-input coverage before approving Gate 1.",
                               ]}
        state["step_status"] = {}
        state["status"] = "in_progress"
    for gate in state["gates"]:
        if not gate.get("legacy_history"):
            gate["workflow_version"] = 2
            if early:
                gate["legacy_history"] = True
        result["gate_history"].append({"phase_completed": gate["phase_completed"],
                                       "gate_confirmed_by": gate.get("gate_confirmed_by"),
                                       "historical": bool(gate.get("legacy_history"))})
    if not early:
        # v2 and v3 share "3_implementation"/"4_verification_learning" verbatim, so only phases
        # 1-2 were renumbered/merged. Reaching v2's 3rd phase guarantees both are already
        # confirmed; emit them under v3's own numbering so progress_view's legacy_history
        # exclusion (needed to dodge a renumbering collision) doesn't leave them looking
        # incomplete. See GameProgressSaveSlim's one-off manual backfill for the shape this mirrors.
        backfilled_from = [gate["phase_completed"] for gate in state["gates"]]
        backfill_at = now()
        for number, workflow_key in enumerate(WORKFLOWS[3][:2], start=1):
            gate = {"phase_completed": f"Phase {number} — {phase_name(workflow_key)}",
                    "gate_confirmed_by": "workflow_v3_migration",
                    "key_decisions": [], "carry_forward": [], "open_items": [],
                    "backfilled_v3_gate": True, "backfilled_from": backfilled_from,
                    "backfill_note": "Auto-backfilled at v2->v3 migration time: this feature had "
                                      "already passed v2's phases 1-2 (confirmed by the legacy_history "
                                      "gates above) when migrated, so this gate records that completion "
                                      "under v3's own phase numbering instead of leaving only the "
                                      "legacy-numbered originals.",
                    "at": backfill_at}
            state["gates"].append(gate)
            result["gate_history"].append({"phase_completed": gate["phase_completed"],
                                           "gate_confirmed_by": gate["gate_confirmed_by"], "historical": False})
    state.update(workflow_version=3, current_phase=result["new_phase"],
                 workflow_v3_migration=migration, updated_at=now(), revision=state["revision"] + 1)
    validate_state(state)
    return result, state, files


def plan(directory):
    result, _, _ = prepare(Path(directory).resolve())
    return result


def restore(directory, backup):
    saved = (backup / "state.json").read_bytes()
    progress_name = f"{directory.name}_Progress.md"
    progress_backup = backup / progress_name
    atomic_write(directory / "state.json", saved)
    if progress_backup.is_file():
        atomic_write(directory / progress_name, progress_backup.read_bytes())
    else:
        (directory / progress_name).unlink(missing_ok=True)


def apply(directory, expected):
    directory = Path(directory).resolve()
    if not (directory / "state.json").is_file():
        raise StateError("migration requires state.json")
    with state_lock(directory):
        result, state, files = prepare(directory)
        if result["status"] == "already migrated":
            return result
        if result["fingerprint"] != expected or inputs(directory) != files:
            raise StateError("inputs changed since plan; rerun plan")
        backup = directory / BACKUP
        backup.mkdir(exist_ok=True)
        backup = backup / expected
        backup.mkdir(exist_ok=True)
        for name, content in files.items():
            if content is not None:
                atomic_write(backup / name, content)
        atomic_write(directory / PENDING, expected + "\n")
        try:
            save_state(directory, state)
        except Exception:
            restore(directory, backup)
            (directory / PENDING).unlink()
            raise
        (directory / PENDING).unlink()
    return dict(result, status="migrated", backup=str(backup.relative_to(directory)))


def rollback(directory):
    directory = Path(directory).resolve()
    pending = directory / PENDING
    if not pending.is_file():
        raise StateError("no interrupted v3 migration")
    with state_lock(directory):
        if not pending.is_file():
            raise StateError("no interrupted v3 migration")
        expected = pending.read_text().strip()
        if not re.fullmatch(r"[a-f0-9]{64}", expected):
            raise StateError("invalid migration marker")
        restore(directory, directory / BACKUP / expected)
        pending.unlink()
    return {"status": "rolled back", "feature": directory.name}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "apply", "rollback"))
    parser.add_argument("feature_dir", type=Path)
    parser.add_argument("--expected-fingerprint")
    args = parser.parse_args()
    if args.command == "apply" and not args.expected_fingerprint:
        parser.error("apply requires --expected-fingerprint")
    try:
        if args.command == "apply":
            result = apply(args.feature_dir, args.expected_fingerprint)
        elif args.command == "rollback":
            result = rollback(args.feature_dir)
        else:
            result = plan(args.feature_dir)
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
