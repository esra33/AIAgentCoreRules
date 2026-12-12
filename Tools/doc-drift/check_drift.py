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


class Project:
    """Which repo root, registry file and documentation folder a drift check runs against.
    Lets check_all()/record_confirmation()/etc. operate on a host project's own registry
    instead of always this tool's own AIAgentCoreRules checkout."""

    def __init__(self, repo_root: Path, reviews_file: Path, documentation_dir: Optional[Path] = None,
                 documentation_roots: Optional[List[Path]] = None):
        self.repo_root = Path(repo_root)
        self.reviews_file = Path(reviews_file)
        self.documentation_dir = Path(documentation_dir) if documentation_dir else self.repo_root / "Documentation"
        # Plural search roots for discovering untracked docs (unregistered_docs): defaults to
        # just documentation_dir, so a project with no configured roots behaves exactly as before.
        self.documentation_roots = [Path(root) for root in documentation_roots] if documentation_roots else [self.documentation_dir]


def _default_project() -> Project:
    # Reads REPO_ROOT/REVIEWS_FILE/DOCUMENTATION_DIR live (not captured at def time) so a test's
    # mock.patch.object(check_drift, "REVIEWS_FILE", ...) still reaches every zero-arg caller.
    return Project(REPO_ROOT, REVIEWS_FILE, DOCUMENTATION_DIR)


def project_for(root: Path, registry_dir: Path, documentation_roots: Optional[List[Path]] = None) -> Project:
    """The Project for a host project whose doc-drift registry lives under `registry_dir`
    (e.g. resolved via Tools/setup/project_config.py's "doc_drift" path). `documentation_roots`
    (e.g. resolved via that same module's "documentation_roots" path) are the folders
    unregistered_docs() searches; omitted, it searches just `<root>/Documentation`."""
    return Project(repo_root=Path(root), reviews_file=Path(registry_dir) / "doc_reviews.json",
                   documentation_roots=documentation_roots)


def _git(project: Optional[Project], *args: str) -> subprocess.CompletedProcess:
    project = _default_project() if project is None else project
    return subprocess.run(["git", *args], cwd=project.repo_root, capture_output=True, text=True)


def sha_exists(sha: str, project: Optional[Project] = None) -> bool:
    return bool(sha) and _git(project, "cat-file", "-e", sha + "^{commit}").returncode == 0


def current_head(project: Optional[Project] = None) -> str:
    result = _git(project, "rev-parse", "HEAD")
    if result.returncode != 0:
        raise RuntimeError("git rev-parse HEAD failed: " + result.stderr.strip())
    return result.stdout.strip()


def load_registry(project: Optional[Project] = None) -> Dict:
    project = _default_project() if project is None else project
    if not project.reviews_file.is_file():
        return {"about": "", "reviews": []}
    return json.loads(project.reviews_file.read_text())


def load_reviews(project: Optional[Project] = None) -> List[Dict]:
    return load_registry(project).get("reviews", [])


def save_registry(data: Dict, project: Optional[Project] = None) -> None:
    project = _default_project() if project is None else project
    data["reviews"] = sorted(data.get("reviews", []), key=lambda r: r["doc"])
    project.reviews_file.parent.mkdir(parents=True, exist_ok=True)
    project.reviews_file.write_text(json.dumps(data, indent=2) + "\n")


def changed_sources(sources: List[str], confirmed_sha: str, project: Optional[Project] = None) -> List[str]:
    """Repo-relative source paths that differ between confirmed_sha and the working tree."""
    if not sha_exists(confirmed_sha, project):
        return list(sources)
    changed = []
    for source in sources:
        result = _git(project, "diff", "--quiet", confirmed_sha, "--", source)
        if result.returncode != 0:
            changed.append(source)
    return changed


def check_entry(entry: Dict, project: Optional[Project] = None) -> Dict:
    sources = entry.get("sources", [])
    confirmed_sha = entry.get("confirmed_sha", "")
    stale_base = bool(confirmed_sha) and not sha_exists(confirmed_sha, project)
    changed = changed_sources(sources, confirmed_sha, project) if confirmed_sha else list(sources)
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


def check_all(project: Optional[Project] = None) -> List[Dict]:
    return [check_entry(entry, project) for entry in load_reviews(project)]


def unregistered_docs(project: Optional[Project] = None) -> List[str]:
    project = _default_project() if project is None else project
    tracked = {entry["doc"] for entry in load_reviews(project)}
    found = set()
    for root in project.documentation_roots:
        if root.is_dir():
            found.update(str(p.relative_to(project.repo_root)) for p in root.rglob("*.md"))
    return sorted(p for p in found if p not in tracked)


def record_confirmation(doc: str, note: str, project: Optional[Project] = None) -> Dict:
    """Pin an existing entry's confirmed_sha to HEAD. Refuses to invent a new entry: adding one
    means deciding which source files it mirrors, a judgment call left to whoever edits the
    registry (or seeds it) directly."""
    data = load_registry(project)
    reviews = data.get("reviews", [])
    for entry in reviews:
        if entry["doc"] == doc:
            entry["confirmed_sha"] = current_head(project)
            entry["date"] = date.today().isoformat()
            if note:
                entry["note"] = note
            save_registry(data, project)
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


def _project_from_cli(root: str) -> Project:
    """Resolve --project <root>'s own doc-drift registry via project_config.py's "doc_drift"
    path, the same way Tools/doc-review/project_server.py resolves it for the feature-tracker's
    Doc Drift tab -- keeping a CLI --confirm and the UI's Resync button pointed at the same file."""
    sys.path.insert(0, str(TOOL_DIR.parent / "setup"))
    import project_config  # noqa: E402
    registry_dir = project_config.resolve_path(root, "doc_drift")
    documentation_roots = project_config.resolve_documentation_roots(root)
    return project_for(root, registry_dir, documentation_roots)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--doc", help="Only check the entry for this Documentation/*.md path")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of text")
    parser.add_argument("--unregistered", action="store_true", help="List Documentation/*.md pages with no registry entry")
    parser.add_argument("--confirm", metavar="DOC", help="Pin an existing entry's confirmed_sha to HEAD")
    parser.add_argument("--note", default="", help="Note to record with --confirm")
    parser.add_argument("--project", help="Check a host project's own doc-drift registry instead of this tool's own")
    args = parser.parse_args()
    project = _project_from_cli(args.project) if args.project else None

    if args.confirm:
        try:
            entry = record_confirmation(args.confirm, args.note, project)
        except KeyError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(f"Confirmed {entry['doc']} against {entry['confirmed_sha'][:12]}.")
        return 0

    if args.unregistered:
        pages = unregistered_docs(project)
        if args.json:
            print(json.dumps(pages, indent=2))
        else:
            for page in pages:
                print(page)
            print(f"\n{len(pages)} untracked Documentation page(s).")
        return 0

    results = check_all(project)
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
