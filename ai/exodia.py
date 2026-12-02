"""Set #4's optional, seeded single-player CPU draw advantage.

No replacement cards or mid-duel stacking. Once the duel starts, native
draws, searches, shuffles, discards and victory conditions work normally.
"""
from collections import Counter

EXODIA = frozenset({33396948, 7902349, 44519536, 70903634, 8124921})
EXODIA_PROFILE = "yugi_cpu04"
BIAS_CHANCE = .75
# Zero-based, half-open ranges, one randomized piece per range.
PIECE_RANGES = ((0,5),(5,8),(8,11),(11,14),(14,18))


def bias_exodia_order(order, rng, chance=BIAS_CHANCE):
    """Return a top-first deck, preserving the original card multiset."""
    counts = Counter(order)
    if len(order) < PIECE_RANGES[-1][1] or any(counts[c] != 1 for c in EXODIA):
        return list(order)
    if rng.random() >= chance:
        return list(order)
    pieces = sorted(EXODIA)
    rng.shuffle(pieces)
    positions = {rng.randrange(start,end): code
                 for (start,end),code in zip(PIECE_RANGES,pieces)}
    other = iter(c for c in order if c not in EXODIA)
    return [positions[i] if i in positions else next(other) for i in range(len(order))]
