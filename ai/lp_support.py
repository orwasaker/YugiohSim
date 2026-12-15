"""Shared early-era recovery and Fusion Sage policies.

Only legal native activation choices and player-visible information are
used. Own deck counts are composition, never the order of the cards.
"""
from ai.floodgates import card_activation_state, from_view
from ai.early_defense import incoming_damage, remaining_enemy
from ai.early_rules import VOLUNTARY

HEALER=2130625
WISHES=35346968
JAVELIN=96355986
GIFT=98299011
FUSION_SAGE=26902560
POLY=24094653
KISEITAI=4266839
RECOVERY_TRAPS={HEALER,WISHES,JAVELIN,GIFT}
SPELL_RESERVES={FUSION_SAGE,POLY,56747793,83746708,40619825,65169794,98495314,64047146,99597615,83225447,22046459}
SET_PRIORITY={HEALER:85,WISHES:90,JAVELIN:65,GIFT:60}


def lp_support_value(c,v):
    """Return a policy score for a handled choice, otherwise None."""
    code=c.card.code if c.card else c.source_code
    if c.action=="set_spell_trap" and code in RECOVERY_TRAPS:
        if from_view(v).trap_negated or from_view(v).trap_prohibited:
            return -10000
        occupied=(sum(not enemy and 0<=slot<5 for enemy,slot,_,_ in v.backrow_slots)
                  if v.backrow_slots else sum(not dict(v.card_types).get(k,0)&0x80000
                                              for k in v.own_backrow))
        # Leave one usable zone for a held combo spell or an active
        # face-down Kiseitai that needs to become an Equip Card.
        reserve=any(h.code in SPELL_RESERVES for h in v.hand) or any(
            m.card and m.card.code==KISEITAI and not m.face_up and not m.disabled
            for m in v.own)
        if occupied>=4 and reserve:
            return -10000
        return SET_PRIORITY[code]
    if c.action not in ("activate","chain"):
        return None
    if code not in RECOVERY_TRAPS|{FUSION_SAGE}:
        return None
    if card_activation_state(c,v):
        return -10000
    if code==FUSION_SAGE:
        return 1250 if not v.opponent_turn and dict(v.own_deck_counts).get(POLY,0)>0 else -10000
    # In a normal deck these recovery effects are beneficial whenever
    # legal. Do not turn healing into damage under a visible reversal.
    r=from_view(v)
    back=v.active_opposing_backrow if v.active_opposing_backrow is not None else v.opposing_backrow
    if (40633297 in back and not r.trap_negated) or (
            not r.monster_negated and any(m.card and m.card.code==67316075
            and m.face_up and not m.disabled for m in v.opposing)):
        return -10000
    if code in (HEALER,WISHES):
        return 1300
    if code==GIFT:
        return 1300 if len(v.own)+len(v.opposing)>=3 else -10000
    attacker=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot and m.card),None)
    if not attacker or not v.opponent_turn:
        return -10000
    damage=incoming_damage(v)
    lethal=damage>=v.life
    # When our field is empty, the remaining visible ready attackers
    # can also make a small current attack an imminent lethal sequence.
    if not v.own and v.battle_active:
        lethal=lethal or damage+sum(m.card.attack for m in remaining_enemy(v)
                                   if not m.cannot_direct_attack)>=v.life
    return 1300 if attacker.card.attack>=1500 or lethal else -10000


def apply_lp_support(v,result):
    """Reassert the same policy after generic/predictive bonuses."""
    from ai.decks.beatdown import ScoredChoice
    optional=any(x.choice.action in VOLUNTARY for x in result)
    if not optional:
        return
    for i,item in enumerate(result):
        if item.score<=-100000000:
            continue
        value=lp_support_value(item.choice,v)
        if value is not None:
            result[i]=ScoredChoice(item.choice,{"recovery_and_fusion_search_policy":value})
