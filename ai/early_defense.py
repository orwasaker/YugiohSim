"""Public-board defensive and straightforward life-point effects."""
from dataclasses import replace
from ai.floodgates import from_view
from ai.early_rules import (KURIBOH, SPELLBINDING, SIMPLE_HEAL, SIMPLE_BURN, SWORDS,
    DANGEROUS, boosted, enemy_threat, has_out, battle_out, projected_incoming, wall_holds,
    is_flip, flip_removable, FLIP_REMOVAL, target_stat, normal_available, normal_monster,
    tribute_groups, EXODIA, WALL_OF_ILLUSION, WABOKU, CARD_DESTRUCTION,
    POT, CHARITY, REBORN, RAIGEKI, CHANGE, TWO_PRONGED, MIRROR_FORCE, TRAP_HOLE,
    material_cost, removable, hand_card_value, doomed_pronged_slots, doomed_pronged_targets, spell_ready, DARK_HOLE)
from itertools import combinations
from ai.monster_value_policy import SINGLE_MONSTER_LOCKS, SHADOW_SPELL, valuable_monster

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
    """Use Kuriboh on the current hit of at least 1000 battle damage."""
    if v.own_battle_protected or any(not enemy and code==KURIBOH for enemy,_,_,code in v.chain_sources):
        return False
    return incoming_damage(v)>=1000


def circle_targetable(m,v):
    return bool(m.card and m.face_up and not m.cannot_attack and not m.effect_target_restricted
                and not pending_removed(v,m)
                and (m.in_attack or not m.cannot_change_position))


def circle_ready(v):
    r=from_view(v)
    return not (r.trap_negated or r.trap_prohibited) and any(k in SINGLE_MONSTER_LOCKS for k in v.ready_trap_codes)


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
    if target.face_up and target.card and not from_view(v).monster_negated:
        walls = [m for m in v.own if m.card and m.card.code==WALL_OF_ILLUSION and not m.disabled and not m.in_attack]
        if walls and len(v.own)==1 and len(v.opposing)==1:
            return True
        if include_delayed and normal_available(v) and len(v.own)<5 and not v.own and len(v.opposing)==1 and any(c.code==WALL_OF_ILLUSION for c in v.hand):
            return True
    r=from_view(v)
    if WABOKU not in exclude and v.opponent_turn and WABOKU in v.ready_trap_codes and not (r.trap_negated or r.trap_prohibited):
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
    if not SINGLE_MONSTER_LOCKS.intersection(exclude) and circle_ready(v) and circle_rank(target,v)>0:
        # One set Circle cannot cover several independent threats.
        other=[m for m in v.opposing if m.slot!=target.slot and circle_targetable(m,v)
               and not has_out(v,m,include_delayed=include_delayed,exclude=exclude)]
        if not other:
            return True
    if SWORDS not in exclude and SWORDS in v.own_face_up_backrow and not from_view(v).spell_negated:
        return True
    return False


def circle_rank(m,v,code=SPELLBINDING):
    if not circle_targetable(m,v):
        return -1
    attacker = m.slot==v.incoming_attacker_slot
    defender = next((n for n in v.own if n.slot==v.incoming_target_slot),None)
    if v.battle_active and v.opponent_turn and not attacker and m.slot in v.opposing_attacked_slots:
        return -1
    if m.slot in v.pending_attack_lock_slots:
        return -1
    # Emergency first, even for a weak or naturally defensive monster.
    if attacker and v.opponent_turn and v.battle_active and incoming_damage(v)>=v.life and not v.own_battle_protected:
        return 1100+m.card.attack/100
    if projected_incoming(v)>=v.life and projected_incoming(v,excluded=(m.slot,))<v.life:
        return 1050+m.card.attack/100
    if m.card.attack<1500 or m.card.defense>m.card.attack:
        return -10000
    # Shadow Spell's stat reduction can create a meaningful combat out.
    bonus=0
    if code==SHADOW_SPELL and m.in_attack:
        from ai.early_rules import beats
        weakened=replace(m,card=replace(m.card,attack=max(0,m.card.attack-700)))
        if any(a.card and a.face_up and a.in_attack and not a.cannot_attack
               and not beats(a.card.attack,m,a.slot) and beats(a.card.attack,weakened,a.slot)
               for a in v.own):
            bonus=100
    if attacker and v.opponent_turn:
        if defender and defender.card:
            card = defender.card if defender.face_up else boosted(defender.card,v)
            stat=card.attack if defender.in_attack else card.defense
            if not defender.in_attack and stat>=m.card.attack:
                return -1
            if (not defender.face_up and not defender.disabled and not from_view(v).monster_negated
                and defender.card.code in FLIP_REMOVAL and flip_removable(defender.card.code,m,v)):
                return -1
            if defender.card.code==WALL_OF_ILLUSION and not defender.disabled and not from_view(v).monster_negated:
                return -1
            destroyed=m.card.attack>=stat if defender.in_attack else m.card.attack>stat
            if destroyed and not defender.battle_protection and m.slot not in defender.protected_against:
                if max(card.attack,card.defense)>=1800 or card.attack>=1500:
                    return 700+m.card.attack/100+bonus
    if not m.in_attack and v.battle_active:
        return -1
    if wall_holds(replace(v,opposing=(m,))):
        return -1
    if bonus or (not has_out(v,m,include_delayed=False,exclude=tuple(SINGLE_MONSTER_LOCKS))
                 and (m.in_attack or not v.battle_active)):
        return 500+m.card.attack/100+bonus
    return -1


def circle_worth(v,code=SPELLBINDING):
    if any(k in SINGLE_MONSTER_LOCKS and not enemy for enemy,_,_,k in v.chain_sources):
        return False
    return max((circle_rank(m,v,code) for m in v.opposing),default=-1)>0


def pending_attack_stop(v):
    """Recognize specific pending effects, not arbitrary friendly links."""
    if v.incoming_attacker_slot is None:
        return False
    r=from_view(v)
    if r.trap_negated or r.trap_prohibited:
        return False
    if v.incoming_attacker_slot in v.pending_attack_lock_slots:
        return True
    attacker=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot),None)
    return any(not enemy and (k in (12607053,14315573)
               or k==MIRROR_FORCE and attacker and attacker.face_up and attacker.in_attack
               and not attacker.effect_protection)
               for enemy,_,_,k in v.chain_sources)


def mirror_force_rank(v):
    """Single strong threat is sufficient, as is any preventable lethal hit."""
    if not v.opponent_turn or not v.battle_active or v.incoming_attacker_slot is None:
        return -10000
    attacker=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot),None)
    if not attacker or not attacker.card or not attacker.face_up or not attacker.in_attack or attacker.effect_protection:
        return -10000
    if pending_attack_stop(v) or pending_removed(v,attacker):
        return -10000
    if incoming_damage(v)>=v.life and not v.own_battle_protected:
        return 1200
    # Do not require a second enemy monster to destroy a major threat.
    if valuable_monster(attacker):
        defender=next((m for m in v.own if m.slot==v.incoming_target_slot),None)
        if defender and defender.card and not defender.in_attack:
            card=defender.card if defender.face_up else boosted(defender.card,v)
            if card.defense>=attacker.card.attack:
                return -10000
            if (not defender.disabled and not from_view(v).monster_negated and
                    (defender.card.code==WALL_OF_ILLUSION or
                     not defender.face_up and defender.card.code in FLIP_REMOVAL and
                     flip_removable(defender.card.code,attacker,v))):
                return -10000
        return 1010+attacker.card.attack/100
    return -10000


def pending_removed(v,m):
    """Public chain commitments, never infer hidden targets."""
    # The per-chain target tracker works for every deck profile and
    # excludes challenged/finished links. Legacy slot reservations are
    # only a fallback when no chain-level observation is provided.
    from ai.chain_defense import pending_links, destroys
    if m.slot in v.pronged_reserved_enemy:
        return True
    if v.pending_defensive_links is None and m.slot in v.reserved_removal_slots:
        return True
    if any(m.slot in destroys(v,code,targets) for code,targets in pending_links(v)):
        return True
    if m.effect_protection:return False
    r=from_view(v)
    return any((code==DARK_HOLE and not r.spell_negated) or
               (code==34124316 and not r.monster_negated and not any(
                   a.slot==slot and a.disabled for a in (v.opposing if enemy else v.own))) or
               (not enemy and ((code==RAIGEKI and not r.spell_negated) or
                (code==MIRROR_FORCE and m.face_up and m.in_attack and not r.trap_negated)))
               for enemy,_,slot,code in v.chain_sources)


def _pronged_board_value(m,v):
    """Value the body that will actually be lost, not just its ATK."""
    from ai.predictive import combat_value
    if m.slot in v.stolen_slots:
        return 0.0
    if m.card and v.exodia_possible and m.card.code in EXODIA:
        return 10000.0
    if m.card and is_flip(m.card,v) and m.face_up:
        return .7
    value=combat_value(m if m.face_up or not m.card else replace(m,card=boosted(m.card,v)))
    if m.card and m.card.code==WALL_OF_ILLUSION and not m.disabled and not from_view(v).monster_negated:
        value+=.8
    return value


def _pronged_profitable(v,group,target,doomed,incoming,after):
    """Require a worthwhile exchange even when no other out is available."""
    from ai.predictive import combat_value
    if not target.face_up or not target.card:
        return False
    dangerous=target.card.code in DANGEROUS and not target.disabled and not from_view(v).monster_negated
    # Ordinary exchanges must obey the explicit minimums. A defender
    # requires three available bodies before paying the two-monster cost.
    if target.in_attack:
        if target.card.attack<1600:
            return False
    elif len(v.own)<3:
        return False
    active_attacker=(target.in_attack and not target.cannot_attack and
                     not v.own_battle_protected and not v.opposing_attack_declarations_blocked)
    if target.in_attack and not active_attacker and not dangerous:
        return False
    material_values=[0.0 if m.slot in doomed else _pronged_board_value(m,v) for m in group]
    cost=sum(material_values)+1.0  # also expend the Trap itself
    gain=combat_value(target)+(.6 if target.card.level>4 else 0)+ (1.5 if dangerous else 0)
    if not target.in_attack and not dangerous:
        # A known wall should be cleared only if we retain a useful
        # attacker that could exploit the opening but cannot beat it.
        survivors=tuple(m for m in v.own if m not in group and m.face_up and m.in_attack
                        and m.card and not m.cannot_attack and m.slot not in v.stolen_slots)
        if not survivors or any(m.card.attack>target.card.defense for m in survivors):
            return False
        if len(v.opposing)==1:
            gain+=min(1.5,sum(m.card.attack for m in survivors)/1800)
    # Discount at most one body actually vulnerable to this attacker.
    # This is a conservative allowance for a loss we would likely take
    # anyway, not a claim that every exposed monster is doomed.
    if active_attacker and (not v.opponent_turn or target.slot not in v.opposing_attacked_slots or
                            target.slot==v.incoming_attacker_slot):
        vulnerable=[]
        for m,value in zip(group,material_values):
            if not m.card or m.battle_protection or target.slot in m.protected_against:
                continue
            card=m.card if m.face_up else boosted(m.card,v)
            stat=card.attack if m.in_attack else card.defense
            if target.card.attack>stat:
                vulnerable.append(value)
        cost-=.65*max(vulnerable,default=0)
    gain+=max(0,incoming-after)/max(1000,min(1800,v.life/2))
    return gain>cost+.25


def pronged_exchange(v):
    """Rank complete two-for-one exchanges. Unknown sets alone do not
    justify consuming an established wall; doomed materials are free."""
    if v.pronged_unconfirmed:
        return ()
    own=tuple(m for m in v.own if m.slot not in v.pronged_reserved_own and not m.effect_target_restricted and not m.effect_protection)
    enemies=tuple(m for m in v.opposing if removable(m) and not pending_removed(v,m))
    doomed=set(doomed_pronged_slots(v))
    if len(own)<2 or not enemies:
        return ()
    incoming=projected_incoming(v)
    options=[]
    for group in combinations(own,2):
        slots={m.slot for m in group}
        free=slots<=doomed
        reduced=replace(v,own=tuple(m for m in v.own if m.slot not in slots))
        cost=sum(material_cost(m,v) for m in group)
        for target in enemies:
            after=projected_incoming(reduced,excluded=(target.slot,))
            emergency=incoming>=v.life and after<v.life
            lethal=False
            if not v.opponent_turn and v.battle_available:
                from ai.decks.yugi_set1 import clear_lethal
                lethal=(not clear_lethal(v,v.opposing) and
                        clear_lethal(reduced,tuple(m for m in v.opposing if m.slot!=target.slot)))
            if not free and not emergency and not lethal:
                if target.card is None or not target.face_up:
                    continue
                if target.in_attack and target.card.attack<1600:
                    continue
                if not target.in_attack and len(own)<3:
                    continue
                # Never consume a wall to remove an attacker it already
                # holds back, even if other face-down monsters are present.
                if target.in_attack and any(m.card and not m.in_attack and
                       (m.card if m.face_up else boosted(m.card,v)).defense>=target.card.attack
                       for m in group):
                    continue
                if after>incoming or after>=v.life or defensive_out(v,target,exclude=(TWO_PRONGED,),include_delayed=True):
                    continue
                if not _pronged_profitable(v,group,target,doomed,incoming,after):
                    continue
            score=(100000 if free else 20000 if lethal else 10000 if emergency else 1000)-cost+ (target_stat(target) or 0)/100
            # Break truly equivalent target ties in favor of the attacker
            # that has not yet attacked this turn.
            if v.opponent_turn and target.slot not in v.opposing_attacked_slots:
                score+=.001
            options.append((score,tuple(sorted(slots)),target))
    return tuple(sorted(options,key=lambda x:(-x[0],x[1],x[2].slot)))


def card_destruction_value(v,choice):
    hand=list(v.hand)
    if choice.origin_zone==2 or (choice.origin_zone==0 and any(c.code==CARD_DESTRUCTION for c in hand)):
        i=next((i for i,c in enumerate(hand) if c.code==CARD_DESTRUCTION),None)
        if i is not None: hand.pop(i)
    count=len(hand)
    if v.deck_count<count:
        return -10000
    if v.opposing_deck_count<v.opposing_hand_count:
        return 1250
    if not count or v.deck_count==count:
        return -10000
    if v.exodia_possible and any(c.code in EXODIA for c in hand):
        return -10000
    from ai.predictive import EQUIPS, REBORN as REVIVAL, CONTROL
    from ai.early_rules import offensive_control, temporary_tribute
    valuable={POT,CHARITY,RAIGEKI,CHANGE,REBORN,MIRROR_FORCE,TRAP_HOLE,WABOKU,SWORDS,SPELLBINDING}|REVIVAL|CONTROL
    # Reconsider after playing useful resources; never discard these
    # merely to fish for an upgrade.
    if any(c.code in valuable for c in hand):
        return -10000
    # Soul Exchange and an actual eligible tribute form a live removal
    # combination even if the ordinary tribute valuation is small.
    # Preserve it; do not force activation ahead of a better battle.
    if any(c.code==68005187 for c in hand) and spell_ready(68005187,v):
        from ai.kaiba_blueeyes import soul_options
        future=v if v.normal_available else (
            replace(v,normal_available=True,battle_available=False)
            if offensive_control(v) else None)
        if future is not None and soul_options(future):
            return -10000
    # When undefended, even a modest legal Normal Set is a known
    # resource. Deploy it before gambling on a hand refresh. Kuriboh
    # and protected Exodia pieces retain their separate hand policies.
    if not v.own and v.normal_available and any(
            normal_monster(c,v) and 1<=c.level<=4 and c.code!=KURIBOH
            and not (v.exodia_possible and c.code in EXODIA) for c in hand):
        return -10000
    # A worthwhile available tribute is development, not a dead card.
    # This applies even when the attack-before-tribute policy deliberately
    # delays the actual summon until MP2.
    if v.normal_available:
        for c in hand:
            if c.level<=4 or not normal_monster(c,v) or is_flip(c,v):
                continue
            if v.exodia_possible and c.code in EXODIA:
                continue
            card=boosted(c,v)
            for group in tribute_groups(c,v):
                spent=sum(m.card.attack for m in group if m.card and not temporary_tribute(v,m))
                if card.attack>=2000 and card.attack>spent:
                    return -10000
    # Preserve a known useful low-level monster even after the current
    # Normal Summon was used. Next-turn reserves do not become dead cards
    # just because they cannot be deployed immediately. Guaranteed deck-out
    # remains the explicit exception above.
    for c in hand:
        if not normal_monster(c,v) or not 1<=c.level<=4:
            continue
        body=boosted(c,v)
        if (is_flip(c,v) or c.code in (26202165,78010363,95178994,83011278)
                or body.attack>=1500 or body.defense>=1800):
            return -10000
    values=[]
    revive=any(spell_ready(code,v) for code in REVIVAL)
    # A hand of equipment without any prospect of a monster to equip
    # should not be valued like a functioning monster/equip combination.
    # Preserve the weakening use of Megamorph on a known hostile body
    # when our LP are higher, and do not assume future draws.
    no_equip_body=(not v.own and not any(normal_monster(c,v) and c.level<=4 for c in hand)
                   and not any(spell_ready(code,v) for code in REVIVAL|CONTROL))
    enemy_megamorph_out=v.life>v.opposing_life and any(
        m.face_up and m.card and not m.effect_target_restricted for m in v.opposing)
    # The generic hand score is deliberately low for ordinary attackers;
    # do not confuse a 1800 ATK normal summon with a dead card just because
    # the current turn's normal summon has already been used.
    usable_bodies=0
    for c in hand:
        value=hand_card_value(c,v)
        if normal_monster(c,v) and c.level<=4:
            body=boosted(c,v)
            if body.attack>=1500 or body.defense>=1800 or is_flip(c,v) or c.code in (26202165,78010363,95178994,83011278):
                usable_bodies+=1
                value=max(value,45)
        if c.level>4 and normal_monster(c,v) and not (tribute_groups(c,v) or tribute_groups(c,v,defensive=True)):
            value=min(value,16)
            if revive and c.attack>=2000: value-=8
        if no_equip_body and c.code in EQUIPS and not (c.code==22046459 and enemy_megamorph_out):
            value=min(value,12)
        values.append(value)
    # Do not trade known reserves for random draws while our permanent
    # attackers already control the public board. Retain the deck-out
    # exception above and the weak-hand refresh when there are no reserves.
    if usable_bodies>=2 or (usable_bodies and offensive_control(v)):
        return -10000
    useful=sum(value>=40 for value in values)
    average=sum(values)/count
    if count<2 or useful>=2 or average>=38:
        return -10000
    # Below ordinary development/setting priority, so a good normal
    # summon or Trap is used first; empty enemy hand improves the trade.
    return 40+min(12,count*2)+(3 if not v.opposing_hand_count else -min(5,v.opposing_hand_count)) if average<32 else -10000


def welcome_enemy_card_destruction(v):
    """Keep Jammer when the enemy offers a useful refresh of our brick.

    Compare the actual hand sizes after the enemy spell left their hand.
    Do not guess its hidden cards. Keep the counter option if our deck is
    nearly exhausted, our hand has a live resource, the enemy would draw
    substantially more cards, or we already have lasting field control.
    """
    from ai.early_rules import offensive_control
    from ai.predictive import EQUIPS
    hand=v.hand
    if not hand or v.deck_count<=len(hand):
        return False
    if v.opposing_deck_count<v.opposing_hand_count:
        return True
    if v.opposing_hand_count>len(hand)+1 or offensive_control(v):
        return False
    if v.exodia_possible and any(c.code in EXODIA for c in hand):
        return False
    if any(k in v.crush_card_codes for k in v.own_backrow) or any(
            c.code in v.crush_card_codes for c in hand):
        return False
    for c in hand:
        if c.code in EQUIPS and not v.own:
            if c.code==22046459 and v.life>v.opposing_life and any(
                    m.face_up and m.card and not m.effect_target_restricted for m in v.opposing):
                return False
            continue
        if normal_monster(c,v):
            if c.level>4:
                # The next own turn may allow a tribute even when the
                # observation currently belongs to the opponent's turn.
                needed=2 if c.level>=7 else 1
                if len(v.own)>=needed:
                    return False
                continue
            body=boosted(c,v)
            if (body.attack>=1500 or body.defense>=1800 or is_flip(c,v)
                    or c.code in (KURIBOH,26202165,78010363,95178994,83011278)
                    or hand_card_value(c,v)>=40):
                return False
        elif hand_card_value(c,v)>=40 or c.code in (68005187,5318639,14315573,18807109):
            return False
    return True


def waboku_worth(v):
    if v.own_battle_protected or any(not enemy and code==WABOKU for enemy,_,_,code in v.chain_sources):
        return False
    if v.opponent_turn:
        if not v.battle_active:
            return False
        attacker=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot),None)
        defender=next((m for m in v.own if m.slot==v.incoming_target_slot),None)
        future=tuple(m for m in remaining_enemy(v) if not pending_removed(v,m))
        if attacker and pending_removed(v,attacker): attacker=None
        damage=incoming_damage(v) if attacker else 0
        row=list(v.own)
        protect=False
        if attacker and attacker.card and defender and defender.card:
            card=defender.card if defender.face_up else boosted(defender.card,v)
            lost=(attacker.card.attack>=card.attack if defender.in_attack else attacker.card.attack>card.defense)
            if lost and not defender.battle_protection and attacker.slot not in defender.protected_against:
                live=not defender.disabled and not from_view(v).monster_negated
                expendable_flip=not defender.face_up and live and defender.card.code in FLIP_REMOVAL and flip_removable(defender.card.code,attacker,v)
                protect=not expendable_flip and (max(card.attack,card.defense)>=1500 or live and card.code==WALL_OF_ILLUSION)
                row.remove(defender)
        from ai.predictive import battle_rollout, ready_slots
        later=battle_rollout(future,tuple(row),v.opposing_life,max(0,v.life-damage),ready_slots(future))
        total=damage+max(0,max(0,v.life-damage)-later.enemy_life)
        future_loss=any(m.card and max(m.card.attack,m.card.defense)>=1800 and
                        all(n.slot!=m.slot for n in later.opp) for m in row)
        return protect or future_loss or total>=v.life or total>=2000 or (v.life<=4000 and total>=1000)
    # Own turn: only spend protection when the actual battle or a legal
    # future attack sequence is improved by it.
    if not (v.battle_available or v.battle_active):
        return False
    from ai.predictive import initial, projected_battle, battle_reward, attack_step
    s=initial(v)
    if v.own_attacker_slot is not None and v.battle_active:
        a=next((m for m in s.own if m.slot==v.own_attacker_slot),None)
        t=next((m for m in s.opp if m.slot==v.own_attack_target_slot),None)
        if a and a.card and t and t.card:
            before=attack_step(s.own,s.opp,s.life,s.enemy_life,a,t)
            after=attack_step(s.own,s.opp,s.life,s.enemy_life,a,t,protect_own=True)
            return before.life<=0<after.life or (battle_reward(after,s.life,s.enemy_life)-battle_reward(before,s.life,s.enemy_life)>=1.0)
    before=projected_battle(s,rule_trades=True)
    after=projected_battle(replace(s,own_battle_protected=True),rule_trades=True)
    return after.enemy_life<=0<before.enemy_life or (after.moves and
        battle_reward(after,s.life,s.enemy_life)-battle_reward(before,s.life,s.enemy_life)>=1.5)
