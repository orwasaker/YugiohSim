"""Public-board defensive and straightforward life-point effects."""
from dataclasses import replace
from ai.floodgates import from_view
from ai.early_rules import (KURIBOH, SPELLBINDING, SIMPLE_HEAL, SIMPLE_BURN, SWORDS,
    DANGEROUS, boosted, enemy_threat, has_out, battle_out, projected_incoming, wall_holds,
    is_flip, flip_removable, FLIP_REMOVAL, target_stat, normal_available, normal_monster,
    tribute_groups, EXODIA)

# Only visible, active continuous conversion effects are considered.
HEAL_REVERSAL_TRAP = 40633297  # Bad Reaction to Simochi
HEAL_REVERSAL_MONSTER = 67316075  # Nurse Reficule / Darklord Nurse
BURN_REVERSAL = 12298909  # Prime Material Dragon


def simple_lp_value(code,v):
    r = from_view(v)
    active_enemy = v.active_opposing_backrow if v.active_opposing_backrow is not None else v.opposing_backrow
    def live_monster(row,code):
        return not r.monster_negated and any(m.face_up and m.card and m.card.code==code and not m.disabled for m in row)
    prime = any(live_monster(row,BURN_REVERSAL) for row in (v.own,v.opposing))
    if code in SIMPLE_HEAL:
        reversed_heal = (not r.trap_negated and HEAL_REVERSAL_TRAP in active_enemy or
                         live_monster(v.opposing,HEAL_REVERSAL_MONSTER))
        return -10000 if reversed_heal else 1130
    if code in SIMPLE_BURN:
        # Do not speculate about conflicting continuous replacement effects.
        if prime:
            return -10000
        return 1250 if SIMPLE_BURN[code] >= v.opposing_life else 1120
    return -10000


def remaining_enemy(v):
    if not v.opponent_turn:
        return ()
    used = set(v.opposing_attacked_slots)
    if v.incoming_attacker_slot is not None:
        used.add(v.incoming_attacker_slot)
    return tuple(m for m in v.opposing if m.slot not in used and m.face_up and m.in_attack
                 and m.card and not m.cannot_attack)


def incoming_damage(v):
    if v.pending_battle_damage is not None:
        return max(0,v.pending_battle_damage)
    attacker = next((m for m in v.opposing if m.slot==v.incoming_attacker_slot),None)
    defender = next((m for m in v.own if m.slot==v.incoming_target_slot),None)
    if attacker is None or attacker.card is None or v.own_battle_protected:
        return 0
    if defender is None:
        return attacker.card.attack
    if defender.in_attack and defender.card:
        return max(0,attacker.card.attack-defender.card.attack)
    return 0


def kuriboh_worth(v):
    """Use actual native damage when available; save for a worse later hit."""
    damage = incoming_damage(v)
    if damage <= 0:
        return False
    if any(code==KURIBOH and not enemy for enemy,_,_,code in v.chain_sources):
        return False
    if damage >= v.life:
        return True
    # Project whether the current defender remains after damage; Kuriboh
    # does not save it from destruction.
    row = list(v.own)
    attacker = next((m for m in v.opposing if m.slot==v.incoming_attacker_slot),None)
    defender = next((m for m in row if m.slot==v.incoming_target_slot),None)
    if attacker and attacker.card and defender and defender.card:
        dcard = defender.card if defender.face_up else boosted(defender.card,v)
        stat = dcard.attack if defender.in_attack else dcard.defense
        destroyed = attacker.card.attack >= stat if defender.in_attack else attacker.card.attack > stat
        if destroyed and not defender.battle_protection and attacker.slot not in defender.protected_against:
            row.remove(defender)
    future = remaining_enemy(v)
    # Estimate the largest likely later hit against the surviving board,
    # including a direct attack after the current defender is removed.
    later = max((max(0,m.card.attack-min((n.card.attack for n in row if n.in_attack and n.card),default=m.card.attack))
                 if row else m.card.attack for m in future),default=0)
    # Multiple later attacks can open the field even when one blocker remains.
    if future and len(future)>len(row) and row:
        later = max(later,max(m.card.attack for m in future))
    if later > damage and later >= v.life-damage:
        return False  # keep the only damage prevention for the bigger hit
    if later > damage:
        return False
    return damage >= 2000 or (damage >= 1000 and (v.life <= 4000 or damage*3 >= v.life))


def circle_targetable(m,v):
    return bool(m.card and m.face_up and not m.cannot_attack and not m.effect_target_restricted
                and m.slot not in v.reserved_removal_slots + v.pronged_reserved_enemy
                and (m.in_attack or not m.cannot_change_position))


def circle_ready(v):
    r=from_view(v)
    return not (r.trap_negated or r.trap_prohibited) and SPELLBINDING in v.ready_trap_codes


def defensive_out(v,target,exclude=(),include_delayed=True):
    """Temporary attack prevention is not permanent monster removal."""
    if has_out(v,target,include_delayed=include_delayed,exclude=exclude):
        return True
    # The temporary out must address the problem actually posed. A
    # dangerous continuing effect or a defensive blocker isn't removed
    # just because its attack is prevented.
    if target.card and target.card.code in DANGEROUS and not target.disabled and not from_view(v).monster_negated:
        return False
    if not target.in_attack and not v.opponent_turn:
        return False
    if target.cannot_attack or v.own_battle_protected or v.opposing_attack_declarations_blocked:
        return True
    if target.card and target.face_up and target.in_attack:
        # A real wall is a defensive alternative, not a way to remove a
        # monster or disable its continuing effects. Require it to hold
        # against the whole visible attacking row, not just this target.
        threat = enemy_threat(v)
        exposed = any(m.in_attack and m.card and m.card.attack < threat
                      and not m.battle_protection for m in v.own)
        if threat>0 and not exposed:
            if any(m.card and not m.in_attack and
                   (m.card if m.face_up else boosted(m.card,v)).defense>=threat for m in v.own):
                return True
            if normal_available(v):
                for c in v.hand:
                    if not normal_monster(c,v) or is_flip(c,v) or c.code==KURIBOH or (v.exodia_possible and c.code in EXODIA):
                        continue
                    card=boosted(c,v)
                    if card.defense>card.attack and card.defense>=threat and (
                            c.level<=4 and len(v.own)<5 or c.level>4 and tribute_groups(c,v,defensive=True)):
                        return True
    if SPELLBINDING not in exclude and circle_ready(v) and circle_targetable(target,v):
        # One set Circle cannot cover several independent threats.
        other=[m for m in v.opposing if m.slot!=target.slot and circle_targetable(m,v)
               and not has_out(v,m,include_delayed=include_delayed,exclude=exclude)]
        if not other:
            return True
    if SWORDS not in exclude and SWORDS in v.own_face_up_backrow and not from_view(v).spell_negated:
        return True
    return False


def circle_rank(m,v):
    if not circle_targetable(m,v):
        return -1
    attacker = m.slot==v.incoming_attacker_slot
    defender = next((n for n in v.own if n.slot==v.incoming_target_slot),None)
    if v.battle_active and v.opponent_turn and not attacker and m.slot in v.opposing_attacked_slots:
        return -1
    if attacker:
        if incoming_damage(v)>=v.life and not v.own_battle_protected:
            return 1000+m.card.attack/100
        if defender and defender.card:
            card = defender.card if defender.face_up else boosted(defender.card,v)
            stat=card.attack if defender.in_attack else card.defense
            if not defender.in_attack and stat>=m.card.attack:
                return -1
            if (not defender.face_up and not defender.disabled and not from_view(v).monster_negated
                and defender.card.code in FLIP_REMOVAL and flip_removable(defender.card.code,m,v)):
                return -1
            destroyed=m.card.attack>=stat if defender.in_attack else m.card.attack>stat
            if destroyed and not defender.battle_protection and m.slot not in defender.protected_against:
                if max(card.attack,card.defense)>=1800 or card.attack>=1500:
                    return 700+m.card.attack/100
    if not m.in_attack and v.battle_active:
        return -1
    if projected_incoming(v)>=v.life and projected_incoming(v,excluded=(m.slot,))<v.life:
        return 950+m.card.attack/100
    if wall_holds(replace(v,opposing=(m,))):
        return -1
    if not has_out(v,m,include_delayed=False,exclude=(SPELLBINDING,)) and m.card.attack>=1500:
        return 500+m.card.attack/100
    return -1


def circle_worth(v):
    if any(code==SPELLBINDING and not enemy for enemy,_,_,code in v.chain_sources):
        return False
    return max((circle_rank(m,v) for m in v.opposing),default=-1)>0
