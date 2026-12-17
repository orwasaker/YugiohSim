"""Shared destruction-vs-negation policy, using only public board information.

Do not spend a removal effect solely on an already activated one-shot
Spell/Trap. A persistent card may need to remain on the field to resolve.
The native engine still decides legal targeting and actual resolution.
"""
from collections import Counter
from ai.card_strength import base_strength
from ai.observation import Card
from ai.floodgates import BACKROW_GATES, gate_removal_value, from_view

SINGLE_DESTRUCTION={5318639,60082869,37576645,17449108} # MST, Dust, Twister, Nobleman of Extermination
FACEUP_ONLY={37576645}
SET_ONLY={17449108}
MASS_DESTRUCTION={19613556,18144506,18144507,1224927}
# Continuous, Equip, Field and Pendulum cards require their field presence.
PERSISTENT_TYPE=0x20000|0x40000|0x80000|0x1000000
# Swords is a Normal Spell that remains on the field. Its current attack
# restriction ends when it leaves, though its initial reveal still resolves.
PERSISTENT_NORMAL={72302403}
SZONE=8
FZONE=256

def persistent(code,types):
    return code in BACKROW_GATES or code in PERSISTENT_NORMAL or bool(types.get(code,0)&PERSISTENT_TYPE)

def spent_chain_card(code,opposing,slot,v):
    """True only for a public one-shot Spell/Trap already on the chain."""
    if code is None or persistent(code,dict(v.card_types)):return False
    if not dict(v.card_types).get(code,0)&6:return False
    if v.chain_sources:
        return any(enemy==opposing and zone in (SZONE,FZONE) and index==slot and source==code
                   for enemy,zone,index,source in v.chain_sources)
    # Backward compatibility for observations lacking exact slot telemetry.
    return (v.chain_code==code and v.chain_is_own!=opposing and
            v.chain_origin_zone in (0,SZONE,FZONE))

def records(v):
    if v.backrow_slots:return v.backrow_slots
    # Old logs/tests without positions still provide identity and face state.
    own=Counter(v.own_face_up_backrow)
    result=[]
    for slot,code in enumerate(v.own_backrow):
        face=own[code]>0
        if face:own[code]-=1
        result.append((False,slot,code,face))
    result.extend((True,slot,code,code is not None) for slot,code in enumerate(v.opposing_backrow))
    return tuple(result)

def worthwhile_opposing_backrow(v):
    return sum(enemy and not (face and spent_chain_card(code,True,slot,v))
               for enemy,slot,code,face in records(v))

def target_value(removal,opposing,slot,code,face,v):
    if (opposing,slot) in v.reserved_backrow_targets:return -10000
    if removal in SET_ONLY and face:return -10000
    if opposing and face and code==65169794 and v.life<=500:return -10000
    if removal in FACEUP_ONLY and not face:return -10000
    if face and spent_chain_card(code,opposing,slot,v):return -10000
    # A non-message occupying the fifth zone is the final obstacle to
    # a live Destiny Board win. Never target a letter or Board itself.
    if not opposing and 0<=slot<5 and code is not None:
        from ai.kaiba_destiny import own_board_progress, occupied, PIECES
        if code not in PIECES and own_board_progress(v)==4 and occupied(v)>=5:
            return 500

    if face and opposing and code in SINGLE_MONSTER_LOCKS:
        if circle_unlock_value(v,slot,code)>0:
            return circle_unlock_value(v,slot,code)
        return -10000
    if face and opposing and code is not None:
        from ai.kaiba_destiny import enemy_board_priority
        destiny=enemy_board_priority(v,slot,code)
        if destiny is not None:return destiny
        urgent=max(urgent_public_backrow(code,v,removal,slot),urgent_equip_target(code,v))
        if urgent:return urgent
    if face and code is not None and code in BACKROW_GATES:
        value=gate_removal_value(code,v,removal,opposing)
        if value is not None:return value if value>0 else -10000
    if face and opposing and code in (45986603,70828912):
        # A live Snatch returns our monster; Premature destroys the revived
        # monster. Prioritize a real board swing over marginal lock removal.
        links=[(enemy,idx) for source,enemy,idx,ec in v.equip_links if source and ec==code]
        if links:
            bodies=[m for enemy,idx in links for m in (v.opposing if enemy else v.own) if m.slot==idx and m.card]
            if bodies:return 95+min(35,max(m.card.attack for m in bodies)/100)
        return 80
    if not opposing:
        # Our own Megamorph on a hostile monster can reverse from a
        # weakening effect into an offensive boost after the LP change.
        # Only the unambiguous public copy qualifies.
        if face and code==22046459 and sum(not e and f and k==code for e,_,k,f in records(v))==1:
            urgent=urgent_equip_target(code,v,source_enemy=False)
            if urgent>=100:return urgent
        # Own cards are not ordinary removal targets. An obstructing gate
        # or a now-harmful equip can be an exception.
        return -10000
    if not face:
        # Newly set opposing cards before older sets; identical unknown
        # sets use the native slot order, not their concealed identities.
        if removal in (5318639,60082869) and slot in v.opposing_newly_set_backrow_slots:
            return 75-slot*.01
        return 40-slot*.01
    if code is None:return 35
    if code==72302403 and v.battle_available and any(m.in_attack and m.card and not m.cannot_attack for m in v.own):
        return 90
    types=dict(v.card_types)
    # Removing a control/revival equip or a live permanent can have real
    # effect; a random set remains worth more than a disabled permanent.
    if code in (v.disabled_floodgates or ()):return 10
    return 40+base_strength(Card(code,0,0,0),types)*.35 if persistent(code,types) else 25

SNATCH=45986603
PREMATURE=70828912
HEAVY_STORM=19613556
DUSTERS={18144506,18144507}
from ai.monster_value_policy import SINGLE_MONSTER_LOCKS, SHADOW_SPELL, valuable_monster

# Public continuous attack taxes and protection equips. A face-down
# card's possible identity is never used to justify these exceptions.
TOLL=82003859
ATTACK_TAXES={TOLL,16762927}
BATTLE_SHIELDS={21175632,64801562}
CHAIN_ENERGY=79323590
WAVE_MOTION=38992735
ROYAL_DECREE=51452091

def urgent_public_backrow(code,v,removal,slot=None):
    """Recognize actual public obstacles."""
    from ai.attack_lock_policy import public_locks, applies
    from ai.early_rules import normal_monster, is_flip, boosted, KURIBOH, EXODIA
    r=from_view(v)
    active=v.opposing_backrow if v.active_opposing_backrow is None else v.active_opposing_backrow
    if code not in active or code in v.disabled_floodgates:return 0
    typ=dict(v.card_types).get(code,0)
    if typ&2 and r.spell_negated or typ&4 and r.trap_negated and code!=ROYAL_DECREE:return 0
    attackers=tuple(m.card for m in v.own if m.card and m.face_up and m.card.attack>0)
    if v.normal_available and len(v.own)<5:
        attackers+=tuple(boosted(c,v) for c in v.hand if normal_monster(c,v) and c.level<=4
                         and not is_flip(c,v) and c.code!=KURIBOH and not(v.exodia_possible and c.code in EXODIA))
    if code==WAVE_MOTION and not r.spell_negated:
        return 200 if any(enemy and (slot is None or slot==i) and
                      (n+(0 if v.opponent_turn else 1))*1000>=v.life
                      for enemy,i,n in v.wave_motion_turns) else 0
    if code==CHAIN_ENERGY and not r.spell_negated:
        playable=[c for c in v.hand if c.code!=removal and (dict(v.card_types).get(c.code,0)&6 or
                   v.normal_available and normal_monster(c,v) and c.level<=4)]
        return 120 if playable else 0
    if code==ROYAL_DECREE:
        if removal==HEAVY_STORM:return 0
        traps=tuple(k for k in (*v.ready_trap_codes,*v.own_backrow)
                    if k!=ROYAL_DECREE and dict(v.card_types).get(k,0)&4)
        return 120 if traps and r.trap_negated and gate_removal_value(code,v,5318639,True)>35 else 0
    if code in ATTACK_TAXES and attackers and not r.spell_negated:return 120
    if any(enemy and k==code and any(applies(k,c) for c in attackers) for enemy,k in public_locks(v)):
        return 135
    if code in BACKROW_GATES and removal!=HEAVY_STORM:
        gain=gate_removal_value(code,v,removal,True)
        return gain if gain is not None and gain>=100 else 0
    return 0

def urgent_equip_target(code,v,source_enemy=True):
    """Single-target removal of a public wall created by active equips."""
    from ai.predictive import EQUIPS
    from ai.early_rules import beats, normal_monster, boosted, is_flip
    r=from_view(v)
    if r.spell_negated:return 0
    for source,target,i,k in v.equip_links:
        if source!=source_enemy or not target or k!=code:continue
        m=next((m for m in v.opposing if m.slot==i and m.card and m.face_up),None)
        if not m:continue
        own=tuple(a.card.attack for a in v.own if a.card and a.face_up and a.in_attack and not a.cannot_attack)
        if v.normal_available and len(v.own)<5:
            own+=tuple(boosted(c,v).attack for c in v.hand if normal_monster(c,v) and c.level<=4 and not is_flip(c,v))
        if any(beats(atk,m) for atk in own):continue
        if m.battle_protection and code in BATTLE_SHIELDS and any(atk>(m.card.attack if m.in_attack else m.card.defense) for atk in own):
            return 135
        if code in EQUIPS and m.in_attack and not m.battle_protection:
            boost=EQUIPS[code]
            if code==22046459:
                lower=v.opposing_life<v.life if source_enemy else v.life<v.opposing_life
                boost=dict(v.original_attacks).get(m.card.code,m.card.attack//2) if lower else 0
            if m.card.code==93013676 and not m.disabled and not r.monster_negated:boost+=500
            if boost>0 and any(atk>m.card.attack-boost for atk in own):
                return 125+min(20,boost/100)
            total=sum(EQUIPS.get(ec,0) for src,t,j,ec in v.equip_links if src==source_enemy and t and j==i)
            if boost>0 and any(atk>m.card.attack-total for atk in own):
                return 100+min(15,boost/100)
            # Even without an attacker, remove a genuine offensive boost.
            # Do not require that one MST makes the enemy beatable.
            if boost>=500 and not m.cannot_attack and m.card.attack>=1900:
                from dataclasses import replace
                from ai.early_rules import projected_incoming
                weakened=replace(m,card=replace(m.card,attack=max(0,m.card.attack-boost)))
                future=replace(v,opposing=tuple(weakened if t.slot==i else t for t in v.opposing))
                before=projected_incoming(v)
                after=projected_incoming(future)
                if before>=v.life>after:return 160+min(30,boost/100)
                if before-after>=500 or m.card.attack>max(own,default=0):
                    return 100+min(25,boost/100)
    return 0

def sweep_counts(v,code,choice=None):
    """Count actual other cards destroyed, excluding the resolving spell."""
    own=enemy=0
    skipped=False
    for opposing,slot,k,face in records(v):
        if face and spent_chain_card(k,opposing,slot,v):
            continue
        if opposing:
            enemy+=1
        else:
            if choice is not None:
                if choice.origin_zone in (SZONE,FZONE) and choice.origin_slot==slot:
                    continue
            elif not skipped and k==code and not face and not any(c.code==code for c in v.hand):
                skipped=True
                continue
            own+=1
    return own,enemy

def own_live_snatch(v):
    # The equip link, not an assumed future steal, protects this card.
    return any(not source and not target and k==SNATCH
               for source,target,_,k in v.equip_links)

def circle_unlock_value(v,slot,code):
    """Removing a one-monster lock is worthwhile only for a valuable body."""
    if from_view(v).trap_negated or code in v.disabled_floodgates:
        return 0
    active=v.opposing_backrow if v.active_opposing_backrow is None else v.active_opposing_backrow
    if code not in active:return 0
    # A single targeted removal can unlock a known direct win.
    if worthwhile_opposing_backrow(v)==1 and circle_sweep_lethal(v):
        return 160
    victims={target for enemy,i,target in v.attack_lock_sources if enemy and i==slot}
    bodies=[m for m in v.own if m.slot in victims and m.card and m.face_up]
    worth=[m for m in bodies if valuable_monster(m,m.card.attack+(700 if code==SHADOW_SPELL else 0))]
    if not worth:return 0
    return 100+min(30,max(m.card.attack+(700 if code==SHADOW_SPELL else 0) for m in worth)/200)


def circle_sweep_lethal(v,choice=None):
    """Conservative immediate win unlocked by removing only enemy Circles.

    Do not invent a future summon, an unknown defender's statistics, or
    the effect of sacrificing our own active backrow. An observed lock
    must belong to a Circle being destroyed. Other attack restrictions
    remain in force. Only override the card-economy rule when a direct
    attack sequence on the now-empty backrow and field is sufficient.
    """
    if (v.opponent_turn or v.main_phase_2 or not v.battle_available
            or v.battle_active or v.opposing or v.attack_declarations_blocked
            or v.opposing_battle_protected or v.equip_links or v.stolen_slots):
        return False
    row=records(v)
    if any(not enemy and face and not (choice is not None
           and choice.origin_zone in (SZONE,FZONE) and choice.origin_slot==slot)
           for enemy,slot,k,face in row):
        return False
    sources={(enemy,slot):k for enemy,slot,k,face in row if face}
    if not any(enemy and k in SINGLE_MONSTER_LOCKS for (enemy,slot),k in sources.items()):
        return False
    def freed(m):
        locks=[sources.get((enemy,slot)) if enemy else None
               for enemy,slot,target in v.attack_lock_sources if target==m.slot]
        return bool(locks) and all(k in SINGLE_MONSTER_LOCKS for k in locks)
    attackers=[m for m in v.own if m.card and m.face_up and m.in_attack
               and not m.cannot_direct_attack]
    before=sum(m.card.attack for m in attackers if not m.cannot_attack)
    after=sum(m.card.attack+700*sum(sources.get((enemy,slot))==SHADOW_SPELL
                for enemy,slot,target in v.attack_lock_sources if enemy and target==m.slot)
              for m in attackers if not m.cannot_attack or freed(m))
    return before<v.opposing_life<=after


def circle_sweep_cost_veto(code,v,choice=None):
    """Preserve removal when the only targets are low-value single-body locks."""
    if code not in DUSTERS|{HEAVY_STORM}:
        return False
    own,enemy=sweep_counts(v,code,choice)
    opposing=[(slot,k,face) for e,slot,k,face in records(v)
              if e and not (face and spent_chain_card(k,True,slot,v))]
    if not opposing or not all(face and k in SINGLE_MONSTER_LOCKS for _,k,face in opposing):
        return False
    if circle_sweep_lethal(v,choice):
        return False
    if code==HEAVY_STORM and own and enemy-own<2:
        return True
    return not any(circle_unlock_value(v,slot,k)>0 for slot,k,_ in opposing)


def critical_sweep_value(code,v,choice=None):
    """Net S/T advantage, with specific public tactical exceptions.

    Heavy Storm normally needs two more opposing cards than own cards
    (the spell itself costs one). Never destroy our live Snatch just for
    card count. A real attack lock/tax or decisive opposing equip can
    justify the exception. Duster remains a one-sided wipe.
    """
    if code not in DUSTERS|{HEAVY_STORM}:
        return None
    from ai.consequences import wipe_damage
    if wipe_damage(code,v)>=v.life:return -10000
    r=from_view(v)
    if r.spell_negated or r.spell_prohibited:
        return -10000
    from ai.predictive import EQUIPS
    from ai.early_rules import boosted, normal_monster, is_flip, KURIBOH, EXODIA, beats
    from ai.attack_lock_policy import public_locks, applies
    storm=code==HEAVY_STORM
    own,enemy=sweep_counts(v,code,choice)
    if not enemy:return -10000
    if circle_sweep_cost_veto(code,v,choice):return -10000
    circle_lethal=any(e and face and k in SINGLE_MONSTER_LOCKS for e,_,k,face in records(v)) and circle_sweep_lethal(v,choice)
    from ai.kaiba_destiny import own_board_progress, enemy_board_progress, board_present, combo_possible
    own_destiny=own_board_progress(v) or int(board_present(v) and combo_possible(v))
    enemy_destiny=enemy_board_progress(v)
    # A one-sided wipe or a single target is sufficient to stop F.
    # Do not sacrifice a live own alternate win for an ordinary sweep.
    if storm and own_destiny and enemy_destiny<4:return -10000
    protected=storm and own_live_snatch(v)
    # Prefer the one-sided removal if already usable. Respect Anti-Spell
    # and actual ready-set status, not merely a copy somewhere in deck.
    if storm and own and not r.spell_delayed and any(c.code in DUSTERS for c in v.hand):
        return -10000
    if storm and own and any(c.code in DUSTERS for c in v.ready_set_spells):
        return -10000
    if enemy_destiny:
        if storm and own and enemy_destiny<4 and any(c.code in (5318639,60082869,37576645) for c in (*v.hand,*v.ready_set_spells)):
            return -10000
        return 1160+enemy_destiny*20
    active=v.opposing_backrow if v.active_opposing_backrow is None else v.active_opposing_backrow
    active=set(k for k in active if k is not None and k not in v.disabled_floodgates)
    types=dict(v.card_types)
    def live(k):
        return k in active and not (types.get(k,0)&4 and r.trap_negated or types.get(k,0)&2 and r.spell_negated)
    def delta(m,enemy_side,links):
        total=0
        mega=False
        for source,target,slot,k in links:
            if target!=enemy_side or slot!=m.slot:continue
            if k not in EQUIPS and k not in (68540058,68540059):continue
            if k in (68540058,68540059) and r.trap_negated:continue
            if k==22046459:
                if not mega:
                    original=dict(v.original_attacks).get(m.card.code,m.card.attack)
                    low=(v.opposing_life<v.life) if enemy_side else (v.life<v.opposing_life)
                    high=(v.opposing_life>v.life) if enemy_side else (v.life>v.opposing_life)
                    total+=original if low else -(original-original//2) if high else 0
                    mega=True
            else:
                total+=EQUIPS.get(k,300)
            if m.card.code==93013676 and not m.disabled and not r.monster_negated:
                total+=500
        return total
    links=tuple(v.equip_links)
    cleared=tuple(x for x in links if x[0] or storm)
    lost={slot for source,target,slot,k in cleared if not source and not target and k in (SNATCH,PREMATURE)}
    attackers=tuple(m for m in v.own if m.card and m.face_up and m.in_attack and m.slot not in lost)
    available_cards=tuple(m.card for m in attackers)
    if v.normal_available and len(v.own)<5:
        available_cards+=tuple(boosted(c,v) for c in v.hand if normal_monster(c,v) and c.level<=4
                               and not is_flip(c,v) and c.code!=KURIBOH and not(v.exodia_possible and c.code in EXODIA))
    # A relevant face-up lock/tax is a tactical exception, unlike ordinary
    # unknown sets. For native lock sources, public_locks knows common locks;
    # the explicit source list also covers individual blocked attackers.
    lock=any(e and live(k) and any(applies(k,c) for c in available_cards)
             for e,k in public_locks(v))
    row={(e,i):k for e,i,k,face in records(v) if face}
    lock=lock or any(source and live(row.get((source,slot))) and
                     row.get((source,slot)) not in SINGLE_MONSTER_LOCKS and
                     any(m.slot==target for m in attackers)
                     for source,slot,target in v.attack_lock_sources)
    # A single-monster Circle is not a blanket attack lock, and must not
    # supply the expensive Storm exception when other backrow is present.
    lock=lock or circle_lethal or ((not storm or not own) and any(
        e and face and k in SINGLE_MONSTER_LOCKS and circle_unlock_value(v,slot,k)>0
        for e,slot,k,face in records(v)))
    tax=bool(available_cards and any(live(k) for k in ATTACK_TAXES))
    # Preserve the single-Snatch/Premature removal correction. Enemy Snatch
    # returning a stronger body is a real improvement, even on a small row.
    control_gain=0
    own_control_loss=0
    for source,target,slot,k in cleared:
        if k not in (SNATCH,PREMATURE) or source!=target:continue
        m=next((m for m in (v.opposing if target else v.own) if m.slot==slot),None)
        if not m or not m.card:continue
        value=(4 if k==SNATCH else 2)+m.card.attack/1000
        if source:control_gain+=value
        else:own_control_loss+=value
    equip_break=False
    # Sum all removed boosts on a target. Two small equips may jointly
    # create the wall even if neither alone would make a difference.
    for m in v.opposing:
        if not m.card or not m.face_up:continue
        target_links=tuple(x for x in cleared if x[0] and x[1] and x[2]==m.slot)
        if not target_links:continue
        shield=m.battle_protection and any(k in BATTLE_SHIELDS for _,_,_,k in target_links)
        # Do not assume intrinsic protection disappears with an equip.
        if m.battle_protection and not shield:continue
        boost=delta(m,True,target_links)
        if not shield and (not m.in_attack or boost<=0):continue
        before= m.card.attack if m.in_attack else m.card.defense
        after=max(0,before-boost) if m.in_attack else before
        # A stronger retained attacker (or actual normal-summon option)
        # must be able to break the wall after our own equip losses.
        currently=any(a.card and a.face_up and a.in_attack and not a.cannot_attack and beats(a.card.attack,m,a.slot)
                      for a in v.own)
        # Compare the same legal normal development before AND after the
        # sweep. An ordinary available Battle Ox can beat equipped Sangan
        # without spending Storm or destroying our own backrow.
        if v.normal_available and len(v.own)<5:
            currently=currently or any(beats(boosted(c,v).attack,m) for c in v.hand
                if normal_monster(c,v) and c.level<=4 and not is_flip(c,v) and c.code!=KURIBOH
                and not(v.exodia_possible and c.code in EXODIA))
        surviving=max((max(0,a.card.attack-delta(a,False,cleared)) for a in attackers
                       if not a.cannot_attack and a.slot not in m.protected_against),default=0)
        if v.normal_available and len(v.own)<5:
            surviving=max(surviving,max((boosted(c,v).attack for c in v.hand if normal_monster(c,v)
                         and c.level<=4 and not is_flip(c,v) and c.code!=KURIBOH
                         and not(v.exodia_possible and c.code in EXODIA)),default=0))
        if not currently and surviving>after:
            equip_break=True
            break
    urgent=max((urgent_public_backrow(k,v,code,slot) for e,slot,k,face in records(v)
                if e and face and k not in SINGLE_MONSTER_LOCKS),default=0)
    tactical=lock or tax or equip_break or control_gain>own_control_loss or urgent>0
    if protected and not tactical:return -10000
    if tactical:return 1120+min(120,15*max(0,enemy-own if storm else enemy))+urgent/10
    if storm:
        return 1100+min(30,5*(enemy-own-2)) if enemy-own>=2 else -10000
    return 1110 if enemy>=2 else -10000

QUICK_REMOVAL={5318639,60082869}

def quick_removal_priority(choice,v):
    """Use a threatened removal now; otherwise snipe sets at enemy EP."""
    code=choice.card.code if choice.card else choice.source_code
    if code not in QUICK_REMOVAL:return None
    vals=[target_value(code,e,slot,k,face,v) for e,slot,k,face in records(v)
          if e or not (choice.origin_zone in (SZONE,FZONE) and choice.origin_slot==slot)]
    best=max(vals,default=-10000)
    if best<=0:return -10000
    threatened=choice.origin_zone in (SZONE,FZONE) and (
        choice.origin_slot in v.threatened_own_backrow_slots or
        any(enemy and k in MASS_DESTRUCTION for enemy,_,_,k in v.chain_sources))
    if threatened:return 1190+best/100
    # A set MST/Dust occupying the final zone can itself free that
    # zone before the next letter is placed. Use a valid opposing
    # target even when it is an older set.
    from ai.kaiba_destiny import occupied, own_board_progress
    if (v.opponent_turn and v.end_phase and choice.origin_zone==SZONE
            and occupied(v)>=5 and own_board_progress(v)>=3):
        return 1210+best/100
    if best>=100:return 1130+best/10
    if v.opponent_turn and v.end_phase and any(
            e and not face and slot in v.opposing_newly_set_backrow_slots and
            target_value(code,e,slot,k,face,v)>0 for e,slot,k,face in records(v)):
        return 950+best/10
    return -10000

def removal_activation_value(choice,v):
    code=choice.card.code if choice.card else choice.source_code
    if choice.action not in ("activate","chain"):return None
    if code not in SINGLE_DESTRUCTION|MASS_DESTRUCTION:return None
    if code in MASS_DESTRUCTION:
        critical=critical_sweep_value(code,v,choice)
        if critical is not None:return critical
        # Preserve the shared two-card wipe priority for actual useful
        # targets, not already-used one-shot cards.
        if worthwhile_opposing_backrow(v)==0:return -10000
        return None
    values=[]
    for enemy,slot,target,face in records(v):
        # Never destroy the removal card itself.
        if not enemy and choice.origin_zone in (SZONE,FZONE) and choice.origin_slot==slot:continue
        values.append(target_value(code,enemy,slot,target,face,v))
    best=max(values,default=-10000)
    if best<=0:return -10000
    # A legitimate target exists. This score is not a negation bonus.
    return best

def removal_target_value(choice,v):
    if choice.action not in ("effect_target","select_toggle","select_card") or choice.target_zone not in (SZONE,FZONE):
        return None
    if v.effect_code not in SINGLE_DESTRUCTION:return None
    code=choice.card.code if choice.card else None
    record=next(((k,face) for enemy,slot,k,face in records(v)
                 if enemy==choice.opposing_target and slot==choice.slot),None)
    face=record[1] if record is not None else None
    if record is not None:code=record[0]
    if face is None:
        face=code is not None and (choice.opposing_target or code in v.own_face_up_backrow)
    return target_value(v.effect_code,choice.opposing_target,choice.slot,code,face,v)
