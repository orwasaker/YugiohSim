"""Shared early-era tactical rules with bounded forward planning."""
from dataclasses import replace
from ai.decks.beatdown import score_choices as combat, ScoredChoice, capability_adjustments
from ai.decks.yugi_set1 import score_choices as yugi
from ai.early_rules import RULE_PILOTS, CARD_DESTRUCTION
from ai.early_defense import card_destruction_value
from ai.early_effects import effect_score, monster_value, hand_value
from ai.card_strength import hand_removal_score, ritual_search_bonus, base_strength
from ai.floodgates import card_activation_state, delayed_spell_value, from_view, gate_removal_target, gate_is_obstructing, BACKROW_GATES, SINGLE_GATE_REMOVAL, MONSTER_REMOVAL, IMPERIAL_ORDER, ROYAL_DECREE, ANTI_SPELL, SKILL_DRAIN
from ai.evaluation import strongest_attack, attack_power
from ai.mass_removal import mass_removal_priority
from ai.backrow_removal import removal_activation_value, removal_target_value
from ai.floodgates import floodgate_activation_value, gate_removal_value, sweep_relocks_spells
from ai.predictive import plan, initial, evaluate, equip_transition, battle_choice_values, harmful_borrowed_flip, CHANGE_OF_HEART, HEAVY_STORM, MESMERIC_CONTROL, EQUIPS, REBORN, CONTROL, POLY, RITUAL, BOARD, MESSAGES, TRAPS, FLIPS, FUSIONS, material_sets, SOUL_EXCHANGE, FIELD_RESET_FLIPS, combat_value, projected_battle, GRAVEKEEPERS_SERVANT, attack_cost, battle_restricted, SWORDS, THREATENING_ROAR, HAND_DISRUPTION, disruption_allowed

SEARCHERS={26202165,78010363,83011277,83011278,95178994,23401839,57617178}
RECOVERY={31560081,28933734}
REMOVAL={71044499,17449108,60082869,79759861,5318639,18144506,18144507,19613556}
NEGATION={77414722,3819470}
HAND_CONTROL={44763025,17375316,42829885}
FUSION_MATERIALS=set(x for r in FUSIONS.values() for x in r)|{50259460}
WABOKU=12607053
NEGATE_ATTACK=14315573
BIND={18807108,18807109}
METALMORPH={68540058,68540059}
DEFENSE={WABOKU,NEGATE_ATTACK,THREATENING_ROAR}|BIND|METALMORPH
MORPHING_JAR=33508719
BACKROW_CLEAR={19613556,18144506,18144507,1224927}
SINGLE_BACKROW={60082869,5318639}

def utility(card,view,profile):
    if not card:return 10
    score=hand_value(card,view)
    typ=dict(view.card_types).get(card.code,0)
    if typ&6:score=max(score,35)
    if card.code in REBORN|CONTROL|REMOVAL|HAND_CONTROL:score=max(score,65)
    if profile in ("kaiba_fusion","kaiba_blueeyes","kaiba_gensaku"):
        score+=fusion_opportunity(card,view)
    if profile=="kaiba_jj" and card.code in {64631466,RITUAL,23401839,57617178}:score+=45
    if profile=="kaiba_j" and card.code in MESSAGES|{BOARD}:score+=60
    if profile=="kaiba_equip" and card.code in set(EQUIPS)|{93013676}:score+=25
    return score

def fusion_opportunity(card,view,acquiring=False):
    if card.code not in FUSION_MATERIALS|{POLY}:
        return 0
    state=initial(view)
    if acquiring or card not in view.hand:
        state=replace(state,hand=state.hand+(card,))
    if not any(c.code==POLY for c in state.hand):
        return 0
    for fusion in state.extra:
        recipe=FUSIONS.get(fusion.code)
        if recipe and any(card.code==POLY or any(item[2]==card for item in group)
                          for group in material_sets(state,recipe)):
            return 25
    return 0

def search_value(card,v,profile):
    score=utility(card,v,profile)+ritual_search_bonus(card,v.hand)
    if profile in ("kaiba_fusion","kaiba_blueeyes","kaiba_gensaku"):
        score+=fusion_opportunity(card,v,acquiring=True)-fusion_opportunity(card,v)
    threat=strongest_attack(v.opposing)
    own=strongest_attack(v.own)
    if card.code==34124316 and len(v.opposing)>=2 and len(v.opposing)>len(v.own) and threat>own:
        score+=65+10*(len(v.opposing)-len(v.own))
    if card.code==54652250 and v.opposing and threat>own:
        score+=30
    if card.level<=4 and card.code not in FLIPS and v.normal_available and card.attack>threat:
        score+=12
    return score

def recovery_value(card,v,profile):
    """Value recovering an option in the current public game state."""
    code=card.code
    score=utility(card,v,profile)-12*sum(h.code==code for h in v.hand)
    servants=v.opposing_backrow.count(GRAVEKEEPERS_SERVANT)
    threat=strongest_attack(v.opposing)
    own_power=attack_power(v.own)
    if code in BACKROW_CLEAR|SINGLE_BACKROW:
        count=len(v.opposing_backrow)
        score=35+25*(count if code in BACKROW_CLEAR else min(1,count))
        if code==HEAVY_STORM:
            score-=12*len(v.own_backrow)
        if servants and v.deck_count<=servants*max(1,len(v.own))+2:
            score+=65 if code in BACKROW_CLEAR else 40
        if not count:score-=25
    elif code in CONTROL:
        if not v.opposing or len(v.own)>=5:
            score=20
        else:
            score+=25
            if v.battle_available and len(v.opposing)==1 and own_power+threat>=v.opposing_life:
                score+=50
    elif code in REBORN:
        targets=revival_candidates(v,code)
        score=30 if len(v.own)>=5 or not targets else max(30,min(115,max(revival_value(m,v) for m in targets)))
    elif code==12580477:
        score=40+20*len(v.opposing)+(20 if threat>strongest_attack(v.own) else 0)
    elif code in {55144522,79571449}:
        need=2 if code==55144522 else 3
        score=100 if v.deck_count>need else -100
    elif code in DEFENSE:
        score=45+(30 if attack_power(v.opposing)>own_power else 0)
        if code in METALMORPH and not any(m.card and m.face_up for m in v.own):
            score-=25
    return score


def morphing_jar_value(v,profile):
    from ai.early_rules import morphing_jar_priority
    value = morphing_jar_priority(v, mill=profile == "kaiba_deck")
    return value / 8 if 0 < value <= 980 else value


def current_battle(v):
    if v.opponent_turn:
        attacker=next((m for m in v.opposing if m.slot==v.incoming_attacker_slot),None)
        defender=next((m for m in v.own if m.slot==v.incoming_target_slot),None)
    else:
        attacker=next((m for m in v.own if m.slot==v.own_attacker_slot),None)
        defender=next((m for m in v.opposing if m.slot==v.own_attack_target_slot),None)
    return attacker,defender


def metalmorph_value(v,target):
    if not target or not target.card or not target.face_up:
        return -10000
    attacker,defender=current_battle(v)
    if not attacker or not attacker.card:return -50
    if v.opponent_turn and defender and defender.slot==target.slot:
        before=target.card.attack if target.in_attack else target.card.defense
        enemy=attacker.card.attack
        after=before+300
        # Save a monster, win combat, reflect damage, or avoid lethal.
        if enemy>=before and after>enemy:return 95
        if enemy>before and after==enemy and not target.in_attack:return 80
        if target.in_attack and enemy>before and after==enemy:return 60
        if target.in_attack and enemy-before>=v.life and enemy-after<v.life:return 110
    elif not v.opponent_turn and attacker.slot==target.slot:
        before=target.card.attack
        if defender and defender.card:
            defense=defender.card.attack if defender.in_attack else defender.card.defense
            after=before+300+max(0,defender.card.attack)//2
            if before<=defense<after:return 95
            if defender.in_attack and after-defense>=v.opposing_life>max(0,before-defense):return 150
        elif not defender and before+300>=v.opposing_life>before:
            return 150
    return -25


def defense_value(code,v):
    if not v.battle_active:return -50
    attacker,defender=current_battle(v)
    if code in METALMORPH:
        return max((metalmorph_value(v,m) for m in v.own),default=-10000)
    if not v.opponent_turn or not attacker or not attacker.card:return -25
    attack=attacker.card.attack
    if defender is None:
        damage=attack
        loss=False
    elif defender.card:
        value=defender.card.attack if defender.in_attack else defender.card.defense
        damage=max(0,attack-value) if defender.in_attack else 0
        loss=attack>value or (defender.in_attack and attack==value and attack>0)
    else:
        damage=0
        loss=True
    if damage>=v.life:return 120
    if loss:return 75
    if damage>=700:return 55+min(25,damage/200)
    return -25


def reset_flip_value(card,v,slot):
    # Board resets are comeback tools, not extra attackers.
    friendly=tuple(m for m in v.own if m.slot!=slot)
    own_value=sum(combat_value(m) for m in friendly)
    enemy_value=sum(combat_value(m) for m in v.opposing)
    if not v.opposing or (v.battle_available and projected_battle(initial(v)).enemy_life<=0):
        return -10000
    if enemy_value>own_value+1.5 or (attack_power(v.opposing)>=v.life and strongest_attack(v.opposing)>strongest_attack(friendly)):
        return 75+min(35,10*(enemy_value-own_value))
    return -10000

def revival_value(card,v):
    threat=strongest_attack(v.opposing)
    if not v.opposing and v.battle_available and attack_power(v.own)+card.attack>=v.opposing_life:
        return 12000
    if card.attack>=1500 or card.defense>=1800 or (threat>0 and card.attack>threat):
        return 65+max(card.attack,card.defense*.85)/100
    from ai.early_rules import revival_tribute_followup
    if revival_tribute_followup(v,card):
        return 55
    if not v.own and v.opposing and attack_power(v.opposing)>=v.life:
        return 48
    return -1000

def revival_candidates(v,code):
    types=dict(v.card_types)
    grave=v.own_grave if code==70828912 else v.own_grave+v.opposing_grave
    return tuple(c for c in grave if types.get(c.code,0)&1)

def soul_exchange_followups(v):
    """Conservative prerequisite check: one opposing tribute, no extra Normal Summon."""
    if not v.normal_available or not v.opposing or v.extra_tribute_slots:
        return ()
    types=dict(v.card_types)
    # Ordinary Normal Summonable Main Deck monsters; exclude Ritual, Fusion,
    # Synchro, Xyz, Link and Special-Summon-only types.
    excluded=0x40|0x80|0x2000|0x800000|0x4000000|0x2000000
    return tuple(c for c in v.hand if c.level>4
                 and types.get(c.code,0)&1 and not types.get(c.code,0)&excluded
                 and len(v.own)+1 >= (2 if c.level>=7 else 1))

def tactical(c,v,profile,mandatory):
    a=c.action; card=c.card; code=card.code if card else c.source_code
    from ai.ritual_policy import boss_ritual_value
    ritual=boss_ritual_value(c,v)
    if ritual is not None:return ritual
    from ai.seto_shadi_policy import value as seto_shadi_value
    seto_shadi=seto_shadi_value(c,v)
    if seto_shadi is not None:return seto_shadi
    if code==81777047 and a in ("activate","chain"):
        from ai.ishizu_marik_policy import value as field_value
        return field_value(c,v)
    from ai.lp_support import lp_support_value
    support=lp_support_value(c,v)
    if support is not None:return support
    from ai.water_field_policy import value as water_field_value
    water_value=water_field_value(c,v)
    if water_value is not None:return water_value
    from ai.machine_harpie_policy import value as machine_harpie_value
    special_value=machine_harpie_value(c,v)
    if special_value is not None:return special_value
    from ai.joey_pegasus_policy import value as joey_pegasus_value
    special_value=joey_pegasus_value(c,v)
    if special_value is not None:return special_value
    from ai.arkana_strings_policy import value as arkana_strings_value
    special_value=arkana_strings_value(c,v)
    if special_value is not None:return special_value
    from ai.odion_policy import value as odion_value
    special_value=odion_value(c,v)
    if special_value is not None:return special_value
    threat=strongest_attack(v.opposing); strength=strongest_attack(v.own)
    if a=="set_spell_trap":
        deferred=delayed_spell_value(card,v)
        if deferred is not None:return deferred
        if dict(v.card_types).get(code,0)&4 and from_view(v).trap_negated:return -40
        if code in MESSAGES:return -100
        if profile=="kaiba_j" and len(v.own_backrow)>=1 and code!=BOARD:return -40
        if code==BOARD:return 80 if not any(x==BOARD for x in v.own_backrow) else -80
        if code in TRAPS:return 28 if code not in v.own_backrow else 4
        return -25
    if a in ("activate","chain"):
        # Register Card Destruction before the generic scorer drops
        # unrecognized actions. The shared pass reuses the same policy.
        if code==CARD_DESTRUCTION and a=="activate":
            return card_destruction_value(v,c) if not v.opponent_turn else -10000
        if code in SEARCHERS|RECOVERY:return 80
        if code in FLIPS:return 90 if mandatory or v.opposing or code in RECOVERY else 10
        if code==31786629:return 75
        if code==64631466:
            return 85 if v.opposing and len(v.own_backrow)<5 and any(m.card and m.card.code==code and m.absorbed_card<0 and not m.disabled for m in v.own) else -10000
        if code in {81480460,81480461,54912977}:return 65 if v.opposing or code==54912977 else -10
        if code in NEGATION:
            if v.chain_is_own:return -10000
            relevant=(code==77414722 and dict(v.card_types).get(v.chain_code,0)&2) or (code==3819470 and dict(v.card_types).get(v.chain_code,0)&4)
            return 65 if relevant and v.chain_code in REMOVAL|CONTROL|REBORN|{12580477,83555666,94212438} else -20
        if code==THREATENING_ROAR:
            # It does not negate an attack already declared.
            if not v.opponent_turn:return -100
            attackers=[m for m in v.opposing if m.face_up and m.in_attack and m.card and
                       not m.cannot_attack and m.slot!=v.incoming_attacker_slot]
            pressure=sum(m.card.attack for m in attackers)
            return 80 if pressure>=v.life or (pressure>=2000 and threat>=strength) else -30
        if code in DEFENSE:return defense_value(code,v)
        if code==BOARD:return 90 if len(v.own_backrow)<=1 else -30
        if code in MESSAGES:return 90 if BOARD in v.own_face_up_backrow else -100
        if code==3027001:return 60 if BOARD in v.own_face_up_backrow or v.chain_code in REMOVAL else -20
        if code in BACKROW_GATES:return floodgate_activation_value(code,v)
        if code==88279736:return 45 if strength>=1500 and v.opposing_hand_count else -10
        if code==16762927:return 35 if profile=="kaiba_deck" else 10
        if code==57728570:return 50 if threat>=1500 else -20
        if code==83555666:return 120 if threat>=v.opposing_life and v.life>threat else 35 if threat>strength and v.life>threat+800 else -30
        if code in HAND_CONTROL:
            if not disruption_allowed(initial(v),code):return -10000
            # Free targeted disruption remains useful even at low LP.
            return 45+8*min(3,v.opposing_hand_count)
        if code in REMOVAL:
            if code in BACKROW_CLEAR|SINGLE_BACKROW and SWORDS in v.opposing_backrow and (v.battle_available or (v.battle_active and not v.opponent_turn)) and not v.attack_declarations_blocked and not v.opposing_battle_protected and (any(m.card and m.card.attack>1000 for m in v.own) or (v.normal_available and any(h.level<=4 and h.attack>1000 for h in v.hand))):
                return 90
            if code==71044499:return 55 if any(not m.face_up for m in v.opposing) else -30
            if code in SINGLE_GATE_REMOVAL:
                gates=from_view(v).active
                if any(gate_is_obstructing(g,v) for g in gates&BACKROW_GATES):
                    return 95
                return 45 if v.opposing_backrow else -40
            if code in {17449108,18144506,18144507,19613556}:return 45 if v.opposing_backrow else -40
            return 55 if threat>strength else -15
        if code in EQUIPS:return 35 if any(m.face_up and m.card and not m.cannot_attack for m in v.own) else -35
        if code==98239899: # The Shallow Grave: both players revive face-down.
            types=dict(v.card_types)
            own=[x for x in v.own_grave if types.get(x.code,0)&1]
            enemy=[x for x in v.opposing_grave if types.get(x.code,0)&1]
            if not own or not enemy or len(v.own)>=5 or len(v.opposing)>=5:return -1000
            best=max(max(x.attack,x.defense) for x in own)
            opposing=max(max(x.attack,x.defense) for x in enemy)
            return 65+(best-opposing)/100+(25 if not v.own else 0)
        if code in REBORN:
            if len(v.own)>=5:return -1000
            return max((revival_value(c,v) for c in revival_candidates(v,code)),default=-1000)
        if code in CONTROL:return 60 if len(v.own)<5 else -50
        if code==RITUAL:
            if not any(not m.effect_target_restricted for m in v.opposing) or from_view(v).monster_negated:return -10000
            return 20
        if code==POLY:return 20
        if code==MESMERIC_CONTROL:
            from ai.kaiba_original import mesmeric_rank
            return mesmeric_rank(v)
        if code==25880422:
            # Merely rotating a monster does not stop its next-turn attacks.
            # Use Block Attack to win a battle we otherwise couldn't, or
            # against a genuinely persistent position lock.
            targets=[m for m in v.opposing if m.face_up and m.in_attack and m.card]
            if v.battle_available and any(m.card.attack>=a.card.attack>m.card.defense
                     for m in targets for a in v.own if a.card and a.face_up and a.in_attack and not a.cannot_attack):
                return 65
            if any(m.cannot_change_position and m.card.attack>max(strength,1500) for m in targets):
                return 35
            return -100
        if code==SOUL_EXCHANGE:
            followups=soul_exchange_followups(v)
            if not followups:return -1000
            return 65+max(c.attack for c in followups)/100
        if code==70368879:return 25 if v.deck_count>1 else -100
    if a in ("normal_summon","set_monster","reposition") and card:
        if code in FLIPS:
            if a=="normal_summon":return -100
            if a=="set_monster":return 40 if code in RECOVERY and v.own_grave or code==81843628 and profile=="kaiba_deck" or v.opposing else 25
            if a=="reposition" and any(m.slot==c.slot and not m.face_up for m in v.own):return 55
        if a=="normal_summon" and code==93013676 and any(x.code in EQUIPS for x in v.hand):return 65
    if a in ("summon_attack","summon_defense") and card and card.code==64631466:
        from ai.ritual_policy import prefer_attack
        return 100 if (a=="summon_attack")==prefer_attack(v.life,v.opposing) else 0
    if a in ("equip_target","effect_target","select_toggle","select_card") and v.effect_code==64631466 and c.target_zone==4:
        from ai.ritual_policy import absorption_rank
        target=next((m for m in v.opposing if m.slot==c.slot),None) if c.opposing_target else None
        return absorption_rank(target,v.original_attacks,v.original_defenses)
    if a=="equip_target" and card:
        if v.effect_code in CONTROL:
            return 100+monster_value(card) if c.opposing_target else -10000
        if v.effect_code in METALMORPH:
            if c.opposing_target:return -10000
            target=next((m for m in v.own if m.slot==c.slot),None)
            return metalmorph_value(v,target)+card.attack/1000
        if v.effect_code in EQUIPS:
            state=initial(v)
            row=state.opp if c.opposing_target else state.own
            target=next((m for m in row if m.slot==c.slot and m.card),None)
            if target:
                child=equip_transition(state,v.effect_code,target,c.opposing_target)
                changed=next(m for m in (child.opp if c.opposing_target else child.own) if m.slot==target.slot)
                if c.opposing_target and changed.card.attack>=target.card.attack:
                    return -10000
                return 20*(evaluate(child,profile)-evaluate(state,profile))
        return (-80 if c.opposing_target else 40)+card.attack/100+(25 if code==93013676 else 0)
    if a in ("opponent_hand_target","hand_to_deck_target") and c.opposing_target:
        return hand_removal_score(card,v.known_opposing_hand,dict(v.card_types),len(v.hand))
    if a=="search_card" and card:
        return search_value(card,v,profile)
    if a=="grave_target" and card:
        if v.effect_code in RECOVERY:return recovery_value(card,v,profile)
        if v.effect_code in REBORN:
            return revival_value(card,v)+max(card.attack,card.defense*.85)/120
        return utility(card,v,profile)+card.attack/120
    if a in ("effect_target","select_toggle") and c.target_zone in (4,8):
        if v.effect_code==25880422:
            if not c.opposing_target or card is None:return -10000
            target=next((m for m in v.opposing if m.slot==c.slot),None)
            if not target:return -10000
            benefit=max((a.card.attack-card.defense for a in v.own if a.card and a.face_up and a.in_attack and not a.cannot_attack
                         and card.attack>=a.card.attack>card.defense),default=0)
            return 70+benefit/50 if v.battle_available and benefit>0 else 35 if target.cannot_change_position else -50
        if card and c.target_zone==4:
            gate_value=gate_removal_value(card.code,v,v.effect_code,c.opposing_target)
            if gate_value is not None:
                return max(-1000,min(160,(50+monster_value(card) if c.opposing_target else 0)+gate_value-35))
        if v.effect_code in BIND and c.opposing_target:
            return 1000 if c.slot==v.incoming_attacker_slot else monster_value(card)
        if v.effect_code in METALMORPH:
            return -10000 if c.opposing_target else metalmorph_value(v,next((m for m in v.own if m.slot==c.slot),None))
        if v.effect_code in RECOVERY and card:return recovery_value(card,v,profile)
        if v.effect_code in SEARCHERS:return utility(card,v,profile)
        if c.opposing_target:return 50+monster_value(card)
        return -utility(card,v,profile)
    if a=="tribute" and c.opposing_target:
        return 100+max(card.attack,card.defense)/100 if card else 115
    if a in ("select_toggle","tribute","discard") and not c.opposing_target:
        return -utility(card,v,profile)+(100 if c.slot in v.stolen_slots+v.equipped_control_slots and a=="tribute" else 0)
    if a=="main_phase_2":return 0.1
    if a=="finish_selection":return 100
    if a=="unselect_toggle":return -100
    if a=="yes":return 30 if c.source_code in SEARCHERS|RECOVERY|FLIPS else (10 if mandatory else -5)
    if a=="no":return 0
    return None

def conserve_single_defender_wipe(c,v):
    # MP2 offers no immediate attack payoff from destroying a lone wall.
    if not v.main_phase_2 or c.action!="activate" or len(v.opposing)!=1:
        return False
    code=c.card.code if c.card else c.source_code
    if code==12580477:
        from ai.early_rules import conserve_raigeki_mp2
        return conserve_raigeki_mp2(v)
    if code not in {53129443,69162969,14532163}:return False
    # Lightning Storm has a separate backrow-removal mode.
    if code==14532163 and v.opposing_backrow:return False
    target=v.opposing[0]
    return not target.in_attack and (target.card is None or
            target.card.attack<=max(1500,strongest_attack(v.own)))


def preparation_priority(item,outcomes,predictions,view,battle_score):
    """Compare complete prepared attacks with the same baseline as BP.

    The ordinary battle score rewards attacking versus passing. Preparation
    gain already compares against the immediate-battle root, so those two
    raw score scales must not compete directly.
    """
    c=item.choice
    if c.action not in ("normal_summon","set_monster","reposition","activate"):
        return None
    if any(value<=-1000 for value in item.contributions.values()):
        return None
    if c.action=="activate" and item.score<=0:
        return None
    # Preparation is an optional bonus, not a way to turn an ordinary
    # defensive placement into a speculative attack financed by a wipe.
    # Real lethal is handled separately by the terminal lethal policy.
    if c.action=="set_monster":
        return None
    if c.action=="normal_summon" and c.card and (
            c.card.defense>=c.card.attack+500 and c.card.attack<1500):
        return None
    key=(c.action,c.card.code if c.card else c.source_code)
    now=outcomes.get(("battle_phase",0))
    later=outcomes.get(key)
    if not now or not later or now["lethal"] or later["lethal"]:
        return None
    if later.get("battle_restricted") or not later.get("battle_attacks"):
        return None
    if c.action=="normal_summon" and c.card and dict(view.card_types).get(c.card.code,0)&0x200000:
        # Do not let a speculative future plan override a flip monster's role.
        return None
    if later.get("resolution_boundary") or later.get("uncertain") and not now.get("uncertain"):
        return None
    if later["gain"]<=.2:return None
    # Activation-specific opportunity costs remain authoritative. Do not
    # spend a card just because unrelated follow-ups are attractive.
    if c.action=="activate" and key in predictions:
        minimum=.65 if key[1] in REBORN else 1.0 if key[1]==POLY else 0
        if predictions[key]<=minimum:return None
    extra_damage=now["remaining_lp"]-later["remaining_lp"]
    extra_risk=now["own_lp"]-later["own_lp"]
    battle_improvement=later.get("battle_value",0)-now.get("battle_value",0)
    # A marginal chip attack is not a reason to grant a large priority
    # bonus to a multi-card sequence. A real board swing can still qualify.
    if extra_damage<1000 and battle_improvement<.8:return None
    if extra_risk>0 and extra_damage<=extra_risk:return None
    # Prefer the better whole line while making a meaningful increase in
    # this turn's damage matter (the Judge Man / 3400 ATK Ox case).
    merit=later["gain"]+max(0,extra_damage)/3000-max(0,extra_risk)/1800
    # The advantage must beat the actual immediate-BP score even on
    # a crowded board. Keep it well below explicit lethal/wipe priority.
    # Smooth bounded, strictly increasing transform: no flat cap at 500.
    merit=max(0,merit)
    return max(300,battle_score+1)+200*merit/(8+merit)


def score_choices(view,choices,profile,planning=False,diagnostics=None,plan_intents=None):
    if profile == "kaiba_j":
        from ai.kaiba_destiny import score_choices as destiny
        return destiny(view,choices,plan_intents)
    if profile == "kaiba_inifu":
        from ai.kaiba_position import score_choices as position
        return position(view,choices,plan_intents)
    if profile == "kaiba_hand":
        from ai.kaiba_hand import score_choices as hand
        return hand(view,choices,plan_intents)
    if profile == "kaiba_gensaku":
        from ai.kaiba_original import score_choices as original
        return original(view,choices,plan_intents)
    if profile == "kaiba_fusion":
        from ai.kaiba_fusion import score_choices as fusion
        return fusion(view,choices,plan_intents)
    if profile == "kaiba_equip":
        from ai.kaiba_equip import score_choices as equip
        return equip(view,choices,plan_intents)
    if profile == "kaiba_dragon":
        from ai.kaiba_dragon import score_choices as dragon
        return dragon(view,choices,plan_intents)
    if profile == "kaiba_deck":
        from ai.kaiba_deck_destruction import score_choices as mill
        return mill(view,choices,plan_intents)
    if profile == "kaiba_blueeyes":
        from ai.kaiba_blueeyes import score_choices as blueeyes
        return blueeyes(view,choices,plan_intents)
    if profile in RULE_PILOTS:
        return yugi(view, choices, plan_intents=plan_intents)
    base={s.choice.index:s for s in combat(view,choices)}
    voluntary={"end_phase","battle_phase","main_phase_2","pass_chain","no","cancel_selection"}
    mandatory=not any(c.action in voluntary for c in choices)
    predictions=plan(view,choices,profile,diagnostics=diagnostics) if planning else {}
    outcomes=getattr(predictions,"outcomes",{})
    battle_values=battle_choice_values(view,choices) if any(c.action in ('battle_phase','attack','attack_target') for c in choices) else {}
    # The legal prompt enumerates the revealed hand, including duplicates.
    # This is more reliable than an earlier cached reveal.
    revealed=tuple(c.card for c in choices if c.opposing_target and
                   c.action in ("opponent_hand_target","hand_to_deck_target") and c.card is not None)
    result=[]
    for c in choices:
        parts=dict(base[c.index].contributions) if c.index in base else {}
        effect=effect_score(c,view)
        special=tactical(c,view,profile,mandatory)
        if effect is not None:parts={"shared_effect":effect}
        if special is not None:parts={"tactical":special}
        if c.opposing_target and c.action in ("opponent_hand_target","hand_to_deck_target"):
            parts={"opponent_hand_strength":hand_removal_score(c.card,revealed or view.known_opposing_hand,dict(view.card_types),len(view.hand))}
        if c.index in battle_values:
            parts={"battle_sequence":battle_values[c.index]}
        key=(c.action,c.card.code if c.card else c.source_code)
        if key in predictions:
            gain=predictions[key]
            if c.action=="activate":
                parts["predicted_sequence"]=max(-120,min(120,gain*24-2))
            else:
                parts["predicted_sequence"]=max(-120,min(160,gain*12))
        if c.action == 'reposition' and c.card and any(m.slot==c.slot and not m.face_up for m in view.own) and view.life<view.opposing_life and any(h.code==22046459 for h in view.hand) and c.card.attack*2>strongest_attack(view.opposing):
            parts['prepare_megamorph']=35
        if c.action in ("normal_summon","set_monster") and c.card and c.card.level>4 and view.stolen_slots:
            required=2 if c.card.level>=7 else 1
            if len(view.own)>=required:
                borrowed=[m for m in view.own if m.slot in view.stolen_slots]
                count=min(required,len(borrowed))
                # Convert expiring control into permanent board presence, unless
                # the current attack already has a clear lethal opportunity.
                lethal=view.battle_available and not view.opposing and attack_power(view.own)>=view.opposing_life
                if count and not lethal:
                    parts["convert_expiring_control"]=65*count+max(m.card.attack for m in borrowed if m.card)/100
        # A legal native summon using an external tribute is the payoff of
        # the setup spell, even when our own monster count alone is insufficient.
        if c.action in ("normal_summon","set_monster") and c.card and c.card.level>4 and view.extra_tribute_slots:
            remaining=sorted((m.card.attack for m in view.opposing if m.card and m.in_attack and m.slot not in view.extra_tribute_slots),reverse=True)
            threat=remaining[0] if remaining else 0
            prefer_defense=c.card.defense>c.card.attack and threat>=c.card.attack
            parts={"consume_external_tribute":110,
                   "external_tribute_position":35 if (c.action=="set_monster")==prefer_defense else 0,
                   "summon_strength":max(c.card.attack,c.card.defense*.9)/100}
        if c.action in ("normal_summon","set_monster") and c.card and c.card.level>4 and view.equipped_control_slots:
            required=2 if c.card.level>=7 else 1
            if len(view.own)>=required:
                borrowed=[m for m in view.own if m.slot in view.equipped_control_slots and m.card]
                if borrowed:
                    if view.battle_available and any(m.face_up and m.in_attack and not m.cannot_attack for m in borrowed):
                        parts["preserve_borrowed_attacks"]=-65
                    elif not view.battle_available and c.action=="normal_summon" and c.card.attack>=strongest_attack(view.own):
                        parts["convert_equipped_control"]=65
        if c.action=="activate" and key[1] in REBORN and special is not None and special<=-1000:
            parts={"conserve_revival_no_payoff":-10000}
        if c.action=="activate" and key[1]==22046459:
            # Megamorph is not a permanent boost: inflicting damage can
            # immediately reverse the LP comparison and halve the monster.
            own_targets=[m for m in view.own if m.face_up and m.card and not m.cannot_attack]
            lethal_now=(view.battle_available and not view.opposing
                        and attack_power(view.own)>=view.opposing_life)
            # Do not commit the equip with equal LP (no immediate benefit),
            # or while ahead with no useful opposing target to weaken.
            enemy_targets=[m for m in view.opposing if m.face_up and m.card]
            if view.life==view.opposing_life or (not enemy_targets and
                    (view.life>=view.opposing_life or lethal_now)):
                parts={"megamorph_no_useful_payoff":-10000}
            elif view.life<view.opposing_life and not view.opposing and own_targets:
                originals=dict(view.original_attacks)
                # With no monster to fight, prefer keeping the equip unless
                # the boosted first hit is lethal or leaves LP still lower.
                gap=view.opposing_life-view.life
                useful=any(m.in_attack and not m.cannot_direct_attack and
                           (2*originals.get(m.card.code,m.card.attack)>=view.opposing_life
                            or 2*originals.get(m.card.code,m.card.attack)<gap)
                           for m in own_targets)
                if not useful:
                    parts={"megamorph_reverses_after_damage":-10000}
        if c.action=="activate" and key[1]==SOUL_EXCHANGE and not soul_exchange_followups(view):
            # Hard veto independent of heuristic or predictive bonuses.
            if any(other.action in voluntary for other in choices):
                continue
            parts={"no_feasible_followup":-10000}
        if c.action=="discard_group":parts={"discard":-sum(utility(view.hand[i],view,profile) for i in c.slots)}
        if c.action=="tribute_group":
            parts={"tribute":sum(100 if m.slot in view.stolen_slots+view.equipped_control_slots else -utility(m.card,view,profile) for m in view.own if m.slot in c.slots),
                   "equipment_lost":-15*sum(not source and not enemy and slot in c.slots and code not in {70828912,45986603}
                                          for source,enemy,slot,code in view.equip_links)}
        if c.action=="tribute" and not c.opposing_target and c.slot not in view.stolen_slots+view.equipped_control_slots:
            parts["equipment_lost"]=-15*sum(not source and not enemy and slot==c.slot and code not in {70828912,45986603}
                                            for source,enemy,slot,code in view.equip_links)
        if c.action=="effect_group":parts={"cost":-sum(utility(m.card,view,profile) for m in view.own if m.slot in c.slots)}
        # Shared mass-removal policy takes precedence over ordinary development.
        mass_priority = mass_removal_priority(c,view)
        # Exception to normal two-card wipe order: Storm can turn Spell
        # Canceller back on. Let useful spells resolve before that happens.
        if mass_priority is not None and sweep_relocks_spells(key[1],view):
            mass_priority=None
            parts={"sweep_restores_spell_lock":-25}
        if mass_priority is not None:
            parts={"mass_destruction_priority":mass_priority}
        # A lone blocker need not have a known identity to be worth stealing.
        # Count only damage from visible, attack-ready monsters for this bonus.
        if c.action=="activate" and key[1]==CHANGE_OF_HEART and view.battle_available and len(view.opposing)==1 and len(view.own)<5 and GRAVEKEEPERS_SERVANT not in view.opposing_backrow and not battle_restricted(initial(view)):
            direct=sum(m.card.attack for m in view.own if m.card and m.face_up and m.in_attack and not m.cannot_attack and not m.cannot_direct_attack)
            blocker=view.opposing[0]
            if blocker.card and not blocker.cannot_attack and not blocker.cannot_direct_attack:
                if blocker.face_up and blocker.in_attack or not blocker.face_up and not harmful_borrowed_flip(blocker.card,(),len(view.hand)-1,view.opposing_hand_count):
                    direct+=blocker.card.attack
            if direct>=view.opposing_life:
                parts={"control_clears_path_to_lethal":12000}
        if c.action=="reposition" and c.slot in view.stolen_slots and c.card:
            borrowed=next((m for m in view.own if m.slot==c.slot and not m.face_up),None)
            if borrowed:
                if harmful_borrowed_flip(c.card,view.opposing,len(view.hand),view.opposing_hand_count):
                    parts={"avoid_harmful_borrowed_flip":-10000}
                elif view.battle_available and not borrowed.cannot_attack:
                    parts={"flip_borrowed_monster_for_extra_damage":15000}
        # Use the terminal result, not a capped relative-value bonus, to
        # compare winning sequences. Re-plan after every native resolution.
        outcome=outcomes.get(key)
        modeled_resource=key[1] in (set(EQUIPS)|REBORN|CONTROL|HAND_DISRUPTION|{POLY,RITUAL,SOUL_EXCHANGE})
        if c.action=="activate" and modeled_resource and key in predictions and mass_priority is None:
            minimum=.65 if key[1] in REBORN else 1.0 if key[1]==POLY else 0
            if predictions[key]<=minimum:
                parts={"retain_resource_predicted_no_gain":-10000}
            elif outcome and not outcome["lethal"]:
                # Positive payoff must still compete on actual gain, not
                # on the old large activation constants.
                parts={"predicted_resource_payoff":min(120, predictions[key]*24)}
        if outcome and outcome["lethal"]:
            # Immediate or shorter lethal beats spending extra cards. A line
            # relying on an unknown set ranks below a known-board line.
            # Preserve explicit mass-clear priority among winning lines.
            lethal=1000000+(0 if outcome["uncertain"] else 10000)-1000*outcome["length"]
            if mass_priority is not None:lethal+=2000
            parts={"predicted_lethal":lethal,"terminal_value":max(-100,min(100,outcome["gain"]))}
        if mass_priority is not None:
            # Preserve the explicit two-card wipe policy even when a
            # competing hypothetical lethal line exists.
            parts={"mass_destruction_priority":2000000+mass_priority}
        if c.action=="activate" and key[1] in {19613556,18144506,18144507,60082869,5318639}:
            servants=view.opposing_backrow.count(GRAVEKEEPERS_SERVANT)
            if servants and view.battle_available and view.deck_count<=servants*max(1,len(view.own))+1 and not sweep_relocks_spells(key[1],view):
                parts={"remove_attack_cost_before_battle":3000000 if key[1] in {19613556,18144506,18144507} else 90000}
        if c.action=="effect_target" and c.opposing_target and c.target_zone==8 and c.card and c.card.code==GRAVEKEEPERS_SERVANT and view.effect_code in SINGLE_BACKROW:
            if view.deck_count<=view.opposing_backrow.count(GRAVEKEEPERS_SERVANT)*max(1,len(view.own))+1:
                parts={"remove_attack_cost_target":10000}
        if c.action=="effect_target" and c.opposing_target and c.target_zone==8 and c.card and c.card.code==SWORDS and view.effect_code in SINGLE_BACKROW and not view.attack_declarations_blocked and not view.opposing_battle_protected:
            parts={"remove_global_attack_restriction":10000}
        if c.action=="battle_phase" and battle_restricted(initial(view)):
            parts={"global_battle_restriction":1 if view.battle_removal_available and SWORDS in view.opposing_backrow and not view.attack_declarations_blocked and not view.opposing_battle_protected else -10000}
        if conserve_single_defender_wipe(c,view):
            parts={"save_mass_removal_for_main1":-10000}
        if c.action=="activate" and key[1]==RITUAL and (not any(not m.effect_target_restricted for m in view.opposing) or from_view(view).monster_negated):
            parts={"no_viable_ritual_absorption":-10000}
        if c.action=="activate" and key[1] in HAND_DISRUPTION and not disruption_allowed(initial(view),key[1]):
            parts={"avoid_inefficient_hand_disruption":-10000}
        if c.action=="reposition" and c.card and any(m.slot==c.slot and not m.face_up for m in view.own):
            if c.card.code==MORPHING_JAR:
                parts={"morphing_jar_context":morphing_jar_value(view,profile)}
            elif c.card.code in FIELD_RESET_FLIPS:
                parts={"board_reset_context":reset_flip_value(c.card,view,c.slot)}
            elif c.card.code in {54652250,7089711} and not view.opposing:
                parts={"avoid_friendly_mandatory_removal":-10000}
        # Shared S/T destruction logic comes after heuristic and wipe
        # bonuses. Destruction alone cannot negate a one-shot chain link.
        removal=removal_activation_value(c,view)
        if removal is not None:
            if removal<=-10000 and not mandatory:
                parts={"no_meaningful_backrow_target":removal}
            elif removal>0 and key not in predictions:
                parts={"meaningful_backrow_removal":removal}
            elif removal>0 and key[1] in SINGLE_BACKROW and key in predictions and predictions[key]<=0 and not (outcome and outcome["lethal"]):
                # An unrelated profitable continuation is not evidence that
                # spending MST on a known gate is useful. Ordinary available
                # opposing targets still compete on their direct value.
                parts={"meaningful_backrow_removal":removal*.65}
        target_value=removal_target_value(c,view)
        if target_value is not None:
            if target_value<=-10000:parts={"ineffective_or_friendly_backrow_target":target_value}
            else:
                # The shared target score replaces legacy generic bonuses.
                # Preserve only explicit emergency attack-cost/Swords cases.
                emergency={k:v for k,v in parts.items() if k in ("remove_attack_cost_target","remove_global_attack_restriction")}
                parts={"backrow_target_value":target_value,**emergency}
        if c.action in ("activate","chain") and key[1] in BACKROW_GATES and not mandatory:
            parts={"net_floodgate_value":floodgate_activation_value(key[1],view)}
        # A legal card activation may still be negated. This veto comes
        # after mass-destruction and lethal bonuses, so neither can defeat it.
        blocked=card_activation_state(c,view)
        if blocked and not mandatory:
            parts={blocked:-10000000}
        if c.action=="set_spell_trap" and c.card:
            deferred=delayed_spell_value(c.card,view)
            if deferred is not None:parts={"delayed_spell_preparation":deferred}
        if not blocked and c.action=="activate" and c.origin_zone==8 and not c.origin_face_up and key[1] in view.set_spell_codes:
            # When the same Spell is available from the hand or an old set,
            # prefer using the old set, freeing a backrow slot.
            parts["use_previously_set_spell"]=.25
        if plan_intents is not None and outcome and outcome["intent"] and not blocked and (removal is None or removal>-10000):
            plan_intents[c.index]=dict(outcome["intent"])
            if c.action=="normal_summon" and c.card and c.card.level>4:
                plan_intents[c.index]["cleared_threat_slots"]=outcome.get("cleared_threat_slots",())
                plan_intents[c.index]["verified_lethal"]=bool(outcome["lethal"] and not outcome["uncertain"] and not outcome.get("resolution_boundary"))
        if parts:
            adjustments=capability_adjustments(c,view)
            if c.action=="battle_phase" and view.battle_removal_available and SWORDS in view.opposing_backrow and not view.attack_declarations_blocked and not view.opposing_battle_protected:
                adjustments.pop("no_usable_attackers",None)
            parts.update(adjustments)
            if c.action == 'activate' and (c.card.code if c.card else c.source_code) in EQUIPS and not (key[1]==22046459 and view.life>view.opposing_life and any(m.face_up and m.card for m in view.opposing)) and not any(m.face_up and m.card and not m.cannot_attack for m in view.own):
                parts['no_usable_equip_target'] = -200
            result.append(ScoredChoice(c,parts))
    if planning and view.battle_available and ("battle_phase",0) in outcomes:
        # Rank genuinely better MP1 preparations above immediate combat,
        # without disturbing mass-removal, lethal, or mandatory priorities.
        immediate=max((item.score for item in result if item.choice.action=="battle_phase"),default=0)
        updated=[]
        for item in result:
            priority=preparation_priority(item,outcomes,predictions,view,immediate)
            if priority is not None and item.score<priority:
                item=ScoredChoice(item.choice,{**item.contributions,
                                  "prepare_superior_battle":priority-item.score})
            updated.append(item)
        result=updated
    # When passing leaves an outmatched board, develop a disposable defender
    # rather than hoarding weak monsters. A second body can protect LP or
    # survive as tribute material. Never displace a better active play.
    threat=strongest_attack(view.opposing)
    own_power=strongest_attack(view.own)
    reliable_wall=any(m.card and (m.battle_protection or
                      (not m.in_attack and m.card.defense>=threat))
                      for m in view.own)
    attackers=sum(1 for m in view.opposing if m.card and m.in_attack
                  and not m.cannot_attack and m.card.attack>0)
    tribute_need=max((2 if c.level>=7 else 1 for c in view.hand
                      if c.level>4 and dict(view.card_types).get(c.code,0)&1
                      and not dict(view.card_types).get(c.code,0)&(0x80|0x40|0x2000|0x800000|0x4000000)),
                     default=0)
    desired=min(3,max(2,attackers+1,tribute_need+1))
    needs_defender=(not view.own or
                    (own_power<threat and not reliable_wall and len(view.own)<desired))
    if threat>0 and needs_defender:
        sets=[item for item in result if item.choice.action=="set_monster"
              and item.choice.card and item.choice.card.level<=4
              and not any(value<=-1000 for value in item.contributions.values())]
        if sets and result and max(result,key=lambda item:item.score).choice.action=="end_phase":
            best_set=max(sets,key=lambda item:item.score)
            pass_score=max(item.score for item in result if item.choice.action=="end_phase")
            result=[ScoredChoice(item.choice,{**item.contributions,
                       "last_defender" if not view.own else "reinforce_defense":pass_score+1-item.score})
                    if item==best_set else item for item in result]
    if not result:result=[ScoredChoice(c,{"legal_fallback":-100}) for c in choices if c.action not in ("unselect_toggle","untribute")] or [ScoredChoice(c,{"legal_fallback":-100}) for c in choices]
    from ai.ritual_policy import apply_ritual_preferences
    return apply_ritual_preferences(view,result)
