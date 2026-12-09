"""Builds the Doc Drift tab model for review_server.py: whether the served doc is a tracked
Documentation/*.md page of the AIAgentCoreRules repo this tool itself lives in, and whether
check_drift.py currently finds it drifted. Returns None for any doc outside that repo's own
Documentation/ (e.g. a host project's GDD served by the portable doc-review tool), or without a
registry entry -- the tab is simply absent then, same pattern as the Progress/Performance tabs.
"""
from pathlib import Path
from typing import Dict, List, Optional

import check_drift


def find_entry(doc_path: Path) -> Optional[Path]:
    """The repo-relative key (e.g. "Documentation/09_CodingRules.md") if `doc_path` is a tracked
    page, else None."""
    resolved = doc_path.resolve()
    try:
        rel = resolved.relative_to(check_drift.REPO_ROOT)
    except ValueError:
        return None
    key = str(rel).replace("\\", "/")
    for entry in check_drift.load_reviews():
        if entry["doc"] == key:
            return key
    return None


def build_model(doc_path: Path) -> Dict:
    key = find_entry(doc_path)
    for entry in check_drift.check_all():
        if entry["doc"] == key:
            return entry
    raise ValueError(f"{doc_path} is not a tracked Documentation page")


def watched_paths(doc_path: Path) -> List[Path]:
    """Mtimes that should trigger a tab refresh: the registry file and the doc's sources (a
    source edit changes drift status even though the registry file itself didn't change)."""
    paths = [check_drift.REVIEWS_FILE]
    key = find_entry(doc_path)
    for entry in check_drift.load_reviews():
        if entry["doc"] == key:
            paths.extend(check_drift.REPO_ROOT / src for src in entry.get("sources", []))
    return [p for p in paths if p.is_file()]


def build_project_model() -> Dict:
    """Every tracked entry's drift status at once -- the project-wide overview tab's model.
    Pure reuse of check_drift.check_all(); no drift logic lives here."""
    entries = check_drift.check_all()
    return {"entries": entries, "drifted_count": sum(1 for entry in entries if entry["drifted"])}


def watched_paths_all() -> List[Path]:
    """Mtimes for the project-wide tab: the registry file plus every tracked entry's sources."""
    paths = [check_drift.REVIEWS_FILE]
    for entry in check_drift.load_reviews():
        paths.extend(check_drift.REPO_ROOT / src for src in entry.get("sources", []))
    return [p for p in paths if p.is_file()]
