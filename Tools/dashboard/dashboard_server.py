"""Single-instance dashboard over this repo's own rules, processes, skills, sessions and tools.

Reuses Tools/doc-review/review_server.py's generic server core (page shell, tab/panel
switching, mtime-poll live refresh, static asset serving) the same way project_server.py does.
Each tab's content is pre-rendered server-side HTML (kind='md', a 'content' string) -- the same
trick project_server.py's own Home tab uses, relying on marked.js passing raw HTML straight
through instead of treating it as markdown source.
"""
import functools
import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'doc-review'))
import preview_control  # noqa: E402
import review_server as view  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'session-lifecycle'))
import launch_config  # noqa: E402
import retro_page  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_launch  # noqa: E402
import backlog_core  # noqa: E402
import backlog_view  # noqa: E402
import blackboards_view  # noqa: E402
import dashboard_projects  # noqa: E402
import governance_view  # noqa: E402
import graph_view  # noqa: E402
import processes_view  # noqa: E402
import retros_view  # noqa: E402
import rules_view  # noqa: E402
import sessions_view  # noqa: E402
import skills_view  # noqa: E402
import tools_view  # noqa: E402
import usage_view  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
STATIC_DIR = Path(__file__).resolve().parent / 'static'

SECTIONS = (
    ('Rules & tags', rules_view),
    ('Processes & routing', processes_view),
    ('Skills & commands', skills_view),
    ('Sessions & metrics', sessions_view),
    ('Blackboards', blackboards_view),
    ('Retros', retros_view),
    ('Backlog', backlog_view),
    ('Tools manual', tools_view),
    ('Governance', governance_view),
    ('Routing + Governance graph', graph_view),
)

FEATURE_REVIEW_BUTTON = (
    '<button type="button" class="dash-neutral-button" id="open-feature-review" onclick="openFeatureReview(this)">'
    'Feature Review</button>'
)

# Same fetch-then-window.open(name) pattern as review_server.py's own openMermaidEditor:
# starting (or reusing) a managed preview_control.py server and opening it under a fixed window
# name re-focuses an already-open tab instead of stacking a new one on every click.
FEATURE_REVIEW_SCRIPT = """<script>
async function openFeatureReview(button) {
  button.disabled = true;
  try {
    const res = await fetch("/api/feature-review", { method: "POST" });
    const data = await res.json();
    if (data.error) {
      alert("Error: " + data.error);
    } else if (data.url) {
      window.open(data.url, "feature-review");
    }
  } catch (err) {
    alert("Failed to open the Feature Review server: " + err.message);
  } finally {
    button.disabled = false;
  }
}
</script>"""

CONFIG_DIALOG = """
<button type="button" class="dash-neutral-button" id="open-launch-config">Config</button>
<dialog id="launch-config" aria-labelledby="launch-config-title">
  <h2 id="launch-config-title">Dashboard config</h2>
  <form>
    <label>Agent Source
      <select name="agent_source">
        <option value="auto">Auto</option>
        <option value="claude">Claude Code</option>
        <option value="codex">Codex</option>
      </select>
    </label>
    <label>Default Model <select name="default_model"></select></label>
    <label hidden>Custom model ID <input name="custom_model" maxlength="128"></label>
    <label>Smallest Model <select name="smallest_model"></select></label>
    <label hidden>Custom smallest model ID <input name="custom_smallest_model" maxlength="128"></label>
    <label>Frontier Model <select name="frontier_model"></select></label>
    <label hidden>Custom frontier model ID <input name="custom_frontier_model" maxlength="128"></label>
    <p role="status"></p>
    <button type="button" class="dash-neutral-button" data-close>Cancel</button>
    <button type="submit" class="dash-neutral-button">Save</button>
  </form>
</dialog>
"""


def dashboard_tabs(repo_root):
    tabs = []
    for title, module in SECTIONS:
        tabs.append({
            'title': title,
            'kind': 'md',
            'file': '#' + module.__name__,
            'path': repo_root,
            'content': module.render_html(repo_root),
        })
    # This repo's own Doc Drift registry (Tools/doc-drift) -- unlike every section above, reuses
    # the generic kind: 'project-drift' renderer (JSON model + client-side JS) instead of a
    # pre-rendered 'md' string, the same renderer project_server.py's feature-tracker uses for a
    # served host project's own registry. drift_project omitted (None) resolves to this tool's
    # own AIAgentCoreRules default, which is exactly what the dashboard always serves.
    tabs.append({'title': 'Doc Drift', 'kind': 'project-drift', 'file': '#drift', 'path': repo_root,
                 'drift_label': "AIAgentCoreRules's own Documentation/*.md pages"})
    for index, tab in enumerate(tabs):
        tab['id'] = 'd' + str(index)
    return tabs


class DashboardHandler(view.ReviewRequestHandler):
    def __init__(self, *args, repo_root, **kwargs):
        self.repo_root = repo_root
        self.dashboard_tabs = []
        super().__init__(*args, doc_paths=[repo_root], store=None, static_dir=STATIC_DIR, **kwargs)

    def do_GET(self):
        try:
            if self.path == '/api/health':
                self._send_json({'repo_root': str(self.repo_root), 'pid': os.getpid()})
            elif self.path == '/api/config':
                self._get_config()
            elif urlsplit(self.path).path == '/':
                self.dashboard_tabs = dashboard_tabs(self.repo_root)
                self._send_html(view.build_page(
                    self._doc_paths, live=True, tabs=self.dashboard_tabs,
                    extra_head=graph_view.head_extra() + agent_launch.RESUME_SCRIPT + dashboard_projects.REFRESH_SCRIPT
                    + agent_launch.COMPILE_META_RETRO_SCRIPT + usage_view.BANNER_SCRIPT + FEATURE_REVIEW_SCRIPT
                    + '<script defer src="/static/launch_config.js"></script>',
                    extra_header_actions=FEATURE_REVIEW_BUTTON + CONFIG_DIALOG,
                ))
            elif self.path == '/api/state':
                self.dashboard_tabs = dashboard_tabs(self.repo_root)
                self._send_json({'mtimes': view._collect_mtimes(self.dashboard_tabs)})
            elif self.path == '/api/usage':
                self._send_json({'current': usage_view.current_usage(self.repo_root)})
            elif self.path == '/api/sources':
                self.dashboard_tabs = dashboard_tabs(self.repo_root)
                self._send_json(view._collect_sources(self.dashboard_tabs))
            elif self.path.startswith('/api/tool-help'):
                self._handle_tool_help()
            elif self.path.startswith('/retro'):
                self._handle_retro()
            elif urlsplit(self.path).path == '/backlog':
                self._handle_backlog()
            else:
                super().do_GET()
        except (ValueError, OSError, KeyError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_tool_help(self):
        params = parse_qs(urlsplit(self.path).query)
        tool = params.get('tool', [''])[0]
        try:
            text = tools_view.tool_help(self.repo_root, tool)
            self._send_json({'tool': tool, 'help': text})
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_retro(self):
        params = parse_qs(urlsplit(self.path).query)

        # Check for meta-retro compile report
        is_meta = params.get('meta', [''])[0] == '1'
        if is_meta:
            meta_retro_path = self.repo_root / 'GitIgnoreReports' / 'MetaReviews' / '2026-12-15_MetaRetroCompile.md'
            if not meta_retro_path.is_file():
                self.send_error(404)
                return
            script_path = str(self.repo_root / 'Tools' / 'session-lifecycle' / 'session_lifecycle.py')
            out_path = retro_page.render(str(meta_retro_path), script_path)
            self._send_html(Path(out_path).read_text())
            return

        # Handle regular session retro
        folder = params.get('folder', [''])[0]
        folder_path = agent_launch.session_folder(self.repo_root, folder)
        retro_md = folder_path / 'retro.md' if folder_path else None
        if not retro_md or not retro_md.is_file():
            self.send_error(404)
            return
        script_path = str(self.repo_root / 'Tools' / 'session-lifecycle' / 'session_lifecycle.py')
        out_path = retro_page.render(str(retro_md), script_path)
        self._send_html(Path(out_path).read_text())

    def _get_config(self):
        response = {
            "model_choices": launch_config.MODEL_CHOICES,
            "most_advanced_model": launch_config.MOST_ADVANCED_MODEL,
        }
        try:
            response["config"] = launch_config.read()
        except ValueError:
            response["config"] = launch_config.DEFAULT
            response["warning"] = "The saved config is invalid. Save to replace it."
        self._send_json(response)

    def _handle_backlog(self):
        filename = parse_qs(urlsplit(self.path).query).get('item', [''])[0]
        try:
            item = backlog_core.read_item(self.repo_root, filename)
        except (ValueError, FileNotFoundError):
            self.send_error(404)
            return
        self._send_html(backlog_view.render_detail(item))

    def _save_config(self):
        expected_host = f"127.0.0.1:{self.server.server_address[1]}"
        if (self.headers.get("Host") != expected_host
                or self.headers.get("Origin") != f"http://{expected_host}"
                or self.headers.get_content_type() != "application/json"):
            self._send_json({"error": "Save from the dashboard page."}, status=403)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 4096:
                raise ValueError("Invalid config request size.")
            body = json.loads(self.rfile.read(length))
            self._send_json({"config": launch_config.save(body)})
        except ValueError as error:
            self._send_json({"error": str(error)}, status=400)
        except OSError as error:
            self._send_json({"error": str(error)}, status=500)

    def _open_feature_review(self):
        host = f"127.0.0.1:{self.server.server_address[1]}"
        if self.headers.get("Host") != host or self.headers.get("Origin") != f"http://{host}":
            self._send_json({"error": "Launch from the dashboard page."}, status=403)
            return
        launcher = self.repo_root / 'Tools' / 'doc-review' / 'doc_review.py'
        try:
            result = subprocess.run(
                [sys.executable, '-B', str(launcher), 'preview', 'start', '--project', str(self.repo_root)],
                capture_output=True, text=True, timeout=30, check=True)
            # A stale preview restart prints a notice before the final URL.
            url = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ''
            if not url.startswith('http://127.0.0.1:'):
                raise ValueError('Missing local preview URL.')
            self._send_json({'url': url})
        except subprocess.CalledProcessError as error:
            self._send_json({'error': error.stderr.strip() or str(error)}, status=500)
        except (ValueError, OSError, subprocess.TimeoutExpired) as error:
            self._send_json({'error': str(error)}, status=500)

    def do_POST(self):
        if self.path == '/api/feature-review':
            self._open_feature_review()
            return
        if self.path == '/api/config':
            self._save_config()
            return
        if self.path == '/api/exit':
            super().do_POST()
            return
        if self.path == '/api/feature-review':
            self._handle_feature_review()
            return
        if self.path == '/api/implement':
            self._handle_implement()
            return
        if self.path == '/api/implement-backlog':
            self._handle_implement_backlog()
            return
        if self.path == '/api/compile-meta-retro':
            self._handle_compile_meta_retro()
            return
        if self.path == '/api/create-backlog-item':
            self._handle_create_backlog_item()
            return
        if self.path == '/api/disregard-backlog':
            self._handle_disregard_backlog()
            return
        if self.path == '/api/remove-backlog':
            self._handle_remove_backlog()
            return
        if self.path == '/api/resume-feature':
            self._handle_resume_feature()
            return
        if self.path == '/api/refresh-paths':
            self._handle_refresh_paths()
            return
        if self.path == '/api/resync-doc':
            self._handle_resync_doc()
            return
        if self.path == '/api/resync-all-docs':
            self._handle_resync_all_docs()
            return
        if self.path == '/api/resolve-drift':
            self._handle_resolve_drift()
            return
        self.send_error(404)

    def _handle_resync_doc(self):
        body = self._read_json_body()
        if body is None:
            return
        try:
            entry = view.doc_drift_view.check_drift.record_confirmation(body.get('doc'), '')
            self._send_json({'result': entry})
        except (ValueError, TypeError, KeyError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_resync_all_docs(self):
        try:
            resynced = []
            for entry in view.doc_drift_view.check_drift.check_all():
                if entry['drifted']:
                    view.doc_drift_view.check_drift.record_confirmation(entry['doc'], '')
                    resynced.append(entry['doc'])
            self._send_json({'resynced': resynced})
        except (ValueError, TypeError, KeyError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_resolve_drift(self):
        body = self._read_json_body()
        if body is None:
            return
        try:
            result = view.doc_drift_view.resolve_drift(self.repo_root, body.get('doc'))
            self._send_json({'result': result})
        except (ValueError, TypeError, KeyError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_refresh_paths(self):
        removed = dashboard_projects.prune_missing()
        self._send_json({'removed': removed, 'kept': len(dashboard_projects.load_roots())})

    def _handle_implement(self):
        body = self._read_json_body()
        if body is None:
            return
        folder, number = body.get('folder'), body.get('n')
        try:
            if number == 'all':
                self._send_json({'results': agent_launch.implement_all(self.repo_root, folder)})
            else:
                result = agent_launch.implement_proposal(self.repo_root, folder, int(number))
                self._send_json({'results': [dict(result, n=number)]})
        except (ValueError, TypeError, RuntimeError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_feature_review(self):
        host = f"127.0.0.1:{self.server.server_address[1]}"
        if self.headers.get("Host") != host or self.headers.get("Origin") != f"http://{host}":
            self._send_json({"error": "Open from the dashboard page."}, status=403)
            return
        output = io.StringIO()
        try:
            with redirect_stdout(output):
                preview_control.control('start', self.repo_root)
            self._send_json({'url': output.getvalue().splitlines()[-1]})
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_compile_meta_retro(self):
        host = f"127.0.0.1:{self.server.server_address[1]}"
        if self.headers.get("Host") != host or self.headers.get("Origin") != f"http://{host}":
            self._send_json({"error": "Launch from the dashboard page."}, status=403)
            return
        try:
            self._send_json({'result': agent_launch.compile_meta_retro(self.repo_root)})
        except (ValueError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_resume_feature(self):
        body = self._read_json_body()
        if body is None:
            return
        try:
            result = agent_launch.resume_feature(self.repo_root, body.get('feature'))
            self._send_json({'result': result})
        except (ValueError, TypeError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_implement_backlog(self):
        host = f"127.0.0.1:{self.server.server_address[1]}"
        if (self.headers.get("Host") != host or self.headers.get("Origin") != f"http://{host}"
                or self.headers.get_content_type() != "application/json"):
            self._send_json({"error": "Launch from the dashboard page."}, status=403)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 4096:
                raise ValueError("Invalid backlog request size.")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("Expected a backlog item.")
            item = backlog_core.read_item(self.repo_root, body.get('item'))
            if item['closed']:
                raise ValueError("This backlog item is closed.")
            self._send_json({'result': agent_launch.implement_backlog(self.repo_root, item)})
        except (ValueError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_create_backlog_item(self):
        host = f"127.0.0.1:{self.server.server_address[1]}"
        if (self.headers.get("Host") != host or self.headers.get("Origin") != f"http://{host}"
                or self.headers.get_content_type() != "application/json"):
            self._send_json({"error": "Create from the dashboard page."}, status=403)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 8192:
                raise ValueError("Invalid backlog request size.")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("Expected a backlog item.")
            item = backlog_core.create_item(
                self.repo_root, body.get('title'), body.get('description'),
                body.get('priority'), body.get('effort'), body.get('lane'),
            )
            result = {'filename': item['filename'], 'url': backlog_view.item_url(item['filename'])}
            if body.get('compliment'):
                result['agent'] = agent_launch.compliment_backlog(self.repo_root, item)
            self._send_json({'result': result})
        except (ValueError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_disregard_backlog(self):
        host = f"127.0.0.1:{self.server.server_address[1]}"
        if (self.headers.get("Host") != host or self.headers.get("Origin") != f"http://{host}"
                or self.headers.get_content_type() != "application/json"):
            self._send_json({"error": "Disregard from the dashboard page."}, status=403)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 4096:
                raise ValueError("Invalid backlog request size.")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("Expected a backlog item.")
            item = backlog_core.disregard_item(self.repo_root, body.get('item'))
            self._send_json({'result': {'filename': item['filename'], 'status': item['status']}})
        except (ValueError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_remove_backlog(self):
        host = f"127.0.0.1:{self.server.server_address[1]}"
        if (self.headers.get("Host") != host or self.headers.get("Origin") != f"http://{host}"
                or self.headers.get_content_type() != "application/json"):
            self._send_json({"error": "Remove from the dashboard page."}, status=403)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 4096:
                raise ValueError("Invalid backlog request size.")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("Expected a backlog item.")
            result = backlog_core.remove_item(self.repo_root, body.get('item'))
            self._send_json({'result': result})
        except (ValueError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)


def serve_dashboard(repo_root, port=None):
    factory = functools.partial(DashboardHandler, repo_root=repo_root)
    server = view._bind_server(factory, port)
    url = f'http://127.0.0.1:{server.server_address[1]}/'
    print(url, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    serve_dashboard(REPO_ROOT)
