"""Early-era opponent-hand removal ratings (0–100).

Curated starting values, not tournament legality or universal board utility.
Historical reference: https://www.goatformat.com/cardpool.html (April 2005
list). Strong standalone cards retain their rating even with duplicates.
The current simulator may use earlier effects and unrestricted deck lists.
"""
from collections import Counter

RITUAL_PAIRS={64631466:41426869}  # Relinquished / Black Illusion Ritual
CARD_STRENGTH={
    55144522:100, # Pot of Greed
    79571449:100, # Graceful Charity
    44763025:98,  # Delinquent Duo
    12580477:94,  # Raigeki
    83764718:94, 83764719:94, # Monster Reborn / historical print
    4031928:94,   # Change of Heart
    45986603:92,  # Snatch Steal
    49260580:96,  # Magical Scientist
    57953380:96,  # Painful Choice
    3078576:95,   # Yata-Garasu
    82301904:96,  # Chaos Emperor Dragon
    72989439:90,  # Black Luster Soldier - Envoy of the Beginning
    18144506:88,18144507:88, # Harpie's Feather Duster
    78010363:86,  # Witch of the Black Forest
    26202165:82,  # Sangan
    34124316:83,  # Cyber Jar
    78706415:86,  # Fiber Jar
    33508719:78,  # Morphing Jar
    44095762:84,  # Mirror Force
    70828912:83,  # Premature Burial
    53129443:80,  # Dark Hole
    19613556:76,  # Heavy Storm
    5318639:74,   # Mystical Space Typhoon
    83555666:76,  # Ring of Destruction
    53582587:78,  # Torrential Tribute
    17375316:87,  # Confiscation
    42829885:89,  # The Forceful Sentry
    61740673:80,  # Imperial Order
    74191942:75,  # Card Destruction
    31560081:73,  # Magician of Faith
    28933734:62,  # Mask of Darkness
    72302403:63,  # Swords of Revealing Light
    54652250:57,  # Man-Eater Bug
    4206964:52,   # Trap Hole
    12607053:55,  # Waboku
    14315573:46,  # Negate Attack
    36361633:55,  # Threatening Roar
    56830749:54,  # Share the Pain
    71044499:58,  # Nobleman of Crossout
    17449108:52,  # Dust Tornado
    77414722:46,  # Magic Jammer
    3819470:52,   # Seven Tools of the Bandit
    23401839:55,  # Senju of the Thousand Hands
    57617178:55,  # Sonic Bird
    95178994:53,  # Mystic Tomato
    83011277:53,83011278:53, # Shining Angel
    52675689:49,  # Giant Germ
    31786629:55,  # Thunder Dragon
    93013676:48,  # Maha Vailo
    70781052:50,  # Summoned Skull
    81480460:58,81480461:58, # Barrel Dragon
    57728570:79,  # Crush Card Virus
    22046459:40,  # Megamorph
    24094653:22,  # Polymerization (standalone)
    25880422:12,  # Block Attack
    48642904:12,  # Mesmeric Control
    64631466:8,41426869:8, # Incomplete Relinquished combo
}

def base_strength(card,types):
    if card is None:return 0
    if card.code in CARD_STRENGTH:return CARD_STRENGTH[card.code]
    typ=types.get(card.code,0)
    if typ&1 or card.level>0:
        if typ&0x80:return 8
        value=max(card.attack,card.defense*.85)/60
        return max(3,min(45,value-(5 if card.level>4 else 0)))
    if typ&0x80:return 8 # ritual spell without a registered partner
    return 24 if typ&6 else 15

def hand_removal_score(card,hand,types):
    """Marginal disruption of the revealed hand, with no board lookup."""
    score=base_strength(card,types)
    if card is None:return score
    counts=Counter(c.code for c in hand if c is not None)
    for monster,spell in RITUAL_PAIRS.items():
        if card.code not in (monster,spell):continue
        if not counts[monster] or not counts[spell]:return score
        # Removing the bottleneck shuts down a whole available summon.
        # If both sides have equal quantities, either removal reduces it.
        other=spell if card.code==monster else monster
        return 90 if counts[card.code]<=counts[other] else 25
    return score

def ritual_search_bonus(card,hand):
    if card is None:return 0
    codes=Counter(c.code for c in hand)
    for monster,spell in RITUAL_PAIRS.items():
        if card.code in (monster,spell):
            partner=spell if card.code==monster else monster
            if codes[partner]>codes[card.code]:
                return 100
            if codes[card.code]>0:return -35
            return 15
    return 0
