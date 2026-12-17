"""Project preview contracts and request isolation."""
import functools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_server
from review_server import _bind_server


def run(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return result.stdout.strip()


class ProjectPreviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Path(self.tmp.name).resolve()
        self.root = self.project / 'Assets/GitIgnoreAssets/Features'
        self.doc_drift_root = self.project / 'Assets/GitIgnoreAssets/DocDrift'
        for name in ('Alpha', 'Beta'):
            directory = self.root / name
            directory.mkdir(parents=True)
            state = project_server.feature_state.create_state(directory, name)
            state.update(workflow_version=1, current_phase='1_intake')  # Exercise legacy reports.
            (directory / 'Design.md').write_text('# Design\nFeature content')
            # Artifact registration uses the public update API in production.
            state['artifact_roles']['tdd'] = 'Design.md'
            (directory / 'state.json').write_text(json.dumps(state))

    def test_fixedTabsAndMissingPlaceholders(self):
        tabs = project_server.project_tabs(self.root, self.root / 'Alpha')
        self.assertEqual([tab['title'] for tab in tabs], list(project_server.TITLES) + ['Doc Drift'])
        self.assertIn('Beta', tabs[0]['content'])
        self.assertEqual(tabs[2]['file'], 'Design.md')
        self.assertIn('Pending generation', tabs[3]['content'])

    def test_blackboards_tab_omitted_without_project(self):
        tabs = project_server.project_tabs(self.root)
        self.assertNotIn('Blackboards', [tab['title'] for tab in tabs])

    def test_blackboards_tab_added_when_project_passed(self):
        tabs = project_server.project_tabs(self.root, project=self.project)
        blackboard_tabs = [tab for tab in tabs if tab['title'] == 'Blackboards']
        self.assertEqual(len(blackboard_tabs), 1)
        tab = blackboard_tabs[0]
        self.assertEqual(tab['kind'], 'blackboard')
        self.assertEqual(tab['path'], self.project)
        model = json.loads(project_server.view._tab_source(tab))
        self.assertEqual(model['boards'], [])

    def test_home_order_keeps_unlisted_features_in_recency_order(self):
        for name in ('Gamma', 'Closed'):
            project_server.feature_state.create_state(self.root / name, name)
        closed = project_server.feature_state.load_state(self.root / 'Closed')
        closed['status'] = 'on_hold'
        project_server.feature_state.save_state(self.root / 'Closed', closed)
        home = project_server.project_tabs(self.root)[0]['content']
        self.assertLess(home.index('Gamma'), home.index('Beta'))
        self.assertLess(home.index('Beta'), home.index('Alpha'))
        (self.root / 'feature-home-order.json').write_text(
            json.dumps(['Missing', {'name': 'Alpha', 'title': 'Input & reply'}, 'Closed'])
        )
        home = project_server.project_tabs(self.root)[0]['content']
        self.assertLess(home.index('Alpha'), home.index('Gamma'))
        self.assertLess(home.index('Gamma'), home.index('Beta'))
        self.assertNotIn('Closed', home)
        self.assertNotIn('Missing', home)
        self.assertIn('href="?feature=Alpha">Alpha · Input &amp; reply</a>', home)

    def test_home_order_update_changes_live_topology(self):
        handler = object.__new__(project_server.ProjectHandler)
        handler.project_tabs = project_server.project_tabs(self.root)
        before = handler._topology()
        (self.root / 'feature-home-order.json').write_text(json.dumps(['Alpha', 'Beta']))
        handler.project_tabs = project_server.project_tabs(self.root)
        self.assertNotEqual(before, handler._topology())

    def test_hidden_feature_is_omitted_from_home(self):
        (self.root / 'feature-home-order.json').write_text(
            json.dumps([{'name': 'Beta', 'hidden': True}])
        )
        home = project_server.project_tabs(self.root)[0]['content']
        self.assertIn('Alpha', home)
        self.assertNotIn('Beta', home)
        with self.assertRaisesRegex(ValueError, 'Unknown feature'):
            project_server.project_tabs(self.root, self.root / 'Beta')

    def test_milestoneReportTabInsertedAfterPlanBeforeFixedTabs(self):
        directory = self.root / 'Alpha'
        (directory / 'V0Summary.md').write_text('# V0 Summary\nDone.')
        state = project_server.feature_state.load_state(directory)
        state['milestone_reports'] = [{'label': 'V0 Summary', 'path': 'V0Summary.md'}]
        (directory / 'state.json').write_text(json.dumps(state))
        tabs = project_server.project_tabs(self.root, directory)
        titles = [tab['title'] for tab in tabs]
        self.assertEqual(titles, ['Home', 'Plan', 'V0 Summary'] + list(project_server.TITLES[2:]) + ['Doc Drift'])
        self.assertEqual(tabs[2]['file'], 'V0Summary.md')

    def test_phase8_report_tab_survives_state_reload(self):
        directory = self.root / 'Alpha'
        (directory / 'Alpha_Retrospective.md').write_text('# Retrospective\n## Step 1 — Discovery Gaps')
        state = project_server.feature_state.load_state(directory)
        state['current_phase'] = '8_retrospective'
        (directory / 'state.json').write_text(json.dumps(state))
        project_server.feature_state.update_state(directory, 'phase-report',
            {'phase': '8_retrospective', 'path': 'Alpha_Retrospective.md'}, state['revision'])
        for _ in range(2):
            tabs = project_server.project_tabs(self.root, directory)
            report = next(tab for tab in tabs if tab['title'] == 'Phase 8: Retrospective Report')
            self.assertEqual(report['file'], 'Alpha_Retrospective.md')
            self.assertIn('Step 1', report['path'].read_text())

    def test_v3_report_tabs_follow_phase_order_and_labels(self):
        directory = self.root / 'Alpha'
        feature_state = project_server.feature_state
        state = feature_state.load_state(directory)
        state.update(workflow_version=3, current_phase='3_implementation')
        for phase in reversed(feature_state.WORKFLOWS[3][:2]):
            name = f'{phase}.md'
            (directory / name).write_text('# Approved evidence')
            state['phase_reports'][phase] = name
        feature_state.save_state(directory, state)
        tabs = project_server.project_tabs(self.root, directory)
        self.assertEqual([tab['title'] for tab in tabs[2:4]],
                         ['Phase 1: Intake and Discovery Report', 'Phase 2: Design and Planning Report'])

    def test_integrationChecklist_sources_are_feature_scoped_and_refresh(self):
        directory = self.root / 'Alpha'
        state = project_server.feature_state.load_state(directory)
        state['current_phase'] = '6_integration'
        project_server.feature_state.save_state(directory, state)
        items = [{'id': 'a', 'title': 'Factory', 'status': 'in_progress', 'notes': 'Source inspected'}]
        project_server.feature_state.update_state(directory, 'integration-checklist', {'items': items}, state['revision'])
        def source(name):
            tabs = project_server.project_tabs(self.root, self.root / name)
            sources = project_server.view._collect_sources(tabs)
            return json.loads(sources['d1'])
        alpha = source('Alpha')
        checklist = next(phase for phase in alpha['phases'] if phase['key'] == '6_integration')['integration_checklist']
        self.assertEqual(checklist['current_id'], 'a')
        beta = source('Beta')
        self.assertFalse(next(phase for phase in beta['phases'] if phase['key'] == '6_integration')['integration_checklist']['recorded'])
        items[0]['status'] = 'done'
        state = project_server.feature_state.load_state(directory)
        project_server.feature_state.update_state(directory, 'integration-checklist', {'items': items}, state['revision'])
        refreshed = next(phase for phase in source('Alpha')['phases'] if phase['key'] == '6_integration')['integration_checklist']
        self.assertEqual((refreshed['completed'], refreshed['remaining'], refreshed['current_id']), (1, 0, None))

    def test_fourDiagramRoles_eachResolvesToItsOwnTab(self):
        directory = self.root / 'Alpha'
        (directory / 'Diagrams').mkdir()
        names = {
            'framework_class_diagram': '01a_FrameworkClassDiagram.mmd',
            'concrete_class_diagram': '01b_ConcreteClassDiagram.mmd',
            'flow_diagram': '02_FlowDiagram.mmd',
            'sequence_diagram': '03_SequenceDiagram.mmd',
        }
        for role, name in names.items():
            (directory / 'Diagrams' / name).write_text(f'%% {role}')
        state = project_server.feature_state.load_state(directory)
        for role, name in names.items():
            state['artifact_roles'][role] = f'Diagrams/{name}'
        (directory / 'state.json').write_text(json.dumps(state))
        tabs = {tab['title']: tab for tab in project_server.project_tabs(self.root, directory)}
        for title, role in (('Framework Class Diagram', 'framework_class_diagram'),
                             ('Concrete Class Diagram', 'concrete_class_diagram'),
                             ('Flow Diagram', 'flow_diagram'),
                             ('Sequence Diagram', 'sequence_diagram')):
            self.assertEqual(tabs[title]['file'], f'Diagrams/{names[role]}')
            self.assertEqual(tabs[title]['kind'], 'mmd')

    def test_sequenceTabStillShowsLegacyLifeCycleArtifact(self):
        directory = self.root / 'Alpha'
        legacy = directory / '03_LifeCycleDiagram.mmd'
        legacy.write_text('stateDiagram-v2')
        state = project_server.feature_state.load_state(directory)
        state['artifact_roles']['life_cycle_diagram'] = legacy.name
        (directory / 'state.json').write_text(json.dumps(state))
        tabs = {tab['title']: tab for tab in project_server.project_tabs(self.root, directory)}
        self.assertEqual(tabs['Life Cycle Diagram']['path'], legacy)
        self.assertNotIn('Sequence Diagram', tabs)

    def test_home_tab_rows_get_a_resume_button(self):
        tabs = project_server.project_tabs(self.root, self.root / 'Alpha')
        content = tabs[0]['content']
        self.assertIn('data-feature="Alpha"', content)
        self.assertIn('onclick="resumeFeature(this)"', content)

    def test_resume_feature_route_delegates_to_resume_launch(self):
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/resume-feature'
        fake_result = {"agent": "claude", "model": "haiku", "command": ["claude"], "run": "bash x"}
        with mock.patch.object(project_server.resume_launch, 'resume_feature', return_value=fake_result) as resume:
            request = Request(url, data=json.dumps({'feature': 'Alpha'}).encode(),
                               headers={'Content-Type': 'application/json'})
            with urlopen(request) as response:
                self.assertEqual(json.load(response)['result'], fake_result)
        resume.assert_called_once_with(self.project, 'Alpha')

    def test_resume_feature_route_matches_with_selected_feature_query_string(self):
        # The page's own fetch() override appends "?feature=<selected>" to every /api/ call once
        # a feature is selected -- the route must still match, not fall through to a 404.
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/resume-feature?feature=Alpha'
        fake_result = {"agent": "claude", "model": "haiku", "command": ["claude"], "run": "bash x"}
        with mock.patch.object(project_server.resume_launch, 'resume_feature', return_value=fake_result) as resume:
            request = Request(url, data=json.dumps({'feature': 'Beta'}).encode(),
                               headers={'Content-Type': 'application/json'})
            with urlopen(request) as response:
                self.assertEqual(json.load(response)['result'], fake_result)
        resume.assert_called_once_with(self.project, 'Beta')

    def test_resume_feature_route_reports_unknown_feature_as_400(self):
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/resume-feature'
        with mock.patch.object(project_server.resume_launch, 'resume_feature', side_effect=ValueError('unknown feature')):
            request = Request(url, data=json.dumps({'feature': 'Nope'}).encode(),
                               headers={'Content-Type': 'application/json'})
            with self.assertRaises(HTTPError) as caught:
                urlopen(request)
            self.assertEqual(caught.exception.code, 400)

    def test_republish_route_delegates_to_resume_launch(self):
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/republish'
        fake_result = {"agent": "claude", "model": "haiku", "command": ["claude"], "run": "bash x"}
        with mock.patch.object(project_server.resume_launch, 'republish_feature', return_value=fake_result) as republish:
            request = Request(url, data=json.dumps({'feature': 'Alpha'}).encode(),
                               headers={'Content-Type': 'application/json'})
            with urlopen(request) as response:
                self.assertEqual(json.load(response)['result'], fake_result)
        republish.assert_called_once_with(self.project, 'Alpha')

    def test_republish_route_reports_unknown_feature_as_400(self):
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/republish'
        with mock.patch.object(project_server.resume_launch, 'republish_feature', side_effect=ValueError('unknown feature')):
            request = Request(url, data=json.dumps({'feature': 'Nope'}).encode(),
                               headers={'Content-Type': 'application/json'})
            with self.assertRaises(HTTPError) as caught:
                urlopen(request)
            self.assertEqual(caught.exception.code, 400)

    def test_republish_button_shown_only_for_a_selected_migrated_feature(self):
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/'
        with urlopen(url + '?feature=Alpha') as response:
            page = response.read().decode()
        self.assertIn('data-feature="Alpha"', page)
        self.assertIn('onclick="republishFeature(this)"', page)
        with urlopen(url) as response:
            home_page = response.read().decode()
        # The republishFeature() JS helper is always injected via extra_head (RESUME_SCRIPT);
        # only the button markup itself is conditional on a selected, migrated feature.
        self.assertNotIn('onclick="republishFeature(this)"', home_page)

    def test_republish_button_and_route_disabled_when_project_is_not_publishable(self):
        (self.project / 'ai-agent-core.json').write_text(json.dumps({
            'schema_version': 1, 'paths': {'features': 'Assets/GitIgnoreAssets/Features',
                                            'design_documents': 'Assets/GitIgnoreAssets/DesignDocuments'},
            'publishable': False,
        }))
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/'
        with urlopen(url + '?feature=Alpha') as response:
            page = response.read().decode()
        self.assertNotIn('onclick="republishFeature(this)"', page)
        with mock.patch.object(project_server.resume_launch, 'republish_feature') as republish:
            request = Request(f'http://127.0.0.1:{server.server_address[1]}/api/republish',
                               data=json.dumps({'feature': 'Alpha'}).encode(),
                               headers={'Content-Type': 'application/json'})
            with self.assertRaises(HTTPError) as caught:
                urlopen(request)
            self.assertEqual(caught.exception.code, 400)
        republish.assert_not_called()

    def test_batch_route_validates_fresh_pr_and_rejects_duplicate_or_stale_launch(self):
        directory = self.root / 'Alpha'
        state = project_server.feature_state.load_state(directory)
        state.update(workflow_version=3, current_phase='3_implementation',
                     tasks=[{'id': 'T1', 'status': 'todo', 'title': 'Test'}],
                     batches={'T1': {'plan': ['First', 'Second'], 'merged': 0, 'open_pr': 7}})
        project_server.feature_state.save_state(directory, state)
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/resume-task?feature=Alpha'

        def request(action, batch):
            return Request(url, data=json.dumps({'feature': 'Alpha', 'task_id': 'T1',
                                                 'action': action, 'batch': batch}).encode(),
                           headers={'Content-Type': 'application/json'})

        pr = {'number': 7, 'state': 'OPEN', 'notes': [{'body': 'Fresh feedback'}]}
        with mock.patch.object(project_server.pr_notes, 'fetch_pr_notes', return_value=pr) as fetch, \
             mock.patch.object(project_server.resume_launch, 'resume_batch') as resume:
            with self.assertRaises(HTTPError):
                urlopen(request('implement', 2))
            with urlopen(request('iterate', 1)) as response:
                self.assertEqual(json.load(response), {'ok': True})
            with self.assertRaises(HTTPError):
                urlopen(request('iterate', 1))
            resume.assert_called_once_with(self.project, 'Alpha', 'T1', 1, review=pr, reconcile=False)
            self.assertEqual(fetch.call_count, 2)
            fetch.assert_called_with(7, self.project, fresh=True)

    def test_rejectsFeatureAndArtifactTraversal(self):
        with self.assertRaises(ValueError):
            project_server.feature_path(self.root, '../Elsewhere')
        with self.assertRaises(ValueError):
            project_server.artifact_path(self.root / 'Alpha', '../../outside.md')

    def test_diagram_progress_is_feature_and_role_scoped(self):
        directory = self.root / 'Alpha'
        framework = 'framework_class_diagram'
        concrete = 'concrete_class_diagram'
        state = project_server.feature_state.load_state(directory)
        state['current_phase'] = '4_implementation'
        for role in (framework, concrete):
            path = directory / (role + '.mmd')
            path.write_text('classDiagram\n  class Engine')
            state['artifact_roles'][role] = path.name
        state['tasks'] = [
            {'id': 'T1', 'status': 'done', 'diagram_nodes': {framework: ['Engine'], concrete: ['Engine']}},
            {'id': 'T2', 'status': 'partial', 'diagram_nodes': {concrete: ['Engine']}, 'implementation_active': True},
            {'id': 'T3', 'status': 'todo'},
        ]
        (directory / 'state.json').write_text(json.dumps(state))
        roles = {tab.get('role'): tab['id'] for tab in project_server.project_tabs(self.root, directory)}
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/state?feature='

        def progress(feature):
            with urlopen(url + feature) as response:
                return json.load(response)['diagram_progress']

        self.assertEqual(progress('Alpha'), {
            roles[framework]: {'Engine': {'done': 1, 'total': 1, 'active': False}},
            roles[concrete]: {'Engine': {'done': 1, 'total': 2, 'active': True}},
        })
        self.assertEqual(progress('Beta'), {})
        project_server.feature_state.update_state(
            directory, 'batch', {'task_id': 'T2', 'value': {'open_pr': 42}}, state['revision'])
        self.assertEqual(progress('Alpha')[roles[concrete]]['Engine'],
                         {'done': 1, 'total': 2, 'active': False})

    def test_commentsAreRequestScopedAndSourceFilesRemainUnchanged(self):
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        url = 'http://127.0.0.1:' + str(server.server_address[1])
        for name in ('Alpha', 'Beta'):
            payload = {'anchor': {'kind': 'text', 'file': 'Design.md', 'quote': 'Feature content'}, 'text': name}
            request = Request(url + '/api/comment?feature=' + name, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
            with urlopen(request) as response:
                self.assertEqual(json.load(response)['id'], 't1')
        for name in ('Alpha', 'Beta'):
            with urlopen(url + '/api/state?feature=' + name) as response:
                threads = json.load(response)['threads']
            self.assertEqual(len(threads), 1)
            self.assertEqual(threads[0]['replies'][0]['text'], name)
            self.assertEqual((self.root / name / 'Design.md').read_text(), '# Design\nFeature content')
        request = Request(url + '/api/comment', data=b'{}', headers={'Content-Type': 'application/json'})
        with self.assertRaises(HTTPError) as caught:
            urlopen(request)
        self.assertEqual(caught.exception.code, 400)


class ProjectDriftTests(unittest.TestCase):
    """The project-wide Doc Drift tab and its resync routes against the SERVED project's own
    doc-drift registry (Assets/GitIgnoreAssets/DocDrift/doc_reviews.json), reusing
    check_drift/doc_drift_view -- never reimplementing drift detection here, and never touching
    AIAgentCoreRules's own registry."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Path(self.tmp.name).resolve()
        self.root = self.project / 'Assets/GitIgnoreAssets/Features'
        self.root.mkdir(parents=True)
        self.doc_drift_root = self.project / 'Assets/GitIgnoreAssets/DocDrift'
        run(self.project, 'init', '-q')
        run(self.project, 'config', 'user.email', 'test@example.com')
        run(self.project, 'config', 'user.name', 'Test')
        (self.project / 'src.md').write_text('one\n')
        run(self.project, 'add', '.')
        run(self.project, 'commit', '-q', '-m', 'initial')
        self.sha_before = run(self.project, 'rev-parse', 'HEAD')
        (self.project / 'src.md').write_text('one\ntwo\n')
        run(self.project, 'add', '.')
        run(self.project, 'commit', '-q', '-m', 'change src')
        self.sha_after = run(self.project, 'rev-parse', 'HEAD')
        self.drift_project = project_server.check_drift.project_for(self.project, self.doc_drift_root)

    def write_registry(self, reviews):
        project_server.check_drift.save_registry({'about': 'test', 'reviews': reviews}, self.drift_project)

    def test_doc_drift_tab_shows_the_served_projects_own_label(self):
        tabs = project_server.project_tabs(self.root, drift_project=self.drift_project,
                                            drift_label=f"{self.project.name}'s own Documentation/*.md pages")
        self.assertEqual(tabs[-1]['title'], 'Doc Drift')
        self.assertEqual(tabs[-1]['kind'], 'project-drift')
        self.assertIn(self.project.name, tabs[-1]['drift_label'])

    def test_resync_doc_route_pins_confirmed_sha_to_head(self):
        self.write_registry([{'doc': 'Documentation/x.md', 'sources': ['src.md'], 'confirmed_sha': self.sha_before}])
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/resync-doc'
        request = Request(url, data=json.dumps({'doc': 'Documentation/x.md'}).encode(),
                           headers={'Content-Type': 'application/json'})
        with urlopen(request) as response:
            result = json.load(response)['result']
        self.assertEqual(result['confirmed_sha'], self.sha_after)

    def test_resync_all_docs_route_only_touches_drifted_entries(self):
        self.write_registry([
            {'doc': 'Documentation/x.md', 'sources': ['src.md'], 'confirmed_sha': self.sha_before},
            {'doc': 'Documentation/y.md', 'sources': [], 'confirmed_sha': self.sha_after},
        ])
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/resync-all-docs'
        with urlopen(Request(url, data=b'')) as response:
            result = json.load(response)
        self.assertEqual(result['resynced'], ['Documentation/x.md'])
        entries = {entry['doc']: entry for entry in project_server.check_drift.check_all(self.drift_project)}
        self.assertEqual(entries['Documentation/x.md']['confirmed_sha'], self.sha_after)
        self.assertEqual(entries['Documentation/y.md']['confirmed_sha'], self.sha_after)

    def test_resync_is_isolated_from_aiagentcorerules_own_registry(self):
        # A resync against this project's own registry must never touch AIAgentCoreRules's own
        # doc_reviews.json (the default Project when no project= is passed).
        self.write_registry([{'doc': 'Documentation/x.md', 'sources': ['src.md'], 'confirmed_sha': self.sha_before}])
        own_registry_before = project_server.check_drift.REVIEWS_FILE.read_text()
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/resync-doc'
        request = Request(url, data=json.dumps({'doc': 'Documentation/x.md'}).encode(),
                           headers={'Content-Type': 'application/json'})
        with urlopen(request):
            pass
        self.assertEqual(project_server.check_drift.REVIEWS_FILE.read_text(), own_registry_before)

    def test_resolve_drift_route_spawns_a_terminal_with_a_project_scoped_confirm_command(self):
        self.write_registry([{'doc': 'Documentation/x.md', 'sources': ['src.md'], 'confirmed_sha': self.sha_before}])
        server = _bind_server(functools.partial(project_server.ProjectHandler, features_root=self.root, project=self.project, doc_drift_root=self.doc_drift_root), None)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_address[1]}/api/resolve-drift'
        request = Request(url, data=json.dumps({'doc': 'Documentation/x.md'}).encode(),
                           headers={'Content-Type': 'application/json'})
        with mock.patch.object(project_server.resume_launch, 'spawn_terminal', return_value='bash x') as spawn:
            with urlopen(request) as response:
                result = json.load(response)['result']
        self.assertEqual(result['run'], 'bash x')
        prompt = spawn.call_args.args[1][-1]
        self.assertIn('Documentation/x.md', prompt)
        self.assertIn(str(self.project), prompt)


class ProjectPreviewRootTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Path(self.tmp.name).resolve()

    def served_root(self, override=None, environment=None):
        server = mock.Mock(server_address=('127.0.0.1', 12345))
        with mock.patch.dict(os.environ, environment or {}, clear=True), \
             mock.patch.object(project_server.view, '_bind_server', return_value=server) as bind:
            project_server.serve_project(self.project, features_root=override)
        server.serve_forever.assert_called_once()
        server.server_close.assert_called_once()
        return bind.call_args.args[0].keywords['features_root']

    def test_configured_feature_directory_and_override_precedence(self):
        (self.project / 'ai-agent-core.json').write_text(json.dumps({
            'schema_version': 1, 'paths': {'features': 'Assets/Documentation/Features', 'design_documents': 'Assets/Documentation/DesignDocuments',
                                            'doc_drift': 'Assets/Documentation/DocDrift'}
        }))
        self.assertEqual(self.served_root(), self.project / 'Assets/Documentation/Features')
        environment = {'SESSION_FEATURES_ROOT': str(self.project / 'EnvironmentFeatures')}
        self.assertEqual(self.served_root(environment=environment), self.project / 'EnvironmentFeatures')
        self.assertEqual(self.served_root(override=self.project / 'ExplicitFeatures', environment=environment),
                         self.project / 'ExplicitFeatures')

    def test_project_without_config_uses_legacy_directory(self):
        self.assertEqual(self.served_root(), self.project / 'Assets/GitIgnoreAssets/Features')

    def test_invalid_config_fails_before_binding(self):
        (self.project / 'ai-agent-core.json').write_text('{invalid')
        with mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(project_server.view, '_bind_server') as bind:
            with self.assertRaises(RuntimeError):
                project_server.serve_project(self.project)
        bind.assert_not_called()


if __name__ == '__main__':
    unittest.main()
