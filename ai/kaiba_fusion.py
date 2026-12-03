"""Kaiba Fusion: immediate worthwhile fusions, not a long-term forced combo."""
from dataclasses import replace
from ai.decks.beatdown import ScoredChoice
from ai.early_rules import VOLUNTARY, boosted, enemy_threat, battle_out
from ai.early_fusion import POLY, fusion_options
from ai.predictive import FUSIONS, SUB
from ai.floodgates import card_activation_state

THUNDER=31786629
TWIN=54752875
ULTIMATE=23995348
HORSEMAN=94905343

def thunder_remaining(v):
    return dict(v.own_deck_counts).get(THUNDER,0)

def thunder_value(v):
    # No single-copy thinning: preserve the two usable fusion materials.
    return 1250 if thunder_remaining(v)>=2 and not v.opponent_turn else -10000

def search_bonus(v,card):
    if card.code not in {x for recipe in FUSIONS.values() for x in recipe}|{SUB}:
        return 0
    before=fusion_options(v,next_turn=v.opponent_turn)
    before_rank=before[0][0] if before else 0
    future=replace(v,hand=v.hand+(card,))
    options=fusion_options(future,next_turn=v.opponent_turn)
    # Search an actual missing material, not just another copy of a card
    # already sufficient for the same fusion.
    added=len(v.hand)
    best=max((rank for rank,fusion,group,_ in options
              if any(zone=="h" and index==added for zone,index,_ in group)),default=0)
    if card.code==THUNDER and thunder_remaining(v)>=3:
        # After searching one, exactly two remain for Thunder Dragon's effect.
        fetched=replace(v,hand=v.hand+(card,card),
                        own_deck_counts=tuple((code,n-3 if code==THUNDER else n) for code,n in v.own_deck_counts))
        best=max(best,max((rank for rank,fusion,group,_ in fusion_options(fetched,next_turn=v.opponent_turn)
                          if fusion.code==TWIN and any(zone=="h" and index>=added for zone,index,_ in group)),default=0))
    if best>before_rank+1:
        return 160+best/10
    return 0

def shared_fusion_preferences(v,result):
    optional=any(i.choice.action in VOLUNTARY for i in result)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if optional and c.action in ("activate","chain") and code==THUNDER and c.origin_zone in (0,2):
            val=thunder_value(v) if not card_activation_state(c,v) else -10000
            result[i]=ScoredChoice(c,{"thunder_dragon_two_copies_only":val})

def score_choices(v,choices,plan_intents=None):
    from ai.kaiba_blueeyes import score_choices as inherited
    result=inherited(v,choices,plan_intents)
    options=fusion_options(v)
    # Inherited Poly scoring and exact-material plan handle the actual
    # fusion. Do not spend a material on a Normal Summon if that would
    # prevent the already available worthwhile fusion. Keep defense open
    # whenever no real line exists.
    if options:
        rank,fusion,group,_=options[0]
        used={c.code for zone,_,c in group if zone=="h"}
        for i,item in enumerate(result):
            c=item.choice
            if c.action in ("normal_summon","set_monster") and c.card and c.card.code in used and rank>item.score and any(
                    ch.action=="activate" and ch.card and ch.card.code==POLY for ch in choices):
                result[i]=ScoredChoice(c,{"preserve_current_fusion_material":min(item.score,rank-1)})
    shared_fusion_preferences(v,result)
    return result
