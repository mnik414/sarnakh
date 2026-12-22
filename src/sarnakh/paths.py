"""Filesystem locations used by sarnakh."""

from __future__ import annotations

import os
from pathlib import Path

from platformdirs import user_data_dir

PACKAGE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = PACKAGE_DIR / "assets"
STYLES_DIR = PACKAGE_DIR / "styles"


def app_data_dir() -> Path:
    """Per-user data directory, overridable with SARNAKH_DATA_DIR."""
    override = os.environ.get("SARNAKH_DATA_DIR")
    if override:
        return Path(override).expanduser()
    return Path(user_data_dir("sarnakh", appauthor=False))


def voices_dir() -> Path:
    return app_data_dir() / "voices"
