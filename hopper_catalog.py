# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Miguel Euraque

"""Shared file handling for Hopper's provider and standalone CLI."""

from __future__ import annotations

import contextlib
import os
from pathlib import Path
import sys
import tempfile
import time
from typing import Iterator


_LOCK_TIMEOUT_SECONDS = 10.0
_RETRY_INTERVAL_SECONDS = 0.05


@contextlib.contextmanager
def catalog_lock(path: Path) -> Iterator[None]:
    """Lock the catalog at *path* using a stable adjacent lock file.

    The lock file is intentionally never removed: unlinking it while another
    process has it open could let later processes lock a different inode.
    Acquisition errors and timeouts propagate so callers fail closed.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_name(path.name + ".lock")

    if sys.platform == "win32":
        import msvcrt

        fd = os.open(str(lock_path), os.O_RDWR | os.O_CREAT, 0o644)
        try:
            if os.fstat(fd).st_size == 0:
                os.write(fd, b" ")
            deadline = time.monotonic() + _LOCK_TIMEOUT_SECONDS
            while True:
                try:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"timed out locking file: {path}")
                    time.sleep(_RETRY_INTERVAL_SECONDS)
            try:
                yield
            finally:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        finally:
            os.close(fd)
        return

    import fcntl

    fd = os.open(str(lock_path), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        deadline = time.monotonic() + _LOCK_TIMEOUT_SECONDS
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"timed out locking file: {path}")
                time.sleep(_RETRY_INTERVAL_SECONDS)
        try:
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


_HEADER = (
    "# Hopper OpenRouter models — one model ID per line.\n"
    "# Blank lines and lines beginning with # are ignored.\n"
    "# The manage commands rewrite this file, so custom comment lines\n"
    "# are not preserved.\n"
)


def hermes_home() -> Path:
    try:
        # Hermes can bind a different active profile from the launch
        # environment. Always prefer its resolver when available.
        from hermes_constants import get_hermes_home

        return get_hermes_home()
    except ImportError:
        pass
    configured = os.environ.get("HERMES_HOME", "").strip()
    if configured:
        # Host parity (hermes_constants._expand_hermes_home): $VARS, then ~.
        return Path(os.path.expandvars(configured)).expanduser()
    # Mirror Hermes' platform default (hermes_constants._get_platform_default_hermes_home):
    # %LOCALAPPDATA%\hermes on Windows, ~/.hermes elsewhere.
    suffix = os.environ.get("HERMES_DATA_DIR_SUFFIX", "")
    if sys.platform == "win32":
        local_appdata = os.environ.get("LOCALAPPDATA", "").strip()
        base = Path(local_appdata) if local_appdata else Path.home() / "AppData" / "Local"
        return base / ("hermes" + suffix)
    return Path.home() / (".hermes" + suffix)


def models_file() -> Path:
    configured = os.environ.get("HOPPER_MODELS_FILE", "").strip()
    if configured:
        return Path(os.path.expandvars(configured)).expanduser()
    return hermes_home() / "plugin-data" / "hopper" / "models.txt"


def validate_model_id(model: str) -> str:
    model = model.strip().lstrip("\ufeff").strip()
    if not model:
        raise ValueError("empty model ID")
    if model.startswith("#"):
        raise ValueError("comments are not model IDs")
    if any(ch.isspace() for ch in model):
        raise ValueError(f"model ID contains whitespace: {model!r}")
    if "/" not in model or not all(model.split("/")):
        raise ValueError(
            f"{model!r} does not look like an OpenRouter model ID "
            "(expected provider/model)"
        )
    return model


def read_models(path: Path) -> list[str]:
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for raw in lines:
        try:
            item = validate_model_id(raw)
        except ValueError:
            continue
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def write_models(path: Path, models: list[str]) -> None:
    """Atomically publish the catalog while the caller holds catalog_lock(path)."""

    unique: list[str] = []
    seen: set[str] = set()
    for raw in models:
        model = validate_model_id(raw)
        if model not in seen:
            seen.add(model)
            unique.append(model)

    content = _HEADER + "\n".join(unique) + ("\n" if unique else "")

    fd, tmp_name = tempfile.mkstemp(prefix="models.", dir=str(path.parent), text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
