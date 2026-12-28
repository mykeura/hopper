import contextlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


def load_manage():
    source = Path(__file__).resolve().parents[1] / "manage.py"
    spec = importlib.util.spec_from_file_location("hopper_test_manage", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HopperCacheTests(unittest.TestCase):
    def setUp(self):
        self.manage = load_manage()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.cache = self.home / "provider_models_cache.json"
        self.original = {
            "hopper": {"models": ["vendor/removed"]},
            "openrouter": {"models": ["vendor/kept"]},
        }
        self.cache.write_text(json.dumps(self.original), encoding="utf-8")
        self.manage.hermes_home = lambda: self.home

    def call_without_host_cache_api(self):
        # Force manage.py's stdlib fallback and keep any installed Hermes
        # modules from affecting this test.
        with patch.dict(sys.modules, {"hermes_cli.models": None}):
            self.manage._invalidate_host_cache()

    def test_cache_is_preserved_when_lock_times_out(self):
        if sys.platform == "win32":
            self.skipTest("POSIX flock timeout simulation")
        import fcntl

        with (
            patch.object(self.manage.catalog.time, "monotonic", side_effect=[0.0, 11.0]),
            patch.object(fcntl, "flock", side_effect=BlockingIOError),
        ):
            self.call_without_host_cache_api()

        self.assertEqual(json.loads(self.cache.read_text(encoding="utf-8")), self.original)

    def test_cache_is_preserved_when_lock_setup_fails(self):
        @contextlib.contextmanager
        def failed_lock(_path):
            raise OSError("lock unavailable")
            yield

        with patch.object(self.manage, "_provider_cache_lock", failed_lock):
            self.call_without_host_cache_api()

        self.assertEqual(json.loads(self.cache.read_text(encoding="utf-8")), self.original)

    def test_cache_invalidation_locks_and_removes_only_hopper(self):
        original_lock = self.manage._provider_cache_lock
        entered = []

        @contextlib.contextmanager
        def tracked_lock(path):
            with original_lock(path):
                entered.append(path)
                yield

        with patch.object(self.manage, "_provider_cache_lock", tracked_lock):
            self.call_without_host_cache_api()

        self.assertEqual(entered, [self.cache])
        self.assertEqual(
            json.loads(self.cache.read_text(encoding="utf-8")),
            {"openrouter": {"models": ["vendor/kept"]}},
        )


if __name__ == "__main__":
    unittest.main()
