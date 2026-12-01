import unittest

from engine.stat_presentation import order_equip_stat_events


class EquipPresentationTests(unittest.TestCase):
    def test_delay_only_equipped_monster_until_copy_lands(self):
        change = {"type":"live_stats","player":0,"slot":1,"card_id":123,
                  "attack":1700,"defense":1000,"original_attack":1200,
                  "base_attack":1200,"stat_resolution":2,"stat_chain_link":1}
        unrelated = {**change,"slot":2}
        equip = {"type":"equip","player":0,"slot":0,"target_player":0,
                 "target_slot":1,"stat_resolution":2,"stat_chain_link":1}
        events = order_equip_stat_events([change, unrelated, equip])
        self.assertEqual(events,[unrelated,{**equip,"post_equip_stats":change}])

    def test_keep_independent_chain_update(self):
        change = {"type":"live_stats","player":0,"slot":1,
                  "stat_resolution":2,"stat_chain_link":1}
        equip = {"type":"equip","target_player":0,"target_slot":1,
                 "stat_resolution":2,"stat_chain_link":2}
        self.assertEqual(order_equip_stat_events([change,equip]),[change,equip])

    def test_forced_transfer_and_multiple_adjustments(self):
        change = {"type":"live_stats","player":1,"slot":0,"attack":1500}
        final = {**change,"attack":1700}
        equip = {"type":"equip","target_player":1,"target_slot":0}
        transfer = {"type":"backrow_transfer","equip":equip}
        self.assertEqual(order_equip_stat_events([change,final,transfer]),
                         [{**transfer,"equip":{**equip,"post_equip_stats":final}}])

    def test_no_reorder_across_monster_replacement(self):
        change = {"type":"live_stats","player":0,"slot":1}
        summon = {"type":"summon","player":0,"slot":1}
        equip = {"type":"equip","target_player":0,"target_slot":1}
        self.assertEqual(order_equip_stat_events([change,summon,equip]),[change,summon,equip])


if __name__ == "__main__":
    unittest.main()
