"""Spawn a new Terminal.app window running the project's preferred coding agent against one
retro proposal, for the dashboard's Retros tab and retro.html's Implement buttons.

The generic terminal-launch primitives (MODELS, detect_agent, build_command, run_osascript,
spawn_terminal, active_features, resume_feature, RESUME_SCRIPT) live in
Tools/session-lifecycle/resume_launch.py, shared with Tools/doc-review/project_server.py. This
module re-exports them and keeps only what's specific to retro proposals: finding a session
folder, building a proposal prompt, and implementing one or all pending proposals.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'session-lifecycle'))
import retro_page  # noqa: E402
from resume_launch import (  # noqa: E402
    MODELS, detect_agent, build_command, run_osascript, spawn_terminal, resume_feature, resolve_launch,
    RESUME_SCRIPT,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard_projects  # noqa: E402

FOLDER_RE = re.compile(r'^[A-Za-z0-9_-]+$')


def session_folder(repo_root, folder):
    """Resolved session folder for an untrusted `folder` string, or None if it is not one.
    Searches every project dashboard_projects.known_roots() returns, not just repo_root --
    folder names (<date>_<time>_<lane>_<8-hex>) are effectively unique, so the first root whose
    GitIgnoreReports/Sessions contains a matching directory wins."""
    if not folder or not FOLDER_RE.match(folder):
        return None
    for root in dashboard_projects.known_roots(repo_root):
        sessions_root = (Path(root) / 'GitIgnoreReports' / 'Sessions').resolve()
        path = (sessions_root / folder).resolve()
        if path.parent == sessions_root and path.is_dir():
            return path
    return None


def proposal_prompt(script_path, folder, item):
    """What the spawned agent should do, including the follow-up marking command."""
    mark = retro_page.mark_command(script_path, folder, item["n"], "applied")
    return (
        "Implement retro proposal #%d from this project's retro.md (session folder %s).\n\n"
        "File: %s\nChange: %s\nWhy: %s\n\n"
        "When finished, mark it applied:\n%s"
        % (item["n"], folder, item["file"], item["change"], item["why"], mark)
    )


def _load_session(folder_path):
    import json
    session_path = folder_path / 'session.json'
    try:
        return json.loads(session_path.read_text())
    except (OSError, ValueError):
        return {}


def _pending_items(folder_path):
    retro_path = folder_path / 'retro.md'
    text = retro_path.read_text(errors="replace")
    return [item for item in retro_page.statuses(text) if item["status"] == "pending"]


def implement_proposal(repo_root, folder, number, dry_run=False):
    """Spawns a terminal implementing one proposal. Returns {agent, model, command, run}."""
    folder_path = session_folder(repo_root, folder)
    if folder_path is None:
        raise ValueError("unknown session folder %r" % folder)
    items = {item["n"]: item for item in _pending_items(folder_path)}
    if number not in items:
        raise ValueError("no pending proposal #%d in %s" % (number, folder))
    session = _load_session(folder_path)
    agent, model = resolve_launch(repo_root, session)
    script_path = str(Path(repo_root) / 'Tools' / 'session-lifecycle' / 'session_lifecycle.py')
    prompt = proposal_prompt(script_path, folder, items[number])
    command = build_command(agent, model, prompt)
    project = session.get("project_dir") or str(repo_root)
    run = spawn_terminal(project, command, dry_run=dry_run)
    return {"agent": agent, "model": model, "command": command, "run": run}


def implement_all(repo_root, folder, dry_run=False):
    """Spawns one terminal per currently pending proposal. Returns a list of per-proposal results,
    each either the implement_proposal() result or {"n": n, "error": str(exc)}."""
    folder_path = session_folder(repo_root, folder)
    if folder_path is None:
        raise ValueError("unknown session folder %r" % folder)
    results = []
    for item in _pending_items(folder_path):
        try:
            result = implement_proposal(repo_root, folder, item["n"], dry_run=dry_run)
            results.append(dict(result, n=item["n"]))
        except (ValueError, RuntimeError) as error:
            results.append({"n": item["n"], "error": str(error)})
    return results


def implement_backlog(repo_root, item):
    """Launch the configured agent against one framework backlog item."""
    agent, model = resolve_launch(repo_root, {})
    prompt = (
        f"Work on the AIAgentCoreRules backlog item Backlog/{item['filename']}. "
        "Read the backlog file, follow its stated lane and the repository's workflow, "
        "and check its dependencies before starting. Verify the acceptance criteria. "
        "When the item is complete, record its resolution in the backlog file and set "
        "its Status to Resolved."
    )
    command = build_command(agent, model, prompt)
    spawn_terminal(str(repo_root), command)
    return {"agent": agent, "model": model}


def compliment_backlog(repo_root, item):
    """Launch the configured agent to flesh out a backlog item just created from the dashboard's
    New backlog item form (title + raw description only, under Problem)."""
    agent, model = resolve_launch(repo_root, {})
    prompt = (
        f"Flesh out the AIAgentCoreRules backlog item Backlog/{item['filename']}. It was just "
        "created from a quick-add form with only a title and a raw description under '## Problem' "
        "-- research the idea against this repo, then rewrite the file: confirm or correct its "
        "Priority/Effort/Lane metadata lines, and add Build and Acceptance criteria sections "
        "(keeping Problem), matching the format of the other items in Backlog/. Leave Status as Open."
    )
    command = build_command(agent, model, prompt)
    spawn_terminal(str(repo_root), command)
    return {"agent": agent, "model": model}
