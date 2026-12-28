#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Miguel Euraque

"""Manage the OpenRouter model list exposed by Hopper."""

from __future__ import annotations

import argparse
import base64
import binascii
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile


# Hermes can invoke this script with isolated Python (-I), where the
# script directory is absent from sys.path. Resolve the sibling explicitly.
_spec = importlib.util.spec_from_file_location(
    "hopper_catalog",
    Path(__file__).with_name("hopper_catalog.py"),
)
catalog = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(catalog)

hermes_home = catalog.hermes_home
models_file = catalog.models_file
validate_model_id = catalog.validate_model_id
_provider_cache_lock = catalog.catalog_lock


# Slug del provider que Hermes usa como clave en $HERMES_HOME/provider_models_cache.json.
# Hopper expone su catálogo a través de `fetch_models()`; el host lo cachea por un fingerprint
# que NO incluye el mtime de models.txt, así que al mutar el catálogo hay que invalidar esa
# entrada para que la siguiente lectura del selector re-fetchee el catálogo real.
_PROVIDER_CACHE_KEY = "hopper"


def _invalidate_host_cache() -> None:
    """Drop the host's cached Hopper model list so the next model-picker read re-fetches
    models.txt instead of serving the now-stale catalog from provider_models_cache.json.

    Prefers the host's own API (``clear_provider_models_cache``) when importable — that also
    clears any in-process memo. Falls back to removing the JSON key with stdlib only, which
    matters when this CLI is run with the user's python rather than Hermes' venv (the common
    case). The fallback edits the JSON under the same ``<file>.lock`` the host takes so a running
    Hermes cannot resurrect the deleted row mid-write. Best-effort: a failure here must never
    mask a catalog mutation that already landed on disk.
    """
    try:
        from hermes_cli.models import clear_provider_models_cache
    except Exception:
        clear_provider_models_cache = None
    if clear_provider_models_cache is not None:
        try:
            clear_provider_models_cache(_PROVIDER_CACHE_KEY)
            return
        except Exception:
            pass

    try:
        path = hermes_home() / "provider_models_cache.json"
        if not path.is_file():
            return
        with _provider_cache_lock(path):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return
            if not isinstance(raw, dict) or _PROVIDER_CACHE_KEY not in raw:
                return
            del raw[_PROVIDER_CACHE_KEY]
            fd, tmp_name = tempfile.mkstemp(
                prefix="provider_models_cache.", dir=str(path.parent), text=True
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(raw, handle, indent=None, ensure_ascii=False)
                os.replace(tmp_name, path)
            finally:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
    except Exception:
        pass


def cmd_list(_: argparse.Namespace) -> int:
    current = catalog.read_models(models_file())
    if not current:
        print("(no models configured)")
        return 0
    for model in current:
        print(model)
    return 0


def cmd_dump(_: argparse.Namespace) -> int:
    """Print only model IDs; empty catalogs produce no output.

    Machine-readable variant of ``list`` kept for any caller that parses the
    catalog without interpreting human-friendly CLI status text.
    """
    for model in catalog.read_models(models_file()):
        print(model)
    return 0


def cmd_replace_b64(args: argparse.Namespace) -> int:
    """Replace the catalog from a base64-encoded UTF-8 payload.

    Keeping user data in one opaque argument avoids shell quoting/injection
    problems and, importantly, avoids interpreter -c/-e flags that Hermes
    blocks by design when this helper is invoked as an executable file.
    """
    try:
        raw = base64.b64decode(args.payload.encode("ascii"), validate=True)
        text = raw.decode("utf-8-sig")
    except (UnicodeEncodeError, UnicodeDecodeError, binascii.Error) as exc:
        raise ValueError("invalid base64/UTF-8 model payload") from exc

    models: list[str] = []
    seen: set[str] = set()
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        value = raw_line.strip().lstrip("\ufeff").strip()
        if not value or value.startswith("#"):
            continue
        try:
            value = validate_model_id(value)
        except ValueError as exc:
            raise ValueError(f"line {line_no}: {exc}") from exc
        if value not in seen:
            seen.add(value)
            models.append(value)

    path = models_file()
    with catalog.catalog_lock(path):
        catalog.write_models(path, models)
    _invalidate_host_cache()
    print(f"Saved {len(models)} model(s).")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    requested = [validate_model_id(raw) for raw in args.models]
    path = models_file()
    with catalog.catalog_lock(path):
        current = catalog.read_models(path)
        updated = list(dict.fromkeys(current + requested))
        added = len(updated) - len(current)
        catalog.write_models(path, updated)
    _invalidate_host_cache()
    print(f"Added {added} model(s).")
    print(f"Hopper catalog: {models_file()}")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    targets = {validate_model_id(item) for item in args.models}
    path = models_file()
    with catalog.catalog_lock(path):
        current = catalog.read_models(path)
        new = [model for model in current if model not in targets]
        removed = len(current) - len(new)
        catalog.write_models(path, new)
    _invalidate_host_cache()
    print(f"Removed {removed} model(s).")
    return 0


def cmd_reset(_: argparse.Namespace) -> int:
    path = models_file()
    with catalog.catalog_lock(path):
        catalog.write_models(path, [])
    _invalidate_host_cache()
    print("Cleared Hopper's catalog.")
    print(f"Hopper catalog: {models_file()}")
    return 0


def cmd_file(_: argparse.Namespace) -> int:
    print(models_file())
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Manage the models exposed by Hopper in Hermes."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("list", help="List configured models")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("dump", help=argparse.SUPPRESS)
    p.set_defaults(func=cmd_dump)

    p = sub.add_parser("replace-b64", help=argparse.SUPPRESS)
    p.add_argument("payload")
    p.set_defaults(func=cmd_replace_b64)

    p = sub.add_parser("add", help="Add one or more OpenRouter model IDs")
    p.add_argument("models", nargs="+")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("remove", help="Remove one or more OpenRouter model IDs")
    p.add_argument("models", nargs="+")
    p.set_defaults(func=cmd_remove)

    p = sub.add_parser("reset", help="Clear all models from the Hopper catalog")
    p.set_defaults(func=cmd_reset)

    p = sub.add_parser("file", help="Print the Hopper models.txt path")
    p.set_defaults(func=cmd_file)

    args = parser.parse_args()
    try:
        return args.func(args)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
