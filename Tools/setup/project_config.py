"""Portable documentation paths shared by setup, lifecycle tools and agents."""
import argparse
import json
import os
from pathlib import Path, PureWindowsPath
import subprocess
import sys

import project_root

CONFIG_NAME = "ai-agent-core.json"
# Convention: a *storage-location* field (paths.*) locks silently to its default
# for an existing config forever, because changing it has a migration cost the
# installer can't safely do unattended. A *behavior-toggle* field (like
# `publishable`) should check the raw on-disk JSON for literal key presence.
# If not present, ask/honor-the-flag/patch it into the existing file on the
# next install/check run. Re-running install is that field's only unattended
# touchpoint for an already-installed project.
DEFAULT_PATHS = {
    "features": "Assets/GitIgnoreAssets/Features",
    "design_documents": "Assets/GitIgnoreAssets/DesignDocuments",
    "doc_drift": "Assets/GitIgnoreAssets/DocDrift",
}
DEFAULT_DOCUMENTATION_ROOTS = ["Documentation"]
# Absent means true: an already-installed project with no publishable key keeps the doc-review
# preview's Republish button enabled, matching behavior before Backlog/0013's config gate existed.
DEFAULT_PUBLISHABLE = True
# Matches project_root.py's EXTERNALS convention: <project>/GitIgnoredExternals/<layer> (or the
# legacy GitIgnoreExternals spelling) is by design a symlink to another repo checkout entirely,
# so its resolved target intentionally lives outside the project root.
EXTERNAL_LAYER_NAMES = ("GitIgnoredExternals", "GitIgnoreExternals")


def validate_path(project, value):
    """Validate portable storage paths, including existing symlink parents."""
    if not isinstance(value, str) or not value.strip() or "\\" in value or "\0" in value:
        raise RuntimeError("documentation paths must be nonempty relative paths using / separators")
    path = Path(value)
    if path.is_absolute() or PureWindowsPath(value).drive or ".." in path.parts or path == Path("."):
        raise RuntimeError("documentation paths must be relative folders inside the project: " + value)
    root = Path(project).resolve()
    resolved = (root / path).resolve()
    layer_root = (root / path.parts[0]).resolve() if path.parts[0] in EXTERNAL_LAYER_NAMES else None
    if layer_root is None and (resolved == root or not resolved.is_relative_to(root)):
        raise RuntimeError("documentation path escapes the project: " + value)
    stop_at = layer_root if layer_root is not None else root
    for ancestor in (resolved, *resolved.parents):
        if ancestor == stop_at:
            break
        if ancestor.exists() and not ancestor.is_dir():
            raise RuntimeError("documentation path is not a directory: " + value)
    return path.as_posix()


def load_config(project):
    path = Path(project) / CONFIG_NAME
    if not path.exists():
        if path.is_symlink():
            raise RuntimeError("configuration is a dangling symlink: " + str(path))
        return {"schema_version": 1, "paths": dict(DEFAULT_PATHS, documentation_roots=list(DEFAULT_DOCUMENTATION_ROOTS)),
                "publishable": DEFAULT_PUBLISHABLE}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RuntimeError("cannot read " + str(path) + ": " + str(error)) from error
    if not isinstance(value, dict) or type(value.get("schema_version")) is not int or value["schema_version"] != 1:
        raise RuntimeError(str(path) + " requires schema_version 1")
    paths = value.get("paths")
    if not isinstance(paths, dict):
        raise RuntimeError(str(path) + " requires a paths object")
    for key in DEFAULT_PATHS:
        # A key added to DEFAULT_PATHS after this config was written is absent from its paths
        # object through no fault of the config -- fall back to that key's own default instead of
        # treating every already-installed project as broken.
        if key not in paths:
            paths[key] = DEFAULT_PATHS[key]
        validate_path(project, paths[key])
    roots = paths.get("documentation_roots")
    if not isinstance(roots, list) or not roots:
        roots = list(DEFAULT_DOCUMENTATION_ROOTS)
    paths["documentation_roots"] = [validate_path(project, root) for root in roots]
    if "publishable" in value and not isinstance(value["publishable"], bool):
        raise RuntimeError(str(path) + " requires publishable to be a boolean")
    value.setdefault("publishable", DEFAULT_PUBLISHABLE)
    return value


def is_publishable(project):
    """Whether this project's doc-review preview should offer the Republish control
    (Backlog/0013) -- false means no Confluence/Miro publishing is set up for it."""
    return load_config(project)["publishable"]


def resolve_path(project, key, override=None, environ=None):
    if key not in DEFAULT_PATHS:
        raise RuntimeError("unknown documentation path: " + key)
    environment = os.environ if environ is None else environ
    selected = override or (environment.get("SESSION_FEATURES_ROOT") if key == "features" else None)
    if selected:
        path = Path(selected)
        return (path if path.is_absolute() else Path(project) / path).resolve()
    return (Path(project) / load_config(project)["paths"][key]).resolve()


def resolve_documentation_roots(project, overrides=None):
    """Directories (not files) a drift/discovery tool should search for project documentation
    pages -- plural, unlike resolve_path's single storage folder, since a project's docs are
    often scattered (Documentation/, per-system README.md files, ...)."""
    selected = overrides or load_config(project)["paths"]["documentation_roots"]
    return [(Path(project) / Path(root)).resolve() for root in selected]


def pick_directory(project, key):
    """Native folder chooser; no GUI dependency is required for default/CLI installs."""
    title = "Choose " + key.replace("_", " ") + " folder inside this project"
    if sys.platform == "darwin":
        script = ('on run argv\ntry\nreturn POSIX path of (choose folder with prompt '
                  '(item 1 of argv) default location (POSIX file (item 2 of argv)))\n'
                  'on error number -128\nreturn ""\nend try\nend run')
        try:
            result = subprocess.run(["osascript", "-e", script, title, str(Path(project).resolve())],
                                    capture_output=True, text=True)
        except OSError as error:
            raise RuntimeError("folder picker unavailable; use --features-dir and --design-documents-dir") from error
        if result.returncode:
            raise RuntimeError("folder picker unavailable; use --features-dir and --design-documents-dir")
        selected = result.stdout.strip()
    else:
        try:
            import tkinter
            from tkinter import filedialog
            window = tkinter.Tk()
            try:
                window.withdraw()
                selected = filedialog.askdirectory(parent=window, title=title, initialdir=str(project), mustexist=True)
            finally:
                window.destroy()
        except (ImportError, RuntimeError) as error:
            raise RuntimeError("folder picker unavailable; use --features-dir and --design-documents-dir") from error
        except tkinter.TclError as error:
            raise RuntimeError("folder picker unavailable; use --features-dir and --design-documents-dir") from error
    if not selected:
        raise RuntimeError("documentation folder selection cancelled; no configuration written")
    try:
        relative = Path(selected).resolve().relative_to(Path(project).resolve()).as_posix()
    except ValueError as error:
        raise RuntimeError("choose a documentation folder inside the project") from error
    return validate_path(project, relative)


def _ask_publishable():
    print("Does this project publish its TDD/GDD/diagrams externally (Confluence/Miro) via "
          "Processes/ExternalDocPass.md?")
    while True:
        try:
            answer = input("Enable publishing for this project? [Y/n]: ").strip().lower()
        except (EOFError, KeyboardInterrupt) as error:
            raise RuntimeError("publishable selection cancelled") from error
        if answer in ("", "y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("Enter y or n.")


def prepare_install(args, project):
    """Select and validate before any installer writes. Return a pending config or None."""
    options = {"features": getattr(args, "features_dir", None),
               "design_documents": getattr(args, "design_documents_dir", None),
               "doc_drift": getattr(args, "doc_drift_dir", None)}
    documentation_roots = getattr(args, "documentation_root", None) or None
    publishable_arg = getattr(args, "publishable", None)
    path = Path(project) / CONFIG_NAME
    if path.exists() or path.is_symlink():
        config = load_config(project)
        for key, value in options.items():
            if value is not None and validate_path(project, value) != config["paths"][key]:
                raise RuntimeError(CONFIG_NAME + " already defines paths." + key + "; edit the config and migrate files explicitly")
        if documentation_roots is not None:
            validated = [validate_path(project, root) for root in documentation_roots]
            if validated != config["paths"]["documentation_roots"]:
                raise RuntimeError(CONFIG_NAME + " already defines paths.documentation_roots; edit the config and migrate files explicitly")
        # Unlike paths.*, a config written before "publishable" existed never recorded a real
        # choice -- load_config's setdefault just fills DEFAULT_PUBLISHABLE at read time. Treat
        # that as "not yet asked" rather than "already defines publishable", so re-running
        # install on an existing project (the only install-time touchpoint it has) still asks,
        # instead of silently locking every pre-existing project to the default forever.
        has_publishable_key = "publishable" in json.loads(path.read_text(encoding="utf-8")) if path.exists() else False
        if has_publishable_key:
            if publishable_arg is not None and (publishable_arg == "yes") != config["publishable"]:
                raise RuntimeError(CONFIG_NAME + " already defines publishable; edit the config directly")
            return None
        if publishable_arg is not None:
            return {"patch_publishable": publishable_arg == "yes"}
        if not args.dry_run and sys.stdin.isatty() and not getattr(args, "defaults", False):
            return {"patch_publishable": _ask_publishable()}
        return None
    paths = dict(DEFAULT_PATHS)
    for key, value in options.items():
        if value is not None:
            paths[key] = validate_path(project, value)
    paths["documentation_roots"] = [validate_path(project, root) for root in
                                     (documentation_roots or DEFAULT_DOCUMENTATION_ROOTS)]
    # documentation_roots is a list (plural search roots), not a single storage folder, so it has
    # no directory-picker prompt here -- CLI override only, defaulting silently like the others.
    interactive = not args.dry_run and sys.stdin.isatty() and not getattr(args, "defaults", False)
    for key in options:
        if not interactive or options[key] is not None:
            continue
        print("Documentation target: " + key)
        print("  1. Keep default: " + paths[key])
        print("  2. Choose a folder using the directory picker")
        while True:
            try:
                answer = input("Choose 1 or 2 [1]: ").strip()
            except (EOFError, KeyboardInterrupt) as error:
                raise RuntimeError("documentation folder selection cancelled") from error
            if answer in ("", "1"):
                break
            if answer == "2":
                paths[key] = pick_directory(project, key)
                break
            print("Enter 1 or 2.")
    for key, value in paths.items():
        if key == "documentation_roots":
            continue
        validate_path(project, value)
    if publishable_arg is not None:
        publishable = publishable_arg == "yes"
    elif interactive:
        publishable = _ask_publishable()
    else:
        publishable = DEFAULT_PUBLISHABLE
    return {"schema_version": 1, "paths": paths, "publishable": publishable}


def write_install(config, project, dry_run, log):
    if config is None:
        return
    if "patch_publishable" in config:
        value = config["patch_publishable"]
        log.append(CONFIG_NAME + ": add publishable=" + json.dumps(value) + " (a config written before this field existed)")
        if not dry_run:
            path = Path(project) / CONFIG_NAME
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                data["publishable"] = value
                path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            except OSError as error:
                raise RuntimeError("cannot update " + CONFIG_NAME + ": " + str(error)) from error
        return
    log.append(CONFIG_NAME + ": create with documentation paths " + json.dumps(config["paths"], sort_keys=True) +
               ", publishable=" + json.dumps(config["publishable"]))
    if not dry_run:
        # Exclusive creation prevents a concurrent installer from overwriting another choice.
        try:
            with (Path(project) / CONFIG_NAME).open("x", encoding="utf-8") as handle:
                json.dump(config, handle, indent=2)
                handle.write("\n")
        except OSError as error:
            raise RuntimeError("cannot create " + CONFIG_NAME + ": " + str(error)) from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help="project root; otherwise resolve the current working checkout")
    parser.add_argument("command", choices=("get",))
    parser.add_argument("key", choices=tuple(DEFAULT_PATHS))
    args = parser.parse_args()
    project = args.project or project_root.find_working_root(project_root.logical_cwd())
    if not project:
        parser.error("cannot find a project root; pass --project")
    try:
        print(resolve_path(project, args.key))
    except RuntimeError as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
