# Doc Drift Tool

`Documentation/` is a hand-mirrored copy of the source Rules, Processes and Tools. Nothing stops
a source file from changing without its mirrored page being updated. `Tools/doc-drift/` is a
git-tied drift registry: it records, per tracked `Documentation/*.md` page, which source file(s)
it mirrors and the commit SHA it was last read and confirmed accurate against -- a SHA pair is
stronger than a "last reviewed: date" convention, since it survives sessions that touch unrelated
files and only breaks when the actual mirrored source changes.

## Commands

| Command | What it does |
|---|---|
| `check_drift.py` | Reports every tracked page: clean, or drifted with the source(s) that changed since its `confirmed_sha` |
| `check_drift.py --json` | Same, as JSON |
| `check_drift.py --doc <Documentation/X.md>` | Just that page's entry |
| `check_drift.py --unregistered` | `Documentation/*.md` pages with no registry entry at all (not "clean" -- simply untracked) |
| `check_drift.py --confirm <doc> --note "..."` | Pins an *existing* entry's `confirmed_sha` to `HEAD`, after a page has been read and found to still match its source(s) |

Report-only: it never edits a page, and exits 1 if anything checked is drifted (0 otherwise) so it
can gate a check without parsing its text output.

## Registry

`doc_reviews.json` lists, per entry, `doc`, `sources` (repo-relative paths), `confirmed_sha`,
`date` and a `note`. Adding a brand-new page to the registry means deciding which source file(s)
it actually mirrors -- a judgment call made by hand, never inferred, so `--confirm` refuses to
create an entry for an unregistered doc.

## Preview integration

The `start-preview-server` preview (see [[12_DocReview|Doc Review Tool]]) adds a **Doc Drift** tab,
first after Progress (else first), for any served doc with a registry entry -- silent for any other
doc, including a host project's own pages served by the same portable tool. It shows the confirmed
SHA, the tracked source(s) with a ✓/⚠ per source, and the registry's note. It refreshes whenever
the registry file or any of that entry's tracked sources changes.

## Tests

```bash
python3 -m unittest discover -s Tools/doc-drift/tests -p 'test_*.py'
```

**Source files:** `Tools/doc-drift/`

---

← [[20_Dashboard|Dashboard]] · [[00_Overview|Overview]] · [[22_SemanticSearch|Semantic Search]] →
