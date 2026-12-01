import json
import tempfile
import unittest
from pathlib import Path

from ai.batch_reporting import make_jobs, log_flags, summarize


class BatchTests(unittest.TestCase):
    def test_seed_and_paired_seats(self):
        jobs = make_jobs(5, 123, "A", "random", ["B","C"], True, ("current","beatdown"))
        self.assertEqual(jobs,make_jobs(5,123,"A","random",["B","C"],True,("current","beatdown")))
        self.assertEqual(len(jobs),5)
        for a,b in zip(jobs[::2],jobs[1::2]):
            self.assertEqual(a["seed"],b["seed"])
            self.assertEqual(a["decks"],b["decks"][::-1])
            self.assertEqual(a["policies"],b["policies"][::-1])
            self.assertEqual(b["sides"],[1,0])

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
