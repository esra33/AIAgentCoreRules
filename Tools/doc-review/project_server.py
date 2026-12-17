"""Persistent, request-scoped feature previews; selection is never server-global."""
import functools
import html
import json
import os
import sys
import hashlib
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

import review_server as view
import pr_notes
import task_review
from sidecar_store import SidecarStore

doc_drift_view = view.doc_drift_view
check_drift = doc_drift_view.check_drift

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'feature-state'))
import feature_state

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'setup'))
import project_config

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'session-lifecycle'))
import resume_launch

_batch_lock = threading.Lock()
_batch_launches = {}
_BATCH_RETRY_SECONDS = 15

TITLES = ('Home', 'Plan', 'TDD', 'GDD', 'Framework Class Diagram', 'Concrete Class Diagram', 'Flow Diagram', 'Sequence Diagram', 'LLM Performance')
ROLES = ('plan', 'tdd', 'gdd', 'framework_class_diagram', 'concrete_class_diagram', 'flow_diagram', 'sequence_diagram', 'performance')


def feature_path(root, name):
    path = (root / name).resolve()
    if not name or path.parent != root.resolve() or not path.is_dir():
        raise ValueError('Unknown feature')
    return path


def artifact_path(directory, value):
    if not isinstance(value, str):
        return None
    path = (directory / value).resolve()
    if not path.is_relative_to(directory.resolve()):
        raise ValueError('Artifact path escapes feature directory')
    return path


def diagram_progress(state, tabs):
    if not state:
        return {}
    by_role = {}
    active_phase = state['current_phase'] in {'4_implementation', '3_implementation'} and state['status'] == 'in_progress'
    for task in state['tasks']:
        done = task['status'] == 'done'
        active = (active_phase and task.get('implementation_active', False) and not done
                  and not state['batches'].get(task['id'], {}).get('open_pr'))
        for role, ids in task.get('diagram_nodes', {}).items():
            nodes = by_role.setdefault(role, {})
            for node in ids:
                counts = nodes.setdefault(node, {'done': 0, 'total': 0, 'active': False})
                counts['done'] += done
                counts['total'] += 1
                counts['active'] |= active
    return {tab['id']: by_role[tab['role']] for tab in tabs
            if tab['kind'] == 'mmd' and tab.get('role') in by_role}


def project_tabs(root, directory=None, drift_project=None, drift_label=None, project=None):
    entries = feature_state.list_features(root)
    labels = {}
    hidden = set()
    order_file = root / 'feature-home-order.json'
    if order_file.is_file():
        order = json.loads(order_file.read_text(encoding='utf-8'))
        if not isinstance(order, list):
            raise ValueError('feature-home-order.json must contain an array')
        for item in order:
            if isinstance(item, str):
                labels.setdefault(item, item)
            elif isinstance(item, dict) and isinstance(item.get('name'), str) and item.get('hidden') is True:
                hidden.add(item['name'])
            elif isinstance(item, dict) and isinstance(item.get('name'), str) and isinstance(item.get('title'), str):
                name = item['name']
                labels.setdefault(name, f"{name} · {item['title']}")
            else:
                raise ValueError('Home order entries must be feature names or objects with name and title or hidden')
        priorities = {name: index for index, name in enumerate(labels)}
        entries.sort(key=lambda entry: priorities.get(entry['feature'], len(order)))
    if directory and directory.name in hidden:
        raise ValueError('Unknown feature')
    entries = [entry for entry in entries if entry['feature'] not in hidden]
    rows = ['# Active features', '']
    for entry in entries:
        name = Path(entry.get('feature_dir', root / entry['feature'])).name
        suffix = ' — migration required' if not (root / name / 'state.json').exists() else ''
        selected = ' — selected' if directory and directory.resolve().name == name else ''
        label = html.escape(labels.get(name, name))
        target = '?feature=' + quote(name, safe='')
        resume_btn = (' <button type="button" class="resume-feature" data-feature="' + html.escape(name, quote=True)
                      + '" onclick="resumeFeature(this)">Resume</button> <span class="copied" aria-live="polite"></span>')
        rows.append(f'<p><a href="{target}">{label}</a>{suffix}{selected}{resume_btn}</p>')
    if not entries:
        rows.append('No active features found.')
    tabs = [{'title': 'Home', 'kind': 'md', 'file': '#home', 'path': root, 'content': '\n'.join(rows)}]
    state = feature_state.load_state(directory) if directory and (directory / 'state.json').exists() else None

    # Add Plan tab
    if directory and state is None:
        tab = {'title': 'Plan', 'kind': 'md', 'file': '#plan', 'path': root, 'content': 'Migration required. Run the feature-state migration command explicitly.'}
    elif state:
        path = directory / (state['feature'] + '_Progress.md')
        tab = {'title': 'Plan', 'kind': 'progress', 'file': '#progress', 'path': path}
    else:
        tab = {'title': 'Plan', 'kind': 'md', 'file': '#plan', 'path': root, 'content': 'Pending generation or data not found yet.'}
    tabs.append(tab)

    # Add phase-report tabs (after Plan, before TDD/GDD)
    if state:
        phase_reports = state.get('phase_reports', {})
        for phase_key in sorted(phase_reports, key=lambda key: int(key.split("_", 1)[0])):
            report_path = phase_reports[phase_key]
            path = artifact_path(directory, report_path)
            if path and path.is_file():
                phase_number = int(phase_key.split("_", 1)[0])
                phase_label = feature_state.phase_name(phase_key)
                title = f"Phase {phase_number}: {phase_label} Report"
                tab = {'title': title, 'kind': 'md', 'file': str(path.relative_to(directory.resolve())),
                       'path': path}
                tabs.append(tab)

        # Add milestone-report tabs (ad hoc summaries within a phase, e.g. a V-stage) in registration order
        for report in state.get('milestone_reports', []):
            path = artifact_path(directory, report.get('path'))
            if path and path.is_file():
                tab = {'title': report['label'], 'kind': 'md', 'file': str(path.relative_to(directory.resolve())),
                       'path': path}
                tabs.append(tab)

    # Add remaining fixed tabs (TDD, GDD, diagrams, performance)
    for title, role in zip(TITLES[2:], ROLES[1:]):
        tab = {'title': title, 'kind': 'md', 'file': '#' + role, 'path': root, 'content': 'Pending generation or data not found yet.'}
        tab['role'] = role
        if directory and state is None:
            tab['content'] = 'Migration required. Run the feature-state migration command explicitly.'
        if state:
            roles = state.get('artifact_roles', {})
            value = roles.get(role)
            if role == 'sequence_diagram' and value is None and roles.get('life_cycle_diagram'):
                value = roles['life_cycle_diagram']
                tab.update(title='Life Cycle Diagram', file='#life_cycle_diagram')
            if isinstance(value, list):
                value = value[0] if len(value) == 1 else None
            path = artifact_path(directory, value)
            if role == 'performance':
                reports = view.perf_view.find_reports_root(directory / 'state.json')
                if reports:
                    tab.update(kind='perf', path=reports, progress=directory / (state['feature'] + '_Progress.md'))
                    tab.pop('content')
            elif path and path.is_file():
                tab.update(kind='mmd' if path.suffix == '.mmd' else 'md', path=path, file=str(path.relative_to(directory.resolve())))
                tab.pop('content')
        tabs.append(tab)

    # A project-wide overview of the SERVED project's own doc-drift registry (resolved via
    # Tools/setup/project_config.py's "doc_drift" path, independent of AIAgentCoreRules's own
    # Documentation/ registry -- that one gets its own tab in Tools/dashboard instead).
    tabs.append({'title': 'Doc Drift', 'kind': 'project-drift', 'file': '#drift', 'path': root,
                 'drift_project': drift_project, 'drift_label': drift_label or ''})

    # Project-scoped cross-session blackboard feed -- only this SERVED project's boards, unlike
    # Tools/dashboard's machine-wide aggregation across every registered project.
    if project is not None:
        tabs.append({'title': 'Blackboards', 'kind': 'blackboard', 'file': '#blackboards', 'path': project})

    for index, tab in enumerate(tabs):
        tab['id'] = 'd' + str(index)
    return tabs


class ProjectHandler(view.ReviewRequestHandler):
    def __init__(self, *args, features_root, project, doc_drift_root, **kwargs):
        self.features_root = features_root
        self.project = project
        self.doc_drift_project = check_drift.project_for(project, doc_drift_root)
        self.directory = None
        self.project_tabs = []
        super().__init__(*args, doc_paths=[project / '_project.md'], store=None, **kwargs)

    def _context(self):
        parsed = urlsplit(self.path)
        name = parse_qs(parsed.query).get('feature', [''])[0]
        self.directory = feature_path(self.features_root, name) if name else None
        self._doc_paths = [self.directory / '_feature.md'] if self.directory else [self.project / '_project.md']
        self._store = SidecarStore(self.directory, feature=True) if self.directory else None
        self._original_query = parsed.query
        self.path = parsed.path
        self.project_tabs = project_tabs(self.features_root, self.directory, self.doc_drift_project,
                                          f"{self.project.name}'s own Documentation/*.md pages",
                                          project=self.project)

    def do_GET(self):
        try:
            self._context()
            if self.path == '/api/health':
                self._send_json({'project': str(self.project), 'pid': os.getpid()})
            elif self.path == '/':
                republish_action = ''
                if (self.directory and (self.directory / 'state.json').is_file()
                        and project_config.is_publishable(self.project)):
                    republish_action = (
                        '<button type="button" class="republish-feature" data-feature="'
                        + html.escape(self.directory.name, quote=True)
                        + '" onclick="republishFeature(this)">Republish</button> '
                        '<span class="copied" aria-live="polite"></span>'
                    )
                page = view.build_page(self._doc_paths, live=True, tabs=self.project_tabs,
                                        extra_head=resume_launch.RESUME_SCRIPT,
                                        extra_header_actions=republish_action)
                prefix = '<script>const originalFetch=window.fetch.bind(window);const selectedFeature=new URLSearchParams(location.search).get("feature");window.fetch=(input,options)=>{if(typeof input==="string"&&input.startsWith("/api/")&&selectedFeature){input += (input.includes("?")?"&":"?")+"feature="+encodeURIComponent(selectedFeature);}return originalFetch(input,options);};</script>'
                prefix += '<script>window.projectTopology=' + json.dumps(self._topology()) + ';</script>'
                self._send_html(page.replace('<head>', '<head>' + prefix))
            elif self.path == '/api/state':
                threads = self._store.load()['threads'] if self._store else []
                for thread in threads:
                    artifact_path(self.directory, thread['anchor']['file'])
                    thread['resolution'] = view.resolve_thread(self.directory, thread)
                state = feature_state.load_state(self.directory) if self.directory and (self.directory / 'state.json').is_file() else None
                self._send_json({'mtimes': view._collect_mtimes(self.project_tabs), 'threads': threads,
                                 'topology': self._topology(), 'diagram_progress': diagram_progress(state, self.project_tabs)})
            elif self.path == '/api/sources':
                self._send_json(view._collect_sources(self.project_tabs))
            else:
                super().do_GET()
        except (ValueError, OSError, KeyError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _topology(self):
        shape = [(tab['kind'], tab['file'], str(tab['path'])) for tab in self.project_tabs]
        home = self.project_tabs[0]['content']
        return hashlib.sha256(json.dumps([shape, home]).encode()).hexdigest()

    def do_POST(self):
        # Compare against the path only, not self.path raw: the page's own fetch() override
        # (injected in do_GET's '/' branch) appends "?feature=<selected>" to every /api/ call
        # once a feature is selected, so an exact match against self.path would miss here --
        # unlike /api/exit and the comment routes below, which get a second chance to match
        # after _context() strips the query, this early return has none.
        path = urlsplit(self.path).path
        if path == '/api/exit':
            super().do_POST()
            return
        if path == '/api/resume-feature':
            self._handle_resume_feature()
            return
        if path == '/api/republish':
            self._handle_republish()
            return
        if path == '/api/resume-task':
            self._handle_resume_task()
            return
        if path == '/api/complete-task':
            self._handle_complete_task()
            return
        if path == '/api/resync-doc':
            self._handle_resync_doc()
            return
        if path == '/api/resync-all-docs':
            self._handle_resync_all_docs()
            return
        if path == '/api/resolve-drift':
            self._handle_resolve_drift()
            return
        try:
            self._context()
            if self.directory is None or not (self.directory / 'state.json').is_file():
                raise ValueError('Select a migrated feature before commenting')
            super().do_POST()
        except (ValueError, OSError, KeyError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_resume_feature(self):
        body = self._read_json_body()
        if body is None:
            return
        try:
            result = resume_launch.resume_feature(self.project, body.get('feature'))
            self._send_json({'result': result})
        except (ValueError, TypeError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_republish(self):
        body = self._read_json_body()
        if body is None:
            return
        if not project_config.is_publishable(self.project):
            self._send_json({'error': 'this project is not configured as publishable (ai-agent-core.json)'}, status=400)
            return
        try:
            result = resume_launch.republish_feature(self.project, body.get('feature'))
            self._send_json({'result': result})
        except (ValueError, TypeError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_resume_task(self):
        body = self._read_json_body()
        if body is None:
            return
        try:
            if not isinstance(body, dict):
                raise ValueError('Expected a JSON object')
            if 'action' in body:
                self._launch_batch(body)
                return
            result = resume_launch.resume_task(self.project, body.get('feature'), body.get('task_id'), body.get('task_title'))
            self._send_json({'result': result})
        except (ValueError, TypeError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_resync_doc(self):
        body = self._read_json_body()
        if body is None:
            return
        try:
            entry = check_drift.record_confirmation(body.get('doc'), '', self.doc_drift_project)
            self._send_json({'result': entry})
        except (ValueError, TypeError, KeyError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_resync_all_docs(self):
        try:
            resynced = []
            for entry in check_drift.check_all(self.doc_drift_project):
                if entry['drifted']:
                    check_drift.record_confirmation(entry['doc'], '', self.doc_drift_project)
                    resynced.append(entry['doc'])
            self._send_json({'resynced': resynced})
        except (ValueError, TypeError, KeyError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _handle_resolve_drift(self):
        body = self._read_json_body()
        if body is None:
            return
        try:
            result = doc_drift_view.resolve_drift(self.project, body.get('doc'), self.doc_drift_project)
            self._send_json({'result': result})
        except (ValueError, TypeError, KeyError, RuntimeError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _task_action_directory(self, *, expected_feature=None):
        if self.headers.get_content_type() != 'application/json':
            raise ValueError('Task actions require a JSON request')
        origin = self.headers.get('Origin')
        if origin and urlsplit(origin).netloc != self.headers.get('Host'):
            raise ValueError('Task actions must come from this preview')
        name = parse_qs(urlsplit(self.path).query).get('feature', [''])[0]
        if expected_feature is not None and name != expected_feature:
            raise ValueError('Select the feature before launching a batch')
        return feature_path(self.features_root, name)

    def _handle_complete_task(self):
        body = super()._read_json_body()
        if body is None:
            return
        try:
            directory = self._task_action_directory()
            task_id = body.get('task_id') if isinstance(body, dict) else None
            state = feature_state.load_state(directory)
            task = next((item for item in state['tasks'] if item['id'] == task_id), None)
            if state['workflow_version'] not in {2, 3} or not task:
                raise ValueError('Unknown Phase 3 task')
            if state['batches'].get(task_id):
                raise ValueError('Complete this task through its batch plan')
            if task['status'] != 'done':
                if not task_review.can_launch(state, task):
                    raise ValueError('This task is outside active Phase 3 implementation')
                feature_state.update_state(directory, 'task', {'id': task_id, 'status': 'done'}, state['revision'])
            self._send_json({'ok': True})
        except (ValueError, OSError) as error:
            self._send_json({'error': str(error)}, status=400)

    def _launch_batch(self, body):
        name = body.get('feature')
        if not isinstance(name, str):
            raise ValueError('Select the feature before launching a batch')
        directory = self._task_action_directory(expected_feature=name)
        task_id = body.get('task_id')
        index = body.get('batch')
        action = body.get('action')
        if not isinstance(task_id, str) or type(index) is not int or action not in ('implement', 'iterate'):
            raise ValueError('Invalid batch action')
        key = (directory, task_id)
        with _batch_lock:
            now = time.monotonic()
            expired = [item for item, until in _batch_launches.items() if until <= now]
            for item in expired:
                del _batch_launches[item]
            if key in _batch_launches:
                raise ValueError('A session for this task was just requested')
            _batch_launches[key] = float('inf')
        launched = False
        try:
            state = feature_state.load_state(directory)
            task = next((item for item in state['tasks'] if item['id'] == task_id), None)
            if state['workflow_version'] not in {2, 3} or not task or not task_review.can_launch(state, task):
                raise ValueError('This task is outside active Phase 3 implementation')
            batch = state['batches'].get(task_id, {})
            number = batch.get('open_pr')
            pr = pr_notes.fetch_pr_notes(number, self.project, fresh=True) if number else {}
            steps = task_review.batch_steps(batch, task, {'files': [], 'batch_files': {}}, pr, True)
            if not 1 <= index <= len(steps) or steps[index - 1].get('action') != action:
                raise ValueError('This batch action is no longer available. Refresh the preview.')
            if feature_state.load_state(directory)['revision'] != state['revision']:
                raise ValueError('The feature changed during this request. Refresh the preview.')
            resume_launch.resume_batch(self.project, name, task_id, index,
                                       review=pr if action == 'iterate' else None,
                                       reconcile=bool(number and action == 'implement'))
            launched = True
        finally:
            with _batch_lock:
                if launched:
                    _batch_launches[key] = time.monotonic() + _BATCH_RETRY_SECONDS
                else:
                    _batch_launches.pop(key, None)
        self._send_json({'ok': True})

    def _read_json_body(self):
        body = super()._read_json_body()
        if body and body.get('anchor'):
            anchor = body['anchor']
            path = artifact_path(self.directory, anchor.get('file'))
            if path is None or not path.is_file() or path.suffix not in ('.md', '.mmd'):
                raise ValueError('Comment target must be a feature document or diagram')
        return body


def serve_project(project, features_root=None, port=None, open_browser=False):
    project = project.resolve()
    root = project_config.resolve_path(project, 'features', override=features_root)
    doc_drift_root = project_config.resolve_path(project, 'doc_drift')
    factory = functools.partial(ProjectHandler, features_root=root, project=project, doc_drift_root=doc_drift_root)
    server = view._bind_server(factory, port)
    url = f'http://127.0.0.1:{server.server_address[1]}/'
    print(url, flush=True)
    if open_browser:
        view._open_url(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
