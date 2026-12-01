import json
import tempfile
import unittest
from pathlib import Path

from ai.batch_reporting import make_jobs, log_flags, summarize


class BatchTests(unittest.TestCase):
    def test_unique_duel_seeds_and_alternating_seats(self):
        jobs = make_jobs(100, 123, "A", "random", ["B","C"], True, ("current","beatdown"))
        self.assertEqual(jobs,make_jobs(100,123,"A","random",["B","C"],True,("current","beatdown")))
        self.assertEqual(len(jobs),100)
        self.assertEqual(len({j["seed"] for j in jobs}),100)
        self.assertNotEqual(jobs,make_jobs(100,124,"A","random",["B","C"],True,("current","beatdown")))
        for i,j in enumerate(jobs):
            self.assertEqual(j["number"],i+1)
            self.assertEqual(j["sides"],[i%2,1-i%2])
            self.assertEqual(j["decks"][i%2],"A")
            self.assertIn(j["decks"][1-i%2],["B","C"])
            self.assertEqual(j["policies"][i%2],"current")
            self.assertEqual(j["policies"][1-i%2],"beatdown")

    def test_mirror_matches_are_not_seed_duplicates(self):
        jobs=make_jobs(100,123,"A","A",["A"])
        self.assertEqual(len({j["seed"] for j in jobs}),100)
        self.assertEqual(sum(j["sides"]==[0,1] for j in jobs),50)
        self.assertEqual(sum(j["sides"]==[1,0] for j in jobs),50)

    def test_no_swap_still_uses_unique_seeds(self):
        jobs=make_jobs(100,123,"A","B",["A","B"],False)
        self.assertEqual(len({j["seed"] for j in jobs}),100)
        self.assertTrue(all(j["sides"]==[0,1] and j["decks"]==["A","B"] for j in jobs))

    def test_summary_excludes_failed_duels_from_win_rates(self):
        a = dict(status="completed",winner=0,decks=["A","B"],policies=["current","beatdown"],sides=[0,1])
        b = dict(status="completed",winner=1,decks=["B","A"],policies=["beatdown","current"],sides=[1,0])
        c = dict(status="timeout",decks=["A","B"],policies=["current","beatdown"],sides=[0,1])
        result = summarize([a,b,c])
        self.assertEqual(result["totals"]["timeout"],1)
        self.assertEqual(result["decks"]["A"],{"games":2,"wins":2})
        self.assertEqual(result["policies"]["current"]["wins"],2)
        self.assertEqual(result["configured_sides"]["1"]["wins"],2)

    def test_flags_are_review_candidates(self):
        entry = dict(turn=4,sequence=3,player=0,selected={"action":"end_phase"},
                     observation={"normal_available":True,"hand":[{"level":4}],"own":[{}],"opposing":[]},
                     scores=[],choices=[{"action":"main_phase_2"},{"action":"end_phase"}])
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder)/"test.jsonl"
            log.write_text(json.dumps({"catalog":{}})+"\n"+json.dumps(entry)+"\n")
            self.assertEqual(log_flags(log)[0]["kind"],"skipped_main2_with_resources")


if __name__ == "__main__":
    unittest.main()
