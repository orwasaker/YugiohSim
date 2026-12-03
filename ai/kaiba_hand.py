"""Early-era hand disruption, based on legal actions and confirmed public data.

Do not reserve equipment for hypothetical draws or force weak attacks.
The deck-specific part adds a modest preference for a useful White Magical
Hat; the card-effect rules apply to other decks as well.
"""
from collections import Counter
from dataclasses import replace
from ai.observation import Card, Monster
from ai.decks.beatdown import ScoredChoice
from ai.card_strength import hand_removal_score
from ai.early_rules import (VOLUNTARY, boosted, normal_monster, is_monster,
    is_flip, enemy_threat, target_stat, beats, KURIBOH, EXODIA, projected_incoming)
from ai.floodgates import from_view, card_activation_state
from ai.predictive import (initial, projected_battle, battle_restricted, attack_cost,
    possible_targets, attack_step, morph_targets, metalmorph_slots, pendant_links,
    ready_slots, disruption_allowed, DELINQUENT_DUO, CONFISCATION, FORCEFUL_SENTRY,
    HAND_DISRUPTION, FUSIONS, SUB, POLY, EQUIPS)
from ai.kaiba_equip import usable_equips, best_combo, equip_boost

HAT=15150365
ROBBIN=88279736
TARGETS={"opponent_hand_target","hand_to_deck_target","select_toggle","select_card"}
EQUIP_TARGETS={"equip_target","effect_target","select_toggle","select_card"}
SWEEPS={18144506,18144507,19613556,1224927}
REVIVAL={83764718,83764719,70828912}
CONTROL={4031928,45986603,87910978}
BOARD_REMOVAL={12580477,53129443,44095762}
DRAW={55144522,79571449}
ATTACK_REMOVAL={14315573,44095762,60082869,18807108}
IMPORTANT={*BOARD_REMOVAL,*CONTROL,*REVIVAL,*DRAW,*SWEEPS}

def hand_disruption_value(v,code,available=()):
    if v.opponent_turn or not disruption_allowed(initial(v),code):
        return -10000
    n=v.opposing_hand_count
    # When LP are scarce and a clear direct attack can remove the hand
    # for free, save paid disruption. No assumptions about hidden cards.
    if code in (DELINQUENT_DUO,CONFISCATION) and v.life<=3000 and not v.opposing_backrow and v.battle_available:
        # Removing a battle hand trap before the attack can secure a
        # visible winning line; discard-on-damage is too late for that.
        lethal=all(t.face_up and t.card for t in v.opposing) and projected_battle(initial(v),rule_trades=True).enemy_life<=0
        if not lethal and guaranteed_discard_capacity(v)>=n:return -10000
    # With enough cards, maximize Duo's two-card advantage before paying
    # for targeted selection. If only one card is left, use free Sentry.
    if code==DELINQUENT_DUO:
        if n>=2:return 1160
        if FORCEFUL_SENTRY in available:return -10000
        return 800
    if code==CONFISCATION:
        if n==1 and FORCEFUL_SENTRY in available:return -10000
        # Avoid paying solely to enable a subsequent Megamorph: the hand
        # spell must be useful on its own and not expose visible lethal.
        if projected_incoming(v)>=v.life-1000 and projected_incoming(v)<v.life:
            return -10000
        return 1140 if n>=3 or FORCEFUL_SENTRY not in available else 1110
    return 1130 if n>=3 else 1150 if n==1 else 1120

def hand_target_rank(card,v,revealed=(),source=0):
    """Marginal harm to the opponent, after Confiscation/Sentry reveals."""
    if card is None:return 0
    pool=tuple(c for c in revealed if c) or v.known_opposing_hand
    types=dict(v.card_types)
    code=card.code
    rank=hand_removal_score(card,pool,types,len(v.hand))
    # Protect a public-board winning battle from playable hand effects.
    # This applies only after an actual reveal, never to hidden identities.
    if source in (CONFISCATION,FORCEFUL_SENTRY) and not v.opponent_turn and v.battle_available and all(t.face_up and t.card for t in v.opposing):
        battle=projected_battle(initial(v),rule_trades=True)
        if battle.life>0 and battle.enemy_life<=0:
            # Kuriboh, Gorz, Battle Fader, Swift Scarecrow, Tragoedia,
            # and Battle-phase hand protection. Gorz requires no cards
            # on its controller's field; Fader/Scarecrow require direct
            # attacks. Tragoedia can trigger after battle damage.
            direct=any(target is None for _,target in battle.moves)
            if code==KURIBOH or code==44330098 and not v.opposing and not v.opposing_backrow or code in (19665973,18964575) and direct or code==98777036:
                rank+=10000
    bodies=tuple(m for m in v.own if m.card and m.face_up)
    strength=max((m.card.attack for m in bodies),default=0)
    if code in BOARD_REMOVAL and bodies:
        rank+=min(55,12*len(bodies)+strength/140)
        if code==53129443 and len(v.opposing)>len(bodies):
            rank-=20
    if code in SWEEPS and v.own_backrow:
        rank+=min(45,12*len(v.own_backrow)+10*sum(k in (45986603,70828912) for k in v.own_backrow))
    if code in CONTROL and bodies:
        rank+=min(45,strength/90)
    if code in REVIVAL:
        grave=tuple(c for c in v.own_grave+v.opposing_grave if is_monster(c,v))
        if code==70828912:grave=tuple(c for c in v.opposing_grave if is_monster(c,v))
        rank+=min(35,max((c.attack for c in grave),default=0)/100)
        if not grave:rank-=25
    if code in DRAW:rank+=25
    summonable=tuple(c for c in pool if normal_monster(c,v) and c.level<=4 and c.code!=KURIBOH)
    if not v.opposing and len(summonable)==1 and card==summonable[0]:
        rank+=80
    elif card in summonable:
        rank+=card.attack/140
    if is_monster(card,v) and card.level>=5 and normal_monster(card,v):
        need=2 if card.level>=7 else 1
        possible=len(v.opposing)>=need or any(c.code in (4031928,45986603,68005187,83764718,83764719) for c in pool)
        if not possible:rank-=25
    if code==POLY:
        counts=Counter(c.code for c in pool if c.code!=POLY)
        counts.update(m.card.code for m in v.opposing if m.face_up and m.card)
        if any((missing:=sum((Counter(recipe)-counts).values()))==0 or missing==1 and counts[SUB]
               for recipe in FUSIONS.values()):
            rank+=35
    if source==FORCEFUL_SENTRY and code in (26202165,78010363,31786629):
        # Return, rather than discard, if the card is useful in the grave.
        rank+=8
    return rank

def live_robbins(v):
    r=from_view(v)
    if r.trap_negated:return 0
    active=v.own_face_up_backrow if v.active_own_backrow is None else v.active_own_backrow
    return active.count(ROBBIN)

def ready_robbins(v):
    return 0 if from_view(v).trap_negated else v.ready_trap_codes.count(ROBBIN)

def hat_live(v,m):
    return bool(m and m.card and m.card.code==HAT and not m.disabled and not from_view(v).monster_negated)

def safe_damage(v,m,target):
    """Expected *battle* damage, not burn from destroying a card."""
    if not m or not m.card or m.cannot_attack or not m.face_up or not m.in_attack:
        return 0
    s=initial(v)
    if battle_restricted(s):return 0
    if target is None:
        if m.cannot_direct_attack:return 0
        damage=m.card.attack
    else:
        if not target.face_up or not target.card or not target.in_attack:
            return 0
        damage=m.card.attack+metalmorph_slots(s).count(m.slot)*target.card.attack//2-target.card.attack
    if damage<=0:return 0
    step=attack_step(s.own,s.opp,s.life,s.enemy_life,m,target,morph_targets(s),
                     s.own_battle_protected,metalmorph_slots(s),pendant_links(s))
    if step.life<=0 or step.life<v.life or not any(a.slot==m.slot for a in step.own):
        return 0
    return damage

def attack_targets(v,m):
    targets=possible_targets(m,v.opposing)
    if v.battle_active and v.own_attacker_slot==m.slot and v.own_attack_target_slot is not None:
        targets=tuple(t for t in targets if t is not None and t.slot==v.own_attack_target_slot)
    return targets

def attack_opportunities(v):
    """Known remaining attacks capable of producing a discard trigger."""
    if v.opponent_turn or not (v.battle_available or v.battle_active):
        return ()
    s=initial(v)
    if battle_restricted(s) or s.deck<attack_cost(s):return ()
    ready=v.battle_ready_slots if v.battle_ready_slots is not None else ready_slots(s.own)
    if v.own_attacker_slot is not None:ready=tuple(set(ready)|{v.own_attacker_slot})
    return tuple(m for m in v.own if m.slot in ready and
                 any(safe_damage(v,m,t)>0 for t in attack_targets(v,m)))

def guaranteed_discard_capacity(v):
    """Count safe damage events in a single realizable battle sequence.
    Never count every attacker against the same defender independently.
    Unknown sets or unresolved disruptive effects are not guaranteed.
    """
    if v.opponent_turn or not v.battle_available or any(not t.face_up or not t.card for t in v.opposing):
        return 0
    robbins=live_robbins(v)
    if not robbins and not any(hat_live(v,m) for m in v.own):return 0
    s=initial(v)
    if battle_restricted(s):return 0
    result=projected_battle(s,rule_trades=True)
    own,opp,life,enemy_life=s.own,s.opp,s.life,s.enemy_life
    capacity=0
    # Avoid counting through effects with unmodeled battle interruptions.
    from ai.predictive import interrupts_battle
    for attacker,target in result.moves:
        m=next((m for m in own if m.slot==attacker),None)
        t=next((t for t in opp if t.slot==target),None) if target is not None else None
        if not m or target is not None and t is None:break
        board=replace(v,own=own,opposing=opp,life=life,opposing_life=enemy_life)
        if safe_damage(board,m,t)>0:
            capacity+=robbins+int(hat_live(v,m))
        step=attack_step(own,opp,life,enemy_life,m,t,morph_targets(initial(board)),
                         s.own_battle_protected,metalmorph_slots(s),pendant_links(s))
        if step.life<life or interrupts_battle(t) or (t and t.card and t.card.code in (95178994,83011278,83011277,13945283)):
            break
        own,opp,life,enemy_life=step.own,step.opp,step.life,step.enemy_life
        if enemy_life<=0:break
    return capacity


def hat_line(v,card,*,existing=(),disabled=False,slot=None):
    """Cheapest current equip subset that permits a useful damage attack.

    This is not a forecast of the opponent's next draw or hidden defenses.
    """
    if not card or not v.opposing_hand_count or from_view(v).monster_negated or disabled:
        return None
    if slot is None:slot=next((i for i in range(5) if all(m.slot!=i for m in v.own)),None)
    if slot is None:return None
    if v.opposing and not any(t.face_up and t.in_attack and t.card for t in v.opposing):
        return None
    dummy=Monster(slot,card,True,True)
    board=replace(v,own=tuple(m for m in v.own if m.slot!=slot)+(dummy,))
    if battle_restricted(initial(board)):return None
    candidates=[]
    for target in attack_targets(board,dummy):
        if target is not None and (not target.face_up or not target.in_attack or not target.card):
            continue
        threshold=0 if target is None else target.card.attack
        atk,group=(card.attack,()) if card.attack>threshold else best_combo(
            board,card,threshold,disabled=disabled,existing=existing)
        if atk<=threshold:continue
        attacker=replace(dummy,card=replace(card,attack=atk))
        future=replace(board,own=tuple(attacker if m.slot==slot else m for m in board.own))
        if safe_damage(future,attacker,target)>0:
            candidates.append((len(group),-(atk-threshold),atk,group))
    if not candidates:return None
    _,_,atk,group=min(candidates)
    return atk,group

def search_bonus(v,card):
    # No special search premium for White Magical Hat. Only the existing
    # genuine fusion-material search bonus remains for this deck.
    from ai.kaiba_fusion import search_bonus as fusion_bonus
    return fusion_bonus(v,card) if card else 0

def hat_equip_rank(v,m,code):
    if not hat_live(v,m) or not v.opposing_hand_count or m.cannot_attack or not m.face_up or not m.in_attack or m.effect_target_restricted:
        return -10000
    if m.slot in v.stolen_slots and m.slot not in v.equipped_control_slots:
        return -10000
    if not v.battle_available or v.main_phase_2:return -10000
    existing=tuple(k for _,enemy,slot,k in v.equip_links if not enemy and slot==m.slot)
    line=hat_line(v,m.card,existing=existing,disabled=m.disabled,slot=m.slot)
    if line is None:return -10000
    atk,group=line
    if code not in group:return -10000
    if enemy_threat(v)>atk:return -10000
    return 820-15*(len(group)-1)+min(30,atk/100)

def robbin_activation(v):
    if v.opponent_turn or v.damage_step or not v.opposing_hand_count or from_view(v).trap_negated:
        return -10000
    opportunities=attack_opportunities(v)
    if not opportunities:return -10000
    active=live_robbins(v)
    pending=sum(not enemy and code==ROBBIN for enemy,_,_,code in v.chain_sources)
    # Each successful damage event can trigger each face-up copy. Don't
    # expose an additional copy if the current ones already exhaust the hand.
    expected=len(opportunities)*(active+pending)+sum(hat_live(v,m) for m in opportunities)
    if expected>=v.opposing_hand_count:return -10000
    return 980

def hand_battle_bonus(v,choice):
    if not v.opposing_hand_count or v.opponent_turn:
        return 0
    live=live_robbins(v)
    if choice.action=="battle_phase":
        opportunities=attack_opportunities(v)
        return min(60,12*min(v.opposing_hand_count,sum(live+int(hat_live(v,m)) for m in opportunities)))
    attacker=v.attacking if choice.action=="attack_target" else next((m for m in v.own if m.slot==choice.slot),None)
    if not attacker:return 0
    attacker=next((m for m in v.own if m.slot==attacker.slot),attacker)
    targets=(tuple(m for m in v.opposing if m.slot==choice.slot) if choice.action=="attack_target" else attack_targets(v,attacker))
    if choice.action=="attack" and choice.direct and not attacker.cannot_direct_attack:targets=targets+(None,)
    if not any(safe_damage(v,attacker,t)>0 for t in targets):return 0
    return 9*min(v.opposing_hand_count,live+int(hat_live(v,attacker)))

def shared_hand_preferences(v,result,profile=None):
    voluntary=any(i.choice.action in VOLUNTARY for i in result)
    available=tuple(i.choice.card.code if i.choice.card else i.choice.source_code for i in result
                    if i.choice.action=="activate" and not card_activation_state(i.choice,v))
    revealed=tuple(i.choice.card for i in result if i.choice.opposing_target and i.choice.action in TARGETS and i.choice.card)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        reason="hand_disruption_tactics"
        if item.score<=-100000000:continue
        if code in HAND_DISRUPTION and a=="activate" and voluntary:
            value=-10000 if card_activation_state(c,v) else hand_disruption_value(v,code,available)
        elif v.effect_code in (CONFISCATION,FORCEFUL_SENTRY) and a in TARGETS and c.opposing_target and c.target_zone==2:
            value=hand_target_rank(c.card,v,revealed,v.effect_code)
            reason="revealed_hand_tactical_target"
        elif code==ROBBIN and a=="set_spell_trap" and not from_view(v).trap_negated:
            value=max(item.score,85 if profile=="kaiba_hand" else 65)
        elif code==ROBBIN and a in ("activate","chain") and voluntary and not c.origin_face_up:
            value=-10000 if card_activation_state(c,v) else robbin_activation(v)
            reason="robbin_before_damage"
        elif code==ROBBIN and a in ("activate","chain") and not voluntary:
            value=max(item.score,950)
        elif a in ("yes","no") and (c.source_code in (HAT,ROBBIN) or v.effect_code in (HAT,ROBBIN)) and v.battle_damage_resolved:
            value=1000 if (a=="yes")==bool(v.opposing_hand_count) else -10000
        elif a in ("attack","attack_target","battle_phase") and 0<item.score<1000:
            bonus=hand_battle_bonus(v,c)
            if bonus:
                value=item.score+bonus
                reason="battle_damage_hand_loss_bonus"
        elif profile=="kaiba_hand" and code==HAT and a=="normal_summon" and item.score>0 and v.battle_available and not v.main_phase_2:
            line=hat_line(v,boosted(c.card,v))
            if line is not None:
                atk,group=line
                if atk>=enemy_threat(v) and len(group)<=2:
                    # Prefer a useful Hat in an open battle, not a fragile
                    # 1000 ATK monster for a speculative future discard.
                    value=max(item.score,265+atk/100-20*len(group))
                    reason="hat_immediate_discard_line"
        elif a=="activate" and code in EQUIPS and voluntary and not card_activation_state(c,v):
            val=max((hat_equip_rank(v,m,code) for m in v.own),default=-10000)
            if val>0:value=max(item.score,val)
        elif v.effect_code in EQUIPS and a in EQUIP_TARGETS and not c.opposing_target and c.target_zone==4:
            m=next((m for m in v.own if m.slot==c.slot),None)
            vv=replace(v,ready_set_spells=v.ready_set_spells+(Card(v.effect_code,0,0,0),)) if v.effect_code not in usable_equips(v) else v
            val=hat_equip_rank(vv,m,v.effect_code)
            if val>0:value=max(item.score,val)
        if value is not None:result[i]=ScoredChoice(c,{reason:value})

def score_choices(v,choices,plan_intents=None):
    # All rule-driven pilots pass through shared_decisions afterwards.
    # Inherit Fusion and Blue-Eyes rules without adding the bonus twice.
    from ai.kaiba_fusion import score_choices as inherited
    return inherited(v,choices,plan_intents)
