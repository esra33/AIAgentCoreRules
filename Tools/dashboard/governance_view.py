"""Tab 6: Governance.

Renders Tools/governance/policy.json's deny/ask rules, replays their hit/miss examples through
the live policy engine (policy_engine.replay_examples), and shows each rule's matching audit-log
history (audit.read_recent) -- the "sample to step through" from Backlog 0001. Fully
server-rendered like every other tab here: examples and audit history are cheap to compute per
request (a handful of rules, a small JSON log), so there's no reason for tools_view.py's
lazy-fetch-on-click pattern -- a native <details> element gives the click-to-expand UX for free.
"""
import html
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'governance'))
import audit  # noqa: E402
import policy_engine  # noqa: E402


def _examples_html(results_for_rule):
    rows = []
    for result in results_for_rule:
        status_pill = 'dash-pill' if result['passed'] else 'dash-pill drift'
        status_text = 'OK' if result['passed'] else 'FAIL (matched %s)' % (result['matched_rule_id'] or 'nothing')
        rows.append(
            '<tr><td>' + result['kind'] + '</td><td><code>' + html.escape(result['command'])
            + '</code></td><td><span class="' + status_pill + '">' + status_text + '</span></td></tr>'
        )
    return (
        '<table class="dash-table"><tr><th>Kind</th><th>Example</th><th>Result</th></tr>'
        + ''.join(rows) + '</table>'
    )


def _audit_history_html(history):
    if not history:
        return '<p>No audit-log activity yet for this rule.</p>'
    rows = []
    for entry in sorted(history, key=lambda e: e.get('time', 0), reverse=True)[:10]:
        timestamp = entry.get('time')
        event_time = (datetime.fromtimestamp(timestamp, timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
                      if isinstance(timestamp, int) else '')
        rows.append(
            '<tr><td>' + html.escape(str(entry.get('outcome', ''))) + '</td><td>'
            + event_time + '</td></tr>'
        )
    return (
        '<table class="dash-table"><tr><th>Outcome</th><th>Time (UTC)</th></tr>'
        + ''.join(rows) + '</table>'
    )


def _rule_section(rule, results, audit_entries):
    results_for_rule = [r for r in results if r['rule_id'] == rule['id']]
    history = [e for e in audit_entries if e.get('rule_id') == rule['id']]
    return (
        '<details><summary><strong>[' + html.escape(rule['id']) + ']</strong> '
        + '<span class="dash-pill ' + rule['decision'] + '">' + rule['decision'].upper() + '</span> '
        + html.escape(rule['reason']) + '</summary>'
        + '<div class="dash-section">' + _examples_html(results_for_rule) + '</div>'
        + '<div class="dash-section"><h3>Audit-log activity</h3>' + _audit_history_html(history) + '</div>'
        + '</details>'
    )


def render_html(repo_root):
    policy_path = repo_root / 'Tools' / 'governance' / 'policy.json'
    if not policy_path.is_file():
        return '<div class="dash-section"><p>No Tools/governance/policy.json found.</p></div>'

    try:
        rules = policy_engine.load_policy(policy_path)
    except policy_engine.PolicyError as error:
        return ('<div class="dash-section"><p>policy.json failed to load: '
                + html.escape(str(error)) + '</p></div>')

    results = policy_engine.replay_examples(rules)
    audit_entries = audit.read_recent()

    deny_sections, ask_sections = [], []
    for rule, _regex in rules:
        section = _rule_section(rule, results, audit_entries)
        (deny_sections if rule['decision'] == 'deny' else ask_sections).append(section)

    failed = sum(1 for r in results if not r['passed'])
    status_pill = ('<span class="dash-pill drift">%d misbehaving</span>' % failed if failed
                   else '<span class="dash-pill">all examples pass</span>')
    summary = (
        '<p>' + str(len(rules)) + ' rules &middot; ' + str(len(results))
        + ' hit/miss examples replayed &middot; ' + status_pill + '</p>'
    )

    return (
        '<div class="dash-section"><h2>Governance policy</h2>' + summary + '</div>'
        + '<div class="dash-section"><h2>Deny (' + str(len(deny_sections)) + ')</h2>'
        + (''.join(deny_sections) or '<p>None.</p>') + '</div>'
        + '<div class="dash-section"><h2>Ask (' + str(len(ask_sections)) + ')</h2>'
        + (''.join(ask_sections) or '<p>None.</p>') + '</div>'
    )
