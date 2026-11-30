"""Stable human-hand presentation without changing the authoritative OCG order.

Each visible card gets an increasing presentation token.  The native slot list
may be shuffled freely; sorting the surviving tokens gives the visible order.
Only the player-facing wire data is translated.  AI observations and native
responses continue using the core's actual slots.
"""

from collections import defaultdict, deque
from struct import unpack, unpack_from

from .beatdown_match import DRAW, MOVE, SHUFFLE_HAND
from .core import LOCATION_HAND


class HumanHandOrder:
    def __init__(self):
        self.native = []
        self.next_token = 0

    def allocate(self):
        token = self.next_token
        self.next_token += 1
        return token

    def snapshot(self):
        return tuple(self.native)

    def record(self, kind, body, old_codes=(), new_codes=()):
        """Follow native messages; do not make a response or mutate game state."""
        if kind == DRAW:
            player, count = unpack_from('<BI', body)
            if player == 0:
                self.native.extend(self.allocate() for _ in range(count))
        elif kind == SHUFFLE_HAND and body[0] == 0:
            # The core publishes card codes, not a persistent instance ID. Match
            # identical copies in their existing visible order.
            pools = defaultdict(deque)
            for token, code in sorted(zip(self.native, old_codes)):
                pools[code].append(token)
            self.native = [pools[code].popleft() if pools[code] else self.allocate()
                           for code in new_codes]
        elif kind == MOVE:
            _, old_player, old_location, old_slot, _, player, location, slot, _, _ = unpack('<IBBIIBBIII', body)
            token = None
            if old_player == 0 and old_location == LOCATION_HAND:
                token = self.native.pop(old_slot)
            if player == 0 and location == LOCATION_HAND:
                self.native.insert(slot, self.allocate() if token is None else token)

    @staticmethod
    def token_at(order, slot):
        return order[slot] if 0 <= slot < len(order) else None

    @staticmethod
    def token_slot(order, token):
        if token is None or token not in order:
            return -1
        return sum(other < token for other in order)

    @classmethod
    def visible_slot(cls, order, native_slot):
        return cls.token_slot(order, cls.token_at(order, native_slot))

    def native_slot(self, display_slot):
        if type(display_slot) is not int or not 0 <= display_slot < len(self.native):
            raise ValueError('Choose cards in the current hand.')
        return self.native.index(sorted(self.native)[display_slot])

    def native_slots_in_display_order(self):
        return sorted(range(len(self.native)), key=self.native.__getitem__)

    @classmethod
    def location(cls, location, order, token=None):
        if location is None:
            return None
        if len(location) == 3 and tuple(location[:2]) == (0, LOCATION_HAND):
            slot = cls.token_slot(order, token) if token is not None else cls.visible_slot(order, location[2])
            return (0, LOCATION_HAND, slot)
        return location

    @classmethod
    def event(cls, raw, before, after):
        """Translate a queued visual event against its own native hand state.

        Departures use the pre-message order; arrivals use the post-message
        order.  Multiple events in a batch therefore remain index-correct.
        """
        event = {key: value for key, value in raw.items() if not key.startswith('_human_hand_')}
        kind, player = event['type'], event['player']
        def slot(index, order=before):
            return cls.visible_slot(order, index)
        def own_location(location, token=None):
            return cls.location(location, before, token)

        if kind in ('spell_arrive', 'backrow_transfer'):
            source = event['source']
            event['source'] = own_location(source)
            if tuple(source[:2]) == (0, LOCATION_HAND):
                event['hand_index'] = slot(source[2])
            if 'monster_equip_activation' in event:
                event['monster_equip_activation'] = {
                    k: v for k, v in event['monster_equip_activation'].items()
                    if not k.startswith('_human_hand_')}
        elif kind == 'return_to_hand' and event['hand_player'] == 0:
            event['hand_index'] = slot(event['hand_index'], after)
        elif kind == 'add_to_hand' and player == 0:
            event['start_index'] = slot(event['start_index'], after)
        elif kind == 'draw' and player == 0:
            # Draws append a group in both orders; prior hand size is its start.
            event['start_index'] = len(before)
        elif kind in ('summon', 'discard', 'hand_destroy') and player == 0:
            event['hand_index'] = slot(event['hand_index'])
        elif kind == 'fusion_to_grave' and player == 0 and event['location'] == LOCATION_HAND:
            event['slot'] = event['hand_index'] = slot(event['slot'])
        elif kind in ('banish', 'monster_activate', 'chain_negate', 'self_equip_preview', 'crush_check') and player == 0 and event['location'] == LOCATION_HAND:
            token = raw.get('_human_hand_token')
            event['slot'] = cls.token_slot(before, token) if token is not None else slot(event['slot'])
        elif kind in ('hand_to_deck', 'hand_reveal') and player == 0:
            event['slot'] = slot(event['slot'])
        elif kind in ('hand_conceal', 'random_hand_selection') and player == 0:
            event['slots'] = [visible for index in event['slots'] if (visible := slot(index)) >= 0]
        elif kind == 'hand_show' and player == 0:
            event['cards'] = [{**entry, 'slot': visible} for entry in event['cards']
                              if (visible := slot(entry['slot'])) >= 0]
        elif kind in ('effect_targets', 'hand_selection', 'fusion_marks_out'):
            tokens = raw.get('_human_hand_tokens', {})
            event['locations'] = [own_location(location, tokens.get(tuple(location))) for location in event['locations']]
        elif kind == 'chain_links':
            links = []
            for link in event['links']:
                visible = {k: v for k, v in link.items() if not k.startswith('_human_hand_')}
                if link['player'] == 0 and link['location'] == LOCATION_HAND:
                    token = link.get('_human_hand_token')
                    visible['slot'] = cls.token_slot(before, token) if token is not None else slot(link['slot'])
                links.append(visible)
            event['links'] = links
        elif kind in ('coin_toss', 'dice_toss'):
            event['origin'] = own_location(event.get('origin'), raw.get('_human_hand_token'))
        return event

    @classmethod
    def action(cls, raw, order):
        result = dict(raw)
        result['location'] = cls.location(raw.get('location'), order)
        if 'targets' in raw:
            # Never sort this list: response candidate indices are positional.
            result['targets'] = [cls.location(location, order) for location in raw['targets']]
        return result
