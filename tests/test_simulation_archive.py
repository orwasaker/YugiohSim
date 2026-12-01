import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ai_simulation import archive_batch, load_manifest, write_json, checkpoint_summary, recover_batch
import zipfile


class SimulationArchiveTests(unittest.TestCase):
    def test_write_json_retries_transient_replace_lock(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"summary.json"
            path.write_text('{"old":true}',encoding="utf-8")
            real_replace=Path.replace
            attempts=[]
            def locked_then_available(source,target):
                attempts.append(source)
                if len(attempts)<3:
                    self.assertEqual(json.loads(path.read_text(encoding="utf-8")),{"old":True})
                    raise PermissionError("temporary sharing violation")
                return real_replace(source,target)
            with patch.object(Path,"replace",locked_then_available),patch("ai_simulation.time.sleep"):
                write_json(path,{"new":True})
            self.assertEqual(len(attempts),3)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")),{"new":True})
            self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_locked_checkpoint_preserves_original_and_continues(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"summary.json"
            path.write_text('{"old":true}',encoding="utf-8")
            with patch.object(Path,"replace",side_effect=PermissionError("locked")),patch("ai_simulation.time.sleep"):
                self.assertFalse(checkpoint_summary(path,{"new":True}))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")),{"old":True})
            self.assertEqual(json.loads(path.with_suffix(".json.tmp").read_text(encoding="utf-8")),{"new":True})

    def test_recover_stopped_batch_preserves_manifest_and_marks_missing(self):
        with tempfile.TemporaryDirectory() as root:
            batch=Path(root)/"batch_example"
            batch.mkdir()
            jobs=[{"number":i,"seed":123,"decks":["left","right"],"policies":["current","current"],"sides":[0,1]} for i in (1,2,3)]
            manifest={"seed":456,"fingerprint":"original","jobs":jobs}
            write_json(batch/"jobs.json",manifest)
            for i,name in ((1,"result.json"),(2,"result.json.tmp")):
                folder=batch/f"duel_{i:05d}"
                folder.mkdir()
                (folder/name).write_text(json.dumps({**jobs[i-1],"status":"completed","winner":0}),encoding="utf-8")
            archive=recover_batch(batch)
            with zipfile.ZipFile(archive) as z:
                summary=json.loads(z.read("summary.json"))
                self.assertEqual(summary["fingerprint"],"original")
                self.assertTrue(summary["recovered"])
                self.assertEqual(summary["totals"]["completed"],2)
                self.assertEqual(summary["totals"]["incomplete"],1)
                self.assertEqual(summary["duels"][2]["status"],"incomplete")
                self.assertEqual(json.loads(z.read("jobs.json")),manifest)
            self.assertFalse(batch.exists())

    def test_cleanup_lock_does_not_invalidate_verified_zip(self):
        with tempfile.TemporaryDirectory() as root:
            batch=Path(root)/"batch_example"
            batch.mkdir()
            (batch/"jobs.json").write_text("{}",encoding="utf-8")
            with patch("ai_simulation.shutil.rmtree",side_effect=PermissionError("locked")):
                archive=archive_batch(batch)
            self.assertTrue(archive.is_file())
            self.assertTrue(batch.exists())
            with zipfile.ZipFile(archive) as z:
                self.assertIsNone(z.testzip())

    def test_verified_zip_removes_unpacked_folder_and_supports_replay(self):
        with tempfile.TemporaryDirectory() as root:
            batch=Path(root)/"batch_example"
            batch.mkdir()
            manifest={"seed":123,"jobs":[]}
            (batch/"jobs.json").write_text(json.dumps(manifest),encoding="utf-8")
            archive=archive_batch(batch)
            self.assertFalse(batch.exists())
            self.assertTrue(archive.is_file())
            self.assertEqual(load_manifest(archive),manifest)

    def test_verification_failure_preserves_working_logs(self):
        with tempfile.TemporaryDirectory() as root:
            batch=Path(root)/"batch_example"
            batch.mkdir()
            (batch/"jobs.json").write_text("{}",encoding="utf-8")
            with patch("zipfile.ZipFile.testzip",return_value="jobs.json"):
                with self.assertRaises(RuntimeError):
                    archive_batch(batch)
            self.assertTrue((batch/"jobs.json").is_file())
            self.assertFalse(batch.with_suffix(".zip").exists())
