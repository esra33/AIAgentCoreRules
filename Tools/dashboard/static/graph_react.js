// Tab 7 (graph_view.py): mounts the Routing + Governance graph as a React Flow graph instead of
// review_ui.js's old hand-rolled SVG layout. Loaded via the import map graph_view.py's
// head_extra() emits -- React, ReactDOM and @xyflow/react are fetched straight from a pinned
// CDN at page load (no bundler, no node_modules, no build step anywhere in this repo), the same
// zero-build convention the rest of the dashboard uses, just via `type="module"` + an import map
// instead of a UMD <script src> global.
//
// The data contract is unchanged from the old vanilla version: a <script type="application/json"
// id="rg-graph-data"> island (graph_view.py's build_graph(), {nodes, edges}) that survives
// renderMarkdown()'s innerHTML assignment. Layout, interactivity (click-to-highlight, search) all
// live here now instead of in review_ui.js.
import React from 'react';
import { createRoot } from 'react-dom/client';
import {
  ReactFlow, ReactFlowProvider, Background, Controls, MarkerType, Position,
} from '@xyflow/react';
import dagre from '@dagrejs/dagre';

const h = React.createElement;

// Same label-width heuristic the old SVG version used (review_ui.js's rgNodeSize) -- dagre needs
// an estimated box size *before* layout, and the rendered node is styled to that same width so
// what dagre laid out visually matches what's drawn.
function nodeSize(label) {
  const width = Math.max(90, Math.min(220, label.length * 7 + 28));
  return { width, height: 34 };
}

// Dagre's rank axis (x, since rankdir is LR) gives every node in the same rank an identical
// depth. A hub like "Classify the mode" fans out to dozens of same-rank nodes, so all of those
// edges leave the hub at the same x and bundle into one dense parallel stack right where they
// diverge. Nudging every other same-rank node forward along the rank axis spreads that bundle
// out instead of fixing it only vertically (nodesep already does that part).
const RANK_STAGGER = 28;

function stagger(centers) {
  const ranks = new Map();
  centers.forEach((c) => {
    const key = Math.round(c.x);
    if (!ranks.has(key)) {
      ranks.set(key, []);
    }
    ranks.get(key).push(c);
  });
  ranks.forEach((members) => {
    if (members.length < 2) {
      return;
    }
    members.sort((a, b) => a.y - b.y).forEach((c, i) => {
      if (i % 2 === 1) {
        c.x += RANK_STAGGER;
      }
    });
  });
}

function layout(nodes, edges) {
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: 'LR', nodesep: 40, ranksep: 110 });
  g.setDefaultEdgeLabel(() => ({}));
  nodes.forEach((n) => g.setNode(n.id, nodeSize(n.label)));
  edges.forEach((e) => {
    if (g.hasNode(e.from) && g.hasNode(e.to)) {
      g.setEdge(e.from, e.to);
    }
  });
  dagre.layout(g);
  const centers = nodes.map((n) => {
    const p = g.node(n.id);
    return { id: n.id, x: p.x, y: p.y, ...nodeSize(n.label) };
  });
  stagger(centers);
  return new Map(centers.map((c) => (
    [c.id, { x: c.x - c.width / 2, y: c.y - c.height / 2, width: c.width, height: c.height }]
  )));
}

// Breadth-first expansion from the selected node, in both edge directions (sources upstream,
// outcomes downstream), up to `depth` hops -- depth 1 is a plain direct-neighbor lookup.
function neighborsOf(edges, id, depth) {
  const visited = new Set([id]);
  let frontier = visited;
  for (let hop = 0; hop < depth && frontier.size; hop += 1) {
    const next = new Set();
    frontier.forEach((nodeId) => {
      edges.forEach((e) => {
        if (e.from === nodeId && !visited.has(e.to)) {
          next.add(e.to);
        }
        if (e.to === nodeId && !visited.has(e.from)) {
          next.add(e.from);
        }
      });
    });
    next.forEach((n) => visited.add(n));
    frontier = next;
  }
  return visited;
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (ch) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]
  ));
}

function GraphApp({ graph, detailEl, searchEl, edgeStepEl, depthEl, rootEl, onNodeSelected }) {
  const byId = React.useMemo(() => new Map(graph.nodes.map((n) => [n.id, n])), [graph]);
  const positions = React.useMemo(() => layout(graph.nodes, graph.edges), [graph]);
  const [selected, setSelected] = React.useState(null);
  const [query, setQuery] = React.useState('');
  const [edgeStep, setEdgeStep] = React.useState(Boolean(edgeStepEl && edgeStepEl.checked));
  const [depth, setDepth] = React.useState(depthEl ? Math.max(1, Number(depthEl.value) || 1) : 1);
  // Dagre only supplies the *initial* layout -- dragging a node is tracked here as a per-id
  // override on top of it, since `nodes` below is otherwise fully recomputed (dimming, selection
  // highlight) from `graph` on every render and would snap a dragged node straight back.
  const [dragOverrides, setDragOverrides] = React.useState({});
  const rfInstanceRef = React.useRef(null);
  const onInit = React.useCallback((instance) => { rfInstanceRef.current = instance; }, []);

  React.useEffect(() => { setDragOverrides({}); }, [graph]);

  // React Flow treats a `nodes` prop as controlled: without this, drag previews are discarded on
  // the next render because nothing ever feeds the dropped position back in, which is why nodes
  // could be dragged visually but not actually moved.
  const onNodesChange = React.useCallback((changes) => {
    const moved = changes.filter((c) => c.type === 'position' && c.position);
    if (!moved.length) {
      return;
    }
    setDragOverrides((prev) => {
      const next = { ...prev };
      moved.forEach((c) => { next[c.id] = c.position; });
      return next;
    });
  }, []);

  const showDetail = React.useCallback((node) => {
    if (!detailEl) {
      return;
    }
    const outgoing = graph.edges.filter((e) => e.from === node.id);
    const incoming = graph.edges.filter((e) => e.to === node.id);
    const li = (e, other) => {
      const otherNode = byId.get(other);
      return '<li>' + (e.label ? '<em>' + escapeHtml(e.label) + '</em> ' : '')
        + escapeHtml(otherNode ? otherNode.label : other) + '</li>';
    };
    detailEl.innerHTML = (
      '<h3>' + escapeHtml(node.label) + '</h3>'
      + '<p class="rg-detail-kind">' + escapeHtml(node.kind) + '</p>'
      + (node.detail ? '<p>' + escapeHtml(node.detail) + '</p>' : '')
      + (outgoing.length ? '<p>&rarr;</p><ul>' + outgoing.map((e) => li(e, e.to)).join('') + '</ul>' : '')
      + (incoming.length ? '<p>&larr;</p><ul>' + incoming.map((e) => li(e, e.from)).join('') + '</ul>' : '')
    );
  }, [graph, byId, detailEl]);

  React.useEffect(() => {
    if (!searchEl) {
      return undefined;
    }
    const onInput = () => {
      setSelected(null);
      setQuery(searchEl.value.trim().toLowerCase());
    };
    searchEl.addEventListener('input', onInput);
    return () => searchEl.removeEventListener('input', onInput);
  }, [searchEl]);

  React.useEffect(() => {
    if (!edgeStepEl) {
      return undefined;
    }
    const onChange = () => setEdgeStep(edgeStepEl.checked);
    edgeStepEl.addEventListener('change', onChange);
    return () => edgeStepEl.removeEventListener('change', onChange);
  }, [edgeStepEl]);

  React.useEffect(() => {
    if (!depthEl) {
      return undefined;
    }
    const onInput = () => setDepth(Math.max(1, Number(depthEl.value) || 1));
    depthEl.addEventListener('input', onInput);
    return () => depthEl.removeEventListener('input', onInput);
  }, [depthEl]);

  // review_server.py's renderAll() mounts every 'md'-kind tab eagerly at page load, including
  // this one while its panel is still the inactive (display:none, zero-size) tab -- fitView's
  // one-shot calculation at mount sees that zero size and never gets told to redo it when the
  // tab is later clicked, since activate() only dispatches a refit event for 'mmd' (diagram)
  // tabs. A ResizeObserver on the mount container catches both that hidden->visible transition
  // and the tools panel opening/closing (which also resizes this container).
  React.useEffect(() => {
    if (!rootEl || typeof ResizeObserver === 'undefined') {
      return undefined;
    }
    const observer = new ResizeObserver(() => {
      rfInstanceRef.current?.fitView();
    });
    observer.observe(rootEl);
    return () => observer.disconnect();
  }, [rootEl]);

  const connected = React.useMemo(() => {
    if (selected) {
      return neighborsOf(graph.edges, selected, depth);
    }
    if (query) {
      return new Set(graph.nodes.filter((n) => n.label.toLowerCase().includes(query)).map((n) => n.id));
    }
    return null;
  }, [graph, selected, query, depth]);

  const nodes = React.useMemo(() => graph.nodes.map((n) => {
    const pos = positions.get(n.id) || { x: 0, y: 0, width: 140, height: 34 };
    const dragged = dragOverrides[n.id];
    const dim = connected ? !connected.has(n.id) : false;
    const classNames = ['rg-node', 'kind-' + n.kind];
    if (dim) classNames.push('rg-dim');
    if (selected === n.id) classNames.push('rg-selected');
    return {
      id: n.id,
      position: dragged || { x: pos.x, y: pos.y },
      data: { label: n.label },
      className: classNames.join(' '),
      style: { width: pos.width },
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
    };
  }), [graph, positions, dragOverrides, connected, selected]);

  const edges = React.useMemo(() => graph.edges.map((e) => {
    const on = connected && connected.has(e.from) && connected.has(e.to);
    const classNames = ['rg-edge'];
    if (connected && !on) classNames.push('rg-dim');
    if (on) classNames.push('rg-hl');
    return {
      id: e.from + '->' + e.to,
      source: e.from,
      target: e.to,
      label: e.label || undefined,
      type: edgeStep ? 'step' : undefined,
      className: classNames.join(' '),
      markerEnd: { type: MarkerType.ArrowClosed },
    };
  }), [graph, connected, edgeStep]);

  const onNodeClick = React.useCallback((_event, node) => {
    if (selected === node.id) {
      setSelected(null);
      if (detailEl) {
        detailEl.innerHTML = '<p>Click a node for details.</p>';
      }
      return;
    }
    setSelected(node.id);
    setQuery('');
    if (searchEl) {
      searchEl.value = '';
    }
    showDetail(byId.get(node.id));
    if (onNodeSelected) {
      onNodeSelected();
    }
  }, [selected, byId, showDetail, detailEl, searchEl, onNodeSelected]);

  return h(ReactFlowProvider, null, h(ReactFlow, {
    nodes,
    edges,
    onNodeClick,
    onNodesChange,
    onInit,
    fitView: true,
    minZoom: 0.1,
    maxZoom: 2,
    proOptions: { hideAttribution: true },
  }, h(Background, null), h(Controls, null)));
}

// Tools and Details share one column (#rg-panel) so the graph only ever loses space to a single
// box: each section toggles independently off its own toolbar button, and the shared panel
// auto-hides once both sections are closed, same as Tools/mermaid-graph's right panel.
function wirePanel(container) {
  const panel = container.querySelector('#rg-panel');
  const groups = [
    { toggle: container.querySelector('#rg-tools-toggle'), section: container.querySelector('#rg-tools') },
    { toggle: container.querySelector('#rg-detail-toggle'), section: container.querySelector('#rg-detail') },
  ];
  const syncPanel = () => {
    if (panel) {
      panel.hidden = groups.every((g) => !g.section || g.section.hidden);
    }
  };
  groups.forEach(({ toggle, section }) => {
    if (!toggle || !section) {
      return;
    }
    toggle.onclick = () => {
      section.hidden = !section.hidden;
      toggle.setAttribute('aria-expanded', String(!section.hidden));
      syncPanel();
    };
  });
  syncPanel();
  const detailGroup = groups[1];
  return {
    // Clicking a node should surface its details even if the panel is collapsed, without
    // forcing it open on every click once the engineer has closed it back.
    revealDetail() {
      if (!detailGroup.section || !detailGroup.section.hidden) {
        return;
      }
      detailGroup.section.hidden = false;
      if (detailGroup.toggle) {
        detailGroup.toggle.setAttribute('aria-expanded', 'true');
      }
      syncPanel();
    },
  };
}

function mountGraph(container) {
  const dataEl = container.querySelector('#rg-graph-data');
  const root = container.querySelector('#rg-graph-root');
  const detail = container.querySelector('#rg-detail');
  const search = container.querySelector('.rg-search');
  const edgeStep = container.querySelector('#rg-edge-step');
  const depth = container.querySelector('#rg-depth');
  if (!dataEl || !root) {
    return;
  }
  let graph;
  try {
    graph = JSON.parse(dataEl.textContent);
  } catch (err) {
    root.textContent = 'Failed to parse graph data: ' + err.message;
    return;
  }
  // The toolbar buttons and panel are plain DOM, recreated fresh with the rest of the tab's
  // subtree on every render (see note below) -- no React state needed just to show/hide them.
  const { revealDetail } = wirePanel(container);
  // `root` is a fresh DOM node every time this runs (it only runs after the tab's whole subtree
  // was just replaced via innerHTML, same as the old vanilla version's draw() calls) -- no
  // previous root to reuse or unmount.
  createRoot(root).render(h(GraphApp, {
    graph, detailEl: detail, searchEl: search, edgeStepEl: edgeStep, depthEl: depth, rootEl: root, onNodeSelected: revealDetail,
  }));
}

// Same timing fix as the old review_ui.js (f6c70a7): this file loads as type="module", which the
// browser defers until after the page's own inline <script> has already run renderAll() once,
// synchronously, for every tab -- including this one, before this module's listener even exists
// to hear "docreview:rendered". Catch up once on load; the listener covers every redraw after.
if (document.getElementById('rg-graph-data')) {
  mountGraph(document);
}
document.addEventListener('docreview:rendered', (event) => {
  const container = document.getElementById(event.detail.tabId);
  if (container && container.querySelector('#rg-graph-data')) {
    mountGraph(container);
  }
});
