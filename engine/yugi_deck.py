"""Yugi's original Power of Chaos decks, loaded from the recursive library."""
from .deck_storage import builtin_decks
YUGI_DECK_ID="yugi_cpu01"
YUGI_DECKS=builtin_decks("yugi")
YUGI_DECK=YUGI_DECKS.get(YUGI_DECK_ID,("", "", (), ()))[2]
