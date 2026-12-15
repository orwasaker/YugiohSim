"""Kaiba's first rule-driven pilot. Native legal candidates remain authoritative."""
from dataclasses import replace
from ai.observation import Monster
from ai.early_rules import *
from ai.early_defense import remaining_enemy, incoming_damage, pending_removed
from ai.predictive import initial, projected_battle, battle_restricted, equip_transition, combat_value
from ai.floodgates import from_view, card_activation_state
from ai.backrow_removal import worthwhile_opposing_backrow, removal_target_value, critical_sweep_value

TOMATO=83011278
GERM=95178994
RECRUITERS={TOMATO,GERM}
SEARCHERS={26202165,78010363}
JAR=34124316
BLUE=89631139
INVITATION=52675689
JAMMER=77414722
SEVEN=3819470
NEGATE=14315573
RING=511000824
RINGS={RING,511000825,83555666}
SNATCH=45986603
PREMATURE=70828912
REBIRTH={83764718,83764719,PREMATURE}
SOUL=68005187
MEGA=22046459
SHALLOW=43434803
DUSTER=18144507
STORM=19613556
NOBLEMAN=71044499
COUNTERS={JAMMER,SEVEN}
TRAPS=COUNTERS|{NEGATE}|RINGS
SPELLS=REBIRTH|{SNATCH,SOUL,MEGA,SHALLOW,DUSTER,STORM,NOBLEMAN}
def jar_on(v,slot=None):
    """One shared boolean for every decision involving Cyber Jar."""
    if from_view(v).monster_negated or not v.opposing or v.deck_count<5:
        return False
    own=tuple(m for m in v.own if m.slot!=slot)
    if any(m.card and m.face_up and m.in_attack and not m.cannot_attack for m in own) and v.battle_available and all(m.card for m in v.opposing):
        if projected_battle(initial(v),rule_trades=True).enemy_life<=0:
            return False
    friendly=sum(combat_value(m) for m in own)
    enemy=sum(combat_value(m) for m in v.opposing)
    own_atk=max((m.card.attack for m in own if m.card and m.face_up),default=0)
    threat=enemy_threat(v)
    # Favor a reset if behind on board or about to be overrun, rather
    # than destroying an established dominant monster for a fresh hand.
    if own_atk>threat and threat>0 and any(m.card and m.face_up and m.in_attack and not m.cannot_attack and
            all(t.face_up and t.card and beats(m.card.attack,t,m.slot) for t in v.opposing) for m in own):
        return False
    if own_atk>threat and friendly>=enemy and threat>0:
        return False
    if not own:
        return True
    if enemy>friendly+1.5 or threat>own_atk and not any(m.card and not m.in_attack and m.card.defense>=threat for m in own):
        return True
    return enemy>friendly and v.opposing_hand_count>len(v.hand)+2

def recruiter_rank(c,v,source):
    if not c:
        return -10000
    if source==GERM:
        return 100 if c.code==GERM else -10000
    # A face-up Special Summon never activates a FLIP effect.
    if is_flip(c,v):
        return c.attack/100-100
    remaining=remaining_enemy(v)
    if c.code in RECRUITERS:
        return 100+c.attack/100+(60 if any(m.card.attack>c.attack for m in remaining) else 0)+(15 if BLUE in [h.code for h in v.hand] and c.code==GERM else 0)
    if c.code in SEARCHERS:
        return 75+c.attack/100
    if any(beats(c.attack,m) for m in v.opposing):
        return 80+c.attack/100
    return 40+c.attack/100

def search_rank(c,v):
    if not c:
        return -10000
    threat=enemy_threat(v)
    own=max((m.card.attack for m in v.own if m.card and m.face_up and m.in_attack),default=0)
    from ai.kaiba_deck_destruction import NEEDLE, MORPH, morph_on, crush_material_rank
    if c.code==NEEDLE and v.opposing_deck_count<=10:
        return 160
    if c.code==MORPH:
        from ai.early_rules import morphing_jar_priority
        if morphing_jar_priority(v)>0:
            return 110
    if any(code in v.crush_card_codes for code in v.own_backrow) or any(h.code in v.crush_card_codes for h in v.hand):
        if crush_material_rank(c,v)>0:
            return 100+crush_material_rank(c,v)/10
    if c.code==JAR:
        return 95 if jar_on(v) else 20
    if c.code in RECRUITERS:
        return 85 if threat>own or any(h.code==BLUE for h in v.hand) else 65
    if c.code in SEARCHERS:
        return 65
    if threat>own and c.defense>=threat and c.defense>c.attack:
        return 90+c.defense/1000
    # Tiny general effect-monster tie-break, not a deck-specific Hat bonus.
    effect_tiebreak=.1 if dict(v.card_types).get(c.code,0)&0x20 else 0
    return hand_card_value(c,v)+c.attack/100+(25 if c.level<=4 and c.attack>threat else 0)+effect_tiebreak


def negate_counter_worth(v):
    """Seven Tools costs a real card and 1000 LP. Only counter Negate
    Attack when continuing this actual battle phase offers a concrete
    payoff. Include the current attack, not monsters that already attacked.
    Recalculate LP-dependent Megamorph before assessing the payoff."""
    from ai.predictive import (change_life, attack_step, battle_rollout,
        morph_targets, attack_cost, metalmorph_slots, pendant_links, interrupts_battle)
    if v.opponent_turn or not v.battle_active or v.life<=1000:
        return False
    state=change_life(initial(v),life=v.life-1000)
    attacker=next((m for m in state.own if m.slot==v.own_attacker_slot),None)
    if not attacker or not attacker.card or not attacker.face_up or not attacker.in_attack:
        return False
    target=next((m for m in state.opp if m.slot==v.own_attack_target_slot),None)
    if v.own_attack_target_slot is not None and target is None:
        return False
    if target is None and (state.opp or attacker.cannot_direct_attack):
        return False
    # Native readiness explicitly excludes attacks already declared.
    # Older observations without this information cannot justify spending
    # the counter on assumed extra attacks.
    ready=tuple(slot for slot in (v.battle_ready_slots or ()) if slot!=attacker.slot)
    step=attack_step(state.own,state.opp,state.life,state.enemy_life,attacker,target,
                     morph_targets(state),state.own_battle_protected,
                     metalmorph_slots(state),pendant_links(state))
    if step.life<=0:
        return False
    if interrupts_battle(target):
        return False  # Do not pay on a speculative mandatory FLIP result.
    rest=battle_rollout(step.own,step.opp,step.life,step.enemy_life,ready,
                        morph_targets(state),state.deck,attack_cost(state),
                        (state.temporary,state.types),state.own_battle_protected,
                        metalmorph_slots(state),pendant_links(state))
    if rest.life<=0:
        return False
    if rest.enemy_life<=0 and not any(m.card is None for m in state.opp):
        return True
    # An inexpensive probe alone, a small hit, or removing a searcher
    # which replaces itself is not a sufficient return on Seven Tools.
    removed=[m for m in state.opp if m.card and m.face_up and
             not any(n.slot==m.slot for n in rest.opp)]
    valuable=[m for m in removed if m.card.code not in SEARCHERS|RECRUITERS
              and m.card.attack>=1500]
    damage=v.opposing_life-rest.enemy_life
    # If paying exposes a lethal known counterattack, only allow an
    # immediate win (handled above). A large attack can still be worth
    # preserving if it removes a significant threat.
    future=replace(v,life=rest.life,own=rest.own,opposing=rest.opp)
    if projected_incoming(future)>=rest.life:
        return False
    if len(rest.own)<len(state.own) and not valuable:
        return False
    return (damage>=2000 and rest.life>=1000
            or bool(valuable) and (len(valuable)>=2 or damage>=1000
                or any(m.card.attack>=2000 for m in valuable)))


def counter_worth(code,v):
    if v.chain_is_own or not v.chain_code or not (dict(v.card_types).get(v.chain_code,0)&(2 if code==JAMMER else 4)):
        return False
    if code==JAMMER:
        # Against single-card hand disruption, discarding our last card
        # loses it anyway AND spends Jammer. Let the spell resolve.
        if len(v.hand)<=1 and v.chain_code in (17375316,42829885,44763025):
            return False
        if v.chain_code==72892473:
            from ai.early_defense import welcome_enemy_card_destruction
            if welcome_enemy_card_destruction(v):
                return False
        return bool(v.hand)
    if code!=SEVEN:return True
    if v.life<=1000:return False
    if v.chain_code==NEGATE and not v.opponent_turn:
        return negate_counter_worth(v)
    # Protect a significant board swing, not a marginal paid hand effect
    # by spending a second 1000 LP. Chain identities are public.
    own_source=next((k for enemy,_,_,k in reversed(v.chain_sources) if not enemy),0)
    if v.chain_code in COUNTERS and own_source in (17375316,44763025,42829885):
        if v.life<=3500 or projected_incoming(v)>=v.life-1000:return False
    # Do not pay into visible lethal just to stop a low-impact trap.
    # Actual battle-saving counter chains remain eligible.
    if v.life<=1500 and own_source in (17375316,44763025,42829885):return False
    return True

def negate_worth(v):
    if not v.opponent_turn or not v.battle_active or v.own_battle_protected:
        return False
    a=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot),None)
    d=next((m for m in v.own if m.slot==v.incoming_target_slot),None)
    if not a or not a.card:
        return False
    if d and d.card:
        if not d.face_up and d.card.code==JAR and jar_on(v,d.slot):
            return False
        if not d.face_up and not d.disabled and not from_view(v).monster_negated:
            from ai.kaiba_deck_destruction import NEEDLE, MORPH
            if d.card.code in (NEEDLE,MORPH):
                # The set FLIP is expendable. Only stop a battle phase
                # threatening immediate defeat from subsequent attacks.
                if sum(t.card.attack for t in remaining_enemy(v)) < v.life:
                    return False
        card=d.card if d.face_up else boosted(d.card,v)
        if not d.in_attack and a.card.attack<=card.defense:
            return False
        if d.card.code in RECRUITERS and a.card.attack> (card.attack if d.in_attack else card.defense) and not from_view(v).monster_negated and incoming_damage(v)<v.life:
            return False
        if d.in_attack and a.card.attack<d.card.attack:
            return False
        return a.card.attack>(card.attack if d.in_attack else card.defense) or d.in_attack and a.card.attack==card.attack
    return a.card.attack>0

def ring_draw_out(m,v,code):
    """Last resort: simultaneous LP damage from the historical Ring.
    Only a currently declared, visibly lethal hit qualifies. Do not
    sacrifice a survivable position, or ignore a known Kuriboh response.
    Native legality and any counter-chain still govern resolution.
    """
    if code not in (RING,511000825) or not m or not m.card or not m.face_up or not removable(m):
        return False
    if not v.opponent_turn or not v.battle_active or v.incoming_attacker_slot is None:
        return False
    if v.own_battle_protected or v.opposing_attack_declarations_blocked:
        return False
    if from_view(v).trap_negated or from_view(v).trap_prohibited:
        return False
    from ai.early_defense import pending_attack_stop
    if pending_attack_stop(v):
        return False
    # The Ring itself is not a pending defensive response.
    if any(c.code==KURIBOH for c in v.hand):
        return False
    return (m.card.attack>=max(v.life,v.opposing_life)
            and incoming_damage(v)>=v.life and not pending_removed(v,m))


def ring_rank(m,v,code):
    if not m or not m.card or not m.face_up or not removable(m):
        return -10000
    atk=m.card.attack
    if code not in (RING,511000825):
        # Modern version has different damage and targeting restrictions.
        if not v.opponent_turn or atk>v.opposing_life:
            return -10000
        atk=dict(v.original_attacks).get(m.card.code,atk)
    if atk>=v.life:
        # Below normal lifesaving responses and winning Ring targets.
        return 100 if ring_draw_out(m,v,code) else -10000
    if atk>=v.opposing_life:
        return 1300+atk/100
    from ai.consequences import unsafe_materials
    if unsafe_materials(v,enemy_slots=(m.slot,)):return -10000
    if pending_removed(v,m):return -10000
    if (v.opponent_turn and v.battle_active and m.slot==v.incoming_attacker_slot
            and incoming_damage(v)>=v.life and not v.own_battle_protected):
        return 1200+atk/100
    if atk<1600 or defensive_out_for_ring(v,m):
        return -10000
    return 850+atk/100 if m.in_attack and atk>max(1500,v.life/5) else -10000

def ring_target_rank(m,v,code,opposing):
    """Rank actual legal historical Ring targets by simultaneous LP outcome.

    Once activated, do not repeat optional activation gates. A draw must
    outrank a loss, even if a stale observation no longer describes the
    attack. Prefer opposing monsters within the same outcome category.
    """
    if code not in (RING,511000825):
        return ring_rank(m,v,code) if opposing else -10000
    if not m or not m.card or not m.face_up or not removable(m):
        return -10000000
    atk=m.card.attack
    enemy_bonus=10 if opposing else 0
    strength=atk/10000
    if atk>=v.opposing_life and atk<v.life:
        return 20000+enemy_bonus+strength
    if atk>=v.life and atk<v.opposing_life:
        return -1000000+enemy_bonus+strength
    if atk>=v.life and atk>=v.opposing_life:
        return 100+enemy_bonus+strength
    from ai.consequences import unsafe_materials
    if unsafe_materials(v,() if opposing else (m.slot,),
                        (m.slot,) if opposing else ()):
        return -1000000+enemy_bonus
    lethal_hit=(v.opponent_turn and v.battle_active and
                v.incoming_attacker_slot is not None and
                not v.own_battle_protected and incoming_damage(v)>=v.life)
    if lethal_hit and not (opposing and m.slot==v.incoming_attacker_slot):
        # Spending Ring on an unrelated body does not stop the lethal hit.
        return -100+enemy_bonus+strength
    return 1000+enemy_bonus+strength


def defensive_out_for_ring(v,m):
    from ai.early_defense import defensive_out
    return defensive_out(v,m,exclude=tuple(RINGS),include_delayed=True)

def soul_options(v,committed=False,stormforth=False):
    if not v.normal_available or v.opponent_turn or (v.extra_tribute_slots and not committed):
        return ()
    from ai.consequences import unsafe_materials
    result=[]
    for target in v.opposing:
        if unsafe_materials(v,enemy_slots=(target.slot,)):continue
        if committed and target.slot not in v.extra_tribute_slots:continue
        if not committed and not stormforth and target.effect_target_restricted:continue
        row=tuple(m for m in v.opposing if m!=target)
        for h in v.hand:
            if not normal_monster(h,v) or h.level<=4:
                continue
            need=2 if h.level>=7 else 1
            if len(v.own)<need-1:
                continue
            from itertools import combinations
            for group in combinations(v.own,need-1):
                if unsafe_materials(v,tuple(m.slot for m in group),(target.slot,)):continue
                card=boosted(h,v)
                if not committed and any(m.card and m.card.attack>=card.attack and m.slot not in v.stolen_slots for m in group):
                    continue
                remaining=tuple(m for m in v.own if m not in group)
                if len(remaining)>=5:
                    continue
                slot=next(i for i in range(5) if all(m.slot!=i for m in remaining))
                future=replace(v,own=remaining+(Monster(slot,card,True,True),),opposing=row,normal_available=False,battle_available=False)
                if not committed and projected_incoming(future)>=v.life>projected_incoming(v):
                    continue
                # Taking a worthwhile opposing monster as a tribute is
                # permanent removal, but skipping battle has a real cost.
                if not committed and not stormforth and v.battle_available and projected_battle(initial(v),rule_trades=True).enemy_life<=0:
                    continue
                result.append((card.attack/100+(target_stat(target) or 1000)/100-sum(max(0,material_cost(m,v)) for m in group)/5,target,h,group))
    return tuple(sorted(result,key=lambda x:x[0],reverse=True))

def snatch_tribute_value(v, target, board):
    """Only spend permanent control on a concrete, worthwhile tribute now.

    The victim has already been removed from the projected opposing row.
    A cheap tribute monster does not justify using Snatch Steal by itself.
    """
    if not v.normal_available or v.opponent_turn:
        return -10000
    borrowed=next(m for m in board.own if m.slot not in {n.slot for n in v.own})
    baseline=projected_battle(initial(v),rule_trades=True) if v.battle_available and not v.main_phase_2 else None
    best=-10000
    for card in v.hand:
        if not normal_monster(card,v) or card.level<=4 or is_flip(card,v):
            continue
        new=boosted(card,v)
        for group in tribute_groups(card,board):
            if borrowed not in group:
                continue
            paid=tuple(m for m in group if m!=borrowed and m.slot not in v.stolen_slots)
            spent=sum(m.card.attack for m in paid if m.card and m.face_up and m.in_attack and not m.cannot_attack)
            remaining=tuple(m for m in board.own if m not in group)
            future=replace(board,own=remaining+(Monster(borrowed.slot,new,True,True),),
                           stolen_slots=tuple(slot for slot in board.stolen_slots if slot not in {m.slot for m in group}),
                           normal_available=False)
            # Even a small tribute is defensible for a concrete game-ending
            # or major battle swing, never just hypothetical next-turn ATK.
            if baseline is not None and all(m.card for m in v.opposing):
                after=projected_battle(initial(future),rule_trades=True)
                if after.enemy_life<=0<baseline.enemy_life:
                    best=max(best,1200)
                if after.life>=baseline.life and baseline.enemy_life-after.enemy_life>=2000 and len(after.own)>=len(baseline.own):
                    best=max(best,850+new.attack/100)
            if card.attack<2000:
                continue
            hard_target=not battle_out(v,target)
            breaks_remaining=any(beats(new.attack,t) and not battle_out(v,t,include_hand=False) for t in board.opposing)
            # A sizable net upgrade that preserves the existing attackers,
            # or a boss that answers another real threat.
            if new.attack-spent>=2000 and (hard_target or new.attack-spent>=2400 or breaks_remaining):
                best=max(best,740+new.attack/100)
    return best


def snatch_rank(m,v):
    if not m or not m.face_up or not m.card or m.effect_target_restricted or len(v.own)>=5:
        return -10000
    # Strong monsters are valuable permanent resources, even when our
    # own board could defeat them by battle.
    if m.card.attack>1900:
        return 950+m.card.attack/100
    slot=next(i for i in range(5) if all(n.slot!=i for n in v.own))
    borrowed=replace(m,slot=slot)
    board=replace(v,own=v.own+(borrowed,),opposing=tuple(n for n in v.opposing if n!=m),
                  stolen_slots=v.stolen_slots+(slot,))
    if v.battle_available and not v.main_phase_2 and all(n.card for n in v.opposing):
        before=projected_battle(initial(v),rule_trades=True)
        # Snatch does not inherently change battle position. Only forecast
        # a position change when the monster is not position-locked.
        attacking=replace(borrowed,in_attack=True) if not borrowed.cannot_change_position else borrowed
        attack_board=replace(board,own=v.own+(attacking,))
        after=projected_battle(initial(attack_board),rule_trades=True)
        if after.enemy_life<=0<before.enemy_life:
            return 1200
        if after.life>=before.life and (before.enemy_life-after.enemy_life>=2000 or
                len(after.opp)<len(before.opp)-1 and len(after.own)>=len(before.own)):
            return 850+m.card.attack/100
    if not battle_out(v,m) and (m.card.attack>=1400 or
            m.in_attack and m.card.attack>=v.life):
        return 750+m.card.attack/100
    # A specific fusion is valid only when it represents a major payoff.
    from ai.early_fusion import supplied_fusion
    fusion=supplied_fusion(v,m.card,borrowed=True,source_slot=m.slot) if v.extra_cards else ()
    if fusion and fusion[0][0]>=1000:
        return 900+m.card.attack/100
    return snatch_tribute_value(v,m,board)

def revival_rank(c,v,code):
    from ai.decks.yugi_set1 import revive_rank
    if not c or code==PREMATURE and v.life<=800:
        return -10000
    if c.code==JAR:
        return -10000
    if code==PREMATURE:
        v=replace(v,life=v.life-800)
    return revive_rank(c,v,attack_only=code==PREMATURE)

def shallow_rank(c,v):
    if not c:return -10000
    if c.code==JAR and jar_on(v):
        return 120
    if c.code in RECRUITERS|SEARCHERS:
        return 75
    return max(c.defense,c.attack*.7)/100

def mega_rank(m,v,enemy):
    if not m or not m.card or not m.face_up or m.effect_target_restricted or v.life==v.opposing_life:
        return -10000
    if enemy!=(v.life>v.opposing_life):
        return -10000
    from ai.predictive import equip_context_allowed
    if not equip_context_allowed(initial(v),MEGA,m,enemy):
        return -10000
    old=m.card.attack
    original=dict(v.original_attacks).get(m.card.code,old)
    already=any(target_enemy==enemy and slot==m.slot and code==MEGA for _,target_enemy,slot,code in v.equip_links)
    bonus=500 if m.card.code==93013676 and not m.disabled and not from_view(v).monster_negated else 0
    new=old+(0 if already else original if not enemy else -(original-original//2))+bonus
    if not enemy and temporary_tribute(v,m):
        # A borrowed monster is not a permanent equip investment.
        # Allow a concrete win, or an attack improvement when there is
        # already a safe, usable way to consume the borrowed monster.
        if not v.battle_available or v.main_phase_2 or m.cannot_attack or not m.in_attack:return -10000
        state=initial(v)
        before=projected_battle(state,rule_trades=True)
        after=projected_battle(equip_transition(state,MEGA,m,False),rule_trades=True)
        if before.enemy_life>0 and after.life>0 and after.enemy_life<=0:return 1060
        if after.life<before.life or before.enemy_life-after.enemy_life<1000:return -10000
        if not any(a.slot==m.slot for a in after.own):return -10000
        from ai.early_fusion import fusion_options
        consume=bool(v.normal_available and any(h.level>4 and normal_monster(h,v) and any(
            m in g for g in tribute_groups(h,v)) for h in v.hand))
        if not consume and v.extra_cards:
            consume=any(any(zone=="f" and i==m.slot for zone,i,_ in group)
                        for _,_,group,_ in fusion_options(v))
        return 740+abs(new-old)/100 if consume else -10000
    if v.battle_available and all(t.card for t in v.opposing):
        state=initial(v)
        before=projected_battle(state,rule_trades=True)
        after=projected_battle(equip_transition(state,MEGA,m,enemy),rule_trades=True)
        if before.enemy_life>0 and after.enemy_life<=0:
            return 1060
        if before.enemy_life<=0 or after.life<=0:
            return -10000
        # The rollout updates Megamorph after each hit as LP changes.
        if after.life>=before.life and (len(after.opp)<len(before.opp) or before.enemy_life-after.enemy_life>=1000) and len(after.own)>=len(before.own):
            return 740+abs(new-old)/100
    if enemy:
        if new>=old:return -10000
        if any(a.card and a.face_up and a.in_attack and not a.cannot_attack and old>=a.card.attack>new for a in v.own) or old>=v.life>new:
            return 720+old/100
    else:
        if m.cannot_attack or not m.in_attack or new<=old:return -10000
        if any(t.card and t.face_up and (target_stat(t) or 0)>=old and new>(target_stat(t) or 0) for t in v.opposing):
            return 720+new/100
        if not v.opposing and v.battle_available and old<v.opposing_life and (new>=v.opposing_life or new<v.opposing_life-v.life):
            return 720+new/100
    return -10000

def activation_value(code,v):
    if code in COUNTERS:return 1150 if counter_worth(code,v) else -10000
    if code==NEGATE:return 1000 if negate_worth(v) else -10000
    if code in RINGS:
        return max((ring_rank(m,v,code) for m in v.opposing),default=-10000)
    if code==SOUL:
        options=soul_options(v)
        return 760+options[0][0] if options else -10000
    if code==SNATCH:return max((snatch_rank(m,v) for m in v.opposing),default=-10000)
    if code in REBIRTH:
        pool=v.own_grave if code==PREMATURE else v.own_grave+v.opposing_grave
        best=max((revival_rank(c,v,code) for c in pool if is_monster(c,v)),default=-10000)
        return 700+best/100 if best>0 else -10000
    if code==MEGA:return max((mega_rank(m,v,e) for e,row in ((False,v.own),(True,v.opposing)) for m in row),default=-10000)
    if code==SHALLOW:
        if len(v.own)>=5 or len(v.opposing)>=5:return -10000
        own=[c for c in v.own_grave if normal_monster(c,v)]
        opp=[c for c in v.opposing_grave if normal_monster(c,v)]
        if not own or not opp:return -10000
        best=max(shallow_rank(c,v) for c in own)
        enemy=max(max(c.attack,c.defense)/100 for c in opp)
        return 650+best if best>enemy+8 or not v.own and best>=enemy else -10000
    if code in (DUSTER,STORM):
        critical=critical_sweep_value(code,v)
        if critical is not None:return critical
        n=worthwhile_opposing_backrow(v)
        own=sum(1 for c in v.own_backrow if c!=code)
        lock=SWORDS in v.opposing_backrow
        if code==STORM and spell_ready(DUSTER,v) and own:return -10000
        if code==DUSTER:return 840 if n>=2 or lock else -10000
        return 830 if (n>=2 and n>own or lock and own==0) else -10000
    if code==NOBLEMAN:
        return 760 if any(not m.face_up and removable(m) for m in v.opposing) else -10000
    return None

def score_choices(v,choices,plan_intents=None):
    from ai.decks.yugi_set1 import score_choices as base
    from ai.decks.beatdown import ScoredChoice
    ranked=base(v,choices,plan_intents)
    result=[]
    mandatory=not any(c.action in VOLUNTARY for c in choices)
    for item in ranked:
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        if a in ("activate","chain"):
            if code in SPELLS|TRAPS:
                value=activation_value(code,v)
                if value is not None and not mandatory and card_activation_state(c,v):value=-10000
            elif code in RECRUITERS|SEARCHERS|{INVITATION,JAR}:
                value=950 # actual triggered effect, not a voluntary suicide attack
        elif a=="set_spell_trap" and code in TRAPS:
            value=75 if not from_view(v).trap_negated else -10000
        elif a in ("normal_summon","set_monster") and c.card:
            if code==JAR:
                value=-10000 if a=="normal_summon" else 245 if jar_on(v) else 75
            elif code in RECRUITERS:
                if a=="set_monster" and enemy_threat(v)>c.card.attack:
                    value=195+c.card.attack/100
                elif a=="normal_summon" and enemy_threat(v)>c.card.attack:
                    value=80
            if a in ("normal_summon","set_monster") and c.card.level>4 and v.extra_tribute_slots:
                options=soul_options(v,committed=True)
                eligible=tuple(x for x in options if x[2].code==code and not (a=="normal_summon" and is_flip(c.card,v)))
                if eligible:
                    _,target,_,group=eligible[0]
                    value=1080+eligible[0][0]-(200 if a=="set_monster" and not is_flip(c.card,v) else 0)
                    if plan_intents is not None:plan_intents[c.index]={"role":"tribute","slots":tuple(m.slot for m in group),"enemy_slots":(target.slot,)}
        elif a=="reposition" and code==JAR:
            m=next((m for m in v.own if m.slot==c.slot),None)
            if m and not m.face_up:value=850 if not m.disabled and jar_on(v,m.slot) else -10000
        elif a=="grave_target" and c.card:
            if v.effect_code in REBIRTH:value=revival_rank(c.card,v,v.effect_code)
            elif v.effect_code==SHALLOW:value=shallow_rank(c.card,v) if not c.opposing_target else -10000
        elif a in ("summon_attack","summon_defense","summon_set_defense","summon_set_attack") and c.card:
            if v.effect_code==JAR:
                if is_flip(c.card,v) and any(t.action=="summon_set_defense" for t in choices):
                    value=150 if a=="summon_set_defense" else 0
                else:
                    defense=c.card.defense>c.card.attack and enemy_threat(v)>c.card.attack
                    value=100 if (a in ("summon_defense","summon_set_defense"))==defense else 0
            elif v.effect_code in REBIRTH:
                defense=c.card.defense>c.card.attack and enemy_threat(v)>c.card.attack
                value=100 if (a=="summon_defense")==defense else 0
        elif a in ("effect_target","select_toggle","equip_target","select_card") and c.target_zone==4:
            m=next((m for m in (v.opposing if c.opposing_target else v.own) if m.slot==c.slot),None)
            source=v.effect_code
            if source in RINGS:value=ring_rank(m,v,source) if c.opposing_target else -10000
            elif source==SNATCH:value=snatch_rank(m,v) if c.opposing_target else -10000
            elif source==MEGA:value=mega_rank(m,v,c.opposing_target)
            elif source==SOUL:
                options=soul_options(v)
                value=max((1000+x[0] for x in options if x[1]==m),default=-10000) if c.opposing_target else -10000
            elif source==INVITATION:value=1000+m.card.attack/100 if c.opposing_target and m and m.card and not m.cannot_attack else -10000
            elif source==NOBLEMAN:value=1000 if c.opposing_target and m and not m.face_up else -10000
        elif a in ("effect_target","select_toggle") and c.target_zone in (8,256):
            value=removal_target_value(c,v)
        if value is None:result.append(item)
        else:result.append(ScoredChoice(c,{"kaiba_blueeyes":value}))
    return result

def shared_kaiba_preferences(v,result):
    """Simple card semantics for all pilots, including legacy Kaiba decks."""
    from ai.decks.beatdown import ScoredChoice
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        if a in ("activate","chain") and code in COUNTERS|{NEGATE}|RINGS and item.score>-100000000 and not card_activation_state(c,v):
            value=activation_value(code,v)
        elif a=="set_spell_trap" and code in RINGS:
            value=75 if not from_view(v).trap_negated else -10000
        elif a in ("effect_target","select_toggle","select_card") and v.effect_code in RINGS and c.target_zone==4:
            target=next((m for m in v.opposing if m.slot==c.slot),None) if c.opposing_target else None
            value=ring_rank(target,v,v.effect_code)
        elif a in ("search_card","effect_target","select_card","select_toggle","special_summon") and c.card and not c.opposing_target and c.target_zone==1:
            if v.effect_code in RECRUITERS:value=recruiter_rank(c.card,v,v.effect_code)
            elif v.effect_code in SEARCHERS:value=search_rank(c.card,v)
        elif a in ("yes","no") and (c.source_code in RECRUITERS|SEARCHERS or v.effect_code in RECRUITERS|SEARCHERS):
            value=1000 if a=="yes" else -10000
        elif a=="reposition" and code==JAR:
            m=next((m for m in v.own if m.slot==c.slot),None)
            if m and not m.face_up:value=850 if not m.disabled and jar_on(v,m.slot) else -10000
        elif a in ("attack","attack_target") and v.life<2000 and not v.opponent_turn and not from_view(v).monster_negated:
            # At low LP avoid throwing away life to a known Germ unless
            # the attack itself ends the duel before the effect resolves.
            from ai.predictive import possible_targets
            attacker=v.attacking if a=="attack_target" else next((m for m in v.own if m.slot==c.slot),None)
            if attacker and attacker.card:
                targets=tuple(m for m in v.opposing if m.slot==c.slot) if a=="attack_target" else possible_targets(attacker,v.opposing)
                def risky(t):
                    if not t or not t.face_up or not t.card or t.card.code!=GERM or t.disabled or t.battle_protection:
                        return False
                    stat=t.card.attack if t.in_attack else t.card.defense
                    return attacker.card.attack>=stat and (not t.in_attack or attacker.card.attack-stat<v.opposing_life)
                if targets and all(risky(t) for t in targets):
                    value=min(item.score,-10000) if v.life<=500 else item.score-15
        if value is not None:result[i]=ScoredChoice(c,{"shared_kaiba_card_policy":value})
