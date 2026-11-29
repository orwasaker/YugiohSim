"""Bounded, player-visible early-era forward model. Native engine remains authoritative."""
from dataclasses import dataclass, replace
from itertools import combinations
from collections import Counter
from ai.observation import Card, Monster
from ai.early_effects import hand_value

EQUIPS={40619825:1000,65169794:500,98495314:500,64047146:700,99597615:700,83225447:700,22046459:0}
REBORN={83764718,83764719,70828912}
CONTROL={4031928,45986603}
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

def initial(v):
    return State(v.hand,v.own,v.opposing,v.own_grave,v.opposing_grave,v.own_backrow,v.opposing_backrow,v.normal_available,v.life,v.opposing_life,v.deck_count,v.opposing_deck_count,v.opposing_hand_count,v.extra_cards,v.stolen_slots)

def remove(seq,item):
    a=list(seq); a.remove(item); return tuple(a)

def slot(s):
    return next((i for i in range(5) if all(m.slot!=i for m in s.own)),None)

def summon(s,c,attack=True):
    i=slot(s)
    if i is None:return None
    return replace(s,own=s.own+(Monster(i,c,attack,attack),))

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

def evaluate(s,profile):
    def value(m):
        if m.card is None:return 2.1
        return 2+ (m.card.attack if m.in_attack else m.card.defense)*.0011 + (.8 if not m.face_up and m.card.code in FLIPS else 0)
    own=sum(value(m) for m in s.own)
    opp=sum(value(m) for m in s.opp)
    power=sum(m.card.attack for m in s.own if m.card and m.in_attack)
    danger=sum(m.card.attack for m in s.opp if m.card and m.in_attack)
    score=own-opp+len(s.hand)*1.25+s.unknown_draws*1.25-s.enemy_hand*.9+len(s.back)*.7-len(s.other_back)*.6+(s.life-s.enemy_life)/1800-s.risk
    score+=power/3500 if not s.opp else 0
    if not s.own:score-=danger/2000
    if s.life<=0:return -1000
    if s.enemy_life<=0:return 1000
    if not s.opp and power>=s.enemy_life:score+=12
    if profile=="kaiba_deck":score+=(40-s.enemy_deck)*.25
    if profile=="kaiba_j":score+=sum(c==BOARD or c in MESSAGES for c in s.back)*2.5
    score-=sum(value(m)*.65 for m in s.own if m.slot in s.temporary)
    return score

def transitions(s,types):
    # Every transition is a prediction, never a native response.
    if s.normal:
        for c in set(s.hand):
            if not types.get(c.code,0)&1 or types.get(c.code,0)&0xC0:continue
            n=0 if c.level<=4 else 1 if c.level<=6 else 2
            if len(s.own)<n:continue
            for trib in combinations(s.own,n):
                t=replace(s,hand=remove(s.hand,c),own=tuple(m for m in s.own if m not in trib),normal=False,grave=s.grave+tuple(m.card for m in trib if m.card))
                for atk in (True,False):
                    q=summon(t,c,atk)
                    if q:yield ("normal_summon" if atk else "set_monster",c.code),q
    for c in set(s.hand):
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
                t=replace(t,opp=remove(t.opp,m),own=t.own+(Monster(i,m.card,True,True),),temporary=t.temporary+((i,) if code==4031928 else ()))
                yield ("activate",code),t
        elif code in EQUIPS and len(s.back)<5:
            for m in s.own:
                if not m.face_up or not m.card:continue
                boost=EQUIPS[code] if code!=22046459 else (m.card.attack if s.life<s.enemy_life else -m.card.attack//2 if s.life>s.enemy_life else 0)
                boost+=500 if m.card.code==93013676 else 0
                t=replace(s,hand=remove(s.hand,c),back=s.back+(code,),own=tuple(replace(x,card=replace(x.card,attack=max(0,x.card.attack+boost))) if x==m else x for x in s.own))
                yield ("activate",code),t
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
                for group in material_sets(s,()): # handled below with individual level >=1
                    pass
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

def plan(view,choices,profile,width=10,depth=3):
    root=initial(view); types=dict(view.card_types)
    allowed={(c.action,c.card.code if c.card else c.source_code) for c in choices}
    base=evaluate(root,profile); best={}
    frontier=[(root,None)]
    for level in range(depth):
        next_nodes=[]
        for state,first in frontier:
            for key,child in transitions(state,types):
                if child is None or (first is None and key not in allowed):continue
                origin=first or key
                score=evaluate(child,profile)-base-.12*level
                best[origin]=max(best.get(origin,-1000),score)
                next_nodes.append((score,child,origin))
        next_nodes.sort(key=lambda x:x[0],reverse=True)
        seen=set();frontier=[]
        for _,child,origin in next_nodes:
            if (child,origin) in seen:continue
            seen.add((child,origin));frontier.append((child,origin))
            if len(frontier)>=width:break
        if not frontier:break
    return best
