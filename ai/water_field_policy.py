"""Visible-information policies for Umi, Ocean, and position traps."""
from ai.early_rules import field_codes, field_delta, normal_monster
from ai.floodgates import from_view, card_activation_state

UMI=22702055
OCEAN=295517
TORNADO=18605135
SHADOW=58621589
INTERVENTION=62867251
FIELDS={UMI,OCEAN}

def value(c,v):
    code=c.card.code if c.card else c.source_code
    if code not in FIELDS|{TORNADO,SHADOW,INTERVENTION}:
        return None
    own,enemy=field_codes(v)
    active=set(own)|set(enemy)
    r=from_view(v)
    if c.action=="set_spell_trap":
        if code in FIELDS:
            return None
        if r.trap_negated or r.trap_prohibited or code in v.own_backrow:
            return -25
        if code==TORNADO:
            return 36 if active&FIELDS or any(h.code in FIELDS for h in v.hand) else -5
        return 15
    if c.action not in ("activate","chain"):
        return None
    if card_activation_state(c,v):
        return -10000
    if code in FIELDS:
        if code in own or (v.classic_field_spells and code in enemy):
            return -10000
        replaced=own+enemy if v.classic_field_spells else own
        if any(f not in FIELDS for f in own):
            return -25
        def delta(card):
            return field_delta(code,card,v)-sum(field_delta(f,card,v) for f in replaced)
        board=sum(delta(m.card) for m in v.own if m.card)-sum(delta(m.card) for m in v.opposing if m.face_up and m.card)
        hand=[h for h in v.hand if normal_monster(h,v)]
        water=dict(v.card_attributes)
        level_gain=code==OCEAN and v.normal_available and any(
            water.get(h.code,0)&2 and h.level in (5,7) for h in hand) and OCEAN not in active
        synergy=TORNADO in v.own_backrow or any(h.code==TORNADO for h in v.hand)
        future=max((delta(h) for h in hand),default=0)
        if board<0 and not level_gain and not synergy:
            return -25
        if own and board<=0 and not level_gain:
            return -25
        if level_gain:
            return 160
        if board>0 or future>0 or synergy:
            return 55+board/100+min(15,max(0,future)/100)+15*synergy
        return -25
    if code==TORNADO:
        if not active&FIELDS or TORNADO in v.own_face_up_backrow:
            return -10000
        return 75
    attackers=[m.card.attack for m in v.own if m.face_up and m.in_attack and m.card and not m.cannot_attack]
    threat=max((m.card.attack for m in v.opposing if m.face_up and m.card),default=0)
    strength=max(attackers,default=0)
    if code==SHADOW:
        # The native event supplies an eligible set. Do not inspect its hidden identity.
        # Only expose an unknown monster when we have established offensive control.
        return 35 if strength>=1800 and strength>threat and any(not m.face_up for m in v.opposing) else -25
    if code==INTERVENTION:
        if INTERVENTION in v.own_face_up_backrow:
            return -10000
        types=dict(v.card_types)
        own_flips=any(h.level>0 and types.get(h.code,0)&0x200000 for h in v.hand) or any(
            n>0 and types.get(k,0)&0x200000 for k,n in v.own_deck_counts)
        if own_flips or any(not m.in_attack for m in v.own):
            return -25
        return 25 if strength>=1800 and strength>threat and len(attackers)>=2 else -25
    return None
