"""Defensive posture when attacks are currently blocked.

Only public continuous restrictions, current capabilities, and native
legal choices are used. A card that must first be set is not an out.
"""
from ai.early_rules import SWORDS, BACKROW_FLIPS, boosted, field_codes, is_flip, EXODIA, KURIBOH
from ai.floodgates import from_view, card_activation_state
from ai.backrow_removal import SINGLE_DESTRUCTION, MASS_DESTRUCTION, SET_ONLY

STEELCAGE=58775978
GRAVITY_BIND=85742772
MESSENGER=44656491
LEVEL_LIMIT=3136426


def public_locks(v):
    r=from_view(v)
    own=v.own_face_up_backrow if v.active_own_backrow is None else v.active_own_backrow
    opp=v.opposing_backrow if v.active_opposing_backrow is None else v.active_opposing_backrow
    types=dict(v.card_types)
    locks=[]
    for enemy,row in ((False,own),(True,opp)):
        for code in row:
            if code is None or code in v.disabled_floodgates:
                continue
            if (code in (SWORDS,STEELCAGE,MESSENGER,LEVEL_LIMIT) and r.spell_negated or
                    code==GRAVITY_BIND and r.trap_negated):
                continue
            if code==SWORDS and enemy or code in (STEELCAGE,GRAVITY_BIND,MESSENGER,LEVEL_LIMIT):
                locks.append((enemy,code))
    # Common public source reported by the core for every existing
    # monster. Other continuous restrictions are recognized for existing
    # bodies, but not assumed to affect a yet-unsummoned monster.
    rows={(enemy,slot):code for enemy,slot,code,face in v.backrow_slots if face}
    live=tuple(m for m in v.own if m.card and m.face_up)
    if live and all(m.cannot_attack for m in live):
        common=None
        for m in live:
            sources={(enemy,rows[(enemy,slot)]) for enemy,slot,victim in v.attack_lock_sources
                     if victim==m.slot and (enemy,slot) in rows and rows[(enemy,slot)] is not None}
            common=sources if common is None else common & sources
        for source in sorted(common or ()):
            if source not in locks:
                locks.append(source)
    return tuple(locks)


def applies(code,card):
    return code in (SWORDS,STEELCAGE) or code in (GRAVITY_BIND,LEVEL_LIMIT) and card.level>=4 or code==MESSENGER and card.attack>=1500


def immediate_unlock(v,ranked,locks):
    """Recognize currently legal removal, including old ready quick effects.
    Multiple independent locks must all be removable to restore attacks.
    """
    if v.attack_declarations_blocked:
        return False
    r=from_view(v)
    types=dict(v.card_types)
    left=list(locks)
    if not left:
        return False
    singles=[]
    for item in ranked:
        c=item.choice
        code=c.card.code if c.card else c.source_code
        if c.action=="reposition" and c.card and code in BACKROW_FLIPS and not r.monster_negated:
            m=next((m for m in v.own if m.slot==c.slot and not m.face_up and not m.disabled),None)
            if m:
                singles.append(lambda lock: lock[0] and bool(types.get(lock[1],4 if lock[1]==GRAVITY_BIND else 0)&4))
            continue
        if c.action not in ("activate","chain") or item.score<=-100000000 or card_activation_state(c,v):
            continue
        if code in MASS_DESTRUCTION:
            # Heavy Storm destroys both sides; Harpie's Feather Duster
            # and the other supported opponent-only sweeps do not.
            if code==19613556:
                return True
            left=[lock for lock in left if not lock[0]]
        elif code in SINGLE_DESTRUCTION and code not in SET_ONLY:
            if code==60082869:
                singles.append(lambda lock:lock[0])
            elif code!=37576645 or v.life>500:
                singles.append(lambda lock:True)
        elif types.get(code,0)&0x80000:
            left=[lock for lock in left if not (types.get(lock[1],0)&0x80000 and
                  (not lock[0] or v.classic_field_spells))]
        elif code==82732705 and not r.trap_negated: # Skill Drain is not a spell/trap unlock
            continue
        elif code==51452091 and not r.trap_prohibited: # Royal Decree
            left=[lock for lock in left if not types.get(lock[1],4 if lock[1]==GRAVITY_BIND else 0)&4]
    # Ready set MST / Dust Tornado may be usable in the next chain window
    # even when the core has not offered it in this idle prompt.
    # Do not double-count the same physical card already offered.
    offered={(item.choice.origin_slot,item.choice.card.code if item.choice.card else item.choice.source_code)
             for item in ranked if item.choice.action in ("activate","chain") and item.choice.origin_zone in (8,256)
             and not card_activation_state(item.choice,v)}
    ready_mst=sum(c.code==5318639 for c in v.ready_set_spells)
    ready_dust=v.ready_trap_codes.count(60082869)
    if not r.spell_negated and not r.spell_prohibited:
        for _ in range(max(0,ready_mst-sum(code==5318639 for _,code in offered))):
            singles.append(lambda lock:True)
    if not r.trap_negated and not r.trap_prohibited:
        for _ in range(max(0,ready_dust-sum(code==60082869 for _,code in offered))):
            singles.append(lambda lock:lock[0])
    # Match the most constrained single-removal effect first; try all
    # small combinations rather than count incompatible targets as outs.
    def cover(pending,available):
        if not pending:
            return True
        if not available:
            return False
        return any(test(pending[0]) and cover(pending[1:],available[:i]+available[i+1:])
                   for i,test in enumerate(available))
    return cover(left,singles)


def defense_preferences(v,ranked):
    if v.opponent_turn or v.battle_active:
        return {}
    locks=public_locks(v)
    permanent_turn=v.attack_declarations_blocked
    if not locks and not permanent_turn:
        return {}
    # Partial restrictions (e.g. Gravity Bind) are not a blanket reason
    # to abandon an otherwise usable offensive field.
    live=tuple(m for m in v.own if m.card and m.face_up)
    if (not permanent_turn and not any(code in (SWORDS,STEELCAGE) for _,code in locks)
            and any(not m.cannot_attack and not any(applies(code,m.card) for _,code in locks) for m in live)):
        return {}
    if immediate_unlock(v,ranked,locks):
        return {}
    def blocked(card,m=None):
        return permanent_turn or any(applies(code,card) for _,code in locks) or (
            m is not None and m.face_up and m.cannot_attack and bool(locks))
    result={}
    row={m.slot:m for m in v.own}
    # Reposition only when the exact native action exists.
    for i,item in enumerate(ranked):
        c=item.choice
        if c.action!="reposition" or c.opposing_target or c.slot not in row:
            continue
        m=row[c.slot]
        if not m.card or m.cannot_change_position or m.slot in v.position_locks or item.score<=-100000000:
            continue
        card=m.card if m.face_up else boosted(m.card,v)
        if card.defense<=card.attack or not blocked(card,m):
            continue
        if m.in_attack and m.face_up:
            result[i]=(max(item.score,160+card.defense/100),"protect_attacker_under_unanswered_lock")
        elif m.face_up or not is_flip(card,v):
            result[i]=(min(item.score,-10000),"keep_stronger_defense_under_attack_lock")
        elif card.code in BACKROW_FLIPS:
            # With no usable opposing Trap target, flipping only exposes
            # the body; worthwhile real FLIP resolutions remain allowed.
            from ai.early_rules import trap_master_targets
            if not trap_master_targets(v):
                result[i]=(min(item.score,-10000),"keep_stronger_defense_under_attack_lock")
    sets={}
    for i,item in enumerate(ranked):
        c=item.choice
        if c.action=="set_monster" and c.card and c.card.code!=KURIBOH and not(v.exodia_possible and c.card.code in EXODIA):
            sets.setdefault(c.card.code,[]).append(i)
    for i,item in enumerate(ranked):
        c=item.choice
        if c.action!="normal_summon" or not c.card or c.card.code not in sets or item.score<=-100000000:
            continue
        card=boosted(c.card,v)
        if card.defense<=card.attack or not blocked(card):
            continue
        # Do not override a specialist's material/alternate-win veto or
        # promote a strategically prohibited tribute set.
        eligible=[j for j in sets[c.card.code] if ranked[j].score>0 or
                  c.card.level<=4 and ranked[j].score>-100000000]
        if not eligible:
            continue
        for j in eligible:
            result[j]=(max(ranked[j].score,item.score+1,150+card.defense/100),"set_stronger_defense_under_attack_lock")
        result[i]=(min(item.score,-10000),"avoid_attack_summon_under_unanswered_lock")
    # Explicit native position choices, e.g. Monster Reborn.
    for i,item in enumerate(ranked):
        c=item.choice
        if c.action!="summon_attack" or not c.card or item.score<=-100000000:
            continue
        card=boosted(c.card,v)
        if card.defense<=card.attack or not blocked(card):
            continue
        for j,other in enumerate(ranked):
            if other.choice.action=="summon_defense" and other.choice.card and other.choice.card.code==c.card.code:
                result[i]=(min(item.score,-10000),"avoid_attack_position_under_unanswered_lock")
                result[j]=(max(other.score,item.score+1),"choose_stronger_defense_under_attack_lock")
    return result
