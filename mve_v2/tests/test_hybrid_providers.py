"""Phase 4 tests: licensing enforcement, anti-fake-motion validator, procedural WebGL2 & live stock providers."""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from mve_v2.assets import AssetCache, compute_motion_profile, file_sha256, is_license_allowed
from mve_v2.assets.providers import (
    ProceduralShaderVideoProvider,
    ProviderFetchRequest,
    WikimediaCommonsStockProvider,
)
from mve_v2.config import EngineConfig, SceneDirective
from mve_v2.tests.markers import needs_network, needs_renderer


def test_licensing_guardrails() -> None:
    assert is_license_allowed("CC0") is True
    assert is_license_allowed("Public domain") is True
    assert is_license_allowed("CC BY 4.0") is True
    assert is_license_allowed("Pexels License (Free commercial use)") is True
    assert is_license_allowed("Procedural Engine (MIT Shader Library)") is True

    assert is_license_allowed("CC BY-NC 4.0") is False
    assert is_license_allowed("CC BY-ND 3.0") is False
    assert is_license_allowed("All Rights Reserved") is False
    assert is_license_allowed("Editorial Only") is False
    assert is_license_allowed("") is False


def test_static_still_loop_rejected_by_motion_guard(tmp_path: Path) -> None:
    still = np.zeros((120, 160, 3), dtype=np.uint8)
    still[30:90, 40:120] = (180, 90, 50)
    static_frames = [still.copy() for _ in range(8)]
    mot = compute_motion_profile(static_frames)
    assert mot["mean_diff"] == 0.0
    assert mot["active_motion_fraction"] == 0.0


@needs_renderer
def test_procedural_shader_provider_creates_real_moving_video(tmp_path: Path) -> None:
    cache = AssetCache(tmp_path / "cache")
    prov = ProceduralShaderVideoProvider(cache, EngineConfig(cache_root=tmp_path / "cache"))
    scene = SceneDirective(
        scene_id="scene_test_proc",
        section_index=0,
        section_label="verse",
        start=0.0,
        end=4.0,
        lyric_focus="rain street night",
        emotional_tone="melancholic storm",
        visual_concept="Rain reflections over nocturnal neon street",
        narrative_role="Opening",
        search_queries=["rain street night"],
        ai_video_prompt="35mm rain street",
        procedural_world="nocturnal_rain_street",
    )
    req = ProviderFetchRequest(scene=scene, target_w=1280, target_h=720, fps=24, seed=42, work_dir=tmp_path / "work")
    recs = prov.fetch_candidates(req, limit=1)
    assert len(recs) == 1
    rec = recs[0]
    assert rec.frame_count >= 48
    assert rec.mean_motion_flow > 0.002
    assert Path(rec.local_path).exists()
    assert len(list(Path(rec.frames_dir).glob("f_*.jpg"))) == rec.frame_count
    checksums = cache.verify_all_checksums([rec.asset_id])
    assert checksums[rec.asset_id] == file_sha256(Path(rec.local_path))


@needs_network
def test_live_wikimedia_commons_stock_video_retrieval(tmp_path: Path) -> None:
    cache = AssetCache(tmp_path / "cache")
    prov = WikimediaCommonsStockProvider(cache)
    scene = SceneDirective(
        scene_id="scene_test_stock",
        section_index=0,
        section_label="chorus",
        start=0.0,
        end=5.0,
        lyric_focus="samandar ocean waves",
        emotional_tone="melancholic longing",
        visual_concept="Dark ocean waves rolling in moonlight",
        narrative_role="Verse atmosphere",
        search_queries=["ocean surface waves"],
        ai_video_prompt="ocean waves night",
        procedural_world="ocean_moonlight_swell",
    )
    req = ProviderFetchRequest(scene=scene, target_w=1280, target_h=720, fps=24, seed=7, work_dir=tmp_path / "work")
    recs = prov.fetch_candidates(req, limit=1)
    assert len(recs) == 1, "Live Wikimedia CC0/PD video search must yield at least 1 real moving clip"
    rec = recs[0]
    assert rec.source_type == "stock_video"
    assert is_license_allowed(rec.license_name)
    assert rec.frame_count >= 24
    assert rec.mean_motion_flow >= 0.0022
    assert rec.attribution != ""
