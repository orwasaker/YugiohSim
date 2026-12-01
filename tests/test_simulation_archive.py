import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ai_simulation import archive_batch, load_manifest


class SimulationArchiveTests(unittest.TestCase):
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
