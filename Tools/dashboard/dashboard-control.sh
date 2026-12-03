#!/bin/bash
set -euo pipefail
exec python3 -B "$(dirname "$0")/dashboard_control.py" "$@"
