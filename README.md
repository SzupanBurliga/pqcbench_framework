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
2. (WSL/Linux/Mac):

```bash
python3 -m venv .venv
source .venv/bin/activate
cd pqcbench-poc
pip install -r requirements.txt
# OBOWIĄZKOWE do pomiarów końcowych (SD: Prange/Lee–Brickell, MQ: Gröbner, SAT):
pip install -r requirements-sage.txt -r requirements-sat.txt
```

3. Sprawdzenie, czy działa:

```bash
python -m pytest -v
```

Wszystko ma przejść. Instalacja `requirements-sage.txt` i `requirements-sat.txt` jest
**obowiązkowa** do pomiarów końcowych: bez niej nie działają sd-prange, sd-lee-brickell-*,
mq-groebner*, mq-sat-*, a `run-config` dla SD i MQ się nie uruchomi (testy tych metod
są wtedy tylko pomijane). Przed pomiarami sprawdź `python -m pqcbench list`:
nic nie może być „niedostępne".

4. Przykład:

```bash
python -m pqcbench run --problem lwe --grid n=6,8,10,12,14 --out wyniki/pilot_lwe
```

Wyniki w `wyniki/pilot_lwe/` (`runs.csv`, `summary.csv`, `plot.png`). Bez `--out` trafiają do
`wyniki/lwe` (polecenia uruchamiaj z `pqcbench-poc/`; układ katalogu `wyniki/` opisuje
[`pqcbench-poc/README.md`](pqcbench-poc/README.md)). Historia zmian: [`CHANGELOG.md`](CHANGELOG.md).

## Każda następna sesja

```bash
cd NAZWA_REPO
source .venv/bin/activate
```