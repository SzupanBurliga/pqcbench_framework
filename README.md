# README — pqcbench

## Co to jest
Benchmark metod kryptoanalizy postkwantowej: cztery rodziny problemów (LWE, SVP,
SD, MQ), kilkanaście metod ataku, testy, wykresy porównawcze i konfiguracje
pomiarów w chmurze. Kod i pełna dokumentacja (lista metod, pomiary końcowe,
wykresy) są w [`pqcbench-poc/README.md`](pqcbench-poc/README.md); poniżej
szybki start.

## Jak odpalić

1. **Windows?** Musisz mieć WSL2 — fpylll nie działa na czystym
   Windowsie. `wsl --install` w PowerShellu jako admin, restart, dalej
   pracujesz w WSL.
   Mac/Linux — bez problemu
3. (WSL/Linux/Mac):

```bash
python3 -m venv .venv
source .venv/bin/activate
cd pqcbench-poc
pip install -r requirements.txt
# opcjonalnie (SD: Prange/Lee–Brickell, MQ: Gröbner, SAT):
pip install -r requirements-sage.txt -r requirements-sat.txt
```

4. Sprawdzenie, czy działa:

```bash
python -m pytest -v
```

Wszystko ma przejść (testy metod wymagających SageMath / pycryptosat są pomijane,
gdy biblioteki brak).

5. Przykład:

```bash
python -m pqcbench run --problem lwe --grid n=6,8,10,12,14 --out results
```

Wyniki w `results/` (`runs.csv`, `summary.csv`, `plot.png`).

## Każda następna sesja

```bash
cd NAZWA_REPO
source .venv/bin/activate
```