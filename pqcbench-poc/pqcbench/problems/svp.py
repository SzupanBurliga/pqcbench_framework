"""Problem SVP (Shortest Vector Problem) na losowych kratach q-arnych.

Dane publiczne: baza B (n x n, wiersze to wektory bazowe) kraty L.
Szukane: niezerowy wektor v z L o najmniejszej normie euklidesowej (lambda_1).

Krata (jak w przykładach fpylll i w SVP Challenge, typ q-ary):

    B = [ q*I_k   0       ]      k = n/2, A losowa (n-k) x k mod q
        [ A       I_(n-k) ]

Wektor v = (v_L, v_R) należy do L wtedy i tylko wtedy, gdy v_L = v_R*A (mod q).
Przy q >> GH(L) taka krata zachowuje się jak krata losowa, a trywialne wektory
q*e_i są dużo dłuższe od najkrótszego.

Rozwiązanie wzorcowe (lambda_1 i jeden najkrótszy wektor) liczy generator
pełną enumeracją z fpylll. Trwa to dłużej niż samo LLL, ale nie wchodzi do
pomiaru: runner mierzy tylko atak. Sukces = atak zwrócił wektor kraty o normie
równej lambda_1 (normy kwadratowe są całkowite, więc porównanie jest dokładne).
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

from pqcbench.core import Instance, Problem, register_problem


def qary_basis(A: np.ndarray, q: int) -> np.ndarray:
    """Baza q-arna [[q*I_k, 0], [A, I_(n-k)]] jako macierz int64 n x n."""
    rows, k = A.shape
    n = rows + k
    B = np.zeros((n, n), dtype=np.int64)
    B[:k, :k] = q * np.eye(k, dtype=np.int64)
    B[k:, :k] = A
    B[k:, k:] = np.eye(rows, dtype=np.int64)
    return B


def in_lattice(v: np.ndarray, A: np.ndarray, q: int) -> bool:
    """Czy v należy do kraty q-arnej wyznaczonej przez A."""
    k = A.shape[1]
    return bool(np.all(np.mod(v[:k] - v[k:] @ A, q) == 0))


def to_numpy(M) -> np.ndarray:
    """IntegerMatrix z fpylll -> macierz int64."""
    rows = np.zeros((M.nrows, M.ncols), dtype=np.int64)
    M.to_matrix(rows)
    return rows


def full_enumeration(M, gh_factor: float | None = None) -> tuple[np.ndarray, int]:
    """Pełna enumeracja (Fincke–Pohst / Schnorr–Euchner, bez przycinania).

    M to już zredukowana baza (IntegerMatrix). Enumeracja znajduje najkrótszy
    wektor w kuli o zadanym promieniu, więc wynik jest dokładny, o ile kula
    zawiera jakikolwiek niezerowy wektor kraty:

    - gh_factor=None: promień ||b_1||^2 (podręcznikowy wariant, zawsze wystarcza),
    - gh_factor=c: najpierw promień c*GH(L) (dużo mniejsze drzewo); gdy w kuli
      nic nie ma, powtórka z promieniem ||b_1||^2.

    Zwraca (wektor, łączna liczba odwiedzonych węzłów drzewa enumeracji).
    """
    from fpylll import GSO, Enumeration, EnumerationError
    from fpylll.util import gaussian_heuristic

    gso = GSO.Mat(M)
    gso.update_gso()
    r0 = gso.get_r(0, 0)
    radii = [r0]
    if gh_factor is not None:
        gh2 = gaussian_heuristic([gso.get_r(i, i) for i in range(M.nrows)])
        if gh_factor**2 * gh2 < r0:
            radii.insert(0, gh_factor**2 * gh2)

    vector, nodes = to_numpy(M)[0], 0  # b_1, jeśli nic krótszego nie ma
    for radius in radii:
        enum = Enumeration(gso)
        try:
            _, coeffs = enum.enumerate(0, M.nrows, radius, 0)[0]
            found = np.array(M.multiply_left([int(round(c)) for c in coeffs]), dtype=np.int64)
            if np.any(found):
                vector = found
            break
        except EnumerationError:  # kula bez niezerowych wektorów
            pass
        finally:
            nodes += enum_nodes(enum, M.nrows)
    return vector, int(nodes)


def enum_nodes(enum, n: int) -> int:
    """Liczba odwiedzonych węzłów enumeracji, sumowana po poziomach w Pythonie.

    Enumeration.get_nodes() bez argumentu sumuje poziomy po stronie C i
    przepełnia się powyżej ~2^31 węzłów (n >= ~54); pojedyncze poziomy nie.
    """
    return int(sum(enum.get_nodes(level) for level in range(n)))


def shortest_vector(B: np.ndarray) -> np.ndarray:
    """Najkrótszy niezerowy wektor kraty, liczony dokładnie.

    Wstęp: LLL i progresywny BKZ 20 -> 30 (implementacja C++ z fplll), potem
    pełna enumeracja z promieniem 1.05*GH (z powrotem do ||b_1||, gdy kula jest
    pusta). Koszt rośnie ~100 razy co 10 wymiarów: n = 50 to kilka sekund,
    n = 60 kilka minut. Używane tylko przez generator.
    """
    from fpylll import BKZ, LLL, IntegerMatrix

    M = IntegerMatrix.from_matrix(B.tolist())
    LLL.reduction(M)
    for block_size in (20, 30):
        if M.nrows > block_size:
            BKZ.reduction(M, BKZ.Param(block_size=block_size, max_loops=4,
                                       flags=BKZ.MAX_LOOPS | BKZ.AUTO_ABORT))
    return full_enumeration(M, gh_factor=1.05)[0]


def cache_dir() -> Path | None:
    """Katalog na wygenerowane instancje (PQCBENCH_CACHE; "" wyłącza cache)."""
    path = os.environ.get("PQCBENCH_CACHE", str(Path.home() / ".cache" / "pqcbench"))
    return Path(path) / "svp" if path else None


def random_unimodular(n: int, rng: np.random.Generator) -> np.ndarray:
    """Losowa macierz unimodularna P*L (permutacja razy dolnotrójkątna z 1 na
    przekątnej i wyrazami z {-1, 0, 1} pod nią). Wyznacznik +-1."""
    L = np.tril(rng.integers(-1, 2, size=(n, n), dtype=np.int64), k=-1) + np.eye(n, dtype=np.int64)
    return L[rng.permutation(n)]


@register_problem
class SVP(Problem):
    name = "svp"
    size_param = "n"

    #: q pierwsze; GH(L) ~ sqrt(n/(2*pi*e)) * sqrt(q) << q dla rozważanych n
    defaults = {"q": 1021}

    def generate(self, params: dict, seed: int) -> Instance:
        p = {**self.defaults, **params}
        n = int(p["n"])
        q = int(p["q"])
        k = int(p.get("k", n // 2))
        if not 1 <= k < n:
            raise ValueError(f"k musi spełniać 1 <= k < n, dostałem k={k}, n={n}")
        rng = np.random.default_rng(seed)

        A = rng.integers(0, q, size=(n - k, k), dtype=np.int64)
        B = qary_basis(A, q)
        v = self._cached_shortest_vector(A, q, f"n{n}_k{k}_q{q}_s{seed}.npy")

        return Instance(
            problem=self.name,
            params={"n": n, "k": k, "q": q},
            data={"B": B},
            # A jest ukryte razem z rozwiązaniem: służy tylko do weryfikacji
            solution={"vector": v, "norm2": int(v @ v), "A": A},
            seed=int(seed),
        )

    @staticmethod
    def _cached_shortest_vector(A: np.ndarray, q: int, key: str) -> np.ndarray:
        """shortest_vector z cache na dysku: to samo ziarno = ta sama krata.

        Wektor z cache jest używany tylko, jeśli jest niezerowy i należy do kraty.
        """
        directory = cache_dir()
        path = directory / key if directory else None
        if path is not None and path.exists():
            v = np.load(path)
            if v.shape == (sum(A.shape),) and np.any(v) and in_lattice(v, A, q):
                return v
        v = shortest_vector(qary_basis(A, q))
        if path is not None:
            directory.mkdir(parents=True, exist_ok=True)
            np.save(path, v)
        return v

    def _checked_norm2(self, instance: Instance, solution) -> int | None:
        """Norma kwadratowa poprawnego (niezerowego, w kracie) wektora albo None."""
        if solution is None:
            return None
        v = np.asarray(solution)
        n, q = instance.params["n"], instance.params["q"]
        if v.shape != (n,) or not np.issubdtype(v.dtype, np.integer):
            return None
        v = v.astype(np.int64)
        if not np.any(v) or not in_lattice(v, instance.solution["A"], q):
            return None
        return int(v @ v)

    def verify(self, instance: Instance, solution) -> bool:
        norm2 = self._checked_norm2(instance, solution)
        return norm2 is not None and norm2 <= instance.solution["norm2"]

    def quality(self, instance: Instance, solution) -> float | None:
        """Współczynnik aproksymacji ||v|| / lambda_1 (1.0 = dokładne SVP)."""
        norm2 = self._checked_norm2(instance, solution)
        if norm2 is None:
            return None
        return float(np.sqrt(norm2 / instance.solution["norm2"]))

    def shuffle(self, instance: Instance, rng: np.random.Generator) -> Instance:
        """Inna, losowa baza tej samej kraty: B' = U*B, U unimodularna.

        Krata, lambda_1 i rozwiązanie wzorcowe się nie zmieniają, ale każdy
        atak zaczyna od innej bazy (wiersze są wymieszane i przemieszane).
        """
        B = instance.data["B"]
        U = random_unimodular(B.shape[0], rng)
        return Instance(
            problem=instance.problem,
            params=dict(instance.params),
            data={"B": U @ B},
            solution=instance.solution,
            seed=instance.seed,
        )
