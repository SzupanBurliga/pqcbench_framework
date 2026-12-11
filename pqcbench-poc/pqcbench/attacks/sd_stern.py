"""Algorytm Sterna na SD (ISD z kolizjami), własna implementacja w numpy.

Zbiór informacyjny I (k pozycji) dzielimy na dwie połowy. Zakładamy p błędów
w każdej połowie i zero błędów na `ell` wybranych pozycjach reszty (okno
kolizji). Pary podzbiorów (A z pierwszej, B z drugiej połowy) szukamy przez
kolizje sum kolumn na `ell` bitach (tablica), zamiast sprawdzać wszystkie
C(k/2, p)^2 par. Szczegóły i rdzeń w `sd_collision.py`.

sd-stern-p1   p = 1 błąd w każdej połowie (2 w I)
sd-stern-p2   p = 2 błędy w każdej połowie (4 w I)

Licznik: iteracje ISD (jak w sd-prange i sd-lee-brickell-*).
"""

from pqcbench.attacks.sd_collision import _SdCollision
from pqcbench.core import register_attack


@register_attack
class SdSternP1(_SdCollision):
    name = "sd-stern-p1"
    p = 1
    extended = False


@register_attack
class SdSternP2(_SdCollision):
    name = "sd-stern-p2"
    p = 2
    extended = False
