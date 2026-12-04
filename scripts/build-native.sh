#!/usr/bin/env bash
# Copyright (c) 2026 beat-parkinsons contributors. All rights reserved.
# Build the native Linux MCP server. Does not index or change research unless requested.
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
compiler="${FPC:-fpc}"
build="${repo}/build/parkinsons-oracle"
refresh=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --fpc) compiler="$2"; shift 2 ;;
    --build-root) build="$2"; shift 2 ;;
    --refresh-catalog) refresh=1; shift ;;
    -h|--help)
      echo 'Usage: ./scripts/build-native.sh [--fpc PATH] [--build-root DIR] [--refresh-catalog]'
      exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
done
[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] || { echo 'This native launcher supports Linux x86_64; use build.ps1 on Windows.' >&2; exit 1; }
[[ -f "${repo}/experiments/tools/vendor/wfc/src/wfc.pas" ]] || {
  echo 'Initialize the pinned experiments/tools/vendor/wfc submodule first.' >&2; exit 1;
}
command -v "${compiler}" >/dev/null || { echo 'Install Free Pascal 3.2.2+ or set FPC.' >&2; exit 1; }
mkdir -p "${build}/native-units" "${build}/bin"
build="$(cd "${build}" && pwd)"
echo "Native compiler: $("${compiler}" -iV)"
"${compiler}" -B -Mdelphi -Sa -Cr -Co -Ci -gl \
  "-Fu${repo}/experiments/tools/parkinsons-oracle" \
  "-Fu${repo}/experiments/tools/vendor/wfc/src" \
  "-Fu${repo}/experiments/1000_see_what_sticks_food/tools" \
  "-FU${build}/native-units" "-FE${build}/bin" \
  "${repo}/experiments/tools/parkinsons-oracle/parkinsons-oracle.lpr"
if [[ "${refresh}" == 1 ]]; then
  "${build}/bin/parkinsons-oracle" index "${repo}"
fi
echo "Native MCP: ${build}/bin/parkinsons-oracle serve ${repo}"
