"""Exodia pilot for decks containing all five pieces, including Simon."""
from dataclasses import replace
from ai.exodia import EXODIA

HEAD=33396948
BACKUP=36280194
TOMATO=83011277
SEARCHERS={26202165,78010363}
PENGUIN=93920745
JAR=83968380
DRAW={55144522,70368879,JAR}
REVIVE={83764718,83764719,70828912,97077563}

def viable(deck_counts,hand,grave,field,backrow,lost):
    hand=set(hand)
    grave=set(grave)
    field=set(field)
    lost=set(lost)-hand
    backup=BACKUP in hand or BACKUP in backrow or deck_counts.get(BACKUP,0)>0
    penguin=PENGUIN in hand or PENGUIN in field or deck_counts.get(PENGUIN,0)>0
    for code in EXODIA-hand:
        if code in lost:
            return False
        if deck_counts.get(code,0)>0:
            continue
        if code in grave and code!=HEAD and backup:
            continue
        if code in field and penguin:
            continue
        return False
    return True

def tomato_targets(v):
    races=dict(v.races)
    attrs=dict(v.card_attributes)
    # DARK, <=1500 ATK, ordinary summonable monster; use native candidates
    # for the actual selection. Head and searchers have known eligibility.
    known={HEAD,TOMATO,*SEARCHERS}
    from ai.early_rules import normal_monster
    return {code for code,n in v.own_deck_counts if n>0 and
            (code in known or (code in attrs and attrs[code]&0x20 and
             any(c.code==code and c.attack<=1500 and normal_monster(c,v)
                 for c in (*v.hand,*v.own_grave))))}

def deck_rank(card,v,source,base):
    if not card:
        return base
    if source==TOMATO:
        if card.code==HEAD:
            return -10000000
        if v.exodia_possible and card.code in SEARCHERS:
            return 20000+card.attack/100
        if v.exodia_possible and card.code==TOMATO:
            return 19000
    if v.exodia_possible and source in SEARCHERS and card.code in EXODIA:
        return 100000+int(card.code not in {h.code for h in v.hand})*1000
    return base

def apply(v,result):
    from ai.early_rules import projected_incoming
    def score(i,value,reason):
        item=result[i]
        result[i]=replace(item,contributions={**item.contributions,
            reason:value-item.score})
    live=v.exodia_possible
    alternatives=any(x.choice.action in ("normal_summon","set_monster","summon_defense")
        and x.choice.card and x.choice.card.code not in EXODIA and x.score>-1000 for x in result)
    emergency=live and not alternatives and projected_incoming(v)>=v.life
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        source=c.source_code or code
        if source==TOMATO and c.action in ("activate","chain","yes") and tomato_targets(v)=={HEAD}:
            score(i,-10000000,"simon_no_head_recruitment")
        if source==TOMATO and c.action=="no" and tomato_targets(v)=={HEAD}:
            score(i,10000000,"simon_decline_head_recruitment")
        if v.effect_code==TOMATO and c.target_zone==1 and not c.opposing_target and c.card:
            score(i,deck_rank(c.card,v,TOMATO,item.score),"simon_recruiter_target")
        if not live:
            continue
        if v.effect_code in SEARCHERS and c.target_zone==1 and not c.opposing_target and c.card:
            score(i,deck_rank(c.card,v,v.effect_code,item.score),"simon_search_piece")
        if v.effect_code==BACKUP and c.target_zone==16 and not c.opposing_target and code in EXODIA-{HEAD}:
            score(i,max(item.score,100000),"simon_recover_piece")
        if code in EXODIA and c.action in ("normal_summon","set_monster","summon_attack","summon_defense"):
            if not emergency or c.action in ("normal_summon","summon_attack"):
                score(i,-10000000,"simon_preserve_piece")
            elif c.action in ("set_monster","summon_defense"):
                score(i,max(item.score,100),"simon_emergency_blocker")
        elif code in EXODIA and c.action in ("discard","tribute","select_toggle") and c.target_zone==2:
            score(i,-10000000,"simon_preserve_piece")
        elif c.action in ("activate","chain") and code in DRAW and item.score>-1000 and v.deck_count>1:
            score(i,max(item.score,500),"simon_draw_acceleration")
        elif c.action in ("activate","chain") and code==BACKUP:
            limbs={h.code for h in v.own_grave}&(EXODIA-{HEAD})
            if limbs and item.score>-1000000:
                score(i,max(item.score,1200),"simon_recover_limbs")
            elif not limbs:
                score(i,min(item.score,-10000),"simon_save_backup")
        elif v.effect_code==PENGUIN and code in EXODIA and c.target_zone==4 and not c.opposing_target:
            score(i,max(item.score,100000),"simon_return_field_piece")
        elif v.effect_code in REVIVE and code in SEARCHERS and c.target_zone==16 and not c.opposing_target and item.score>0:
            score(i,item.score+50,"simon_recycle_searcher")
    return result
