"""User-curated field value, separate from hand/discard strength.

Expand this registry deliberately as later eras are tested. The registry
does not imply that position locks negate effects, nor that every listed
monster must be protected at any cost.
"""
VALUABLE_EFFECT_MONSTERS=frozenset({
    64631466, # Relinquished
    44508094, # Stardust Dragon
    72989439, # Black Luster Soldier - Envoy of the Beginning
    82301904, # Chaos Emperor Dragon - Envoy of the End
})
STRONG_ATTACK_THRESHOLD=2200
SPELLBINDING_CIRCLES=frozenset({18807108,18807109})
SHADOW_SPELL=29267084
SINGLE_MONSTER_LOCKS=SPELLBINDING_CIRCLES|{SHADOW_SPELL}

def valuable_monster(m,restored_attack=None):
    if not m or not m.card or not m.face_up:
        return False
    atk=m.card.attack if restored_attack is None else restored_attack
    return (atk>STRONG_ATTACK_THRESHOLD or
            m.card.code in VALUABLE_EFFECT_MONSTERS and not m.disabled)
