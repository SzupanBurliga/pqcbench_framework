from pqcbench.attacks.lwe_primal import _LwePrimal
from pqcbench.core import register_attack


@register_attack
class LwePrimalBKZ30(_LwePrimal):
    name = "lwe-primal-bkz30"
    ops_unit = "węzły enumeracji w BKZ"
    block_size = 30
