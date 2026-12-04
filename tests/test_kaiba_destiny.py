import unittest
from dataclasses import replace
from ai.observation import Card, Monster, Observation, Choice
from ai.decks.beatdown import ScoredChoice
from ai.kaiba_destiny import BOARD,MESSAGES,combo_possible,discard_adjustment,shared_destiny_preferences,enemy_board_priority
from ai.early_rules import RULE_PILOTS,discard_cost
from ai.backrow_removal import target_value,critical_sweep_value,quick_removal_priority

I,N,A,L=31893528,67287533,94772232,30170981
MST=5318639
STORM=19613556
DUSTER=18144507
AXE=40619825
NEGATE=14315573
F=Card(BOARD,0,0,0)
def view(**kw):
    return replace(Observation((),(),(),0,8000,8000,8,own_deck_counts=tuple((k,1) for k in MESSAGES),
        card_types=((BOARD,0x20004),*( (k,0x20002) for k in MESSAGES),(AXE,0x40002),(MST,0x10002),(NEGATE,4),(STORM,2),(DUSTER,2))),**kw)
def scored(i,a,c=None,value=0,**kw):
    return ScoredChoice(Choice(i,a,c,**kw),{"base":value})
def scores(v,*items):
    r=list(items)
    shared_destiny_preferences(v,r)
    return [x.score for x in r]

class DestinyBoard(unittest.TestCase):
    def test_registered(self):
        self.assertIn("kaiba_j",RULE_PILOTS)
    def test_set_only_one_and_reserve_slot(self):
        v=view(hand=(F,F))
        self.assertGreater(scores(v,scored(0,"set_spell_trap",F))[0],0)
        self.assertLess(scores(replace(v,own_backrow=(BOARD,)),scored(0,"set_spell_trap",F))[0],0)
        self.assertLess(scores(replace(v,own_backrow=(AXE,AXE,NEGATE,MST)),scored(0,"set_spell_trap",F))[0],0)
    def test_initial_activation_vs_required_trigger(self):
        v=view(own_backrow=(BOARD,),opponent_turn=True)
        a=scored(0,"chain",F,origin_zone=8,origin_slot=0)
        p=scored(1,"pass_chain")
        self.assertLess(scores(v,a,p)[0],0)
        self.assertGreater(scores(replace(v,end_phase=True),a,p)[0],0)
        self.assertLess(scores(replace(v,end_phase=True,threatened_own_backrow_slots=(0,)),a,p)[0],0)
        active=replace(v,own_face_up_backrow=(BOARD,),own_backrow=(BOARD,I,N,A,AXE))
        self.assertGreater(scores(active,scored(0,"chain",F,origin_zone=8,origin_face_up=True))[0],0)
    def test_missing_letter_and_discard_cost(self):
        letter=Card(I,0,0,0)
        v=view(hand=(F,letter,Card(3027001,0,0,0)),own_deck_counts=((N,1),(A,1),(L,1)))
        self.assertTrue(combo_possible(v))
        self.assertGreater(discard_cost((1,),v),discard_cost((2,),v))
        dead=replace(v,own_deck_counts=((N,1),(A,1)))
        self.assertFalse(combo_possible(dead))
        self.assertLess(discard_cost((1,),dead),discard_cost((2,),dead))
    def test_last_free_zone(self):
        v=view(own_face_up_backrow=(BOARD,I,N,A),own_backrow=(BOARD,I,N,A),
               hand=(Card(AXE,0,0,0),Card(MST,0,0,0)))
        self.assertLess(scores(v,scored(0,"set_spell_trap",Card(MST,0,0,0),70))[0],0)
        self.assertLess(scores(v,scored(0,"activate",Card(AXE,0,0,0),800,origin_zone=2))[0],0)
        self.assertGreater(scores(v,scored(0,"activate",Card(MST,0,0,0),1000,origin_zone=2))[0],0)
    def test_enemy_board_is_urgent_and_own_board_preserved(self):
        v=view(opposing_backrow=(BOARD,I,N,A),own_backrow=(BOARD,),own_face_up_backrow=(BOARD,))
        self.assertGreater(target_value(MST,True,0,BOARD,True,v),100)
        self.assertGreater(target_value(MST,True,1,I,True,v),100)
        self.assertGreater(critical_sweep_value(DUSTER,v),0)
        early=replace(v,opposing_backrow=(BOARD,I))
        self.assertLess(critical_sweep_value(STORM,early),0)
        self.assertGreater(critical_sweep_value(STORM,v),0)
    def test_spend_set_mst_to_free_last_message_zone(self):
        v=view(own_face_up_backrow=(BOARD,I,N,A),own_backrow=(BOARD,I,N,A,MST),
               opposing_backrow=(None,),opponent_turn=True,end_phase=True)
        a=Choice(0,"chain",Card(MST,0,0,0),origin_zone=8,origin_slot=4)
        self.assertGreater(quick_removal_priority(a,v),0)
        self.assertLess(quick_removal_priority(a,replace(v,end_phase=False)),0)
    def test_no_second_removal_when_piece_already_targeted(self):
        v=view(opposing_backrow=(BOARD,I),backrow_slots=((True,0,BOARD,True),(True,1,I,True)),
               reserved_backrow_targets=((True,0),))
        self.assertLess(target_value(MST,True,1,I,True,v),0)
    def test_late_board_survival(self):
        wall=Card(549481,500,2000,4)
        enemy=Monster(0,Card(5053103,1700,1000,4),True,True)
        v=view(own_backrow=(BOARD,I,N),own_face_up_backrow=(BOARD,I,N),own=(Monster(0,wall,True,True),),
               opposing=(enemy,),life=1200)
        self.assertGreater(scores(v,scored(0,"reposition",wall,0,slot=0))[0],0)
    def test_activate_negate_attack_while_board_active(self):
        v=view(own_backrow=(BOARD,NEGATE),own_face_up_backrow=(BOARD,),opponent_turn=True)
        a=scored(0,"chain",Card(NEGATE,0,0,0),-10000,origin_zone=8,origin_slot=1)
        p=scored(1,"pass_chain",value=0)
        items=[a,p]
        shared_destiny_preferences(v,items,profile="kaiba_j")
        self.assertGreater(items[0].score,items[1].score)
    def test_clear_equipped_tribute_in_main_phase_two(self):
        from ai.kaiba_destiny import clearance_tribute_groups
        monster=Card(100,2300,1000,4)
        boss=Card(101,1800,2000,6)
        spare=Card(102,500,500,4)
        v=view(own_backrow=(BOARD,I,N,AXE),own_face_up_backrow=(BOARD,I,N,AXE),
               own=(Monster(0,monster,True,True),Monster(1,spare,True,True)),
               equip_links=((False,False,0,AXE),),hand=(boss,),main_phase_2=True,normal_available=True)
        self.assertEqual(clearance_tribute_groups(v,boss)[0][1],(0,))
        items=[scored(0,"normal_summon",boss,-10000),scored(1,"end_phase",value=0)]
        intents={}
        shared_destiny_preferences(v,items,profile="kaiba_j",plan_intents=intents)
        self.assertGreater(items[0].score,0)
        self.assertEqual(intents[0]["slots"],(0,))
    def test_share_pain_can_clear_equip(self):
        from ai.kaiba_destiny import clearance_share_rank, SHARE_PAIN
        body=Monster(0,Card(100,2300,1000),True,True)
        enemy=Monster(0,Card(101,1000,1000),True,True)
        v=view(own_backrow=(BOARD,I,N,AXE),own_face_up_backrow=(BOARD,I,N,AXE),
               own=(body,),opposing=(enemy,),equip_links=((False,False,0,AXE),),main_phase_2=True)
        self.assertGreater(clearance_share_rank(v,body),0)
        items=[scored(0,"activate",Card(SHARE_PAIN,0,0,0),-10000),scored(1,"end_phase",value=0)]
        shared_destiny_preferences(v,items,profile="kaiba_j")
        self.assertGreater(items[0].score,0)
if __name__=="__main__":unittest.main()
