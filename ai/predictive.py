"""Bounded, player-visible early-era forward model. Native engine remains authoritative."""
from dataclasses import dataclass, replace
from itertools import combinations
from collections import Counter
from functools import lru_cache
from contextvars import ContextVar
from time import perf_counter
from ai.observation import Card, Monster
from ai.ritual_policy import absorption_rank, prefer_attack, material_cost as ritual_material_cost, relinquished_tribute_allowed
from ai.mass_removal import MASS_TRAPS
from ai.floodgates import restrictions, spell_type, MONSTER_GATES, BACKROW_GATES, SKILL_DRAIN, SINGLE_GATE_REMOVAL, project_gate_change

UNITED_WE_STAND=56747793
MAGE_POWER=83746708
DYNAMIC_EQUIPS={UNITED_WE_STAND,MAGE_POWER}
EQUIPS={82432018:1000,82878489:700,40619825:1000,65169794:500,98495314:500,64047146:700,99597615:700,83225447:700,22046459:0,UNITED_WE_STAND:0,MAGE_POWER:0}
MONSTER_REBORN={83764718,83764719}
REBORN=MONSTER_REBORN|{70828912}
TEMPORARY_CONTROL={4031928,87910978}
EQUIPPED_CONTROL={45986603}
CONTROL=TEMPORARY_CONTROL|EQUIPPED_CONTROL
SWEEP={12580477,19613556,18144506,18144507}
CHANGE_OF_HEART=4031928
SOUL_EXCHANGE=68005187
HEAVY_STORM=19613556
MESMERIC_CONTROL=48642904
PROBE_THRESHOLD=1000
GRAVEKEEPERS_SERVANT=16762927
SWORDS=72302403
THREATENING_ROAR=36361633
WABOKU=12607053
DELINQUENT_DUO=44763025
CONFISCATION=17375316
FORCEFUL_SENTRY=42829885
HAND_DISRUPTION={DELINQUENT_DUO,CONFISCATION,FORCEFUL_SENTRY}
# Valuable known last cards may justify the otherwise inefficient single
# discard. These codes are public only when previously confirmed.
CRITICAL_HAND_CARDS=REBORN|CONTROL|SWEEP|{55144522,79571449,53129443,72302403,24094653,77414722,3819470}
SINGLE_BACKROW_REMOVAL={5318639,60082869}
POLY=24094653
RITUAL=41426869
RELINQUISHED=64631466
FUSIONS={41462083:(71625222,88819587),3366982:(64428736,88819587),11901678:(70781052,74677422),16507828:(94119974,38289717),66889139:(6368038,28279543),23995348:(89631139,89631139,89631139),54752875:(31786629,31786629),94905343:(5053103,68516705),21175632:(84080939,57579381)}
SUB=50259460
MESSAGES={31893528,67287533,94772232,30170981}
BOARD=94212438
FLIPS={54652250,81843628,33508719,34124316,31560081,28933734,54912977}
FIELD_RESET_FLIPS={34124316,79106360,78706415}
DISRUPTIVE_BATTLE_FLIPS=FIELD_RESET_FLIPS|{54652250,7089711,93920745,54912977,33508719,4266839}

def requires_flip_resolution(card,types):
    return card is not None and (card.code in (FLIPS-{54912977})|FIELD_RESET_FLIPS|{7089711,93920745}
                                 or bool(types.get(card.code,0)&0x200000))

def interrupts_battle(target):
    return target is not None and not target.face_up and target.card is not None and target.card.code in DISRUPTIVE_BATTLE_FLIPS
TRAPS={2130625,35346968,96355986,98299011,60082869,12607053,36361633,14315573,77414722,3819470,83555666,68540058,68540059,57728570,51452091,61740673,18807108,18807109,29267084,88279736,3027001,BOARD,4206964,83887306}|MASS_TRAPS|BACKROW_GATES

@dataclass(frozen=True)
class State:
    hand: tuple
    own: tuple
    opp: tuple
    grave: tuple
    other_grave: tuple
    back: tuple
    other_back: tuple
    normal: bool
    life: int
    enemy_life: int
    deck: int
    enemy_deck: int
    enemy_hand: int
    extra: tuple
    temporary: tuple=()
    unknown_draws: int=0
    risk: float=0
    battle: bool=False
    types: tuple=()
    original_attacks: tuple=()
    position_locks: tuple=()
    equips: tuple=()
    external_tributes: tuple=()
    own_face_up_backrow: tuple=()
    attack_declarations_blocked: bool=False
    opposing_battle_protected: bool=False
    own_battle_protected: bool=False
    opposing_attack_declarations_blocked: bool=False
    swords_locked_slots: tuple=()
    last_fusion: tuple=()
    disruption_value: float=0.0
    known_enemy_hand: tuple=()
    original_defenses: tuple=()
    absorption_used: tuple=()
    last_ritual: tuple=()
    last_absorb: tuple=()
    active_other_backrow: tuple | None=None
    disabled_floodgates: tuple=()
    ready_set_spells: tuple=()
    set_spell_codes: tuple=()
    own_deck_counts: tuple=()
    opening_turn: bool=False
    card_attributes: tuple=()

def initial(v):
    return State(v.hand,v.own,v.opposing,v.own_grave,v.opposing_grave,v.own_backrow,v.opposing_backrow,v.normal_available,v.life,v.opposing_life,v.deck_count,v.opposing_deck_count,v.opposing_hand_count,v.extra_cards,v.stolen_slots,battle=v.battle_available,types=v.card_types,original_attacks=v.original_attacks,position_locks=v.position_locks,equips=v.equip_links,external_tributes=v.extra_tribute_slots,own_face_up_backrow=v.own_face_up_backrow if v.active_own_backrow is None else v.active_own_backrow,
                 attack_declarations_blocked=v.attack_declarations_blocked,
                 opposing_battle_protected=v.opposing_battle_protected,
                 own_battle_protected=v.own_battle_protected,
                 opposing_attack_declarations_blocked=v.opposing_attack_declarations_blocked,
                 swords_locked_slots=v.swords_locked_slots,known_enemy_hand=v.known_opposing_hand,
                 original_defenses=v.original_defenses,absorption_used=v.relinquished_used_slots,
                 active_other_backrow=v.active_opposing_backrow,disabled_floodgates=v.disabled_floodgates,
                 ready_set_spells=v.ready_set_spells,set_spell_codes=v.set_spell_codes,own_deck_counts=v.own_deck_counts,
                 opening_turn=v.turn==1 and not v.opponent_turn,card_attributes=v.card_attributes)

def remove(seq,item):
    a=list(seq); a.remove(item); return tuple(a)

def slot(s):
    return next((i for i in range(5) if all(m.slot!=i for m in s.own)),None)

def summon(s,c,attack=True):
    i=slot(s)
    if i is None:return None
    # An already-active Skill Drain wins over a subsequently summoned Jinzo
    # or Spell Canceller. New bodies do not silently bypass a public lock.
    disabled=state_restrictions(s).monster_negated and bool(dict(s.types).get(c.code,0)&0x20)
    return replace(s,own=s.own+(Monster(i,c,attack,attack,cannot_attack=c.code in {65458948,91842653,53183600,16392422,9207775} and not disabled,disabled=disabled),),position_locks=tuple(sorted(set(s.position_locks)|{i})))

def spend(s,c):
    return replace(s,hand=remove(s.hand,c),grave=s.grave+(c,))

def material_sets(s,recipe):
    pool=[("h",i,c) for i,c in enumerate(s.hand)]+[("f",m.slot,m.card) for m in s.own if m.card]
    for group in combinations(pool,len(recipe)):
        missing=Counter(recipe)-Counter(x[2].code for x in group)
        if sum(missing.values())<=1 and (not missing or any(x[2].code==SUB for x in group)):
            yield group

def remove_field(s, own_slots=(), enemy_slots=()):
    """Remove bodies and the equipment actually attached to those bodies."""
    own_slots, enemy_slots = set(own_slots), set(enemy_slots)
    back, other_back = list(s.back), list(s.other_back)
    links = []
    for source_enemy,target_enemy,slot,code in s.equips:
        if slot in (enemy_slots if target_enemy else own_slots):
            row = other_back if source_enemy else back
            entry=None if source_enemy and code==0 else code
            if entry in row:
                row.remove(entry)
        else:
            links.append((source_enemy,target_enemy,slot,code))
    return replace(s,own=tuple(m for m in s.own if m.slot not in own_slots),
                   opp=tuple(m for m in s.opp if m.slot not in enemy_slots),
                   back=tuple(back),other_back=tuple(other_back),equips=tuple(links),
                   temporary=tuple(i for i in s.temporary if i not in own_slots),
                   position_locks=tuple(i for i in s.position_locks if i not in own_slots),
                   external_tributes=tuple(i for i in s.external_tributes if i not in enemy_slots),
                   absorption_used=tuple(i for i in s.absorption_used if i not in own_slots))

def material_spend(s,group):
    h=list(s.hand)
    for where,i,c in sorted(group,key=lambda x:x[1],reverse=True):
        if where=="h":h.pop(i)
    t=remove_field(s,tuple(i for where,i,c in group if where=="f"))
    return replace(t,hand=tuple(h),grave=t.grave+tuple(x[2] for x in group))

def reserve_value(c, types, profile):
    """Value retained options, not just the number of cards in hand."""
    typ=types.get(c.code,0)
    if typ&1:
        return 1.0+min(3000,max(c.attack,c.defense))/2500
    if c.code in REBORN:
        return 3.3
    if c.code in HAND_DISRUPTION:
        # Keep a reusable disruption option when spending it now would
        # achieve little, without valuing it like an extra monster.
        return 1.65
    if c.code in CONTROL|SWEEP:
        return 2.5
    if c.code in EQUIPS:
        return 2.1
    if c.code in (POLY,RITUAL):
        return 2.1
    if c.code in MESSAGES or c.code==BOARD:
        return 2.5 if profile=="kaiba_j" else 1.4
    return 1.8 if typ&6 else 1.3

def absorb_monster(s,source,target):
    """Relinquished equips one monster; the native core resolves actual legality."""
    if (not source.card or source.card.code!=RELINQUISHED or not source.face_up or
        source.disabled or source.absorbed_card>=0 or source.slot in s.absorption_used or
        target.effect_target_restricted or len(s.back)>=5):
        return None
    if target.face_up and target.card:
        code=target.card.code
        atk=dict(s.original_attacks).get(code,target.card.attack)
        defense=dict(s.original_defenses).get(code,target.card.defense)
    else:
        # A face-down equipped monster grants neither ATK nor DEF.
        code=target.card.code if target.card else 0
        atk=defense=0
    child=remove_field(s,enemy_slots=(target.slot,))
    equipped=replace(source,card=replace(source.card,attack=max(0,atk),defense=max(0,defense)),
                     absorbed_card=code)
    return replace(child,own=tuple(equipped if m.slot==source.slot else m for m in child.own),
                   back=child.back+(code,),
                   equips=child.equips+((False,False,source.slot,code),),
                   absorption_used=tuple(sorted(set(child.absorption_used)|{source.slot})),
                   last_absorb=(source.slot,target.slot))


def lose_absorbed_card(m):
    return replace(m,card=replace(m.card,attack=0,defense=0),absorbed_card=-1)


def combat_value(m):
    # Evaluate usable board presence rather than only the number of bodies.
    if m.card is None:
        return 2.6
    current=stat(m,m.in_attack)
    alternate=stat(m,not m.in_attack)
    if m.in_attack and m.cannot_attack:
        current*=.45
    flexibility=.25*min(3000,alternate)/3000 if not m.cannot_change_position else 0
    flip_value=.6 if not m.face_up and m.card.code in FLIPS|FIELD_RESET_FLIPS else 0
    shield=(1.25+.65*int(m.card.attack>=1500)) if m.card.code==RELINQUISHED and m.absorbed_card>=0 and not m.disabled else 0
    return 2.0+min(4000,current)/1300+flexibility+flip_value+shield

def stat(m, attack):
    if m.card is None:
        return 1500 if attack else PROBE_THRESHOLD
    return max(0,m.card.attack if attack else m.card.defense)

@dataclass(frozen=True)
class BattleResult:
    own: tuple
    opp: tuple
    life: int
    enemy_life: int
    gain: float = 0.0
    moves: tuple = ()
    milled: int = 0


def battle_reward(result, life, enemy_life):
    if result.life <= 0:
        return -100.0
    if result.enemy_life <= 0:
        return 100.0+max(-10,min(10,result.gain*.25-(life-result.life)/2000))
    return result.gain + (enemy_life-result.enemy_life)/1800 - (life-result.life)/max(600,min(1800,life/2))


def unknown_set(target):
    return target is not None and not target.face_up and target.card is None


def harmful_borrowed_flip(card, opposing, hand_count, enemy_hand):
    if card is None:
        return True
    # Field resets are poor ways to exploit temporary control for an attack.
    if card.code in {34124316,79106360,78706415}:
        return True
    if card.code==33508719 and hand_count>=enemy_hand:
        return True
    # Do not flip mandatory removal when only our own monsters are available.
    return card.code in {54652250,7089711} and not opposing


def morph_targets(s):
    if state_restrictions(s).spell_negated:return ()
    originals=dict(s.original_attacks)
    result=[]
    for source_enemy,enemy,slot,code in s.equips:
        if code!=22046459:
            continue
        m=next((m for m in (s.opp if enemy else s.own) if m.slot==slot and m.card),None)
        if m is not None:
            result.append((source_enemy,enemy,slot,originals.get(m.card.code,m.card.attack)))
    return tuple(sorted(set(result)))

def morph_adjust(row, enemy, morphs, old_life, old_enemy, life, enemy_life):
    """Update Megamorph when the LP comparison changes during a battle."""
    def boost(original, low, high):
        return original if low<high else -(original-original//2) if low>high else 0
    # "Your LP" refers to the controller of the Equip Spell, not the
    # controller of the monster it is attached to.
    updates={slot:boost(original,enemy_life if source_enemy else life,life if source_enemy else enemy_life)
                  -boost(original,old_enemy if source_enemy else old_life,old_life if source_enemy else old_enemy)
             for source_enemy,target_enemy,slot,original in morphs if target_enemy==enemy}
    return tuple(replace(m,card=replace(m.card,attack=max(0,m.card.attack+updates[m.slot])))
                 if m.card and updates.get(m.slot,0) else m for m in row)

def change_life(s, life=None, enemy_life=None):
    life=s.life if life is None else life
    enemy_life=s.enemy_life if enemy_life is None else enemy_life
    morphs=morph_targets(s)
    return replace(s,life=life,enemy_life=enemy_life,
                   own=morph_adjust(s.own,False,morphs,s.life,s.enemy_life,life,enemy_life),
                   opp=morph_adjust(s.opp,True,morphs,s.life,s.enemy_life,life,enemy_life))

def dynamic_battle_context(s,reverse=False):
    """Equip attachments and occupied S/T counts for multi-attack rollouts."""
    if state_restrictions(s).spell_negated or not any(
            code in DYNAMIC_EQUIPS for _,_,_,code in s.equips):
        return ()
    if reverse:
        return (tuple((not source,not enemy,slot,code) for source,enemy,slot,code in s.equips),
                len(s.other_back),len(s.back))
    return (s.equips,len(s.back),len(s.other_back))


def dynamic_battle_after(context,own,opp):
    if not context:
        return ()
    links,own_count,enemy_count=context
    live=tuple((source,enemy,slot,code) for source,enemy,slot,code in links
               if any(m.slot==slot for m in (opp if enemy else own)))
    lost=Counter(links)-Counter(live)
    return (live,max(0,own_count-sum(n for (source,_,_,_),n in lost.items() if not source)),
            max(0,enemy_count-sum(n for (source,_,_,_),n in lost.items() if source)))


def dynamic_battle_adjust(before_own,before_opp,own,opp,context):
    if not context:
        return own,opp
    links,own_count,enemy_count=context
    live,new_own_count,new_enemy_count=dynamic_battle_after(context,own,opp)
    changes={}
    for source,enemy,slot,code in live:
        if code not in DYNAMIC_EQUIPS:
            continue
        old=dynamic_equip_bonus(code,before_opp if source else before_own,
                                enemy_count if source else own_count)
        new=dynamic_equip_bonus(code,opp if source else own,
                                new_enemy_count if source else new_own_count)
        changes[enemy,slot]=changes.get((enemy,slot),0)+new-old
    def update(row,enemy):
        return tuple(replace(m,card=replace(m.card,attack=max(0,m.card.attack+changes[enemy,m.slot]),
                                            defense=max(0,m.card.defense+changes[enemy,m.slot])))
                     if m.card and changes.get((enemy,m.slot)) else m for m in row)
    return update(own,False),update(opp,True)


def attack_step(own, opp, life, enemy_life, attacker, target, morphs=(), protect_own=False, metal_slots=(), pendants=(), dynamic=(), toon_cost_paid=False):
    """Public-info, ordinary single attack. Never a native response."""
    old_life,old_enemy=life,enemy_life
    if not toon_cost_paid and attacker.card and not attacker.disabled:
        lp_cost=1000 if attacker.card.code==21417692 else 500 if attacker.card.code in TOON_ATTACK_COST else 0
        if lp_cost:
            if life<=lp_cost:
                return BattleResult(own,opp,0,enemy_life)
            life-=lp_cost
            old_life=life
    original_own,original_opp=own,opp
    atk = stat(attacker, True)
    # Native visible ATK already contains Metalmorph's permanent +300
    # (and Maha Vailo's continuous bonus). Only the attacking monster
    # gains half the target's ATK, and only for this damage calculation.
    if target is not None and target.card:
        atk += metal_slots.count(attacker.slot) * stat(target, True)//2
    lost = removed = False
    gain = 0.0
    if target is None:
        enemy_life -= atk
    else:
        delta = atk - stat(target, target.in_attack)
        if target.in_attack:
            enemy_life -= max(0, delta)
            life -= max(0, -delta)
            removed = delta >= 0 and atk > 0
            lost = delta <= 0 and stat(target, True) > 0
        else:
            life -= max(0, -delta)
            removed = delta > 0
        # Relinquished reflects the battle damage it takes while equipped.
        # Apply reflection before battle destruction consumes its shield.
        reflected_to_enemy=old_life-life if attacker.absorbed_card>=0 else 0
        reflected_to_self=old_enemy-enemy_life if target.absorbed_card>=0 else 0
        enemy_life-=reflected_to_enemy
        life-=reflected_to_self
        if attacker.slot in target.protected_against or (
                not target.capabilities_known and target.card and target.card.code == 31305911):
            removed = False
        if target.slot in attacker.protected_against or attacker.battle_protection or protect_own:
            lost = False
        if target.battle_protection:
            removed = False
        if protect_own:
            life = old_life
        if removed and target.absorbed_card>=0:
            weakened=lose_absorbed_card(target)
            opp=tuple(weakened if m==target else m for m in opp)
            gain+=combat_value(target)-combat_value(weakened)
            removed=False
        if lost and attacker.absorbed_card>=0:
            weakened=lose_absorbed_card(attacker)
            own=tuple(weakened if m==attacker else m for m in own)
            gain-=combat_value(attacker)-combat_value(weakened)
            lost=False
        if removed:
            opp = remove(opp, target)
            gain += combat_value(target) * (1 if target.card else .45)
        if lost:
            own = remove(own, attacker)
            gain -= combat_value(attacker)
        # Wall of Illusion returns a surviving attacker after damage
        # calculation even if the Wall itself was destroyed. It is not
        # a FLIP effect and Waboku cannot prevent the return.
        if target.card and target.card.code==13945283 and not target.disabled and any(m.slot==attacker.slot for m in own):
            own=tuple(m for m in own if m.slot!=attacker.slot)
            gain-=combat_value(attacker)*(.85 if attacker.card and attacker.card.level>4 else .6)
    # Bistro Butcher gives the opponent two cards on battle damage.
    # Price their card advantage in the same units as other battle gains.
    if attacker.card and attacker.card.code==71107816 and not attacker.disabled and enemy_life<old_enemy and enemy_life>0 and (target is None or target.in_attack and atk>stat(target,True)):
        gain-=3.0
    # Nimble Momonga's mandatory GY recovery follows battle destruction.
    # Battle damage that already ended the duel cannot be reversed.
    # Do not assume optional copies are available in either deck.
    if life>0 and enemy_life>0 and target is not None:
        if removed and target.card and target.card.code==22567609:
            enemy_life+=1000
        if lost and attacker.card and attacker.card.code==22567609:
            life+=1000
    # Black Pendant goes to the GY if its equipped monster leaves.
    # Do not let a later optional line assume its mandatory burn is free.
    if life>0 and enemy_life>0:
        for source_enemy,target_enemy,slot in pendants:
            before=original_opp if target_enemy else original_own
            after=opp if target_enemy else own
            if any(m.slot==slot for m in before) and not any(m.slot==slot for m in after):
                if source_enemy:life-=500
                else:enemy_life-=500
    if morphs:
        own=morph_adjust(own,False,morphs,old_life,old_enemy,life,enemy_life)
        opp=morph_adjust(opp,True,morphs,old_life,old_enemy,life,enemy_life)
    # These attackers must change to defense after attacking.
    if attacker.card and attacker.card.code in (78658564,31553716) and not attacker.disabled:
        own=tuple(replace(m,in_attack=False,cannot_change_position=True) if m.slot==attacker.slot else m for m in own)
    # Spear Dragon inflicts piercing damage against defense monsters.
    if target is not None and not target.in_attack and attacker.card and attacker.card.code==31553716 and not attacker.disabled:
        enemy_life-=max(0,atk-stat(target,False))
    own,opp=dynamic_battle_adjust(original_own,original_opp,own,opp,dynamic)
    return BattleResult(own, opp, life, enemy_life, gain,
                        ((attacker.slot, target.slot if target is not None else None),))


# Early Toon monsters can bypass ordinary monsters, but must fight opposing
# face-up Toons when present. Native choices remain authoritative.
EARLY_TOONS=frozenset({65458948,91842653,53183600,16392422,9207775})
TOON_ATTACK_COST=frozenset({65458948,91842653,53183600})

def possible_targets(attacker, defenders):
    if not defenders:
        return () if attacker.cannot_direct_attack else (None,)
    # Restrictions are conditional; do not model a prohibited target when
    # an unrestricted target exists. Native selection remains authoritative.
    legal=tuple(m for m in defenders if not m.battle_target_restricted) or defenders
    if attacker.card and attacker.card.code in EARLY_TOONS and not attacker.disabled:
        toons=tuple(m for m in defenders if m.face_up and m.card and m.card.code in EARLY_TOONS)
        if toons:
            return tuple(m for m in legal if m in toons) or legal
        if not attacker.cannot_direct_attack:
            return legal+(None,)
    return legal


class PlanningLimit(Exception):
    pass


class PredictionBudget:
    """Bound each search, including recursive cache misses in battle search."""
    def __init__(self, evaluations=900, battles=20000, seconds=1.0):
        self.evaluations=evaluations
        self.battles=battles
        self.deadline=perf_counter()+seconds

    def check(self, battle=False):
        if battle:self.battles-=1
        else:self.evaluations-=1
        if self.evaluations<0 or self.battles<0 or perf_counter()>self.deadline:
            raise PlanningLimit


active_budget=ContextVar("active_prediction_budget",default=None)


def equal_trade_worthwhile(attacker,target,own,opp,step,result,life,enemy_life,policy):
    """Opt-in: avoid a neutral mutual destruction unless it has a payoff."""
    if (target is None or target.card is None or not target.in_attack or
            stat(attacker,True) != stat(target,True) or
            any(m.slot == attacker.slot for m in step.own) or
            any(m.slot == target.slot for m in step.opp)):
        return True
    stolen, types = policy
    flags = dict(types)
    if attacker.slot in stolen or requires_flip_resolution(attacker.card,flags):
        return True
    if (flags.get(target.card.code,0)&0x20 and not target.disabled
            and not flags.get(attacker.card.code,0)&0x20):
        return True
    if result.enemy_life <= 0 or any(victim is None for _,victim in result.moves):
        return True
    # Emergency: a known next-turn lethal line disappears by trading.
    # This reply is not itself constrained by our voluntary trade policy.
    if sum(m.card.attack for m in opp if m.card and m.face_up) >= life:
        def reply(enemies,defenders):
            enemies=tuple(replace(m,in_attack=True) if not m.cannot_change_position else m
                          for m in enemies if m.card and m.face_up)
            return battle_rollout(enemies,defenders,enemy_life,life,ready_slots(enemies)).enemy_life
        if reply(opp,own) <= 0 and reply(step.opp,step.own) > 0:
            return True
    return False


def wasteful_attack(attacker,target,opp,step,life,enemy_life):
    if target is None or target.card is None:return False
    if step.life<=0:return True
    if step.enemy_life<enemy_life or len(step.opp)<len(opp) or step.gain>0:return False
    return step.life<life or not any(m.slot==attacker.slot for m in step.own)


def profitable_morph_sacrifice(own,opp,step,result,life,enemy_life,ready,morphs,deck,cost,policy,protect,metal,pendants,attacker,dynamic=()):
    if not morphs or step.life<=0:return False
    remaining=tuple(i for i in ready if i!=attacker.slot)
    improved=any(m.card and m.slot in remaining and any(a.slot==m.slot and a.card and m.card.attack>a.card.attack for a in own) for m in step.own)
    weakened=any(m.card and any(a.slot==m.slot and a.card and m.card.attack<a.card.attack for a in opp) for m in step.opp)
    if not (improved or weakened and remaining):return False
    if len(result.moves)<2:return False
    if result.enemy_life>=enemy_life and len(result.opp)>=len(opp):return False
    skip=battle_rollout(own,opp,life,enemy_life,remaining,morphs,deck,cost,policy,protect,metal,pendants,dynamic)
    return battle_reward(result,life,enemy_life)>battle_reward(skip,life,enemy_life)+.5


@lru_cache(maxsize=16384)
def battle_rollout(own, opp, life, enemy_life, ready, morphs=(), deck=None, attack_cost=0, trade_policy=None, protect_own=False, metal_slots=(), pendants=(), dynamic=()):
    """Search attack order, target order and stopping, with each slot used once.

    Five monster zones bound the depth. Memoization merges equivalent attack
    orders. Unknown sets use estimated stats, never their hidden card identity.
    """
    budget=active_budget.get()
    if budget is not None:budget.check(battle=True)
    best = BattleResult(own, opp, life, enemy_life)
    if life <= 0 or enemy_life <= 0 or not ready or (deck is not None and deck<attack_cost):
        return best
    best_score = battle_reward(best, life, enemy_life)
    for attacker in own:
        if attacker.slot not in ready or not attacker.face_up or not attacker.in_attack or attacker.cannot_attack:
            continue
        for target in possible_targets(attacker, opp):
            if unknown_set(target) and stat(attacker,True)<=PROBE_THRESHOLD:
                continue
            step = attack_step(own, opp, life, enemy_life, attacker, target,morphs,protect_own,metal_slots,pendants,dynamic)
            if step.life <= 0:
                continue
            if step.own == own and step.opp == opp and step.life == life and step.enemy_life == enemy_life:
                continue
            left=None if deck is None else deck-attack_cost
            if interrupts_battle(target):
                # Stop at an unmodeled mandatory effect.
                result=step
            else:
                rest = battle_rollout(step.own, step.opp, step.life, step.enemy_life,
                                      tuple(i for i in ready if i != attacker.slot),morphs,left,attack_cost,trade_policy,protect_own,metal_slots,pendants,dynamic_battle_after(dynamic,step.own,step.opp))
                result = replace(rest, gain=step.gain+rest.gain, moves=step.moves+rest.moves)
            if attacker.card and attacker.card.code==21417692 and not attacker.disabled and life<=2000 and result.enemy_life>0:
                continue
            # Match the native attack scorer even for generic deck profiles.
            # A hypothetical LP-changing crash cannot justify entering BP
            # unless the same profitable continuation permits that attack.
            if wasteful_attack(attacker,target,opp,step,life,enemy_life):
                if not profitable_morph_sacrifice(own,opp,step,result,life,enemy_life,ready,morphs,deck,attack_cost,trade_policy,protect_own,metal_slots,pendants,attacker,dynamic):
                    continue
            if trade_policy is not None and not equal_trade_worthwhile(attacker,target,own,opp,step,result,life,enemy_life,trade_policy):
                continue
            # Milling ordinary cards is not itself a reason to avoid attacking.
            # Spending the final card without winning is a major liability.
            result=replace(result,milled=result.milled+attack_cost,
                           gain=result.gain-(95 if attack_cost and left==0 and result.enemy_life>0 else 0))
            score = battle_reward(result, life, enemy_life)
            if score > best_score + 1e-8:
                best, best_score = result, score
    return best


def ready_slots(own):
    return tuple(m.slot for m in own if m.face_up and m.in_attack and not m.cannot_attack)


def attack_cost(s):
    # The opposing backrow contains actual IDs only for face-up cards.
    return 0 if state_restrictions(s).spell_negated else s.other_back.count(GRAVEKEEPERS_SERVANT)

def battle_restricted(s):
    return s.attack_declarations_blocked or s.opposing_battle_protected or (SWORDS in s.other_back and not state_restrictions(s).spell_negated)


def metalmorph_slots(s, enemy=False):
    if state_restrictions(s).trap_negated:
        return ()
    return tuple(slot for _,target_enemy,slot,code in s.equips
                 if target_enemy==enemy and code in (68540058,68540059))


def pendant_links(s, reverse=False):
    return tuple((source_enemy != reverse,target_enemy != reverse,slot)
                 for source_enemy,target_enemy,slot,code in s.equips if code==65169794)


def projected_battle(s, rule_trades=False):
    if battle_restricted(s):
        return BattleResult(s.own,s.opp,s.life,s.enemy_life)
    policy = (s.temporary,s.types) if rule_trades else None
    return battle_rollout(s.own,s.opp,s.life,s.enemy_life,ready_slots(s.own),morph_targets(s),s.deck,attack_cost(s),policy,s.own_battle_protected,metalmorph_slots(s),pendant_links(s),dynamic_battle_context(s))

def battle_gain(attackers, defenders, life, enemy_life):
    result = battle_rollout(attackers, defenders, life, enemy_life, ready_slots(attackers))
    return battle_reward(result, life, enemy_life), result.opp


def opponent_reply(s, defenders):
    """Worst public-board counterattack, after actual projected casualties."""
    # The reply models the next turn. Current-turn lingering traps expire
    # before then; an active Swords remains relevant.
    if SWORDS in s.own_face_up_backrow and not state_restrictions(s).spell_negated:
        return 0.0
    # Stim-Pack decays during its controller's next Standby Phase.
    decay={} if state_restrictions(s).spell_negated else {m.slot:200*sum(source and target and slot==m.slot and code==83225447 for source,target,slot,code in s.equips) for m in defenders}
    enemy = tuple(replace(m,card=replace(m.card,attack=max(0,m.card.attack-decay[m.slot]))) if m.card and decay.get(m.slot,0) else m for m in defenders if m.face_up)
    variants = [enemy, tuple(replace(m, in_attack=True) if not m.cannot_change_position else m for m in enemy)]
    variants.extend(tuple(replace(x,in_attack=True) if x==m else x for x in enemy)
                    for m in enemy if not m.in_attack and not m.cannot_change_position)
    variants.extend(tuple(replace(x,in_attack=False) if x==m else x for x in enemy)
                    for m in enemy if m.in_attack and not m.cannot_change_position)
    def reply_cost(row):
        result = battle_rollout(row,s.own,s.enemy_life,s.life,ready_slots(row),
                                tuple((not source,not enemy,slot,atk) for source,enemy,slot,atk in morph_targets(s)),
                                s.enemy_deck,0 if state_restrictions(s).spell_negated else s.own_face_up_backrow.count(GRAVEKEEPERS_SERVANT),metal_slots=metalmorph_slots(s,True),pendants=pendant_links(s,True),dynamic=dynamic_battle_context(s,True))
        pressure = battle_reward(result,s.enemy_life,s.life)
        if result.enemy_life <= 0:
            return 100.0
        # Damage at low LP matters disproportionately, even if not yet lethal.
        pressure += (s.life-result.enemy_life)/max(600,s.life)*5
        future,_ = battle_gain(result.opp,result.own,result.enemy_life,result.life)
        return pressure-.25*future
    return max(0.0,max((reply_cost(row) for row in variants),default=0))


def after_battle(s, result):
    t=remove_field(s,tuple(m.slot for m in s.own if all(x.slot!=m.slot for x in result.own)),
                   tuple(m.slot for m in s.opp if all(x.slot!=m.slot for x in result.opp)))
    # Consumed absorption shields leave the backrow as well.
    consumed=set()
    for enemy,before,after in ((False,s.own,result.own),(True,s.opp,result.opp)):
        for old in before:
            if old.absorbed_card>=0 and any(m.slot==old.slot and m.absorbed_card<0 for m in after):
                consumed.add((enemy,old.slot,old.absorbed_card))
    back,other_back=list(t.back),list(t.other_back)
    links=[]
    for source_enemy,target_enemy,slot,code in t.equips:
        if (target_enemy,slot,code) in consumed:
            row=other_back if source_enemy else back
            entry=None if source_enemy and code==0 else code
            if entry in row:row.remove(entry)
        else:links.append((source_enemy,target_enemy,slot,code))
    return replace(t,own=result.own,opp=result.opp,life=result.life,enemy_life=result.enemy_life,
                   back=tuple(back),other_back=tuple(other_back),equips=tuple(links),
                   deck=max(0,t.deck-result.milled))


def outcome_value(s, result):
    if result.life <= 0:
        return -100.0
    if result.enemy_life <= 0:
        return battle_reward(result,s.life,s.enemy_life)
    return .85*battle_reward(result,s.life,s.enemy_life)-.9*opponent_reply(after_battle(s,result),result.opp)


def battle_choice_values(view, choices, rule_trades=False):
    """Execute the same rollout at real attack/target prompts, using legal
    remaining attackers (the engine's attack flags alone do not track usage)."""
    s = initial(view)
    trade_policy = (view.stolen_slots,view.card_types) if rule_trades else None
    ready = view.battle_ready_slots
    if ready is None:
        ready = ready_slots(s.own)
    if any(c.action == "attack" for c in choices):
        ready = tuple(c.slot for c in choices if c.action == "attack" and c.slot is not None)
    passing = outcome_value(s,BattleResult(s.own,s.opp,s.life,s.enemy_life))
    cost=attack_cost(s)
    values = {}
    if battle_restricted(s):
        for c in choices:
            if c.action in ("attack","attack_target","battle_phase"):
                # Waboku does not make attacks illegal, only unprofitable
                # in this ordinary battle model. Native target prompts must
                # still get a legal response if the attack was already made.
                values[c.index]=(-1000.0 if c.action!="battle_phase" or
                    not (view.battle_removal_available and SWORDS in s.other_back
                         and not s.attack_declarations_blocked and not s.opposing_battle_protected)
                    else 1.0)
        return values
    for c in choices:
        if c.action == "battle_phase":
            result = projected_battle(s,rule_trades=rule_trades)
            value=(outcome_value(s,result)-passing)*20 if result.moves else -.5
            if (not cost or s.deck>cost) and any(stat(m,True)>PROBE_THRESHOLD and
                   any(unknown_set(target) for target in possible_targets(m,s.opp))
                   for m in s.own if m.slot in ready_slots(s.own)):
                value=max(1.0,value)
            values[c.index]=value
            continue
        if c.action not in ("attack","attack_target"):
            continue
        attacker = view.attacking if c.action=="attack_target" else next((m for m in s.own if m.slot==c.slot),None)
        if attacker is None or attacker.card is None or attacker.cannot_attack:
            continue
        # A target prompt may carry an older copy of the attacking monster.
        attacker = next((m for m in s.own if m.slot==attacker.slot),attacker)
        if attacker not in s.own:
            continue
        if c.action=="attack_target":
            targets = tuple(m for m in s.opp if m.slot==c.slot)
        else:
            targets = possible_targets(attacker,s.opp)
            if c.direct and None not in targets and not attacker.cannot_direct_attack:
                targets += (None,)
        # A target prompt is part of an attack already declared. Do not
        # charge that attack again; the public deck count reflects paid costs.
        paid=0 if c.action=="attack_target" else cost
        if s.deck<paid:
            values[c.index]=-10000
            continue
        scores=[]
        for target in targets:
            if target is None and stat(attacker,True)==0:
                # A subsequent useful attack must not justify a pointless
                # zero-ATK declaration before it.
                scores.append(-1000.0)
                continue
            if unknown_set(target) and stat(attacker,True)<=PROBE_THRESHOLD:
                scores.append(-1000.0)
                continue
            step=attack_step(s.own,s.opp,s.life,s.enemy_life,attacker,target,morph_targets(s),s.own_battle_protected,metalmorph_slots(s),pendant_links(s),dynamic_battle_context(s),toon_cost_paid=c.action=='attack_target')
            if interrupts_battle(target):
                result=step
            else:
                rest=battle_rollout(step.own,step.opp,step.life,step.enemy_life,
                                    tuple(i for i in ready if i!=attacker.slot),morph_targets(s),s.deck-paid,cost,trade_policy,s.own_battle_protected,metalmorph_slots(s),pendant_links(s),dynamic_battle_after(dynamic_battle_context(s),step.own,step.opp))
                result=replace(rest,gain=step.gain+rest.gain,moves=step.moves+rest.moves)
            if c.action=="attack" and attacker.card.code==21417692 and not attacker.disabled and s.life<=2000 and result.enemy_life>0:
                scores.append(-10000.0)
                continue
            if step.life<=0 or (wasteful_attack(attacker,target,s.opp,step,s.life,s.enemy_life)
                    and not profitable_morph_sacrifice(s.own,s.opp,step,result,s.life,s.enemy_life,ready,morph_targets(s),s.deck,cost,trade_policy,s.own_battle_protected,metalmorph_slots(s),pendant_links(s),attacker,dynamic_battle_context(s))):
                scores.append(-10000.0)
                continue
            if trade_policy is not None and not equal_trade_worthwhile(attacker,target,s.own,s.opp,step,result,s.life,s.enemy_life,trade_policy):
                scores.append(-1000.0)
                continue
            result=replace(result,milled=result.milled+paid,
                           gain=result.gain-(95 if paid and s.deck==paid and result.enemy_life>0 else 0))
            value=(outcome_value(s,result)-passing)*20
            if unknown_set(target) and (not paid or s.deck>paid):
                value=max(1.0,value)
            scores.append(value)
        if scores:
            values[c.index]=max(scores)
    return values


def evaluate(s,profile):
    types=dict(s.types)
    own=sum(combat_value(m) for m in s.own)
    opp=sum(combat_value(m) for m in s.opp)
    limits=state_restrictions(s)
    def usable_reserve(c):
        value=reserve_value(c,types,profile)
        typ=types.get(c.code,0)
        if typ&2 and limits.spell_negated:return .30*value
        if typ&4 and limits.trap_negated:return .45*value
        if typ&2 and limits.spell_delayed:return .80*value
        return value
    score=own-opp+sum(usable_reserve(c) for c in s.hand)
    score+=s.unknown_draws*1.65-s.enemy_hand*1.65+s.disruption_value
    # Active equipment is a commitment, not an additional flexible resource.
    # Set spells remain useful future options, discounted for delay and
    # exposure. Do not count them as current-turn spell resolutions.
    set_counts=Counter(s.set_spell_codes)
    for code in s.back:
        if set_counts[code]:
            set_counts[code]-=1
            score+=.7*usable_reserve(Card(code,0,0,0))
        else:
            score+=.95 if code in TRAPS else .25 if code in EQUIPS else .6
    score-=len(s.other_back)*.6
    score+=(s.life-s.enemy_life)/1800-s.risk
    # Reserve the mandatory draw. A deck-out next turn is not worth routine
    # development, but an immediate winning line can still use the last card.
    if s.deck==0:score-=90
    elif s.deck<=2:score-=(3-s.deck)*1.5
    if s.life<=0:return -1000
    if s.enemy_life<=0:return 1000
    # The cheapest excess cards will be discarded at the end of the turn.
    excess=max(0,len(s.hand)+s.unknown_draws-6)
    score-=sum(sorted([reserve_value(c,types,profile) for c in s.hand]+[1.65]*s.unknown_draws)[:excess])
    passing=BattleResult(s.own,s.opp,s.life,s.enemy_life)
    combat=projected_battle(s) if s.battle else passing
    score+=max(outcome_value(s,passing),outcome_value(s,combat))
    # Small positioning term retains sensible development even on empty boards.
    score+=sum(stat(m,m.in_attack)/9000 for m in s.own)
    if profile=="kaiba_deck":score+=(40-s.enemy_deck)*.25
    if profile=="kaiba_j":score+=sum(c==BOARD or c in MESSAGES for c in s.back)*2.5
    # A borrowed monster will leave our board AND return to the enemy.
    score-=sum(combat_value(m)*2.0 for m in s.own if m.slot in s.temporary)
    return score

def equip_context_allowed(s,code,m,opposing=False):
    """ATK manipulation must respect the target's position and timing.
    A face-up DEF monster's unchanged DEF is not a weaker blocker.
    With battle unavailable, a lone harmless live Wall is not a reason
    to expose equipment before the next turn."""
    if not m or not m.card or not m.face_up or m.effect_target_restricted:
        return False
    if code==82878489 and (opposing or not dict(s.card_attributes).get(m.card.code,0)&0x10):
        return False
    if opposing and code==22046459 and not m.in_attack:
        return False
    if not s.battle and not opposing:
        # Without a Battle Phase, wait unless a visible opposing attacker
        # can actually threaten the equipped monster on the next turn.
        # This also covers a completely empty opposing field.
        stat_now=m.card.attack if m.in_attack else m.card.defense
        if not any(t.card and t.face_up and not t.cannot_attack
                   and (t.in_attack or not t.cannot_change_position)
                   and t.card.attack>=stat_now for t in s.opp):
            return False
    return True


def dynamic_equip_bonus(code,monsters,back_count):
    """Both of these equips increase ATK and DEF by the same amount."""
    if code==UNITED_WE_STAND:
        return 800*sum(m.face_up for m in monsters)
    if code==MAGE_POWER:
        return 500*back_count
    return 0


def refresh_dynamic_equips(before,after):
    """Update surviving continuous equips as public field counts change."""
    common=Counter(before.equips)&Counter(after.equips)
    if not any(code in DYNAMIC_EQUIPS for _,_,_,code in common):
        return after
    if state_restrictions(before).spell_negated or state_restrictions(after).spell_negated:
        return after
    changes={}
    for (source,enemy,slot,code),n in common.items():
        if code not in DYNAMIC_EQUIPS:
            continue
        old=dynamic_equip_bonus(code,before.opp if source else before.own,
                                len(before.other_back if source else before.back))
        new=dynamic_equip_bonus(code,after.opp if source else after.own,
                                len(after.other_back if source else after.back))
        changes[enemy,slot]=changes.get((enemy,slot),0)+n*(new-old)
    def row(monsters,enemy):
        return tuple(replace(m,card=replace(m.card,attack=max(0,m.card.attack+changes[enemy,m.slot]),
                                            defense=max(0,m.card.defense+changes[enemy,m.slot])))
                     if m.card and changes.get((enemy,m.slot)) else m for m in monsters)
    return replace(after,own=row(after.own,False),opp=row(after.opp,True))


def equip_transition(s,code,m,opposing=False,*,already_in_back=None):
    row=s.opp if opposing else s.own
    # Native target prompts and modeled activations have already moved
    # the resolving equip into an S/T zone; direct tactical probes have
    # not. Account for the new card itself in Mage Power's count.
    if already_in_back is None:
        already_in_back=s.back.count(code)>sum(not source and linked==code for source,_,_,linked in s.equips)
    boost=EQUIPS[code]
    if code in DYNAMIC_EQUIPS:
        boost=dynamic_equip_bonus(code,s.own,len(s.back)+(not already_in_back))
    if code==22046459:
        original=dict(s.original_attacks).get(m.card.code,m.card.attack)
        # Change only original-ATK contribution; keep other equip bonuses.
        already=any(target_enemy==opposing and slot==m.slot and linked==code
                    for _,target_enemy,slot,linked in s.equips)
        boost=0 if already else original if s.life<s.enemy_life else -(original-original//2) if s.life>s.enemy_life else 0
    if m.card.code==93013676 and not m.disabled and not state_restrictions(s).monster_negated:boost+=500
    defense_boost=boost-(500 if m.card.code==93013676 and not m.disabled and not state_restrictions(s).monster_negated else 0) if code in DYNAMIC_EQUIPS else {82432018:-1000,98495314:500,64047146:700}.get(code,0)
    changed=tuple(replace(x,card=replace(x.card,attack=max(0,x.card.attack+boost),defense=x.card.defense+defense_boost)) if x==m else x for x in row)
    # Opponent can switch position or tribute the target; committed equips
    # have a modest exposure cost even when their immediate effect is useful.
    child=replace(s,**{"opp" if opposing else "own":changed},
                  equips=s.equips+((False,opposing,m.slot,code),),
                  risk=s.risk+(.25 if opposing else .1))
    if not already_in_back and (code in DYNAMIC_EQUIPS or any(
            linked in DYNAMIC_EQUIPS for _,_,_,linked in s.equips)):
        child=refresh_dynamic_equips(s,replace(child,back=child.back+(code,)))
    return child

def disruption_allowed(s,code):
    if not s.enemy_hand:return False
    if code==FORCEFUL_SENTRY:return True
    # Preserve at least 500 LP of margin instead of paying down to a
    # trivial burn/attack loss merely because the visible board is safe.
    if s.life<=1500:return False
    # Immediate board pressure makes the LP payment increasingly dangerous.
    incoming=sum(m.card.attack for m in s.opp if m.card and m.face_up and m.in_attack and not m.cannot_attack)
    shelter=max((stat(m,m.in_attack) for m in s.own),default=0)
    if s.life<=2500 and (not s.own or incoming>=s.life-1000 or incoming>shelter):
        return False
    # At any LP, reject a payment that puts us within visible lethal
    # (or worsens an already lethal empty/overmatched field). Use known
    # attackers only, not a guessed face-down monster.
    if incoming>=s.life-1000 and incoming>shelter:
        enemy=tuple(replace(m,in_attack=True) if not m.cannot_change_position else m
                    for m in s.opp if m.card and m.face_up)
        defenders=tuple(m for m in s.own if m.slot not in s.temporary or
                        any(not source and not target and slot==m.slot and k==45986603 for source,target,slot,k in s.equips))
        if not s.opposing_attack_declarations_blocked and SWORDS not in s.own_face_up_backrow:
            reply=battle_rollout(enemy,defenders,s.enemy_life,s.life,ready_slots(enemy))
            if s.life-reply.enemy_life>=s.life-1000:return False
    if code==DELINQUENT_DUO and s.enemy_hand==1:
        return s.life>=4000 and any(c.code in CRITICAL_HAND_CARDS for c in s.known_enemy_hand) and incoming<s.life-2000
    return True


def disruption_transition(s,c):
    code=c.code
    if not disruption_allowed(s,code):return None
    cost=0 if code==FORCEFUL_SENTRY else 1000
    removed=min(s.enemy_hand,2 if code==DELINQUENT_DUO else 1)
    # Confiscation and Sentry reveal the hand and allow deliberate selection.
    # This is modest expected value, not knowledge of a hidden card.
    information=(.65+min(.45,.12*s.enemy_hand)) if code!=DELINQUENT_DUO else .15
    # Sentry returns to deck, so there is no immediate graveyard resource.
    # It also puts the card back into the opponent's eventual draw pool.
    if code==FORCEFUL_SENTRY:information-=.15
    if cost:
        information-=max(0,(3500-s.life)/1500)
    t=replace(spend(s,c),enemy_hand=s.enemy_hand-removed,
              enemy_deck=s.enemy_deck+(1 if code==FORCEFUL_SENTRY else 0),
              known_enemy_hand=(),disruption_value=s.disruption_value+information)
    return change_life(t,life=t.life-cost)


def state_restrictions(s):
    return restrictions(s.own,s.opp,s.own_face_up_backrow,
                        s.other_back if s.active_other_backrow is None else s.active_other_backrow,
                        s.disabled_floodgates)


def refresh_gate_change(before,after):
    """Restore/suppress gate monsters when the projected backrow changes."""
    own,opp,_=project_gate_change(after.own,after.opp,state_restrictions(before),
                                 after.own_face_up_backrow,
                                 after.other_back if after.active_other_backrow is None else after.active_other_backrow,
                                 after.disabled_floodgates)
    return replace(after,own=own,opp=opp)


WALL_OF_ILLUSION=13945283
KISEITAI=4266839

def defensive_first(card,types):
    """Match the native low-ATK defender placement policy."""
    return card is not None and 1<=card.level<=4 and (
        card.code in (WALL_OF_ILLUSION,KISEITAI) or
        bool(types.get(card.code,0x11)&0x10) and
        card.attack<1500 and card.defense>=card.attack+500)

def defensive_attack_allowed(before,after,card,slot):
    """Use exactly the same immediate-payoff test in planning and play.
    Wall has a particularly valuable defensive effect: chip damage and
    destroying a weak attacker are not reasons to expose it."""
    if not before.battle or battle_restricted(before) or any(m.card is None for m in before.opp):
        return False
    if card.code==WALL_OF_ILLUSION and slot in before.temporary:
        return True
    baseline=projected_battle(before,rule_trades=True)
    if baseline.enemy_life<=0:
        return False
    battle=projected_battle(after,rule_trades=True)
    if battle.life>0 and battle.enemy_life<=0:
        return True
    if card.code in (WALL_OF_ILLUSION,KISEITAI):
        return False
    return (card.attack>=1000 and battle.life>=baseline.life
            and len(battle.opp)<len(baseline.opp)
            and any(attacker==slot for attacker,_ in battle.moves))

def transitions(s,types):
    for key,child in _transitions(s,types):
        yield key,refresh_dynamic_equips(s,child)


def _transitions(s,types):
    # Every transition is a prediction, never a native response.
    limits=state_restrictions(s)
    for source in s.own:
        if source.card and source.card.code==RELINQUISHED and not limits.monster_negated:
            targets=[(absorption_rank(target,s.original_attacks,s.original_defenses),target) for target in s.opp]
            best=max((rank for rank,_ in targets),default=-10000)
            for rank,target in targets:
                if rank!=best or rank<=-10000:continue
                child=absorb_monster(s,source,target)
                if child is not None:yield ("activate",RELINQUISHED),child
    for m in s.own:
        if not m.card or m.slot in s.position_locks or m.cannot_change_position:continue
        if not m.face_up and requires_flip_resolution(m.card,types):
            # Unmodeled flip resolutions remain native/tactical choices,
            # but cannot supply fictitious ATK to a predicted lethal line.
            continue
        if not m.face_up and m.slot in s.temporary and harmful_borrowed_flip(m.card,s.opp,len(s.hand),s.enemy_hand):
            continue
        changed=replace(m,face_up=True,in_attack=not m.in_attack)
        child=replace(s,own=tuple(changed if x==m else x for x in s.own),
                      position_locks=tuple(sorted(set(s.position_locks)|{m.slot})))
        if changed.in_attack and m.card.code in (WALL_OF_ILLUSION,KISEITAI) and not defensive_attack_allowed(s,child,m.card,m.slot):
            continue
        yield ('reposition',m.card.code),child
    if s.normal:
        for c in sorted(set(s.hand),key=lambda c:c.code):
            if not types.get(c.code,0)&1 or types.get(c.code,0)&(0x40|0x80|0x2000|0x800000|0x4000000|0x2000000):continue
            n=0 if c.level<=4 else 1 if c.level<=6 else 2
            # A granted enemy tribute is a real option, not a controlled monster.
            pool=tuple((False,m) for m in s.own)+tuple((True,m) for m in s.opp if m.slot in s.external_tributes)
            for trib in combinations(pool,n):
                # Match the shared Invitation material policy. Direct
                # enemy release via Soul Exchange is removal, not a loss
                # of a controlled high-level monster.
                if c.code==52675689 and any(not enemy and m.card and m.card.level>=5 for enemy,m in trib):continue
                own_slots=tuple(m.slot for enemy,m in trib if not enemy)
                opp_slots=tuple(m.slot for enemy,m in trib if enemy)
                if len(opp_slots)>1 or (n and s.external_tributes and not opp_slots):continue
                t=remove_field(s,own_slots,opp_slots)
                t=replace(t,hand=remove(t.hand,c),normal=False,
                          grave=t.grave+tuple(m.card for enemy,m in trib if not enemy and m.card),
                          other_grave=t.other_grave+tuple(m.card for enemy,m in trib if enemy and m.card))
                # Match the fixed native placement policy for FLIP monsters.
                for atk in ((False,) if requires_flip_resolution(c,types) or (s.opening_turn and 1<=c.level<=4 and c.defense>c.attack) else (True,False)):
                    if any(not enemy and not relinquished_tribute_allowed(m,c,s.opp,s.life,
                                m.slot in s.temporary,not atk) for enemy,m in trib):continue
                    q=summon(t,c,atk)
                    if q:
                        if atk and defensive_first(c,types) and not defensive_attack_allowed(s,q,c,slot(t)):
                            continue
                        yield ("normal_summon" if atk else "set_monster",c.code),q
    source_state=s
    # Model a previously set Spell when it can now be activated. It is
    # temporarily moved into the existing spend path, not drawn again.
    candidates=[(c,False) for c in sorted(set(s.hand),key=lambda c:c.code)]
    candidates.extend((c,True) for c in sorted(set(s.ready_set_spells),key=lambda c:c.code))
    for c,from_set in candidates:
        s=source_state
        code=c.code
        typ=types.get(code,0)
        if not from_set and typ&4 and len(s.back)<5 and not limits.trap_negated:
            yield ("set_spell_trap",code),replace(s,hand=remove(s.hand,c),back=s.back+(code,))
        # Anti-Spell preparation is modeled as a delayed reserve. A card
        # set here never enters ready_set_spells during this turn.
        if not from_set and typ&2 and limits.spell_delayed and not limits.spell_negated and len(s.back)<4:
            from ai.card_strength import base_strength
            if code not in s.set_spell_codes and base_strength(c,types)>=35:
                yield ("set_spell_trap",code),replace(s,hand=remove(s.hand,c),back=s.back+(code,),
                                                      set_spell_codes=s.set_spell_codes+(code,))
        if typ&2 and (limits.spell_negated or limits.spell_prohibited or limits.spell_delayed and not from_set):
            continue
        if typ&4 and limits.trap_negated:continue
        if from_set:
            if code not in s.back or code not in s.set_spell_codes:continue
            s=replace(s,hand=s.hand+(c,),back=remove(s.back,code),ready_set_spells=remove(s.ready_set_spells,c),
                      set_spell_codes=remove(s.set_spell_codes,code))
        if code==SOUL_EXCHANGE and s.normal and s.opp and s.battle and not s.external_tributes:
            # Evaluate the complete tribute setup; battle is forfeited.
            excluded=0x40|0x80|0x2000|0x800000|0x4000000|0x2000000
            for target in s.opp:
                for boss in set(s.hand):
                    if boss.level<=4 or not types.get(boss.code,0)&1 or types.get(boss.code,0)&excluded:
                        continue
                    needed=1 if boss.level>=7 else 0
                    for trib in combinations(s.own,needed):
                        t=remove_field(spend(s,c),tuple(m.slot for m in trib),(target.slot,))
                        t=replace(t,hand=remove(t.hand,boss),normal=False,battle=False,
                                  grave=t.grave+tuple(m.card for m in trib if m.card),
                                  other_grave=t.other_grave+((target.card,) if target.card else ()))
                        for attack in (True,False):
                            child=summon(t,boss,attack)
                            if child:yield ("activate",code),child
        elif code in REBORN and slot(s)!=None and (code!=70828912 or s.life>800):
            candidates=[]
            for enemy,grave in ((False,s.grave),(True,s.other_grave if code!=70828912 else ())):
                for target in sorted(set(grave),key=lambda c:c.code):
                    if not types.get(target.code,0)&1 or types.get(target.code,0)&(0x40|0x80|0x2000|0x800000|0x4000000|0x2000000):continue
                    candidates.append((enemy,target))
            # Match the fixed Monster Reborn targeting rule. Do not model a
            # weaker sacrificial revival that the native controller will not
            # choose. This list is approximate; the native prompt determines
            # the actually legal candidates when the card resolves.
            if code in MONSTER_REBORN and candidates:
                strongest=max(target.attack for _,target in candidates)
                candidates=[(enemy,target) for enemy,target in candidates if target.attack==strongest]
            for enemy,target in candidates:
                t=spend(s,c)
                t=replace(t,grave=remove(t.grave,target) if not enemy else t.grave,other_grave=remove(t.other_grave,target) if enemy else t.other_grave)
                if code==70828912:t=change_life(t,life=t.life-800)
                for attack in ((True,) if code==70828912 else (False,) if s.opening_turn and 1<=target.level<=4 and target.defense>target.attack else (True,False)):
                    child=summon(t,target,attack)
                    if child:
                        if not attack:
                            child=replace(child,own=tuple(replace(m,face_up=True) if m.slot==slot(s) else m for m in child.own))
                        if code==70828912:
                            child=replace(child,grave=remove(child.grave,c),back=child.back+(code,),
                                          equips=child.equips+((False,False,slot(s),code),))
                        yield ("activate",code),child
        elif code in CONTROL and slot(s)!=None:
            for m in s.opp:
                if not m.card and code!=CHANGE_OF_HEART:continue
                t=spend(s,c); i=slot(t)
                if code in EQUIPPED_CONTROL:
                    if len(t.back)>=5 or not m.face_up:continue
                    t=replace(t,grave=remove(t.grave,c),back=t.back+(code,),risk=t.risk+.7)
                if code==87910978:
                    if t.life<=800 or not m.face_up:continue
                    t=change_life(t,life=t.life-800)
                links=tuple((source,False,i,ec) if enemy and target_slot==m.slot else (source,enemy,target_slot,ec)
                            for source,enemy,target_slot,ec in t.equips)
                if code in EQUIPPED_CONTROL:links+=((False,False,i,code),)
                t=replace(t,opp=remove(t.opp,m),own=t.own+(replace(m,slot=i,protected_against=()),),equips=links,
                          temporary=t.temporary+((i,) if code in TEMPORARY_CONTROL else ()))
                yield ("activate",code),t
        elif code in EQUIPS and len(s.back)<5:
            committed=replace(s,hand=remove(s.hand,c),back=s.back+(code,))
            for opposing,row in ((False,s.own),(True,s.opp)):
                for m in row:
                    if not equip_context_allowed(s,code,m,opposing):continue
                    child=equip_transition(committed,code,m,opposing,already_in_back=True)
                    # Secure control first. Never invest a beneficial equip
                    # in an enemy monster on the assumption a later steal works.
                    changed=next(x for x in (child.opp if opposing else child.own) if x.slot==m.slot)
                    if opposing and changed.card.attack>=m.card.attack:continue
                    yield ("activate",code),child
        elif code==POLY:
            for f in s.extra:
                if f.code not in FUSIONS:continue
                for group in material_sets(s,FUSIONS[f.code]):
                    t=material_spend(s,group)
                    t=replace(spend(t,c),extra=remove(t.extra,f))
                    q=summon(t,f)
                    if q:
                        # Keep exact public material locations and identities
                        # for continuation after the activation is committed.
                        yield ("activate",code),replace(q,last_fusion=(f.code,tuple((2 if where=="h" else 4,i,m.code) for where,i,m in group)))
        elif code==RITUAL:
            if limits.monster_negated or not any(not m.effect_target_restricted for m in s.opp):
                continue
            for ritual_index,r in enumerate(s.hand):
                if r.code!=RELINQUISHED:continue
                # Black Illusion Ritual needs one or more levels; any single
                # positive-level monster suffices. Another copy is a legal
                # material, but the selected Ritual Monster itself is not.
                pool=[("h",i,m) for i,m in enumerate(s.hand)
                      if i!=ritual_index and m.level>=1 and types.get(m.code,0)&1]
                pool += [("f",m.slot,m.card) for m in s.own if m.card and m.card.level>=1]
                def cost(entry):
                    where,i,m=entry
                    field=next((x for x in s.own if x.slot==i),None) if where=="f" else None
                    return ritual_material_cost(m,s.hand,s.own_deck_counts,types,field,
                                                where=="f" and i in s.temporary)
                cheapest=min((cost(entry) for entry in pool),default=0)
                for where,i,m in pool:
                    extra_cost=max(0,cost((where,i,m))-cheapest)
                    t=material_spend(s,((where,i,m),))
                    # An expensive material must earn back its opportunity
                    # cost through a genuinely better tactical continuation.
                    t=replace(t,risk=t.risk+extra_cost/25)
                    # Remove the spell and then the Ritual Monster from
                    # the resulting hand. Using the pre-spend hand here
                    # resurrected the spent spell in the simulated hand,
                    # making the planner classify this as a retained spell.
                    t=spend(t,c)
                    t=replace(t,hand=remove(t.hand,r))
                    attack=prefer_attack(t.life,t.opp)
                    child=summon(t,r,attack)
                    if child and len(child.back)<5:
                        # Ritual defense is face-up, unlike a Normal Set.
                        new_slot=slot(t)
                        child=replace(child,own=tuple(replace(x,face_up=True) if x.slot==new_slot else x for x in child.own))
                        yield ("activate",code),replace(child,last_ritual=(r.code,((2 if where=="h" else 4,i,m.code),),attack))
        elif code==12580477 and s.opp:
            yield ("activate",code),remove_field(spend(s,c),enemy_slots=tuple(m.slot for m in s.opp if not m.effect_protection))
        elif code==5318639:
            # MST can remove a public restriction on either side, including
            # our own Anti-Spell. Never model removing unknown cards as a
            # guaranteed unlock; Imperial Order already vetoed this Spell.
            for opposing,row in ((True,s.other_back),(False,s.own_face_up_backrow)):
                for target in sorted(set(x for x in row if x==SWORDS or x in BACKROW_GATES or opposing and x in {45986603,70828912})):
                    if opposing:
                        active=s.active_other_backrow
                        t=replace(spend(s,c),other_back=remove(s.other_back,target),
                                  active_other_backrow=remove(active,target) if active is not None and target in active else active)
                        if target==SWORDS and SWORDS not in t.other_back:
                            t=replace(t,own=tuple(replace(m,cannot_attack=False) if m.slot in s.swords_locked_slots else m for m in t.own),swords_locked_slots=())
                    else:
                        t=replace(spend(s,c),back=remove(s.back,target),
                                  own_face_up_backrow=remove(s.own_face_up_backrow,target))
                    if opposing and target in {45986603,70828912}:
                        links=[link for link in t.equips if link[0] and link[3]==target]
                        # Duplicate equips cannot be distinguished by code
                        # alone; leave ambiguous instances to native tactics.
                        if len(links)!=1:continue
                        link=links[0]
                        _,enemy,i,ec=link
                        t=replace(t,equips=tuple(x for x in t.equips if x!=link))
                        row=t.opp if enemy else t.own
                        m=next((m for m in row if m.slot==i),None)
                        if m is None:continue
                        if ec==70828912:
                            if not m.effect_protection:t=remove_field(t,() if enemy else (i,),(i,) if enemy else ())
                        elif enemy:
                            new_slot=slot(t)
                            if new_slot is None:continue
                            # Return the controlled monster; preserve other
                            # equip links on it, with their target relocated.
                            t=replace(t,opp=remove(t.opp,m),own=t.own+(replace(m,slot=new_slot,protected_against=()),),
                                      equips=tuple((source,False,new_slot,code2) if target_enemy and j==i else (source,target_enemy,j,code2)
                                                   for source,target_enemy,j,code2 in t.equips))
                        else:continue
                    t=refresh_gate_change(s,t)
                    yield ("activate",code),t
        elif code in SWEEP and code!=12580477 and s.other_back:
            # Do not project stale equipped ATK after destroying the equip.
            # Ordinary printed stats are a conservative approximation here.
            cleared=tuple(link for link in s.equips if link[0] or code==19613556)
            originals=dict(s.original_attacks)
            def restore(row,enemy):
                affected={i for _,target,i,ec in cleared if target==enemy and ec in EQUIPS}
                absorbed={(i,ec) for _,target,i,ec in cleared if target==enemy}
                return tuple(lose_absorbed_card(m) if m.card and m.absorbed_card>=0 and (m.slot,m.absorbed_card) in absorbed
                             else replace(m,card=replace(m.card,attack=originals.get(m.card.code,m.card.attack)))
                             if m.card and m.slot in affected else m for m in row)
            # If a sweep breaks a control/revival equip, its monster may
            # leave the field. Avoid treating this as a proven lethal line.
            t=spend(s,c)
            t=replace(t,other_back=(),back=() if code==19613556 else s.back,
                      own=restore(t.own,False),opp=restore(t.opp,True),
                      equips=tuple(link for link in t.equips if link not in cleared),
                      own_face_up_backrow=() if code==19613556 else t.own_face_up_backrow,
                      active_other_backrow=(),
                      ready_set_spells=() if code==19613556 else t.ready_set_spells,
                      set_spell_codes=() if code==19613556 else t.set_spell_codes)
            for source,enemy,i,ec in cleared:
                if ec==70828912:
                    t=remove_field(t,() if enemy else (i,),(i,) if enemy else ())
                elif ec==45986603:
                    row=t.opp if enemy else t.own
                    m=next((m for m in row if m.slot==i),None)
                    if m:
                        dest=t.own if enemy else t.opp
                        new_slot=next((j for j in range(5) if all(x.slot!=j for x in dest)),None)
                        t=remove_field(t,() if enemy else (i,),(i,) if enemy else ())
                        if new_slot is not None:
                            t=replace(t,**{"own" if enemy else "opp":dest+(replace(m,slot=new_slot,protected_against=()),)})
            if SWORDS in s.other_back and SWORDS not in t.other_back:
                t=replace(t,own=tuple(replace(m,cannot_attack=False) if m.slot in s.swords_locked_slots else m for m in t.own),swords_locked_slots=())
            t=refresh_gate_change(s,t)
            yield ("activate",code),t
        elif code in (55144522,79571449,70368879):
            n=3 if code==79571449 else 2 if code==55144522 else 1
            if s.deck>=n:
                t=replace(spend(s,c),deck=s.deck-n,unknown_draws=s.unknown_draws+(1 if code==79571449 else n))
                if code==70368879:t=change_life(t,enemy_life=s.enemy_life+1000)
                yield ("activate",code),t
        elif code in HAND_DISRUPTION:
            t=disruption_transition(s,c)
            if t is not None:yield ("activate",code),t

class PlanScores(dict):
    """Relative resource gains plus independently ranked actual terminal outcomes."""
    def __init__(self):
        super().__init__()
        self.outcomes={}


def action_intent(before, after, key):
    """Describe only the concrete native sub-choice of a modeled first action."""
    action,code=key
    old_own={m.slot:m for m in before.own}
    new_own={m.slot:m for m in after.own}
    removed=tuple(m.slot for m in before.own if m.slot not in new_own or
                  (new_own[m.slot].card.code if new_own[m.slot].card else None)!=(m.card.code if m.card else None))
    removed_enemy=tuple(m.slot for m in before.opp if all(x.slot!=m.slot for x in after.opp))
    if action in ("normal_summon","set_monster"):
        # A summoned monster can reuse one of the tribute slots.
        # The newly summoned slot is explicitly locked by summon().
        if code in [m.card.code for m in before.own if m.card]:
            # Same-code replacement is ambiguous; leave native tribute ranking.
            return {}
        return {"role":"tribute","slots":removed,"enemy_slots":removed_enemy}
    if action=="activate" and code==RITUAL and after.last_ritual:
        ritual,materials,attack=after.last_ritual
        return {"role":"ritual","code":ritual,"materials":materials,"attack":attack}
    if action=="activate" and code==RELINQUISHED and after.last_absorb:
        source,target=after.last_absorb
        return {"role":"control","slot":target,"opposing":True,"source_slot":source}
    if action=="activate" and code==POLY and after.last_fusion:
        fusion,materials=after.last_fusion
        return {"role":"fusion","code":fusion,"materials":materials}
    if action=="activate" and code==5318639:
        for opposing,old,new in ((True,before.other_back,after.other_back),(False,before.own_face_up_backrow,after.own_face_up_backrow)):
            lost=Counter(old)-Counter(new)
            for target in (SWORDS,45986603,70828912,*sorted(BACKROW_GATES)):
                if lost[target]:return {"role":"remove_backrow_lock","code":target,"opposing":opposing}
    if action=="activate" and code in REBORN:
        own=Counter(c.code for c in before.grave)-Counter(c.code for c in after.grave)
        enemy=Counter(c.code for c in before.other_grave)-Counter(c.code for c in after.other_grave)
        for opposing,counts in ((False,own),(True,enemy)):
            if counts:
                target=min(counts)
                revived=next((m for m in after.own if m.slot not in old_own and m.card and m.card.code==target),None)
                return {"role":"revive","code":target,"opposing":opposing,
                        "attack":revived.in_attack if revived is not None else True}
    if action=="activate" and code in EQUIPS:
        if after.equips:
            _,enemy,slot,ec=after.equips[-1]
            if ec==code:return {"role":"equip","slot":slot,"opposing":enemy}
    if action=="activate" and code in CONTROL|{SOUL_EXCHANGE} and len(removed_enemy)==1:
        return {"role":"control","slot":removed_enemy[0],"opposing":True}
    return {}


def intent_matches(choice, intent):
    role=intent.get("role")
    if role=="fusion":
        return choice.action=="fusion_target" and choice.card is not None and choice.card.code==intent["code"]
    if role=="ritual":
        if choice.action=="ritual_target":
            return choice.card is not None and choice.card.code==intent["code"]
        if choice.action in ("summon_attack","summon_defense"):
            return (choice.card is not None and choice.card.code==intent["code"] and
                    (choice.action=="summon_attack")==intent.get("attack",True))
        if choice.action in ("tribute","discard","select_toggle","effect_target") and not choice.opposing_target and choice.card is not None:
            return any(zone==choice.target_zone and code==choice.card.code and (zone==2 or slot==choice.slot)
                       for zone,slot,code in intent["materials"])
        return False
    if role in ("remove_swords","remove_backrow_lock"):
        return choice.action=="effect_target" and choice.opposing_target==intent.get("opposing",True) and choice.target_zone==8 and choice.card is not None and choice.card.code==intent.get("code",SWORDS)
    if role=="revive":
        if choice.card is None or choice.card.code!=intent["code"]:return False
        if choice.action=="grave_target":return choice.opposing_target==intent["opposing"]
        return choice.action==("summon_attack" if intent.get("attack",True) else "summon_defense")
    if role=="equip":
        return choice.action=="equip_target" and choice.slot==intent["slot"] and choice.opposing_target==intent["opposing"]
    if role=="control":
        return choice.action in ("effect_target","select_toggle","equip_target") and choice.target_zone==4 and choice.opposing_target and choice.slot==intent["slot"]
    if role=="tribute":
        if choice.action=="tribute_group":
            return not intent.get("enemy_slots") and set(choice.slots)==set(intent["slots"])
        if choice.action=="tribute":
            return choice.slot in intent["enemy_slots" if choice.opposing_target else "slots"]
    return False


def fusion_material_priority(intent, choice, selected, player):
    """Match only native legal candidates to the predicted material group."""
    if intent.get("role")!="fusion":return False
    # Activating Poly can shift hand indices. Identical hand copies are
    # interchangeable, while field material slots identify distinct bodies.
    def key(zone,slot,code):
        return (zone,-1 if zone==2 else slot,code)
    planned=Counter(key(*x) for x in intent["materials"])
    picked=Counter(key(target[1],target[2],code) for target,code in selected if target[0]==player)
    if picked-planned:return False
    if choice.action=="finish_selection":return bool(picked) and picked==planned
    if choice.action in ("select_toggle","discard","effect_target") and not choice.opposing_target and choice.card is not None:
        return (planned-picked)[key(choice.target_zone,choice.slot,choice.card.code)]>0
    return False


def fusion_group_indices(intent,targets,codes,player,bounds):
    if intent.get("role") not in ("fusion","ritual"):return None
    def key(zone,slot,code):
        return (zone,-1 if zone==2 else slot,code)
    needed=Counter(key(*x) for x in intent["materials"])
    picked=[]
    for i,(target,code) in enumerate(zip(targets,codes)):
        item=key(target[1],target[2],code)
        if target[0]==player and needed[item]>0:
            needed[item]-=1
            picked.append(i)
    if any(needed.values()) or not bounds[0]<=len(picked)<=bounds[1]:
        return None
    return tuple(picked)


def plan(view,choices,profile,width=16,depth=4,diagnostics=None,budget=None):
    token=active_budget.set(budget if budget is not None else PredictionBudget())
    try:
        return _plan(view,choices,profile,width,depth,diagnostics)
    except PlanningLimit:
        # Even the initial evaluation can exhaust a very small budget. Keep
        # expensive hand resources rather than claiming an unsearched payoff.
        result=PlanScores()
        for c in choices:
            key=(c.action,c.card.code if c.card else c.source_code)
            if c.action=="activate" and key[1] in set(EQUIPS)|REBORN|CONTROL|SWEEP|{POLY,RITUAL,SOUL_EXCHANGE}:
                result[key]=-5.0
                if diagnostics is not None:
                    diagnostics[key]={"gain":-5.0,"sequence":(),"budget_exhausted":True}
        return result
    finally:
        active_budget.reset(token)


def _plan(view,choices,profile,width,depth,diagnostics):
    root=initial(view); types=dict(view.card_types)
    # Native legal actions are authoritative. In particular, Main Phase 1
    # does not by itself establish the right to conduct a Battle Phase.
    allowed={(c.action,c.card.code if c.card else c.source_code) for c in choices}
    base=evaluate(root,profile); best=PlanScores()
    modeled={c.code for c in (*root.hand,*root.ready_set_spells) if c.code in set(EQUIPS)|REBORN|CONTROL|SWEEP|{POLY,RITUAL,SOUL_EXCHANGE,55144522,79571449,70368879,44763025,17375316,42829885,5318639}}
    if not (SWORDS in root.other_back or {45986603,70828912}.intersection(root.other_back) or BACKROW_GATES.intersection((*root.other_back,*root.own_face_up_backrow))):
        modeled.discard(5318639)
    activation_keys={key for key in allowed if key[0]=='activate' and key[1] in modeled}
    best.update({key:-5.0 for key in activation_keys})
    retained={key:0.0 for key in activation_keys}
    spent_best={key:float('-inf') for key in activation_keys}
    root_counts=Counter(c.code for c in root.hand)+Counter(root.set_spell_codes)
    paths={}; spent_paths={}; retained_paths={}
    frontier=[(root,None,(),{},0)]
    def terminal(state,score,length,intent,uncertain):
        battle=projected_battle(state) if state.battle else BattleResult(state.own,state.opp,state.life,state.enemy_life)
        unknown=uncertain or any(unknown_set(m) and any(target==m.slot for _,target in battle.moves) for m in state.opp)
        # Report which known original attack threats were removed by the
        # complete predicted line, not merely which weak targets were hit.
        cleared_threats=tuple(m.slot for m in root.opp
            if m.face_up and m.in_attack and m.card
            and not any(n.slot==m.slot for n in battle.opp))
        return {"cleared_threat_slots":cleared_threats,
                "lethal":battle.enemy_life<=0 and battle.life>0,"uncertain":bool(unknown),
                "length":length,"remaining_lp":battle.enemy_life,"own_lp":battle.life,
                "gain":score,"intent":intent,"battle_attacks":battle.moves,
                "resolution_boundary":any(interrupts_battle(m) and any(target==m.slot for _,target in battle.moves) for m in state.opp),
                "attack_cost_per_attack":attack_cost(state),"cards_milled":battle.milled,
                "deck_after_battle":state.deck-battle.milled,
                "battle_restricted":battle_restricted(state),
                "battle_value":outcome_value(state,battle) if state.battle and battle.moves else 0.0}
    def rank(outcome):
        if outcome["lethal"]:
            return (2 if not outcome["uncertain"] else 1,-outcome["length"],outcome["gain"])
        return (0,0,outcome["gain"])
    if ("battle_phase",0) in allowed and root.battle:
        best.outcomes["battle_phase",0]=terminal(root,0,0,{},False)
    exhausted=False
    for level in range(depth):
        next_nodes=[]
        for state,first,history,first_intent,uncertain in frontier:
            for key,child in transitions(state,types):
                if child is None or (first is None and key not in allowed):continue
                # Do not use cards the engine currently forbids at the root.
                origin=first or key
                intent=first_intent if first is not None else action_intent(state,child,key)
                # Unknown flip effects and unknown sets are never facts.
                # A known battle-destroyed monster with a triggered effect may
                # still alter the plan; native resolutions always replan.
                try:
                    active_budget.get().check()
                    score=evaluate(child,profile)-base-.12*level
                    outcome=terminal(child,score,level+1,intent,uncertain)
                except PlanningLimit:
                    exhausted=True
                    break
                old=best.outcomes.get(origin)
                if old is None or rank(outcome)>rank(old):
                    best.outcomes[origin]=outcome
                if diagnostics is not None:
                    step={"action":key[0],"code":key[1],"own_after":[{"slot":m.slot,"code":m.card.code if m.card else None,"attack":m.card.attack if m.card else None,"defense":m.card.defense if m.card else None,"in_attack":m.in_attack,"face_up":m.face_up} for m in child.own],"opposing_after":[{"slot":m.slot,"code":m.card.code if m.card else None,"attack":m.card.attack if m.card else None,"in_attack":m.in_attack,"face_up":m.face_up} for m in child.opp],"life":child.life,"opposing_life":child.enemy_life,"evaluation_gain":score}
                    if child.battle:
                        step["battle_preview"]={"attacks":outcome["battle_attacks"],"life":outcome["own_lp"],"opposing_life":outcome["remaining_lp"],"estimated_unknown_targets":outcome["uncertain"]}
                    history_next=history+(step,)
                    if score>best.get(origin,-1000):paths[origin]=history_next
                else:history_next=()
                best[origin]=max(best.get(origin,-1000),score)
                counts=Counter(c.code for c in child.hand)+Counter(child.set_spell_codes)
                for activation in activation_keys:
                    if counts[activation[1]]>=root_counts[activation[1]]:
                        if diagnostics is not None and score>retained[activation]:retained_paths[activation]=history_next
                        retained[activation]=max(retained[activation],score)
                    elif origin==activation:
                        if diagnostics is not None and score>spent_best[activation]:spent_paths[activation]=history_next
                        spent_best[activation]=max(spent_best[activation],score)
                next_nodes.append((rank(outcome),child,origin,history_next,intent,uncertain))
            if exhausted:break
        if exhausted:break
        next_nodes.sort(key=lambda x:x[0],reverse=True)
        seen=set();frontier=[];origins=set()
        # Keep diversity across first actions so one attractive spell cannot
        # crowd out all alternate orderings before their payoff is visible.
        for _,child,origin,history,intent,uncertain in next_nodes:
            if (child,origin) in seen:continue
            if len(frontier)>=width and origin in origins:continue
            seen.add((child,origin));origins.add(origin)
            frontier.append((child,origin,history,intent,uncertain))
            if len(frontier)>=width*2:break
        if not frontier:break
    for activation in activation_keys:
        best[activation]=max(-10.0,spent_best[activation]-retained[activation])
    if diagnostics is not None:
        for key,gain in best.items():
            record={"gain":gain,"sequence":spent_paths.get(key,()) if key in activation_keys else paths.get(key,())}
            if key in activation_keys:
                record.update(retain_sequence=retained_paths.get(key,()),retain_gain=retained[key],spend_gain=spent_best[key] if spent_best[key]!=float('-inf') else None)
            if key in best.outcomes:record["outcome"]=best.outcomes[key]
            if exhausted:record["budget_exhausted"]=True
            diagnostics[key]=record
        if ("battle_phase",0) in best.outcomes:
            diagnostics["battle_phase",0]={"gain":0,"sequence":(),"outcome":best.outcomes["battle_phase",0],"budget_exhausted":exhausted}
    return best
