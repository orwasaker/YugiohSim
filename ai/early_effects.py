"""Reusable early-era effect heuristics. Scores use only player-visible data."""
from ai.evaluation import attack_power, strongest_attack

POT, CHARITY, REBORN = 55144522, 79571449, 83764718
RAIGEKI, CHANGE, SWORDS, YAMI = 12580477, 4031928, 72302403, 59197169
TRAP_HOLE, TWO_PRONGED, BUG = 4206964, 83887306, 54652250
TRAPS = {TRAP_HOLE, TWO_PRONGED}
SPELLS = {POT, CHARITY, REBORN, RAIGEKI, CHANGE, SWORDS, YAMI}

def monster_value(card):
    return 12 + max(card.attack, card.defense * .8) / 100 if card else 22

def hand_value(card, view):
    if card.code in SPELLS:
        return {POT:100, CHARITY:85, REBORN:90, RAIGEKI:95, CHANGE:85, SWORDS:65, YAMI:35}[card.code]
    if card.code in TRAPS:
        return 55 if card.code == TRAP_HOLE else 28
    if card.code == BUG:
        return 48
    return max(card.attack, card.defense * .85) / 100 + (8 if card.level <= 4 else -5)

def effect_score(choice, view):
    card = choice.card
    code = card.code if card else choice.source_code
    action = choice.action
    own, opp = view.own, view.opposing
    threat = strongest_attack(opp)
    strength = strongest_attack(own)
    pressure = attack_power(opp)
    if action == "set_spell_trap" and code in TRAPS:
        return 45 if code == TRAP_HOLE else 18
    if action in ("activate", "chain"):
        if code == POT:
            return 10000 if view.deck_count >= 2 else -200
        if code == CHARITY:
            return 9500 if view.deck_count >= 3 else -200
        if code == REBORN:
            candidates = [c for c in view.own_grave + view.opposing_grave if c.code not in SPELLS | TRAPS]
            best = max((c.attack for c in candidates), default=0)
            return 80 + best / 100 if best >= 1500 or not own else 8
        if code == RAIGEKI:
            if not opp: return -100
            if attack_power(own) >= view.opposing_life: return 5000
            return 90 if len(opp) >= 2 or threat > strength else 8
        if code == CHANGE:
            if not opp: return -100
            best = max((m.card.attack for m in opp if m.card), default=0)
            tribute = view.normal_available and any(c.level > 4 and len(own)+1 >= (2 if c.level >= 7 else 1) for c in view.hand)
            if view.battle_available and best + attack_power(own) >= view.opposing_life and len(opp)==1: return 6000
            return 105 if tribute else (65 if view.battle_available and best >= 1500 else -20)
        if code == SWORDS:
            if SWORDS in view.own_face_up_backrow or not opp:
                return -1000
            if pressure >= view.life and not own:
                return 95
            if threat>strength or not own:
                return 58
            # Revealing unknown defenders can support a profitable battle.
            if view.battle_available and any(not m.face_up for m in opp) and strength>=1500:
                return 18
            return -25
        if code == YAMI:
            if YAMI in view.own_face_up_backrow or YAMI in view.opposing_backrow:
                return -1000
            races = dict(view.races)
            def delta(board):
                return sum(1 if races.get(m.card.code) in (2,8) else -1 if races.get(m.card.code)==4 else 0 for m in board if m.card)
            benefit = delta(own)-delta(opp)
            return 16 + benefit * 8 if benefit > 0 else -10
        if code == TRAP_HOLE:
            return 75 if threat >= 1500 or threat >= strength else 15
        if code == TWO_PRONGED:
            cost = sum(sorted(monster_value(m.card) for m in own)[:2])
            return 60 if len(own)>=2 and threat>=2500 and threat>strength and cost<45 else -50
        if code == BUG:
            return 80 if opp else -30
    if action == "grave_target" and card:
        return monster_value(card) + (15 if card.attack > threat else 0)
    if action in ("effect_target", "select_toggle") and view.effect_code in (CHANGE, BUG, TRAP_HOLE, TWO_PRONGED):
        if choice.opposing_target:
            return 100 + monster_value(card)
        return -monster_value(card)
    if action == "effect_group":
        return -sum(monster_value(m.card) for m in own if m.slot in choice.slots)
    if action == "discard" and card:
        return -hand_value(card, view)
    if action == "tribute" and choice.slot in view.stolen_slots:
        return 100
    if action == "tribute_group":
        return sum(100 if m.slot in view.stolen_slots else -monster_value(m.card) for m in own if m.slot in choice.slots)
    return None
