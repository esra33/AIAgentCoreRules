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

// Tab 7 (graph_view.py) is rendered by static/graph_react.js instead -- a React Flow mount,
// loaded as its own <script type="module"> via the import map graph_view.py's head_extra()
// emits. See that file for the graph-specific rendering/interactivity this file used to own.
