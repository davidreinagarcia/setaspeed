#!/bin/sh
# Pruebas: un proceso por modulo (juntas chocan). Usan un atleta ficticio y una carpeta temporal.
cd "$(dirname "$0")/server" || exit 1
PY=${PY:-../.venv/bin/python}
fail=0
for t in test_*.py; do
  d=$(mktemp -d)
  out=$(REINO_CONFIG="$PWD/test_athlete.toml" REINO_DATA="$d" "$PY" -m unittest "${t%.py}" 2>&1) || { fail=1; echo "$out" | tail -30; }
  echo "${t%.py}: $(echo "$out" | tail -1)"
  rm -rf "$d"
done
exit $fail
