"""Spawn a new Terminal.app window running the project's preferred coding agent against one
retro proposal, for the dashboard's Retros tab and retro.html's Implement buttons.

No "preferred agent" setting exists anywhere in this project's own config (ai-agent-core.json has
no such field; the installer's --agent flag is write-only at setup time). Detection here is a
fresh, best-effort signal: CLAUDE.md vs AGENTS.md presence at the project root, the same marker
the installer itself uses to tell the two setups apart (CodingStandards.md). AIAgentCoreRules'
own sessions have neither file at their own root (it's the framework source, not an installed host
project), so the fallback is the session's own recorded `agent` field in session.json, which
session_lifecycle.py already derives correctly from the session transcript.

Reuses new_session.py's launcher-script mechanism (write_launcher/terminal_script) rather than
duplicating it, but not its osascript() helper: that one calls sys.exit() on failure, which is
correct for a one-shot CLI but would kill the whole dashboard server process if reused inside a
request handler. run_osascript() below does the same subprocess call and permission-hint lookup,
and raises instead.
"""
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'new-session'))
import new_session  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'session-lifecycle'))
import retro_page  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sessions_view  # noqa: E402

FOLDER_RE = re.compile(r'^[A-Za-z0-9_-]+$')
MODELS = {"claude": "haiku", "codex": "luna"}


def sessions_root(repo_root):
    return Path(repo_root) / 'GitIgnoreReports' / 'Sessions'


def session_folder(repo_root, folder):
    """Resolved session folder for an untrusted `folder` string, or None if it is not one."""
    if not folder or not FOLDER_RE.match(folder):
        return None
    root = sessions_root(repo_root).resolve()
    path = (root / folder).resolve()
    if path.parent != root or not path.is_dir():
        return None
    return path


def detect_agent(repo_root, session):
    """("claude", "haiku") or ("codex", "luna") for this project."""
    project = Path(session.get("project_dir") or repo_root)
    if (project / 'CLAUDE.md').is_file():
        agent = "claude"
    elif (project / 'AGENTS.md').is_file():
        agent = "codex"
    else:
        agent = session.get("agent") if session.get("agent") in MODELS else "claude"
    return agent, MODELS[agent]


def build_command(agent, model, prompt):
    if agent == "codex":
        return ["codex", "exec", "--model", model, prompt]
    return ["claude", "--model", model, prompt]


def proposal_prompt(script_path, folder, item):
    """What the spawned agent should do, including the follow-up marking command."""
    mark = retro_page.mark_command(script_path, folder, item["n"], "applied")
    return (
        "Implement retro proposal #%d from this project's retro.md (session folder %s).\n\n"
        "File: %s\nChange: %s\nWhy: %s\n\n"
        "When finished, mark it applied:\n%s"
        % (item["n"], folder, item["file"], item["change"], item["why"], mark)
    )


def run_osascript(script, run):
    result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if result.returncode != 0:
        error = result.stderr.strip()
        hint = next((text for code, text in new_session.PERMISSION_HINTS.items() if code in error), "")
        raise RuntimeError("osascript failed: %s%s\nRun it by hand in a new terminal: %s"
                            % (error, "\n" + hint if hint else "", run))


def spawn_terminal(project, command, dry_run=False):
    """Opens a new Terminal.app window running `command` in `project`. Returns the launcher's
    shell command. Raises RuntimeError on a non-macOS host or an AppleScript failure."""
    if not dry_run and sys.platform != "darwin":
        raise RuntimeError("Spawning a terminal is macOS-only (Terminal.app via AppleScript).")
    launcher = new_session.write_launcher(project, command)
    run = "bash " + shlex.quote(launcher)
    if dry_run:
        os.remove(launcher)
        return run
    run_osascript(new_session.terminal_script(run), run)
    return run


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
    agent, model = detect_agent(repo_root, session)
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


def resume_feature(repo_root, feature_name, dry_run=False):
    """Spawns a terminal resuming one feature via /resume-work. Returns {agent, model, command, run}.

    Unlike implement_proposal/implement_all, a feature has no per-session project_dir or recorded
    agent of its own -- the dashboard only ever serves one project (repo_root) -- so detect_agent()
    is called with an empty session dict and falls straight through to the CLAUDE.md/AGENTS.md
    check. The model comes from the feature's own phase-recommended model (session_lifecycle.py's
    resume_command()), not this module's generic per-agent MODELS default, so the spawned session
    opens with the same model /active-features would already recommend; MODELS is only a fallback
    for a phase with no recommended_model.
    """
    features = {f["feature"]: f for f in sessions_view.active_features(repo_root)}
    if feature_name not in features:
        raise ValueError("unknown feature %r" % feature_name)
    feature = features[feature_name]
    agent, default_model = detect_agent(repo_root, {})
    model = feature.get("model") or default_model
    command = build_command(agent, model, "/resume-work %s" % feature_name)
    run = spawn_terminal(str(repo_root), command, dry_run=dry_run)
    return {"agent": agent, "model": model, "command": command, "run": run}
