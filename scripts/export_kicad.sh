#!/usr/bin/env bash
set -Eeuo pipefail

root="${1:-generated}"
shift || true
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repository_root="$(cd -- "${script_dir}/.." && pwd)"

python "${repository_root}/panelgen.py" export-gerbers --root "$root" "$@"
