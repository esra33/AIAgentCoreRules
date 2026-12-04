"""Tab 7: Routing + Governance graph.

Routing (MetaRouter.md's mode_fork/routing blocks, parsed via processes_view) and Governance
(Tools/governance/policy.json's deny/ask rules, parsed via policy_engine) are two independent
axes over the same request: routing decides which rule/process files get loaded based on what
the task looks like, while governance intercepts every Bash tool call regardless of which mode
or routing path produced it. This tab renders both as one node/edge graph so that relationship
-- convergence at a single "any Bash call" choke point -- is visible, not just each system's own
flat table (already covered by processes_view.py and governance_view.py).

Server side, this module only builds the node/edge list and embeds it as a JSON data island
(a <script type="application/json"> tag survives the innerHTML assignment renderMarkdown() uses,
unlike a <script> tag with actual JS, which the browser never executes when inserted that way).
The layout (layering, positioning) and all interactivity (click-to-highlight, search, zoom) live
in static/review_ui.js, listening for the "docreview:rendered" event dashboard_server.py's shared
page shell already dispatches after every tab (re)render.
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import processes_view  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'governance'))
import policy_engine  # noqa: E402

CORE_FILES = (
    ('Rules/MetaRouter.md', 'MetaRouter.md'),
    ('Rules/StopAndVerify.md', 'StopAndVerify.md'),
    ('Rules/CoreTags.md', 'CoreTags.md'),
    ('Rules/GovernancePolicy.md', 'GovernancePolicy.md'),
)

LOAD_PATH_RE = re.compile(r'\.\./Processes/|/Processes/')


def _file_kind(raw_path):
    if LOAD_PATH_RE.search(raw_path):
        return 'process-file'
    return 'rule-file'


def _file_node_id(raw_path):
    return 'file:' + raw_path.rsplit('/', 1)[-1]


def _add_node(nodes, node_id, label, kind, detail=''):
    if node_id not in nodes:
        nodes[node_id] = {'id': node_id, 'label': label, 'kind': kind, 'detail': detail}
    return node_id


def _routing_graph(repo_root, nodes, edges):
    meta_router = repo_root / 'Rules' / 'MetaRouter.md'
    if not meta_router.is_file():
        return
    blocks = processes_view.yaml_blocks(meta_router.read_text())
    mode_fork = processes_view.parse_mode_fork(processes_view.find_block(blocks, 'mode_fork') or '')
    routing = processes_view.parse_routing(processes_view.find_block(blocks, 'routing') or '')

    entry_id = _add_node(nodes, 'entry:task', 'Task / request', 'entry', 'A new engineer request, in whatever mode.')
    classify_id = _add_node(nodes, 'router:classify', 'Classify the mode', 'router',
                             "MetaRouter.md's mode_fork block -- decided before any file loads.")
    bash_id = _add_node(nodes, 'bash:any', 'Any Bash tool call', 'bash',
                         'Regardless of which mode or routing path is active.')
    edges.append({'from': entry_id, 'to': classify_id, 'label': ''})

    for mode, fields in mode_fork.items():
        mode_id = _add_node(nodes, 'mode:' + mode, mode, 'mode',
                             (fields.get('looks_like', '') + ' -> ' + fields.get('output', '')).strip(' ->'))
        edges.append({'from': classify_id, 'to': mode_id, 'label': ''})
        edges.append({'from': mode_id, 'to': bash_id, 'label': 'may run Bash'})
        for raw_path in [p.strip() for p in fields.get('load', '').strip('[]').split(',') if p.strip()]:
            file_id = _add_node(nodes, _file_node_id(raw_path), raw_path.rsplit('/', 1)[-1],
                                 _file_kind(raw_path), raw_path)
            edges.append({'from': mode_id, 'to': file_id, 'label': 'loads'})

    for trigger, paths in routing.items():
        route_id = _add_node(nodes, 'route:' + trigger, trigger, 'routing',
                              'MetaRouter.md routing table entry, triggered independently of mode_fork.')
        edges.append({'from': classify_id, 'to': route_id, 'label': 'also routes on'})
        for raw_path in paths:
            file_id = _add_node(nodes, _file_node_id(raw_path), raw_path.rsplit('/', 1)[-1],
                                 _file_kind(raw_path), raw_path)
            edges.append({'from': route_id, 'to': file_id, 'label': 'loads'})

    for rel_path, label in CORE_FILES:
        if (repo_root / rel_path).is_file():
            core_id = _add_node(nodes, 'file:' + label, label, 'core-file',
                                 'Loaded unconditionally, every mode, every session.')
            edges.append({'from': 'router:classify', 'to': core_id, 'label': 'always loads'})


def _governance_graph(repo_root, nodes, edges):
    policy_path = repo_root / 'Tools' / 'governance' / 'policy.json'
    if not policy_path.is_file():
        return
    try:
        rules = policy_engine.load_policy(policy_path)
    except policy_engine.PolicyError:
        return

    bash_id = _add_node(nodes, 'bash:any', 'Any Bash tool call', 'bash',
                         'Regardless of which mode or routing path is active.')
    hook_id = _add_node(nodes, 'gov:hook', 'policy_hook.py', 'governance',
                         'PreToolUse(Bash) hook, registered in settings.core.json. Fails closed: a '
                         'crash or malformed policy.json blocks the call rather than passing it through.')
    policy_id = _add_node(nodes, 'gov:policy', 'policy.json', 'governance',
                           str(len(rules)) + ' deny/ask rules -- the single source of truth; see Governance tab.')
    audit_id = _add_node(nodes, 'gov:audit', 'audit.py (audit log)', 'governance',
                          'Every evaluation (pass, deny, ask, hook-crash) is logged, redacted.')
    dash_tab_id = _add_node(nodes, 'gov:dash-tab', 'Dashboard: Governance tab', 'tool',
                             'governance_view.py replays the same policy.json live, example by example.')
    core_doc_id = _add_node(nodes, 'file:GovernancePolicy.md', 'GovernancePolicy.md', 'core-file',
                             'Documents the [GOV] semantics; policy.json stays the only rule data.')

    edges.append({'from': bash_id, 'to': hook_id, 'label': 'intercepted by'})
    edges.append({'from': hook_id, 'to': policy_id, 'label': 'evaluates against'})
    edges.append({'from': hook_id, 'to': audit_id, 'label': 'writes'})
    edges.append({'from': policy_id, 'to': dash_tab_id, 'label': 'rendered live by'})
    edges.append({'from': core_doc_id, 'to': hook_id, 'label': 'documents semantics of'})

    for rule, _regex in rules:
        kind = 'gov-deny' if rule['decision'] == 'deny' else 'gov-ask'
        rule_id = _add_node(nodes, 'gov:rule:' + rule['id'], rule['id'], kind, rule['reason'])
        edges.append({'from': policy_id, 'to': rule_id, 'label': rule['decision']})


def build_graph(repo_root):
    nodes, edges = {}, []
    _routing_graph(repo_root, nodes, edges)
    _governance_graph(repo_root, nodes, edges)
    # Drop edges to/from a node that was never added (e.g. a core file missing from this tree).
    edges = [e for e in edges if e['from'] in nodes and e['to'] in nodes]
    return {'nodes': list(nodes.values()), 'edges': edges}


def _script_json(data):
    # A literal '<' inside the data island (e.g. a mode's looks_like text containing
    # "/feature <Name>") is harmless to an HTML5 <script> element's raw-text parsing, but is
    # replaced anyway so no value can ever construct a literal "</script" close sequence.
    lt_escape = '\\u' + format(ord('<'), '04x')
    return json.dumps(data).replace('<', lt_escape)


LEGEND = (
    ('entry', 'Request'), ('router', 'Mode router'), ('mode', 'Mode'), ('routing', 'Routing trigger'),
    ('process-file', 'Process file'), ('rule-file', 'Rule file'), ('core-file', 'Always-loaded core file'),
    ('bash', 'Bash tool call'), ('governance', 'Governance infra'), ('gov-deny', 'Deny rule'),
    ('gov-ask', 'Ask rule'), ('tool', 'Dashboard tool'),
)

# Pinned versions -- React Flow must share exactly one React copy with the plain `react`/
# `react-dom` imports (two copies break hooks). esm.sh's documented fix is `?external=` on any
# package that itself depends on react/react-dom, so it defers to the import map's own react/
# react-dom entries instead of bundling a second copy. Keep these three versions (and dagre's,
# which has no react dependency so needs no `external`) in lockstep if ever bumped.
_REACT_VERSION = '19.3.1'
_XYFLOW_VERSION = '12.12.1'
_DAGRE_VERSION = '3.1.3'
_ESM = 'https://esm.sh/'


def head_extra():
    """Import map + stylesheet for Tab 7's React Flow mount (static/graph_react.js).

    CDN-ESM, no bundler: the browser fetches these pinned module URLs directly at page load,
    the same way review_server.py already loads marked/mermaid/svg-pan-zoom via plain <script
    src> tags -- just via an import map + <script type="module"> instead of a UMD global.
    No npm, no package.json, no Node dependency anywhere in this repo or its installer.
    """
    import_map = {
        'imports': {
            'react': _ESM + 'react@' + _REACT_VERSION,
            'react/jsx-runtime': _ESM + 'react@' + _REACT_VERSION + '/jsx-runtime',
            'react-dom': _ESM + 'react-dom@' + _REACT_VERSION,
            'react-dom/client': _ESM + 'react-dom@' + _REACT_VERSION + '/client',
            '@xyflow/react': _ESM + '@xyflow/react@' + _XYFLOW_VERSION + '?external=react,react-dom',
            '@dagrejs/dagre': _ESM + '@dagrejs/dagre@' + _DAGRE_VERSION,
        },
    }
    xyflow_css = (
        'https://cdn.jsdelivr.net/npm/@xyflow/react@' + _XYFLOW_VERSION + '/dist/style.css'
    )
    return (
        '<script type="importmap">' + _script_json(import_map) + '</script>'
        + '<link rel="stylesheet" href="' + xyflow_css + '">'
        + '<script type="module" src="/static/graph_react.js"></script>'
    )


def render_html(repo_root):
    graph = build_graph(repo_root)
    if not graph['nodes']:
        return ('<div class="dash-section"><p>No Rules/MetaRouter.md or '
                'Tools/governance/policy.json found.</p></div>')

    legend_items = ''.join(
        '<span class="rg-legend-item"><span class="rg-swatch kind-' + kind + '"></span>' + html.escape(title)
        + '</span>'
        for kind, title in LEGEND
    )
    summary = (
        '<p>' + str(len(graph['nodes'])) + ' nodes &middot; ' + str(len(graph['edges']))
        + ' edges &middot; routing decides what loads, governance decides what runs -- they only '
        + 'meet at a single choke point: any Bash call, whichever mode produced it.</p>'
    )

    return (
        '<div class="dash-section"><h2>Routing + Governance graph</h2>' + summary
        + '<div class="rg-legend">' + legend_items + '</div>'
        + '<div class="rg-toolbar">'
        + '<input type="text" class="rg-search" placeholder="Filter nodes by name...">'
        + '<button type="button" class="rg-tools-toggle" id="rg-tools-toggle" '
        + 'aria-controls="rg-tools" aria-expanded="false">Tools</button>'
        + '</div>'
        + '<div class="rg-graph-wrap">'
        + '<div id="rg-graph-root" class="rg-graph-root"></div>'
        + '<div class="rg-detail" id="rg-detail"><p>Click a node for details.</p></div>'
        + '<aside class="rg-tools" id="rg-tools" hidden>'
        + '<h3>Tools</h3>'
        + '<label class="rg-tool"><input type="checkbox" id="rg-edge-straight"> Straight connection lines</label>'
        + '</aside>'
        + '</div>'
        + '<script type="application/json" id="rg-graph-data">' + _script_json(graph) + '</script>'
        + '</div>'
    )
