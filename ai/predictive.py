"""Bounded, player-visible early-era forward model. Native engine remains authoritative."""
from dataclasses import dataclass, replace
from itertools import combinations
from collections import Counter
from ai.observation import Card, Monster

EQUIPS={40619825:1000,65169794:500,98495314:500,64047146:700,99597615:700,83225447:700,22046459:0}
REBORN={83764718,83764719,70828912}
TEMPORARY_CONTROL={4031928,87910978}
EQUIPPED_CONTROL={45986603}
CONTROL=TEMPORARY_CONTROL|EQUIPPED_CONTROL
SWEEP={12580477,19613556,18144506,18144507}
POLY=24094653
RITUAL=41426869
RELINQUISHED=64631466
FUSIONS={23995348:(89631139,89631139,89631139),54752875:(31786629,31786629),94905343:(5053103,68516705)}
SUB=50259460
MESSAGES={31893528,67287533,94772232,30170981}
BOARD=94212438
FLIPS={54652250,81843628,33508719,34124316,31560081,28933734,54912977}
TRAPS={14315573,77414722,3819470,83555666,68540058,68540059,57728570,51452091,61740673,18807108,18807109,88279736,3027001,BOARD,4206964,83887306}

@dataclass(frozen=True)
class State:
    hand: tuple
    own: tuple
    opp: tuple
    grave: tuple
    other_grave: tuple
    back: tuple
    other_back: tuple
    normal: bool
    life: int
    enemy_life: int
    deck: int
    enemy_deck: int
    enemy_hand: int
    extra: tuple
    temporary: tuple=()
    unknown_draws: int=0
    risk: float=0
    battle: bool=False
    types: tuple=()
    original_attacks: tuple=()
    position_locks: tuple=()

def initial(v):
    return State(v.hand,v.own,v.opposing,v.own_grave,v.opposing_grave,v.own_backrow,v.opposing_backrow,v.normal_available,v.life,v.opposing_life,v.deck_count,v.opposing_deck_count,v.opposing_hand_count,v.extra_cards,v.stolen_slots,battle=v.battle_available,types=v.card_types,original_attacks=v.original_attacks,position_locks=v.position_locks)

def remove(seq,item):
    a=list(seq); a.remove(item); return tuple(a)

def slot(s):
    return next((i for i in range(5) if all(m.slot!=i for m in s.own)),None)

def summon(s,c,attack=True):
    i=slot(s)
    if i is None:return None
    return replace(s,own=s.own+(Monster(i,c,attack,attack),),position_locks=tuple(sorted(set(s.position_locks)|{i})))

def spend(s,c):
    return replace(s,hand=remove(s.hand,c),grave=s.grave+(c,))

def material_sets(s,recipe):
    pool=[("h",i,c) for i,c in enumerate(s.hand)]+[("f",m.slot,m.card) for m in s.own if m.card]
    for group in combinations(pool,len(recipe)):
        missing=Counter(recipe)-Counter(x[2].code for x in group)
        if sum(missing.values())<=1 and (not missing or any(x[2].code==SUB for x in group)):
            yield group

def material_spend(s,group):
    h=list(s.hand); own=s.own
    for where,i,c in sorted(group,key=lambda x:x[1],reverse=True):
        if where=="h":h.pop(i)
        else:own=tuple(m for m in own if m.slot!=i)
    return replace(s,hand=tuple(h),own=own,grave=s.grave+tuple(x[2] for x in group))

def reserve_value(c, types, profile):
    """Value retained options, not just the number of cards in hand."""
    typ=types.get(c.code,0)
    if typ&1:
        return 1.0+min(3000,max(c.attack,c.defense))/2500
    if c.code in REBORN|CONTROL|SWEEP:
        return 2.5
    if c.code in EQUIPS:
        return 2.1
    if c.code in (POLY,RITUAL):
        return 2.1
    if c.code in MESSAGES or c.code==BOARD:
        return 2.5 if profile=="kaiba_j" else 1.4
    return 1.8 if typ&6 else 1.3

def combat_value(m):
    # A card's existence matters much more than an unused numerical boost.
    return (2.8+(.3 if m.card and m.card.code in FLIPS else 0)) * (.65 if m.cannot_attack else 1.0)

def stat(m, attack):
    if m.card is None:
        return 1500 if attack else 1800
    return max(0,m.card.attack if attack else m.card.defense)

def battle_gain(attackers, defenders, life, enemy_life):
    """Conservative one-battle-phase rollout using only public monsters."""
    remaining=list(defenders)
    gain=0.0
    damage=0
    for attacker in sorted((m for m in attackers if m.face_up and m.in_attack and not m.cannot_attack),
                           key=lambda m:stat(m,True), reverse=True):
        atk=stat(attacker,True)
        if not remaining:
            if not attacker.cannot_direct_attack:
                damage+=atk
            continue
        targets=[]
        for target in remaining:
            defense=stat(target,target.in_attack)
            if atk>defense:
                hit=atk-defense if target.in_attack else 0
                # Unknown sets are estimates, not known kills.
                protected=attacker.slot in target.protected_against or (not target.capabilities_known and target.card and target.card.code==31305911)
                reward=(0 if protected else combat_value(target)*(1.0 if target.card else .45))+hit/1800
                if reward>0:targets.append((reward,hit,target,protected))
        if targets:
            reward,hit,target,protected=max(targets,key=lambda x:x[0])
            gain+=reward-hit/1800
            damage+=hit
            if not protected:remaining.remove(target)
    gain+=damage/1800
    if damage>=enemy_life:
        gain+=16
    return gain,tuple(remaining)

def opponent_reply(s, defenders):
    """Estimate the next opponent battle; allow public position changes.
    No private cards or future draws are inspected."""
    enemy=tuple(m for m in defenders if m.face_up)
    variants=[enemy,tuple(replace(m,in_attack=True) if not m.cannot_change_position else m for m in enemy)]
    for m in enemy:
        if not m.in_attack and not m.cannot_change_position:
            variants.append(tuple(replace(x,in_attack=True) if x==m else x for x in enemy))
    # A threatened monster can also retreat to defense before our next turn.
    # This is a soft horizon estimate, not a claim that every reposition is legal.
    def reply_cost(row):
        pressure, survivors=battle_gain(row,s.own,s.enemy_life,s.life)
        future, _=battle_gain(survivors,row,s.life,s.enemy_life)
        return pressure-.25*future
    variants.extend(tuple(replace(x,in_attack=False) if x==m else x for x in enemy)
                    for m in enemy if m.in_attack and not m.cannot_change_position)
    return max((reply_cost(row) for row in variants),default=0)

def evaluate(s,profile):
    types=dict(s.types)
    own=sum(combat_value(m) for m in s.own)
    opp=sum(combat_value(m) for m in s.opp)
    score=own-opp+sum(reserve_value(c,types,profile) for c in s.hand)
    score+=s.unknown_draws*1.65-s.enemy_hand*.9
    # Active equipment is a commitment, not an additional flexible resource.
    score+=sum(.95 if c in TRAPS else .25 if c in EQUIPS else .6 for c in s.back)
    score-=len(s.other_back)*.6
    score+=(s.life-s.enemy_life)/1800-s.risk
    if s.life<=0:return -1000
    if s.enemy_life<=0:return 1000
    immediate,survivors=battle_gain(s.own,s.opp,s.life,s.enemy_life) if s.battle else (0,s.opp)
    score+=immediate*.85
    score-=opponent_reply(s,survivors)*.9
    # Small positioning term retains sensible development even on empty boards.
    score+=sum(stat(m,m.in_attack)/9000 for m in s.own)
    if profile=="kaiba_deck":score+=(40-s.enemy_deck)*.25
    if profile=="kaiba_j":score+=sum(c==BOARD or c in MESSAGES for c in s.back)*2.5
    # A borrowed monster will leave our board AND return to the enemy.
    score-=sum(combat_value(m)*2.0 for m in s.own if m.slot in s.temporary)
    return score

def equip_transition(s,code,m,opposing=False):
    row=s.opp if opposing else s.own
    boost=EQUIPS[code]
    if code==22046459:
        original=dict(s.original_attacks).get(m.card.code,m.card.attack)
        boost=original*2-m.card.attack if s.life<s.enemy_life else original//2-m.card.attack if s.life>s.enemy_life else 0
    if m.card.code==93013676:boost+=500
    changed=tuple(replace(x,card=replace(x.card,attack=max(0,x.card.attack+boost))) if x==m else x for x in row)
    # Opponent can switch position or tribute the target; committed equips
    # have a modest exposure cost even when their immediate effect is useful.
    return replace(s,**{"opp" if opposing else "own":changed},
                   risk=s.risk+(.25 if opposing else .1))

def transitions(s,types):
    # Every transition is a prediction, never a native response.
    for m in s.own:
        if not m.card or m.slot in s.position_locks or m.cannot_change_position:continue
        changed=replace(m,face_up=True,in_attack=not m.in_attack)
        yield ('reposition',m.card.code),replace(s,own=tuple(changed if x==m else x for x in s.own),position_locks=tuple(sorted(set(s.position_locks)|{m.slot})))
    if s.normal:
        for c in sorted(set(s.hand),key=lambda c:c.code):
            if not types.get(c.code,0)&1 or types.get(c.code,0)&0xC0:continue
            n=0 if c.level<=4 else 1 if c.level<=6 else 2
            if len(s.own)<n:continue
            for trib in combinations(s.own,n):
                t=replace(s,hand=remove(s.hand,c),own=tuple(m for m in s.own if m not in trib),normal=False,grave=s.grave+tuple(m.card for m in trib if m.card),temporary=tuple(i for i in s.temporary if all(m.slot!=i for m in trib)))
                for atk in (True,False):
                    q=summon(t,c,atk)
                    if q:yield ("normal_summon" if atk else "set_monster",c.code),q
    for c in sorted(set(s.hand),key=lambda c:c.code):
        code=c.code
        if types.get(code,0)&4 and len(s.back)<5:
            yield ("set_spell_trap",code),replace(s,hand=remove(s.hand,c),back=s.back+(code,))
        if code in REBORN and slot(s)!=None and (code!=70828912 or s.life>800):
            for target in set(s.grave+(s.other_grave if code!=70828912 else ())):
                if not types.get(target.code,0)&1 or types.get(target.code,0)&0xC0:continue
                t=spend(s,c)
                t=replace(t,grave=remove(t.grave,target) if target in s.grave else t.grave,other_grave=remove(t.other_grave,target) if target not in s.grave else t.other_grave,life=t.life-(800 if code==70828912 else 0))
                yield ("activate",code),summon(t,target)
        elif code in CONTROL and slot(s)!=None:
            for m in s.opp:
                if not m.card:continue
                t=spend(s,c); i=slot(t)
                if code in EQUIPPED_CONTROL:
                    if len(t.back)>=5 or not m.face_up:continue
                    t=replace(t,grave=remove(t.grave,c),back=t.back+(code,),risk=t.risk+.7)
                if code==87910978:
                    if t.life<=800 or not m.face_up:continue
                    t=replace(t,life=t.life-800)
                t=replace(t,opp=remove(t.opp,m),own=t.own+(replace(m,slot=i,protected_against=()),),temporary=t.temporary+((i,) if code in TEMPORARY_CONTROL else ()))
                yield ("activate",code),t
        elif code in EQUIPS and len(s.back)<5:
            committed=replace(s,hand=remove(s.hand,c),back=s.back+(code,))
            for opposing,row in ((False,s.own),(True,s.opp)):
                for m in row:
                    if not m.face_up or not m.card:continue
                    yield ("activate",code),equip_transition(committed,code,m,opposing)
        elif code==POLY:
            for f in s.extra:
                if f.code not in FUSIONS:continue
                for group in material_sets(s,FUSIONS[f.code]):
                    t=material_spend(s,group)
                    t=replace(spend(t,c),extra=remove(t.extra,f))
                    q=summon(t,f)
                    if q:yield ("activate",code),q
        elif code==RITUAL:
            for r in s.hand:
                if r.code!=RELINQUISHED:continue
                for where,i,m in [("h",i,m) for i,m in enumerate(s.hand) if m!=r and types.get(m.code,0)&1]+[("f",m.slot,m.card) for m in s.own if m.card]:
                    t=material_spend(s,((where,i,m),))
                    t=replace(spend(t,c),hand=remove(t.hand,r))
                    q=summon(t,r)
                    if q:yield ("activate",code),q
        elif code==12580477 and s.opp:
            yield ("activate",code),replace(spend(s,c),opp=())
        elif code in SWEEP and code!=12580477 and s.other_back:
            yield ("activate",code),replace(spend(s,c),other_back=(),back=() if code==19613556 else s.back)
        elif code in (55144522,79571449,70368879):
            n=3 if code==79571449 else 2 if code==55144522 else 1
            if s.deck>=n:
                yield ("activate",code),replace(spend(s,c),deck=s.deck-n,unknown_draws=s.unknown_draws+(1 if code==79571449 else n),enemy_life=s.enemy_life+(1000 if code==70368879 else 0))
        elif code in (44763025,17375316,42829885) and s.enemy_hand:
            cost=1000 if code in (44763025,17375316) else 0
            if s.life>cost:
                yield ("activate",code),replace(spend(s,c),enemy_hand=max(0,s.enemy_hand-(2 if code==44763025 else 1)),life=s.life-cost)

def plan(view,choices,profile,width=16,depth=4,diagnostics=None):
    root=initial(view); types=dict(view.card_types)
    allowed={(c.action,c.card.code if c.card else c.source_code) for c in choices}
    base=evaluate(root,profile); best={}
    # Passing is a real baseline. Every modeled root action is evaluated
    # against retaining its resources, including actions with no useful target.
    modeled={c.code for c in root.hand if c.code in set(EQUIPS)|REBORN|CONTROL|SWEEP|{POLY,RITUAL,55144522,79571449,70368879,44763025,17375316,42829885}}
    activation_keys={key for key in allowed if key[0]=='activate' and key[1] in modeled}
    best.update({key:-5.0 for key in activation_keys})
    # Track alternatives that keep each particular resource in hand, so a
    # good follow-up summon cannot by itself justify an unnecessary spell.
    retained={key:0.0 for key in activation_keys}
    spent_best={key:float('-inf') for key in activation_keys}
    root_counts=Counter(c.code for c in root.hand)
    paths={}; spent_paths={}; retained_paths={}
    frontier=[(root,None,())]
    for level in range(depth):
        next_nodes=[]
        for state,first,history in frontier:
            for key,child in transitions(state,types):
                if child is None or (first is None and key not in allowed):continue
                origin=first or key
                score=evaluate(child,profile)-base-.12*level
                if diagnostics is not None:
                    step={"action":key[0], "code":key[1], "own_after":[{"slot":m.slot,"code":m.card.code if m.card else None,"attack":m.card.attack if m.card else None,"defense":m.card.defense if m.card else None,"in_attack":m.in_attack,"face_up":m.face_up} for m in child.own], "opposing_after":[{"slot":m.slot,"code":m.card.code if m.card else None,"attack":m.card.attack if m.card else None,"in_attack":m.in_attack,"face_up":m.face_up} for m in child.opp], "life":child.life,"opposing_life":child.enemy_life,"evaluation_gain":score}
                    history_next=history+(step,)
                    if score>best.get(origin,-1000):paths[origin]=history_next
                else:history_next=()
                best[origin]=max(best.get(origin,-1000),score)
                counts=Counter(c.code for c in child.hand)
                for activation in activation_keys:
                    if counts[activation[1]]>=root_counts[activation[1]]:
                        if diagnostics is not None and score>retained[activation]:retained_paths[activation]=history_next
                        retained[activation]=max(retained[activation],score)
                    elif origin==activation:
                        if diagnostics is not None and score>spent_best[activation]:spent_paths[activation]=history_next
                        spent_best[activation]=max(spent_best[activation],score)
                next_nodes.append((score,child,origin,history_next))
        next_nodes.sort(key=lambda x:x[0],reverse=True)
        seen=set();frontier=[]
        for _,child,origin,history in next_nodes:
            if (child,origin) in seen:continue
            seen.add((child,origin));frontier.append((child,origin,history))
            if len(frontier)>=width:break
        if not frontier:break
    for activation in activation_keys:
        best[activation]=max(-10.0,spent_best[activation]-retained[activation])
    if diagnostics is not None:
        for key,gain in best.items():
            record={"gain":gain,"sequence":spent_paths.get(key,()) if key in activation_keys else paths.get(key,())}
            if key in activation_keys:
                record.update(retain_sequence=retained_paths.get(key,()),retain_gain=retained[key],spend_gain=spent_best[key] if spent_best[key]!=float('-inf') else None)
            diagnostics[key]=record
    return best
