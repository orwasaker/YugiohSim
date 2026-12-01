import unittest
from types import SimpleNamespace
from engine.playable import PlayableDuel
from ai.observation import Card


class DebugCatalogTests(unittest.TestCase):
    def test_card_missing_from_initial_decks_is_displayable(self):
        duel=PlayableDuel.__new__(PlayableDuel)
        duel.state=SimpleNamespace(cards={})
        duel.resources=SimpleNamespace(cards={18144506:SimpleNamespace(attack=0,defense=0,level=0)})
        duel.describe=lambda card: {"id":card.code}
        self.assertEqual(duel.decks_visible_card(18144506),{"id":18144506})
        self.assertEqual(duel.state.cards,{})
        duel.ensure_tracked_card(18144506)
        self.assertEqual(duel.state.cards[18144506],Card(18144506,0,0,0))
        self.assertIsNone(duel.decks_visible_card(123))
