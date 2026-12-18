"""Preview or migrate legacy output directories and record paths in ai-agent-core.json."""
import argparse
from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import stat
import tempfile

import project_config
import project_root


@contextmanager
def migration_lock(root):
    lock = root / ".ai-agent-core.migration.lock"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError as error:
        raise RuntimeError(f"migration lock exists at {lock}; check for an active migration") from error
    try:
        yield
    finally:
        lock.unlink()


def plan_moves(root, current, targets, config_path):
    sources = {key: (root / value).resolve() for key, value in current.items()}
    destinations = {key: (root / value).resolve() for key, value in targets.items()}
    moves = {}
    for key, source in sources.items():
        destination = destinations[key]
        if source == destination or not source.is_dir():
            continue
        entries = sorted(source.iterdir())
        if not entries:
            continue
        # Custom roots can contain project files or outputs shared by several targets.
        if source != root / project_config.DEFAULT_PATHS[key]:
            raise RuntimeError(f"{key} uses a custom source {source}; relocate its output and use --config-only")
        if any(path.is_relative_to(source) for other, path in sources.items() if other != key):
            raise RuntimeError(f"{source} contains another output root; relocate its output and use --config-only")
        if any(path.is_relative_to(source) for path in (*destinations.values(), config_path)):
            raise RuntimeError(f"{source} contains a requested destination or the project config")
        if not destination.is_relative_to(root):
            raise RuntimeError(f"migration destination for {key} escapes the project: {destination}")
        for entry in entries:
            target = destination / entry.name
            if (os.path.lexists(target) or target in moves
                    or any(path.is_relative_to(target) for path in (*destinations.values(), config_path))):
                raise RuntimeError(f"migration destination conflicts with another path: {target}")
            moves[target] = entry
    return moves


def publish_config(path, previous, config):
    handle = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=path.name + ".", delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            json.dump(config, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        if previous is None:
            os.link(temp, path)  # Exclusive publication if an installer has not created the file.
        else:
            if path.read_bytes() != previous:
                raise RuntimeError(f"{path} changed during migration")
            temp.chmod(stat.S_IMODE(path.stat().st_mode))
            temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def apply_moves(moves, config_path, previous, config):
    moved = []
    try:
        for target, source in moves.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            if os.path.lexists(target):
                raise RuntimeError(f"migration destination already exists: {target}")
            # Both paths are in the project. An unexpected filesystem boundary must fail
            # rather than falling back to a copy followed by a potentially partial deletion.
            source.rename(target)
            moved.append((source, target))
        publish_config(config_path, previous, config)
    except (OSError, RuntimeError) as error:
        for source, target in reversed(moved):
            try:
                if os.path.lexists(source):
                    raise FileExistsError(f"path already exists: {source}")
                target.rename(source)
            except OSError as rollback_error:
                raise RuntimeError(f"{error}; rollback stopped at {target}: {rollback_error}") from error
        raise


def migrate(root, args):
    config_path = (root / project_config.CONFIG_NAME).resolve()
    previous = config_path.read_bytes() if config_path.exists() else None
    effective = project_config.load_config(root)["paths"]
    config = json.loads(previous) if previous is not None else {"schema_version": 1, "paths": {}}
    current = {key: effective[key] for key in project_config.DEFAULT_PATHS}
    targets = {}
    for key, path in current.items():
        selected = getattr(args, key)
        targets[key] = project_config.validate_path(
            root, path if selected is None else selected, allow_project_root=True)
    if all(config["paths"].get(key) == path for key, path in targets.items()):
        print(f"{project_config.CONFIG_NAME} already records these output paths.")
        return
    moves = {} if args.config_only else plan_moves(root, current, targets, config_path)
    for key, value in targets.items():
        print(f"paths.{key}: {current[key]} -> {value}")
    for target, source in moves.items():
        print(f"Move {source.relative_to(root)} -> {target.relative_to(root)}")
    if args.apply:
        config["paths"].update(targets)
        apply_moves(moves, config_path, previous, config)
        print(f"Saved output paths in {project_config.CONFIG_NAME}.")
    else:
        print("Preview only. Add --apply to migrate.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, help="project root (default: current checkout)")
    for key in project_config.DEFAULT_PATHS:
        parser.add_argument("--" + key.replace("_", "-") + "-dir", dest=key,
                            help=f"new project-relative directory for {key.replace('_', ' ')}")
    parser.add_argument("--apply", action="store_true", help="perform the migration")
    parser.add_argument("--config-only", action="store_true", help="record paths after relocating files separately")
    args = parser.parse_args()
    project = args.project or project_root.find_working_root(project_root.logical_cwd())
    if not project or not Path(project).is_dir():
        parser.error("pass --project with an existing project directory")
    root = Path(project).resolve()
    try:
        with migration_lock(root) if args.apply else nullcontext():
            migrate(root, args)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
