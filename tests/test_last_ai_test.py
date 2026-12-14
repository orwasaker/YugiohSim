"""Interactive reuse of a completed AI batch's settings."""
import argparse
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile

from ai.batch_reporting import make_jobs
from ai_simulation import choose_test, previous_test, settings_from_manifest, test_settings as get_settings


MENU=[{"id":"left","name":"YK K"},{"id":"right","name":"YK KK"}]


def arguments(output=Path(".")):
    return argparse.Namespace(player1="left",player2="random",duels=100,workers=4,
                              policy1="current",policy2="current",timeout=180,max_turns=150,
                              modern_field_spells=False,seed=123,output=output)


class LastTestTests(unittest.TestCase):
    def test_yes_reuses_all_settings_and_fresh_seed(self):
        args=arguments()
        saved={**get_settings(args),"player2":"right","duels":200,"workers":8,
               "policy2":"beatdown","timeout":90,"max_turns":50,"modern_field_spells":True}
        with patch("ai_simulation.previous_test",return_value=saved), \
             patch("builtins.input",return_value="Y") as prompt, \
             patch("builtins.print") as printed:
            choose_test(args,MENU)
        self.assertEqual(get_settings(args),saved)
        self.assertIsNone(args.seed)
        self.assertEqual(prompt.call_count,1)
        printed.assert_any_call("Last test: YK K vs YK KK")

    def test_no_opens_normal_menu(self):
        args=arguments()
        with patch("ai_simulation.previous_test",return_value=get_settings(args)), \
             patch("builtins.input",side_effect=["N","2","1","50","3"]):
            choose_test(args,MENU)
        self.assertEqual((args.player1,args.player2,args.duels,args.workers),("right","left",50,3))

    def test_no_history_opens_menu_without_repeat_question(self):
        args=arguments()
        with patch("ai_simulation.previous_test",return_value=None), \
             patch("builtins.input",side_effect=["1","2","25","2"]) as prompt:
            choose_test(args,MENU)
        self.assertEqual(prompt.call_count,4)
        self.assertEqual((args.player1,args.player2,args.duels,args.workers),("left","right",25,2))

    def test_old_archive_restores_configured_sides(self):
        args=arguments()
        jobs=make_jobs(6,123,"right","left",["left","right"],True,("beatdown","current"))
        for job in jobs:
            job["classic_field_spells"]=True
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            args.output=root
            with zipfile.ZipFile(root/"batch_20261214-235933_f13275.zip","w") as archive:
                archive.writestr("jobs.json",json.dumps({"jobs":jobs,"timeout":90,"max_turns":40}))
            with patch("ai_simulation.ROOT",root):
                saved=previous_test(args,MENU,root/"missing.json")
            self.assertEqual((saved["player1"],saved["player2"]),("right","left"))
            self.assertEqual((saved["duels"],saved["workers"]), (6,4))
            self.assertEqual((saved["policy1"],saved["policy2"]),("beatdown","current"))
            self.assertFalse(saved["modern_field_spells"])

    def test_saved_settings_survive_archive_deletion(self):
        args=arguments()
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"last.json"
            saved={**get_settings(args),"player2":"right","workers":12}
            path.write_text(json.dumps(saved),encoding="utf-8")
            self.assertEqual(previous_test(args,MENU,path),saved)

    def test_missing_deck_does_not_restore_stale_matchup(self):
        args=arguments()
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"last.json"
            path.write_text(json.dumps({**get_settings(args),"player2":"deleted"}),encoding="utf-8")
            self.assertIsNone(previous_test(args,MENU,path))

    def test_manifest_preserves_random_choice_and_workers(self):
        args=arguments()
        saved={**get_settings(args),"workers":6}
        self.assertEqual(settings_from_manifest({"test_settings":saved},get_settings(args)),saved)


if __name__=="__main__":
    unittest.main()
