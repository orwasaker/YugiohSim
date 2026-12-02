import tempfile
import unittest
from pathlib import Path
from collections import Counter
from engine.deck_storage import read_entries,save_entry,builtin_decks
from engine.yugi_deck import YUGI_DECKS

class DeckStorageTests(unittest.TestCase):
    def test_all_yugi_decks_preserved(self):
        self.assertEqual(set(YUGI_DECKS),{"yugi_cpu01","yugi_cpu02","yugi_cpu03","yugi_cpu04","yugi_cpuj","yugi_cpujj","yugi_cpuk","yugi_cpukk"})
        for key,(_,_,main,extra) in YUGI_DECKS.items():
            self.assertEqual(len(main),40)
            self.assertLessEqual(max(Counter(main).values()),3)
            self.assertEqual(extra,(66889139,) if key in {"yugi_cpu02","yugi_cpu03","yugi_cpu04","yugi_cpuj","yugi_cpukk"} else ())
        for code in (33396948,7902349,44519536,70903634,8124921):
            self.assertIn(code,YUGI_DECKS["yugi_cpu04"][2])

    def test_nested_folder_move_preserves_id(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            entry=dict(id="ydke_example",name="Example",kind="imported",main=[123]*40,extra=[],side=[])
            original=root/"ydke_example.json"
            save_entry(original,entry)
            self.assertEqual(read_entries(root)["ydke_example"]["folder"],[])
            nested=root/"One"/"Two"/"Three"/"renamed.json"
            nested.parent.mkdir(parents=True)
            original.rename(nested)
            self.assertEqual(read_entries(root)["ydke_example"]["folder"],["One","Two","Three"])

    def test_bad_file_does_not_hide_valid_decks(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            (root/"bad.json").write_text("not JSON",encoding="utf-8")
            save_entry(root/"nested"/"valid.json",dict(id="yugi_test",name="Test",kind="yugi",main=[123]*40,extra=[],side=[]))
            self.assertEqual(set(builtin_decks("yugi",read_entries(root))),{"yugi_test"})

if __name__=="__main__":
    unittest.main()
