import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.support import load_provider


class HopperProviderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.models_file = Path(self.tmp.name) / "plugin-data" / "hopper" / "models.txt"
        self.env = patch.dict(os.environ, {"HOPPER_MODELS_FILE": str(self.models_file)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.provider = load_provider()

    def test_missing_catalog_is_created_empty(self):
        self.assertEqual(self.provider.fetch_models(), [])
        self.assertTrue(self.models_file.is_file())

    def test_invalid_utf8_returns_empty_without_rewriting_catalog(self):
        self.models_file.parent.mkdir(parents=True)
        original = b"vendor/model\n\xff\n"
        self.models_file.write_bytes(original)

        self.assertEqual(self.provider.fetch_models(), [])
        self.assertEqual(self.models_file.read_bytes(), original)

    def test_impossible_catalog_path_returns_empty(self):
        blocker = Path(self.tmp.name) / "not-a-directory"
        blocker.write_text("keep", encoding="utf-8")
        os.environ["HOPPER_MODELS_FILE"] = str(blocker / "models.txt")

        self.assertEqual(self.provider.fetch_models(), [])
        self.assertEqual(blocker.read_text(encoding="utf-8"), "keep")

    def test_existing_catalog_is_unchanged_on_upgrade(self):
        self.models_file.parent.mkdir(parents=True)
        original = "\ufeff# my list\nvendor/first:free\nvendor/second\nvendor/first:free\n"
        self.models_file.write_bytes(original.encode("utf-8"))
        self.assertEqual(self.provider.fetch_models(), ["vendor/first:free", "vendor/second"])
        self.assertEqual(self.models_file.read_bytes(), original.encode("utf-8"))

    def test_models_with_empty_segments_are_ignored(self):
        self.models_file.parent.mkdir(parents=True)
        self.models_file.write_text("/a\na/\na//b\n/\nvendor/model\n", encoding="utf-8")

        self.assertEqual(self.provider.fetch_models(), ["vendor/model"])


if __name__ == "__main__":
    unittest.main()
