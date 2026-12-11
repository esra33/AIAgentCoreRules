"""Builds the Doc Drift tab model for review_server.py: whether the served doc is a tracked
Documentation/*.md page of the AIAgentCoreRules repo this tool itself lives in, and whether
check_drift.py currently finds it drifted. Returns None for any doc outside that repo's own
Documentation/ (e.g. a host project's GDD served by the portable doc-review tool), or without a
registry entry -- the tab is simply absent then, same pattern as the Progress/Performance tabs.
"""
import shlex
import sys
from pathlib import Path
from typing import Dict, List, Optional

import check_drift

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'session-lifecycle'))
import resume_launch  # noqa: E402


def find_entry(doc_path: Path, project: Optional[check_drift.Project] = None) -> Optional[Path]:
    """The repo-relative key (e.g. "Documentation/09_CodingRules.md") if `doc_path` is a tracked
    page, else None."""
    project = check_drift._default_project() if project is None else project
    resolved = doc_path.resolve()
    try:
        rel = resolved.relative_to(project.repo_root)
    except ValueError:
        return None
    key = str(rel).replace("\\", "/")
    for entry in check_drift.load_reviews(project):
        if entry["doc"] == key:
            return key
    return None


def build_model(doc_path: Path, project: Optional[check_drift.Project] = None) -> Dict:
    project = check_drift._default_project() if project is None else project
    key = find_entry(doc_path, project)
    for entry in check_drift.check_all(project):
        if entry["doc"] == key:
            return entry
    raise ValueError(f"{doc_path} is not a tracked Documentation page")


def watched_paths(doc_path: Path, project: Optional[check_drift.Project] = None) -> List[Path]:
    """Mtimes that should trigger a tab refresh: the registry file and the doc's sources (a
    source edit changes drift status even though the registry file itself didn't change)."""
    project = check_drift._default_project() if project is None else project
    paths = [project.reviews_file]
    key = find_entry(doc_path, project)
    for entry in check_drift.load_reviews(project):
        if entry["doc"] == key:
            paths.extend(project.repo_root / src for src in entry.get("sources", []))
    return [p for p in paths if p.is_file()]


def build_project_model(project: Optional[check_drift.Project] = None) -> Dict:
    """Every tracked entry's drift status at once -- the project-wide overview tab's model.
    Pure reuse of check_drift.check_all(); no drift logic lives here."""
    entries = check_drift.check_all(project)
    return {"entries": entries, "drifted_count": sum(1 for entry in entries if entry["drifted"])}


def watched_paths_all(project: Optional[check_drift.Project] = None) -> List[Path]:
    """Mtimes for the project-wide tab: the registry file plus every tracked entry's sources."""
    project = check_drift._default_project() if project is None else project
    paths = [project.reviews_file]
    for entry in check_drift.load_reviews(project):
        paths.extend(project.repo_root / src for src in entry.get("sources", []))
    return [p for p in paths if p.is_file()]


def resolve_drift(project_root: Path, doc: str, project: Optional[check_drift.Project] = None) -> Dict:
    """Spawns a terminal with an agent prompted to fix one drifted doc, modeled on
    resume_launch.py's resume_feature(). `project` is the Project whose registry `doc` belongs
    to -- None means check_drift's own AIAgentCoreRules default, matching check_drift.py's CLI
    default when --project is omitted."""
    entry = next((e for e in check_drift.check_all(project) if e["doc"] == doc), None)
    if entry is None:
        raise ValueError(f"Unknown tracked doc {doc!r}")
    script = str(Path(check_drift.__file__).resolve())
    confirm_cmd = "python3 %s --confirm %s" % (shlex.quote(script), shlex.quote(doc))
    if project is not None:
        confirm_cmd += " --project %s" % shlex.quote(str(project_root))
    confirm_cmd += ' --note "<describe the fix>"'
    prompt = (
        "The documentation page %s is tracked by Tools/doc-drift's drift registry and has "
        "drifted: its source file(s) %s changed since it was last confirmed accurate "
        "(confirmed against %s). Read the page and its changed source(s), update the page so "
        "it accurately reflects them, then pin the registry entry by running:\n%s"
        % (entry["doc"], ", ".join(entry["changed_sources"]) or "(none recorded)",
           entry["confirmed_sha"][:12] if entry["confirmed_sha"] else "(none)", confirm_cmd)
    )
    agent, model = resume_launch.resolve_launch(project_root, {})
    command = resume_launch.build_command(agent, model, prompt)
    run = resume_launch.spawn_terminal(str(project_root), command)
    return {"agent": agent, "model": model, "command": command, "run": run}
