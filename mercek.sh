#!/bin/sh
# Mercek'i kendi klasöründeki ortamla çalıştırır.
kok=$(dirname "$(readlink -f "$0")")
cd "$kok" || exit 1
export PYTHONNOUSERSITE=1
exec "$kok/.venv/bin/python" -m mercek "$@"
