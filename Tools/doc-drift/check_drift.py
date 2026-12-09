"""Flags Documentation/*.md pages whose mirrored source file(s) changed since the commit they
were last confirmed accurate against.

Registry: doc_reviews.json next to this file -- one entry per tracked Documentation page, each
naming the source file(s) it mirrors and the `confirmed_sha` it was last read and found to still
match. A page with no entry is not tracked (not flagged); a tracked page is drifted when any of
its sources differs between `confirmed_sha` and the current working tree, or when `confirmed_sha`
itself no longer exists (history rewritten under it).

    python3 check_drift.py                           # report all tracked entries
    python3 check_drift.py --json
    python3 check_drift.py --doc Documentation/X.md  # one entry
    python3 check_drift.py --unregistered            # Documentation/*.md pages with no entry
    python3 check_drift.py --confirm Documentation/X.md --note "..."   # pin confirmed_sha to HEAD

Exit code: 1 if any checked entry is drifted, 0 otherwise (2 for a usage error, e.g. an unknown
--doc or --confirm target).
"""
import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

TOOL_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOL_DIR.parent.parent
REVIEWS_FILE = TOOL_DIR / "doc_reviews.json"
DOCUMENTATION_DIR = REPO_ROOT / "Documentation"


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True)


def sha_exists(sha: str) -> bool:
    return bool(sha) and _git("cat-file", "-e", sha + "^{commit}").returncode == 0


def current_head() -> str:
    result = _git("rev-parse", "HEAD")
    if result.returncode != 0:
        raise RuntimeError("git rev-parse HEAD failed: " + result.stderr.strip())
    return result.stdout.strip()


def load_registry(path: Optional[Path] = None) -> Dict:
    # `path` defaults to the live REVIEWS_FILE (read here, not bound at def time) so a test's
    # mock.patch.object(check_drift, "REVIEWS_FILE", ...) reaches every zero-arg caller, not just
    # ones that pass a path explicitly.
    path = REVIEWS_FILE if path is None else path
    if not path.is_file():
        return {"about": "", "reviews": []}
    return json.loads(path.read_text())


def load_reviews(path: Optional[Path] = None) -> List[Dict]:
    return load_registry(path).get("reviews", [])


def save_registry(data: Dict, path: Optional[Path] = None) -> None:
    path = REVIEWS_FILE if path is None else path
    data["reviews"] = sorted(data.get("reviews", []), key=lambda r: r["doc"])
    path.write_text(json.dumps(data, indent=2) + "\n")


def changed_sources(sources: List[str], confirmed_sha: str) -> List[str]:
    """Repo-relative source paths that differ between confirmed_sha and the working tree."""
    if not sha_exists(confirmed_sha):
        return list(sources)
    changed = []
    for source in sources:
        result = _git("diff", "--quiet", confirmed_sha, "--", source)
        if result.returncode != 0:
            changed.append(source)
    return changed


def check_entry(entry: Dict) -> Dict:
    sources = entry.get("sources", [])
    confirmed_sha = entry.get("confirmed_sha", "")
    stale_base = bool(confirmed_sha) and not sha_exists(confirmed_sha)
    changed = changed_sources(sources, confirmed_sha) if confirmed_sha else list(sources)
    return {
        "doc": entry["doc"],
        "sources": sources,
        "confirmed_sha": confirmed_sha,
        "date": entry.get("date", ""),
        "note": entry.get("note", ""),
        "drifted": bool(changed),
        "changed_sources": changed,
        "stale_base": stale_base,
    }


def check_all(path: Optional[Path] = None) -> List[Dict]:
    return [check_entry(entry) for entry in load_reviews(path)]


def unregistered_docs(path: Optional[Path] = None) -> List[str]:
    tracked = {entry["doc"] for entry in load_reviews(path)}
    if not DOCUMENTATION_DIR.is_dir():
        return []
    pages = sorted(
        str(p.relative_to(REPO_ROOT)) for p in DOCUMENTATION_DIR.glob("*.md")
    )
    return [p for p in pages if p not in tracked]


def record_confirmation(doc: str, note: str, path: Optional[Path] = None) -> Dict:
    """Pin an existing entry's confirmed_sha to HEAD. Refuses to invent a new entry: adding one
    means deciding which source files it mirrors, a judgment call left to whoever edits the
    registry (or seeds it) directly."""
    data = load_registry(path)
    reviews = data.get("reviews", [])
    for entry in reviews:
        if entry["doc"] == doc:
            entry["confirmed_sha"] = current_head()
            entry["date"] = date.today().isoformat()
            if note:
                entry["note"] = note
            save_registry(data, path)
            return entry
    raise KeyError(f"No registry entry for {doc} -- add one (sources + confirmed_sha) before confirming it.")


def _print_report(results: List[Dict]) -> None:
    for r in results:
        status = "DRIFTED" if r["drifted"] else "clean"
        base = r["confirmed_sha"][:12] if r["confirmed_sha"] else "(none)"
        print(f"[{status}] {r['doc']}  (confirmed {base})")
        if r["stale_base"]:
            print("    confirmed_sha no longer exists in history")
        for src in r["changed_sources"]:
            print(f"    changed since review: {src}")
    drifted = sum(1 for r in results if r["drifted"])
    print(f"\n{drifted} of {len(results)} tracked page(s) drifted.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--doc", help="Only check the entry for this Documentation/*.md path")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of text")
    parser.add_argument("--unregistered", action="store_true", help="List Documentation/*.md pages with no registry entry")
    parser.add_argument("--confirm", metavar="DOC", help="Pin an existing entry's confirmed_sha to HEAD")
    parser.add_argument("--note", default="", help="Note to record with --confirm")
    args = parser.parse_args()

    if args.confirm:
        try:
            entry = record_confirmation(args.confirm, args.note)
        except KeyError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(f"Confirmed {entry['doc']} against {entry['confirmed_sha'][:12]}.")
        return 0

    if args.unregistered:
        pages = unregistered_docs()
        if args.json:
            print(json.dumps(pages, indent=2))
        else:
            for page in pages:
                print(page)
            print(f"\n{len(pages)} untracked Documentation page(s).")
        return 0

    results = check_all()
    if args.doc:
        results = [r for r in results if r["doc"] == args.doc]
        if not results:
            print(f"No registry entry for {args.doc}.", file=sys.stderr)
            return 2

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        _print_report(results)
    return 1 if any(r["drifted"] for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
