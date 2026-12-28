"""Load Hopper as a plugin without importing or modifying a real Hermes profile."""

import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch


def load_provider():
    registered = []
    modules = {
        "providers": SimpleNamespace(register_provider=registered.append),
        "plugins.model_providers.openrouter": SimpleNamespace(OpenRouterProfile=SimpleNamespace),
        "hermes_constants": None,
    }
    init = Path(__file__).resolve().parents[1] / "__init__.py"
    spec = importlib.util.spec_from_file_location("_test_hopper", init)
    plugin = importlib.util.module_from_spec(spec)
    modules[spec.name] = plugin
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(plugin)
    return registered[0]
