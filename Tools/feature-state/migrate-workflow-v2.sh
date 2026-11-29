#!/usr/bin/env bash
# TEMPORARY: remove when no active workflow-version-1 features remain.
set -euo pipefail
if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <project-root> <feature-name> plan|apply [--expected-fingerprint VALUE]" >&2
  exit 2
fi
core_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
project_root="$1"
feature_name="$2"
command="$3"
shift 3
if [[ "$feature_name" == */* || "$feature_name" == '.' || "$feature_name" == '..' ]]; then
  echo "Feature name must be one directory name" >&2
  exit 2
fi
features_root="$(python3 "$core_root/Tools/setup/project_config.py" --project "$project_root" get features)"
exec python3 "$core_root/Tools/feature-state/migrate_workflow_v2.py" "$command" "$features_root/$feature_name" "$@"
