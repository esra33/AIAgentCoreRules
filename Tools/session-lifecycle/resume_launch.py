"""Terminal-launch primitives for resuming a feature with the project's preferred coding agent.

Shared by Tools/dashboard/agent_launch.py (Active Features table, Retros tab) and
Tools/doc-review/project_server.py (the feature-tracker's own Home tab). This module lives here,
not under Tools/dashboard, because Tools/session-lifecycle already owns the "features and their
resume command" concept (session_lifecycle.py's own resume_command()/scan_features()), and
Tools/dashboard already depends on it (agent_launch.py imports retro_page from here) -- so putting
it here adds no new dependency edge for the dashboard, and keeps the core feature-tracker tool
(Tools/doc-review) from depending on the admin dashboard package just to spawn a terminal.

No "preferred agent" setting exists anywhere in this project's own config (ai-agent-core.json has
no such field; the installer's --agent flag is write-only at setup time). Detection here is a
fresh, best-effort signal: CLAUDE.md vs AGENTS.md presence at the project root, the same marker
the installer itself uses to tell the two setups apart (CodingStandards.md). AIAgentCoreRules'
own sessions have neither file at their own root (it's the framework source, not an installed host
project), so the fallback is the session's own recorded `agent` field in session.json, which
session_lifecycle.py already derives correctly from the session transcript.

Reuses new_session.py's launcher-script mechanism (write_launcher/terminal_script) rather than
duplicating it, but not its osascript() helper: that one calls sys.exit() on failure, which is
correct for a one-shot CLI but would kill the whole server process if reused inside a request
handler. run_osascript() below does the same subprocess call and permission-hint lookup, and
raises instead.
"""
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'new-session'))
import new_session  # noqa: E402

MODELS = {"claude": "haiku", "codex": "luna"}

# Injected via build_page()'s extra_head by both dashboard_server.py and project_server.py. Uses
# the data-feature + onclick="resumeFeature(this)" pattern review_server.py's own
# openMermaidEditor button already uses, so it keeps working once the button's HTML is injected
# into a tab panel via innerHTML (a <script> tag there would not run, but this inline handler
# attribute does).
RESUME_SCRIPT = """<script>
async function resumeFeature(button) {
  const feature = button.dataset.feature;
  const note = button.parentNode.querySelector(".copied");
  note.textContent = "Starting…";
  try {
    const res = await fetch("/api/resume-feature", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({feature: feature}),
    });
    let data;
    try {
      data = await res.json();
    } catch (parseErr) {
      // A non-JSON body (e.g. a plain 404/500 error page) means this server has no
      // /api/resume-feature route at all -- most likely an old process that predates this
      // button and needs restarting, not a reachability problem.
      note.textContent = "Unexpected response (status " + res.status + "). Is the server up to date?";
      return;
    }
    note.textContent = res.ok ? "Opened a new terminal." : "Failed: " + (data.error || "unknown error");
  } catch (err) {
    note.textContent = "Server not reachable at this origin.";
  }
}

async function resumeTask(button) {
  const feature = button.dataset.feature;
  const taskId = button.dataset.taskId;
  const taskTitle = button.dataset.taskTitle;
  const note = button.parentNode.querySelector(".copied");
  note.textContent = "Starting…";
  try {
    const res = await fetch("/api/resume-task", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({feature: feature, task_id: taskId, task_title: taskTitle}),
    });
    let data;
    try {
      data = await res.json();
    } catch (parseErr) {
      note.textContent = "Unexpected response (status " + res.status + "). Is the server up to date?";
      return;
    }
    note.textContent = res.ok ? "Opened a new terminal." : "Failed: " + (data.error || "unknown error");
  } catch (err) {
    note.textContent = "Server not reachable at this origin.";
  }
}
</script>"""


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


SESSION_LIFECYCLE_SCRIPT = Path(__file__).resolve().parent / 'session_lifecycle.py'


def active_features(repo_root):
    """repo_root/Tools/session-lifecycle/session_lifecycle.py does not exist as a path -- Tools/
    lives only in the AIAgentCoreRules checkout (this module's own directory), reached from a host
    project through a GitIgnore(d)Externals/AIAgentCoreRules symlink rather than copied into the
    host project's own tree. The target project is passed via CLAUDE_PROJECT_DIR instead, which
    current_project_dir() in session_lifecycle.py checks before any cwd/script-path heuristic."""
    if not SESSION_LIFECYCLE_SCRIPT.is_file():
        return []
    try:
        environment = dict(os.environ, CLAUDE_PROJECT_DIR=str(repo_root))
        result = subprocess.run(
            [sys.executable, str(SESSION_LIFECYCLE_SCRIPT), 'features', '--json'],
            cwd=repo_root, capture_output=True, text=True, timeout=10, check=True, env=environment)
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def resume_feature(repo_root, feature_name, dry_run=False):
    """Spawns a terminal resuming one feature via /resume-work. Returns {agent, model, command, run}.

    A feature has no per-session project_dir or recorded agent of its own -- both callers (the
    dashboard, the feature-tracker preview server) only ever serve one project each -- so
    detect_agent() is called with an empty session dict and falls straight through to the
    CLAUDE.md/AGENTS.md check. model comes from the feature's own phase-recommended model
    (session_lifecycle.py's resume_command()/phase_models()), not MODELS' generic per-agent
    default, so the spawned session opens with the same model /active-features already
    recommends; MODELS is only a fallback for a phase with no recommended_model.
    """
    features = {f["feature"]: f for f in active_features(repo_root)}
    if feature_name not in features:
        raise ValueError("unknown feature %r" % feature_name)
    feature = features[feature_name]
    agent, default_model = detect_agent(repo_root, {})
    model = feature.get("model") or default_model
    command = build_command(agent, model, "/resume-work %s" % feature_name)
    run = spawn_terminal(str(repo_root), command, dry_run=dry_run)
    return {"agent": agent, "model": model, "command": command, "run": run}


def resume_task(repo_root, feature_name, task_id, task_title, dry_run=False):
    """Spawns a terminal resuming one feature with a specific task flagged for focus. Returns
    {agent, model, command, run}. Same feature/model lookup as resume_feature(); only the prompt
    differs, appending a " — focus on task <id>: <title>" clause that resume-work's SKILL.md
    Step 1 splits back out to prioritize that task (without skipping the phase/gate flow)."""
    features = {f["feature"]: f for f in active_features(repo_root)}
    if feature_name not in features:
        raise ValueError("unknown feature %r" % feature_name)
    if not task_id:
        raise ValueError("task_id is required")
    feature = features[feature_name]
    agent, default_model = detect_agent(repo_root, {})
    model = feature.get("model") or default_model
    prompt = "/resume-work %s — focus on task %s" % (feature_name, task_id)
    if task_title:
        prompt += ": %s" % task_title
    command = build_command(agent, model, prompt)
    run = spawn_terminal(str(repo_root), command, dry_run=dry_run)
    return {"agent": agent, "model": model, "command": command, "run": run}
