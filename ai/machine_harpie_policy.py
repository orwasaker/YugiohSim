"""Native legal choices for Machine boosts and Harpie swarming."""
from dataclasses import replace
from ai.early_rules import field_codes, field_delta, boosted
from ai.floodgates import from_view, card_activation_state
from ai.predictive import initial, projected_battle, battle_reward

EGOTIST=90219263
LADY=76812113
SISTERS=12206212
AIR=45778932
LIMITER=23171610
SEVEN=86198326
CHORUS=95132338

def value(c,v):
    code=c.card.code if c.card else c.source_code
    a=c.action
    races=dict(v.races)
    attrs=dict(v.card_attributes)
    def machine(m):
        return m.card and m.face_up and races.get(m.card.code,0)&0x20
    def equip_rank(m):
        if not machine(m) or m.effect_target_restricted:
            return -10000
        if m.in_attack:
            return 35+m.card.attack/100
        return 12+m.card.defense/100
    if v.effect_code==SEVEN and a in ("equip_target","effect_target","select_card","select_toggle") and c.target_zone==4:
        return -10000 if c.opposing_target else equip_rank(next((m for m in v.own if m.slot==c.slot),None)) if any(m.slot==c.slot for m in v.own) else -10000
    if a=="normal_summon" and code==LADY and any(h.code==EGOTIST for h in (*v.hand,*v.ready_set_spells)) and len(v.own)<4 and not from_view(v).spell_negated:
        if any(h.code in (LADY,SISTERS) and h is not c.card for h in v.hand) or any(k in (LADY,SISTERS) and n>0 for k,n in v.own_deck_counts):
            return 85
    if a=="set_spell_trap" and code==CHORUS:
        return -25 if from_view(v).trap_negated or from_view(v).trap_prohibited else 24
    if a not in ("activate","chain") or code not in (EGOTIST,AIR,LIMITER,SEVEN,CHORUS):
        return None
    if card_activation_state(c,v):
        return -10000
    if code==EGOTIST:
        return 130 if len(v.own)<5 else -10000
    if code==SEVEN:
        return max((equip_rank(m) for m in v.own),default=-10000)
    if code==AIR:
        own,enemy=field_codes(v)
        if AIR in own or (v.classic_field_spells and AIR in enemy):
            return -10000
        old=own+enemy if v.classic_field_spells else own
        def delta(card,attack):
            return ((500 if attack else -400) if attrs.get(card.code,0)&8 else 0)-sum(field_delta(k,card,v) for k in old)
        net=sum(delta(m.card,m.in_attack) for m in v.own if m.card)-sum(delta(m.card,m.in_attack) for m in v.opposing if m.face_up and m.card)
        future=max((delta(h,True) for h in v.hand if h.level>0),default=0)
        return 65+net/100 if net>0 or (net>=0 and future>0 and v.normal_available) else -25
    if code==CHORUS:
        from collections import Counter
        counts=Counter(m.card.code for m in (*v.own,*v.opposing) if m.face_up and m.card)
        own=sum(counts[m.card.code]>=2 for m in v.own if m.face_up and m.card)
        opp=sum(counts[m.card.code]>=2 for m in v.opposing if m.face_up and m.card)
        return 45+10*(own-opp) if own>opp else -25
    if code==LIMITER:
        if v.opponent_turn or v.main_phase_2 or not (v.battle_available or v.battle_active) or any(m.card is None for m in v.opposing):
            return -10000
        state=initial(v)
        affected=tuple(m.slot for m in v.own if machine(m))
        if not affected:
            return -10000
        # The current battle prompt may follow attacks already made.
        ready=v.battle_ready_slots
        if ready is not None:
            state=replace(state,own=tuple(replace(m,cannot_attack=True) if m.slot not in ready else m for m in state.own))
        base=projected_battle(state,rule_trades=True)
        changed=replace(state,own=tuple(replace(m,card=replace(m.card,attack=m.card.attack*2)) if m.slot in affected else m for m in state.own))
        after=projected_battle(changed,rule_trades=True)
        if after.life>0 and after.enemy_life<=0 and base.enemy_life>0:
            return 2100
        # Nonlethal destruction of our Machines is costly. Require a clear
        # improvement after pricing every surviving affected body.
        loss=sum(2+max(m.card.attack/2,m.card.defense)/1000 for m in after.own if m.slot in affected and m.card)
        gain=battle_reward(after,v.life,v.opposing_life)-battle_reward(base,v.life,v.opposing_life)-loss
        return 45+gain*10 if after.life>0 and gain>3 and len(after.opp)<len(base.opp) else -10000
    return None
