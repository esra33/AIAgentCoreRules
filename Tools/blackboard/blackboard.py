"""Append-only cross-session blackboard: findings/status/questions/blockers shared between
parallel chunks of the same task (e.g. a bug-fix split across separate Claude Code sessions,
each possibly running its own subagents). Modeled on Tools/governance/audit.py's lock-free JSONL
append (a single os.write() per line is atomic under O_APPEND) — deliberately NOT modeled on
feature_state.py's revision+flock document, which is unneeded coordination overhead for a
post-and-read stream and would re-couple this tool to CreateFeature's schema.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "setup"))
import project_root  # noqa: E402

REPORTS_SUBDIR = ("GitIgnoreReports", "Blackboards")
LOG_FILENAME = "log.jsonl"
META_FILENAME = "meta.json"
KINDS = ("finding", "status", "question", "blocker", "commit")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


class BlackboardError(ValueError):
    """Any caller-facing blackboard failure: bad id, unknown blackboard, bad kind."""


def validate_id(blackboard_id):
    if not blackboard_id or not ID_RE.match(blackboard_id):
        raise BlackboardError(
            "invalid blackboard id %r: must be 1-64 chars of letters, digits, '.', '_', '-'"
            % (blackboard_id,)
        )


def default_project(start=None):
    """<main checkout>, shared by every worktree — matches session_lifecycle.reports_root's
    choice of find_project_root over find_working_root. A blackboard must resolve to the same
    root regardless of which worktree a chunk's session happens to be in, or separate chunks
    would silently write to different trees and never see each other's entries."""
    start = start or project_root.logical_cwd()
    root = project_root.find_project_root(start)
    if not root:
        raise BlackboardError("cannot resolve a project root from %r; pass --project" % (start,))
    return Path(root)


def blackboards_root(project=None):
    base = Path(project) if project else default_project()
    return base.joinpath(*REPORTS_SUBDIR)


def blackboard_dir(blackboard_id, project=None):
    validate_id(blackboard_id)
    return blackboards_root(project) / blackboard_id


def _now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _require_blackboard(blackboard_id, project):
    directory = blackboard_dir(blackboard_id, project)
    if not (directory / META_FILENAME).is_file():
        raise BlackboardError(
            "unknown blackboard %r under %s — create it first" % (blackboard_id, directory.parent)
        )
    return directory


def create_blackboard(blackboard_id, description, chunk, project=None, allow_existing=False):
    directory = blackboard_dir(blackboard_id, project)
    meta_path = directory / META_FILENAME
    log_path = directory / LOG_FILENAME
    if meta_path.is_file() and not allow_existing:
        raise BlackboardError(
            "blackboard %r already exists (pass --allow-existing to join it instead)"
            % (blackboard_id,)
        )
    directory.mkdir(parents=True, exist_ok=True)
    if not meta_path.is_file():
        _write_json(meta_path, {
            "id": blackboard_id,
            "description": description or "",
            "created_by": chunk,
            "created_at": _now_iso(),
            "status": "open",
        })
    if not log_path.is_file():
        log_path.touch()
    return _read_json(meta_path)


def post_entry(blackboard_id, chunk, kind, text, ref=None, project=None):
    if kind not in KINDS:
        raise BlackboardError("unknown kind %r — must be one of %s" % (kind, ", ".join(KINDS)))
    if not chunk:
        raise BlackboardError("chunk name is required")
    if not text:
        raise BlackboardError("entry text is required")
    directory = _require_blackboard(blackboard_id, project)
    entry = {"time": _now_iso(), "chunk": chunk, "kind": kind, "text": text}
    if ref:
        entry["ref"] = ref
    line = json.dumps(entry, ensure_ascii=False) + "\n"
    fd = os.open(str(directory / LOG_FILENAME), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, line.encode("utf-8"))
    finally:
        os.close(fd)
    return entry


def read_entries(blackboard_id, chunk=None, kind=None, since=None, limit=200, project=None):
    """Read the whole log, parse and filter, THEN slice to `limit` — not audit.read_recent's
    "tail N raw lines, then parse", which would silently miss matches once chunk/kind/since
    filters are applied and the matching entries aren't in the file's last N raw lines."""
    directory = _require_blackboard(blackboard_id, project)
    log_path = directory / LOG_FILENAME
    if not log_path.is_file():
        return []
    entries = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if chunk and entry.get("chunk") != chunk:
            continue
        if kind and entry.get("kind") != kind:
            continue
        if since and entry.get("time", "") < since:
            continue
        entries.append(entry)
    if limit:
        entries = entries[-limit:]
    return entries


def list_blackboards(project=None):
    root = blackboards_root(project)
    if not root.is_dir():
        return []
    boards = []
    for directory in sorted(p for p in root.iterdir() if p.is_dir()):
        meta_path = directory / META_FILENAME
        if not meta_path.is_file():
            continue
        try:
            meta = _read_json(meta_path)
        except ValueError:
            continue
        count = 0
        last_activity = meta.get("created_at")
        log_path = directory / LOG_FILENAME
        if log_path.is_file():
            for line in log_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                count += 1
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                last_activity = entry.get("time", last_activity)
        meta["entry_count"] = count
        meta["last_activity"] = last_activity
        boards.append(meta)
    return boards


def close_blackboard(blackboard_id, project=None):
    directory = _require_blackboard(blackboard_id, project)
    meta_path = directory / META_FILENAME
    meta = _read_json(meta_path)
    meta["status"] = "closed"
    meta["closed_at"] = _now_iso()
    _write_json(meta_path, meta)
    return meta


def _add_project_arg(subparser):
    subparser.add_argument(
        "--project", help="host project root; otherwise resolve the current working checkout"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser(
        "create", help="create a blackboard, or join an existing one with --allow-existing"
    )
    create.add_argument("--id", required=True)
    create.add_argument("--description", default="")
    create.add_argument("--chunk", required=True, help="name of the chunk/session creating it")
    create.add_argument("--allow-existing", action="store_true")
    _add_project_arg(create)

    post = sub.add_parser("post", help="append one entry")
    post.add_argument("--id", required=True)
    post.add_argument("--chunk", required=True)
    post.add_argument("--kind", required=True, choices=KINDS)
    post.add_argument("--text", required=True)
    post.add_argument("--ref", default=None)
    _add_project_arg(post)

    read = sub.add_parser("read", help="read entries, newest last")
    read.add_argument("--id", required=True)
    read.add_argument("--chunk", default=None)
    read.add_argument("--kind", default=None, choices=KINDS)
    read.add_argument("--since", default=None, help="ISO-8601 timestamp; entries at/after this time")
    read.add_argument("--limit", type=int, default=200)
    _add_project_arg(read)

    listing = sub.add_parser("list", help="list blackboards for a project")
    _add_project_arg(listing)

    close = sub.add_parser("close", help="mark a blackboard closed")
    close.add_argument("--id", required=True)
    _add_project_arg(close)

    args = parser.parse_args()
    try:
        if args.command == "create":
            result = create_blackboard(
                args.id, args.description, args.chunk,
                project=args.project, allow_existing=args.allow_existing,
            )
        elif args.command == "post":
            result = post_entry(
                args.id, args.chunk, args.kind, args.text, ref=args.ref, project=args.project
            )
        elif args.command == "read":
            result = read_entries(
                args.id, chunk=args.chunk, kind=args.kind, since=args.since,
                limit=args.limit, project=args.project,
            )
        elif args.command == "list":
            result = list_blackboards(project=args.project)
        elif args.command == "close":
            result = close_blackboard(args.id, project=args.project)
        else:
            raise BlackboardError("unknown command %r" % (args.command,))
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (BlackboardError, OSError, ValueError) as error:
        parser.exit(1, "error: %s\n" % (error,))
    return 0


if __name__ == "__main__":
    sys.exit(main())
