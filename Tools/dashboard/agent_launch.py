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
import sessions_view  # noqa: E402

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


def open_proposals_all(repo_root):
    """[{n, file, change, why, status, detail, folder, folder_name, project}] for every currently
    pending proposal across every retro.md under every root dashboard_projects.known_roots()
    returns -- no sessions_view.MAX_SESSIONS cap, unlike retros_view.retro_rows()'s table (that
    cap exists only to keep the Retros *table* short; a compile pass must not silently miss an
    open proposal in session 51). sessions_view.session_dirs() is already unsliced -- every caller
    applies [:MAX_SESSIONS] itself -- so it is reused directly rather than re-walking
    dashboard_projects.known_roots() a second time.

    `folder` is the session's *absolute* path, not just its name: session_lifecycle.py's
    retro_folder() accepts `--folder <any os.path.isdir() path>` and uses it verbatim, bypassing
    its own single-project reports_root() lookup -- the only way a session spawned in one project
    can mark a retro that belongs to a different registered project."""
    items = []
    for path in sessions_view.session_dirs(repo_root):
        retro_path = path / 'retro.md'
        if not retro_path.is_file():
            continue
        try:
            text = retro_path.read_text(errors="replace")
        except OSError:
            continue
        session = sessions_view.load_session(path) or {}
        project = sessions_view.project_label(session)
        for item in retro_page.statuses(text):
            if item["status"] == "pending":
                items.append(dict(item, folder=str(path), folder_name=path.name, project=project))
    return items


def compile_meta_retro_prompt(script_path, items):
    """The compile job's prompt: one line per open proposal (with its mark command), then the
    consolidate/dedupe/conflict/delegate instructions. Points at retro_page.py's proposal format
    directly -- a narrower, push-button sibling to /generate-meta-review's full periodic,
    engineer-run session-cost audit (Processes/MetaReview.md); the two must stay distinct, so this
    never re-invokes that process or writes to its output files."""
    rows = []
    for item in items:
        mark = retro_page.mark_command(script_path, item["folder"], item["n"], "applied")
        rows.append(
            "- %s · %s · #%d · %s — %s (why: %s)\n  Mark applied: %s"
            % (item["project"], item["folder_name"], item["n"], item["file"], item["change"],
               item["why"], mark)
        )
    listing = "\n".join(rows)
    return (
        "Compile every currently open retro proposal across every registered project into one "
        "consolidated meta-retro report. This is a push-button, proposal-only pass -- distinct "
        "from /generate-meta-review's periodic, engineer-run session-cost audit "
        "(Processes/MetaReview.md); do not re-invoke that process or write to its output files.\n\n"
        "Open proposals (project · session folder · # · file — change (why)), "
        "each with the command that marks it applied once resolved:\n%s\n\n"
        "Do the following:\n"
        "1. Group the proposals, merge near-duplicates (the same change proposed in different "
        "sessions) into one entry, and flag -- rather than silently resolve -- any two proposals "
        "that make contradictory changes to the same file or rule.\n"
        "2. Write the consolidated report to "
        "GitIgnoreReports/MetaReviews/<YYYY-MM-DD>_MetaRetroCompile.md (a filename distinct from "
        "/generate-meta-review's own <date>_MetaReview.html/_Tickets.md, so the two are never "
        "confused).\n"
        "3. For every surviving, non-conflicting proposal, delegate the actual implementation to "
        "its own subagent call (the Agent tool, one per proposal or small independent batch) "
        "rather than implementing it yourself in this session.\n"
        "4. After each subagent finishes, mark that proposal's source retro.md applied with its "
        "command above (a duplicate proposal spanning two retros gets marked in both, each noting "
        "the other).\n"
        "5. Leave a flagged-conflict proposal pending, with a note on it explaining the conflict, "
        "instead of guessing which side to keep.\n\n"
        "This orchestrating session is pinned to a cheap model on purpose, but that does not make "
        "the delegated implementation work cheap -- do not under-provision the subagents' own "
        "models just because this session is cheap." % listing
    )


def compile_meta_retro(repo_root, dry_run=False):
    """Launch the configured agent to compile every currently open retro proposal across every
    registered project into one consolidated report, delegating each surviving proposal to its own
    subagent. Returns {agent, model, count, run}.

    Model pinned via detect_agent() directly, not resolve_launch() -- same reason
    resume_launch.republish_feature() pins Haiku/Luna (Backlog/0013): this is an unattended,
    one-shot action, so the engineer's saved launch_config default or current session model must
    not leak into a pass that spans every registered project's open work."""
    items = open_proposals_all(repo_root)
    if not items:
        raise ValueError("No open retro proposals across any registered project.")
    agent, model = detect_agent(repo_root, {})
    script_path = str(Path(repo_root) / 'Tools' / 'session-lifecycle' / 'session_lifecycle.py')
    prompt = compile_meta_retro_prompt(script_path, items)
    command = build_command(agent, model, prompt)
    run = spawn_terminal(str(repo_root), command, dry_run=dry_run)
    return {"agent": agent, "model": model, "count": len(items), "run": run}


# Injected via build_page()'s extra_head by dashboard_server.py, next to RESUME_SCRIPT/
# REFRESH_SCRIPT above -- same reason: retros_view.render_html()'s returned string is inserted via
# innerHTML, where an embedded <script> would not run, so the handler has to be a real page-level
# script instead.
COMPILE_META_RETRO_SCRIPT = """<script>
async function compileMetaRetro(button) {
  const note = button.parentNode.querySelector(".copied");
  button.disabled = true;
  note.textContent = "Starting…";
  try {
    const res = await fetch("/api/compile-meta-retro", {method: "POST", headers: {"Content-Type": "application/json"}});
    let data;
    try {
      data = await res.json();
    } catch (parseErr) {
      note.textContent = "Unexpected response (status " + res.status + "). Is the server up to date?";
      button.disabled = false;
      return;
    }
    if (!res.ok) {
      note.textContent = "Failed: " + (data.error || "unknown error");
      button.disabled = false;
      return;
    }
    const count = data.result.count;
    note.textContent = "Opened a new terminal (" + count + " open proposal" + (count === 1 ? "" : "s") + ").";
  } catch (err) {
    note.textContent = "Server not reachable at this origin.";
    button.disabled = false;
  }
}
</script>"""
