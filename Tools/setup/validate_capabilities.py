#!/usr/bin/env python3
"""Flags any current Skill, top-level Tool script, or top-level Process missing a row in
Tools/governance/capabilities.json -- and any registry row whose file no longer exists -- so the
registry (Backlog 0002) can't silently drift the way Documentation/ already has (Backlog 0004).

Usage:
    python3 Tools/setup/validate_capabilities.py [--repo-root DIR]

Exits non-zero and names every drifted path when anything is missing or stale.
"""
import argparse
import json
import sys
from pathlib import Path

REGISTRY_RELATIVE_PATH = "Tools/governance/capabilities.json"

# Top-level-Tools-script exclusions: test support, caches, and the by-domain symlink index are
# not capabilities of their own -- they're covered by (or point at) the scripts they wrap.
EXCLUDED_TOOL_DIR_NAMES = {"tests", "__pycache__", "by-domain"}


def _this_repo_root():
    # Tools/setup/validate_capabilities.py -> Tools/setup -> Tools -> repo root
    return Path(__file__).resolve().parents[2]


def load_registry_paths(repo_root):
    """Returns the set of path strings (POSIX, repo-relative) registered in capabilities.json."""
    registry_file = repo_root / REGISTRY_RELATIVE_PATH
    data = json.loads(registry_file.read_text(encoding="utf-8"))
    return {entry["path"] for entry in data["capabilities"]}


def discover_skill_paths(repo_root):
    """Every current Skills/*/SKILL.md, one level deep."""
    skills_dir = repo_root / "Skills"
    if not skills_dir.is_dir():
        return []
    return sorted(
        p.relative_to(repo_root).as_posix()
        for p in skills_dir.glob("*/SKILL.md")
    )


def discover_tool_script_paths(repo_root):
    """Every top-level .py/.sh under Tools/, and one level deep inside each Tools/<dir>/,
    excluding test support, caches, the by-domain symlink index, private helper modules
    (leading underscore), and test_*.py files (covered by the script they test)."""
    tools_dir = repo_root / "Tools"
    if not tools_dir.is_dir():
        return []

    def _is_script(path):
        if path.suffix not in (".py", ".sh"):
            return False
        if path.name.startswith("_") or path.name.startswith("test_"):
            return False
        return True

    found = []
    for path in tools_dir.iterdir():
        if path.is_file() and _is_script(path):
            found.append(path)
    for subdir in tools_dir.iterdir():
        if not subdir.is_dir() or subdir.name in EXCLUDED_TOOL_DIR_NAMES:
            continue
        for path in subdir.iterdir():
            if path.is_file() and _is_script(path):
                found.append(path)
    return sorted(p.relative_to(repo_root).as_posix() for p in found)


def check(repo_root):
    """Returns {"missing": [...], "stale": [...]}: filesystem paths with no registry row, and
    registry rows whose path no longer exists on disk. Both lists are sorted and empty when
    the registry is fully in sync."""
    repo_root = Path(repo_root).resolve()
    registered = load_registry_paths(repo_root)
    expected = set(discover_skill_paths(repo_root)) | set(discover_tool_script_paths(repo_root))

    missing = sorted(expected - registered)
    stale = sorted(
        path for path in registered
        if not (repo_root / path).is_file()
    )
    return {"missing": missing, "stale": stale}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=None, help="Defaults to this checkout's repo root.")
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve() if args.repo_root else _this_repo_root()
    result = check(repo_root)

    if not result["missing"] and not result["stale"]:
        print(f"capabilities.json is in sync: no missing or stale rows (repo root: {repo_root})")
        return 0

    for path in result["missing"]:
        print(f"MISSING: {path} has no row in {REGISTRY_RELATIVE_PATH}")
    for path in result["stale"]:
        print(f"STALE: {REGISTRY_RELATIVE_PATH} has a row for {path}, which no longer exists")
    return 1


if __name__ == "__main__":
    sys.exit(main())
