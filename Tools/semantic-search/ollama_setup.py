#!/usr/bin/env python3
"""
Shared Ollama readiness check and install flow for index_build.py, lookup.sh, and the
installer's optional semantic-search step (Tools/setup/install.py).

Usage
  ollama_setup.py check [--model M] [--json]
  ollama_setup.py install [--model M] [--yes | --no]

`check` never installs anything; it only reports whether the local `ollama` CLI is on PATH,
its service answers `ollama list`, and the requested model is in that list. This checks the
*local* Ollama CLI/daemon only — a custom --base-url passed to index_build.py/lookup.sh only
changes where embed HTTP requests go, not this readiness check, matching JF's own
ollama_model_check.sh (which has the same local-only scope).

`install` is interactive by default: it prompts y/N on a tty. --yes/--no make it
non-interactive (used by the installer and by tests). On yes, it runs `brew install ollama`
(macOS/Homebrew only today) if the CLI is missing, then `ollama pull <model>`. Anywhere else
without Homebrew it prints manual install instructions and returns failure rather than guessing
at another package manager.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys

DEFAULT_MODEL = os.environ.get("OLLAMA_EMBED_MODEL", "qwen3-embedding:0.6b")
DEFAULT_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_BIN = os.environ.get("OLLAMA_BIN", "ollama")


def _run(args, timeout=10):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def installed_models():
    """Installed model names, or None when the CLI/service didn't answer."""
    result = _run([OLLAMA_BIN, "list"])
    if result is None or result.returncode != 0:
        return None
    lines = result.stdout.splitlines()[1:]  # header row
    return [line.split()[0] for line in lines if line.strip()]


def check_status(model=None, base_url=None):
    model = model or DEFAULT_MODEL
    if shutil.which(OLLAMA_BIN) is None:
        return {
            "ok": False, "cli_found": False, "service_reachable": False,
            "model": model, "installed_models": [], "error": f"'{OLLAMA_BIN}' not found on PATH",
        }
    models = installed_models()
    if models is None:
        return {
            "ok": False, "cli_found": True, "service_reachable": False,
            "model": model, "installed_models": [], "error": "ollama service unreachable (`ollama list` failed)",
        }
    if model not in models:
        return {
            "ok": False, "cli_found": True, "service_reachable": True, "model": model,
            "installed_models": models,
            "error": f"model '{model}' not installed (installed: {', '.join(models) or 'none'})",
        }
    return {"ok": True, "cli_found": True, "service_reachable": True, "model": model, "installed_models": models, "error": None}


def install(model=None, assume_yes=None, log=print):
    """Returns True once `model` is ready, False otherwise.

    assume_yes=True installs non-interactively; False declines non-interactively; None prompts
    on an interactive tty and otherwise declines without side effects (never installs silently)."""
    model = model or DEFAULT_MODEL
    status = check_status(model=model)
    if status["ok"]:
        log(f"ollama: already set up ({model} installed)")
        return True

    if assume_yes is None:
        if not sys.stdin.isatty():
            log(f"ollama: not set up ({status['error']}); pass --yes to install non-interactively")
            return False
        answer = input(
            f"Ollama (local embeddings for semantic search) is not ready: {status['error']}.\n"
            f"Install it now via Homebrew and pull {model}? [y/N]: "
        ).strip().lower()
        assume_yes = answer in ("y", "yes")

    if not assume_yes:
        log("ollama: skipped (declined)")
        return False

    if not status["cli_found"]:
        if shutil.which("brew") is None:
            log("ollama: Homebrew not found; install manually from https://ollama.com/download, then re-run")
            return False
        log("ollama: installing via `brew install ollama`...")
        result = _run(["brew", "install", "ollama"], timeout=600)
        if result is None or result.returncode != 0:
            log(f"ollama: `brew install ollama` failed: {result.stderr.strip() if result else 'timed out'}")
            return False

    log(f"ollama: pulling model {model} (this can take a while)...")
    result = _run([OLLAMA_BIN, "pull", model], timeout=1800)
    if result is None or result.returncode != 0:
        log(f"ollama: `ollama pull {model}` failed: {result.stderr.strip() if result else 'timed out'}")
        return False

    final = check_status(model=model)
    if not final["ok"]:
        log(f"ollama: still not ready after install ({final['error']})")
        return False
    log(f"ollama: ready ({model} installed)")
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    check_parser = sub.add_parser("check")
    check_parser.add_argument("--model", default=None)
    check_parser.add_argument("--base-url", default=None, help="accepted for symmetry with index_build.py/lookup.sh; not used by this local-only check")
    check_parser.add_argument("--json", action="store_true")

    install_parser = sub.add_parser("install")
    install_parser.add_argument("--model", default=None)
    group = install_parser.add_mutually_exclusive_group()
    group.add_argument("--yes", action="store_true")
    group.add_argument("--no", action="store_true")

    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    if args.command == "check":
        status = check_status(model=args.model, base_url=args.base_url)
        if args.json:
            print(json.dumps(status, indent=2))
        else:
            print(f"ollama: {'ready' if status['ok'] else status['error']}")
        return 0 if status["ok"] else 1

    assume_yes = True if args.yes else (False if args.no else None)
    ok = install(model=args.model, assume_yes=assume_yes)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
