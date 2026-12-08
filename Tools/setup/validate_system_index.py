#!/usr/bin/env python3
"""Cross-checks a host project's system boundaries (one per .asmdef subassembly -- the one
explicit convention in Rules/ArchitecturalPrinciples.md) against its SystemIndex.md router, so a
missing entry fails loud instead of staying a silent routing gap (Backlog 0003). Also
structurally validates ai-agent-core.json against Tools/setup/project.schema.json.

Usage:
    python3 Tools/setup/validate_system_index.py [--project DIR]

Exits 0 when there is nothing to report (no ai-agent-core.json issues, and either no host layer,
no systems, or every system is cross-checked). Exits 1 and names every schema violation / missing
entry otherwise.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

import project_root

SCHEMA_RELATIVE_PATH = "Tools/setup/project.schema.json"
CONFIG_NAME = "ai-agent-core.json"
EXTERNALS_NAMES = ("GitIgnoredExternals", "GitIgnoreExternals")
HOST_NAME = "AIMetaData"
# Directories pruned from the .asmdef scan outright: VCS metadata, Unity's own working/build
# directories, vendored/third-party code (Assets/Plugins/ is Unity's own convention for this --
# confirmed against a real project: every JamCity.*/Disney.RainbowCore.*/Febucci.*/etc. asmdef
# this check initially flagged as a false "missing entry" lived under Assets/Plugins/), cached
# third-party packages, and both externals-layer directory names (the vendored core and any
# sibling tool layer aren't this host project's own systems).
DEFAULT_EXCLUDE_DIR_NAMES = {
    "Library", "Temp", "Obj", "obj", "bin", "Logs", "UserSettings", "node_modules", "PackageCache",
    "Plugins",
} | set(EXTERNALS_NAMES)
# A .asmdef named MySystem.Tests.asmdef or MySystem.Editor.asmdef is a companion assembly of
# MySystem, not a system of its own (Rules/ArchitecturalPrinciples.md:279-284).
COMPANION_SUFFIXES = (".EditorTests", ".Editor", ".Tests")


def _this_repo_root():
    # Tools/setup/validate_system_index.py -> Tools/setup -> Tools -> repo root
    return Path(__file__).resolve().parents[2]


# -------------------------------------------------------------------------------------------
# Minimal JSON-Schema-subset interpreter -- only the keywords project.schema.json uses, so the
# schema file and this check cannot silently drift apart. Not a general-purpose implementation.

def _type_ok(value, type_name):
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    return True


def validate_against_schema(instance, schema, path="$"):
    """Returns a list of human-readable violation strings; empty when `instance` conforms."""
    if "const" in schema:
        return [] if instance == schema["const"] else [f"{path}: expected {schema['const']!r}, got {instance!r}"]
    if "type" in schema and not _type_ok(instance, schema["type"]):
        return [f"{path}: expected type {schema['type']}, got {type(instance).__name__}"]
    errors = []
    if "minLength" in schema and isinstance(instance, str) and len(instance) < schema["minLength"]:
        errors.append(f"{path}: must be at least {schema['minLength']} characters")
    if isinstance(instance, dict):
        for key in schema.get("required", ()):
            if key not in instance:
                errors.append(f"{path}.{key}: required property missing")
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in properties:
                errors.extend(validate_against_schema(value, properties[key], f"{path}.{key}"))
            elif additional is False:
                errors.append(f"{path}.{key}: additional property not allowed")
            elif isinstance(additional, dict):
                errors.extend(validate_against_schema(value, additional, f"{path}.{key}"))
    elif isinstance(instance, list) and "items" in schema:
        for index, item in enumerate(instance):
            errors.extend(validate_against_schema(item, schema["items"], f"{path}[{index}]"))
    return errors


def load_schema(repo_root=None):
    path = Path(repo_root or _this_repo_root()) / SCHEMA_RELATIVE_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def load_raw_config(project_dir):
    """Returns (config, path). config is None when ai-agent-core.json is absent -- not an error,
    matching project_config.load_config's own default-when-absent behaviour."""
    path = Path(project_dir) / CONFIG_NAME
    if not path.is_file():
        return None, path
    try:
        return json.loads(path.read_text(encoding="utf-8")), path
    except (OSError, ValueError) as error:
        raise RuntimeError(f"cannot read {path}: {error}") from error


# -------------------------------------------------------------------------------------------
# Host-layer / SystemIndex.md location -- same precedence Tools/setup/install.py already
# establishes for host metadata: the externals layer first, then the two in-project locations.

def find_host_system_index(project_dir, override=None):
    project_dir = Path(project_dir)
    if override:
        candidate = (project_dir / override).resolve()
        return candidate if candidate.is_file() else None
    for externals_name in EXTERNALS_NAMES:
        candidate = project_dir / externals_name / HOST_NAME / "SystemIndex.md"
        if candidate.is_file():
            return candidate
    for candidate in (project_dir / "Documentation" / HOST_NAME / "SystemIndex.md",
                      project_dir / HOST_NAME / "SystemIndex.md"):
        if candidate.is_file():
            return candidate
    return None


# -------------------------------------------------------------------------------------------
# System discovery: one name per .asmdef subassembly, pruning build/vendor directories outright.

def system_name_for(asmdef_file_name):
    name = Path(asmdef_file_name).stem
    for suffix in COMPANION_SUFFIXES:
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


def discover_systems(scan_root, extra_exclude_names=()):
    exclude_names = DEFAULT_EXCLUDE_DIR_NAMES | set(extra_exclude_names)
    names = set()
    for current_dir, dir_names, file_names in os.walk(scan_root):
        dir_names[:] = [d for d in dir_names if d not in exclude_names and not d.startswith(".")]
        for file_name in file_names:
            if file_name.endswith(".asmdef"):
                names.add(system_name_for(file_name))
    return sorted(names)


# -------------------------------------------------------------------------------------------
# Cross-check: a system "has a SystemIndex.md entry" when the router's text names it, either as
# a Systems/<Name> path reference or a [[Name]] wikilink (both styles are used across this repo's
# own rule/process files).

def missing_entries(systems, system_index_text):
    missing = []
    for name in systems:
        pattern = re.compile(r"Systems/" + re.escape(name) + r"(\.md)?\b|\[\[" + re.escape(name) + r"(\|[^\]]*)?\]\]")
        if not pattern.search(system_index_text):
            missing.append(name)
    return missing


# -------------------------------------------------------------------------------------------

def check(project_dir, repo_root=None):
    """Pure check: no printing, no sys.exit, so the CLI and the session-start hook can share it.

    Returns {"schema_errors": [...], "systems_checked": int, "missing": [...], "status": str,
    "system_index_path": str|None}. status is one of: "disabled", "no-host-layer",
    "no-systems", "ok", "gap"."""
    project_dir = Path(project_dir)
    schema = load_schema(repo_root)
    config, _ = load_raw_config(project_dir)
    schema_errors = validate_against_schema(config, schema) if config is not None else []

    raw_systems = (config or {}).get("systems") if not schema_errors else None
    systems_config = raw_systems if isinstance(raw_systems, dict) else {}

    if systems_config.get("enabled") is False:
        return {"schema_errors": schema_errors, "systems_checked": 0, "missing": [],
                "status": "disabled", "system_index_path": None}

    system_index_path = find_host_system_index(project_dir, systems_config.get("index"))
    if system_index_path is None:
        return {"schema_errors": schema_errors, "systems_checked": 0, "missing": [],
                "status": "no-host-layer", "system_index_path": None}

    systems_dir = systems_config.get("systems_dir")
    scan_root = (project_dir / systems_dir) if isinstance(systems_dir, str) and systems_dir else project_dir
    extra_exclude = systems_config.get("exclude")
    extra_exclude = tuple(extra_exclude) if isinstance(extra_exclude, list) else ()
    systems = discover_systems(scan_root, extra_exclude) if scan_root.is_dir() else []
    if not systems:
        return {"schema_errors": schema_errors, "systems_checked": 0, "missing": [],
                "status": "no-systems", "system_index_path": str(system_index_path)}

    text = system_index_path.read_text(encoding="utf-8")
    missing = missing_entries(systems, text)
    return {"schema_errors": schema_errors, "systems_checked": len(systems), "missing": missing,
            "status": "ok" if not missing else "gap", "system_index_path": str(system_index_path)}


def format_report(result):
    lines = []
    for error in result["schema_errors"]:
        lines.append(f"SCHEMA: {CONFIG_NAME} {error}")
    for name in result["missing"]:
        lines.append(f"MISSING: system {name} has no SystemIndex.md entry ({result['system_index_path']})")
    if lines:
        return lines
    if result["status"] == "disabled":
        return ["system-index validation is disabled for this project (systems.enabled: false)"]
    if result["status"] == "no-host-layer":
        return ["no host SystemIndex.md found -- standalone project, nothing to cross-check"]
    if result["status"] == "no-systems":
        return ["no system (.asmdef) boundaries found -- nothing to cross-check"]
    return [f"SystemIndex.md is in sync: {result['systems_checked']} system(s) cross-checked, 0 gaps"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", default=None, help="project root; otherwise this checkout's working root")
    args = parser.parse_args()

    project_dir = args.project or project_root.find_working_root(project_root.logical_cwd())
    if not project_dir:
        parser.error("cannot find a project root; pass --project")
    try:
        result = check(project_dir)
    except RuntimeError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for line in format_report(result):
        print(line)
    return 1 if (result["schema_errors"] or result["missing"]) else 0


if __name__ == "__main__":
    sys.exit(main())
