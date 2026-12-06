"""Redacted, permission-locked audit log for the governance hook.

Modeled on engineering-support-kit's governance/ write_audit: 0600 log file, 0700 parent dir, a
hashed (not raw) session id, and a capped command summary -- never file contents, never a raw
command beyond that capped summary, never the raw session id.
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "setup"))
import project_root  # noqa: E402

REPORTS_SUBDIR = ("GitIgnoreReports", "Governance")
LOG_FILENAME = "audit.log"
MAX_SUMMARY_LEN = 300


def default_log_path():
    """<main checkout>/GitIgnoreReports/Governance/audit.log, or $GOVERNANCE_AUDIT_LOG_PATH."""
    override = os.environ.get("GOVERNANCE_AUDIT_LOG_PATH")
    if override:
        return Path(override)
    base = project_root.find_project_root(os.path.dirname(os.path.abspath(__file__))) or os.getcwd()
    return Path(base).joinpath(*REPORTS_SUBDIR, LOG_FILENAME)


def _hash_session_id(session_id):
    if not session_id:
        return None
    return hashlib.sha256(str(session_id).encode("utf-8")).hexdigest()[:12]


def _summarize_command(command):
    return (command or "")[:MAX_SUMMARY_LEN]


def write_audit(hook, decision, rule_id, outcome, path=None):
    """Append one redacted entry. hook is the raw PreToolUse stdin payload (dict)."""
    path = Path(path) if path else default_log_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)

    entry = {
        "time": int(time.time()),
        "session": _hash_session_id(hook.get("session_id")),
        "cwd": hook.get("cwd"),
        "tool": hook.get("tool_name"),
        "decision": decision,
        "rule_id": rule_id,
        "outcome": outcome,
        "summary": _summarize_command((hook.get("tool_input") or {}).get("command")),
    }
    line = json.dumps(entry) + "\n"

    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.chmod(path, 0o600)   # os.open's mode is umask-dependent; pin it explicitly
        os.write(fd, line.encode("utf-8"))
    finally:
        os.close(fd)


def read_recent(path=None, limit=200):
    """Up to the last `limit` parsed entries, newest last. Corrupt lines are skipped, not raised."""
    path = Path(path) if path else default_log_path()
    if not path.is_file():
        return []
    entries = []
    for line in path.read_text().splitlines()[-limit:]:
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except ValueError:
            continue
    return entries
