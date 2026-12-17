"""Exodia pilot for decks containing all five pieces, including Simon."""
from dataclasses import replace
from ai.exodia import EXODIA

HEAD=33396948
BACKUP=36280194
TOMATO=83011277
TOMATO_IDS={83011277,83011278}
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
    revival=any(code in hand or code in backrow or deck_counts.get(code,0)>0 for code in REVIVE)
    for code in EXODIA-hand:
        # A transferred or banished copy is not proof that all copies
        # are lost. Check actual remaining accessible copies first.
        if deck_counts.get(code,0)>0:
            continue
        if code in grave and code!=HEAD and backup:
            continue
        if code in field and penguin:
            continue
        if code in grave and revival and penguin:
            continue
        return False
    return True

def tomato_targets(v):
    races=dict(v.races)
    attrs=dict(v.card_attributes)
    # DARK, <=1500 ATK, ordinary summonable monster; use native candidates
    # for the actual selection. Head and searchers have known eligibility.
    known={*EXODIA,*TOMATO_IDS,*SEARCHERS}
    from ai.early_rules import normal_monster
    return {code for code,n in v.own_deck_counts if n>0 and
            (code in known or (code in attrs and attrs[code]&0x20 and
             any(c.code==code and c.attack<=1500 and normal_monster(c,v)
                 for c in (*v.hand,*v.own_grave))))}

def deck_rank(card,v,source,base):
    if not card:
        return base
    if source in TOMATO_IDS:
        if card.code==HEAD or (v.exodia_possible and card.code in EXODIA):
            return -10000000
        if v.exodia_possible and card.code in SEARCHERS:
            return 20000+card.attack/100
        if v.exodia_possible and card.code in TOMATO_IDS:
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
    # Extra limbs are expendable blockers, but never spend the last copy
    # merely to reinforce a nonlethal position.
    from collections import Counter
    counts=Counter(h.code for h in v.hand)
    threat=max((m.card.attack for m in v.opposing if m.face_up and m.in_attack
                and m.card and not m.cannot_attack and not m.disabled),default=0)
    wall=any(m.card and (m.battle_protection or
             (m.card.attack if m.in_attack else m.card.defense)>=threat)
             for m in v.own)
    duplicate_defense=live and not alternatives and not v.opponent_turn and not v.own and threat>0 and not wall
    limb_available=any(x.choice.action in ('set_monster','summon_defense')
        and x.choice.card and x.choice.card.code in EXODIA-{HEAD} for x in result)
    backup_available=BACKUP in v.own_backrow or any(h.code==BACKUP for h in v.hand) or dict(v.own_deck_counts).get(BACKUP,0)>0
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        source=c.source_code or code
        if c.action in ('yes','no') and v.effect_code in TOMATO_IDS:
            source=v.effect_code
        if source in TOMATO_IDS and c.action in ("activate","chain","yes") and (tomato_targets(v)=={HEAD} or (live and bool(tomato_targets(v)) and tomato_targets(v)<=EXODIA)):
            score(i,-10000000,"simon_no_head_recruitment")
        if source in TOMATO_IDS and c.action=="no" and (tomato_targets(v)=={HEAD} or (live and bool(tomato_targets(v)) and tomato_targets(v)<=EXODIA)):
            score(i,10000000,"simon_decline_head_recruitment")
        if v.effect_code in TOMATO_IDS and c.target_zone==1 and not c.opposing_target and c.card:
            score(i,deck_rank(c.card,v,TOMATO,item.score),"simon_recruiter_target")
        if not live:
            continue
        if v.effect_code in SEARCHERS and c.target_zone==1 and not c.opposing_target and c.card:
            score(i,deck_rank(c.card,v,v.effect_code,item.score),"simon_search_piece")
        if v.effect_code==BACKUP and c.target_zone==16 and not c.opposing_target and code in EXODIA-{HEAD}:
            score(i,max(item.score,100000),"simon_recover_piece")
        if code in EXODIA and c.action in ("normal_summon","set_monster","summon_attack","summon_defense"):
            if duplicate_defense and code!=HEAD and counts[code]>1 and c.action in ("set_monster","summon_defense"):
                passing=max((x.score for x in result if x.choice.action=="end_phase"),default=0)
                score(i,max(100,passing+1)+c.card.defense/100,"simon_duplicate_limb_blocker")
            elif not emergency or c.action in ("normal_summon","summon_attack"):
                score(i,-10000000,"simon_preserve_piece")
            elif c.action in ("set_monster","summon_defense"):
                if code==HEAD and limb_available:
                    score(i,-10000000,"simon_preserve_head_before_limb")
                else:
                    score(i,max(item.score,100)+(1000 if code!=HEAD and backup_available else 0),"simon_emergency_blocker")
        elif code in EXODIA and c.action in ("discard","tribute","select_toggle") and c.target_zone==2 and not c.opposing_target:
            if counts[code]>1 and c.action in ("discard","select_toggle"):
                score(i,-1000+min(counts[code],10),"simon_discard_duplicate")
            else:
                score(i,-10000000,"simon_preserve_piece")
        elif c.action=="set_spell_trap" and code in (JAR,BACKUP):
            from ai.floodgates import from_view
            limits=from_view(v)
            if not (limits.trap_negated or limits.trap_prohibited) and item.score>-100000000:
                limbs={h.code for h in v.own_grave}&(EXODIA-{HEAD})
                rank=90 if code==JAR and v.deck_count>1 else 85 if code==BACKUP and limbs else 50 if code==BACKUP else -10000
                score(i,rank,"simon_prepare_draw_or_recovery")
        elif c.action in ("activate","chain") and code==JAR:
            from ai.floodgates import card_activation_state
            if not card_activation_state(c,v) and item.score>-100000000:
                score(i,1300 if v.deck_count>1 else -10000,"simon_auto_jar")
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
        elif v.effect_code in REVIVE and code in EXODIA and c.target_zone==16 and not c.opposing_target:
            missing=code not in {h.code for h in v.hand} and dict(v.own_deck_counts).get(code,0)==0
            backup_route=code!=HEAD and backup_available
            penguin=any(h.code==PENGUIN for h in v.hand) or any(m.card and m.card.code==PENGUIN for m in v.own) or dict(v.own_deck_counts).get(PENGUIN,0)>0
            if missing and penguin and not backup_route:
                score(i,100000,"simon_revival_for_penguin_recovery")
            else:
                score(i,-10000000,"simon_avoid_unnecessary_piece_revival")
        elif v.effect_code in REVIVE and code in SEARCHERS and c.target_zone==16 and not c.opposing_target and item.score>0:
            score(i,item.score+50,"simon_recycle_searcher")
    # Shared scoring may have picked a piece as its preferred defensive
    # placement. Re-evaluate the ordinary sets after excluding pieces.
    if live and not v.opponent_turn and len(v.own)<2 and result:
        threat=max((m.card.attack for m in v.opposing if m.face_up and
                    m.in_attack and m.card and not m.cannot_attack),default=0)
        wall=any(m.card and (m.battle_protection or
                 (m.card.attack if m.in_attack else m.card.defense)>=threat)
                 for m in v.own)
        if threat>0 and not wall and max(result,key=lambda x:x.score).choice.action=="end_phase":
            sets=[(i,x) for i,x in enumerate(result)
                  if x.choice.action=="set_monster" and x.choice.card
                  and x.choice.card.level<=4 and x.choice.card.code not in EXODIA
                  and x.score>-1000]
            if sets:
                i,item=max(sets,key=lambda p:p[1].score)
                passing=max(x.score for x in result if x.choice.action=="end_phase")
                score(i,passing+1,"simon_reinforce_without_piece")
    return result
