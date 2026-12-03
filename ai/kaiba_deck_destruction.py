"""Rule-driven Deck Destruction pilot and simple shared mill card policies."""
from dataclasses import replace
from ai.early_rules import (boosted, is_flip, normal_monster, enemy_threat, material_cost,
    removable, spell_ready, VOLUNTARY, EXODIA, KURIBOH)
from ai.floodgates import from_view, card_activation_state
from ai.backrow_removal import worthwhile_opposing_backrow
from ai.decks.beatdown import ScoredChoice
from ai.card_strength import hand_removal_score

NEEDLE=81843628
MORPH=33508719
SERVANT=16762927
CROSSOUT=71044499
EXTERMINATION=17449108
CONFISCATION=17375316
SANGAN=26202165
SAGGI=66602787
DUSTER=18144507
SWORDS=72302403

def morph_on(v,slot=None,planning=False):
    if from_view(v).monster_negated or v.deck_count<5:
        return False
    if v.opposing_deck_count<5:
        return True
    if v.deck_count==5:
        return False
    if v.opposing_deck_count==5:
        return True
    hand=[c for c in v.hand if not(planning and c.code==MORPH)]
    if planning:
        # Count spells/traps that can be saved on the field first.
        free=max(0,5-occupied_spell_zones(v))
        save=sum(bool(dict(v.card_types).get(c.code,0)&6) for c in hand)
        count=max(0,len(hand)-min(free,save))
    else:
        count=len(hand)
    if count<=2:
        return True
    if v.opposing_hand_count-count>=2:
        return True
    return v.opposing_deck_count<=15 and v.opposing_deck_count<v.deck_count and count<=3

def waiting_morph(v):
    return not from_view(v).monster_negated and any(m.card and m.card.code==MORPH and not m.face_up and not m.disabled for m in v.own)

def occupied_spell_zones(v):
    if v.backrow_slots:
        return sum(not enemy and 0<=slot<5 for enemy,slot,_,_ in v.backrow_slots)
    types=dict(v.card_types)
    return sum(not (types.get(code,0)&0x80000) for code in v.own_backrow)

def reserve_spell_zone(v,result):
    """Leave one ordinary S/T slot free, except when preparing Morphing Jar."""
    if occupied_spell_zones(v)<4:
        return
    types=dict(v.card_types)
    exception=waiting_morph(v)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        typ=types.get(code,0)
        if typ&0x80000:
            continue  # Field Spells use their own zone.
        if c.action=="set_spell_trap" and not exception:
            result[i]=ScoredChoice(c,{"reserve_one_spell_zone":min(item.score,-10000)})
        elif c.action=="activate" and c.origin_zone==2 and (typ&(0x20000|0x40000|0x1000000) or code in (SERVANT,SWORDS)):
            result[i]=ScoredChoice(c,{"reserve_one_spell_zone":min(item.score,-10000)})

def crush_material_rank(c,v):
    if not c:
        return -10000
    if c.code==SANGAN:
        return 1000
    # Actual current ATK is checked on field; printed ATK for searches.
    attr=dict(v.card_attributes).get(c.code,0)
    if c.attack<=1000 and (attr==0x20 or c.code==SAGGI):
        return 300+(1000-c.attack)/10
    return -10000

def crossout_target(m,v):
    if not m or m.face_up or not removable(m):
        return -10000
    if m.card is None:
        return 1000
    # No hidden identities: only skip a publicly known weak vanilla.
    if dict(v.card_types).get(m.card.code,0)&0x10 and not is_flip(m.card,v) and max(m.card.attack,m.card.defense)<1600:
        return -10000
    return 1020+max(m.card.attack,m.card.defense)/100

def mill_preferences(v,result):
    r=from_view(v)
    types=dict(v.card_types)
    crush=set(v.crush_card_codes)
    mandatory=not any(i.choice.action in VOLUNTARY for i in result)
    morph=waiting_morph(v)
    for i,item in enumerate(result):
        c=item.choice
        code=c.card.code if c.card else c.source_code
        a=c.action
        value=None
        if a in ("activate","chain"):
            if code in crush:
                # Counter Traps still take precedence in their specific chain window.
                value=1100
            elif code==SERVANT:
                value=1140
            elif code==CONFISCATION:
                value=780 if v.life>2000 and v.opposing_hand_count else -10000
            elif code==CROSSOUT:
                value=770 if any(crossout_target(t,v)>0 for t in v.opposing) else -10000
            elif code==EXTERMINATION:
                sets=any(enemy and not face for enemy,_,_,face in v.backrow_slots) if v.backrow_slots else None in v.opposing_backrow
                value=765 if sets else -10000
            elif code in (NEEDLE,MORPH):
                value=1200  # Mandatory FLIP resolution is not optional.
            if value is not None and not mandatory and card_activation_state(c,v):
                value=-10000
        elif a=="set_spell_trap":
            if code in crush:
                value=100 if not r.trap_negated else -10000
            if morph and not (types.get(code,0)&0x80000):
                # Save the hand from the reset, even using slot five.
                # Useful immediately activatable cards keep higher scores.
                value=max(item.score,700)
        elif a in ("normal_summon","set_monster") and code in (NEEDLE,MORPH):
            if a=="normal_summon":
                value=-10000
            elif r.monster_negated:
                value=80
            elif code==NEEDLE:
                value=1000 if 0<v.opposing_deck_count<=10 else 240 if 10<v.opposing_deck_count<=15 else 170 if v.opposing_deck_count else 30
            elif code==MORPH:
                value=245 if morph_on(v,planning=True) else 75
        elif a=="reposition" and code in (NEEDLE,MORPH):
            monster=next((m for m in v.own if m.slot==c.slot),None)
            if monster and not monster.face_up:
                if monster.disabled or r.monster_negated:
                    value=-10000
                elif code==NEEDLE:
                    value=1100 if 0<v.opposing_deck_count<=10 else 650 if v.opposing_deck_count else -10000
                else:
                    value=650 if morph_on(v,monster.slot) else -10000
        elif a in ("tribute","effect_target","select_toggle","select_card") and v.effect_code in crush and c.target_zone==4:
            if not c.opposing_target:
                target=next((m for m in v.own if m.slot==c.slot),None)
                if target and target.card:
                    value=crush_material_rank(target.card,v)
                    if value<=0:
                        # Legal native cost candidates remain selectable.
                        value=100-material_cost(target,v)
        elif a in ("effect_target","select_toggle","select_card") and v.effect_code==CROSSOUT and c.target_zone==4:
            value=crossout_target(next((m for m in v.opposing if m.slot==c.slot),None),v) if c.opposing_target else -10000
        elif a in ("effect_target","select_toggle","select_card") and v.effect_code==EXTERMINATION and c.target_zone in (8,256):
            value=1000 if c.opposing_target else -10000
        elif a=="opponent_hand_target" and v.effect_code==CONFISCATION and c.card:
            from ai.early_rules import protected_discard
            revealed=tuple(j.choice.card for j in result if j.choice.action=="opponent_hand_target" and j.choice.card)
            value=hand_removal_score(c.card,revealed or v.known_opposing_hand,types,len(v.hand))
            if protected_discard(c.card,v):
                value+=100
            summonable=[h for h in revealed if normal_monster(h,v) and h.level<=4]
            if not v.opposing and len(summonable)==1 and c.card==summonable[0]:
                value+=85
        if value is not None:
            result[i]=ScoredChoice(c,{"deck_destruction_policy":value})

def score_choices(v,choices,plan_intents=None):
    from ai.kaiba_blueeyes import score_choices as inherited
    result=inherited(v,choices,plan_intents)
    mill_preferences(v,result)
    reserve_spell_zone(v,result)
    return result
