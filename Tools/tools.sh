#!/usr/bin/env bash
# The catalog owns command routes and both help displays.
set -euo pipefail
if [[ ${BASH_SOURCE[0]} != "$0" ]]; then
    printf 'Run this script instead of sourcing it.\n' >&2
    return 2
fi
tools_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
export PYTHONDONTWRITEBYTECODE=1
if (($# == 0)); then
    python3 -B "$tools_dir/command_catalog.py" help
    exit 2
fi
case $1 in
    -h|--help|help) exec python3 -B "$tools_dir/command_catalog.py" help ;;
esac
method=$1
shift
if ! route=$(python3 -B "$tools_dir/command_catalog.py" route "$method"); then
    printf 'Unknown method: %s\n' "$method" >&2
    exit 2
fi
IFS=$'\t' read -r kind target <<< "$route"
if [[ $kind == bash ]]; then
    exec bash "$tools_dir/$target" "$@"
fi
exec "${TOOLS_PYTHON:-python3}" -B "$tools_dir/$target" "$@"
