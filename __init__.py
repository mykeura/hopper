# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Miguel Euraque

"""Hopper model provider for Hermes Agent.

Hopper exposes a user-curated list of OpenRouter model IDs without modifying
Hermes' built-in OpenRouter catalog.
"""

from __future__ import annotations

from . import hopper_catalog as catalog

from providers import register_provider

try:
    from plugins.model_providers.openrouter import OpenRouterProfile
except ImportError:
    # Standalone import (e.g. the `hermes plugins validate` capability probe
    # runs before bundled provider discovery, so the
    # `plugins.model_providers.*` alias does not exist yet). Trigger discovery
    # through the public API and retry. Inside normal discovery this branch
    # never runs because bundled plugins are imported first.
    try:
        from providers import get_provider_profile

        get_provider_profile("openrouter")
        from plugins.model_providers.openrouter import OpenRouterProfile
    except ImportError as exc:
        raise ImportError(
            "Hopper requires a Hermes version that includes the bundled OpenRouter "
            "model-provider plugin."
        ) from exc


DESCRIPTION = (
    "Add and manage custom OpenRouter models in Hermes "
    "without modifying the core catalog."
)


def _read_models() -> list[str]:
    try:
        path = catalog.models_file()
        # Existing catalogs can be read without write permissions. Writers
        # publish by atomic replacement, so readers see a complete snapshot.
        if not path.exists():
            with catalog.catalog_lock(path):
                if not path.exists():
                    catalog.write_models(path, [])
        return catalog.read_models(path)
    except (OSError, UnicodeDecodeError):
        # Leave inaccessible or malformed user files untouched.
        return []


class HopperProfile(OpenRouterProfile):
    """OpenRouter profile whose picker list is controlled by Hopper."""

    def fetch_models(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 8.0,
    ) -> list[str] | None:
        return _read_models()


hopper = HopperProfile(
    name="hopper",
    aliases=("hop",),
    # "hop" should normalize to "hopper" in the catalog/cache layer too, not
    # just at provider resolution — otherwise it caches under a second key
    # that cache invalidation never clears.
    catalog_aliases=True,
    # Hopper re-exposes OpenRouter's multi-vendor catalog, not a first-party
    # vendor list.
    aggregator=True,
    env_vars=("OPENROUTER_API_KEY",),
    # Share OpenRouter's override so proxy/residency-endpoint users are not
    # pinned to openrouter.ai while the bundled provider follows the var.
    base_url_env_var="OPENROUTER_BASE_URL",
    display_name="Hopper",
    description=DESCRIPTION,
    signup_url="https://openrouter.ai/keys",
    base_url="https://openrouter.ai/api/v1",
    models_url="https://openrouter.ai/api/v1/models",
    # The host merges fallback models into the picker. Only show user entries.
    fallback_models=(),
)

register_provider(hopper)
