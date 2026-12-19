"""Each view's render_html() against small synthetic fixture trees (never the real repo).

    python3 -m unittest discover -s Tools/dashboard/tests -p 'test_*.py'
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

TOOL_DIR = Path(__file__).resolve().parents[1]
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import backlog_core  # noqa: E402
import backlog_view  # noqa: E402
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


class FixtureTestCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        # sessions_view/retros_view/agent_launch all consult dashboard_projects' cross-project
        # registry -- isolate every test in this file from the real ~/.dashboard_config, the same
        # way GovernanceViewTests below isolates GOVERNANCE_AUDIT_LOG_PATH. Without this, a test
        # run on a machine with registered projects would aggregate real session data into
        # assertions that expect a single synthetic fixture tree.
        self.config_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.config_dir)
        config_patch = mock.patch.dict(os.environ, {'DASHBOARD_CONFIG_DIR': str(self.config_dir)})
        config_patch.start()
        self.addCleanup(config_patch.stop)

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path


class RulesViewTests(FixtureTestCase):
    def setUp(self):
        super().setUp()
        self.write('Rules/CoreTags.md', (
            '## apply: always\n\n'
            '# Core Rule Tags\n\n'
            '| Tag | Rule |\n|---|---|\n'
            '| **[SRP]** | One class or method = one reason to change. |\n'
            '| **[DI]** | No ServiceLocator.Instance. |\n'
        ))
        self.write('Rules/Example.md', (
            '## apply: on-demand — loaded by [[MetaRouter]]\n\n'
            'Follow [SRP] everywhere. Also [SRP] again.\n'
        ))

    def test_apply_classification(self):
        html = rules_view.render_html(self.root)
        self.assertIn('CoreTags.md', html)
        self.assertIn('always', html)
        self.assertIn('[[MetaRouter]]', html)

    def test_tag_table_and_usage_count(self):
        tags = rules_view.parse_core_tags(self.root / 'Rules' / 'CoreTags.md')
        self.assertEqual(tags['SRP'], 'One class or method = one reason to change.')
        self.assertIn('DI', tags)
        usage = rules_view.tag_usage(self.root, tags)
        self.assertEqual(usage['SRP']['Example.md'], 2)
        self.assertEqual(usage['DI'], {})

    def test_apply_header_parsing(self):
        self.assertEqual(rules_view.parse_apply_header('## apply: always\n'), ('always', ''))
        classification, loaded_by = rules_view.parse_apply_header('## apply: on-demand — loaded by [[MetaRouter]]\n')
        self.assertEqual(classification, 'on-demand')
        self.assertEqual(loaded_by, '[[MetaRouter]]')


class ProcessesViewTests(FixtureTestCase):
    def setUp(self):
        super().setUp()
        self.write('Rules/MetaRouter.md', (
            '# Router\n\n'
            '```yaml\n'
            'mode_fork:\n'
            '  small_task:\n'
            '    looks_like: "a small tweak"\n'
            '    output:     "code"\n'
            '    load:       [../Processes/SmallTask.md]\n'
            '```\n\n'
            '```yaml\n'
            'routing:\n'
            '  small_bounded_change:           [../Processes/SmallTask.md]\n'
            '  write_or_modify_csharp:         [./CodingStandards.md]\n'
            '```\n\n'
            '```yaml\n'
            'commands:\n'
            '  /start-session:  "start/resume tracking"\n'
            '  /feature <Name>: "enter the CreateFeature process"\n'
            '```\n'
        ))
        self.write('Processes/SmallTask.md', '```yaml\nfits_when:\n  - "one system"\n```\n```yaml\nsteps:\n  1_scope: []\n```\n')

    def test_mode_fork_and_routing_and_commands(self):
        html = processes_view.render_html(self.root)
        self.assertIn('small_task', html)
        self.assertIn('a small tweak', html)
        self.assertIn('small_bounded_change', html)
        self.assertIn('/start-session', html)
        self.assertIn('/feature &lt;Name&gt;', html)

    def test_yaml_block_count_per_process_file(self):
        html = processes_view.render_html(self.root)
        self.assertIn('SmallTask.md', html)
        self.assertIn('<td>2</td>', html)  # SmallTask.md has 2 fenced yaml blocks


class SkillsViewTests(FixtureTestCase):
    def setUp(self):
        super().setUp()
        self.write('Skills/bug-fix/SKILL.md', (
            '---\nname: bug-fix\ndescription: Start the BugFix process.\nargument-hint: "<symptom>"\n---\n# Bug Fix\n'
        ))
        self.write('Skills/orphan-skill/SKILL.md', (
            '---\nname: orphan-skill\ndescription: Exists only as a skill.\n---\n# Orphan\n'
        ))
        self.write('Rules/MetaRouter.md', (
            '```yaml\n'
            'commands:\n'
            '  /bug-fix <symptom>: "enter BugFix"\n'
            '  /ghost-command: "documented nowhere else"\n'
            '```\n'
        ))
        self.write('Documentation/08_Commands.md', (
            '| Command | What it does |\n|---|---|\n'
            '| `/bug-fix <symptom>` | enter BugFix |\n'
        ))

    def test_skills_table_lists_every_skill(self):
        html = skills_view.render_html(self.root)
        self.assertIn('bug-fix', html)
        self.assertIn('orphan-skill', html)

    def test_drift_flags_missing_sources(self):
        html = skills_view.render_html(self.root)
        self.assertIn('orphan-skill', html)
        self.assertIn('missing from MetaRouter commands:', html)
        self.assertIn('ghost-command', html)
        self.assertIn('missing from Skills/', html)


class SessionsViewTests(FixtureTestCase):
    def write_session(self, folder, root=None, **fields):
        base = {'title': folder, 'lane': 'small_task', 'work_type': 'small_feature',
                'started_at': '2026-01-01T00:00:00-08:00', 'inaccuracies': [], 'iterations': [],
                'project_dir': str(root or self.root)}
        base.update(fields)
        import json
        path = (root or self.root) / 'GitIgnoreReports' / 'Sessions' / folder / 'session.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(base))

    def test_session_badges_escape_labels(self):
        self.write_session('first', work_type='<tool>', ended_at='today')
        self.write_session('second', work_type=None)
        html = sessions_view.render_html(self.root)
        for label in ('&lt;tool&gt;', '—', 'Ended', 'In progress'):
            self.assertRegex(html, r'class="dash-pill[^"]*">' + label + '</span>')

    def test_lists_sessions_newest_first(self):
        self.write_session('2026-01-01_0900_small_task_aaa', title='First session')
        self.write_session('2026-02-01_0900_small_task_bbb', title='Second session')
        html = sessions_view.render_html(self.root)
        self.assertIn('First session', html)
        self.assertIn('Second session', html)
        self.assertLess(html.index('Second session'), html.index('First session'))

    def test_no_sessions_root_is_empty_not_an_error(self):
        html = sessions_view.render_html(self.root)
        self.assertIn('No sessions recorded yet.', html)

    def test_no_active_features_without_session_lifecycle_script(self):
        self.write_session('2026-01-01_0900_small_task_aaa')
        html = sessions_view.render_html(self.root)
        self.assertIn('No active features.', html)

    def test_active_feature_gets_a_resume_button(self):
        with mock.patch.object(sessions_view, 'active_features',
                                return_value=[{'feature': 'FooBar', 'status': 'paused',
                                               'phase_label': 'Implementation', 'next': 'write tests'}]):
            html = sessions_view.render_html(self.root)
        self.assertIn('class="dash-pill ask">paused</span>', html)
        self.assertIn('data-feature="FooBar"', html)
        self.assertIn('onclick="resumeFeature(this)"', html)

    def test_shows_a_refresh_paths_button(self):
        html = sessions_view.render_html(self.root)
        self.assertIn('onclick="refreshDashboardPaths(this)"', html)
        self.assertIn('Refresh paths', html)

    def test_aggregates_sessions_from_a_registered_project(self):
        other_root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other_root)
        dashboard_projects.write_roots([str(other_root)])
        self.write_session('2026-01-01_0900_small_task_aaa', title='Local session')
        self.write_session('2026-02-01_0900_small_task_bbb', root=other_root, title='Other project session')
        html = sessions_view.render_html(self.root)
        self.assertIn('Local session', html)
        self.assertIn('Other project session', html)
        self.assertIn(other_root.name, html)

    def test_project_column_shows_project_dir_basename(self):
        self.write_session('2026-01-01_0900_small_task_aaa')
        html = sessions_view.render_html(self.root)
        self.assertIn('<th scope="col">Project</th>', html)
        self.assertIn(self.root.name, html)

    def test_session_rows_have_stable_ids_and_global_inaccuracy_summary(self):
        for i in range(1, 9):
            self.write_session(f'session-{i:02}', title=f'Session {i}',
                               inaccuracies=[{'summary': 'issue'}] if i == 4 else [])
        rendered = sessions_view.render_html(self.root)
        self.assertIn('Recorded inaccuracies across all loaded sessions (8): 1.', rendered)
        self.assertLess(rendered.index('Recorded inaccuracies'), rendered.index('data-table-toolbar'))
        self.assertIn('data-table-toolbar="session-table"', rendered)
        self.assertIn('data-table="session-table"', rendered)
        self.assertIn('data-table-count="session-table"', rendered)
        self.assertIn('data-sort-key="inaccuracies" data-sort-type="number" data-sort-initial="desc"', rendered)
        self.assertIn('data-table-reset', rendered)
        self.assertEqual(rendered.count('data-inaccuracy-filter="with-issues" data-inaccuracies="1"'), 1)
        self.assertEqual(rendered.count('data-inaccuracy-filter="without-issues" data-inaccuracies="0"'), 7)
        ids = re.findall(r'<tr id="(session-[^"]+)"', rendered)
        self.assertEqual(len(set(ids)), 8)
        self.assertEqual(ids, re.findall(r'<tr id="(session-[^"]+)"', sessions_view.render_html(self.root)))

    def test_cr32_dashboard_and_metrics_preserve_the_same_session_status(self):
        import session_lifecycle

        self.write_session('cr32-fixture', session_id='cr32-fixture', title='CR32 fixture',
                           ended_at='2026-01-01T00:30:00-08:00',
                           inaccuracies=[{'at': '2026-01-01T00:15:00-08:00', 'text': 'Missed lookup'}],
                           tokens={'available': True, 'total_tokens': 12},
                           breakdown={'missed': {'lookup': {'tokens': 0, 'count': 1,
                                                           'examples': [], 'round_trips': 0}}})
        folder = self.root / 'GitIgnoreReports' / 'Sessions' / 'cr32-fixture'
        state = json.loads((folder / 'session.json').read_text())
        session_lifecycle.render(folder, state, self.root)
        for ext in ('md', 'html'):
            metrics = (folder / f'metrics.{ext}').read_text()
            self.assertRegex(metrics, r'Ended · 12 tokens · 1\b')
            self.assertIn('lookup · 0 tokens lost', metrics)
            self.assertIn('Router cost is unknown', metrics)
        dashboard = sessions_view.render_html(self.root)
        self.assertIn('<th scope="row">CR32 fixture</th>', dashboard)
        self.assertIn('class="dash-pill ok">Ended</span>', dashboard)
        self.assertIn('Recorded inaccuracies across all loaded sessions (1): 1.', dashboard)


class UsageViewTests(FixtureTestCase):
    NOW = time.time()

    def write_plan(self, root, captured_at, **limits):
        path = root / 'GitIgnoreReports' / 'Sessions' / 'plan_usage.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'captured_at': captured_at, 'rate_limits': limits}))

    def test_no_capture_anywhere_gives_no_plan(self):
        self.assertIsNone(usage_view.freshest_plan(self.root, now=self.NOW))
        self.assertIsNone(usage_view.current_usage(self.root, now=self.NOW)['plan'])

    def test_picks_the_freshest_capture_across_known_roots(self):
        other_root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other_root)
        dashboard_projects.write_roots([str(other_root)])
        self.write_plan(self.root, self.NOW - 600, five_hour={'used_percentage': 10})
        self.write_plan(other_root, self.NOW - 60, five_hour={'used_percentage': 77})
        plan = usage_view.freshest_plan(self.root, now=self.NOW)
        self.assertEqual(77, plan['windows'][0]['used_percentage'])

    def test_missing_capture_on_one_root_is_not_an_error(self):
        other_root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other_root)
        dashboard_projects.write_roots([str(other_root)])
        self.write_plan(self.root, self.NOW - 60, five_hour={'used_percentage': 42})
        plan = usage_view.freshest_plan(self.root, now=self.NOW)
        self.assertEqual(42, plan['windows'][0]['used_percentage'])

    def test_old_capture_is_flagged_stale(self):
        self.write_plan(self.root, self.NOW - usage_view.perf_view.PLAN_STALE_SECONDS - 1,
                         five_hour={'used_percentage': 5})
        plan = usage_view.freshest_plan(self.root, now=self.NOW)
        self.assertTrue(plan['stale'])


class BacklogViewTests(FixtureTestCase):
    def write_item(self, filename, status='Open', body='## Problem\nSomething.\n'):
        self.write(f'Backlog/{filename}', (
            '# ' + filename.split('_', 1)[1].removesuffix('.md').replace('-', ' ').title() + '\n\n'
            '- **Priority:** High\n- **Effort:** Small\n- **Lane:** small_task\n'
            f'- **Status:** {status}\n\n{body}'
        ))

    def test_no_items_is_empty_not_an_error(self):
        html = backlog_view.render_html(self.root)
        self.assertIn('No backlog items found.', html)
        self.assertIn('open-backlog-add', html)  # the add button still offers a first item

    def test_render_detail_shows_implement_and_disregard_for_open_items(self):
        self.write_item('0001_idea.md', status='Open')
        item = backlog_core.read_item(self.root, '0001_idea.md')
        html = backlog_view.render_detail(item)
        self.assertIn('id="implement-backlog"', html)
        self.assertIn('id="disregard-backlog"', html)
        self.assertNotIn('id="remove-backlog"', html)

    def test_render_detail_shows_remove_for_skipped_items(self):
        self.write_item('0001_idea.md', status='Skipped')
        item = backlog_core.read_item(self.root, '0001_idea.md')
        html = backlog_view.render_detail(item)
        self.assertIn('id="remove-backlog"', html)
        self.assertNotIn('id="implement-backlog"', html)
        self.assertNotIn('id="disregard-backlog"', html)

    def test_render_detail_shows_closed_message_for_other_closed_statuses(self):
        self.write_item('0001_idea.md', status='Resolved')
        item = backlog_core.read_item(self.root, '0001_idea.md')
        html = backlog_view.render_detail(item)
        self.assertIn('This item is closed.', html)
        self.assertNotIn('id="implement-backlog"', html)
        self.assertNotIn('id="remove-backlog"', html)

    def test_render_html_includes_effort_and_lane_columns_and_row_data_attributes(self):
        self.write_item('0001_idea.md', status='Open')
        html = backlog_view.render_html(self.root)
        self.assertIn('>Small</td>', html)
        self.assertIn('>small_task</td>', html)
        self.assertIn('data-title="Idea"', html)
        self.assertIn('data-priority="High"', html)
        self.assertIn('data-effort="Small"', html)
        self.assertIn('data-lane="small_task"', html)
        self.assertIn('data-status="open"', html)

    def test_render_html_marks_closed_items_with_data_status_closed(self):
        self.write_item('0001_idea.md', status='Skipped')
        html = backlog_view.render_html(self.root)
        self.assertIn('data-status="closed"', html)

    def test_render_html_includes_filter_toolbar(self):
        self.write_item('0001_idea.md')
        html = backlog_view.render_html(self.root)
        self.assertIn('data-table-toolbar="backlog"', html)
        self.assertIn('data-filter-text="title"', html)
        self.assertIn('data-filter-field="priority"', html)
        self.assertIn('data-filter-field="effort"', html)
        self.assertIn('data-filter-field="lane"', html)
        self.assertIn('data-filter-field="status"', html)
        self.assertIn('data-table-reset="backlog"', html)

    def test_render_html_marks_table_and_sortable_rank_ordered_headers(self):
        self.write_item('0001_idea.md')
        html = backlog_view.render_html(self.root)
        self.assertIn('data-table="backlog"', html)
        self.assertIn('data-sort-key="title"', html)
        self.assertIn('data-sort-key="priority" data-sort-order="High,Medium,Low"', html)
        self.assertIn('data-sort-key="effort" data-sort-order="Small,Medium,Large"', html)
        self.assertIn('data-sort-key="lane"', html)
        self.assertIn('data-sort-key="status"', html)

    def test_render_html_count_header_carries_label_and_total_for_js(self):
        self.write_item('0001_idea.md')
        self.write_item('0002_another.md')
        html = backlog_view.render_html(self.root)
        self.assertIn('data-table-count="backlog" data-count-label="Backlog"', html)
        self.assertIn('Backlog (2)', html)


class ToolsViewTests(FixtureTestCase):
    def setUp(self):
        super().setUp()
        self.write('Tools/command_catalog.py', (
            "ROUTES = [['testcat', 'routedtool', 'python', 'routed-tool/script.py', '[opts]', 'A routed tool']]\n"
            "SUBS = []\n"
        ))
        script = self.write('Tools/routed-tool/script.py', (
            "import argparse\n"
            "parser = argparse.ArgumentParser(description='routed tool')\n"
            "parser.parse_args()\n"
            "print('routed tool help ran')\n"
        ))
        self.write('Tools/by-domain/testdomain/README.md', (
            '# Test domain\n\n'
            '- [routedtool](../routed-tool/README.md): A routed tool, described here too.\n'
            '- [plain-tool](../plain-tool/README.md): A tool with no command_catalog entry.\n'
        ))
        self.write('Tools/plain-tool/plain_tool.py', (
            "import argparse\n"
            "parser = argparse.ArgumentParser(description='plain tool')\n"
            "parser.parse_args()\n"
            "print('plain tool help ran')\n"
        ))

    def test_domain_entries_parsed(self):
        entries = tools_view.domain_entries(self.root)
        names = {e['tool'] for e in entries}
        self.assertEqual(names, {'routedtool', 'plain-tool'})

    def test_render_html_lists_both_tools_once_each(self):
        html = tools_view.render_html(self.root)
        self.assertEqual(html.count('data-tool="routedtool"'), 1)
        self.assertEqual(html.count('data-tool="plain-tool"'), 1)

    def test_tool_help_runs_routed_tool(self):
        output = tools_view.tool_help(self.root, 'routedtool')
        self.assertIn('usage', output.lower())

    def test_tool_help_runs_plain_by_domain_tool(self):
        output = tools_view.tool_help(self.root, 'plain-tool')
        self.assertIn('usage', output.lower())

    def test_unknown_tool_raises(self):
        with self.assertRaises(ValueError):
            tools_view.tool_help(self.root, 'no-such-tool')

    def test_invalid_tool_name_raises(self):
        with self.assertRaises(ValueError):
            tools_view.tool_help(self.root, '../../etc/passwd')


class GovernanceViewTests(FixtureTestCase):
    def setUp(self):
        super().setUp()
        self.audit_log = self.root / 'audit.log'
        self._env_patch = mock.patch.dict(
            os.environ, {'GOVERNANCE_AUDIT_LOG_PATH': str(self.audit_log)})
        self._env_patch.start()
        self.addCleanup(self._env_patch.stop)
        self.write('Tools/governance/policy.json', (
            '{"schema_version": 1, "rules": [\n'
            '  {"id": "D1_test_deny", "decision": "deny", "pattern": "rm -rf /",\n'
            '   "reason": "Deletes everything.",\n'
            '   "examples": {"hit": ["rm -rf /"], "miss": ["rm -rf ./build"]}},\n'
            '  {"id": "A1_test_ask", "decision": "ask", "pattern": "git reset --hard",\n'
            '   "reason": "Discards uncommitted work.",\n'
            '   "examples": {"hit": ["git reset --hard"], "miss": ["git reset"]}}\n'
            ']}\n'
        ))

    def test_render_html_lists_rules_grouped_by_decision(self):
        html = governance_view.render_html(self.root)
        self.assertIn('D1_test_deny', html)
        self.assertIn('A1_test_ask', html)
        self.assertIn('Deny (1)', html)
        self.assertIn('Ask (1)', html)

    def test_render_html_reports_all_examples_passing(self):
        html = governance_view.render_html(self.root)
        self.assertIn('all examples pass', html)

    def test_render_html_flags_a_misbehaving_example(self):
        self.write('Tools/governance/policy.json', (
            '{"schema_version": 1, "rules": [\n'
            '  {"id": "D1_broken", "decision": "deny", "pattern": "rm -rf /",\n'
            '   "reason": "Deletes everything.",\n'
            '   "examples": {"hit": ["this does not match the pattern"], "miss": ["rm -rf ./build"]}}\n'
            ']}\n'
        ))
        html = governance_view.render_html(self.root)
        self.assertIn('misbehaving', html)

    def test_render_html_without_policy_file_is_not_an_error(self):
        empty_root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, empty_root)
        html = governance_view.render_html(empty_root)
        self.assertIn('No Tools/governance/policy.json found.', html)

    def test_render_html_surfaces_audit_history_for_a_rule(self):
        import audit  # the real Tools/governance/audit.py, already on sys.path via governance_view
        audit.write_audit({'tool_input': {'command': 'rm -rf /'}}, decision='deny',
                           rule_id='D1_test_deny', outcome='denied', path=self.audit_log)
        html = governance_view.render_html(self.root)
        self.assertIn('denied', html)


class GraphViewTests(FixtureTestCase):
    def setUp(self):
        super().setUp()
        self.write('Rules/MetaRouter.md', (
            '# Router\n\n'
            '```yaml\n'
            'mode_fork:\n'
            '  small_task:\n'
            '    looks_like: "a small tweak"\n'
            '    output:     "code"\n'
            '    load:       [../Processes/SmallTask.md]\n'
            '  bug_fix:\n'
            '    looks_like: "X is broken"\n'
            '    output:     "a fix"\n'
            '    load:       [../Processes/BugFix.md]\n'
            '```\n\n'
            '```yaml\n'
            'routing:\n'
            '  small_bounded_change:           [../Processes/SmallTask.md]\n'
            '  write_or_modify_csharp:         [./CodingStandards.md]\n'
            '```\n'
        ))
        self.write('Rules/StopAndVerify.md', '## apply: always\n\n# Stop and verify\n')
        self.write('Rules/CoreTags.md', '## apply: always\n\n# Tags\n')
        self.write('Rules/GovernancePolicy.md', '## apply: always\n\n# Governance\n')
        self.write('Tools/governance/policy.json', (
            '{"schema_version": 1, "rules": [\n'
            '  {"id": "D1_test_deny", "decision": "deny", "pattern": "rm -rf /",\n'
            '   "reason": "Deletes everything.",\n'
            '   "examples": {"hit": ["rm -rf /"], "miss": ["rm -rf ./build"]}},\n'
            '  {"id": "A1_test_ask", "decision": "ask", "pattern": "git reset --hard",\n'
            '   "reason": "Discards uncommitted work.",\n'
            '   "examples": {"hit": ["git reset --hard"], "miss": ["git reset"]}}\n'
            ']}\n'
        ))

    def test_mode_and_routing_nodes_dedupe_shared_files(self):
        graph = graph_view.build_graph(self.root)
        node_ids = {n['id'] for n in graph['nodes']}
        self.assertIn('mode:small_task', node_ids)
        self.assertIn('mode:bug_fix', node_ids)
        self.assertIn('route:write_or_modify_csharp', node_ids)
        # SmallTask.md is loaded by both mode_fork's small_task and routing's small_bounded_change.
        self.assertEqual(sum(1 for n in graph['nodes'] if n['id'] == 'file:SmallTask.md'), 1)
        edges_to_small_task = [e for e in graph['edges'] if e['to'] == 'file:SmallTask.md']
        self.assertEqual(len(edges_to_small_task), 2)

    def test_core_files_always_load_from_classify(self):
        graph = graph_view.build_graph(self.root)
        core_edges = [e for e in graph['edges']
                      if e['to'] == 'file:StopAndVerify.md' and e['label'] == 'always loads']
        self.assertEqual(len(core_edges), 1)

    def test_governance_rules_connect_to_policy_hub_and_bash_node(self):
        graph = graph_view.build_graph(self.root)
        node_ids = {n['id']: n for n in graph['nodes']}
        self.assertIn('gov:rule:D1_test_deny', node_ids)
        self.assertEqual(node_ids['gov:rule:D1_test_deny']['kind'], 'gov-deny')
        self.assertIn('gov:rule:A1_test_ask', node_ids)
        self.assertEqual(node_ids['gov:rule:A1_test_ask']['kind'], 'gov-ask')
        bash_edges = [e for e in graph['edges'] if e['from'] == 'mode:small_task' and e['to'] == 'bash:any']
        self.assertEqual(len(bash_edges), 1)
        hook_edges = [e for e in graph['edges'] if e['from'] == 'bash:any' and e['to'] == 'gov:hook']
        self.assertEqual(len(hook_edges), 1)

    def test_render_html_embeds_parseable_json_island(self):
        import json
        html_out = graph_view.render_html(self.root)
        marker = '<script type="application/json" id="rg-graph-data">'
        start = html_out.index(marker) + len(marker)
        end = html_out.index('</script>', start)
        data = json.loads(html_out[start:end])
        self.assertTrue(data['nodes'])
        self.assertTrue(data['edges'])

    def test_render_html_without_either_source_reports_none_found(self):
        empty_root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, empty_root)
        html_out = graph_view.render_html(empty_root)
        self.assertIn('No Rules/MetaRouter.md', html_out)

    def test_head_extra_pins_react_and_xyflow_to_the_same_version_everywhere(self):
        # React Flow must share exactly one React copy with the plain react/react-dom entries
        # (two copies break hooks) -- catches an edit that bumps one constant but not the others.
        extra = graph_view.head_extra()
        self.assertIn('react@' + graph_view._REACT_VERSION, extra)
        self.assertIn('react-dom@' + graph_view._REACT_VERSION, extra)
        self.assertIn('@xyflow/react@' + graph_view._XYFLOW_VERSION, extra)
        self.assertIn('@dagrejs/dagre@' + graph_view._DAGRE_VERSION, extra)
        self.assertIn('?external=react,react-dom', extra)
        self.assertIn('type="importmap"', extra)
        self.assertIn('/static/graph_react.js', extra)


if __name__ == '__main__':
    unittest.main()
