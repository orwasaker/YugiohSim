"""Bounded, player-visible early-era forward model. Native engine remains authoritative."""
from dataclasses import dataclass, replace
from itertools import combinations
from collections import Counter
from functools import lru_cache
from ai.observation import Card, Monster
from ai.mass_removal import MASS_TRAPS

EQUIPS={40619825:1000,65169794:500,98495314:500,64047146:700,99597615:700,83225447:700,22046459:0}
REBORN={83764718,83764719,70828912}
TEMPORARY_CONTROL={4031928,87910978}
EQUIPPED_CONTROL={45986603}
CONTROL=TEMPORARY_CONTROL|EQUIPPED_CONTROL
SWEEP={12580477,19613556,18144506,18144507}
CHANGE_OF_HEART=4031928
SOUL_EXCHANGE=68005187
HEAVY_STORM=19613556
MESMERIC_CONTROL=48642904
PROBE_THRESHOLD=1000
POLY=24094653
RITUAL=41426869
RELINQUISHED=64631466
FUSIONS={23995348:(89631139,89631139,89631139),54752875:(31786629,31786629),94905343:(5053103,68516705)}
SUB=50259460
MESSAGES={31893528,67287533,94772232,30170981}
BOARD=94212438
FLIPS={54652250,81843628,33508719,34124316,31560081,28933734,54912977}
TRAPS={14315573,77414722,3819470,83555666,68540058,68540059,57728570,51452091,61740673,18807108,18807109,88279736,3027001,BOARD,4206964,83887306}|MASS_TRAPS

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
        return 1500 if attack else PROBE_THRESHOLD
    return max(0,m.card.attack if attack else m.card.defense)

@dataclass(frozen=True)
class BattleResult:
    own: tuple
    opp: tuple
    life: int
    enemy_life: int
    gain: float = 0.0
    moves: tuple = ()


def battle_reward(result, life, enemy_life):
    if result.life <= 0:
        return -100.0
    if result.enemy_life <= 0:
        return 100.0
    return result.gain + (enemy_life-result.enemy_life)/1800 - (life-result.life)/max(600,min(1800,life/2))


def unknown_set(target):
    return target is not None and not target.face_up and target.card is None


def harmful_borrowed_flip(card, opposing, hand_count, enemy_hand):
    if card is None:
        return True
    # Field resets are poor ways to exploit temporary control for an attack.
    if card.code in {34124316,79106360,78706415}:
        return True
    if card.code==33508719 and hand_count>=enemy_hand:
        return True
    # Do not flip mandatory removal when only our own monsters are available.
    return card.code in {54652250,7089711} and not opposing


def attack_step(own, opp, life, enemy_life, attacker, target):
    """Public-info, ordinary single attack. Never a native response."""
    atk = stat(attacker, True)
    lost = removed = False
    gain = 0.0
    if target is None:
        enemy_life -= atk
    else:
        delta = atk - stat(target, target.in_attack)
        if target.in_attack:
            enemy_life -= max(0, delta)
            life -= max(0, -delta)
            removed = delta >= 0 and atk > 0
            lost = delta <= 0 and stat(target, True) > 0
        else:
            life -= max(0, -delta)
            removed = delta > 0
        if attacker.slot in target.protected_against or (
                not target.capabilities_known and target.card and target.card.code == 31305911):
            removed = False
        if target.slot in attacker.protected_against:
            lost = False
        if removed:
            opp = remove(opp, target)
            gain += combat_value(target) * (1 if target.card else .45)
        if lost:
            own = remove(own, attacker)
            gain -= combat_value(attacker)
    return BattleResult(own, opp, life, enemy_life, gain,
                        ((attacker.slot, target.slot if target is not None else None),))


def possible_targets(attacker, defenders):
    if not defenders:
        return () if attacker.cannot_direct_attack else (None,)
    # Restrictions are conditional; do not model a prohibited target when
    # an unrestricted target exists. Native selection remains authoritative.
    return tuple(m for m in defenders if not m.battle_target_restricted) or defenders


@lru_cache(maxsize=16384)
def battle_rollout(own, opp, life, enemy_life, ready):
    """Search attack order, target order and stopping, with each slot used once.

    Five monster zones bound the depth. Memoization merges equivalent attack
    orders. Unknown sets use estimated stats, never their hidden card identity.
    """
    best = BattleResult(own, opp, life, enemy_life)
    if life <= 0 or enemy_life <= 0 or not ready:
        return best
    best_score = battle_reward(best, life, enemy_life)
    for attacker in own:
        if attacker.slot not in ready or not attacker.face_up or not attacker.in_attack or attacker.cannot_attack:
            continue
        for target in possible_targets(attacker, opp):
            if unknown_set(target) and stat(attacker,True)<=PROBE_THRESHOLD:
                continue
            step = attack_step(own, opp, life, enemy_life, attacker, target)
            if step.life <= 0:
                continue
            if step.own == own and step.opp == opp and step.life == life and step.enemy_life == enemy_life:
                continue
            rest = battle_rollout(step.own, step.opp, step.life, step.enemy_life,
                                  tuple(i for i in ready if i != attacker.slot))
            result = replace(rest, gain=step.gain+rest.gain, moves=step.moves+rest.moves)
            score = battle_reward(result, life, enemy_life)
            if score > best_score + 1e-8:
                best, best_score = result, score
    return best


def ready_slots(own):
    return tuple(m.slot for m in own if m.face_up and m.in_attack and not m.cannot_attack)


def battle_gain(attackers, defenders, life, enemy_life):
    result = battle_rollout(attackers, defenders, life, enemy_life, ready_slots(attackers))
    return battle_reward(result, life, enemy_life), result.opp


def opponent_reply(s, defenders):
    """Worst public-board counterattack, after actual projected casualties."""
    enemy = tuple(m for m in defenders if m.face_up)
    variants = [enemy, tuple(replace(m, in_attack=True) if not m.cannot_change_position else m for m in enemy)]
    variants.extend(tuple(replace(x,in_attack=True) if x==m else x for x in enemy)
                    for m in enemy if not m.in_attack and not m.cannot_change_position)
    variants.extend(tuple(replace(x,in_attack=False) if x==m else x for x in enemy)
                    for m in enemy if m.in_attack and not m.cannot_change_position)
    def reply_cost(row):
        result = battle_rollout(row,s.own,s.enemy_life,s.life,ready_slots(row))
        pressure = battle_reward(result,s.enemy_life,s.life)
        if result.enemy_life <= 0:
            return 100.0
        # Damage at low LP matters disproportionately, even if not yet lethal.
        pressure += (s.life-result.enemy_life)/max(600,s.life)*5
        future,_ = battle_gain(result.opp,result.own,result.enemy_life,result.life)
        return pressure-.25*future
    return max(0.0,max((reply_cost(row) for row in variants),default=0))


def after_battle(s, result):
    return replace(s,own=result.own,opp=result.opp,life=result.life,enemy_life=result.enemy_life)


def outcome_value(s, result):
    if result.enemy_life <= 0:
        return 100.0
    if result.life <= 0:
        return -100.0
    return .85*battle_reward(result,s.life,s.enemy_life)-.9*opponent_reply(after_battle(s,result),result.opp)


def battle_choice_values(view, choices):
    """Execute the same rollout at real attack/target prompts, using legal
    remaining attackers (the engine's attack flags alone do not track usage)."""
    s = initial(view)
    ready = view.battle_ready_slots
    if ready is None:
        ready = ready_slots(s.own)
    if any(c.action == "attack" for c in choices):
        ready = tuple(c.slot for c in choices if c.action == "attack" and c.slot is not None)
    passing = outcome_value(s,BattleResult(s.own,s.opp,s.life,s.enemy_life))
    values = {}
    for c in choices:
        if c.action == "battle_phase":
            result = battle_rollout(s.own,s.opp,s.life,s.enemy_life,ready_slots(s.own))
            value=(outcome_value(s,result)-passing)*20 if result.moves else -.5
            if any(stat(m,True)>PROBE_THRESHOLD and
                   any(unknown_set(target) for target in possible_targets(m,s.opp))
                   for m in s.own if m.slot in ready_slots(s.own)):
                value=max(1.0,value)
            values[c.index]=value
            continue
        if c.action not in ("attack","attack_target"):
            continue
        attacker = view.attacking if c.action=="attack_target" else next((m for m in s.own if m.slot==c.slot),None)
        if attacker is None or attacker.card is None or attacker.cannot_attack:
            continue
        # A target prompt may carry an older copy of the attacking monster.
        attacker = next((m for m in s.own if m.slot==attacker.slot),attacker)
        if attacker not in s.own:
            continue
        if c.action=="attack_target":
            targets = tuple(m for m in s.opp if m.slot==c.slot)
        else:
            targets = possible_targets(attacker,s.opp)
            if c.direct and None not in targets and not attacker.cannot_direct_attack:
                targets += (None,)
        scores=[]
        for target in targets:
            if unknown_set(target) and stat(attacker,True)<=PROBE_THRESHOLD:
                scores.append(-1000.0)
                continue
            step=attack_step(s.own,s.opp,s.life,s.enemy_life,attacker,target)
            rest=battle_rollout(step.own,step.opp,step.life,step.enemy_life,
                                tuple(i for i in ready if i!=attacker.slot))
            result=replace(rest,gain=step.gain+rest.gain,moves=step.moves+rest.moves)
            value=(outcome_value(s,result)-passing)*20
            if unknown_set(target):
                value=max(1.0,value)
            scores.append(value)
        if scores:
            values[c.index]=max(scores)
    return values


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
    # The cheapest excess cards will be discarded at the end of the turn.
    excess=max(0,len(s.hand)+s.unknown_draws-6)
    score-=sum(sorted([reserve_value(c,types,profile) for c in s.hand]+[1.65]*s.unknown_draws)[:excess])
    passing=BattleResult(s.own,s.opp,s.life,s.enemy_life)
    combat=battle_rollout(s.own,s.opp,s.life,s.enemy_life,ready_slots(s.own)) if s.battle else passing
    score+=max(outcome_value(s,passing),outcome_value(s,combat))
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
        if not m.face_up and m.slot in s.temporary and harmful_borrowed_flip(m.card,s.opp,len(s.hand),s.enemy_hand):
            continue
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
        if code==SOUL_EXCHANGE and s.normal and s.opp:
            # Evaluate the complete tribute setup; battle is forfeited.
            excluded=0x40|0x80|0x2000|0x800000|0x4000000|0x2000000
            for target in s.opp:
                for boss in set(s.hand):
                    if boss.level<=4 or not types.get(boss.code,0)&1 or types.get(boss.code,0)&excluded:
                        continue
                    needed=1 if boss.level>=7 else 0
                    for trib in combinations(s.own,needed):
                        t=spend(s,c)
                        t=replace(t,hand=remove(t.hand,boss),normal=False,battle=False,
                                  own=tuple(m for m in t.own if m not in trib),
                                  opp=remove(t.opp,target),
                                  grave=t.grave+tuple(m.card for m in trib if m.card),
                                  other_grave=t.other_grave+((target.card,) if target.card else ()),
                                  temporary=tuple(i for i in t.temporary if all(m.slot!=i for m in trib)))
                        for attack in (True,False):
                            child=summon(t,boss,attack)
                            if child:yield ("activate",code),child
        elif code in REBORN and slot(s)!=None and (code!=70828912 or s.life>800):
            for target in set(s.grave+(s.other_grave if code!=70828912 else ())):
                if not types.get(target.code,0)&1 or types.get(target.code,0)&0xC0:continue
                t=spend(s,c)
                t=replace(t,grave=remove(t.grave,target) if target in s.grave else t.grave,other_grave=remove(t.other_grave,target) if target not in s.grave else t.other_grave,life=t.life-(800 if code==70828912 else 0))
                yield ("activate",code),summon(t,target)
        elif code in CONTROL and slot(s)!=None:
            for m in s.opp:
                if not m.card and code!=CHANGE_OF_HEART:continue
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
    modeled={c.code for c in root.hand if c.code in set(EQUIPS)|REBORN|CONTROL|SWEEP|{POLY,RITUAL,SOUL_EXCHANGE,55144522,79571449,70368879,44763025,17375316,42829885}}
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
                    if child.battle:
                        battle=battle_rollout(child.own,child.opp,child.life,child.enemy_life,ready_slots(child.own))
                        step["battle_preview"]={"attacks":battle.moves,"life":battle.life,"opposing_life":battle.enemy_life,
                            "estimated_unknown_targets":any(unknown_set(m) and any(target==m.slot for _,target in battle.moves) for m in child.opp)}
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
