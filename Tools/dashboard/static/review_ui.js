// Loaded as review_server.py's PAGE_TEMPLATE live_module_script (hardcoded path, same slot the
// doc-review preview server uses for its comment-thread panel). This dashboard has no comment
// panel; this file only wires up Tab 5's lazy per-tool --help fetch-on-click.
document.addEventListener('click', async (event) => {
  const button = event.target.closest('.tool-help-btn');
  if (!button) {
    return;
  }
  const tool = button.dataset.tool;
  const pre = document.getElementById('tool-help-' + tool);
  if (!pre) {
    return;
  }
  if (pre.classList.contains('open')) {
    pre.classList.remove('open');
    return;
  }
  if (!pre.textContent) {
    pre.textContent = 'Loading...';
    try {
      const response = await fetch('/api/tool-help?tool=' + encodeURIComponent(tool));
      const data = await response.json();
      pre.textContent = data.error ? ('Error: ' + data.error) : data.help;
    } catch (err) {
      pre.textContent = 'Error: ' + err.message;
    }
  }
  pre.classList.add('open');
});

// Tab 7 (graph_view.py): the data is a <script type="application/json"> island -- it survives
// renderMarkdown()'s innerHTML assignment, unlike an actual <script> tag, which the browser
// never executes when inserted that way. Re-entered on every "docreview:rendered" for a tab
// that carries this data island, including the live-reload redraw after a source mtime change.
//
// This <script type="module"> tag is deferred by the browser until after the page's own inline
// <script> block has already run -- and that inline block calls renderAll() synchronously on
// load, rendering every tab (this one included) and dispatching "docreview:rendered" for each
// before this file's listener below even exists to hear it. Left unhandled, the very first
// render is silently missed: the tab's server-rendered legend/toolbar show up fine (they don't
// need JS), but #rg-graph-root never gets its SVG and stays blank until the next live-reload
// redraw. The catch-up render just below -- run once, as soon as this module script itself
// executes -- covers that initial load; the event listener covers every redraw after that.
if (document.getElementById('rg-graph-data')) {
  renderRoutingGovernanceGraph(document);
}
document.addEventListener('docreview:rendered', (event) => {
  const container = document.getElementById(event.detail.tabId);
  if (container && container.querySelector('#rg-graph-data')) {
    renderRoutingGovernanceGraph(container);
  }
});

function rgComputeLayers(nodes, edges) {
  const ids = new Set(nodes.map((n) => n.id));
  const incoming = new Map(nodes.map((n) => [n.id, []]));
  edges.forEach((e) => {
    if (incoming.has(e.to) && ids.has(e.from)) {
      incoming.get(e.to).push(e.from);
    }
  });
  const layer = new Map();
  const pending = new Set(nodes.map((n) => n.id));
  let guard = 0;
  while (pending.size > 0 && guard < nodes.length + 5) {
    guard += 1;
    for (const id of Array.from(pending)) {
      const preds = incoming.get(id);
      if (preds.length === 0) {
        layer.set(id, 0);
        pending.delete(id);
      } else if (preds.every((p) => layer.has(p))) {
        layer.set(id, Math.max(...preds.map((p) => layer.get(p))) + 1);
        pending.delete(id);
      }
    }
  }
  pending.forEach((id) => layer.set(id, 0));  // leftover (a cycle) -- fall back rather than loop forever
  return layer;
}

function rgNodeSize(label, scale) {
  const width = Math.max(90, Math.min(220, label.length * 7 + 28)) * scale;
  return { width, height: 30 * scale };
}

function rgEscape(text) {
  return String(text).replace(/[&<>"']/g, (ch) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]
  ));
}

function renderRoutingGovernanceGraph(container) {
  const dataEl = container.querySelector('#rg-graph-data');
  const root = container.querySelector('#rg-graph-root');
  const detail = container.querySelector('#rg-detail');
  const search = container.querySelector('.rg-search');
  if (!dataEl || !root || !detail) {
    return;
  }
  let graph;
  try {
    graph = JSON.parse(dataEl.textContent);
  } catch (err) {
    root.textContent = 'Failed to parse graph data: ' + err.message;
    return;
  }
  const byId = new Map(graph.nodes.map((n) => [n.id, n]));
  let scale = 1;
  let selected = null;

  function neighborsOf(id) {
    const connected = new Set([id]);
    graph.edges.forEach((e) => {
      if (e.from === id || e.to === id) {
        connected.add(e.from);
        connected.add(e.to);
      }
    });
    return connected;
  }

  function showDetail(node) {
    const outgoing = graph.edges.filter((e) => e.from === node.id);
    const incoming = graph.edges.filter((e) => e.to === node.id);
    const li = (e, other) => {
      const otherNode = byId.get(other);
      return '<li>' + (e.label ? '<em>' + rgEscape(e.label) + '</em> ' : '') + rgEscape(otherNode ? otherNode.label : other) + '</li>';
    };
    detail.innerHTML = (
      '<h3>' + rgEscape(node.label) + '</h3>'
      + '<p class="rg-detail-kind">' + rgEscape(node.kind) + '</p>'
      + (node.detail ? '<p>' + rgEscape(node.detail) + '</p>' : '')
      + (outgoing.length ? '<p>&rarr;</p><ul>' + outgoing.map((e) => li(e, e.to)).join('') + '</ul>' : '')
      + (incoming.length ? '<p>&larr;</p><ul>' + incoming.map((e) => li(e, e.from)).join('') + '</ul>' : '')
    );
  }

  function applyFocus(connected) {
    root.querySelectorAll('.rg-node').forEach((el) => el.classList.toggle('rg-dim', connected && !connected.has(el.dataset.id)));
    root.querySelectorAll('.rg-edge, .rg-edge-label').forEach((el) => {
      const on = connected && connected.has(el.dataset.from) && connected.has(el.dataset.to);
      el.classList.toggle('rg-dim', !!connected && !on);
      el.classList.toggle('rg-hl', !!connected && on);
    });
  }

  function draw() {
    const layer = rgComputeLayers(graph.nodes, graph.edges);
    const columns = [];
    graph.nodes.forEach((n) => {
      const l = layer.get(n.id);
      (columns[l] = columns[l] || []).push(n);
    });
    const colGap = 60 * scale;
    const rowGap = 44 * scale;
    const pad = 20 * scale;
    // Every node in a column shares that column's x -- its width is its own label's, so a wide
    // label doesn't shove only itself rightward out of line with its column neighbors.
    const colWidths = columns.map((col) => (col.length ? Math.max(...col.map((n) => rgNodeSize(n.label, scale).width)) : 0));
    const colX = [];
    let cursor = pad;
    colWidths.forEach((w, i) => {
      colX[i] = cursor;
      cursor += w + colGap;
    });
    const totalWidth = cursor - colGap + pad;

    const pos = new Map();
    let maxHeight = 0;
    columns.forEach((col, colIdx) => {
      col.forEach((n, rowIdx) => {
        const size = rgNodeSize(n.label, scale);
        const x = colX[colIdx];
        const y = pad + rowIdx * rowGap;
        pos.set(n.id, { x, y, w: size.width, h: size.height });
        maxHeight = Math.max(maxHeight, y + size.height);
      });
    });
    const totalHeight = maxHeight + pad;

    const svgParts = [];
    svgParts.push(
      '<svg viewBox="0 0 ' + totalWidth + ' ' + totalHeight + '" width="' + totalWidth + '" height="' + totalHeight + '">'
      + '<defs><marker id="rg-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
      + '<path d="M0,0 L8,4 L0,8 z" fill="#4e5260"></path></marker></defs>'
    );
    graph.edges.forEach((e) => {
      const a = pos.get(e.from);
      const b = pos.get(e.to);
      if (!a || !b) {
        return;
      }
      const x1 = a.x + a.w;
      const y1 = a.y + a.h / 2;
      const x2 = b.x;
      const y2 = b.y + b.h / 2;
      const midX = (x1 + x2) / 2;
      svgParts.push(
        '<path class="rg-edge" data-from="' + e.from + '" data-to="' + e.to + '" marker-end="url(#rg-arrow)" '
        + 'd="M' + x1 + ',' + y1 + ' C' + midX + ',' + y1 + ' ' + midX + ',' + y2 + ' ' + x2 + ',' + y2 + '"></path>'
      );
      if (e.label) {
        svgParts.push(
          '<text class="rg-edge-label" data-from="' + e.from + '" data-to="' + e.to + '" x="' + midX + '" y="' + ((y1 + y2) / 2 - 4) + '">' + rgEscape(e.label) + '</text>'
        );
      }
    });
    graph.nodes.forEach((n) => {
      const p = pos.get(n.id);
      if (!p) {
        return;
      }
      svgParts.push(
        '<g class="rg-node kind-' + n.kind + '" data-id="' + n.id + '" transform="translate(' + p.x + ',' + p.y + ')">'
        + '<rect width="' + p.w + '" height="' + p.h + '" rx="5"></rect>'
        + '<text x="' + (p.w / 2) + '" y="' + (p.h / 2) + '">' + rgEscape(n.label.length > 26 ? n.label.slice(0, 24) + '…' : n.label) + '</text>'
        + '</g>'
      );
    });
    svgParts.push('</svg>');
    root.innerHTML = svgParts.join('');

    root.querySelectorAll('.rg-node').forEach((el) => {
      el.addEventListener('click', () => {
        const id = el.dataset.id;
        if (selected === id) {
          selected = null;
          applyFocus(null);
          root.querySelectorAll('.rg-node').forEach((n) => n.classList.remove('rg-selected'));
          detail.innerHTML = '<p>Click a node for details.</p>';
          return;
        }
        selected = id;
        const node = byId.get(id);
        applyFocus(neighborsOf(id));
        root.querySelectorAll('.rg-node').forEach((n) => n.classList.toggle('rg-selected', n.dataset.id === id));
        showDetail(node);
      });
    });
  }

  draw();

  if (search) {
    search.addEventListener('input', () => {
      const query = search.value.trim().toLowerCase();
      if (!query) {
        applyFocus(null);
        root.querySelectorAll('.rg-node').forEach((n) => n.classList.remove('rg-selected'));
        selected = null;
        return;
      }
      selected = null;
      const matched = new Set(graph.nodes.filter((n) => n.label.toLowerCase().includes(query)).map((n) => n.id));
      root.querySelectorAll('.rg-node').forEach((el) => el.classList.toggle('rg-dim', !matched.has(el.dataset.id)));
      root.querySelectorAll('.rg-edge, .rg-edge-label').forEach((el) => el.classList.add('rg-dim'));
    });
  }
  container.querySelectorAll('.rg-zoom').forEach((btn) => {
    btn.addEventListener('click', () => {
      scale = Math.max(0.5, Math.min(1.8, scale + Number(btn.dataset.delta) * 0.15));
      draw();
    });
  });
  const resetBtn = container.querySelector('.rg-zoom-reset');
  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      scale = 1;
      draw();
    });
  }
}
