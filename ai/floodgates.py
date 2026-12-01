"""Public, continuous restrictions. The native prompt is always authoritative.

The model distinguishes activation prohibition, effect negation and delayed
card activation. It never submits actions not present in the native prompt.
"""
from dataclasses import dataclass

IMPERIAL_ORDER=61740673
ROYAL_DECREE=51452091
ANTI_SPELL=58921041
JINZO=77585513
SPELL_CANCELLER=84636823
SKILL_DRAIN=82732705
SPELL=2
TRAP=4
HAND=2
MZONE=4
SZONE=8
FZONE=256
BACKROW_GATES={IMPERIAL_ORDER,ROYAL_DECREE,ANTI_SPELL,SKILL_DRAIN}
MONSTER_GATES={JINZO,SPELL_CANCELLER}
FLOODGATES=BACKROW_GATES|MONSTER_GATES
# Known early-era removal that can break a continuous restriction.
# Only MST and Dust Tornado are generic S/T destruction here. Nobleman
# of Extermination cannot remove face-up restrictions.
SINGLE_GATE_REMOVAL={5318639,60082869}
MONSTER_REMOVAL={12580477,53129443,69162969,4031928,45986603,79759861,54652250}

@dataclass(frozen=True)
class Restrictions:
    spell_negated: bool=False
    trap_negated: bool=False
    spell_prohibited: bool=False
    trap_prohibited: bool=False
    spell_delayed: bool=False
    monster_negated: bool=False
    active: frozenset=frozenset()

def restrictions(own,opp,own_face_up,other_face_up,disabled=()):
    """Recalculate from each public projected board; no hidden identities.

    Disabled backrow is supplied by the core. Decree/Jinzo suppression is
    handled explicitly so deleting the suppressor in a projected line can
    restore an underlying trap. For Skill Drain vs Jinzo, actual monster
    disabled flags resolve precedence at the observed root.
    """
    face=frozenset(code for code in (*own_face_up,*other_face_up) if code is not None)
    live_monsters={m.card.code for m in (*own,*opp)
                   if m.face_up and m.card is not None and not m.disabled}
    jinzo=JINZO in live_monsters
    canceller=SPELL_CANCELLER in live_monsters
    decree=not jinzo and ROYAL_DECREE in face and ROYAL_DECREE not in disabled
    traps_off=jinzo or decree
    active={code for code in BACKROW_GATES if code in face and code not in disabled
            and (not traps_off or code==ROYAL_DECREE and decree)}
    active.update(live_monsters&MONSTER_GATES)
    return Restrictions(IMPERIAL_ORDER in active or canceller,traps_off,canceller,jinzo,
                        ANTI_SPELL in active,SKILL_DRAIN in active,frozenset(active))

def from_view(v):
    # The observed face-up list excludes unresolved activations. None means
    # an older replay that did not have explicit active-backrow telemetry.
    own=v.own_face_up_backrow if v.active_own_backrow is None else v.active_own_backrow
    opp=v.opposing_backrow if v.active_opposing_backrow is None else v.active_opposing_backrow
    return restrictions(v.own,v.opposing,own,opp,v.disabled_floodgates)

def spell_type(code,types):
    return bool(types.get(code,0)&SPELL)

def card_activation_state(choice,v):
    """Return only a conservative policy veto for an optional native action.

    A face-up Spell's separate effect is not a new Spell Card activation;
    Anti-Spell Fragrance does not delay it. Grave effects are not blanket
    negated by on-field negation. Mandatory prompts still need a response.
    """
    if choice.action not in ("activate","chain"):return None
    code=choice.card.code if choice.card else choice.source_code
    typ=dict(v.card_types).get(code,0)
    zone=choice.origin_zone
    if zone not in (0,HAND,MZONE,SZONE,FZONE):return None
    r=from_view(v)
    if typ&SPELL:
        if r.spell_prohibited:return "spell_activation_prohibited"
        if r.spell_negated:return "spell_effect_negated"
        if r.spell_delayed and (zone==HAND or zone==0 and any(c.code==code for c in v.hand)
                or zone in (SZONE,FZONE) and not choice.origin_face_up and choice.origin_slot in v.newly_set_backrow_slots):
            return "spell_activation_delayed"
    if typ&TRAP:
        if r.trap_prohibited:return "trap_activation_prohibited"
        if r.trap_negated and code!=ROYAL_DECREE:return "trap_effect_negated"
    # Exiled Force leaves the field as its activation cost, so Skill Drain
    # does not negate its effect resolving in the Graveyard.
    if zone==MZONE and code!=74131780 and any(m.slot==choice.origin_slot and m.disabled for m in v.own):
        return "monster_effect_negated"
    return None

def gate_is_obstructing(code,v):
    """A symmetric floodgate is not automatically an enemy to destroy."""
    if code not in from_view(v).active:return False
    types=dict(v.card_types)
    spells=any(types.get(c.code,0)&SPELL for c in (*v.hand,*v.ready_set_spells))
    traps=any(types.get(c,0)&TRAP for c in v.own_backrow if c not in BACKROW_GATES)
    if code in (IMPERIAL_ORDER,SPELL_CANCELLER):
        return spells or any(not enemy and ec in v.own_face_up_backrow and types.get(ec,0)&SPELL
                             for _,enemy,_,ec in v.equip_links)
    if code==ANTI_SPELL:
        return any(types.get(c.code,0)&SPELL for c in v.hand)
    if code in (ROYAL_DECREE,JINZO):
        return traps or any(types.get(c.code,0)&TRAP and c.code not in BACKROW_GATES for c in v.hand)
    if code==SKILL_DRAIN:
        return any(m.face_up and m.card and types.get(m.card.code,0)&0x20 for m in v.own)
    return False

def gate_removal_target(code,v,removal):
    """Priority for a face-up target whose removal restores our options."""
    if not gate_is_obstructing(code,v):return False
    if removal in SINGLE_GATE_REMOVAL and code in BACKROW_GATES:return True
    return removal in MONSTER_REMOVAL and code in MONSTER_GATES

def delayed_spell_value(card,v):
    """One-turn investment, not immediate board payoff; leave room for Traps."""
    from ai.card_strength import base_strength, RITUAL_PAIRS
    if card is None or not spell_type(card.code,dict(v.card_types)):return None
    r=from_view(v)
    if not r.spell_delayed:return None
    # Existing field slots are accounted for by native legality as well.
    if r.spell_prohibited or r.spell_negated or len(v.own_backrow)>=4:return -40
    if card.code in v.set_spell_codes:return -20
    # Don't expose an incomplete combo just to fill a zone.
    rating=base_strength(card,dict(v.card_types))
    for monster,spell in RITUAL_PAIRS.items():
        if card.code==spell:
            if not any(c.code==monster for c in v.hand):return -20
            if not any(c.code!=monster and c.level>=1 and dict(v.card_types).get(c.code,0)&1 for c in v.hand) and not v.own and sum(c.code==monster for c in v.hand)<2:return -20
            rating=85
    if card.code==24094653:
        from ai.predictive import initial, FUSIONS, material_sets
        state=initial(v)
        if any(f.code in FUSIONS and next(material_sets(state,FUSIONS[f.code]),None) is not None for f in state.extra):
            rating=70
    if card.code in (55144522,79571449) and v.deck_count<=(2 if card.code==55144522 else 3):return -30
    if card.code in (4031928,45986603,12580477) and not v.opposing:rating*=.65
    if card.code in (19613556,18144506,18144507,5318639) and not v.opposing_backrow and ANTI_SPELL not in r.active:rating*=.65
    if card.code in (83764718,83764719,70828912) and not any(dict(v.card_types).get(c.code,0)&1 for c in v.own_grave+v.opposing_grave):
        rating*=.65
    if rating<35:return -15
    # Low-priority investment, generally after useful summons / attacks / traps.
    return 3+rating*.20-3*len(v.own_backrow)
