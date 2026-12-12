#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  lookup.sh "<natural language query>"
  lookup.sh --index /path/to/index.json "<query>"
  lookup.sh --top-k 8 "checkpoint-resume logic"

Behavior:
  - Verifies the local Ollama embedding model is installed and reachable
    (python3 ollama_setup.py check); on failure, prints how to fix it and exits 1.
  - Defaults --index to <project root>/GitIgnoreReports/SemanticSearch/index.json, the same
    default index_build.py writes to.
  - Embeds the query and returns the top matching indexed chunks by cosine similarity, as JSON
    with source_path/chunk_id/score/excerpt per match.

This is the fallback for a concept query (not a known symbol name) that an exact
codeindex.py/usages.py/grep query comes up empty for — see Rules/CoreTags.md's [TRIM] tag and
Documentation/22_SemanticSearch.md.
EOF
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL="${OLLAMA_EMBED_MODEL:-qwen3-embedding:0.6b}"
BASE_URL="${OLLAMA_BASE_URL:-http://localhost:11434}"
INDEX_FILE=""
TOP_K=5
QUERY=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --index)
      [[ $# -ge 2 ]] || { echo "Missing value for --index" >&2; usage >&2; exit 2; }
      INDEX_FILE="$2"
      shift 2
      ;;
    --model)
      [[ $# -ge 2 ]] || { echo "Missing value for --model" >&2; usage >&2; exit 2; }
      MODEL="$2"
      shift 2
      ;;
    --base-url)
      [[ $# -ge 2 ]] || { echo "Missing value for --base-url" >&2; usage >&2; exit 2; }
      BASE_URL="$2"
      shift 2
      ;;
    --top-k)
      [[ $# -ge 2 ]] || { echo "Missing value for --top-k" >&2; usage >&2; exit 2; }
      [[ "$2" =~ ^[0-9]+$ ]] || { echo "Invalid --top-k value: $2" >&2; usage >&2; exit 2; }
      TOP_K="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      if [[ -z "$QUERY" ]]; then
        QUERY="$1"
        shift
      else
        echo "Unknown argument: $1" >&2
        usage >&2
        exit 2
      fi
      ;;
  esac
done

if [[ -z "$QUERY" ]]; then
  usage >&2
  exit 2
fi

if [[ -z "$INDEX_FILE" ]]; then
  INDEX_FILE="$(python3 -c "
import sys
sys.path.insert(0, '$SCRIPT_DIR')
import _semantic_index_engine as engine
print(engine.default_output_path())
")"
fi

if [[ ! -f "$INDEX_FILE" ]]; then
  echo "error: index file not found: $INDEX_FILE (run index_build.py first)" >&2
  exit 1
fi

if ! check_json="$(python3 "$SCRIPT_DIR/ollama_setup.py" check --model "$MODEL" --json)"; then
  error_message="$(printf '%s' "$check_json" | python3 -c "import json, sys
print(json.load(sys.stdin).get('error') or 'ollama not ready')" 2>/dev/null || printf '%s' "$check_json")"
  echo "error: $error_message" >&2
  echo "Run \`python3 $SCRIPT_DIR/ollama_setup.py install\` or point --base-url at a reachable instance." >&2
  exit 1
fi

exec python3 "$SCRIPT_DIR/_lookup_engine.py" --index "$INDEX_FILE" --model "$MODEL" --base-url "$BASE_URL" --top-k "$TOP_K" "$QUERY"
