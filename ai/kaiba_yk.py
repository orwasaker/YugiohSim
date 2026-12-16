"""Shared tactics for the imported YK decks and other classic decks.

Native legal choices are authoritative. Hane-Hane's bounce valuation is
unchanged; the emergency set is only a fallback after ordinary development.
"""
from dataclasses import replace
from ai.decks.beatdown import ScoredChoice
from ai.observation import Monster
from ai.floodgates import card_activation_state, from_view
from ai.early_rules import (CARD_DESTRUCTION, HANE_HANE, KURIBOH, EXODIA,
    VOLUNTARY, boosted, projected_incoming, bounce_priority, flip_removable, is_flip)
from ai.early_defense import card_destruction_value

WHITE_HOLE=43487744
CALL_OF_GRAVE=16970158
SPECIAL_COUNTERS=frozenset((WHITE_HOLE,CALL_OF_GRAVE))

def _code(c):
    return c.card.code if c.card else c.source_code

def shared_yk_preferences(v,result):
    """Register specialized counters and reuse the weak-hand refresh policy."""
    optional=any(x.choice.action in VOLUNTARY for x in result)
    if not optional:return
    r=from_view(v)
    # Reserve room for other useful cards rather than fill the last zone
    # with a narrow counter when the entire backrow is already occupied.
    occupied=sum(not enemy and 0<=slot<5 for enemy,slot,_,_ in v.backrow_slots) if v.backrow_slots else len(v.own_backrow)
    for i,item in enumerate(tuple(result)):
        c=item.choice
        code=_code(c)
        if item.score<=-100000000:continue
        if c.action=="set_spell_trap" and code in SPECIAL_COUNTERS:
            if not r.trap_negated and not r.trap_prohibited and occupied<5 and code not in v.own_backrow:
                result[i]=ScoredChoice(c,{"prepare_specialized_counter":max(85,item.score)})
        elif c.action=="activate" and code==CARD_DESTRUCTION and not v.opponent_turn:
            value=-10000 if card_activation_state(c,v) else card_destruction_value(v,c)
            # Do not let a stale plan override the decision to preserve a
            # useful hand; develop available cards and reconsider afterward.
            result[i]=ScoredChoice(c,{"refresh_weak_hand":value})
    # Protect useful traps from our own hand reset. Choose only actual
    # legal sets and leave ordinary deployment / stronger tactics ahead.
    # A guaranteed deck-out wins immediately, so no extra set is required.
    refresh=[x for x in result if x.choice.action=="activate"
             and _code(x.choice)==CARD_DESTRUCTION and 0<x.score<1250]
    if refresh and not v.opponent_turn and not r.trap_negated and not r.trap_prohibited and occupied<5:
        types=dict(v.card_types)
        defensive_traps={14315573,18807108,18807109,44095762,4206964,12607053,
                         511000824,511000825,83555666,36361633,60082869,68540058,68540059}
        priority=max(x.score for x in refresh)+1
        for i,item in enumerate(tuple(result)):
            c=item.choice
            code=_code(c)
            if (c.action=="set_spell_trap" and c.card and types.get(code,0)&4
                    and item.score>-10000000 and
                    (item.score>0 or code in defensive_traps)
                    and (code not in v.own_backrow or item.score>0)):
                result[i]=ScoredChoice(c,{"set_useful_trap_before_card_destruction":max(item.score,priority)})
    # An offered counter window is sufficient: no speculative assessment
    # of whether the native target/chain was Dark Hole or Monster Reborn.
    # Prefer the narrow free answer to a discard or LP-cost counter.
    indices=[i for i,item in enumerate(result)
             if item.choice.action in ("activate","chain") and _code(item.choice) in SPECIAL_COUNTERS
             and item.score>-100000000 and not card_activation_state(item.choice,v)]
    if indices:
        high=max(0,max(item.score for item in result))+1000
        for i in indices:
            result[i]=ScoredChoice(result[i].choice,{"always_use_specialized_counter":high})


def empty_field_defense(v,result):
    """Never voluntarily leave an undefended empty field when a usable
    low-level set is the remaining sensible action. Do not treat Hane-Hane
    as Man-Eater Bug or displace a useful normal summon/attack/combination.
    """
    if (v.opponent_turn or v.battle_active or v.own or not v.normal_available
            or not result or v.extra_tribute_slots):
        return
    best=max(result,key=lambda x:x.score)
    if best.choice.action!="end_phase":
        return
    if not v.opposing and not v.opposing_hand_count and not any(
            x.choice.action=="set_monster" and _code(x.choice)==HANE_HANE for x in result):
        return
    before=projected_incoming(v)
    candidates=[]
    for i,item in enumerate(result):
        c=item.choice
        if (c.action!="set_monster" or not c.card or c.card.level>4
                or item.score<=-100000000
                or (v.exodia_possible and c.card.code in EXODIA)
                or c.card.code==KURIBOH):
            continue
        card=boosted(c.card,v)
        body=Monster(0,card,False,False)
        future=replace(v,own=(body,),normal_available=False)
        after=projected_incoming(future)
        # Preserve ordinary tactical rankings except when a set actually
        # prevents visible lethal or absorbs more projected damage.
        # Hane-Hane retains a preference for resource-intensive bounce
        # targets rather than receiving generic destruction value.
        bounce=0
        if card.code==HANE_HANE and not from_view(v).monster_negated:
            bounce=max((bounce_priority(t,v) for t in v.opposing
                        if t.face_up and flip_removable(HANE_HANE,t,v)),default=0)
        candidates.append((after<v.life,before-after,item.score,bounce,card.defense,i))
    if not candidates:return
    _,_,_,_,_,i=max(candidates)
    item=result[i]
    result[i]=ScoredChoice(item.choice,{"empty_field_last_resort_set":max(45,best.score+1)})


def prefer_opening_defensive_sets(v,result):
    """Turn one: low-level DEF > ATK monsters must not be Normal Summoned.
    Prefer a legal face-down DEF special summon position, then face-up DEF.
    Never invent a position or a set the native core does not offer.
    """
    if v.turn!=1 or v.opponent_turn:
        return
    def defensive(c):
        return c is not None and 1<=c.level<=4 and c.defense>c.attack
    sets={_code(x.choice):i for i,x in enumerate(result)
          if x.choice.action=="set_monster" and defensive(x.choice.card)}
    for i,item in enumerate(tuple(result)):
        c=item.choice
        if c.action!="normal_summon" or not defensive(c.card):
            continue
        if c.card.code==76812113 and len(v.own)<=3:
            from ai.floodgates import from_view
            restrictions=from_view(v)
            egotist=any(h.code==90219263 for h in (*v.hand,*v.ready_set_spells))
            sisters=any(h.code==12206212 for h in v.hand) or dict(v.own_deck_counts).get(12206212,0)>0
            if egotist and sisters and not (restrictions.spell_negated or restrictions.spell_prohibited or restrictions.spell_delayed):
                continue
        j=sets.get(_code(c))
        if j is not None and result[j].score>-10000000 and item.score>result[j].score:
            result[j]=ScoredChoice(result[j].choice,{"opening_defensive_set":item.score})
        result[i]=ScoredChoice(c,{"never_opening_defensive_normal_summon":min(item.score,-10000000)})
    positions={"summon_attack","summon_defense","summon_set_attack","summon_set_defense"}
    for i,item in enumerate(tuple(result)):
        c=item.choice
        if not defensive(c.card) or c.action not in ("summon_defense","summon_set_defense"):
            continue
        alternatives=[x for x in result if x.choice.action in positions and _code(x.choice)==_code(c)]
        preferred="summon_set_defense" if any(x.choice.action=="summon_set_defense" for x in alternatives) else "summon_defense"
        if c.action==preferred:
            result[i]=ScoredChoice(c,{"opening_defensive_position":max(x.score for x in alternatives)+1})


def prefer_facedown_flips(v,result):
    """Fixed placement rule, independent of speculative lethal or plan bonuses.

    Do not force a summon when another action is better. If a legal Normal
    Set exists, never Normal Summon that FLIP monster face-up instead.
    At a mandatory position prompt, prefer face-down DEF if offered; leave
    ordinary face-up ATK/DEF scoring intact when it is not legal.
    Ancient Lamp is not a FLIP monster and retains its separate policy.
    """
    sets={_code(x.choice):x.score for x in result if x.choice.action=="set_monster"
          and is_flip(x.choice.card,v) and x.score>-100000000}
    for i,item in enumerate(tuple(result)):
        c=item.choice
        if c.action=="normal_summon" and _code(c) in sets:
            result[i]=ScoredChoice(c,{"preserve_facedown_flip":min(item.score,sets[_code(c)]-1,-10000)})
    positions={"summon_attack","summon_defense","summon_set_attack","summon_set_defense"}
    for i,item in enumerate(tuple(result)):
        c=item.choice
        if c.action!="summon_set_defense" or not is_flip(c.card,v):
            continue
        alternatives=[x.score for x in result if x.choice.action in positions and _code(x.choice)==_code(c)]
        result[i]=ScoredChoice(c,{"fixed_facedown_flip_position":max(alternatives)+1})
