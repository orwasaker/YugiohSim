"""Shared Ishizu/Marik card decisions based on visible native choices."""
from ai.floodgates import from_view, card_activation_state
from ai.early_rules import field_codes, field_delta, boosted

SHINE=82878489
SPARK=81777047
DESSERTS=24068492
MACHINE=14318794
SLATE=78636495
ELF=21417692
BUTCHER=71107816
THORN=53119267
DESTRUCTION=72892473
RING=83555666

def value(c,v,base=0):
    a=c.action
    code=c.card.code if c.card else c.source_code
    r=from_view(v)
    active=v.active_own_backrow if v.active_own_backrow is not None else v.own_face_up_backrow
    attrs=dict(v.card_attributes)
    def light(card):
        return card is not None and bool(attrs.get(card.code,0)&0x10)
    if a=="set_spell_trap" and code in (DESSERTS,MACHINE):
        return -10000 if r.trap_negated or r.trap_prohibited else 85 if code==MACHINE else 65
    if a in ("activate","chain") and code in (DESSERTS,MACHINE,SHINE,SPARK,RING,DESTRUCTION):
        if card_activation_state(c,v):return -10000
        if code==MACHINE:
            return 1300 if not c.origin_face_up else None
        if code==DESSERTS:
            damage=500*len(v.opposing)
            threatened=c.origin_slot in v.threatened_own_backrow_slots or (
                not v.chain_is_own and v.chain_code in (19613556,18144507,18144506))
            return 25000 if damage>=v.opposing_life else 1250 if damage>=1500 or (damage>0 and threatened) else -10000
        if code==SHINE:
            targets=[m for m in v.own if m.face_up and light(m.card) and not m.effect_target_restricted]
            if not targets:return -10000
            threat=max((m.card.attack if m.in_attack else m.card.defense for m in v.opposing if m.face_up and m.card),default=0)
            return 100+max(m.card.attack for m in targets)/100 if any(m.in_attack and (m.card.attack+700>threat or not v.opposing) for m in targets) else -25
        if code==SPARK:
            own,enemy=field_codes(v)
            if code in own or (v.classic_field_spells and code in enemy):return -10000
            replaced=own+enemy if v.classic_field_spells else own
            def gain(m):
                if not m.card:return 0
                delta=(500 if m.in_attack else -400) if light(m.card) else 0
                return delta-sum(field_delta(f,m.card,v) for f in replaced)
            board=sum(gain(m) for m in v.own if m.face_up)-sum(gain(m) for m in v.opposing if m.face_up)
            future=any(light(h) and h.attack>=1500 for h in v.hand) and v.normal_available
            return 85+board/100 if board>0 or (board==0 and future) else -10000
        if code==RING:
            targets=[m for m in v.opposing if m.face_up and m.card and not m.effect_target_restricted and not m.effect_protection
                     and m.card.attack<=v.opposing_life]
            wins=[m for m in targets if m.card.attack>=v.opposing_life and v.life>m.card.attack]
            return 25000 if v.opponent_turn and wins else None
        if code==DESTRUCTION:
            damage=500*active.count(THORN)*v.opposing_hand_count
            if r.trap_negated or not damage or v.deck_count<=max(0,len(v.hand)-int(c.origin_zone==2)):return None
            if damage>=v.opposing_life:return 25000
            if damage>=2000 and not v.exodia_possible and v.opposing_hand_count>=len(v.hand):
                return max(base,95+damage/100)
            return None
    if v.effect_code==SHINE and c.card and a in ("equip_target","effect_target","select_toggle","select_card") and c.target_zone==4:
        return 100+c.card.attack/100 if not c.opposing_target and light(c.card) else -10000
    if v.effect_code==RING and c.card and a in ("effect_target","select_toggle","select_card") and c.target_zone==4:
        if c.opposing_target and c.card.attack>=v.opposing_life and v.life>c.card.attack:return 25000
    if code==SLATE and a in ("normal_summon","set_monster") and c.card:
        attack=boosted(c.card,v).attack
        threat=max((m.card.attack for m in v.opposing if m.face_up and m.in_attack and m.card and not m.cannot_attack),default=0)
        own=max((m.card.attack for m in v.own if m.face_up and m.in_attack and m.card),default=0)
        defensive=threat>max(attack,own)
        if a=="set_monster":return 90 if defensive else -10000
        return -10000 if defensive else max(base,85+attack/100)
    if a=="attack":
        m=next((m for m in v.own if m.slot==c.slot and m.card),None)
        if m and not m.disabled:
            atk=m.card.attack
            direct=not v.opposing and not m.cannot_direct_attack
            lethal=direct and atk>=v.opposing_life and not v.opposing_battle_protected
            if m.card.code==ELF:
                if v.life<=1000:return -10000
                if lethal:return base
                if direct and v.life<=2000:return -10000
                return base-10
            if m.card.code==BUTCHER and direct and not lethal:
                if v.opposing_deck_count<2 or (THORN in active and any(h.code==DESTRUCTION for h in v.hand)):return base
                return base-35
    return None

def apply(v,result):
    from ai.decks.beatdown import ScoredChoice
    for i,item in enumerate(result):
        if item.score<=-100000000:continue
        score=value(item.choice,v,item.score)
        if score is not None:
            result[i]=ScoredChoice(item.choice,{"ishizu_marik_policy":score})
