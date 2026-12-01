"""Shared PoC-style priority for legal multi-card destruction effects.

The registry specifies the affected zone/position, rather than treating every
destruction effect as a wipe. Extend it for additional archetype-specific wipes.
"""
from ai.backrow_removal import worthwhile_opposing_backrow

HEAVY_STORM = 19613556
FEATHER_DUSTER = 18144506
LIGHTNING_STORM = 14532163
BACKROW_SWEEPS = {HEAVY_STORM, FEATHER_DUSTER, 18144507, 1224927}
OPPOSING_MONSTER_SWEEPS = {12580477}  # Raigeki
FACEUP_MONSTER_SWEEPS = {69162969}  # Lightning Vortex
ATTACK_POSITION_SWEEPS = {44095762}  # Mirror Force
SYMMETRIC_MONSTER_SWEEPS = {53129443, 53582587}  # Dark Hole, Torrential Tribute
SYMMETRIC_FACEUP_SWEEPS = {38411870}  # Needle Ceiling
MASS_TRAPS = {1224927, 44095762, 53582587, 38411870}


def mass_removal_priority(choice, view):
    """Two or more applicable opposing cards: act before normal development.

    Symmetric monster wipes retain a basic own-monster count safeguard.
    Heavy Storm retains the user's unconditional two-opposing-backrow rule.
    """
    code = choice.card.code if choice.card else choice.source_code
    backrow = worthwhile_opposing_backrow(view)
    monsters = sum(not m.effect_protection for m in view.opposing)
    faceup = sum(m.face_up and not m.effect_protection for m in view.opposing)
    attackers = sum(m.in_attack and not m.effect_protection for m in view.opposing)
    if choice.action == "select_option":
        card_code, mode = divmod(choice.source_code, 1 << 20)
        if card_code == LIGHTNING_STORM and mode in (0, 1):
            # Script string 0 destroys attackers; string 1 destroys backrow.
            prefer_backrow = backrow >= 2 or (attackers < 2 and backrow >= attackers)
            return 100000 if mode == int(prefer_backrow) else 1
        return None
    if choice.action not in ("activate", "chain"):
        return None
    count = 0
    if code in BACKROW_SWEEPS:
        count = backrow
    elif code == LIGHTNING_STORM:
        count = backrow if backrow >= 2 else attackers
    elif code in OPPOSING_MONSTER_SWEEPS:
        count = monsters
    elif code in FACEUP_MONSTER_SWEEPS:
        count = faceup
    elif code in ATTACK_POSITION_SWEEPS:
        count = attackers
    elif code in SYMMETRIC_MONSTER_SWEEPS and monsters >= len(view.own):
        count = monsters
    elif code in SYMMETRIC_FACEUP_SWEEPS and faceup >= sum(m.face_up for m in view.own):
        count = faceup
    return 100000 + count if count >= 2 else None
