#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
for tool in go gcc cargo; do command -v "$tool" >/dev/null || { echo "Ferramenta ausente: $tool" >&2; exit 1; }; done
# Directional assets are separate from the legacy single-view atlas.
if [[ ! -f assets/avis_directional/manifest.json || ! -f assets/avis_directional/atlas.png || ! -f assets/avis_directional/normal.png ]]; then
    echo "AVIS_DIRECTIONAL_MISSING: execute bash Gerar_Robin_360.sh" >&2
    exit 2
fi
make build-go
(cd host_renderer && cargo build --release --locked "${@}")
unset ARGUS_CASE ARGUS_OUT ARGUS_GPU_OUT CONVERGENCE CONVERGENCE_SMOKE CONVERGENCE_PROFILE_OUT GODEBUG
export PRIMA_CAUSA=1
export LD_LIBRARY_PATH="$PWD/build${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec ./host_renderer/target/release/host_renderer
