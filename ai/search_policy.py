"""One generic search rank plus an optional deck-specific tactical bonus."""
from ai.decks.beatdown import ScoredChoice

SANGAN=26202165
WITCH=78010363
SEARCHERS={SANGAN,WITCH}
TARGETS={"search_card","effect_target","select_card","select_toggle","special_summon"}

def search_rank(card,v,profile=None,source=0,available=()):
    from ai.kaiba_blueeyes import search_rank as generic
    base=generic(card,v)
    if not card or source not in SEARCHERS:
        return base
    if profile=="kaiba_equip" and source==WITCH:
        from ai.kaiba_equip import witch_rank
        return witch_rank(v,card,available)
    if profile=="kaiba_fusion":
        from ai.kaiba_fusion import search_bonus
        return base+search_bonus(v,card)
    if profile=="kaiba_gensaku":
        from ai.kaiba_original import search_bonus
        return base+search_bonus(v,card)
    if profile=="kaiba_hand":
        from ai.kaiba_hand import search_bonus
        return base+search_bonus(v,card)
    return base

def apply_search_preferences(v,result,profile):
    if v.effect_code not in SEARCHERS or profile not in ("kaiba_equip","kaiba_fusion","kaiba_gensaku","kaiba_hand"):
        return
    legal=tuple(item.choice.card for item in result if item.choice.action in TARGETS
                and item.choice.card and not item.choice.opposing_target and item.choice.target_zone==1)
    if not legal:
        return
    for i,item in enumerate(result):
        c=item.choice
        if c.action in TARGETS and c.card and not c.opposing_target and c.target_zone==1:
            rank=search_rank(c.card,v,profile,v.effect_code,legal)
            result[i]=ScoredChoice(c,{"generic_plus_deck_search":rank})
