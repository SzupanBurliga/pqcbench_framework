# pqcbench: benchmark metod kryptoanalizy postkwantowej (PoC)

Framework do porównywania metod kryptoanalizy postkwantowej na czterech rodzinach
problemów: **LWE**, **SVP** (kraty), **SD** (dekodowanie syndromu) i **MQ** (układy
równań kwadratowych). Każda rodzina ma kilka metod ataku z jednym wspólnym
interfejsem; runner mierzy czas, pamięć, liczbę operacji i skuteczność, a `report`
rysuje wykresy porównawcze. Lista wszystkich metod jest w sekcji
[Wszystkie metody](#wszystkie-metody), pomiary w większej skali (jedna maszyna
w chmurze) opisuje [Pomiary końcowe w chmurze](#pomiary-końcowe-w-chmurze),
a wykresy [Wykresy i raport](#wykresy-i-raport).

Problem SVP opisuje sekcja [Problem SVP](#problem-svp), dekodowanie syndromu
sekcja [Problem SD](#problem-sd-dekodowanie-syndromu).

## Wszystkie metody

Pełna lista (`python -m pqcbench list` pokazuje ją z jednostkami liczników).
Kolumna „Licznik" to jednostka `ops_unit`: operacje można porównywać tylko
między metodami z tą samą jednostką (zob. wykresy `*_ops.png`).

### LWE (`problems/lwe.py`)

| Metoda | Co robi | Licznik operacji |
| --- | --- | --- |
| `lwe-bruteforce` | sprawdza wszystkie sekrety z {-1, 0, 1}^n (punkt odniesienia) | sprawdzeni kandydaci |
| `lwe-primal-lll` | atak pierwotny: osadzenie Kannana + LLL | zamiany wektorów w LLL |
| `lwe-primal-bkz10/20/30` | atak pierwotny: osadzenie Kannana + klasyczne BKZ z blokiem 10/20/30 | węzły enumeracji w BKZ |
| `lwe-primal-bkz2-20/30` | **nowe**: atak pierwotny z progresywnym BKZ 2.0 (przycinanie, preprocessing, auto-abort; bloki 10, 20, 30) | węzły enumeracji w BKZ |
| `lwe-bdd-lll`, `lwe-bdd-bkz20` | **nowe**: BDD, krata q-arna wymiaru m po LLL / BKZ-20, najbliższa płaszczyzna Babaia i odczyt sekretu z różnicy b − Bv | zamiany wektorów w LLL / węzły enumeracji w BKZ |

### SVP (`problems/svp.py`)

| Metoda | Co robi | Licznik operacji |
| --- | --- | --- |
| `svp-lll` | LLL, zwraca najkrótszy wiersz bazy | zamiany wektorów w LLL |
| `svp-bkz10/20/30` | LLL + klasyczne BKZ z blokiem 10/20/30 | węzły enumeracji w BKZ |
| `svp-bkz2-20/30` | **nowe**: progresywne BKZ 2.0 (ten sam algorytm co `lwe-primal-bkz2-*`) | węzły enumeracji w BKZ |
| `svp-enum` | pełna enumeracja po LLL (dokładna, punkt odniesienia) | węzły enumeracji |
| `svp-enum-bkz20` | pełna enumeracja po BKZ-20, promień 1.05·GH | węzły enumeracji (z BKZ) |
| `svp-enum-pruned` | enumeracja z przycinaniem po BKZ-20 (p ≈ 0.9) | węzły enumeracji (z BKZ) |
| `svp-gauss-sieve` | **nowe**: sito Gaussa w numpy (próbnik Kleina, lista parami zredukowana); limit pamięci listy 1 GiB, po jego osiągnięciu zwraca najkrótszy dotychczasowy wektor (porażka zamiast OOM) | redukcje par wektorów |

### SD (`problems/sd.py`)

| Metoda | Co robi | Licznik operacji |
| --- | --- | --- |
| `sd-bruteforce` | sprawdza wszystkie wektory wagi t | sprawdzeni kandydaci |
| `sd-prange` | ISD: zero błędów w zbiorze informacyjnym (Sage) | iteracje ISD |
| `sd-lee-brickell-p1/p2` | ISD: do 1 / 2 błędów w zbiorze informacyjnym (Sage) | iteracje ISD |
| `sd-stern-p1/p2` | **nowe**: algorytm Sterna, zbiór informacyjny w dwóch połowach, p błędów w każdej, kolizje na ℓ bitach (tablica); czysty numpy | iteracje ISD |
| `sd-dumer-p1/p2` | **nowe**: algorytm Dumera, jak Stern, ale zbiór informacyjny rozszerzony do k + ℓ pozycji, a kolizje liczone na ℓ dodatkowych wierszach; czysty numpy | iteracje ISD |

W metodach `-p1/-p2` ℓ ≈ log₂ C(k/2, p). Licznik to liczba losowań zbioru pozycji
(także odrzuconych, gdy macierz była osobliwa), tak samo jak w ISD z Sage.

### MQ (`problems/mq.py`, domyślnie GF(2))

| Metoda | Co robi | Licznik operacji |
| --- | --- | --- |
| `mq-bruteforce` | sprawdza wszystkie przypisania | sprawdzeni kandydaci |
| `mq-groebner`, `-slimgb`, `-brial` | baza Gröbnera (Singular: domyślna / slimgb; BRiAl) | wielomiany w bazie Gröbnera |
| `mq-groebner-hybrid-g1/g2/g3` | zgadnięcie g zmiennych + baza Gröbnera | przebadane zgadnięcia |
| `mq-sat-cms`, `mq-sat-cnf` | SAT (CryptoMiniSat) | klauzule w instancji SAT |
| `mq-fes` | **nowe**: przeszukiwanie z kodem Graya (Bouillaguet i in.): wartości układu aktualizowane pochodnymi, równania upakowane w słowa 64-bitowe, 2^14 przypisań w jednym kroku numpy; tylko q = 2 | sprawdzeni kandydaci (jak `mq-bruteforce`) |
| `mq-xl` | **nowe**: XL nad GF(2): mnożenie równań przez jednomiany do stopnia D, linearyzacja, eliminacja Gaussa na macierzy bitowej (uint64) z limitem pamięci 2 GiB; tylko q = 2 | operacje wierszowe w eliminacji |

## Wymagania

- Linux, macOS albo Windows z WSL2 (fpylll nie ma wersji na czysty Windows)
- Python 3.10 lub nowszy

## Instalacja

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Dla pomiarów końcowych **obowiązkowa** jest też instalacja SageMatha z pip
(`requirements-sage.txt`) i CryptoMiniSata (`requirements-sat.txt`). Bez nich nie działają
`sd-prange`, `sd-lee-brickell-*`, `mq-groebner*` i `mq-sat-*`, a `run-config` dla SD i MQ
się nie uruchomi (metody są wtedy „niedostępne"). Z pełną instalacją Sage też powinno
działać, ale tego nie testowaliśmy.

```bash
pip install -r requirements-sage.txt -r requirements-sat.txt
python -m pqcbench list      # przed pomiarami: nic nie może być „niedostępne"
```

Wszystkie polecenia uruchamia się z katalogu `pqcbench-poc/`. Domyślne ścieżki wyników
liczone są względem tego katalogu (nie bieżącego), więc nie trzeba pamiętać o `--out`.

## Wyniki: układ katalogu `wyniki/`

```
wyniki/
  lwe/          # python -m pqcbench run-config experiments/lwe.json
  svp/
  sd/
  mq/
  porownanie/   # report z kilku rodzin (wykresy LWE vs SVP, summary_all)
  interaktywne/ # tryb interaktywny (nie trafia do repo)
  run_all.log   # log scripts/run_all.sh
```

- `run` i `run-config` bez `--out` zapisują do `wyniki/<problem>` (np. `wyniki/lwe`);
  `--out` nadpisuje domyślną ścieżkę.
- `report` z kilku plików `runs.csv` bez `--out` zapisuje do `wyniki/porownanie`.
- Wyniki końcowe (`wyniki/lwe`, `svp`, `sd`, `mq`, `porownanie`) mają trafić do repo.
  Ignorowane przez git: `wyniki/interaktywne/`, `wyniki/pilot*/`, `results/` i stare
  nazwy `wyniki_*/`. Do prób i eksperymentów używaj `--out wyniki/pilot_<nazwa>`, żeby nie
  mieszać ich z wynikami końcowymi.
- **Wyniki wstępne** (prezentacja częściowa 7.12 i raport postępów; pomiary na kodzie sprzed
  zamrożenia) są w historii repo pod tagiem `wyniki-wstepne`
  (`git checkout wyniki-wstepne`, katalogi `wyniki_7xii`, `wyniki_v2`, `wyniki_svp`,
  `wyniki_sd`, `wyniki_mq_5x5`; przechodzą przez `python -m pqcbench report`).

## Wersja i zamrożenie kodu

- Pomiary końcowe robimy na tagu `v1.0`.
- Commit zapisuje się w `meta.json` każdego pomiaru (razem z informacją, czy drzewo było brudne).
- Po zamrożeniu do `main` wchodzą tylko poprawki błędów, przez PR; każda podbija wersję
  do `v1.0.x` (`pyproject.toml`, `pqcbench/__init__.py`) z krótkim opisem w [`CHANGELOG.md`](../CHANGELOG.md).

## Jak przetestować

### 1. Testy automatyczne (ok. 1 minuta)

```bash
python -m pytest -v
```

Bez SageMath i pycryptosat testy ich metod są pomijane (`skipped`), reszta przechodzi; z `requirements-sage.txt` i `requirements-sat.txt` przechodzi wszystko. Testy sprawdzają generatory
instancji, weryfikację rozwiązań, każdy atak, limit czasu, zapis CSV,
podsumowanie, wykresy i powtarzalność wyników.

### 2. Lista dostępnych problemów i ataków

```bash
python -m pqcbench list
```

### Tryb interaktywny

Menu w terminalu: sam wybierasz rodzinę i metody, a po pomiarze wykresy powstają od razu.

```bash
cd pqcbench-poc
source .venv/bin/activate
python -m pqcbench interactive
```

Jak tego używać:

1. **Rodzina**: naciśnij jeden klawisz z numerem (np. `2`). Nie trzeba Entera, od razu przechodzi dalej.
2. **Metody**: lista z polami `[x]`. Klawisz z numerem lub literą przy metodzie
   przełącza jej zaznaczenie, `a` zaznacza wszystkie, `n` żadną, **Enter** zatwierdza.
3. **Parametry**: rozmiary `n` (po przecinku), liczba instancji, powtórzeń i limit
   czasu. Tu wpisujesz wartość i zatwierdzasz **Enterem**; sam Enter bierze wartość
   domyślną z nawiasu (małe rozmiary, 2 × 2, 30 s: kilka minut). Na końcu Enter
   rozpoczyna pomiar.
4. Na ekranie widać postęp (`[12/40] lwe-primal-lll n=20 ... sukces`), a na koniec
   ścieżkę do wyników. Ctrl-C przerywa w dowolnym momencie.

Wyniki trafiają do `wyniki/interaktywne/<rodzina>_<data>/`:
`runs.csv`, `summary.csv`, `plot.png`, `resources.png`, `figures/` (skuteczność, czas,
pamięć, progi 50%, operacje) i `summary_all.md`. Folder otworzysz w WSL poleceniem
`explorer.exe wyniki/interaktywne`. Metody z SageMath / pycryptosat są w menu tylko
po zainstalowaniu tych bibliotek (`pip install -r requirements-sage.txt -r requirements-sat.txt`).
Kolory wyłącza zmienna `NO_COLOR=1`.

### 3. Szybki eksperyment (ok. 30 sekund)

Wszystkie metody LWE na małych instancjach (`--instances 2`, `--repetitions 5`, limit 30 s):

```bash
python -m pqcbench run --problem lwe --grid n=6,8,10,12,14 --out wyniki/pilot_lwe
```

### 4. Eksperyment na większych instancjach (ok. 2 minuty)

Tylko metody kratowe; wyniki dopisują się do tego samego pliku:

```bash
python -m pqcbench run --problem lwe --grid n=20,30,40,50,60 \
    --attacks lwe-primal-lll lwe-primal-bkz20 --timeout 60 --out wyniki/pilot_lwe
```

### 5. Wyniki

W katalogu wyników (`wyniki/pilot_lwe/`, a bez `--out` `wyniki/lwe/`) powstają m.in. trzy pliki (oraz `meta.json` i podkatalog `figures/`, zob. [Wykresy i raport](#wykresy-i-raport)):

- `runs.csv`: jeden wiersz na każde uruchomienie ataku
- `summary.csv`: statystyki dla każdej pary (atak, rozmiar)
- `plot.png`: mediana czasu i skuteczność w funkcji `n` (dla SVP także
  współczynnik aproksymacji ||v|| / λ₁)
- `resources.png`: zużycie zasobów w funkcji `n`: mediana czasu CPU,
  przyrost pamięci ataku i liczba operacji

Podsumowanie i wykres można odtworzyć z istniejących danych:

```bash
python -m pqcbench report wyniki/pilot_lwe/runs.csv
```

Gotowe wyniki z uruchomienia referencyjnego są w `example_results/`.

### Czego się spodziewać

- Czas ataku wyczerpującego rośnie około 9 razy przy każdym zwiększeniu `n` o 2.
- LLL odzyskuje sekret do `n = 30`, przy `n = 40` tylko czasami, od `n = 50` wcale.
- BKZ z blokiem 20 działa do `n = 40-50` i przestaje przy `n = 60`.

### Wyniki wstępne LWE (prezentacja 7.12)

Pomiar na kodzie sprzed zamrożenia; surowe dane i wykresy są pod tagiem `wyniki-wstepne` (`wyniki_7xii/`).
5 instancji × 5 powtórzeń na rozmiar, limit 60 s, q = 97, η = 2, m = 2n.
W komórce: mediana czasu zegarowego · skuteczność.

| n | `lwe-primal-lll` | `lwe-primal-bkz10` | `lwe-primal-bkz20` | `lwe-primal-bkz30` |
| --- | --- | --- | --- | --- |
| 30 | 0.31 s · 100% | 0.63 s · 100% | 0.90 s · 100% | 1.8 s · 100% |
| 40 | 0.58 s · 20% | 1.3 s · 100% | 1.8 s · 100% | 3.5 s · 100% |
| 50 | 0.87 s · 0% | 2.5 s · 20% | 3.0 s · 64% | 6.8 s · 100% |
| 60 | 1.1 s · 0% | 3.0 s · 0% | 4.4 s · 8% | 8.4 s · 20% |

`lwe-bruteforce` sprawdzono tylko do n = 16 (mediana 20 s, 100% skuteczności).

## Opcje polecenia `run`

Polecenia: `list`, `run`, `run-config` (pomiar z pliku JSON), `estimate` (szacowanie czasu), `report`.
`run` także wznawia: wiersze już obecne w `runs.csv` (atak, rozmiar, instancja,
powtórzenie, ziarno) są pomijane.

| Opcja | Znaczenie | Domyślnie |
| --- | --- | --- |
| `--problem` | rodzina problemów | wymagane |
| `--grid` | parametry instancji, np. `n=6,8,10 q=97 eta=2` | wymagane |
| `--attacks` | lista metod | wszystkie dla problemu |
| `--instances` | liczba losowych instancji na zestaw parametrów | 2 |
| `--repetitions` | liczba powtórzeń na instancję (każde z inną kolejnością danych) | 5 |
| `--timeout` | limit czasu jednego uruchomienia w sekundach | 30 |
| `--seed` | ziarno eksperymentu | 1 |
| `--out` | katalog na wyniki | `wyniki/<problem>` |
| `--jobs` | ile ataków naraz (osobne procesy; czasy mogą być zawyżone) | 1 |
| `--no-resume` | nie pomijaj uruchomień, które już są w `runs.csv` | wznawia |

Parametry LWE: `n` (wymiar sekretu), `m` (liczba próbek, domyślnie `2n`),
`q` (moduł, domyślnie 97), `eta` (ograniczenie błędu, domyślnie 2).

Osobno: `python -m pqcbench run-config experiments/<rodzina>.json [--out <katalog>] [--jobs N] [--pilot]`
(zob. [Pomiary końcowe](#pomiary-końcowe-w-chmurze)).

## Kolumny w `runs.csv`

| Kolumna | Znaczenie |
| --- | --- |
| `problem`, `attack`, `size`, `params` | co i na czym uruchomiono |
| `instance`, `instance_seed`, `repetition` | która instancja i które powtórzenie |
| `status` | `ok`, `timeout` albo `error` |
| `success` | czy atak zwrócił poprawne rozwiązanie |
| `wall_time_s`, `cpu_time_s` | czas zegarowy i czas procesora samego ataku |
| `mem_peak_kb` | o ile atak podniósł zużycie pamięci procesu |
| `rss_peak_kb` | szczytowe zużycie pamięci całego procesu |
| `ops`, `ops_unit` | liczba operacji i co dokładnie jest liczone |
| `quality` | opcjonalna jakość rozwiązania (`Problem.quality`); SVP: ‖v‖ / λ₁, inne problemy: puste |

## Pomiary końcowe w chmurze

Konfiguracje są w `experiments/` (po jednej na rodzinę: `lwe.json`, `svp.json`,
`sd.json`, `mq.json`). Każda zawiera listę metod podzieloną na grupy (osobne
siatki rozmiarów dla metod szybkich i wolnych), liczbę instancji i powtórzeń,
limit czasu i ziarno. Domyślna skala końcowa to **10 instancji × 10 powtórzeń,
limit 300 s na uruchomienie**; grupy wolnych metod (przegląd, enumeracja,
algebraiczne, ISD) mają 2–3 powtórzenia, żeby zmieścić się w czasie (liczba instancji
zostaje 10, to ona daje niezależne próbki).

```bash
python -m pqcbench run-config experiments/lwe.json --jobs 3                # -> wyniki/lwe
```

### Instalacja na czystym Ubuntu (22.04 / 24.04)

```bash
sudo apt update && sudo apt install -y git python3 python3-venv python3-dev build-essential
git clone https://github.com/SzupanBurliga/pqcbench_framework.git
cd pqcbench_framework/pqcbench-poc
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-sage.txt -r requirements-sat.txt   # sage i sat: obowiązkowe
python -m pytest -q                       # ok. 1 minuty, wszystko ma przejść
python -m pqcbench list                   # sprawdź, że nic nie jest "niedostępne"
```

Wheel fpylll i passagemath mają gotowe pliki dla Linuksa x86-64 i Pythona 3.10–3.12,
więc kompilator nie powinien być potrzebny, ale jest bezpieczniej go mieć.

### Uruchomienie w tle

```bash
# krótki przebieg próbny wszystkich rodzin (kilkanaście minut): 2 inst. x 2 powt., limit 30 s
PILOT=1 OUT=/tmp/pilot scripts/run_all.sh

# pomiar końcowy w tle; przeżyje zamknięcie SSH
nohup scripts/run_all.sh > /dev/null 2>&1 &
# albo w tmux:  tmux new -s pqc  'scripts/run_all.sh'
# jedna rodzina:  scripts/run_all.sh sd
```

`scripts/run_all.sh` uruchamia rodziny po kolei (`lwe svp sd mq`), zapisuje wyniki
w `wyniki/<rodzina>/` (zmienna `OUT`, domyślnie `wyniki`), log w `wyniki/run_all.log`,
a na końcu robi raport porównawczy w `wyniki/porownanie/`.
`JOBS` ustawia liczbę równoległych ataków (domyślnie rdzenie fizyczne − 1).

**Postęp:**

```bash
tail -f wyniki/run_all.log                    # bieżące uruchomienia
wc -l wyniki/*/runs.csv                       # liczba zakończonych uruchomień
python -m pqcbench report wyniki/lwe/runs.csv # wykresy z tego, co już jest
```

**Wznowienie po przerwaniu** (restart maszyny, `kill`, przekroczony czas): uruchom
to samo polecenie jeszcze raz. Uruchomienia, które już są w `runs.csv`
(atak, rozmiar, instancja, powtórzenie, ziarno), są pomijane, więc nic się nie
dubluje. Uwaga: wiersz zapisany z błędem (`status=error`) też uchodzi za wykonany;
żeby go powtórzyć, usuń go z `runs.csv`.

### Równoległość (`--jobs N`)

`--jobs N` uruchamia N ataków naraz, każdy w osobnym procesie. **Równoległe
uruchomienia mogą zawyżać czasy**: procesy dzielą procesor (turbo-boost,
hyper-threading), pamięć podręczną i przepustowość pamięci. Zalecamy N nie
większe niż liczba **fizycznych** rdzeni minus 1 (`lscpu`, pole „Core(s) per
socket"; `scripts/run_all.sh` tak liczy domyślnie). Procesy ataków dostają
`OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1`, więc numpy/BLAS nie
odpalają dodatkowych wątków (fpylll jest jednowątkowy). Raport powinien podawać
użyte `--jobs`; trafia ono do `meta.json`. Pamięć: `mq-xl` ma limit macierzy
2 GiB, a `svp-gauss-sieve` 1 GiB listy wektorów, więc przy N procesach licz
się z kilkoma GiB na proces w najgorszym przypadku.

### Wczesne przerwanie

Żeby nie spędzać godzin na rozmiarach bez szans, konfiguracje mają:

- `abort_after_timeouts: 10`: jeśli pierwsze 10 uruchomień metody na danym rozmiarze
  (z różnych instancji) przekroczyło limit, reszta tego rozmiaru jest pomijana,
- `stop_after_zero_sizes: 1`: po rozmiarze ze skutecznością 0% metoda nie jest
  uruchamiana na większych.

Dzięki temu dla każdej metody widać pełne przejście od 100% do 0% (albo do limitu czasu),
a koszt ogonu to najwyżej 10 × 300 s. Pominięte uruchomienia nie trafiają do `runs.csv`
(liczba wierszy w tym rozmiarze jest wtedy mniejsza niż 10 × 10; wykresy to uwzględniają,
bo liczą skuteczność z faktycznie wykonanych uruchomień).

### `meta.json`

Każdy `run` / `run-config` dopisuje wpis do `meta.json` w katalogu wyników: model
CPU, liczba rdzeni logicznych i fizycznych, RAM, system, wersja Pythona i bibliotek,
commit git (i czy drzewo było brudne), cały plik konfiguracji i parametry pomiaru
(w tym `--jobs`). Nazwy hosta ani użytkownika nie zapisujemy.

### Szacowany czas pomiarów końcowych

Oszacowanie z `python -m pqcbench estimate experiments/<rodzina>.json <pilot>/runs.csv --jobs 7`,
gdzie `<pilot>` to przebieg kalibracyjny całej siatki z limitem 30 s i 2 instancjami
(`run-config ... --instances 2 --repetitions 1 --timeout 30`), wykonany na laptopie
(Intel i5-1145G7, 4 rdzenie fizyczne, WSL2, `--jobs 3`). Liczba godzin zakłada
`--jobs 7` na maszynie z 8 rdzeniami o podobnej wydajności na rdzeń. Rozmiary, na które
limit 30 s nie pozwolił dojść, estymator ekstrapoluje wykładniczo (czas do
rozwiązania traktuje jak rozkład wykładniczy: tak zachowują się metody Las Vegas,
np. ISD). „Górne" to oszacowanie pesymistyczne: każde uruchomienie na takim
rozmiarze trwa pełne 300 s.

| Rodzina | Skala (instancje × powtórzenia) | Oczekiwany czas | Górne oszacowanie |
| --- | --- | --- | --- |
| LWE (`lwe.json`) | 10 × 10 (przegląd: 10 × 2) | ok. 1,5 h | 2 h |
| SVP (`svp.json`) | 10 × 10 (metody dokładne: 10 × 3) | ok. 1,3 h + generowanie λ₁ | 4 h |
| SD (`sd.json`) | 10 × 2 (przegląd i wszystkie ISD) | ok. 3,3 h | 10 h |
| MQ (`mq.json`) | 10 × 2 (wszystkie grupy) | ok. 2,9 h | 6 h |

Uwagi:

- Mniej powtórzeń dla metod wolnych wynika z budżetu czasu: przy limicie 300 s jedna
  seria (rozmiar w okolicy progu) kosztuje setki rdzeniogodzin, gdy ma 100 uruchomień.
  Liczba instancji zostaje 10; powtórzenia to losowa zmiana kolejności danych.
- **Generowanie instancji SVP** nie wchodzi do pomiaru ani do oszacowania: λ₁ liczy
  generator (cache w `~/.cache/pqcbench/svp/`). Przy n = 56 to ok. minuty na instancję
  (równolegle przy `--jobs`), przy n = 58 kilkanaście minut, a dla większych n godziny,
  dlatego siatka SVP kończy się na 56 (metody dokładne: 58).
- Rozrzut wzdłuż skali jest duży (w SD czas do rozwiązania ma ogon wykładniczy),
  a wczesne przerwanie (zob. wyżej) ogranicza koszt rozmiarów bez szans. Jeśli czas
  się nie mieści, zmniejsz `repetitions` w odpowiedniej grupie pliku konfiguracji.
- Pomiar da się wznowić, więc nic się nie traci przy przekroczeniu budżetu.

## Wykresy i raport

```bash
python -m pqcbench report wyniki/lwe/runs.csv                    # jedna rodzina
python -m pqcbench report wyniki/{lwe,svp,sd,mq}/runs.csv                  # -> wyniki/porownanie
```

`report` zapisuje obok każdego `runs.csv` stare `summary.csv`, `plot.png`
i `resources.png`, a nowe wykresy w podkatalogu `figures/`. PNG mają 200 dpi,
do każdego jest też SVG. Wykresy mają angielskie opisy (jak dotąd), jedną oś Y na
panelu i legendę przy każdym wykresie z kilkoma seriami.

Dla każdej rodziny (`figures/<rodzina>_*.png`):

| Plik | Co pokazuje |
| --- | --- |
| `*_success` | skuteczność w funkcji rozmiaru; pasmo to 95% przedział Wilsona (liczony po uruchomieniach, więc przybliżony: powtórzenia tej samej instancji nie są niezależne) |
| `*_time` | mediana czasu zegarowego **uruchomień udanych** (skala log), pasmo 25–75% |
| `*_memory` | przyrost pamięci procesu ataku (mediana i kwartyle po zakończonych uruchomieniach) |
| `*_thresholds` | lewy panel: rozmiar, przy którym skuteczność pierwszy raz spada poniżej 50% (interpolacja liniowa między punktami siatki); prawy: mediana czasu udanych uruchomień przy tym rozmiarze (interpolacja w skali log). Kreskowany słupek: próg nieosiągnięty na siatce (≥ największy rozmiar) albo już poniżej 50% na najmniejszym (<) |
| `*_ops` | liczba operacji (mediana po zakończonych uruchomieniach), **osobny panel dla każdej jednostki licznika**, tylko dla jednostek, które mają co najmniej 2 metody. Metody z unikalną jednostką się tu nie pojawiają |

Między rodzinami (w katalogu `--out`):

- `lattice_lwe_vs_svp.png`: te same algorytmy redukcji (LLL, BKZ-10/20/30, BKZ 2.0)
  na LWE i SVP. Oś X to wymiar kraty, na której pracuje algorytm (atak pierwotny
  na LWE: n + m + 1, SVP: n), osobne panele dla skuteczności i czasu, kolor =
  algorytm, styl linii = problem (ciągła: LWE, kreskowana: SVP),
- `summary_all.csv`, `summary_all.md`: rodzina, metoda, próg 50%, mediana czasu
  przy progu, maksymalna pamięć (przyrost ponad stan sprzed ataku, po zakończonych
  uruchomieniach), liczba uruchomień, liczba przekroczeń limitu.

Kolor i znacznik zależą od nazwy algorytmu (`pqcbench/style.py`, paleta
Okabe–Ito przyjazna daltonistom), więc np. BKZ-20 ma ten sam kolor w LWE i SVP,
a `sd-stern-p2` na każdym wykresie.

Wyniki wstępne (tag `wyniki-wstepne`: `wyniki_7xii`, `wyniki_svp`, `wyniki_sd`,
`wyniki_mq_5x5`) przechodzą przez `report` bez zmian. Wykresy `plot.png` z `wyniki_sd/`
to tam wciąż ręczna wersja ze strzałkami „> 60 s"; `report` ją nadpisze.

## Jak dodać nową metodę

Wystarczy jeden plik w `pqcbench/attacks/`. Przykład: BKZ z blokiem 30.

```python
# pqcbench/attacks/lwe_primal_bkz30.py
from pqcbench.attacks.lwe_primal import _LwePrimal
from pqcbench.core import register_attack


@register_attack
class LwePrimalBKZ30(_LwePrimal):
    name = "lwe-primal-bkz30"
    ops_unit = "węzły enumeracji w BKZ"
    block_size = 30
```

Metoda pojawi się w `python -m pqcbench list` bez zmian w innych plikach.
Zupełnie nowa metoda dziedziczy po `Attack` i implementuje `run(instance, ops)`.

## Jak dodać nową rodzinę problemów

Jeden plik w `pqcbench/problems/` z klasą dziedziczącą po `Problem`
(`generate`, `verify`, opcjonalnie `shuffle`) i dekoratorem `@register_problem`.
Wzorzec: `pqcbench/problems/lwe.py`.

## Struktura

```
pqcbench/
  core.py        interfejsy Problem i Attack, typ Instance, rejestr wtyczek
  runner.py      plan eksperymentu, osobny proces na atak, limit czasu
  metrics.py     pomiar czasu, pamięci i liczby operacji
  results.py     zapis CSV, podsumowanie, proste wykresy (plot.png, resources.png)
  plots.py       wykresy porównawcze, progi 50%, summary_all
  style.py       wspólna paleta i znaczniki (ten sam algorytm = ten sam kolor)
  config.py      pliki konfiguracji pomiarów (experiments/*.json)
  estimate.py    szacowanie czasu pomiarów z przebiegu próbnego
  meta.py        meta.json: maszyna, biblioteki, commit, parametry
  paths.py       domyślne ścieżki wyników (wyniki/...)
  cli.py         polecenia list / run / run-config / estimate / report
  problems/      lwe.py, mq.py, sd.py, svp.py
  attacks/       lwe_*.py, mq_*.py, sd_*.py, svp_*.py (jeden plik na metodę lub grupę wariantów)
  data/          strategie przycinania BKZ 2.0 (kopia z fplll)
experiments/     konfiguracje pomiarów końcowych (lwe/svp/sd/mq.json)
wyniki/          wyniki pomiarów (lwe, svp, sd, mq, porownanie, interaktywne)
scripts/         run_all.sh: wszystkie rodziny po kolei, log, wznawianie
tests/           testy pytest
```

## Problem SVP

Moduł: `pqcbench/problems/svp.py`, ataki: `pqcbench/attacks/svp_reduction.py`
i `pqcbench/attacks/svp_enum.py`. Testy: `tests/test_svp.py`.

### Instancje

Losowa krata q-arna wymiaru `n` (typ "q-ary", jak w przykładach fpylll):

```
B = [ q*I_k   0       ]     k = n/2, q = 1021, A losowa (n-k) x k mod q
    [ A       I_(n-k) ]
```

- **Rozwiązanie wzorcowe**: generator liczy dokładne λ₁ i jeden najkrótszy
  wektor (LLL, progresywny BKZ 20 → 30, potem pełna enumeracja z promieniem
  1.05·GH, a gdy kula jest pusta, z promieniem ‖b₁‖). Generowanie nie wchodzi
  do pomiaru. Przy n = 50 trwa kilka sekund, przy n = 60 kilka minut, więc
  dokładne SVP badamy do **n = 54**.
- **Cache**: λ₁ jest zapisywane w `~/.cache/pqcbench/svp/`, więc kolejne
  eksperymenty na tych samych ziarnach nie liczą go od nowa. Inny katalog
  ustawia zmienna `PQCBENCH_CACHE`, a `PQCBENCH_CACHE=` (pusta) wyłącza cache.
- **Weryfikacja**: wektor musi być całkowity, niezerowy, należeć do kraty
  (v_L ≡ v_R·A mod q) i mieć ‖v‖² ≤ λ₁². Normy kwadratowe są całkowite,
  więc porównanie jest dokładne.
- **Jakość** (`quality`): ‖v‖ / λ₁. 1.0 oznacza dokładne SVP, więcej oznacza,
  ile razy dłuższy wektor znalazła metoda.
- **Powtórzenia** (`shuffle`): każde powtórzenie dostaje inną, losową bazę
  tej samej kraty, B' = U·B z losową macierzą unimodularną U. λ₁ się nie
  zmienia, ale atak startuje z innego punktu.

### Metody

| Metoda | Co robi | Dokładna? | Licznik operacji |
| --- | --- | --- | --- |
| `svp-lll` | LLL, zwraca najkrótszy wiersz bazy | nie | zamiany wektorów w LLL |
| `svp-bkz10/20/30` | LLL + BKZ z blokiem 10/20/30 (max 8 pętli, auto-abort) | nie (tak, gdy blok ≥ n) | węzły enumeracji w BKZ |
| `svp-enum` | **pełna enumeracja**: LLL + Schnorr–Euchner bez przycinania, promień ‖b₁‖; punkt odniesienia (atak wyczerpujący) | tak | węzły enumeracji |
| `svp-enum-bkz20` | pełna enumeracja po BKZ-20, promień 1.05·GH | tak | węzły enumeracji (z BKZ) |
| `svp-enum-pruned` | enumeracja z przycinaniem (Gama–Nguyen–Regev, `fpylll.Pruning`) po BKZ-20, cel p ≈ 0.9; dla n < 30 pełna | nie (probabilistyczna) | węzły enumeracji (z BKZ) |

### Eksperyment

```bash
python -m pqcbench run --problem svp --grid n=10,14,18,22,26,30,34,38,42,46,50,54 \
    --instances 5 --repetitions 5 --timeout 60 \
    --attacks svp-lll svp-bkz10 svp-bkz20 svp-bkz30 svp-enum-bkz20 svp-enum-pruned --out wyniki/pilot_svp
python -m pqcbench run --problem svp --grid n=10,14,18,22,26,30,34,38,42,46 \
    --instances 5 --repetitions 5 --timeout 60 --attacks svp-enum --out wyniki/pilot_svp
python -m pqcbench run --problem svp --grid n=50 \
    --instances 5 --repetitions 1 --timeout 60 --attacks svp-enum --out wyniki/pilot_svp
```

`svp-enum` przy n = 50 przekracza limit 60 s, więc tam robimy tylko 5
uruchomień (po jednym na instancję), żeby udokumentować timeouty.

### Wyniki wstępne (`wyniki_svp/` pod tagiem `wyniki-wstepne`)

5 instancji × 5 powtórzeń na rozmiar (2055 uruchomień), limit 60 s, jeden
komputer (WSL2, Ubuntu 20.04, Python 3.12, fpylll 0.6.4). W każdej komórce:
mediana czasu zegarowego · skuteczność (odsetek uruchomień z ‖v‖ = λ₁).

| n | `svp-lll` | `svp-bkz10` | `svp-bkz20` | `svp-bkz30` | `svp-enum-pruned` | `svp-enum-bkz20` | `svp-enum` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 22 | 2.8 ms · 92% | 7.6 ms · 88% | 6.8 ms · 100% | 5.6 ms · 100% | 7.0 ms · 100% | 6.9 ms · 100% | 3.0 ms · 100% |
| 30 | 9.8 ms · 44% | 21 ms · 68% | 20 ms · 92% | 18 ms · 100% | 21 ms · 100% | 22 ms · 100% | 11 ms · 100% |
| 38 | 27 ms · 8% | 52 ms · 44% | 64 ms · 72% | 85 ms · 92% | 67 ms · 96% | 73 ms · 100% | 74 ms · 100% |
| 42 | 42 ms · 0% | 74 ms · 16% | 90 ms · 48% | 153 ms · 76% | 92 ms · 100% | 147 ms · 100% | 856 ms · 100% |
| 46 | 61 ms · 4% | 103 ms · 24% | 123 ms · 52% | 250 ms · 64% | 126 ms · 84% | 437 ms · 100% | 16.5 s · 96% |
| 50 | 91 ms · 0% | 143 ms · 4% | 174 ms · 28% | 349 ms · 56% | 181 ms · 72% | 4.2 s · 100% | timeout · 0% |
| 54 | 122 ms · 0% | 181 ms · 0% | 218 ms · 8% | 419 ms · 20% | 226 ms · 56% | 37.0 s · 96% | nie uruchamiano |

Wnioski:

- **Pełna enumeracja (`svp-enum`)** zawsze trafia λ₁, ale jej czas rośnie
  szybciej niż wykładniczo: 11 ms przy n = 30, 0.86 s przy n = 42, 16.5 s
  przy n = 46 (jeden timeout), a przy n = 50 wszystkie 5 prób przekracza 60 s.
- **Silniejszy wstęp to rząd wielkości**: ta sama dokładna enumeracja po BKZ-20
  z promieniem 1.05·GH (`svp-enum-bkz20`) przy n = 46 trwa 0.44 s zamiast
  16.5 s i dochodzi do n = 54 (37 s, 1 timeout na 25).
- **LLL i BKZ** są szybkie (poniżej 0.5 s nawet przy n = 54), ale nie
  gwarantują najkrótszego wektora. Skuteczność spada z wymiarem tym później,
  im większy blok: LLL do ~25, BKZ-10 do ~35, BKZ-20 do ~40, BKZ-30 do ~50.
  Panel jakości pokazuje, że porażki to „prawie": średnio ‖v‖/λ₁ ≤ 1.28 dla LLL
  i ≤ 1.04 dla BKZ-30 przy n = 54.
- **Enumeracja z przycinaniem** kosztuje tyle co BKZ-20 (~0.2 s przy n = 54),
  a znajduje λ₁ częściej niż BKZ-30 (56% vs 20% przy n = 54). To ten sam
  kompromis czas/skuteczność co w LWE.
- **Zasoby**: wszystkie metody działają jednowątkowo (czas CPU ≈ czas zegarowy).
  Pamięć jest mała i rośnie łagodnie (1.5–4.5 MB przyrostu ponad interpreter),
  bo fpylll redukuje bazę n×n w miejscu, a enumeracja przechodzi drzewo w głąb.
  Koszt metod różni się więc czasem i liczbą operacji, nie pamięcią.

### Uwagi techniczne

- `fpylll.Enumeration.get_nodes()` sumuje węzły po stronie C i przepełnia się
  powyżej ~2³¹ węzłów. Kod sumuje teraz poziomy w Pythonie (`enum_nodes`).
  W tym pomiarze 8 uruchomień `svp-enum-bkz20` przy n = 54 zostało zapisanych
  przed poprawką: ich `ops` skorygowano o jedno przekręcenie 2³²
  (ops − 2⁶⁴ + 2³²). Daje to ~47 mln węzłów/s, tyle samo co w pozostałych
  uruchomieniach. Czasy i skuteczność nie były objęte tym błędem.
- Optymalizator przycinania fplll (`Pruning.run`) dla n < 30 potrafi zwrócić
  NaN i zakończyć proces (`std::range_error`), więc `svp-enum-pruned` przycina
  dopiero od n = 30 (stała `PRUNE_FROM`), a koszt wstępu podaje jako n³.
- Wheel fpylll z PyPI nie zawiera plików strategii BKZ 2.0, więc klasyczne `svp-bkz*` używają
  klasycznego BKZ (`BKZ.Param` bez strategii), jak w ataku pierwotnym na LWE.
  Nowe `svp-bkz2-*` i `lwe-primal-bkz2-*` korzystają z kopii strategii
  przycinania dołączonej do repozytorium (`pqcbench/data/`).
  Na czystym Windowsie fpylll nie działa: używamy WSL2. W Ubuntu 20.04
  domyślny Python to 3.8, więc środowisko z Pythonem 3.12 tworzy `uv venv -p 3.12`.

## Problem SD (dekodowanie syndromu)

Moduł: `pqcbench/problems/sd.py`, ataki: `pqcbench/attacks/sd_bruteforce.py`
i `pqcbench/attacks/sd_isd.py`. Testy: `tests/test_sd.py`.

### Instancje

Dane są macierz H (r × n, r = n − k) nad GF(2), syndrom s i waga t. Szukamy
wektora e z dokładnie t jedynkami, dla którego H·e = s. Na tym problemie opiera
się m.in. Classic McEliece.

- **Generator**: losowa H pełnego rzędu, domyślnie k = n/2, i losowe ukryte e.
- **Waga** `t`: domyślnie z granicy Gilberta–Varshamova (największe t, dla którego
  kula o promieniu t ma co najwyżej 2^r elementów), czyli t ≈ 0,11n. Dla takiej
  wagi problem jest najtrudniejszy.
- **Weryfikacja**: H·e = s i waga równa t. Akceptujemy każde poprawne e, nie tylko
  ukryte, bo na granicy GV instancja może mieć kilka rozwiązań.
- **Powtórzenia** (`shuffle`): losowa permutacja wierszy i kolumn H.

### Metody

| Metoda | Co robi | Biblioteka | Licznik operacji |
| --- | --- | --- | --- |
| `sd-bruteforce` | sprawdza wszystkie wektory o wadze t; punkt odniesienia | numpy (kod własny) | sprawdzeni kandydaci |
| `sd-prange` | ISD: losuje k pozycji, zakłada, że nie ma w nich błędów, resztę liczy eliminacją Gaussa | SageMath | iteracje ISD |
| `sd-lee-brickell-p1`, `-p2` | jak Prange, ale dopuszcza do 1 albo 2 błędów w wylosowanych pozycjach | SageMath | iteracje ISD |

Metody ISD używają `LeeBrickellISDAlgorithm` z Sage (Prange to `search_size=0`).
Losują aż do skutku, więc zwrócony wynik jest zawsze poprawny, a porażka oznacza
przekroczenie limitu czasu. **Skuteczność to tutaj odsetek prób, które zmieściły
się w 60 s**, inaczej niż w LWE i SVP, gdzie LLL i BKZ mogą zwrócić zły wynik.

### Eksperyment

```bash
run="python -m pqcbench run --problem sd --instances 5 --repetitions 5 --timeout 60"
# po kolei
$run --grid n=20,30,40,50,60,70,80,90,100,110,120,130,140,150 \
    --attacks sd-lee-brickell-p1 sd-lee-brickell-p2 --out wyniki/pilot_sd
$run --grid n=20,30,40,50,60,70,80,90,100,110,120 --attacks sd-prange --out wyniki/pilot_sd
$run --grid n=20,30,40,50,60 --attacks sd-bruteforce --out wyniki/pilot_sd
# równolegle, w trzech procesach; wiersze runs.csv dołączone potem do wyniki/pilot_sd
$run --grid n=130,140,150,160 --attacks sd-prange --out wyniki/pilot_ext_sd-prange &
$run --grid n=160,170,180,190 --attacks sd-lee-brickell-p1 --out wyniki/pilot_ext_sd-lee-brickell-p1 &
$run --grid n=160,170,180,190 --attacks sd-lee-brickell-p2 --out wyniki/pilot_ext_sd-lee-brickell-p2 &
```

### Wyniki wstępne (`wyniki_sd/` pod tagiem `wyniki-wstepne`)

5 instancji × 5 powtórzeń na rozmiar (1400 uruchomień: 1271 sukcesów,
129 timeoutów, 0 błędów), limit 60 s, jeden komputer (Ryzen 5 7600, WSL2,
Ubuntu 24.04, Python 3.12, passagemath 10.8.15). W komórce: mediana czasu
zegarowego · skuteczność. Gwiazdka oznacza pomiar równoległy.

| n | `sd-bruteforce` | `sd-prange` | `sd-lee-brickell-p1` | `sd-lee-brickell-p2` |
| --- | --- | --- | --- | --- |
| 20 | 0.11 ms · 100% | 2.7 ms · 100% | 2.1 ms · 100% | 2.1 ms · 100% |
| 40 | 25 ms · 100% | 6.5 ms · 100% | 2.8 ms · 100% | 2.5 ms · 100% |
| 60 | 16.4 s · 100% | 26 ms · 100% | 4.2 ms · 100% | 3.6 ms · 100% |
| 80 | – | 183 ms · 100% | 20 ms · 100% | 22 ms · 100% |
| 100 | – | 1.7 s · 100% | 126 ms · 100% | 62 ms · 100% |
| 120 | – | 9.2 s · 100% | 0.60 s · 100% | 0.46 s · 100% |
| 130 | – | 12.2 s · 88% * | 0.65 s · 100% | 0.66 s · 100% |
| 140 | – | > 60 s · 48% * | 3.4 s · 100% | 1.8 s · 100% |
| 150 | – | > 60 s · 24% * | 5.1 s · 100% | 4.2 s · 100% |
| 160 | – | > 60 s · 12% * | 14.5 s · 88% * | 19.4 s · 92% * |
| 170 | – | – | 33.9 s · 76% * | 19.5 s · 84% * |
| 180 | – | – | > 60 s · 40% * | 45.9 s · 60% * |
| 190 | – | – | > 60 s · 28% * | > 60 s · 44% * |

> **Uwaga: duże n mierzono równolegle.** Prange od n = 130 i Lee–Brickell od
> n = 160 działały w trzech procesach naraz (gwiazdki w tabeli).
> Powtórzenie solo po 6 prób każdej metody pokazało, że równoległość wydłużyła
> czas (mediana) o 3.4% dla `sd-prange` i `sd-lee-brickell-p1` oraz o 7.3% dla
> `sd-lee-brickell-p2`. Szacowany wpływ na skuteczność to najwyżej ok. 2.5 punktu
> procentowego, czyli mniej niż jedna próba z 25. Te punkty są wstępne i mogą
> zostać zastąpione pomiarem pojedynczym.

Wnioski:

- **ISD zmienia tempo wzrostu, a nie tylko stałą.** Czas przeglądu podwaja się co
  ok. 2 pozycje n, a Prange'a co ok. 7. Przy n = 60 Prange jest ok. 600 razy szybszy.
- **Lee–Brickell wygrywa z Prange'em** 13–27 razy przy n = 100 i 15–20 razy przy
  n = 120. Liczba iteracji spada mocniej (p = 2: ok. 100 razy przy n = 100), ale
  iteracja jest droższa.
- **p = 1 i p = 2 są blisko siebie.** Dla największych n (160–190) p = 2 ma wyższą
  skuteczność, ale różnice (4–20 punktów) przy 25 próbach nie są rozstrzygające.
- **Granica 60 s**: skuteczność Prange'a spada do połowy przy n ≈ 140, a
  Lee–Brickella przy n ≈ 180.
- **Pamięć** nie ma znaczenia: poniżej 0.5 MB dla ISD i ok. 3.5 MB dla przeglądu.

### Uwagi techniczne

- **Mediana przy timeoutach.** W tabeli i na wykresach powyżej timeout liczy się
  jako „ponad 60 s”, więc gdy nie powiedzie się ponad połowa prób, wiadomo tylko,
  że mediana > 60 s (strzałki na wykresie). `pqcbench report` liczy medianę z samych
  zakończonych prób, co dla dużych n zaniża czas; tak policzony jest `summary.csv`.
  Wykresy w `wyniki_sd/` (w tagu) powstały osobnym skryptem, a ponowne `pqcbench report`
  na tym katalogu je nadpisze.
- **Krzywe nie są gładkie**: t jest całkowite i rośnie skokami (między n = 100
  a n = 110 z 11 na 13), a instancji jest tylko 5 na rozmiar. Część z nich ma kilka
  rozwiązań, co ułatwia atak: po odtworzeniu udanych prób Lee–Brickella znaleźliśmy
  je w 3 z 5 instancji dla n = 130 i w 2 z 5 dla n = 190, a w żadnej dla n = 180.
- **Licznik iteracji**: Sage go nie udostępnia, więc `sd_isd.py` liczy losowania
  zbioru pozycji (także odrzucone, gdy macierz jest osobliwa). Test porównuje
  średnią z wzorem teoretycznym.
- **Rozgrzewka**: pierwsze dekodowanie w procesie kosztuje ok. 20 ms na doładowanie
  modułów Sage, dlatego wykonuje się przy imporcie, poza pomiarem.

## Ograniczenia PoC

- Dokładny pomiar `mem_peak_kb` działa na Linuksie (także WSL2). Na macOS
  wartość może być zawyżona o stałą, bo systemu nie da się poprosić o
  wyzerowanie licznika szczytowego zużycia pamięci.
- Liczba operacji ma jednostkę zależną od metody (kolumna `ops_unit`): porównujemy ją
  tylko między metodami z tą samą jednostką (wykresy `*_ops`).
- `mq-fes` i `mq-xl` obsługują tylko GF(2); `mq-xl` jest użyteczny głównie dla układów
  nadokreślonych (`mratio=200`), bo macierz szybko przekracza limit pamięci.
- Czas uruchomień przy `--jobs > 1` bywa zawyżony (zob. wyżej).
