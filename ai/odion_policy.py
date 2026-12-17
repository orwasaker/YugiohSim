"""Shared early-era defensive and situational trap policy."""
from ai.floodgates import from_view, card_activation_state
WIDE=77754944
CYLINDER=62279055
JUDGMENT=41420027
FAIRY=21598948
THORN=53119267
ANTI=42364257
GRYPHON=55608151
DARKNESS=78637313
TRAPS={WIDE,CYLINDER,JUDGMENT,FAIRY,THORN,ANTI,GRYPHON,DARKNESS}
def value(c,v):
    a=c.action
    code=c.card.code if c.card else c.source_code
    # The optional attack effect is free; upkeep is a separate standby prompt.
    if a in ("yes","no") and v.battle_active and v.opponent_turn and not v.battle_damage_resolved and (v.effect_code==FAIRY or code==FAIRY):
        return 100 if a=="yes" else -100
    if code not in TRAPS:return None
    r=from_view(v)
    if a=="set_spell_trap":
        if r.trap_negated or r.trap_prohibited:return -10000
        base={WIDE:45,CYLINDER:55,JUDGMENT:45,FAIRY:28,THORN:48,ANTI:10,GRYPHON:10,DARKNESS:15}[code]
        return base-25*v.own_backrow.count(code)
    if a not in ("activate","chain"):return None
    if card_activation_state(c,v):return -10000
    attacker=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot and m.card),None)
    target=next((m for m in v.own if m.slot==v.incoming_target_slot and m.card),None)
    if code in (WIDE,CYLINDER,FAIRY):
        if not v.opponent_turn or v.battle_damage_resolved or attacker is None:return -10000
        atk=attacker.card.attack
        defense=(target.card.attack if target.in_attack else target.card.defense) if target else 0
        damage=max(0,atk-defense) if target is None or target.in_attack else 0
        if code==CYLINDER:
            if atk>=v.opposing_life:return 25000
            return 95 if damage>=v.life or target and atk>=defense and target.in_attack else 55 if damage>=1000 else -20
        if code==WIDE:
            enemies=[m for m in v.opposing if m.face_up and m.in_attack and m.card and not m.effect_protection]
            if not enemies:return -10000
            return 110 if damage>=v.life else 75 if max(m.card.attack for m in enemies)>=1500 and (target is None or atk>=defense) else 25
        if FAIRY in v.own_face_up_backrow:return -10000
        return 60 if v.life>1000 and target and defense>0 and atk>=defense else 45 if damage>=v.life and v.life>500 else -25
    if code==JUDGMENT:
        if v.chain_is_own or v.life<=1000:return -10000
        if v.chain_code in (12580477,53129443,44095762,53582587) and v.own:
            return 105 if len(v.own)>=2 or any(m.card and m.card.attack>=2500 for m in v.own) else -25
        if v.chain_code in (18144506,19613556,5318639) and len(v.own_backrow)>=3:return 85
        if v.chain_code in (4031928,45986603) and any(m.card and m.card.attack>=2000 for m in v.own):return 80
        if not v.chain_code and v.opponent_turn and v.opposing_normal_summon_slot is not None:
            m=next((m for m in v.opposing if m.slot==v.opposing_normal_summon_slot and m.card),None)
            if m and m.card.attack>=2500 and m.card.attack>max((x.card.attack for x in v.own if x.card),default=0):return 75
        return -25
    if code==ANTI:return 100 if not v.chain_is_own and v.chain_code==12580477 and v.own else -10000
    if code==GRYPHON:return 90 if not v.chain_is_own and v.chain_code in (18144506,18144507) and v.own_backrow else -10000
    if code==DARKNESS:return -10000 # Native engine handles the targeted Monster Reborn response.
    if code==THORN:
        return 95 if not c.origin_face_up else -10000
    return None


def maintain_fairy_box(v):
    """User policy: keep Fairy Box at 4000+ LP, otherwise while defending."""
    if v.life<=500:
        return False
    if v.life>=4000:
        return True
    attackers=[m for m in v.opposing if m.face_up and m.in_attack and m.card and not m.disabled]
    if not attackers:
        return False
    own_attack=max((m.card.attack for m in v.own if m.card and m.face_up and m.in_attack),default=0)
    enemy_attack=max(m.card.attack for m in attackers)
    enemy_pressure=sum(m.card.attack for m in attackers)
    own_power=sum(m.card.attack for m in v.own if m.card and m.face_up and m.in_attack)
    return enemy_attack>own_attack or enemy_pressure>own_power
