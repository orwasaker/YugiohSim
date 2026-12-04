"""Public, continuous restrictions. The native prompt is always authoritative.

The model distinguishes activation prohibition, effect negation and delayed
card activation. It never submits actions not present in the native prompt.
"""
from dataclasses import dataclass, replace
from engine.resources import IMPERIAL_ORDER, IMPERIAL_ORDER_PRINTS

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
BACKROW_GATES=IMPERIAL_ORDER_PRINTS|{ROYAL_DECREE,ANTI_SPELL,SKILL_DRAIN}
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
    return Restrictions(bool(IMPERIAL_ORDER_PRINTS & active) or canceller,traps_off,canceller,jinzo,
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

def project_gate_change(own,opp,old,own_face,enemy_face,disabled=()):
    """Recompute continuous locks after a projected board change.

    A gate monster disabled under active Skill Drain can regain its
    restriction when the last Drain leaves. The observed root is never
    changed. Other independent sources of monster negation may exist;
    the native engine re-observes them after each real resolution.
    """
    now=restrictions(own,opp,own_face,enemy_face,disabled)
    if old.monster_negated and not now.monster_negated:
        def restore(row):
            return tuple(replace(m,disabled=False) if m.face_up and m.card and
                         m.card.code in MONSTER_GATES else m for m in row)
        own,opp=restore(own),restore(opp)
        now=restrictions(own,opp,own_face,enemy_face,disabled)
    if now.monster_negated and not old.monster_negated:
        def suppress(row):
            return tuple(replace(m,disabled=True) if m.face_up and m.card and
                         m.card.code in MONSTER_GATES else m for m in row)
        own,opp=suppress(own),suppress(opp)
        now=restrictions(own,opp,own_face,enemy_face,disabled)
    return own,opp,now


def remove_one(seq,code):
    seq=list(seq)
    if code in seq:seq.remove(code)
    return tuple(seq)


def gate_removal_projection(v,code,opposing):
    own_face=v.own_face_up_backrow if v.active_own_backrow is None else v.active_own_backrow
    enemy_face=tuple(c for c in (v.opposing_backrow if v.active_opposing_backrow is None else v.active_opposing_backrow) if c is not None)
    own,opp=v.own,v.opposing
    if code in BACKROW_GATES:
        if opposing:enemy_face=remove_one(enemy_face,code)
        else:own_face=remove_one(own_face,code)
    else:
        row=opp if opposing else own
        victim=next((m for m in row if m.face_up and m.card and m.card.code==code),None)
        if victim:
            if opposing:opp=remove_one(opp,victim)
            else:own=remove_one(own,victim)
    return project_gate_change(own,opp,from_view(v),own_face,enemy_face,v.disabled_floodgates)[2]


# Initial tuning margins, in the same score units as net_floodgate_value.
# Free continuous traps retain their previous threshold; LP-costing locks
# need a more substantial advantage than a marginally positive score.
FLOODGATE_COMMIT_MARGIN={SKILL_DRAIN:12.0,**dict.fromkeys(IMPERIAL_ORDER_PRINTS,8.0)}
FIELD_EFFECT_ON_SUMMON={23401839,57617178}
# These effects activate in the hand, Graveyard or after leaving the field
# and are not generally lost just because Skill Drain is active.
OFF_FIELD_EFFECTS={31786629,66362965,74131780,78010363,26202165,95178994,83011277,83011278,95956346}

def future_monster_options(hand,types,field_size,normal_available=False):
    """Discounted value of effects a player can deploy in future turns.

    Only on-field effects are lost to Skill Drain. Tribute requirements,
    unavailable Normal Summons, incomplete Ritual combos and duplicate
    copies reduce their present opportunity cost, without making it zero.
    The input hand must be own or publicly confirmed opponent identities.
    """
    from collections import Counter
    from ai.card_strength import CARD_TRAITS,EFFECT_WEIGHTS,RITUAL_PAIRS
    counts=Counter(c.code for c in hand if c is not None)
    used=Counter()
    total=0.0
    for card in hand:
        if card is None:continue
        code=card.code
        typ=types.get(code,0)
        if not typ&1 or not typ&0x20 or code in OFF_FIELD_EFFECTS:continue
        if code in MONSTER_GATES:
            effect=48.0 # Jinzo / Spell Canceller's main strategic function
        elif code==64631466:
            effect=55.0 if counts[RITUAL_PAIRS[code]] else 15.0
        elif code in FIELD_EFFECT_ON_SUMMON:
            effect=30.0
        else:
            effect=min(40.0,max(8.0,sum(max(0,EFFECT_WEIGHTS.get(k,0))*n
                                      for k,n in CARD_TRAITS.get(code,()))*.55))
        # A future body is less certain than a currently face-up monster.
        factor=.65
        if card.level>4:
            tribute_count=2 if card.level>=7 else 1
            if field_size<tribute_count:factor*=.65
        if not normal_available:factor*=.85
        factor/=1+.5*used[code]
        total+=effect*factor
        used[code]+=1
    return total


def hand_monster_effect_delta(v,hand=None):
    """Positive if negating prospective monster effects hurts us more."""
    types=dict(v.card_types)
    own=future_monster_options(v.hand if hand is None else hand,types,len(v.own),v.normal_available)
    # No estimates of hidden opponent monster identities. Known cards were
    # previously revealed; discount their less certain future deployment.
    enemy=.8*future_monster_options(v.known_opposing_hand,types,len(v.opposing),v.opponent_turn)
    return own-enemy


def restriction_option_value(v,r,spent_code=0):
    """Value usable options for both players, without reading hidden cards.

    Larger values favor the AI. This common scale is used for removal,
    including lock reversals. Continuous negation and activation prohibition
    both deny the corresponding card category.
    """
    from ai.card_strength import base_strength, CARD_TRAITS, EFFECT_WEIGHTS
    from ai.observation import Card
    types=dict(v.card_types)
    hand=list(v.hand)
    spent=next((c for c in hand if c.code==spent_code),None)
    if spent:hand.remove(spent)
    def rating(code):return base_strength(Card(code,0,0,0),types)
    def options(flag):
        own=sum(.45*base_strength(c,types) for c in hand if types.get(c.code,0)&flag)
        own+=sum((.80 if c in v.own_face_up_backrow else .48)*rating(c)
                 for c in v.own_backrow if c not in BACKROW_GATES and c!=spent_code and types.get(c,0)&flag)
        enemy=sum(.70*rating(c) for c in v.opposing_backrow if c is not None and
                  c not in BACKROW_GATES and types.get(c,0)&flag)
        enemy+=8*sum(c is None for c in v.opposing_backrow)+(6 if flag==SPELL else 3)*v.opposing_hand_count
        return own-enemy
    result=0.0
    if r.spell_negated or r.spell_prohibited:result-=options(SPELL)
    elif r.spell_delayed:result-=.35*options(SPELL)
    if r.trap_negated or r.trap_prohibited:result-=options(TRAP)
    def monster_effects(row):
        return sum(55 if m.card.code==64631466 else
                   min(35,sum(max(0,EFFECT_WEIGHTS.get(k,0))*n for k,n in CARD_TRAITS.get(m.card.code,()))*.45)
                   for m in row if m.face_up and m.card and types.get(m.card.code,0)&0x20 and
                   m.card.code not in MONSTER_GATES|{23401839,57617178,78010363,26202165,95178994,83011277,83011278,95956346})
    if r.monster_negated:
        result+=monster_effects(v.opposing)-monster_effects(v.own)-hand_monster_effect_delta(v,hand)
    return result


def sweep_relocks_spells(code,v):
    """Heavy Storm can remove the effect that currently permits our Spells."""
    if code!=19613556:return False
    before=from_view(v)
    if before.spell_negated or before.spell_prohibited:return False
    _,_,after=project_gate_change(v.own,v.opposing,before,(),(),())
    return after.spell_prohibited and any(c.code!=code and dict(v.card_types).get(c.code,0)&SPELL
                                          for c in (*v.hand,*v.ready_set_spells))


def gate_removal_value(code,v,removal,opposing):
    """Net value of removing this particular gate, on ordinary target scale."""
    if code not in BACKROW_GATES|MONSTER_GATES:return None
    if code in BACKROW_GATES and removal not in SINGLE_GATE_REMOVAL:return None
    if code in MONSTER_GATES and removal not in MONSTER_REMOVAL:return None
    before=from_view(v)
    after=gate_removal_projection(v,code,opposing)
    delta=restriction_option_value(v,after,removal)-restriction_option_value(v,before,removal)
    # Avoid restoring a powerful lock simply to remove a minor restriction.
    spells=[c for c in (*v.hand,*v.ready_set_spells) if c.code!=removal and dict(v.card_types).get(c.code,0)&SPELL]
    if not (before.spell_negated or before.spell_prohibited) and (after.spell_negated or after.spell_prohibited) and spells:
        delta-=25
    # A hostile card is a resource even if its effect is currently inactive.
    # Spending a removal card on our own gate needs a meaningful net gain.
    score=(35 if opposing else -25)+delta
    if not opposing and code in IMPERIAL_ORDER_PRINTS and code in before.active:
        score+=8 # avoiding maintenance
    return max(-1000,min(160,score))


def gate_is_obstructing(code,v):
    """A symmetric floodgate is not automatically an enemy to destroy."""
    if code not in from_view(v).active:return False
    types=dict(v.card_types)
    spells=any(types.get(c.code,0)&SPELL for c in (*v.hand,*v.ready_set_spells))
    traps=any(types.get(c,0)&TRAP for c in v.own_backrow if c not in BACKROW_GATES)
    if code in IMPERIAL_ORDER_PRINTS or code==SPELL_CANCELLER:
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
    return any((value:=gate_removal_value(code,v,removal,opposing)) is not None and value>=60
               for opposing in (False,True))

def floodgate_activation_value(code,v):
    """Estimate the net change in useful options on both sides.

    Uses known public/own resources and a modest estimate for unknown
    opposing cards. This is not a full chain simulation; the core is final.
    """
    from dataclasses import replace
    from ai.card_strength import base_strength, CARD_TRAITS, EFFECT_WEIGHTS
    from ai.observation import Card
    if code not in BACKROW_GATES:return None
    before=from_view(v)
    if code in before.active or before.trap_negated:return -10000
    if code==SKILL_DRAIN and v.life<=1000:return -10000
    types=dict(v.card_types)
    own_face=v.own_face_up_backrow if v.active_own_backrow is None else v.active_own_backrow
    enemy_face=tuple(x for x in (v.opposing_backrow if v.active_opposing_backrow is None else v.active_opposing_backrow) if x is not None)
    # An already-live Spell Canceller loses its field effect when Skill
    # Drain resolves. Royal Decree can likewise disable other Trap locks.
    own=v.own; opp=v.opposing
    if code==SKILL_DRAIN:
        own=tuple(replace(m,disabled=True) if m.face_up and m.card and types.get(m.card.code,0)&0x20 else m for m in own)
        opp=tuple(replace(m,disabled=True) if m.face_up and m.card and types.get(m.card.code,0)&0x20 else m for m in opp)
    after=restrictions(own,opp,tuple(own_face)+(code,),enemy_face,
                       tuple(x for x in v.disabled_floodgates if x!=code))
    if code not in after.active:return -10000
    def rating(c):
        return base_strength(c,types)
    def back_rating(c):
        return rating(Card(c,0,0,0))
    def hand_options(flag):
        return sum(.40*rating(c) for c in v.hand if types.get(c.code,0)&flag)
    def own_back_options(flag):
        return sum((.80 if c in own_face else .48)*back_rating(c)
                   for c in v.own_backrow if c!=code and c not in BACKROW_GATES and types.get(c,0)&flag)
    def enemy_back_options(flag):
        # Do not infer the hidden identities of opposing set cards.
        return sum(.70*back_rating(c) for c in enemy_face if c not in BACKROW_GATES and types.get(c,0)&flag)+8*sum(c is None for c in v.opposing_backrow)
    def monster_effect_value(m):
        if not (m.face_up and m.card and not m.disabled and types.get(m.card.code,0)&0x20):return 0
        if m.card.code in MONSTER_GATES:return 0 # separately account for losing these locks
        if m.card.code==64631466:return 55 if m.absorbed_card>=0 or v.own else 35
        # Printed stats alone are not effects. Searchers whose effects have
        # already resolved or trigger off field are not worth shutting down.
        if m.card.code in (23401839,57617178,78010363,26202165,95178994,83011277,83011278,95956346):
            return 0
        return min(35,max(6,sum(max(0,EFFECT_WEIGHTS.get(k,0))*n for k,n in CARD_TRAITS.get(m.card.code,()))*.45))
    # Positive means the restriction hurts the opponent more than us.
    spell_delta=int(after.spell_negated)-int(before.spell_negated)
    trap_delta=int(after.trap_negated)-int(before.trap_negated)
    monster_delta=int(after.monster_negated)-int(before.monster_negated)
    delay_delta=int(after.spell_delayed and not after.spell_negated)-int(before.spell_delayed and not before.spell_negated)
    score=-12.0
    score+=spell_delta*(6*v.opposing_hand_count+enemy_back_options(SPELL)-hand_options(SPELL)-own_back_options(SPELL))
    score+=trap_delta*(enemy_back_options(TRAP)+3*v.opposing_hand_count-hand_options(TRAP)-own_back_options(TRAP))
    score+=monster_delta*(sum(monster_effect_value(m) for m in v.opposing)
                          -sum(monster_effect_value(m) for m in v.own)
                          -hand_monster_effect_delta(v))
    score+=delay_delta*(5*v.opposing_hand_count-.35*hand_options(SPELL)-.15*own_back_options(SPELL))
    # Losing an established lock also surrenders the control advantage it
    # provides beyond the currently visible hand/field. In particular,
    # do not disable our Spell Canceller just to stop Senju's search.
    gate_loss=before.active-after.active
    own_gates=set(own_face)|{m.card.code for m in v.own if m.face_up and m.card and not m.disabled}
    enemy_gates=set(enemy_face)|{m.card.code for m in v.opposing if m.face_up and m.card and not m.disabled}
    for gate in gate_loss:
        if gate in own_gates:score-=45 if gate in MONSTER_GATES else 22
        if gate in enemy_gates:score+=35 if gate in MONSTER_GATES else 15
    if code==SKILL_DRAIN:
        score-=14+14000/max(1000,v.life-1000)
    if code in IMPERIAL_ORDER_PRINTS:score-=5+3500/max(1000,v.life)
    score-=FLOODGATE_COMMIT_MARGIN.get(code,0)
    # Immediate chain benefit is separate from ongoing restriction value.
    chain=v.chain_code
    typ=types.get(chain,0)
    zone=v.chain_origin_zone
    stops=(code in IMPERIAL_ORDER_PRINTS and typ&SPELL and zone in (0,HAND,SZONE,FZONE)
           or code==ROYAL_DECREE and typ&TRAP and zone in (0,HAND,SZONE)
           or code==SKILL_DRAIN and zone==MZONE and chain!=74131780 and
                any(m.face_up and m.card and m.card.code==chain and not m.disabled for m in (v.own if v.chain_is_own else v.opposing)))
    if stops:
        if v.chain_is_own:return -10000
        immediate=25 if chain in (23401839,57617178) else 95 if chain==64631466 else 15+.65*back_rating(chain)
        score+=immediate
        # A lethal current attack can justify sacrificing our other locks
        # to stop an opposing effect; do not infer hidden or unconfirmed damage.
        if chain in (44095762,83555666,12580477,53129443,4031928,45986603):
            if v.own and v.life<=max((m.card.attack for m in v.opposing if m.card and m.face_up and m.in_attack),default=0):
                score+=50
    # On a quiet board, avoid an unnecessary long-term commitment.
    return score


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
