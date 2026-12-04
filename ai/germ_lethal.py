"""Win with existing Giant Germs by deliberately losing battles.

An ordinary suicidal attack remains forbidden unless this bounded public
line actually wins. Native legality is checked again after every action.
No hypothetical recruits from the Deck are counted.
"""
from dataclasses import replace
from ai.predictive import (initial, battle_restricted, attack_step, possible_targets,
    morph_targets, morph_adjust, metalmorph_slots, pendant_links, attack_cost)
from ai.decks.beatdown import ScoredChoice

GERM=95178994
# Known continuous burn prevention/reversal or grave replacement.
BURN_BLOCKERS={12298909,49522489,47606319,30241314,81674782,61528025,84913360}
# Avoid counting a target whose own battle-destruction trigger could
# introduce an unmodeled board before the remaining crashes.
RECRUITERS={95178994,83011277,83011278,95956346,77585513,75499502,86988864,51275027}

def winning_crashes(v,choices):
    if v.opponent_turn or v.main_phase_2 or not (v.battle_available or v.battle_active):
        return ()
    s=initial(v)
    if battle_restricted(s) or s.own_battle_protected or v.opposing_life<=0:return ()
    face=(*v.own_face_up_backrow,*(k for k in v.opposing_backrow if k is not None))
    if any(k in BURN_BLOCKERS for k in face) or any(
            m.face_up and m.card and not m.disabled and m.card.code in BURN_BLOCKERS
            for m in (*v.own,*v.opposing)):
        return ()
    movable={c.slot for c in choices if c.action=="reposition"} if not v.battle_active else set()
    declarations={c.slot for c in choices if c.action=="attack"}
    target_choices={c.slot for c in choices if c.action=="attack_target"}
    selecting=bool(target_choices) and v.attacking is not None
    ready=set(v.battle_ready_slots) if v.battle_ready_slots is not None else {m.slot for m in v.own}
    if declarations:ready=declarations
    if selecting:ready.add(v.attacking.slot)
    germs=tuple(m for m in v.own if m.card and m.card.code==GERM and m.face_up
                and m.slot not in v.stolen_slots and not m.cannot_attack and not m.battle_protection
                and ((m.in_attack and m.slot in ready) or
                     (not m.in_attack and m.slot in movable and not m.cannot_change_position
                      and m.slot not in v.position_locks)))
    if len(germs)*500<v.opposing_life:return ()
    slots={m.slot for m in germs}
    own=tuple(replace(m,in_attack=True) if m.slot in slots else m for m in s.own)
    morphs=morph_targets(s)
    metal=metalmorph_slots(s)
    pendants=pendant_links(s)
    cost=attack_cost(s)
    best=None
    def search(row,opp,life,enemy_life,left,deck,moves):
        nonlocal best
        if life<=0:return
        if enemy_life<=0:
            key=(v.life-life,len(moves),moves)
            if best is None or key<best[0]:best=(key,moves)
            return
        if not left or len(left)*500<enemy_life:return
        for a in row:
            if a.slot not in left:continue
            if selecting and not moves and a.slot!=v.attacking.slot:continue
            for t in possible_targets(a,opp):
                if not t or not t.card or not t.face_up or not t.in_attack:continue
                if selecting and not moves and t.slot not in target_choices:continue
                if a.card.attack+metal.count(a.slot)*t.card.attack//2>t.card.attack:continue
                if t.slot in a.protected_against:continue
                # A mutual destruction can cause other mandatory effects.
                # Only model ordinary targets in these deliberate crashes.
                if a.card.attack+metal.count(a.slot)*t.card.attack//2==t.card.attack and (
                        t.card.code in RECRUITERS or t.card.code in (26202165,78010363)):
                    continue
                paid=0 if selecting and not moves else cost
                if deck<paid:continue
                step=attack_step(row,opp,life,enemy_life,a,t,morphs,False,metal,pendants)
                if step.life<=0 or any(m.slot==a.slot for m in step.own):continue
                burn=max(0,step.enemy_life-500)
                if step.enemy_life<=0:burn=step.enemy_life
                nr=morph_adjust(step.own,False,morphs,step.life,step.enemy_life,step.life,burn)
                no=morph_adjust(step.opp,True,morphs,step.life,step.enemy_life,step.life,burn)
                search(nr,no,step.life,burn,left-{a.slot},deck-paid,moves+((a.slot,t.slot),))
    search(own,s.opp,s.life,s.enemy_life,slots,s.deck,())
    return best[1] if best else ()

def prefer_germ_lethal(v,result):
    choices=tuple(x.choice for x in result)
    plan=winning_crashes(v,choices)
    if not plan:return
    used={a for a,_ in plan}
    needs={m.slot for m in v.own if m.slot in used and not m.in_attack}
    a,t=plan[0]
    for i,item in enumerate(result):
        c=item.choice
        selected=(c.action=="reposition" and c.slot in needs or
                  c.action=="battle_phase" and not needs or
                  c.action=="attack" and c.slot==a and not needs or
                  c.action=="attack_target" and c.slot==t and not needs)
        if selected:
            result[i]=ScoredChoice(c,{"giant_germ_winning_crash":2500.0})
