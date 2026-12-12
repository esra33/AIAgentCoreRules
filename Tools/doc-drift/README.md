# Doc drift registry

`check_drift.py` flags a `Documentation/*.md` page as drifted when a source file it mirrors has
changed since the commit the page was last read and confirmed accurate against. It is report-only
-- it never edits a page -- and only `.git` diffs, no `pip install`.

```bash
python3 Tools/doc-drift/check_drift.py                       # report every tracked page
python3 Tools/doc-drift/check_drift.py --json
python3 Tools/doc-drift/check_drift.py --doc Documentation/X.md
python3 Tools/doc-drift/check_drift.py --unregistered         # pages with no registry entry at all
python3 Tools/doc-drift/check_drift.py --confirm Documentation/X.md --note "why it still matches"
```

Exit code is 1 if any checked page is drifted, 0 otherwise. `--confirm` pins an *existing*
entry's `confirmed_sha` to the current `HEAD`; it refuses an unknown `doc` rather than guessing
which source files a brand-new entry should list -- add those by hand in `doc_reviews.json`.

## Registry

`doc_reviews.json`: one entry per tracked page.

```json
{
  "doc": "Documentation/09_CodingRules.md",
  "sources": ["Rules/CoreTags.md"],
  "confirmed_sha": "<sha this was last verified against>",
  "date": "2026-12-08",
  "note": "why/what was checked"
}
```

A page with no entry is untracked, not clean -- `--unregistered` lists those. Adding a page means
deciding which source file(s) it actually mirrors; that judgment call is made by hand (or by
`doc_review.py`'s own future tooling), never inferred.

## Preview integration

`Tools/doc-review/review_server.py` adds a **Doc Drift** tab (via `doc_drift_view.py`, a
stdlib-only sibling import registered in `Tools/doc-review/tests/test_page_contract.py`'s
`IN_REPO_TOOL_MODULES`) for any served doc that has a registry entry here. It is silent for any
other doc, including a host project's own pages served by the same portable tool.

## Tests

```bash
python3 -m unittest discover -s Tools/doc-drift/tests -p 'test_*.py'
```

**Source files:** `Tools/doc-drift/` · [[12_DocReview|Doc Review Tool]]
