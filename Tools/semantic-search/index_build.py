#!/usr/bin/env python3
"""
Build (or incrementally refresh) a local semantic-search index: embeds source files with a
local Ollama model and writes ranked-lookup-ready chunks to a JSON index file. See
_semantic_index_engine.py for the index format and Documentation/22_SemanticSearch.md for usage.

Usage
  index_build.py Rules Processes Documentation Skills Tools
  index_build.py --output /tmp/index.json --incremental Rules Processes
  index_build.py --include-suffix .yaml --exclude-dir fixtures Tools

Requires a reachable local Ollama with the embedding model installed — check first with
`python3 ollama_setup.py check`; `python3 ollama_setup.py install` can set it up.
"""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _semantic_index_engine as engine  # noqa: E402
import ollama_setup  # noqa: E402

DEFAULT_MODEL = os.environ.get("OLLAMA_EMBED_MODEL", "qwen3-embedding:0.6b")
DEFAULT_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", default=None, help="index file to write (default: <project root>/GitIgnoreReports/SemanticSearch/index.json)")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--chunk-chars", type=int, default=1200)
    parser.add_argument("--max-files", type=int, default=20000)
    parser.add_argument("--max-total-chunks", type=int, default=50000)
    parser.add_argument("--incremental", action="store_true", help="reuse chunks/embeddings for files whose content hash is unchanged")
    parser.add_argument("--clear-default-suffixes", action="store_true", help="drop the .md/.py/.sh defaults; use only --include-suffix")
    parser.add_argument("--include-suffix", action="append", default=[])
    parser.add_argument("--exclude-dir", action="append", default=[])
    parser.add_argument("--skip-ollama-check", action="store_true", help="for tests: skip the readiness pre-flight")
    parser.add_argument("source_paths", nargs="+")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    base_url = args.base_url.rstrip("/")

    if not args.skip_ollama_check:
        status = ollama_setup.check_status(model=args.model, base_url=base_url)
        if not status["ok"]:
            print(
                f"error: cannot build the index because Ollama is not ready for model "
                f"'{args.model}' at {base_url} ({status['error']}). Run "
                f"`python3 {Path(__file__).with_name('ollama_setup.py')} install` or point "
                f"--base-url at a reachable instance.",
                file=sys.stderr,
            )
            return 1

    allowed_suffixes = engine.collect_allowed_suffixes(args.clear_default_suffixes, args.include_suffix)
    output_file = Path(args.output) if args.output else engine.default_output_path()
    source_paths = [Path(path) for path in args.source_paths]

    try:
        stats = engine.build_index(
            source_paths=source_paths,
            output_file=output_file,
            model=args.model,
            base_url=base_url,
            chunk_chars=args.chunk_chars,
            max_files=args.max_files,
            max_total_chunks=args.max_total_chunks,
            incremental=args.incremental,
            allowed_suffixes=allowed_suffixes,
            exclude_dirs=args.exclude_dir,
        )
    except engine.EngineError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
