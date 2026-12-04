"""Compositional early-era card strength for deliberate hand removal.

Traits describe independently useful effects; negative traits describe
real costs or restrictions. An effect is annotated once, and changing its
weight updates every card using it. This is intentionally not an automatic
natural-language or Lua effect classifier. Keep unusual cards in OVERRIDES.
Scores are not activation desirability, deck legality, or a full board search.
"""
from collections import Counter
from engine.resources import IMPERIAL_ORDER_PRINTS

RITUAL_PAIRS={64631466:41426869}
DELINQUENT_DUO=44763025

EFFECT_WEIGHTS={
    "draw":44, "discard_self":-18, "discard_opponent":40,
    "select_opponent_hand":26, "reveal_hand":14, "return_to_deck":10,
    "search_monster":48, "broad_search":20, "narrow_search":-12,
    "search_spell":45, "search_copy":26, "recruit":38,
    "revive":82, "steal":88, "temporary_control":-5,
    "remove_monster":45, "remove_backrow":48, "banish":6,
    "wipe_monsters":84, "wipe_backrow":83, "symmetric_wipe":-6,
    "board_reset":60, "hand_reset":45, "negate_effect":36,
    "continuous_negation":58, "activation_delay":50,
    "battle_protection":22, "damage_prevention":19, "end_battle":32,
    "effect_protection":18, "reflect_damage":15, "position_lock":24,
    "position_change":6, "summon_self":25, "summon_other":25,
    "boost_500":12, "boost_1000":27, "reusable":12,
    "burn_500":10, "conditional":-12, "requires_partner":-20,
    "tribute":-15, "pay_1000_lp":-10, "pay_lp":-6,
    "opponent_lp_gain":-5, "maintenance":-8, "one_turn":-8,
    "flip_delay":-5, "random":-9, "decay":-6, "both_players":-6,
    "topdeck_recovery":6, "optional_recovery":4, "flexible_timing":12,
    "recover_spell":45, "recover_trap":36, "mill":16, "battle_trigger":-6,
}

# Each tuple is a composable collection of (trait, count). A repeated
# trait can represent several cards drawn, or independent effects.
CARD_TRAITS={
    55144522:(("draw",2),), # Pot of Greed
    79571449:(("draw",3),("discard_self",2)), # Graceful Charity
    44763025:(("discard_opponent",2),("pay_1000_lp",1),("random",1)),
    17375316:(("discard_opponent",1),("select_opponent_hand",1),("reveal_hand",1),("pay_1000_lp",1)),
    42829885:(("discard_opponent",1),("select_opponent_hand",1),("reveal_hand",1),("return_to_deck",1)),
    83764718:(("revive",1),),83764719:(("revive",1),),
    70828912:(("revive",1),("pay_lp",1)),
    4031928:(("steal",1),("temporary_control",1)),
    45986603:(("steal",1),("opponent_lp_gain",1)),
    12580477:(("wipe_monsters",1),),
    53129443:(("wipe_monsters",1),("symmetric_wipe",1)),
    19613556:(("wipe_backrow",1),("symmetric_wipe",1)),
    18144506:(("wipe_backrow",1),),18144507:(("wipe_backrow",1),),
    5318639:(("remove_backrow",1),("flexible_timing",1)),
    60082869:(("remove_backrow",1),), # Dust Tornado
    17449108:(("remove_backrow",1),("banish",1),("conditional",1)), # Nobleman of Extermination
    71044499:(("remove_monster",1),("banish",1),("conditional",1)),
    79759861:(("remove_monster",1),("discard_self",1)),
    56830749:(("remove_monster",1),("tribute",1),("conditional",1)),
    78010363:(("search_monster",1),("broad_search",1)), # Witch
    26202165:(("search_monster",1),("broad_search",1)), # Sangan
    23401839:(("search_monster",1),("narrow_search",1)), # Senju
    57617178:(("search_spell",1),("narrow_search",1)), # Sonic Bird
    83011277:(("recruit",1),("battle_trigger",1)),
    83011278:(("recruit",1),("battle_trigger",1)), # Mystic Tomato
    95178994:(("recruit",1),("burn_500",1),("battle_trigger",1)), # Giant Germ
    95956346:(("recruit",1),("battle_trigger",1)), # Shining Angel
    31786629:(("search_copy",2),("discard_self",1)),
    34124316:(("board_reset",1),("summon_other",1),("both_players",1),("flip_delay",1)),
    78706415:(("board_reset",1),("hand_reset",1),("both_players",1),("flip_delay",1)),
    33508719:(("hand_reset",1),("draw",1),("both_players",1),("flip_delay",1)),
    31560081:(("recover_spell",1),("broad_search",1),("flip_delay",1)),
    28933734:(("recover_trap",1),("flip_delay",1)),
    54652250:(("remove_monster",1),("flip_delay",1)),
    7089711:(("remove_monster",1),("flip_delay",1),("conditional",1)),
    81480460:(("remove_monster",1),("reusable",1),("random",1)),
    81480461:(("remove_monster",1),("reusable",1),("random",1)),
    66362965:(("summon_self",1),("conditional",1)), # Fiend Megacyber
    52675689:(("position_lock",1),), # Invitation to a Dark Sleep
    54912977:(("remove_monster",1),("conditional",1),("summon_other",1),("requires_partner",1)), # Ancient Lamp
    51275027:(("end_battle",1),("battle_trigger",1)), # Unhappy Maiden
    93013676:(("boost_500",1),("requires_partner",1)), # Maha Vailo
    50259460:(("requires_partner",1),), # Versago, Fusion substitute
    81843628:(("mill",2),("flip_delay",1)),
    40619825:(("boost_1000",1),("optional_recovery",1)), # Axe of Despair
    65169794:(("boost_500",1),("burn_500",1)), # Black Pendant
    98495314:(("boost_500",1),("topdeck_recovery",1)), # Sword of Deep-Seated
    64047146:(("boost_500",1.4),("topdeck_recovery",1)),
    99597615:(("boost_500",1.4),("topdeck_recovery",1),("pay_lp",1)),
    83225447:(("boost_500",1.4),("decay",1)),
    22046459:(("boost_1000",1.4),("conditional",1)), # Megamorph
    68540058:(("boost_500",.6),("boost_1000",1),("conditional",1)),
    68540059:(("boost_500",.6),("boost_1000",1),("conditional",1)), # Metalmorph
    18807108:(("position_lock",1),("reusable",1)),18807109:(("position_lock",1),("reusable",1)),
    44095762:(("wipe_monsters",1),("conditional",1)),
    53582587:(("wipe_monsters",1),("symmetric_wipe",1),("conditional",1)),
    83555666:(("remove_monster",1),("burn_500",2),("both_players",1)),
    4206964:(("remove_monster",1),("conditional",1)),
    12607053:(("battle_protection",1),("damage_prevention",1)),
    14315573:(("end_battle",1),("negate_effect",.3)), # Negate Attack
    36361633:(("end_battle",1),("damage_prevention",.5)),
    77414722:(("negate_effect",1),("discard_self",1)),
    3819470:(("negate_effect",1),("pay_1000_lp",1)),
    51452091:(("continuous_negation",1),), # Royal Decree
    **dict.fromkeys(IMPERIAL_ORDER_PRINTS,(("continuous_negation",1),("maintenance",1))),
    58921041:(("activation_delay",1),), # Anti-Spell Fragrance
    77585513:(("continuous_negation",1),), # Jinzo
    84636823:(("continuous_negation",1),), # Spell Canceller
    82732705:(("continuous_negation",1),("pay_1000_lp",1)), # Skill Drain
    72302403:(("end_battle",1.5),("reusable",1)), # Swords
    25880422:(("position_change",1),),
    48642904:(("position_lock",.5),("one_turn",1)),
    57728570:(("wipe_monsters",1),("discard_opponent",.5),("tribute",1),("conditional",1)),
    70368879:(("draw",1),("opponent_lp_gain",1)),
    43434803:(("revive",1),("both_players",1),("conditional",1)),
    16762927:(("mill",1),("reusable",1)),
    24094653:(("requires_partner",1),),
    64631466:(("steal",1),("battle_protection",1),("reflect_damage",1),("requires_partner",1)),
    41426869:(("requires_partner",1),),
    68005187:(("remove_monster",1),("requires_partner",1),("one_turn",1)),
    88279736:(("discard_opponent",1),("battle_trigger",1),("reusable",1)),
}

# Explicit calibration for historical staples, special cases, and user
# priorities. These take precedence over the trait sum.
OVERRIDES={
    55144522:100,79571449:100,44763025:80,
    12580477:94,83764718:94,83764719:94,4031928:94,
    45986603:95,70828912:90,19613556:88,
    49260580:96,57953380:96,3078576:95,82301904:96,72989439:90,
    18144506:88,18144507:88,44095762:84,
    78010363:86,26202165:82,34124316:83,78706415:86,33508719:78,
    53129443:80,5318639:74,83555666:76,53582587:78,
    17375316:87,42829885:89,**dict.fromkeys(IMPERIAL_ORDER_PRINTS,80),51452091:70,
    74191942:75,31560081:73,28933734:62,72302403:63,
    54652250:57,4206964:52,12607053:55,14315573:46,36361633:55,
    56830749:54,71044499:58,60082869:52,17449108:42,
    77414722:46,3819470:52,23401839:55,57617178:55,
    83011277:53,83011278:53,95178994:53,31786629:55,
    93013676:48,70781052:50,81480460:58,81480461:58,
    57728570:79,22046459:40,24094653:22,
    25880422:12,48642904:12,64631466:8,41426869:8,
}
# Backwards-compatible name for scripts that inspect the original table.
CARD_STRENGTH=OVERRIDES

def strength_components(card,types):
    if card is None:return {}
    typ=types.get(card.code,0)
    monster=bool(typ&1 or not typ and card.level>0)
    if monster:
        raw=max(card.attack,card.defense*.85)/60
        base=max(3,min(45,raw-(5 if card.level>4 else 0)))
    else:
        base=12 if card.code in CARD_TRAITS else 24 if typ&6 else 15
    parts={"stats_or_base":base}
    for trait,count in CARD_TRAITS.get(card.code,()):
        parts[trait]=parts.get(trait,0)+EFFECT_WEIGHTS[trait]*count
    return parts

def base_strength(card,types):
    if card is None:return 0
    if card.code in OVERRIDES:return OVERRIDES[card.code]
    typ=types.get(card.code,0)
    if typ&0x80:return 8
    return max(0,min(100,sum(strength_components(card,types).values())))

def hand_removal_score(card,hand,types,own_hand_count=None):
    """Marginal disruption of the revealed hand, not a board simulation."""
    score=base_strength(card,types)
    if card is None:return score
    if card.code==DELINQUENT_DUO and own_hand_count is not None:
        return 0 if own_hand_count==0 else 35 if own_hand_count==1 else score
    counts=Counter(c.code for c in hand if c is not None)
    for monster,spell in RITUAL_PAIRS.items():
        if card.code not in (monster,spell):continue
        if not counts[monster] or not counts[spell]:return score
        other=spell if card.code==monster else monster
        return 90 if counts[card.code]<=counts[other] else 25
    return score

def ritual_search_bonus(card,hand):
    if card is None:return 0
    codes=Counter(c.code for c in hand)
    for monster,spell in RITUAL_PAIRS.items():
        if card.code in (monster,spell):
            partner=spell if card.code==monster else monster
            if codes[partner]>codes[card.code]:return 100
            if codes[card.code]>0:return -35
            return 15
    return 0
