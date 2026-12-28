from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import manage
from tests.support import load_provider


ROOT = Path(__file__).resolve().parents[1]
MANAGE = ROOT / "manage.py"


class CatalogConcurrencyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="hopper-catalog-test-")
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / "hermes"
        self.catalog = Path(self.temp.name) / "plugin-data" / "hopper" / "models.txt"
        self.env = os.environ.copy()
        self.env["HERMES_HOME"] = str(self.home)
        self.env["HOPPER_MODELS_FILE"] = str(self.catalog)

    def run_manage(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(MANAGE), *args],
            cwd=ROOT,
            env=self.env,
            text=True,
            capture_output=True,
            timeout=20,
            check=False,
        )

    def read_model_ids(self) -> set[str]:
        return {
            line.strip()
            for line in self.catalog.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }

    def test_parallel_adds_preserve_both_updates(self) -> None:
        self.catalog.parent.mkdir(parents=True)
        self.catalog.write_text("a/x\n", encoding="utf-8")

        start = threading.Barrier(3)
        results: list[subprocess.CompletedProcess[str]] = []

        def add(model: str) -> None:
            start.wait()
            results.append(self.run_manage("add", model))

        workers = [
            threading.Thread(target=add, args=("b/y",)),
            threading.Thread(target=add, args=("c/z",)),
        ]
        for worker in workers:
            worker.start()
        start.wait()
        for worker in workers:
            worker.join(timeout=25)

        self.assertTrue(all(not worker.is_alive() for worker in workers))
        self.assertEqual([result.returncode for result in results], [0, 0])
        self.assertEqual(self.read_model_ids(), {"a/x", "b/y", "c/z"})

    def test_add_must_lock_before_reading(self) -> None:
        with patch.dict(os.environ, self.env), manage.catalog.catalog_lock(self.catalog):
            self.assert_add_blocked()

    def assert_add_blocked(self) -> None:
        # Attempt the competing operation synchronously at a known point
        # in the transaction. Skip the real ten-second timeout.
        with (
            patch.object(manage.catalog, "_LOCK_TIMEOUT_SECONDS", 0),
            patch.object(manage.catalog, "read_models") as read,
            self.assertRaises(TimeoutError),
        ):
            manage.cmd_add(argparse.Namespace(models=["b/y"]))
        read.assert_not_called()

    def test_provider_initialization_and_cli_add_share_lock(self) -> None:
        provider = load_provider()
        original_replace = os.replace

        def check_before_publish(source, destination):
            self.assertEqual(Path(destination), self.catalog)
            self.assert_add_blocked()
            original_replace(source, destination)

        with patch.dict(os.environ, self.env), patch.object(
            os, "replace", side_effect=check_before_publish
        ) as publish:
            self.assertEqual(provider.fetch_models(), [])
            publish.assert_called_once()

        # A subsequent writer must be able to acquire the released lock.
        result = self.run_manage("add", "b/y")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_model_ids(), {"b/y"})


if __name__ == "__main__":
    unittest.main()
