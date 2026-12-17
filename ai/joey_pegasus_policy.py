"""Native legal early-era Toon and risk-effect policy."""
from ai.floodgates import from_view, card_activation_state

WORLD=15259703
TOONS={65458948,91842653,53183600,16392422,9207775}
WIZARD=71625222
WALL=22359980

def value(c,v):
    a=c.action
    code=c.card.code if c.card else c.source_code
    limits=from_view(v)
    active=v.active_own_backrow if v.active_own_backrow is not None else v.own_face_up_backrow
    toons=[h for h in v.hand if h.code in TOONS]
    if a=="set_spell_trap" and code==WALL:
        return -10000 if limits.trap_negated or limits.trap_prohibited else 35
    if a=="special_summon" and code in TOONS:
        if v.life<=500 or len(v.own)>=5:return -10000
        # Native choices enforce Toon World and required tribute legality.
        # Avoid spending strong permanent monsters for modest upgrades.
        required=0 if c.card.level<=4 else 1 if c.card.level<=6 else 2
        costs=sorted(max(m.card.attack,m.card.defense) for m in v.own if m.card)
        if required and (len(costs)<required or sum(costs[:required])>c.card.attack+500):
            return -30
        return 70+c.card.attack/100
    if a not in ("activate","chain") or code not in (WORLD,WIZARD,WALL):
        return None
    if card_activation_state(c,v):return -10000
    if code==WORLD:
        if WORLD in active or v.life<=1500:return -10000
        if not toons:return -25
        available=sum(m.card is not None for m in v.own)
        viable=any((0 if h.level<=4 else 1 if h.level<=6 else 2)<=available for h in toons)
        return 85 if viable else -20
    if code==WIZARD:
        if v.opponent_turn or limits.monster_negated:return -10000
        own=[m for m in v.own if m.card]
        enemy=[m for m in v.opposing if not m.effect_protection]
        loss=sum(m.card.attack/2 for m in own if not m.effect_protection)
        own_value=sum(max(m.card.attack,m.card.defense) for m in own if not m.effect_protection)
        enemy_value=sum(max(m.card.attack,m.card.defense) if m.card else 1200 for m in enemy)
        own_strength=max((m.card.attack for m in own if m.in_attack),default=0)
        enemy_strength=max((m.card.attack for m in enemy if m.card and m.in_attack),default=0)
        if loss>=v.life or not enemy:return -10000
        # Prefer guaranteed combat removal when we can dismantle the known
        # threat without exposing our stronger monsters to the coin toss.
        if len(own)>1 and v.battle_available and not v.attack_declarations_blocked and not v.opposing_battle_protected:
            from ai.predictive import initial, projected_battle, stat
            ready=v.battle_ready_slots
            attackers=[m for m in own if m.face_up and m.in_attack and not m.cannot_attack
                       and m.card.code!=WIZARD and (ready is None or m.slot in ready)]
            safe=any(not t.effect_protection and not t.battle_protection and t.face_up and t.card
                     and not t.battle_target_restricted and any(stat(m,True)>stat(t,t.in_attack) for m in attackers)
                     for t in enemy)
            if safe:
                state=initial(v)
                from dataclasses import replace
                if ready is not None:
                    state=replace(state,own=tuple(replace(m,cannot_attack=True) if m.slot not in ready else m for m in state.own))
                after=projected_battle(state,rule_trades=True)
                if after.enemy_life<=0 or (len(after.opp)<len(enemy) and len(after.own)==len(own)
                        and after.life>=v.life and not any(m.card and m.in_attack and m.card.attack>own_strength for m in after.opp)):
                    return -10000
        # A lone Wizard facing a superior board is a reasonable comeback gamble.
        if enemy_strength>own_strength and len(own)==1 and enemy_value>=1400:
            return 52
        return 58 if enemy_value>own_value+400+loss*.4 and (enemy_strength>own_strength or len(enemy)>len(own)) else -35
    if code==WALL:
        if not v.opponent_turn or v.incoming_attacker_slot is None or v.battle_damage_resolved:return -10000
        attacker=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot and m.card),None)
        if attacker is None:return -30
        atk=attacker.card.attack
        target=next((m for m in v.own if m.slot==v.incoming_target_slot and m.card),None)
        if target is None:
            return 100 if atk>=v.life>atk//2 else 45 if atk>=1800 else -25
        defense=target.card.attack if target.in_attack else target.card.defense
        return 95 if atk>=defense and atk//2<defense else 45 if target.in_attack and atk>defense else -25
    return None


def maintain_wall(v):
    """Keep Wall only when the public board justifies its 2000 LP upkeep."""
    if v.life<=2000 or from_view(v).trap_negated:
        return False
    enemy=[m for m in v.opposing if m.face_up and m.card and not m.cannot_attack]
    if not enemy:
        return False
    originals=dict(v.original_attacks)
    # Current ATK may already be halved by Mirror Wall. Estimate the
    # unmodified threat conservatively from known printed and current ATK.
    threats=[max(m.card.attack,originals.get(m.card.code,m.card.attack)) for m in enemy]
    defenders=[m.card.attack if m.in_attack else m.card.defense for m in v.own if m.card]
    strongest=max(defenders,default=0)
    saved=sum(a-a//2 for a in threats if a>strongest)
    protected=any(a>defense>=a//2 and defense>=1400 for a in threats for defense in defenders)
    vulnerable=any(a//2>strongest for a in threats)
    if not defenders:
        return sum(threats)>=v.life and sum(a//2 for a in threats)<v.life-2000
    if vulnerable and v.life-2000<=sum(a//2 for a in threats if a//2>strongest):
        return False
    return (protected and v.life>=4000) or (saved>2000 and v.life-2000>sum(a//2 for a in threats if a//2>strongest))
