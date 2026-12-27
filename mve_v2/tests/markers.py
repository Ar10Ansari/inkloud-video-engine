"""Skip markers for tests that need things outside this package."""

from __future__ import annotations

import os
import shutil

import pytest

from mve_v2.config import EngineConfig

_renderer = EngineConfig().lemo_root / "core" / "render" / "video.mjs"

needs_renderer = pytest.mark.skipif(
    not (_renderer.exists() and shutil.which("node") and shutil.which("ffmpeg")),
    reason="needs Node, FFmpeg and a lemo-opuscar checkout (MVE_LEMO_ROOT)",
)
needs_network = pytest.mark.skipif(
    os.environ.get("MVE_LIVE_TESTS") != "1",
    reason="downloads from the internet; set MVE_LIVE_TESTS=1 to run",
)
