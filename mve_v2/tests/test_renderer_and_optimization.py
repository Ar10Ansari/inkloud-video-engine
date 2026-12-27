"""Phase 6 & 7 tests: versioned manifest checksums, deterministic Chromium output, budget & query dedup."""

from __future__ import annotations

import subprocess
from pathlib import Path

from mve_v2.assets import AssetCache, file_sha256
from mve_v2.assets.normalize import compute_dhash
from mve_v2.config import (
    AssetRecord,
    BeatEvent,
    BudgetConfig,
    CreativeDirection,
    EngineConfig,
    EvaluationScores,
    MusicalSection,
    PhraseTiming,
    RenderSceneBinding,
    SceneDirective,
    SongIntelligence,
    WordTiming,
)
from mve_v2.optimize import BudgetTracker, StageProfiler
from mve_v2.renderer import RenderBridge
from mve_v2.tests.markers import needs_renderer
from mve_v2.timeline import ManifestBuilder
from PIL import Image, ImageDraw


def _make_tiny_moving_asset(cache: AssetCache, asset_dir: Path, name: str) -> AssetRecord:
    frames_dir = asset_dir / f"frames_{name}"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for i in range(12):
        im = Image.new("RGB", (640, 360), (15, 25, 42))
        d = ImageDraw.Draw(im)
        d.ellipse([50 + i * 25, 110, 170 + i * 25, 230], fill=(220, 95, 65))
        im.save(frames_dir / f"f_{i + 1:04d}.jpg", quality=92)
    mp4 = asset_dir / f"{name}.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-framerate", "24", "-i", str(frames_dir / "f_%04d.jpg"), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(mp4)],
        check=True,
    )
    dhash = compute_dhash(Image.open(frames_dir / "f_0006.jpg"))
    return cache.register(
        AssetRecord(
            asset_id=name,
            sha256=file_sha256(mp4),
            provider="test_provider",
            source_type="stock_video",
            source_id=name,
            query_or_prompt="moving glow sky",
            local_path=str(mp4),
            frames_dir=str(frames_dir),
            license_name="CC0",
            width=640,
            height=360,
            fps=24.0,
            duration=0.5,
            frame_count=12,
            mean_motion_flow=0.04,
            perceptual_hash=dhash,
        )
    )


@needs_renderer
def test_deterministic_chromium_stage_and_manifest_freeze(tmp_path: Path) -> None:
    cfg = EngineConfig(cache_root=tmp_path / "cache", aspect_ratio="16:9", fps=24)
    cache = AssetCache(cfg.cache_root)
    rec = _make_tiny_moving_asset(cache, tmp_path, "glow01")

    song_intel = SongIntelligence(
        song_title="Determ Test",
        artist="Tester",
        audio_path=str(tmp_path / "dummy.wav"),
        audio_sha256="abc123" * 10,
        duration=2.5,
        tempo_bpm=120.0,
        musical_key="C",
        musical_mode="minor",
        genre_candidates=["indie_acoustic_ballad"],
        overall_mood="melancholic",
        emotional_arc="focused",
        language_profile={"english": 1.0},
        instrumentation_profile={"percussive_drive": 0.3, "sub_bass_weight": 0.4, "harmonic_warmth": 0.6, "air_brightness": 0.4},
        lyric_motifs=["rain"],
        beats=[BeatEvent(t=0.5, strength=1.5), BeatEvent(t=1.0, strength=1.8)],
        onset_peaks=[0.5],
        energy_curve=[0.4] * 30,
        rms_curve=[0.4] * 30,
        spectral_centroid_curve=[0.4] * 30,
        percussive_ratio_curve=[0.3] * 30,
        sections=[
            MusicalSection(
                index=0, label="verse", start=0.0, end=2.5,
                energy_mean=0.4, energy_peak=0.6, valence_score=0.3, arousal_score=0.5,
                percussiveness=0.3, spectral_brightness=0.4, tempo_local=120.0,
                dominant_imagery=["rain"], phrase_indices=[0],
            )
        ],
        phrases=[PhraseTiming(index=0, text="walking through twilight", start=0.2, end=2.3, imagery_tags=["rain"])],
        words=[
            WordTiming(id="w0", phrase=0, phrase_word=0, text="walking", roman="walking", start=0.2, end=0.8),
            WordTiming(id="w1", phrase=0, phrase_word=1, text="through", roman="through", start=0.8, end=1.4),
            WordTiming(id="w2", phrase=0, phrase_word=2, text="twilight", roman="twilight", start=1.4, end=2.3),
        ],
    )
    direction = CreativeDirection(
        director_provider="semantic_local",
        model_name="test",
        song_title="Determ Test",
        artist="Tester",
        concept_summary="Test concept",
        visual_identity="Cinema test",
        hero_keywords=["twilight"],
        scenes=[
            SceneDirective(
                scene_id="scene_00",
                section_index=0,
                section_label="verse",
                start=0.0,
                end=2.5,
                lyric_focus="walking through twilight",
                emotional_tone="melancholic",
                visual_concept="twilight motion",
                narrative_role="intro",
                search_queries=["moving glow sky"],
                ai_video_prompt="moving glow",
                procedural_world="nocturnal_rain_street",
            )
        ],
    )
    binding = RenderSceneBinding(
        scene_id="scene_00", start=0.0, end=2.5, source_type="stock_video",
        provider="test_provider", asset_id=rec.asset_id, asset_sha256=rec.sha256,
        frames_dir=rec.frames_dir, frame_count=rec.frame_count, asset_fps=rec.fps,
        clip_duration=rec.duration, camera_motion="slow_push", transition_in="hard_cut",
        palette_hex=["#0B1018", "#E6B47C", "#2A445C"], typography_style="editorial_serif",
    )
    eval_rep = EvaluationScores(
        asset_id=rec.asset_id, scene_id="scene_00",
        semantic_relevance=0.9, emotional_alignment=0.8, photorealism=0.85,
        sharpness=0.75, composition=0.8, motion_quality=0.85, continuity=0.9,
        repetition_penalty=0.0, composite_score=0.85, passed=True,
    )

    stage = tmp_path / "stage_determ"
    manifest = ManifestBuilder(cfg, cache).build_and_freeze(
        song_intel, direction, [binding], {rec.asset_id: rec}, [eval_rep], stage
    )
    assert (stage / "asset_lock.json").exists()
    assert (stage / "scene_manifest.v2.json").exists()
    assert manifest.frozen_checksums[rec.asset_id] == rec.sha256

    bridge = RenderBridge(cfg)
    bridge.stage_templates_and_fonts(stage)
    bridge.verify_readability(stage, manifest)

    # Render exact same timestamp twice to stills/run1 vs stills/run2 and assert pixel determinism!
    s1 = stage / "run1"
    s2 = stage / "run2"
    for out_s in (s1, s2):
        subprocess.run(
            ["node", str(cfg.lemo_root / "core" / "render" / "still.mjs"), str(stage), "0.75", "--out", str(out_s), "--size", "1280x720"],
            cwd=str(cfg.lemo_root),
            check=True,
        )
    assert (s1 / "t_0.75.jpg").read_bytes() == (s2 / "t_0.75.jpg").read_bytes()


def test_budget_and_profiler_guards() -> None:
    bt = BudgetTracker(BudgetConfig(max_ai_video_clips=1, max_ai_cost_usd=0.50, max_gemini_calls=2))
    assert bt.can_call_gemini() is True
    bt.record_gemini(1000, 0.002)
    bt.record_gemini(1000, 0.002)
    assert bt.can_call_gemini() is False

    assert bt.can_generate_ai_video(0.35) is True
    bt.record_ai_video(0.35)
    assert bt.can_generate_ai_video(0.35) is False  # exceeded clip count & USD cap

    assert bt.should_skip_duplicate_query("rain  street  night") is False
    assert bt.should_skip_duplicate_query("rain street night") is True

    prof = StageProfiler()
    with prof.span("unit_op"):
        _ = sum(range(1000))
    rep = prof.report()
    assert "unit_op" in rep["stage_timings_sec"]
