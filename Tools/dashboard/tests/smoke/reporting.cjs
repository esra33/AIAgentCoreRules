// Run from the repository root with Node and Playwright Chromium installed.
// PLAYWRIGHT_MODULE and CHROMIUM_EXECUTABLE may select an existing local installation.
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { readFileSync } = require('node:fs');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const renderSessions = String.raw`
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, "Tools/dashboard")
import sessions_view

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    os.environ["DASHBOARD_CONFIG_DIR"] = folder
    for i in range(1, 9):
        record = root / "GitIgnoreReports" / "Sessions" / f"2026-10-{i:02}_feature_fixture{i}" / "session.json"
        record.parent.mkdir(parents=True)
        count = {4: 2, 7: 12}.get(i, 0)
        record.write_text(json.dumps({"title": f"Session {i}", "inaccuracies": [{}] * count}))
    print(sessions_view.render_html(root))
`;

// Session records have no check statuses or costs. Exercise those fields on a
// separate fixture that uses the same controller as the real Sessions table.
const checkFixture = `
  <p id="check-warning" role="status">Global failure: 1 of 8 checks.</p>
  <p data-table-toolbar="checks">
    <label>Filter checks <select data-filter-field="result">
      <option value="">All checks</option><option value="passed">Passed</option>
    </select></label>
    <button type="button" data-table-reset>Reset</button>
    <span data-table-count="checks" data-count-label="Checks shown" aria-live="polite">Checks shown (8)</span>
  </p>
  <table data-table="checks">
    <thead><tr><th scope="col">Check</th><th scope="col">Status</th>
      <th scope="col"><button type="button" data-sort-key="cost" data-sort-type="number"
        data-sort-initial="desc">Cost</button></th></tr></thead>
    <tbody>${[2, 12, 8, 90, 16, 4, 8, 45].map((cost, i) => {
      const result = i === 3 ? 'failed' : 'passed';
      return `<tr id="check-${i + 1}" data-result="${result}" data-cost="${cost}">
        <th scope="row">Check ${i + 1}</th><td>${result}</td><td>${cost}</td></tr>`;
    }).join('')}</tbody>
  </table>`;

async function rowIds(table, visible = false) {
  return table.locator(visible ? 'tbody tr:visible' : 'tbody tr').evaluateAll(rows => rows.map(row => row.id));
}

async function run() {
  const sessions = execFileSync('python3', ['-B', '-c', renderSessions], { encoding: 'utf8' });
  const script = readFileSync('Tools/dashboard/static/review_ui.js', 'utf8');
  const executablePath = process.env.CHROMIUM_EXECUTABLE;
  const browser = await chromium.launch(executablePath ? { executablePath } : {});
  try {
    const page = await browser.newPage({ offline: true });
    await page.setContent(`<!doctype html>${sessions}${checkFixture}`);
    await page.addScriptTag({ content: script });

    const sessionTable = page.locator('#session-table');
    const sessionIds = await rowIds(sessionTable);
    assert.equal(new Set(sessionIds).size, 8);
    await page.getByLabel('Filter sessions').selectOption('without-issues');
    assert.equal((await rowIds(sessionTable, true)).length, 6);
    assert.equal(await page.locator('[data-table-count="session-table"]').innerText(), 'Sessions shown (6 of 8)');
    assert.ok(await page.getByText('Recorded inaccuracies across all loaded sessions (8): 14.').isVisible());
    await sessionTable.getByRole('button', { name: 'Inaccuracies' }).click();
    const sessionTotals = await sessionTable.locator('tbody tr').evaluateAll(rows =>
      rows.map(row => Number(row.dataset.inaccuracies)));
    assert.deepEqual(sessionTotals, [12, 2, 0, 0, 0, 0, 0, 0]);
    await page.locator('[data-table-toolbar="session-table"]').getByRole('button', { name: 'Reset' }).click();
    assert.deepEqual(await rowIds(sessionTable, true), sessionIds);

    const checkTable = page.locator('[data-table="checks"]');
    const checkIds = await rowIds(checkTable);
    await page.getByLabel('Filter checks').selectOption('passed');
    assert.equal((await rowIds(checkTable, true)).length, 7);
    assert.equal(await page.locator('[data-table-count="checks"]').innerText(), 'Checks shown (7 of 8)');
    assert.ok(await page.locator('#check-warning').isVisible());
    await checkTable.getByRole('button', { name: 'Cost' }).click();
    assert.deepEqual(await rowIds(checkTable, true),
                     ['check-8', 'check-5', 'check-2', 'check-3', 'check-7', 'check-6', 'check-1']);
    assert.ok(await page.locator('#check-warning').isVisible());
    await page.locator('[data-table-toolbar="checks"]').getByRole('button', { name: 'Reset' }).click();
    assert.deepEqual(await rowIds(checkTable, true), checkIds);
    assert.equal(await checkTable.locator('[aria-sort]').count(), 0);
    console.log('CR29 dashboard sessions and eight-check filter, sort and reset passed.');
  } finally {
    await browser.close();
  }
}

run().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
