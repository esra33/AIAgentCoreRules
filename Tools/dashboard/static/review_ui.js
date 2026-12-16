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
  if (row.classList.contains('meta-retro')) {
    frame.src = '/retro?meta=1';
  } else {
    frame.src = '/retro?folder=' + encodeURIComponent(row.dataset.folder);
  }
}

document.addEventListener('click', (event) => {
  const link = event.target.closest('a');
  const retroRow = event.target.closest('.retro-row');
  if (link && retroRow && !event.ctrlKey && !event.metaKey) {
    event.preventDefault();
    selectRetroRow(retroRow);
    return;
  }
  if (link) {
    return;  // let other links open normally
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

// Generic client-side filter/sort for a plain server-rendered <table data-table="id">, keyed
// purely off that attribute plus each row's data-* attributes and each sortable header's
// data-sort-key (optional data-sort-order="A,B,C" for a rank sort instead of alphabetical) --
// no reference to any specific view module (e.g. backlog_view.py). A future Markdown-backlog-
// style controller opts in by emitting the same markup shape and loading this file, or copying
// this one function, instead of writing its own filter/sort code.
function toDatasetKey(attribute) {
  return attribute.replace(/-([a-z])/g, (_, letter) => letter.toUpperCase());
}

function initSortableFilterableTable(table) {
  const id = table.dataset.table;
  const tbody = table.querySelector('tbody');
  if (!tbody) {
    return;
  }
  const originalOrder = Array.from(tbody.querySelectorAll('tr'));
  const toolbar = document.querySelector('[data-table-toolbar="' + id + '"]');
  const countEl = document.querySelector('[data-table-count="' + id + '"]');
  const countLabel = countEl ? (countEl.dataset.countLabel || '') : '';
  const total = originalOrder.length;
  let sortKey = null;
  let sortDir = 'asc';

  function updateCount(visible) {
    if (!countEl) {
      return;
    }
    countEl.textContent = visible === total
      ? countLabel + ' (' + total + ')'
      : countLabel + ' (' + visible + ' of ' + total + ')';
  }

  function applyFilters() {
    const textInput = toolbar ? toolbar.querySelector('[data-filter-text]') : null;
    const textKey = textInput ? toDatasetKey(textInput.dataset.filterText) : null;
    const textValue = textInput ? textInput.value.trim().toLowerCase() : '';
    const selects = toolbar ? Array.from(toolbar.querySelectorAll('[data-filter-field]')) : [];
    let visible = 0;
    tbody.querySelectorAll('tr').forEach((row) => {
      let match = true;
      if (textKey && textValue && !(row.dataset[textKey] || '').toLowerCase().includes(textValue)) {
        match = false;
      }
      if (match) {
        for (const select of selects) {
          const value = select.value;
          if (!value) {
            continue;
          }
          const field = toDatasetKey(select.dataset.filterField);
          if ((row.dataset[field] || '') !== value) {
            match = false;
            break;
          }
        }
      }
      row.hidden = !match;
      if (match) {
        visible += 1;
      }
    });
    updateCount(visible);
  }

  function applySort() {
    if (!sortKey) {
      return;
    }
    const header = table.querySelector('[data-sort-key="' + sortKey + '"]');
    const order = header && header.dataset.sortOrder ? header.dataset.sortOrder.split(',') : null;
    const field = toDatasetKey(sortKey);
    const rows = Array.from(tbody.querySelectorAll('tr'));
    rows.sort((a, b) => {
      const av = a.dataset[field] || '';
      const bv = b.dataset[field] || '';
      const cmp = order ? order.indexOf(av) - order.indexOf(bv) : av.localeCompare(bv);
      return sortDir === 'asc' ? cmp : -cmp;
    });
    rows.forEach((row) => tbody.appendChild(row));
  }

  table.querySelectorAll('[data-sort-key]').forEach((button) => {
    button.addEventListener('click', () => {
      const key = button.dataset.sortKey;
      if (sortKey === key) {
        sortDir = sortDir === 'asc' ? 'desc' : 'asc';
      } else {
        sortKey = key;
        sortDir = 'asc';
      }
      table.querySelectorAll('[data-sort-key]').forEach((other) => other.closest('th').removeAttribute('aria-sort'));
      button.closest('th').setAttribute('aria-sort', sortDir === 'asc' ? 'ascending' : 'descending');
      applySort();
    });
  });

  if (toolbar) {
    toolbar.addEventListener('input', applyFilters);
    toolbar.addEventListener('change', applyFilters);
    const resetButton = toolbar.querySelector('[data-table-reset]');
    if (resetButton) {
      resetButton.addEventListener('click', () => {
        const textInput = toolbar.querySelector('[data-filter-text]');
        if (textInput) {
          textInput.value = '';
        }
        toolbar.querySelectorAll('[data-filter-field]').forEach((select) => { select.value = ''; });
        sortKey = null;
        sortDir = 'asc';
        table.querySelectorAll('[data-sort-key]').forEach((button) => button.closest('th').removeAttribute('aria-sort'));
        originalOrder.forEach((row) => tbody.appendChild(row));
        applyFilters();
      });
    }
  }

  applyFilters();
}

document.querySelectorAll('table[data-table]').forEach(initSortableFilterableTable);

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
