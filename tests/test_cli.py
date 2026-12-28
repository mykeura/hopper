"""Standalone CLI regression tests for Hopper's catalog management."""

from __future__ import annotations

import base64
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
MANAGE = ROOT / "manage.py"


class HopperCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="hopper-cli-test-")
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.hermes_home = self.root / "hermes"
        self.catalog = self.root / "models.txt"
        self.env = os.environ.copy()
        self.env["HERMES_HOME"] = str(self.hermes_home)
        self.env["HOPPER_MODELS_FILE"] = str(self.catalog)

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", str(MANAGE), *args],
            cwd=self.root,
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )

    def models(self) -> list[str]:
        return [
            line
            for line in self.catalog.read_text(encoding="utf-8-sig").splitlines()
            if line and not line.startswith("#")
        ]

    def test_list_and_dump_on_missing_catalog_are_empty(self) -> None:
        listed = self.run_cli("list")
        dumped = self.run_cli("dump")

        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn("(no models configured)", listed.stdout)
        self.assertEqual(dumped.returncode, 0, dumped.stderr)
        self.assertEqual(dumped.stdout, "")
        self.assertFalse(self.catalog.exists())

    def test_remove_from_missing_catalog_keeps_it_empty(self) -> None:
        result = self.run_cli("remove", "provider/model")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.models(), [])

    def test_reset_clears_existing_catalog(self) -> None:
        self.catalog.write_text("old/model\n", encoding="utf-8")

        result = self.run_cli("reset")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.models(), [])

    def test_add_only_requested_models_and_keep_existing_models(self) -> None:
        added = self.run_cli("add", "new/model:free")
        self.assertEqual(added.returncode, 0, added.stderr)
        self.assertEqual(self.models(), ["new/model:free"])

        self.catalog.write_text("existing/model\n", encoding="utf-8")
        appended = self.run_cli("add", "another/model")
        self.assertEqual(appended.returncode, 0, appended.stderr)
        self.assertEqual(self.models(), ["existing/model", "another/model"])

    def test_unreadable_utf8_is_not_overwritten_by_add_or_remove(self) -> None:
        original = b"old/model\n\xff"
        self.catalog.write_bytes(original)
        for command in ("add", "remove"):
            with self.subTest(command=command):
                result = self.run_cli(command, "another/model")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(self.catalog.read_bytes(), original)

    def test_remove_preserves_other_existing_models(self) -> None:
        self.catalog.write_text("one/model\ntwo/model\n", encoding="utf-8")

        result = self.run_cli("remove", "one/model")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.models(), ["two/model"])

    def test_dump_is_machine_readable_and_reads_utf8_bom_catalog(self) -> None:
        self.catalog.write_bytes("\ufefffirst/model\nsecond/model:free\n".encode("utf-8"))

        result = self.run_cli("dump")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "first/model\nsecond/model:free\n")

    def test_replace_b64_replaces_catalog_and_strips_utf8_bom(self) -> None:
        payload = base64.b64encode(
            "\ufeffnew/model:free\nsecond/model\n".encode("utf-8")
        ).decode("ascii")
        self.catalog.write_text("old/model\n", encoding="utf-8")

        result = self.run_cli("replace-b64", payload)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.models(), ["new/model:free", "second/model"])

    def test_add_rejects_malformed_model_ids_without_mutating_catalog(self) -> None:
        invalid_ids = ("/a", "a/", "a//b", "/")
        for model_id in invalid_ids:
            with self.subTest(model_id=model_id):
                self.catalog.write_text("existing/model\n", encoding="utf-8")

                result = self.run_cli("add", model_id)

                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertIn("error:", result.stderr)
                self.assertEqual(self.models(), ["existing/model"])


if __name__ == "__main__":
    unittest.main()
