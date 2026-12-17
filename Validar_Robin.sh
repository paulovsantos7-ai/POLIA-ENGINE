#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
(cd simcore && go test -count=1 -v ./... && go test -race -count=1 ./... && go vet ./...)
make build-go
python3 scripts/robin_abi_smoke.py
(cd simcore && go test ./flight -run '^$' -bench . -benchmem -count=3)
if command -v cargo >/dev/null; then
  export LD_LIBRARY_PATH="$PWD/build${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  (cd host_renderer && cargo test --release --locked -- --test-threads=1 && cargo build --release --locked)
  echo 'ROBIN_NATIVE_BUILD_PASS; execute Jogar_Robin.sh para homologacao grafica.'
else
  echo 'GATE PENDENTE: Rust/Cargo indisponivel; renderer nao compilado.' >&2
  exit 3
fi
