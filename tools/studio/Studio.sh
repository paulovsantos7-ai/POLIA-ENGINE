#!/usr/bin/env bash
set -e
cd "$(dirname "$(readlink -f "$0")")"
export PATH=/usr/local/go/bin:/home/linx/.cargo/bin:"$HOME/.local/bin:$PATH"
exec ./POLIGLOTA-STUDIO "$@"
