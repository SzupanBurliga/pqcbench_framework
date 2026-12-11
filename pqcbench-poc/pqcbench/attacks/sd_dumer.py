"""Algorytm Dumera na SD (ISD z rozszerzonym zbiorem informacyjnym).

Jak Stern, ale okno kolizji `ell` wierszy nie leży w części jednostkowej, tylko
powstaje przez odjęcie `ell` pozycji od J i dołożenie ich do zbioru
informacyjnego, który ma więc k + ell pozycji. Eliminacja Gaussa jest przez to
tańsza (r - ell pivotów), a kolizje liczymy na `ell` zerowych (na J) wierszach,
bez zakładania, że błąd omija jakieś pozycje J. Szczegóły w `sd_collision.py`.

sd-dumer-p1   p = 1 błąd w każdej połowie rozszerzonego zbioru informacyjnego
sd-dumer-p2   p = 2 błędy w każdej połowie

Licznik: iteracje ISD (jak w sd-prange i sd-lee-brickell-*).
"""

from pqcbench.attacks.sd_collision import _SdCollision
from pqcbench.core import register_attack


@register_attack
class SdDumerP1(_SdCollision):
    name = "sd-dumer-p1"
    p = 1
    extended = True


@register_attack
class SdDumerP2(_SdCollision):
    name = "sd-dumer-p2"
    p = 2
    extended = True
