"""Registry of host project roots the dashboard aggregates Sessions & Retros from.

The dashboard (dashboard_server.py) is a framework-rooted singleton: its repo_root is always the
AIAgentCoreRules checkout itself (Path(__file__).resolve().parents[2] in dashboard_control.py),
which is correct for the Rules/Processes/Skills/Tools tabs -- framework-owned, identical in every
project. Sessions & Retros are different: they are host-project-owned data, written by
session_lifecycle.py's reports_root() under whichever project the engineer was actually working
in (see project_root.py's host_of_layer(), which unwinds a GitIgnoreExternals/AIAgentCoreRules
symlink back to that host project) -- never under the framework checkout, unless someone works
directly in it (the "dogfood" case).

Stored at ~/.dashboard_config/projects.json, outside any project checkout, so one dashboard
instance can aggregate every project this core layer has been installed into. install.py
registers a project's root here after a successful install (see Tools/setup/install.py);
dashboard_server.py's "Refresh paths" button (REFRESH_SCRIPT below) prunes roots that no longer
exist on disk.

DASHBOARD_CONFIG_DIR overrides the config directory, read fresh on every call (not cached at
import time) so tests can isolate it with mock.patch.dict(os.environ, ...) regardless of import
order -- the same purpose dashboard_control.py's DASHBOARD_RUNTIME_DIR serves for runtime state,
but that one is safe to freeze at import time because its callers thread an explicit path
parameter through; here, sessions_view/retros_view/agent_launch call known_roots(repo_root) with
no such parameter, so the override has to be resolved lazily instead.
"""
import json
import os
from pathlib import Path

CONFIG_FILE_NAME = 'projects.json'
SCHEMA_VERSION = 1


def config_path():
    override = os.environ.get('DASHBOARD_CONFIG_DIR')
    base = Path(override) if override else Path.home() / '.dashboard_config'
    return base / CONFIG_FILE_NAME


def load_roots():
    """Registered project roots (absolute paths, as strings), in registration order. A missing
    or corrupt config is treated as empty -- never raises, so a read-only or absent home
    directory degrades to "no extra projects" rather than breaking the dashboard."""
    try:
        data = json.loads(config_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict):
        return []
    roots = data.get('roots')
    if not isinstance(roots, list):
        return []
    return [root for root in roots if isinstance(root, str)]


def write_roots(roots):
    """Atomic write (temp file + replace), same pattern dashboard_control.py uses for
    server.json, so a reader never observes a partially written file."""
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(
        json.dumps({'schema_version': SCHEMA_VERSION, 'roots': roots}, indent=2) + '\n',
        encoding='utf-8')
    temporary.replace(path)


def known_roots(repo_root):
    """Every project root this dashboard instance aggregates Sessions & Retros from: repo_root
    itself first (the framework checkout, for the dogfood case where it has no registry entry of
    its own), then every registered project, deduped by realpath."""
    roots = [str(repo_root)]
    seen = {os.path.realpath(str(repo_root))}
    for registered in load_roots():
        resolved = os.path.realpath(registered)
        if resolved not in seen:
            seen.add(resolved)
            roots.append(registered)
    return roots


def prune_missing():
    """Remove registered roots whose directory no longer exists. Returns the removed roots
    (unchanged, so callers can report what the registry now holds without a second read)."""
    roots = load_roots()
    kept = [root for root in roots if os.path.isdir(root)]
    removed = [root for root in roots if root not in kept]
    if removed:
        write_roots(kept)
    return removed


# Injected via build_page()'s extra_head by dashboard_server.py, next to agent_launch.py's
# RESUME_SCRIPT -- same reason: the Sessions & metrics tab's button lives in HTML inserted via
# innerHTML (sessions_view.render_html()'s returned string), where an embedded <script> would not
# run, so the handler has to be a real page-level script instead.
REFRESH_SCRIPT = """<script>
async function refreshDashboardPaths(button) {
  const note = button.parentNode.querySelector(".copied");
  note.textContent = "Refreshing…";
  try {
    const res = await fetch("/api/refresh-paths", {method: "POST"});
    let data;
    try {
      data = await res.json();
    } catch (parseErr) {
      note.textContent = "Unexpected response (status " + res.status + "). Is the server up to date?";
      return;
    }
    if (!res.ok) {
      note.textContent = "Failed: " + (data.error || "unknown error");
      return;
    }
    note.textContent = data.removed.length
      ? "Removed " + data.removed.length + ", kept " + data.kept + "."
      : "Nothing to remove (" + data.kept + " kept).";
  } catch (err) {
    note.textContent = "Server not reachable at this origin.";
  }
}
</script>"""
