"""Shared Cyber-Stein and Shadi burn policies; native legality is authoritative."""
from dataclasses import replace
from ai.floodgates import from_view, card_activation_state
from ai.observation import Monster

STEIN=69015963
ENERGY=79323590
CEASEFIRE=36468556
RECEIVE=63689843
GRAVITY=85742772
INFINITE=94163677
MUKA=46657337
WEAKNESS=57882509
BRUTALITY=82432018
TRAPS={CEASEFIRE,RECEIVE,GRAVITY,WEAKNESS}

def active_energy(v):
    own=v.active_own_backrow if v.active_own_backrow is not None else v.own_face_up_backrow
    enemy=v.active_opposing_backrow if v.active_opposing_backrow is not None else v.opposing_backrow
    return 0 if from_view(v).spell_negated else own.count(ENERGY)+enemy.count(ENERGY)

def stein_value(v,card):
    if v.life<=5000 or len(v.own)>=5:return -10000
    from ai.predictive import initial, projected_battle, opponent_reply
    s=initial(v)
    slot=next(i for i in range(5) if all(m.slot!=i for m in v.own))
    future=replace(s,life=v.life-5000,own=s.own+(Monster(slot,card,True,True),))
    if v.battle_available:
        win=projected_battle(future,rule_trades=True)
        if win.enemy_life<=0 and win.life>0:return 25000
    threat=max((m.card.attack for m in v.opposing if m.face_up and m.card),default=0)
    # A nonlethal 5000 payment needs a dominant monster and a life buffer.
    if future.life<2000 or card.attack<=max(2500,threat):return -10000
    if any(m.card and m.face_up and m.card.attack>=card.attack for m in v.own):return -10000
    return 110+card.attack/100

def maintain_brutality(v):
    # The native script charges 1000 LP, not 500.
    if v.life<=1000 or from_view(v).spell_negated:return False
    targets=[m for src,enemy,slot,k in v.equip_links if not src and not enemy and k==BRUTALITY
             for m in v.own if m.slot==slot and m.card and m.face_up]
    hostile=any(not src and enemy and k==BRUTALITY for src,enemy,slot,k in v.equip_links)
    # Description-only prompts cannot distinguish duplicate masks.
    if not targets or hostile:return False
    from ai.early_rules import projected_incoming
    for m in targets:
        weaker=replace(m,card=replace(m.card,attack=max(0,m.card.attack-1000),defense=m.card.defense+1000))
        without=replace(v,own=tuple(weaker if x.slot==m.slot else x for x in v.own))
        if projected_incoming(without)>=v.life and projected_incoming(v)<v.life-1000:return True
        if not m.in_attack:continue
        if not v.opposing and m.card.attack>=v.opposing_life>weaker.card.attack:return True
        threat=max((x.card.attack for x in v.opposing if x.card and x.face_up and x.in_attack),default=0)
        if v.life>=3000 and (not threat or m.card.attack>=threat):return True
    return False

def weakness_rank(v,available=1):
    """Value only the additional reduction needed for the current attack."""
    if not v.opponent_turn or not v.battle_active or v.battle_damage_resolved or v.own_battle_protected:
        return -10000
    attacker=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot and m.card),None)
    target=next((m for m in v.own if m.slot==v.incoming_target_slot and m.card),None)
    if not attacker or available<1:return -10000
    from ai.chain_defense import pending_links, destroys, ATTACK_STOPS, SINGLE_MONSTER_LOCKS
    pending=pending_links(v)
    # A committed removal or attack stop makes further combat boosts wasteful.
    # Threatening Roar does not cancel an attack already declared.
    if any((code in ATTACK_STOPS and code!=36361633)
           or attacker.slot in destroys(v,code,targets)
           or (code in SINGLE_MONSTER_LOCKS and (True,attacker.slot) in targets)
           for code,targets in pending):
        return -10000
    # The native ATK still excludes unresolved Masks. Count only live own
    # commitments, including duplicate physical copies, not challenged links.
    atk=max(0,attacker.card.attack-700*sum(code==WEAKNESS for code,_ in pending))
    reduced=max(0,atk-700*available)
    stat=target.card.attack if target and target.in_attack else target.card.defense if target else 0
    before=max(0,atk-stat) if not target or target.in_attack else 0
    after=max(0,reduced-stat) if not target or target.in_attack else 0
    if before>=v.life>after:return 25000
    if target and target.in_attack and atk>=stat and reduced<stat:return 1300
    if target and not target.in_attack and atk>stat and reduced<=stat:return 1300
    return -10000

def value(c,v):
    a=c.action
    code=c.card.code if c.card else c.source_code
    r=from_view(v)
    if a=="reposition" and not v.opponent_turn and v.life<2000:
        stein=next((m for m in v.own if m.slot==c.slot and m.card and m.card.code==STEIN),None)
        if stein is not None and stein.face_up:
            return 1400 if stein.in_attack else -10000
    if a in ("yes","no") and not v.opponent_turn and (v.effect_code==BRUTALITY or c.source_code==BRUTALITY):
        keep=maintain_brutality(v)
        return 1300 if (a=="yes")==keep else -10000
    if a=="set_spell_trap" and code in TRAPS:
        return -10000 if r.trap_negated or r.trap_prohibited else 70
    if a in ("activate","chain") and code in TRAPS|{STEIN,ENERGY,INFINITE}:
        if card_activation_state(c,v):return -10000
        if code==GRAVITY:
            if c.origin_face_up or GRAVITY in v.own_face_up_backrow or GRAVITY in v.opposing_backrow:return -10000
            own=[m for m in v.own if m.card and m.face_up and m.in_attack and not m.cannot_attack]
            enemy=[m for m in v.opposing if m.card and m.face_up and m.in_attack and not m.cannot_attack]
            incoming=next((m for m in enemy if m.slot==v.incoming_attacker_slot),None)
            if v.opponent_turn and v.battle_active and not v.battle_damage_resolved and incoming and incoming.card.level>=4:
                from ai.early_defense import incoming_damage
                if incoming_damage(v)>=v.life:return 25000
                # Activate at attack declaration to stop dangerous attacks.
                if incoming_damage(v)>=1000:return 1200
            blocked_own=sum(m.card.attack for m in own if m.card.level>=4)
            blocked_enemy=sum(m.card.attack for m in enemy if m.card.level>=4)
            return 950 if blocked_enemy>blocked_own and blocked_enemy>=1500 else -10000
        if code==INFINITE:
            if c.origin_face_up or INFINITE in v.own_face_up_backrow or INFINITE in v.opposing_backrow:return -10000
            hand_size=len(v.hand)-int(c.origin_zone==2)
            muka=any(h.code==MUKA for h in v.hand) or any(m.card and m.card.code==MUKA for m in v.own)
            return 85 if hand_size>6 or (hand_size>=5 and muka) else -10000
        if code==WEAKNESS:
            return weakness_rank(v)
        if code==RECEIVE:return 1300
        if code==CEASEFIRE:
            types=dict(v.card_types)
            known=sum(bool(types.get(m.card.code,0)&0x20) for m in v.own+v.opposing if m.card and (m in v.own or m.face_up))
            damage=500*known
            threatened=c.origin_slot in v.threatened_own_backrow_slots or (not v.chain_is_own and v.chain_code in (19613556,18144507,18144506))
            if damage>=v.opposing_life:return 25000
            lost_flip=any(m.card and not m.face_up and types.get(m.card.code,0)&0x200000 for m in v.own)
            return 1250 if (damage>=1500 and not lost_flip) or (damage>0 and threatened) else -10000
        if code==STEIN:
            if v.opponent_turn or r.monster_negated:return -10000
            return max((stein_value(v,h) for h in v.extra_cards if dict(v.card_types).get(h.code,0)&0x40),default=-10000)
        if code==ENERGY:
            n=active_energy(v)+1
            if c.origin_face_up or v.life<2000 or v.life<=1000*n:return -10000
            if v.normal_available and any(h.level<=4 and dict(v.card_types).get(h.code,0)&1 for h in v.hand):return -10000
            own=max((m.card.attack for m in v.own if m.face_up and m.in_attack and m.card),default=0)
            enemy=max((m.card.attack for m in v.opposing if m.face_up and m.in_attack and m.card),default=0)
            if not v.own or own<enemy:return -10000
            return 65 if v.opposing_life<=3000*n or v.life>v.opposing_life+1000 else -10000
    if v.effect_code==STEIN and c.card and not c.opposing_target and a in ("effect_summon_target","select_card","select_toggle","effect_target","grave_target"):
        if c.target_zone==64 or dict(v.card_types).get(c.card.code,0)&0x40:return 1000+c.card.attack/10
    return None

def apply(v,result):
    from ai.decks.beatdown import ScoredChoice
    n=active_energy(v)
    def code_of(choice):
        return choice.card.code if choice.card else choice.source_code
    # Count distinct native choices so the first Mask may be committed when
    # two or more are necessary to cross the survival/combat threshold.
    masks={item.choice.origin_slot if item.choice.origin_slot is not None else item.choice.index
           for item in result if item.score>-100000000 and item.choice.action in ("activate","chain")
           and code_of(item.choice)==WEAKNESS and not card_activation_state(item.choice,v)}
    # Shared scoring has already applied Mirror Force's threat/lethal rule
    # and final chain coordination. Prefer a legal, positively scored Force.
    mirror_score=max((item.score for item in result if item.score>0
                      and item.choice.action in ("activate","chain")
                      and code_of(item.choice)==44095762 and not card_activation_state(item.choice,v)),default=0)
    if mirror_score:
        from ai.early_defense import mirror_force_rank
        if mirror_force_rank(v)<=0:mirror_score=0
    for i,item in enumerate(result):
        if item.score<=-100000000:continue
        c=item.choice
        score=value(c,v)
        if c.action in ("activate","chain") and code_of(c)==WEAKNESS and not card_activation_state(c,v):
            score=weakness_rank(v,len(masks))
            if score>0 and mirror_score>0:
                score=min(score,mirror_score-1)
        if score is not None:
            result[i]=ScoredChoice(c,{"seto_shadi_policy":score})
        # The cost applies to playing cards directly from hand, not attacks
        # or effects of cards already on the field. Native core handles payment.
        if n and (c.action in ("normal_summon","set_monster","set_spell_trap","special_summon") and c.origin_zone in (0,2) or c.action=="activate" and c.origin_zone==2):
            current=result[i]
            if v.life<=500*n:
                result[i]=ScoredChoice(c,{"chain_energy_unaffordable":-1000000000})
            elif current.score>0 and current.score<1800:
                result[i]=ScoredChoice(c,{"chain_energy_hand_cost":current.score-10*n*(2 if v.life<=2000 else 1)})
