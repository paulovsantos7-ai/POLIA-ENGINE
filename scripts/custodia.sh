#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
ROOT=$PWD
MODE=${1:-audit}
case "$MODE" in check|test|smoke|audit) ;; *) echo 'Uso: check|test|smoke|audit' >&2; exit 2;; esac
OUT=$(mktemp -d "$HOME/Downloads/CUSTODIA_${MODE^^}_XXXXXX")
echo "EVIDENCIAS: $OUT"
export LD_LIBRARY_PATH="$ROOT/build${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export CARGO_NET_OFFLINE=true
# Sem mudancas de configuracao do runtime oriundas dos experimentos TERMINUS.
unset GOMAXPROCS GODEBUG CONVERGENCE CONVERGENCE_SMOKE ARGUS_CASE ARGUS_OUT ARGUS_GPU_OUT CONVERGENCE_PROFILE_OUT
check() {
  (cd simcore; go vet ./...)
  (cd host_renderer; cargo fmt --all -- --check; cargo clippy --locked --offline --all-targets -- -D warnings)
  echo CUSTODIA_CHECK_PASS
}
tests() {
  (cd simcore; go test -count=1 -v ./...; go test -race -count=1 ./...)
  (cd host_renderer; cargo test --release --locked --offline -- --nocapture --test-threads=1)
  echo CUSTODIA_TEST_PASS
}
build_rust() { (cd host_renderer; cargo build --release --locked --offline); }
smoke() {
  [[ -n ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]] || { echo 'SMOKE requer sessao grafica' >&2; return 1; }
  CONVERGENCE=1 CONVERGENCE_SMOKE=1 timeout 20s ./host_renderer/target/release/host_renderer 2>&1 | tee "$OUT/smoke.log"
  grep -q 'AVIS_FIRST_FRAME_OK' "$OUT/smoke.log"
  grep -Eq 'CONVERGENCE_SMOKE_PASS.*dropped=0([[:space:]]|$)' "$OUT/smoke.log"
  echo CUSTODIA_SMOKE_PASS
}
{
  git rev-parse HEAD | tee "$OUT/commit.txt"
  git status --porcelain | tee "$OUT/status.before.txt"
  git diff HEAD --binary > "$OUT/source.patch"
  git ls-files --cached --others --exclude-standard -z | sort -zu | xargs -0 -r sha256sum > "$OUT/source.sha256"
  { uname -a; go version; rustc -Vv; cargo -V; } > "$OUT/toolchain.txt"
  sha256sum assets/avis/{manifest.json,atlas.png,normal.png} > "$OUT/assets.sha256"
  make build-go
  case "$MODE" in
    check) check ;;
    test) tests ;;
    smoke) build_rust; smoke ;;
    audit) check; tests; build_rust; smoke ;;
  esac
  sha256sum -c "$OUT/source.sha256" > "$OUT/source.verify.txt"
  sha256sum -c "$OUT/assets.sha256"
  sha256sum build/libsimcore.so > "$OUT/binary.sha256"
  if [[ "$MODE" == audit || "$MODE" == smoke ]]; then
    sha256sum host_renderer/target/release/host_renderer >> "$OUT/binary.sha256"
  fi
  git status --porcelain > "$OUT/status.after.txt"
  cmp "$OUT/status.before.txt" "$OUT/status.after.txt"
} 2>&1 | tee "$OUT/gate.log"
(cd "$OUT"; find . -maxdepth 1 -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS; sha256sum -c SHA256SUMS)
echo "CUSTODIA_${MODE^^}_PASS"
echo "RESULTADOS: $OUT"
