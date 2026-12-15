"""Immediate equip tactics; native choices and public information stay authoritative."""
from collections import Counter
from dataclasses import replace
from itertools import combinations
from ai.observation import Card, Monster
from ai.early_rules import (boosted, beats, battle_out, enemy_threat, target_stat,
    is_flip, normal_monster, hand_card_value, VOLUNTARY, KURIBOH, EXODIA, has_out, spell_ready)
from ai.floodgates import from_view, card_activation_state
from ai.decks.beatdown import ScoredChoice
from ai.predictive import (EQUIPS, initial, projected_battle, equip_transition,
    battle_restricted, change_life, battle_choice_values, DYNAMIC_EQUIPS, UNITED_WE_STAND, MAGE_POWER, equip_context_allowed)
from ai.kaiba_blueeyes import JAR, MEGA, REBIRTH, jar_on, search_rank, revival_rank
from ai.kaiba_dragon import equip_rank

MAHA=93013676
VORSE=14898066
WITCH=78010363
METAL={68540058,68540059}
AXE=40619825
NUZZLER=99597615
UPSTART=70368879
TARGETS={"effect_target","select_toggle","select_card","equip_target","search_card","special_summon"}
TOPDECK_EQUIPS={98495314,64047146}

def usable_equips(v):
    """Known hand spells that fit in a free S/T zone; ready sets use theirs."""
    r=from_view(v)
    if r.spell_negated or r.spell_prohibited:
        return ()
    if v.backrow_slots:
        occupied=sum(not enemy and 0<=slot<5 for enemy,slot,_,_ in v.backrow_slots)
    else:
        types=dict(v.card_types)
        occupied=sum(not types.get(code,0)&0x80000 for code in v.own_backrow)
    free=max(0,5-occupied)
    ready=tuple(c.code for c in v.ready_set_spells if c.code in EQUIPS)
    hand=tuple(c.code for c in v.hand if c.code in EQUIPS) if not r.spell_delayed else ()
    # Rank by the actual contribution, not the printed name. A duplicate
    # Megamorph does not double original ATK twice.
    def key(code):
        boost=EQUIPS[code] if code!=MEGA else 1550 if v.life<v.opposing_life else 0 if v.life==v.opposing_life else -775
        return (code not in TOPDECK_EQUIPS,boost)
    if v.life>=v.opposing_life:
        ready=tuple(code for code in ready if code!=MEGA)
        hand=tuple(code for code in hand if code!=MEGA)
    return ready+tuple(sorted(hand,key=key,reverse=True)[:free])

def equip_boost(v,card,code,*,disabled=False,existing=(),faceups=None,back_count=None):
    if code not in EQUIPS:
        return 0
    if code==MEGA:
        original=dict(v.original_attacks).get(card.code,card.attack)
        boost=0 if code in existing else original if v.life<v.opposing_life else -(original-original//2) if v.life>v.opposing_life else 0
    elif code==UNITED_WE_STAND:
        boost=800*(sum(m.face_up for m in v.own) if faceups is None else faceups)
    elif code==MAGE_POWER:
        if back_count is None:
            present=v.effect_code==code or any(c.code==code for c in v.ready_set_spells)
            back_count=len(v.own_backrow)+(not present)
        boost=500*back_count
    else:
        boost=EQUIPS[code]
    if card.code==MAHA and not disabled and not from_view(v).monster_negated:
        boost+=500
    return boost

def best_combo(v,card,threshold=None,*,codes=None,disabled=False,existing=(),on_field=True):
    """Bounded subset search (at most five S/T slots), cheapest winning line."""
    codes=usable_equips(v) if codes is None else tuple(codes)
    base=card.attack
    best=(base,())
    winning=[]
    for n in range(1,len(codes)+1):
        for group in set(combinations(codes,n)):
            ready=Counter(c.code for c in v.ready_set_spells)
            if v.effect_code in group:
                ready[v.effect_code]=max(1,ready[v.effect_code])
            new_slots=sum(max(0,n-ready[code]) for code,n in Counter(group).items())
            back_count=len(v.own_backrow)+new_slots
            faceups=sum(m.face_up for m in v.own)+(not on_field)
            attack=base+500*new_slots*tuple(existing).count(MAGE_POWER)
            applied=tuple(existing)
            for code in group:
                attack+=equip_boost(v,card,code,disabled=disabled,existing=applied,
                                    faceups=faceups,back_count=back_count)
                applied+=(code,)
            if attack>best[0]:
                best=(attack,group)
            if threshold is not None and attack>threshold:
                winning.append((n,attack,group))
        if winning:
            n,atk,group=min(winning,key=lambda x:(x[0],sum(k in TOPDECK_EQUIPS for k in x[2]),x[1],x[2]))
            return atk,group
    return best

def hard_targets(v):
    return tuple(m for m in v.opposing if m.face_up and m.card
                 and not battle_out(v,m,include_hand=False)
                 and (target_stat(m) or 0)>1900)

def can_answer(v,card):
    targets=hard_targets(v)
    if not targets:
        return True
    attack,_=best_combo(v,boosted(card,v),on_field=False)
    return any(beats(attack,m) for m in targets)

def witch_rank(v,card,available=()):
    codes=usable_equips(v)
    targets=hard_targets(v)
    hand_candidates=tuple(c for c in v.hand if c.level<=4 and normal_monster(c,v)
                          and not is_flip(c,v) and c.code!=KURIBOH)
    # Known hand monsters and their actually usable equips count as outs.
    current_out=(any(can_answer(v,c) for c in hand_candidates) or
                 bool(targets and all(has_out(v,m) for m in targets)) or
                 bool(targets and spell_ready(45986603,v,v.opponent_turn) and len(v.own)<5
                      and any(not m.effect_target_restricted for m in targets)))
    maha=Card(MAHA,1550,1400,4)
    vorse=Card(VORSE,1900,1200,4)
    maha_available=not available or any(c.code==MAHA for c in available)
    vorse_available=not available or any(c.code==VORSE for c in available)
    maha_out=maha_available and bool(codes) and can_answer(v,maha)
    vorse_out=vorse_available and can_answer(v,vorse)
    base=search_rank(card,v)
    if targets and not current_out:
        # If neither searchable attacker can answer the board, a reset
        # is preferable to a combo that cannot actually beat the threat.
        if not maha_out and not vorse_out and card.code==JAR and jar_on(v):
            return base+500
    if card.code==MAHA:
        return base+(300 if codes and (current_out or not targets or can_answer(v,card)) else 0)
    if card.code==VORSE:
        return base+(300 if (not codes or targets and not current_out and not maha_out) else 100)
    return base

def combo_preferences(v,m,code):
    if not m or not m.card or not m.face_up or not m.in_attack or m.cannot_attack or m.effect_target_restricted:
        return -10000
    if not equip_context_allowed(initial(v),code,m):
        return -10000
    if m.slot in v.stolen_slots and m.slot not in v.equipped_control_slots:
        return -10000
    existing=tuple(k for _,enemy,slot,k in v.equip_links if not enemy and slot==m.slot)
    codes=usable_equips(v)
    if code not in codes:
        return -10000
    # When a target prompt has already paid the activation from hand,
    # callers add the resolving equip back into the available pool.
    score=-10000
    for target in v.opposing:
        if not target.card or not target.face_up or target.battle_protection or m.slot in target.protected_against:
            continue
        if beats(m.card.attack,target,m.slot):
            continue
        atk,group=best_combo(v,m.card,target_stat(target),codes=codes,disabled=m.disabled,existing=existing)
        if code in group and beats(atk,target,m.slot):
            score=max(score,760+min(100,atk/100)-20*(len(group)-1))
    # Direct attacks can also require several spells; the useful threshold
    # is the damage missing from the ENTIRE current attack force.
    if v.battle_available and not v.main_phase_2 and not v.opposing and not battle_restricted(initial(v)):
        state=initial(v)
        before=projected_battle(state,rule_trades=True)
        if before.enemy_life>0 and any(slot==m.slot for slot,_ in before.moves):
            atk,group=best_combo(v,m.card,m.card.attack+before.enemy_life-1,
                                 codes=codes,disabled=m.disabled,existing=existing)
            if code in group and atk-m.card.attack>=before.enemy_life:
                score=max(score,1250-10*(len(group)-1))
    # Develop a sensible public-board defense even on the first turn.
    # No assumption that another Maha Vailo will be drawn later.
    # Keep one equip sufficient to cross the ordinary early-era 1900 wall.
    threat=enemy_threat(v)
    if threat>0 and m.card.attack<=threat:
        atk,group=best_combo(v,m.card,threat,codes=codes,disabled=m.disabled,existing=existing)
        if code in group and atk>threat and not any(t.face_up and t.card and
                t.in_attack and not t.cannot_attack and t.card.attack>=atk for t in v.opposing):
            reserve_maha=(m.card.code!=MAHA and any(c.code==MAHA for c in v.hand)
                          and v.normal_available and len(v.own)<5 and not from_view(v).monster_negated)
            if not reserve_maha:
                score=max(score,480-15*(len(group)-1)+min(30,atk/100))
    return score

def equip_development(v,result,profile=None):
    """Compare actual summon+equip lines, including ordinary attackers."""
    if v.opponent_turn or not v.normal_available or len(v.own)>=5:
        return
    codes=usable_equips(v)
    normals=[(i,item) for i,item in enumerate(result) if item.choice.action=="normal_summon"
             and item.choice.card and item.choice.card.level<=4
             and item.choice.card.code!=KURIBOH and not is_flip(item.choice.card,v)
             and not (v.exodia_possible and item.choice.card.code in EXODIA)]
    if not normals:
        return
    # Evaluate all candidates before changing any score. No special treatment
    # of Maha unless the actual current hand/field can support it.
    slot=next(i for i in range(5) if all(m.slot!=i for m in v.own))
    for i,item in normals:
        card=boosted(item.choice.card,v)
        if item.score<=-1000:
            continue
        atk,group=best_combo(v,card,codes=codes,on_field=False)
        if not group:
            continue
        m=Monster(slot,card,True,True)
        state=initial(replace(v,own=v.own+(m,),normal_available=False))
        before=projected_battle(state,rule_trades=True) if v.battle_available else None
        after=state
        for code in group:
            body=next(x for x in after.own if x.slot==slot)
            after=equip_transition(after,code,body)
        battle=projected_battle(after,rule_trades=True) if before is not None else None
        if before is not None and before.enemy_life>0 and battle.enemy_life<=0 and all(t.card for t in v.opposing):
            val=1240-len(group)*10
        elif any(t.card and t.face_up and not beats(card.attack,t,slot) and beats(atk,t,slot)
                 and not battle_out(v,t,include_hand=False) for t in v.opposing):
            val=340+atk/100-5*len(group)
        elif not v.opposing and atk>1900 and card.attack<=1900:
            val=250+atk/100-5*len(group)
        else:
            continue
        result[i]=ScoredChoice(item.choice,{"normal_summon_with_available_equips":max(item.score,val)})
    if profile=="kaiba_equip" and not v.main_phase_2 and not v.own and not codes and (
            v.turn<=2 or not v.battle_available and not v.opposing):
        alternatives=[item for item in result if item.choice.action in ("normal_summon","set_monster")
                      and item.choice.card and item.choice.card.code!=MAHA and item.score>0]
        if alternatives:
            best=max(item.score for item in alternatives)
            for i,item in enumerate(result):
                c=item.choice
                if c.action not in ("normal_summon","set_monster") or not c.card or c.card.code!=MAHA:
                    continue
                # Preserve a genuine immediate out or win, rather than a
                # rigid prohibition on deploying the deck's key monster.
                unique_out=c.action=="normal_summon" and v.battle_available and any(
                    t.face_up and t.card and beats(boosted(c.card,v).attack,t) and not any(
                        n.choice.action=="normal_summon" and beats(boosted(n.choice.card,v).attack,t)
                        for n in alternatives) for t in v.opposing)
                if item.score>=1000 or unique_out:
                    continue
                result[i]=ScoredChoice(c,{"keep_unsupported_opening_maha":min(item.score,best-1)})

def metal_rank(v,m):
    if not m or not m.card or not m.face_up or m.effect_target_restricted:
        return -10000
    r=from_view(v)
    if r.trap_negated or r.trap_prohibited:
        return -10000
    bonus=500 if m.card.code==MAHA and not m.disabled and not r.monster_negated else 0
    if v.battle_active:
        if v.opponent_turn:
            a=next((x for x in v.opposing if x.slot==v.incoming_attacker_slot),None)
            if not a or not a.card or m.slot!=v.incoming_target_slot:return -10000
            before=m.card.attack if m.in_attack else m.card.defense
            after=before+300+(bonus if m.in_attack else 0)
            if a.card.attack>=before and (after>a.card.attack or not m.in_attack and after==a.card.attack):
                return 900
            if m.in_attack and a.card.attack-before>=v.life>a.card.attack-after:
                return 1200
        elif m.slot==v.own_attacker_slot:
            d=next((x for x in v.opposing if x.slot==v.own_attack_target_slot),None)
            after=m.card.attack+300+bonus+(d.card.attack//2 if d and d.card else 0)
            if d and d.card and not beats(m.card.attack,d,m.slot) and beats(after,d,m.slot):
                return 900
            if d is None and m.card.attack<v.opposing_life<=after:return 1200
        return -10000
    if not v.opponent_turn and not m.cannot_attack and m.in_attack:
        for t in v.opposing:
            if t.face_up and t.card and not beats(m.card.attack,t,m.slot) and beats(m.card.attack+300+bonus+t.card.attack//2,t,m.slot):
                return 820
        if not v.opposing and v.battle_available and m.card.attack<v.opposing_life<=m.card.attack+300+bonus:
            return 1060
    return -10000

def ready_metal_battle(v,result):
    """Consider an already set, usable Metalmorph before declaring an attack.
    The actual chain still follows the native legal activation window."""
    r=from_view(v)
    if v.opponent_turn or r.trap_negated or r.trap_prohibited:
        return
    code=next((k for k in v.ready_trap_codes if k in METAL),None)
    if code is None or not any(i.choice.action in ("attack","attack_target","battle_phase") for i in result):
        return
    choices=tuple(i.choice for i in result)
    for m in v.own:
        if not m.card or not m.face_up or not m.in_attack or m.cannot_attack or m.effect_target_restricted:
            continue
        if not any(t.card and t.face_up and not beats(m.card.attack,t,m.slot) and
                   beats(m.card.attack+300+(500 if m.card.code==MAHA and not m.disabled and not r.monster_negated else 0)+t.card.attack//2,t,m.slot)
                   for t in v.opposing):
            continue
        bonus=500 if m.card.code==MAHA and not m.disabled and not r.monster_negated else 0
        changed=replace(m,card=replace(m.card,attack=m.card.attack+300+bonus,defense=m.card.defense+300))
        vv=replace(v,own=tuple(changed if x==m else x for x in v.own),
                   equip_links=v.equip_links+((False,False,m.slot,code),))
        values=battle_choice_values(vv,choices,rule_trades=True)
        for i,item in enumerate(result):
            c=item.choice
            relevant=(c.action=="battle_phase" or c.action=="attack" and c.slot==m.slot or
                      c.action=="attack_target" and v.attacking and v.attacking.slot==m.slot)
            val=values.get(c.index,-10000)
            if relevant and val>0:
                score=110+min(35,val) if c.action=="battle_phase" else val
                if score>item.score:
                    result[i]=ScoredChoice(c,{"prepare_attack_with_ready_metalmorph":score})


def known_equip_lethal(v,choices=()):
    """Bounded public-info lethal check before increasing the opponent's LP.

    Try legal low-level Normal Summons and known available spell boosts.
    The direct-attack case can distribute equipment among the existing
    attackers. For battles against known monsters, compare each candidate
    receiving all legal boosts, not hidden opponent cards.
    """
    if not v.battle_available or v.main_phase_2 or v.opponent_turn or any(t.card is None for t in v.opposing):
        return False
    boards=[v]
    if v.normal_available and len(v.own)<5:
        slot=next(i for i in range(5) if all(m.slot!=i for m in v.own))
        for c in choices:
            if c.action=="normal_summon" and c.card and c.card.level<=4 and c.card.code!=KURIBOH and not is_flip(c.card,v) and not (
                    v.exodia_possible and c.card.code in EXODIA):
                hand=list(v.hand)
                if c.card not in hand:continue
                hand.remove(c.card)
                boards.append(replace(v,own=v.own+(Monster(slot,boosted(c.card,v),True,True),),
                                      hand=tuple(hand),normal_available=False))
    for board in boards:
        state=initial(board)
        if battle_restricted(state):continue
        before=projected_battle(state,rule_trades=True)
        if before.enemy_life<=0:return True
        codes=usable_equips(board)
        if not codes:continue
        targets=tuple(m for m in board.own if m.card and m.face_up and m.in_attack and not m.cannot_attack and not m.effect_target_restricted
                      and (m.slot not in board.stolen_slots or m.slot in board.equipped_control_slots))
        # Try all boosts on each attacker. For direct attacks, additionally
        # greedily allocate each equip by its marginal ATK contribution.
        for m in targets:
            _,group=best_combo(board,m.card,codes=codes,disabled=m.disabled,
                               existing=tuple(k for _,enemy,slot,k in board.equip_links if not enemy and slot==m.slot))
            after=state
            for code in group:
                body=next(x for x in after.own if x.slot==m.slot)
                after=equip_transition(after,code,body)
            if group and projected_battle(after,rule_trades=True).enemy_life<=0:return True
        if not board.opposing and targets:
            after=state
            for code in codes:
                eligible=[m for m in after.own if m.slot in {t.slot for t in targets} and not m.cannot_direct_attack]
                if not eligible:break
                def gain(m):
                    existing=tuple(k for _,enemy,slot,k in after.equips if not enemy and slot==m.slot)
                    return equip_boost(board,m.card,code,disabled=m.disabled,existing=existing)
                m=max(eligible,key=gain)
                if gain(m)>0:after=equip_transition(after,code,m)
            if projected_battle(after,rule_trades=True).enemy_life<=0:return True
    return False

def upstart_value(v,choices=()):
    if v.deck_count<=1:
        return -10000
    if not v.battle_available or v.main_phase_2 or v.opponent_turn:
        return 1180
    # If existing cards already offer lethal, don't give it away for a
    # random draw. LP-dependent Megamorph is recalculated by change_life.
    if known_equip_lethal(v,choices):
        changed=change_life(initial(v),enemy_life=v.opposing_life+1000)
        future=replace(v,opposing_life=v.opposing_life+1000,own=changed.own,opposing=changed.opp)
        if not known_equip_lethal(future,choices):
            return -10000
    return 1180

def shared_equip_preferences(v,result,profile=None):
    voluntary=any(i.choice.action in VOLUNTARY for i in result)
    # Native equip choices may no longer list the spell in hand during
    # target selection. Restore only that known resolving card.
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        if item.score<=-100000000:
            continue
        if a=="activate" and code in EQUIPS and voluntary and not v.opponent_turn and not card_activation_state(c,v) and (code!=MEGA or v.life<v.opposing_life):
            val=max((combo_preferences(v,m,code) for m in v.own),default=-10000)
            if val>0:value=max(item.score,val)
        elif a in TARGETS and v.effect_code in EQUIPS and c.target_zone==4 and not c.opposing_target and (v.effect_code!=MEGA or v.life<v.opposing_life):
            m=next((m for m in v.own if m.slot==c.slot),None)
            # If activation removed the spell from hand, use a temporary
            # ready-set entry without requiring another backrow slot.
            vv=replace(v,ready_set_spells=v.ready_set_spells+(Card(v.effect_code,0,0,0),)) if v.effect_code not in usable_equips(v) else v
            val=combo_preferences(vv,m,v.effect_code)
            if val>0:value=max(item.score,val)
        elif code in METAL and a=="set_spell_trap" and not from_view(v).trap_negated:
            value=max(item.score,85)
        elif code in METAL and a in ("activate","chain") and voluntary:
            value=-10000 if card_activation_state(c,v) else max((metal_rank(v,m) for m in v.own),default=-10000)
        elif v.effect_code in METAL and a in TARGETS and c.target_zone==4:
            m=next((m for m in v.own if m.slot==c.slot),None) if not c.opposing_target else None
            value=metal_rank(v,m)
        elif code==UPSTART and a=="activate" and voluntary:
            value=-10000 if card_activation_state(c,v) else upstart_value(v,tuple(j.choice for j in result))
        elif a in ("yes","no") and (c.source_code==NUZZLER or v.effect_code==NUZZLER):
            # Optional 500 LP recycle: preserve a vital out, not a routine
            # draw lock when the hand already has adequate equipment.
            useful=v.life>1500 and len(usable_equips(v))==0 and not from_view(v).spell_negated and any(h.code==MAHA for h in v.hand) or (
                v.life>2000 and len(usable_equips(v))==0 and not from_view(v).spell_negated and any(m.card and m.card.code==MAHA for m in v.own))
            value=1000 if (a=="yes")==bool(useful) else -10000
        if value is not None:
            result[i]=ScoredChoice(c,{"shared_equip_tactics":value})

    ready_metal_battle(v,result)
    equip_development(v,result,profile)


def score_choices(v,choices,plan_intents=None):
    from ai.kaiba_dragon import score_choices as inherited
    result=inherited(v,choices,plan_intents)
    for i,item in enumerate(result):
        c=item.choice
        if c.action=="normal_summon" and c.card and c.card.code==MAHA:
            codes=usable_equips(v)
            if codes and item.score>-1000 and not (v.exodia_possible and c.card.code in EXODIA):
                atk,_=best_combo(v,boosted(c.card,v))
                if not v.opposing or any(beats(atk,t) for t in v.opposing):
                    result[i]=ScoredChoice(c,{"maha_immediate_equip_line":max(item.score,250+atk/100)})
        elif c.action=="grave_target" and c.card and c.card.code==MAHA and v.effect_code in REBIRTH:
            codes=usable_equips(v)
            if codes and can_answer(v,c.card):
                atk,_=best_combo(v,boosted(c.card,v))
                result[i]=ScoredChoice(c,{"revive_maha_with_equips":max(item.score,100+atk/100)})
    shared_equip_preferences(v,result,profile="kaiba_equip")
    return result
