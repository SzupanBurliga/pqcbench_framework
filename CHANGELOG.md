# Changelog

## 1.0.0 (2026-12-14)

Zamrożenie kodu przed pomiarami końcowymi.

- **Cztery rodziny i 38 metod**: LWE (9: przegląd, atak pierwotny LLL / BKZ-10/20/30 / BKZ 2.0, BDD),
  SVP (10: LLL, BKZ, BKZ 2.0, enumeracja pełna i z przycinaniem, sito Gaussa),
  SD (8: przegląd, Prange, Lee–Brickell, Stern, Dumer; p = 1, 2),
  MQ (11: przegląd, FES, XL, bazy Gröbnera, hybrydy, SAT: CryptoMiniSat i CNF).
- **Runner**: osobny proces na atak z limitem czasu, wznawianie przerwanych pomiarów,
  `--jobs`, `run-config` z plikami `experiments/*.json`, wczesne przerwanie,
  `meta.json` (maszyna, biblioteki, commit), `estimate` (szacowanie czasu).
- **Wykresy porównawcze**: skuteczność, czas, pamięć, progi 50%, operacje,
  LWE vs SVP, `summary_all`.
- **Tryb interaktywny**: `python -m pqcbench interactive`.
- **`scripts/run_all.sh`**: wszystkie rodziny po kolei, log, raport porównawczy.
- **Układ wyników**: jeden katalog `wyniki/` (`lwe`, `svp`, `sd`, `mq`, `porownanie`,
  `interaktywne`); domyślne ścieżki liczone względem `pqcbench-poc/`. Wyniki wstępne
  są w historii pod tagiem `wyniki-wstepne`.
