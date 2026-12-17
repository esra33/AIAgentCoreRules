"""Project-scoped blackboard view: used by review_server.py's kind="blackboard" tab, wired into
project_server.py's tab list for a single served host project (unlike Tools/dashboard's
blackboards_view.py, which aggregates across every registered project on the machine).

Thin wrapper over Tools/blackboard/blackboard.py -- this module owns no storage of its own, only
the JSON shape the client-side renderBlackboard() in review_server.py expects.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "blackboard"))
import blackboard  # noqa: E402

MAX_ENTRIES_PER_BOARD = 200


def build_model(project: Path) -> dict:
    boards = blackboard.list_blackboards(project=project)
    for board in boards:
        board["entries"] = blackboard.read_entries(
            board["id"], limit=MAX_ENTRIES_PER_BOARD, project=project
        )
    return {"project": Path(project).name, "boards": boards}


def watched_paths(project: Path) -> list:
    root = blackboard.blackboards_root(project=project)
    if not root.is_dir():
        return []
    paths = []
    for directory in root.iterdir():
        if not directory.is_dir():
            continue
        meta_path = directory / blackboard.META_FILENAME
        log_path = directory / blackboard.LOG_FILENAME
        if meta_path.is_file():
            paths.append(meta_path)
        if log_path.is_file():
            paths.append(log_path)
    return paths
