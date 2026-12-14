#!/usr/bin/env bash
# Pomiary końcowe: uruchamia konfiguracje z experiments/ jedna po drugiej.
#
#   scripts/run_all.sh                 # wszystkie 4 rodziny (lwe svp sd mq)
#   scripts/run_all.sh sd mq           # tylko wybrane rodziny
#   JOBS=3 OUT=/inna/sciezka scripts/run_all.sh
#   PILOT=1 OUT=/tmp/pilot scripts/run_all.sh lwe   # krótki przebieg próbny
#
# Wyniki: wyniki/lwe, wyniki/svp, wyniki/sd, wyniki/mq i wyniki/porownanie (wykresy
# między rodzinami). Skrypt sam przechodzi do katalogu pqcbench-poc/.
#
# Do uruchomienia w tle:  nohup scripts/run_all.sh > /dev/null 2>&1 &
# Log: wyniki/run_all.log (czyli $OUT/run_all.log). Przerwany pomiar wznawia to samo polecenie (runs.csv
# jest dopisywany, gotowe uruchomienia są pomijane).
#
# Zmienne: OUT (katalog wyników, domyślnie wyniki), JOBS (ile ataków naraz,
# domyślnie liczba rdzeni fizycznych - 1), PILOT=1 (tryb próbny), PYTHON.
set -u
cd "$(dirname "$0")/.."

OUT="${OUT:-wyniki}"
PYTHON="${PYTHON:-python}"
if [ -z "${JOBS:-}" ]; then
  physical=$(lscpu -p=Core,Socket 2>/dev/null | grep -v '^#' | sort -u | wc -l)
  [ "$physical" -ge 2 ] || physical=2
  JOBS=$((physical - 1))
fi
if [ -f .venv/bin/activate ] && [ -z "${VIRTUAL_ENV:-}" ]; then
  # shellcheck disable=SC1091
  . .venv/bin/activate
fi

families=("$@")
[ ${#families[@]} -gt 0 ] || families=(lwe svp sd mq)
extra=()
[ -z "${PILOT:-}" ] || extra+=(--pilot)

mkdir -p "$OUT"
LOG="$OUT/run_all.log"
log() { echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }

log "start: rodziny=${families[*]} jobs=$JOBS out=$OUT pilot=${PILOT:-0}"
failed=0
for family in "${families[@]}"; do
  config="experiments/$family.json"
  [ -f "$config" ] || { log "brak $config"; failed=1; continue; }
  log "== $family"
  if "$PYTHON" -m pqcbench run-config "$config" --out "$OUT/$family" --jobs "$JOBS" \
        "${extra[@]}" >> "$LOG" 2>&1; then
    log "== $family: koniec"
  else
    log "== $family: BŁĄD (kod $?); szczegóły wyżej w logu"
    failed=1
  fi
done

csvs=()
for family in "${families[@]}"; do
  [ -f "$OUT/$family/runs.csv" ] && csvs+=("$OUT/$family/runs.csv")
done
if [ ${#csvs[@]} -gt 0 ]; then
  log "raport: ${csvs[*]}"
  "$PYTHON" -m pqcbench report "${csvs[@]}" --out "$OUT/porownanie" >> "$LOG" 2>&1 \
    || { log "raport: BŁĄD"; failed=1; }
fi
log "koniec (kod $failed)"
exit "$failed"
