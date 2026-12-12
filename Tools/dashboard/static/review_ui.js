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

// Retros tab (retros_view.py): clicking a row (outside its "open in new tab" link) loads that
// retro into the detail iframe instead of navigating away. The HTML string retros_view.py
// returns can't carry its own <script> (innerHTML never executes one), so this lives here.
function selectRetroRow(row) {
  const frame = document.getElementById('retro-frame');
  if (!frame || !row) {
    return;
  }
  document.querySelectorAll('.retro-row').forEach((el) => el.classList.toggle('active', el === row));
  frame.src = '/retro?folder=' + encodeURIComponent(row.dataset.folder);
}

document.addEventListener('click', (event) => {
  if (event.target.closest('a')) {
    return;  // let the title link open its own new tab, as before
  }
  const backlogRow = event.target.closest('.backlog-row');
  if (backlogRow) {
    const frame = document.getElementById('backlog-frame');
    document.querySelectorAll('.backlog-row').forEach((row) => row.classList.toggle('active', row === backlogRow));
    frame.src = backlogRow.querySelector('.backlog-inspect').dataset.url;
    return;
  }
  const row = event.target.closest('.retro-row');
  if (row) {
    selectRetroRow(row);
  }
});

const implementBacklog = document.getElementById('implement-backlog');
if (implementBacklog) {
  implementBacklog.addEventListener('click', async () => {
    const status = document.getElementById('backlog-launch-status');
    implementBacklog.disabled = true;
    status.textContent = 'Opening Terminal…';
    try {
      const response = await fetch('/api/implement-backlog', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({item: implementBacklog.dataset.item}),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || 'Launch failed.');
      }
      status.textContent = 'Opened a new terminal for ' + (data.result.agent === 'codex' ? 'Codex.' : 'Claude Code.');
    } catch (error) {
      status.textContent = error.message;
      implementBacklog.disabled = false;
    }
  });
}

// Backlog detail's Disregard/Remove buttons (backlog_view.py's render_detail). Disregard marks
// an open item Skipped in place (reversible by hand); Remove only ever appears once an item is
// already Skipped, and permanently deletes the file -- confirmed first since it can't be undone.
const disregardBacklog = document.getElementById('disregard-backlog');
if (disregardBacklog) {
  disregardBacklog.addEventListener('click', async () => {
    const status = document.getElementById('backlog-action-status');
    disregardBacklog.disabled = true;
    status.textContent = 'Marking as skipped…';
    try {
      const response = await fetch('/api/disregard-backlog', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({item: disregardBacklog.dataset.item}),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || 'Could not disregard this item.');
      }
      location.reload();
    } catch (error) {
      status.textContent = error.message;
      disregardBacklog.disabled = false;
    }
  });
}

const removeBacklog = document.getElementById('remove-backlog');
if (removeBacklog) {
  removeBacklog.addEventListener('click', async () => {
    if (!confirm('Permanently delete this backlog item? This cannot be undone.')) {
      return;
    }
    const status = document.getElementById('backlog-action-status');
    removeBacklog.disabled = true;
    status.textContent = 'Deleting…';
    try {
      const response = await fetch('/api/remove-backlog', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({item: removeBacklog.dataset.item}),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || 'Could not delete this item.');
      }
      status.textContent = 'Deleted.';
    } catch (error) {
      status.textContent = error.message;
      removeBacklog.disabled = false;
    }
  });
}

// Backlog tab's "+ New backlog item" dialog (backlog_view.py's ADD_DIALOG). Two type="submit"
// buttons share one <form>; event.submitter tells which one the engineer actually clicked.
const openBacklogAdd = document.getElementById('open-backlog-add');
if (openBacklogAdd) {
  const dialog = document.getElementById('backlog-add');
  const form = dialog.querySelector('form');
  const status = dialog.querySelector('[role="status"]');
  const submitButtons = form.querySelectorAll('[type="submit"]');

  openBacklogAdd.addEventListener('click', () => {
    form.reset();
    status.textContent = '';
    dialog.showModal();
  });
  dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close());

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const compliment = event.submitter ? event.submitter.dataset.action === 'compliment' : false;
    submitButtons.forEach((button) => { button.disabled = true; });
    status.textContent = compliment ? 'Creating item and opening a terminal…' : 'Creating item…';
    try {
      const response = await fetch('/api/create-backlog-item', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          title: form.elements.title.value,
          description: form.elements.description.value,
          priority: form.elements.priority.value,
          effort: form.elements.effort.value,
          lane: form.elements.lane.value,
          compliment,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || 'Could not create the item.');
      }
      dialog.close();
    } catch (error) {
      status.textContent = error.message;
    } finally {
      submitButtons.forEach((button) => { button.disabled = false; });
    }
  });
}

// /end-session hands off to an already-running dashboard via ?tab=Retros&folder=<name>
// (session_lifecycle.py's retro_open_target()) -- preselect that folder's row once it exists.
const dashboardDeepLinkFolder = new URLSearchParams(location.search).get('folder');
if (dashboardDeepLinkFolder) {
  const row = document.querySelector('.retro-row[data-folder="' + CSS.escape(dashboardDeepLinkFolder) + '"]');
  if (row) {
    selectRetroRow(row);
  }
}

// Tab 7 (graph_view.py) is rendered by static/graph_react.js instead -- a React Flow mount,
// loaded as its own <script type="module"> via the import map graph_view.py's head_extra()
// emits. See that file for the graph-specific rendering/interactivity this file used to own.
