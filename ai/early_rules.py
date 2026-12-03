"""Opt-in shared early-era rules; only public/own information is used."""
from dataclasses import replace
from itertools import combinations
from ai.observation import Card, Monster
from ai.early_effects import POT, CHARITY, REBORN, RAIGEKI, CHANGE, SWORDS, YAMI, TRAP_HOLE, TWO_PRONGED, BUG
from ai.floodgates import from_view, card_activation_state, delayed_spell_value

HANE_HANE = 7089711
TRAP_MASTER = 46461247
RULE_PILOTS = frozenset({"yugi_cpu01", "yugi_cpu02", "yugi_cpu03", "yugi_cpu04", "yugi_cpuj", "yugi_cpujj", "yugi_cpuk", "yugi_cpukk", "kaiba_blueeyes", "kaiba_deck", "kaiba_dragon", "kaiba_equip", "kaiba_fusion", "kaiba_gensaku", "kaiba_hand"})
REAPER = 33066139
BACKROW_FLIPS = frozenset({TRAP_MASTER, REAPER})
KURIBOH = 40640057
SPELLBINDING = 18807108
SIMPLE_HEAL = {84257639:1000}
SIMPLE_BURN = {73134081:600, 19523799:800, 46130346:500, 76103675:200}
from ai.exodia import EXODIA
MIRROR_FORCE = 44095762
WALL_OF_ILLUSION = 13945283
CARD_DESTRUCTION = 72892473
WABOKU = 12607053
DARK_HOLE = 53129443
FISSURE = 66788016
REINFORCEMENTS = 17814387
FLIP_REMOVAL = {BUG, HANE_HANE, 93920745}
RESET_FLIPS = {34124316, 79106360, 78706415}
SIMPLE_FIELDS = {
    YAMI: (2 | 8, 4),
    86318356: (1 | 0x8000, 0),  # Sogen
    87430998: (0x800 | 0x4000 | 0x400, 0),  # Forest
    23424603: (0x10 | 0x100 | 0x10000, 0),  # Wasteland
    50913601: (0x2000 | 0x1000 | 0x200, 0),  # Mountain
    22702055: (0x20000 | 0x40000 | 0x40 | 0x1000, 0x20 | 0x80),  # Umi
}
DANGEROUS = {77585513, 84636823, 64631466, 81480460, 81480461,
             74131780, 31305911, 34124316, 79106360, 78706415}
SPECIAL = 0x40 | 0x80 | 0x2000 | 0x800000 | 0x4000000 | 0x2000000
VOLUNTARY = {"end_phase", "battle_phase", "main_phase_2", "pass_chain", "no", "cancel_selection"}
SPELL_VALUES = {POT:100, CHARITY:95, REBORN:90, RAIGEKI:95, CHANGE:85, SWORDS:65, YAMI:35,
                TRAP_HOLE:55, TWO_PRONGED:32, MIRROR_FORCE:80, SPELLBINDING:65, KURIBOH:55, WABOKU:65, CARD_DESTRUCTION:35, DARK_HOLE:80, FISSURE:65, REINFORCEMENTS:55,
                **{code:45 for code in SIMPLE_HEAL}, **{code:45 for code in SIMPLE_BURN}}


def is_monster(c, v):
    return c is not None and bool(dict(v.card_types).get(c.code, 1 if c.level > 0 else 0) & 1)


def is_flip(c, v):
    return c is not None and (c.code in FLIP_REMOVAL | RESET_FLIPS | BACKROW_FLIPS or bool(dict(v.card_types).get(c.code, 0) & 0x200000))


def normal_monster(c, v):
    return is_monster(c, v) and not dict(v.card_types).get(c.code, 0) & SPECIAL


def field_codes(v):
    own = v.active_own_backrow if v.active_own_backrow is not None else v.own_face_up_backrow
    enemy = v.active_opposing_backrow if v.active_opposing_backrow is not None else v.opposing_backrow
    types = dict(v.card_types)
    def is_field(code):
        return code is not None and (code in SIMPLE_FIELDS or types.get(code, 0) & 0x80000)
    return tuple(c for c in own if is_field(c)), tuple(c for c in enemy if is_field(c))


def field_delta(code, c, v):
    if c is None or code not in SIMPLE_FIELDS:
        return 0
    plus, minus = SIMPLE_FIELDS[code]
    race = dict(v.races).get(c.code, 0)
    return 200 * (bool(race & plus) - bool(race & minus))


def boosted(c, v):
    if c is None or from_view(v).spell_negated:
        return c
    own, enemy = field_codes(v)
    delta = sum(field_delta(code, c, v) for code in own + enemy)
    return replace(c, attack=max(0, c.attack + delta), defense=max(0, c.defense + delta))


def simple_field_worthwhile(code, v):
    own, enemy = field_codes(v)
    if code not in SIMPLE_FIELDS or code in own or (v.classic_field_spells and code in enemy):
        return False
    # In modern rules the opposing Field Spell remains active.
    replaced=own+enemy if v.classic_field_spells else own
    def changes(row):
        result = []
        for m in row:
            if m.card is None:
                continue
            delta = field_delta(code,m.card,v) - sum(field_delta(old,m.card,v) for old in replaced)
            if delta:
                # A fixed base stat makes comparison independent of the
                # currently active field and avoids replacement ping-pong.
                base = (dict(v.original_attacks).get(m.card.code,m.card.attack) if m.in_attack else
                        dict(v.original_defenses).get(m.card.code,m.card.defense))
                result.append((base,delta))
        return result
    ours, theirs = changes(v.own), changes(v.opposing)
    if ours:
        strongest = max(value for value,_ in ours)
        if sum(delta for value,delta in ours if value == strongest) < 0:
            return False
    if own:
        # Never replace an unrelated Field Spell with an unmodelled effect.
        if any(old not in SIMPLE_FIELDS for old in own):
            return False
        return sum(delta for _,delta in ours) - sum(delta for _,delta in theirs) > 0
    # Keep the agreed historical rule for taking away an enemy field, and
    # do not activate for a monster merely waiting in the hand.
    return any(field_delta(code,m.card,v)>0 for m in v.own if m.card) or bool(enemy and v.classic_field_spells)


def enemy_threat(v):
    return max((m.card.attack for m in v.opposing if m.face_up and m.card and not m.cannot_attack
                and (m.in_attack or not m.cannot_change_position)), default=0)


def target_stat(m):
    return (m.card.attack if m.in_attack else m.card.defense) if m.card else None


def beats(attack, target, slot=None):
    value = target_stat(target)
    return value is not None and attack > value and not target.battle_protection and (
        slot is None or slot not in target.protected_against)


def removable(target, targeted=True):
    return not target.effect_protection and (not targeted or not target.effect_target_restricted)


def flip_removable(code, target, v):
    if code == HANE_HANE:
        # The native flag is EFFECT_INDESTRUCTABLE_EFFECT, not immunity
        # to non-destruction effects such as returning a card to the hand.
        return not target.effect_target_restricted
    return removable(target)


def bounce_priority(target, v):
    if target.card is None:
        return 0
    flags = dict(v.card_types).get(target.card.code, 0)
    return 40 if flags & SPECIAL else 25 if target.card.level > 4 else 0


IMPORTANT_TRAPS = frozenset({61740673,51452091,18807108,18807109,58921041,88279736,82732705})


def trap_master_targets(v):
    """Public enemy targets: face-up traps and unknown sets, never peek."""
    types = dict(v.card_types)
    if v.backrow_slots:
        return tuple((slot, code, face) for enemy,slot,code,face in v.backrow_slots
                     if enemy and (not face or types.get(code,0)&4))
    return tuple((i,code,code is not None) for i,code in enumerate(v.opposing_backrow)
                 if code is None or types.get(code,0)&4)


def trap_master_target_rank(c, v):
    types = dict(v.card_types)
    record = next(((code,face) for enemy,slot,code,face in v.backrow_slots
                   if enemy == c.opposing_target and slot == c.slot), None)
    code,face = record if record is not None else (c.card.code if c.card else None, bool(c.card))
    typ = types.get(code,0)
    if c.opposing_target:
        if face and typ&4:
            from ai.floodgates import BACKROW_GATES
            return 500 if code in BACKROW_GATES or code in IMPORTANT_TRAPS else 350
        return 200 if not face else -10000
    if not face and typ&2:
        return 100  # reveal our own known Spell without losing it
    return -100 - SPELL_VALUES.get(code, 35) if typ&4 else -1000


def normal_available(v):
    return v.normal_available or v.opponent_turn


def temporary_tribute(v,m):
    return m.slot in v.stolen_slots and m.slot not in v.equipped_control_slots


def material_cost(m, v):
    if temporary_tribute(v,m):
        return -10000
    if m.card is None:
        return 25
    if v.exodia_possible and m.card.code in EXODIA:
        return 10000
    if m.card.code in (26202165,78010363) and m.slot not in v.stolen_slots:
        return 2  # both search when sent from field to GY, even as tribute
    if m.card.code == 95178994:
        return 8  # inexpensive body generated by Giant Germ
    if m.card.code == WALL_OF_ILLUSION and not m.disabled and not from_view(v).monster_negated:
        return 65
    if is_flip(m.card, v) and m.face_up:
        return 0
    if is_flip(m.card, v) and not from_view(v).monster_negated:
        return 65
    if m.cannot_attack:
        return 5 + m.card.defense / 250
    equip_cost=20*sum(not source and not enemy and slot==m.slot for source,enemy,slot,_ in v.equip_links)
    return 10 + max(m.card.attack, m.card.defense * .8) / 100 + m.card.defense / 10000 + equip_cost


def offensive_control(v):
    """Public offensive advantage; a set monster alone never implies danger.

    Temporary Change of Heart attackers alone are not lasting control.
    Face-up defense walls, battle immunity and real attack restrictions
    remain relevant. Unknown sets are evaluated separately for attacks.
    """
    attackers=tuple(m for m in v.own if m.card and m.face_up and m.in_attack
                    and not m.cannot_attack and not temporary_tribute(v,m))
    if not attackers:
        return False
    strongest=max(m.card.attack for m in attackers)
    if strongest<=enemy_threat(v):
        return False
    if not v.opposing and strongest<1500:
        return False
    # A set monster is an attack target, not a visible offensive threat.
    # Do not infer ATK/DEF or choose a defensive stance from a hidden set.
    # Even a publicly remembered identity does not make a face-down body
    # a reason to retreat. Actual attack/target policies remain separate.
    for target in v.opposing:
        if not target.face_up or target.card is None:
            continue
        if not any(beats(m.card.attack,target,m.slot) for m in attackers):
            return False
    from ai.predictive import initial, battle_restricted
    if not v.opponent_turn and not v.main_phase_2 and battle_restricted(initial(v)):
        return False
    return True


INVITATION_CODE=52675689

def invitation_lock_target(v, row=None):
    """A useful live lock, not a mere 1500-ATK tribute upgrade."""
    if from_view(v).monster_negated:return None
    row=v.own if row is None else tuple(row)
    candidates=tuple(t for t in v.opposing if t.face_up and t.card and t.in_attack
                     and not t.cannot_attack and not t.effect_target_restricted
                     and t.card.attack>=1500 and t.card.attack>=boosted(next(
                         (c for c in v.hand if c.code==INVITATION_CODE),
                         Card(INVITATION_CODE,1500,1800,5)),v).attack
                     and not any(m.card and m.face_up and m.in_attack and not m.cannot_attack
                                 and beats(m.card.attack,t,m.slot) for m in row))
    return max(candidates,key=lambda t:t.card.attack,default=None)


def invitation_material(v,m):
    """Prefer a cheap body for an otherwise unanswered attacker."""
    if v.exodia_possible and m.card and m.card.code in EXODIA:return False
    if temporary_tribute(v,m):return True
    target=invitation_lock_target(v,tuple(n for n in v.own if n!=m))
    if target is None:return False
    if v.normal_available and len(v.own)<5 and v.battle_available and not v.main_phase_2:
        # A normal summon that can attack through the target preserves the
        # material and removes the threat outright.
        from ai.predictive import initial, battle_restricted
        if not battle_restricted(initial(v)) and any(
                normal_monster(h,v) and h.level<=4 and not is_flip(h,v)
                and h.code!=KURIBOH and not(v.exodia_possible and h.code in EXODIA)
                and beats(boosted(h,v).attack,target) for h in v.hand):
            return False
    # Preserve the attacker that could already beat the proposed target,
    # and do not trade a strong body merely to lock a lesser one.
    if m.card and m.face_up and m.in_attack and not m.cannot_attack and m.card.attack>=target.card.attack:
        return False
    remaining=tuple(n for n in v.opposing if n!=target)
    # A second stronger unblocked enemy would simply kill Invitation.
    return not any(t.card and t.face_up and t.in_attack and not t.cannot_attack
                   and t.card.attack>1500 and not any(n.card and n.face_up and n.in_attack and not n.cannot_attack
                     and n.card.attack>t.card.attack for n in v.own if n!=m) for t in remaining)


def tribute_groups(c, v, row=None, defensive=False):
    """Eligible tribute groups, ordered by actual material cost."""
    if c is None or not normal_monster(c, v) or c.level <= 4:
        return ()
    row = v.own if row is None else tuple(row)
    summoned = boosted(c, v)
    needed = 2 if c.level >= 7 else 1
    threat = enemy_threat(v)
    result = []
    upper=defensive and offensive_control(v if row==v.own else replace(v,own=row))
    from ai.consequences import unsafe_materials
    for group in combinations(row, needed):
        if unsafe_materials(v,tuple(m.slot for m in group)):continue
        own = [m for m in group if not temporary_tribute(v,m)]
        if defensive:
            # A larger DEF number alone is not an upgrade. Do not trade a
            # usable attacker (or its equipment) for a weaker face-down
            # body when it can already handle the public board.
            valuable=[m for m in own if m.card and (
                (m.face_up and m.in_attack and not m.cannot_attack and m.card.attack>=summoned.attack
                 and (not threat or m.card.attack>=threat or any(beats(m.card.attack,t,m.slot) for t in v.opposing)))
                or any(not source and not enemy and idx==m.slot for source,enemy,idx,_ in v.equip_links))]
            # Do not consume a permanent body for a pure DEF upgrade
            # while already controlling the board, even if its ATK is a
            # little lower than that of the proposed tribute monster.
            # Searchers and meaningful backrow FLIP effects retain their
            # tactical exceptions, subject to the valuable-body guard.
            searcher_exchange=bool(own) and all(m.card and m.card.code in (26202165,78010363)
                                for m in own) and not from_view(v).monster_negated
            meaningful_reaper=c.code==REAPER and not from_view(v).monster_negated and any(
                face and code in IMPORTANT_TRAPS for _,code,face in trap_master_targets(v))
            unnecessary_wall=upper and bool(own) and not searcher_exchange and not meaningful_reaper
            if valuable or unnecessary_wall:
                # Emergency exception: a genuine new defense must prevent
                # otherwise visible lethal, not just improve printed DEF.
                remaining=tuple(m for m in row if m not in group)
                slot=next(i for i in range(5) if all(m.slot!=i for m in remaining))
                future=replace(v,own=remaining+(Monster(slot,summoned,False,False),),
                               stolen_slots=tuple(i for i in v.stolen_slots if all(m.slot!=i for m in group)),
                               normal_available=False)
                if not (projected_incoming(v)>=v.life>projected_incoming(future)):
                    continue
            # Backrow removal on a tribute FLIP is an exception to the
            # usual defensive-wall test, especially for borrowed material.
            reaper_removal = c.code == REAPER and not from_view(v).monster_negated and any(
                face and code in IMPORTANT_TRAPS for _,code,face in trap_master_targets(v))
            borrowed = c.code == REAPER and any(temporary_tribute(v,m) for m in group)
            wall = (threat > 0 and summoned.defense >= threat and summoned.defense > summoned.attack
                    and not any(m.card and m.card.defense >= summoned.defense for m in own)
                    and not any(m.card and m.card.defense >= threat for m in row if m not in group and not m.in_attack))
            if not (wall or reaper_removal or borrowed or not own):
                continue
            # A normal Set is cheaper than sacrificing a permanent body
            # for no better wall. Live FLIP/control conversion is separate.
            if wall and own and not reaper_removal and not borrowed and len(row)<5:
                cheap=tuple(h for h in v.hand if normal_monster(h,v) and h.level<=4 and h.code!=KURIBOH
                            and not(v.exodia_possible and h.code in EXODIA))
                if any(boosted(h,v).defense>=summoned.defense for h in cheap):continue
                # Preserve a useful attacker plus a second body, even if
                # the cheaper blocker has less DEF. Only use this relaxed
                # test against a single visible attack threat, with no
                # projected loss of LP relative to the tribute wall.
                if any(m.card and m.face_up and m.in_attack and not m.cannot_attack and m.card.attack>=1500 for m in own):
                    threats=tuple(t for t in v.opposing if t.face_up and t.card and not t.cannot_attack)
                    if len(threats)==1:
                        remaining=tuple(m for m in row if m not in group)
                        a=next(i for i in range(5) if all(m.slot!=i for m in remaining))
                        z=next(i for i in range(5) if all(m.slot!=i for m in row))
                        costly=replace(v,own=remaining+(Monster(a,summoned,False,False),),normal_available=False)
                        for h in cheap:
                            alternative=replace(v,own=row+(Monster(z,boosted(h,v),False,False),),normal_available=False)
                            if projected_incoming(alternative)<v.life and projected_incoming(alternative)<=projected_incoming(costly):
                                break
                        else:
                            alternative=None
                        if alternative is not None:continue
        else:
            if c.code==INVITATION_CODE and len(group)==1 and invitation_material(
                    v if row==v.own else replace(v,own=row),group[0]):
                result.append(group)
                continue
            if any(m.card and m.card.attack >= summoned.attack for m in own):
                continue
            pressure = sum(m.card.attack for m in own if m.card and m.in_attack and m.face_up and not m.cannot_attack)
            breaks_wall = any(beats(summoned.attack, t) and not any(
                n.card and n.in_attack and n.face_up and not n.cannot_attack and beats(n.card.attack, t, n.slot)
                for n in row) for t in v.opposing)
            if pressure >= summoned.attack and not breaks_wall:
                continue
            if own and threat > summoned.attack and not any(beats(summoned.attack, t) for t in v.opposing):
                continue
        result.append(group)
    return tuple(sorted(result, key=lambda group: (sum(material_cost(m, v) for m in group), tuple(m.slot for m in group))))


def possible_normals(v):
    if not normal_available(v):
        return ()
    result = []
    for c in v.hand:
        if not normal_monster(c, v) or is_flip(c, v) or c.code == KURIBOH or (v.exodia_possible and c.code in EXODIA):
            continue
        if c.level <= 4 and len(v.own) < 5:
            result.append((boosted(c, v), ()))
        elif c.level > 4:
            groups = tribute_groups(c, v)
            if groups:
                result.append((boosted(c, v), groups[0]))
    return tuple(result)


def spell_ready(code, v, next_turn=False):
    r = from_view(v)
    if r.spell_negated or r.spell_prohibited:
        return False
    codes={83764718,83764719} if code in (83764718,83764719) else {code}
    if any(c.code in codes for c in v.ready_set_spells) or (next_turn and codes.intersection(v.set_spell_codes)):
        return True
    return not r.spell_delayed and any(c.code in codes for c in v.hand)


def grave_monsters(v):
    # Unknown proper-summon prerequisites are not assumed. Native targets
    # are used when the actual revival prompt arrives.
    return tuple(c for c in v.own_grave + v.opposing_grave if normal_monster(c, v))


def battle_out(v, target, include_hand=True):
    for m in v.own:
        if not m.card or m.cannot_attack:
            continue
        if not (m.face_up and m.in_attack) and (m.cannot_change_position or (
                not v.opponent_turn and m.slot in v.position_locks)):
            continue
        if is_flip(m.card, v) and not m.face_up:
            continue
        if beats((m.card if m.face_up else boosted(m.card,v)).attack, target, m.slot):
            return True
    return include_hand and any(beats(c.attack, target) for c, _ in possible_normals(v))


def tribute_followup(v, c, borrowed=False):
    if not v.normal_available or v.opponent_turn or len(v.own) >= 5:
        return False
    slot = next(i for i in range(5) if all(m.slot != i for m in v.own))
    body = Monster(slot, c if borrowed else boosted(c, v), c is not None, c is not None and not is_flip(c, v))
    future = replace(v, own=v.own + (body,), stolen_slots=v.stolen_slots + ((slot,) if borrowed else ()))
    for h in v.hand:
        if not normal_monster(h, v) or h.level <= 4 or (v.exodia_possible and h.code in EXODIA):
            continue
        for defense in (False, True):
            groups = tribute_groups(h, future, defensive=defense)
            if groups and body in groups[0]:
                return True
    return False


def has_out(v, target, include_delayed=True, exclude=()):
    if battle_out(v, target):
        return True
    if v.extra_cards:
        from ai.early_fusion import fusion_out
        if fusion_out(v, target, exclude):
            return True
    if len(v.own) < 5 and REBORN not in exclude and spell_ready(REBORN, v, v.opponent_turn):
        if any(not is_flip(c, v) and beats(boosted(c, v).attack, target) for c in grave_monsters(v)):
            return True
    if RAIGEKI not in exclude and removable(target, False) and spell_ready(RAIGEKI, v, v.opponent_turn):
        return True
    if FISSURE not in exclude and target.face_up and target.card and removable(target,False) and spell_ready(FISSURE,v,v.opponent_turn):
        # The lowest current ATK is constrained by the effect. Do not
        # assume that Fissure will remove a stronger opposing monster.
        visible=tuple(m for m in v.opposing if m.face_up and m.card)
        if visible and all(m==target or m.card.attack>target.card.attack for m in visible):
            return True
    if DARK_HOLE not in exclude and removable(target,False) and spell_ready(DARK_HOLE,v,v.opponent_turn):
        if not any(removable(m,False) and m.slot not in v.stolen_slots for m in v.own):
            return True
    if CHANGE not in exclude and len(v.own) < 5 and spell_ready(CHANGE, v, v.opponent_turn):
        future = replace(v, normal_available=normal_available(v), opponent_turn=False,
                         opposing=tuple(m for m in v.opposing if m.slot != target.slot))
        if not target.effect_target_restricted and tribute_followup(future, target.card if target.face_up else None, borrowed=True):
            return True
        if any(m.slot != target.slot and m.face_up and m.card and not m.cannot_attack and not m.effect_target_restricted
               and beats(m.card.attack, target) for m in v.opposing):
            return True
    if from_view(v).monster_negated:
        return False
    def relevant(c):
        return c is not None and ((c.code in FLIP_REMOVAL and flip_removable(c.code, target, v))
                                  or (c.code in RESET_FLIPS and removable(target, False)))
    if any(not m.face_up and not m.disabled and relevant(m.card) and (
            include_delayed or not v.opponent_turn and m.slot not in v.position_locks and not m.cannot_change_position)
           for m in v.own):
        return True
    return include_delayed and normal_available(v) and len(v.own) < 5 and any(relevant(c) for c in v.hand)


def wall_holds(v):
    threat = enemy_threat(v)
    return threat > 0 and any(m.card and not m.in_attack and m.card.defense >= threat for m in v.own)


def projected_incoming(v, excluded=()):
    from ai.predictive import battle_rollout, ready_slots
    enemy = tuple(replace(m, in_attack=True) if not m.cannot_change_position else m
                  for m in v.opposing if m.face_up and m.card and m.slot not in excluded)
    own = tuple(m for m in v.own if not temporary_tribute(v,m))
    if v.opposing_attack_declarations_blocked or v.own_battle_protected:
        return 0
    if SWORDS in v.own_face_up_backrow and not from_view(v).spell_negated:
        return 0
    result = battle_rollout(enemy, own, v.opposing_life, v.life, ready_slots(enemy))
    return max(0, v.life - result.enemy_life)


def on_defensive(v, exclude=()):
    threat = enemy_threat(v)
    if threat <= 0:
        return False
    if wall_holds(v) and not any(m.in_attack and m.card and m.card.attack < threat for m in v.own):
        return False
    threats = tuple(m for m in v.opposing if m.face_up and m.card and not m.cannot_attack
                    and (m.in_attack or not m.cannot_change_position))
    from ai.early_defense import defensive_out
    return any(not defensive_out(v, t, exclude=exclude, include_delayed=False) for t in threats) and (
        threat > max((m.card.attack for m in v.own if m.card and m.face_up and not m.cannot_attack), default=0)
        or projected_incoming(v) > 0)


# Major swing cards outrank ordinary monsters during discard decisions.
PROTECTED_DISCARDS = {RAIGEKI, DARK_HOLE, CHANGE, REBORN, 83764719, POT, CHARITY,
                      45986603, 70828912, 18144507, 19613556, MIRROR_FORCE, SWORDS,
                      511000824, 511000825, 83555666, 57728570}

def protected_discard(c,v):
    return c.code in PROTECTED_DISCARDS or c.code in v.crush_card_codes

def hand_card_value(c, v):
    if c.code in EXODIA:
        return 10000 if v.exodia_possible else 8
    if protected_discard(c,v):
        return max(120,SPELL_VALUES.get(c.code,0))
    if c.code in SPELL_VALUES:
        return SPELL_VALUES[c.code]
    if v.extra_cards:
        from ai.early_fusion import POLY
        from ai.predictive import FUSIONS
        recipes = [FUSIONS[f.code] for f in v.extra_cards if f.code in FUSIONS]
        if c.code == POLY:
            return 65 if recipes else 12
        if any(c.code in recipe for recipe in recipes) and spell_ready(POLY, v, v.opponent_turn):
            return 60
    if is_flip(c, v):
        return 55 if c.code == BUG else 45
    if not is_monster(c, v):
        return 35
    if c.code in {40374923, 33064647, 56342351, 92731455}:
        return 12
    value = max(c.attack, c.defense * .9) / 100 + (12 if c.level <= 4 else -8 if c.level >= 7 else 0)
    if c.code == 70781052:
        value = 62
    elif c.code in {50930991, 15025844, 13039848}:
        value = max(value, 48)
    return value



MORPHING_JAR = 33508719

def morphing_jar_priority(v, *, mill=False, slot=None, hand=None):
    """Voluntary Flip Summon priority, on the rule-pilot action scale.

    Evaluate the board independently of hand sizes. The Jar itself is
    excluded from the control estimate; its weak body is not an advantage.
    No unrevealed enemy identities are needed.
    """
    if from_view(v).monster_negated or v.deck_count < 5:
        return -10000
    if v.opposing_deck_count < 5:
        return 20000
    if v.deck_count == 5:
        return -10000
    if v.opposing_deck_count == 5:
        return 1500

    hand = v.hand if hand is None else tuple(hand)
    ours = tuple(m for m in v.own if not (
        m.card and m.card.code == MORPHING_JAR and not m.face_up
        and (slot is None or m.slot == slot)))
    theirs = v.opposing
    from ai.evaluation import board_value

    def strongest(row):
        return max((m.card.attack for m in row if m.card and m.face_up
                    and not m.cannot_attack
                    and (m.in_attack or not m.cannot_change_position)), default=0)

    own_attack, enemy_attack = strongest(ours), strongest(theirs)
    advantage = (board_value(ours) - board_value(theirs)
                 + (own_attack - enemy_attack) / 1400
                 + .25 * (len(v.own_backrow) - len(v.opposing_backrow)))
    known_blocker = max((target_stat(m) or 0 for m in theirs), default=0)
    # A publicly known route to lethal beats a speculative hand refresh.
    if (v.battle_available and not v.opponent_turn and not theirs
            and not v.attack_declarations_blocked and not v.opposing_battle_protected
            and not v.opposing_backrow
            and sum(m.card.attack for m in ours if m.card and m.face_up
                    and m.in_attack and not m.cannot_attack and not m.cannot_direct_attack
                    and (v.battle_ready_slots is None or m.slot in v.battle_ready_slots))
            >= v.opposing_life):
        return -10000

    # Primarily refill OUR hand. Opponent hand size has a much smaller
    # influence than card gain and board control.
    count = len(hand)
    score = 110 * (5 - count) - 80
    score += 15 * (min(5, v.opposing_hand_count) - 2)
    score -= sum(max(0, min(160, (hand_card_value(c, v) - 55) * 1.5))
                 for c in hand)
    score += max(-280, min(320, -advantage * 95))
    ahead = (advantage >= 1.8 and own_attack > max(enemy_attack, known_blocker)
             and not any(m.card is None for m in theirs))
    # Do not rescue a nearly resource-less opponent while controlling the
    # board. A mill pilot may make an exception near its alternate win.
    mill_close = (mill and v.opposing_deck_count <= 10
                  and v.deck_count > v.opposing_deck_count)
    if ahead and v.opposing_hand_count <= 1 and len(v.opposing_backrow) <= 1 and not mill_close:
        return -10000

    if mill:
        score += 90 + max(0, 20 - v.opposing_deck_count) * 22
        score += max(0, min(60, (v.deck_count - v.opposing_deck_count) * 5))
    if v.deck_count <= 10:
        score -= (11 - v.deck_count) * 35
    if score < 120:
        return -10000
    return min(980, 350 + score)


def discard_cost(indices, v):
    indices = set(indices)
    lost = [c for i, c in enumerate(v.hand) if i in indices]
    kept = [c for i, c in enumerate(v.hand) if i not in indices]
    cost = sum(hand_card_value(c, v) for c in lost)
    for c in lost:
        if any(k.code == c.code for k in kept):
            cost -= 8
    def usable_normal(c):
        return normal_monster(c,v) and c.level <= 4 and not (v.exodia_possible and c.code in EXODIA)
    if any(usable_normal(c) for c in v.hand) and not any(usable_normal(c) for c in kept):
        cost += 75
    if (any(c.code == REBORN for c in kept) or any(c.code == REBORN for c in v.ready_set_spells)) and not from_view(v).spell_negated:
        strongest_grave = max((c.attack for c in grave_monsters(v)), default=0)
        cost -= max((min(40, max(0, c.attack - strongest_grave) / 65)
                     for c in lost if normal_monster(c, v) and c.level > 4 and not is_flip(c, v)), default=0)
    if v.extra_cards:
        from ai.early_fusion import fusion_options
        if fusion_options(v, next_turn=v.opponent_turn) and not fusion_options(
                replace(v, hand=tuple(kept)), next_turn=v.opponent_turn):
            cost += 65
    # Resource and combo bonuses must never outweigh a game-changing
    # spell. An already-achievable alternate win remains more important.
    cost += 1500*sum(protected_discard(c,v) for c in lost)
    # The sole exception is keeping a summon that wins THIS turn on an
    # empty enemy board. Penalize losing every available lethal summon,
    # rather than making powerful spells cheap whenever lethal exists.
    if not v.opposing and v.normal_available and v.battle_available and not v.opponent_turn and not v.main_phase_2:
        from ai.decks.yugi_set1 import clear_lethal
        empty_hand=replace(v,hand=())
        if not clear_lethal(empty_hand,()) and clear_lethal(v,()) and not clear_lethal(replace(v,hand=tuple(kept)),()):
            cost+=2500
    return cost


def best_discards(v, candidates, count):
    return min(combinations(tuple(candidates), count), key=lambda group: (discard_cost(group, v), group))


def mirror_force_worth(v):
    """Evaluate the entire visible attacking row, then the current attack.

    A single attack into a stronger wall or live removal FLIP is not a
    reason to spend Mirror Force. Multiple destructible attackers take
    precedence over the identity of the current attacker.
    """
    if any(code == MIRROR_FORCE for enemy,_,_,code in v.chain_sources if not enemy):
        return False
    reserved = set(v.reserved_removal_slots) | set(v.pronged_reserved_enemy)
    attackers = tuple(m for m in v.opposing if m.face_up and m.in_attack and not m.effect_protection and m.slot not in reserved)
    if len(attackers) >= 2:
        return True
    if not attackers:
        return False
    target = attackers[0]
    attacker = next((m for m in v.opposing if m.slot == v.incoming_attacker_slot), None)
    defender = next((m for m in v.own if m.slot == v.incoming_target_slot), None)
    # A different (already-attacked) enemy may still be worth clearing,
    # but a lone harmless attacking monster should not consume this Trap.
    if attacker is None or attacker.card is None:
        return False
    if target.slot == attacker.slot:
        damage = attacker.card.attack if defender is None else (
            max(0, attacker.card.attack - defender.card.attack) if defender.in_attack and defender.card else 0)
        if damage >= v.life and not v.own_battle_protected:
            return True
        if defender and defender.card:
            defense = defender.card.defense if defender.face_up else boosted(defender.card,v).defense
            if not defender.in_attack and defense >= attacker.card.attack:
                return False
            if (not defender.face_up and not defender.disabled and not from_view(v).monster_negated
                    and defender.card.code in FLIP_REMOVAL and flip_removable(defender.card.code,attacker,v)):
                return False
            stat = defender.card.attack if defender.in_attack else defense
            if attacker.card.attack >= stat and (defender.in_attack or attacker.card.attack > stat):
                if not defender.battle_protection and attacker.slot not in defender.protected_against:
                    if max(defender.card.attack,defender.card.defense) >= 1800 or defender.card.attack >= 1500:
                        return True
    # A single large enemy can be worth removing even if another enemy
    # declared the attack. Do not confuse a wall with a lack of answers.
    if target.card is None:
        return False
    if wall_holds(replace(v,opposing=(target,))) and target.slot == attacker.slot:
        return False
    if not has_out(v,target,include_delayed=False,exclude=(MIRROR_FORCE,)):
        return True
    return False


def conserve_raigeki_mp2(v):
    """Save a one-target Raigeki for MP1 unless the known board is lethal.

    No guesses about future draws or hidden enemy cards. Compare the
    opponent's next attack against the actual surviving defense.
    """
    if not v.main_phase_2 or len(v.opposing)!=1:
        return False
    target=v.opposing[0]
    if not removable(target,False):
        return True
    return not (projected_incoming(v)>=v.life and
                projected_incoming(v,excluded=(target.slot,))<v.life)


def doomed_pronged_slots(v):
    """Own monsters already due to die to an opposing one-sided wipe.

    Only the latest opposing chain link is projected: a later negation
    or a different resolution may save them. Destruction protection,
    existing reservations and temporary control are respected.
    """
    if v.chain_code not in (RAIGEKI,69162969,DARK_HOLE):
        return ()
    if v.chain_is_own and v.chain_code!=DARK_HOLE:
        return ()
    if not any((enemy or code==DARK_HOLE) and code==v.chain_code for enemy,_,_,code in v.chain_sources):
        return ()
    if from_view(v).spell_negated or v.pronged_unconfirmed:
        return ()
    return tuple(m.slot for m in v.own if not m.effect_protection
                 and m.slot not in v.pronged_reserved_own
                 and (v.chain_code in (RAIGEKI,DARK_HOLE) or m.face_up))


def doomed_pronged_targets(v):
    if len(doomed_pronged_slots(v))<2 or v.chain_code==DARK_HOLE:
        return ()
    return tuple(m for m in v.opposing if removable(m)
                 and m.slot not in v.reserved_removal_slots+v.pronged_reserved_enemy)


def offensive_upper_hand(v):
    """Known board advantage; unknown sets do not by themselves imply danger."""
    strongest=max((m.card.attack for m in v.own if m.card and m.face_up and m.in_attack and not m.cannot_attack),default=0)
    threat=max((target_stat(m) or 0 for m in v.opposing if m.face_up),default=0)
    return strongest>0 and strongest>threat


def revival_tribute_followup(v,c):
    """Revival is not a free tribute body: require a meaningful upgrade
    over development without spending the revival spell."""
    if c is None or not v.normal_available or v.opponent_turn or len(v.own)>=5:
        return False
    slot=next(i for i in range(5) if all(m.slot!=i for m in v.own))
    body=Monster(slot,boosted(c,v),True,not is_flip(c,v))
    future=replace(v,own=v.own+(body,))
    upper=offensive_upper_hand(v)
    normals=[boosted(h,v) for h in v.hand if normal_monster(h,v) and h.level<=4 and
             not is_flip(h,v) and h.code!=KURIBOH and not(v.exodia_possible and h.code in EXODIA)]
    low_atk=max((h.attack for h in normals),default=0)
    low_def=max((h.defense for h in normals),default=0)
    threat=enemy_threat(v)
    for h in v.hand:
        if not normal_monster(h,v) or h.level<=4 or is_flip(h,v):
            continue
        card=boosted(h,v)
        if upper and card.attack<2000:
            continue
        for defensive in (False,True):
            if tribute_groups(h,v,defensive=defensive):
                continue  # the revival is not needed to obtain this summon
            for group in tribute_groups(h,future,defensive=defensive):
                if body not in group:
                    continue
                if not defensive and h.code==INVITATION_CODE and invitation_material(future,body):
                    return True
                if defensive:
                    if not upper and threat>0 and card.defense>=threat>low_def and not wall_holds(v):
                        return True
                    continue
                spent=sum(m.card.attack for m in group if m!=body and m.card and m.in_attack and m.face_up and not m.cannot_attack)
                added=card.attack-spent
                breaks=any(beats(card.attack,t) and not battle_out(v,t,include_hand=True) for t in v.opposing)
                if breaks or (card.attack>=2000 and added>=max(1800,low_atk+300) and (upper or not v.opposing or card.attack>=threat)):
                    return True
    return False
