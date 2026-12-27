"""Phase 5 tests: real visual metrics, semantic scoring, rejection of bad clips, anti-repetition."""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from mve_v2.assets import AssetCache, file_sha256
from mve_v2.assets.normalize import compute_dhash, normalize_video_clip
from mve_v2.assets.providers import ProviderFetchRequest, VisualProvider
from mve_v2.config import AssetRecord, CreativeDirection, EngineConfig, SceneDirective
from mve_v2.evaluator import VisualEvaluationCoordinator


def _write_synthetic_pack(
    frames_dir: Path,
    pattern: str,
    seed: int = 0,
    n_frames: int = 24,
) -> tuple[str, Path]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    base_mid = None

    for i in range(n_frames):
        img = Image.new("RGB", (640, 360), (14, 22, 34))
        draw = ImageDraw.Draw(img)
        if pattern == "moving_ocean":
            # Smooth moving ocean ripples & silver moonlight reflection
            for y in range(160, 360, 8):
                shift = int(20 * np.sin(y * 0.08 + i * 0.45))
                tone = 35 + int(28 * np.cos(y * 0.05 - i * 0.25))
                draw.line([(0, y), (640, y)], fill=(tone // 2, tone + 12, tone + 38), width=4)
                draw.ellipse([260 + shift, y - 2, 360 + shift, y + 3], fill=(165, 195, 220))
            draw.ellipse([270, 50, 320, 100], fill=(225, 232, 240))
        elif pattern == "frozen_static":
            draw.rectangle([100, 60, 540, 300], fill=(70, 80, 95))
            draw.ellipse([280, 120, 360, 200], fill=(200, 150, 100))
        elif pattern == "watermarked":
            for y in range(160, 360, 10):
                shift = int(15 * np.sin(y * 0.1 + i * 0.4))
                draw.rectangle([80 + shift, y, 220 + shift, y + 6], fill=(40, 90, 130))
            # Persistent bright corner watermark text block across every frame
            draw.rectangle([510, 315, 635, 355], fill=(252, 252, 252))
        elif pattern == "blurry_mud":
            noise = rng.integers(5, 12, size=(360, 640, 3), dtype=np.uint8)
            img = Image.fromarray(noise)
        elif pattern == "crimson_embers":
            img = Image.new("RGB", (640, 360), (22, 6, 8))
            draw = ImageDraw.Draw(img)
            for k in range(28):
                ex = int((k * 47 + i * 7) % 620)
                ey = int((350 - (k * 31 + i * 11) % 340))
                draw.ellipse([ex, ey, ex + 10, ey + 10], fill=(235, 78, 42))

        fp = frames_dir / f"f_{i + 1:04d}.jpg"
        img.save(fp, quality=92)
        if i == n_frames // 2:
            base_mid = img.copy()

    assert base_mid is not None
    # Create tiny real dummy mp4 backed by same seed checksum
    mp4 = frames_dir / "clip.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-framerate", "24", "-i", str(frames_dir / "f_%04d.jpg"), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(mp4)],
        check=True,
    )
    return compute_dhash(base_mid), mp4


class _PlantedProvider(VisualProvider):
    """Returns deliberately flawed candidate first, then clean candidate, to verify rejection loop."""

    provider_name = "planted_stock"
    source_type = "stock_video"

    def __init__(self, assets: list[AssetRecord]):
        self.assets = assets

    def is_available(self) -> tuple[bool, str]:
        return True, "Ready"

    def fetch_candidates(self, req: ProviderFetchRequest, limit: int = 3) -> list[AssetRecord]:
        return list(self.assets)


def test_evaluator_rejects_static_watermarked_and_duplicate_clips(tmp_path: Path) -> None:
    cache = AssetCache(tmp_path / "cache")

    def make_rec(name: str, pattern: str, query: str) -> AssetRecord:
        fdir = tmp_path / f"frames_{name}"
        dhash, mp4 = _write_synthetic_pack(fdir, pattern)
        return cache.register(
            AssetRecord(
                asset_id=name,
                sha256=file_sha256(mp4),
                provider="planted_stock",
                source_type="stock_video",
                source_id=f"src_{name}",
                query_or_prompt=query,
                local_path=str(mp4),
                frames_dir=str(fdir),
                license_name="CC0",
                width=640,
                height=360,
                fps=24.0,
                duration=1.0,
                frame_count=24,
                mean_motion_flow=0.0 if pattern == "frozen_static" else 0.03,
                perceptual_hash=dhash,
            )
        )

    rec_frozen = make_rec("bad_frozen", "frozen_static", "ocean moon waves")
    rec_wm = make_rec("bad_watermark", "watermarked", "ocean moon waves")
    rec_offtopic = make_rec("bad_offtopic", "crimson_embers", "volcano lava fire embers")
    rec_good1 = make_rec("good_ocean", "moving_ocean", "ocean moon waves coastal dusk")
    rec_dup1 = make_rec("dup_ocean", "moving_ocean", "ocean moon waves coastal dusk")
    rec_good2 = make_rec("good_embers", "crimson_embers", "crimson fire embers storm dark")

    scenes = [
        SceneDirective(
            scene_id="scene_00",
            section_index=0,
            section_label="verse",
            start=0.0,
            end=5.0,
            lyric_focus="samandar lehar waves",
            emotional_tone="melancholic ocean twilight",
            visual_concept="Moonlit ocean waves rolling across dark water",
            narrative_role="Opening sea",
            search_queries=["ocean moon waves coastal dusk"],
            ai_video_prompt="dark ocean waves",
            procedural_world="ocean_moonlight_swell",
            palette_hex=["#050E17", "#6EA8D9", "#F5B895"],
            expected_motion_level=0.5,
        ),
        SceneDirective(
            scene_id="scene_01",
            section_index=1,
            section_label="chorus",
            start=5.0,
            end=10.0,
            lyric_focus="burning crimson embers storm",
            emotional_tone="stormy crimson fire",
            visual_concept="Glowing crimson fire embers rising in darkness",
            narrative_role="Chorus peak",
            search_queries=["crimson fire embers storm dark"],
            ai_video_prompt="glowing crimson embers",
            procedural_world="volumetric_crimson_horizon",
            palette_hex=["#170407", "#D93829", "#FF9A5C"],
            expected_motion_level=0.75,
        ),
    ]
    direction = CreativeDirection(
        director_provider="semantic_local",
        model_name="test",
        song_title="Test",
        artist="Test",
        concept_summary="Test arc",
        visual_identity="Dark ocean to crimson",
        scenes=scenes,
    )

    cfg = EngineConfig(cache_root=tmp_path / "cache", min_eval_score=0.52)
    planted = _PlantedProvider([rec_frozen, rec_wm, rec_offtopic, rec_good1, rec_dup1, rec_good2])
    coord = VisualEvaluationCoordinator(cfg, cache, providers=[planted])

    # Verify individual rejection criteria cleanly directly on each flawed record
    rep_frozen, _ = coord._evaluate_candidate(rec_frozen, scenes[0], [], None)
    rep_wm, _ = coord._evaluate_candidate(rec_wm, scenes[0], [], None)
    rep_off, _ = coord._evaluate_candidate(rec_offtopic, scenes[0], [], None)
    rep_dup, _ = coord._evaluate_candidate(rec_dup1, scenes[0], [rec_good1], None)

    assert not rep_frozen.passed and any("static_or_insufficient_motion" in r for r in rep_frozen.rejection_reasons)
    assert not rep_wm.passed and any("suspected_corner_watermark_or_static_logo" in r for r in rep_wm.rejection_reasons)
    assert not rep_off.passed and any("low_semantic_relevance" in r for r in rep_off.rejection_reasons)
    assert not rep_dup.passed and any("near_duplicate_dhash" in r or "exact_duplicate" in r for r in rep_dup.rejection_reasons)

    # Verify full automatic coordinator selection chooses only valid non-duplicate scenes
    bindings, locked, accepted, history = coord.resolve_and_evaluate_all(direction, 640, 360, tmp_path / "work")
    assert len(bindings) == 2
    assert bindings[0].asset_id == "good_ocean"
    assert bindings[1].asset_id == "good_embers"
    assert all(r.passed for r in accepted)
