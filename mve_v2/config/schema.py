"""Canonical typed schemas for Music Video Engine V2."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field


class WordTiming(BaseModel):
    id: str
    phrase: int
    phrase_word: int
    text: str
    roman: str
    start: float
    end: float
    vocal_rms: float = 0.0


class PhraseTiming(BaseModel):
    index: int
    text: str
    start: float
    end: float
    sentiment: str = "neutral"
    arousal: float = 0.5
    imagery_tags: list[str] = Field(default_factory=list)
    subtext_tags: list[str] = Field(default_factory=list)
    metaphor_frame: str = ""
    emphasis_words: list[str] = Field(default_factory=list)


class BeatEvent(BaseModel):
    t: float
    strength: float


class MusicalSection(BaseModel):
    index: int
    label: str  # intro | verse | pre_chorus | chorus | bridge | drop | outro
    start: float
    end: float
    energy_mean: float
    energy_peak: float
    valence_score: float
    arousal_score: float
    percussiveness: float
    spectral_brightness: float
    tempo_local: float
    dominant_imagery: list[str] = Field(default_factory=list)
    phrase_indices: list[int] = Field(default_factory=list)
    emotional_subtext: str = ""
    metaphorical_concept: str = ""
    narrative_phase: str = ""


class SongIntelligence(BaseModel):
    song_title: str
    artist: str = "Unknown"
    audio_path: str
    audio_sha256: str = ""
    duration: float
    tempo_bpm: float
    musical_key: str
    musical_mode: Literal["major", "minor"]
    genre_candidates: list[str]
    overall_mood: str
    emotional_arc: str
    language_profile: dict[str, float]
    instrumentation_profile: dict[str, float]
    lyric_motifs: list[str]
    beats: list[BeatEvent]
    onset_peaks: list[float]
    envelope_fps: int = 10
    energy_curve: list[float]
    rms_curve: list[float]
    spectral_centroid_curve: list[float]
    percussive_ratio_curve: list[float]
    sections: list[MusicalSection]
    phrases: list[PhraseTiming]
    words: list[WordTiming]


class SceneDirective(BaseModel):
    scene_id: str
    section_index: int
    section_label: str
    start: float
    end: float
    lyric_focus: str
    emotional_tone: str
    visual_concept: str
    narrative_role: str
    search_queries: list[str]
    ai_video_prompt: str
    procedural_world: str
    source_preference: Literal["hybrid", "stock_first", "ai_first", "procedural"] = "hybrid"
    camera_motion: str = "slow_push"
    lighting: str = "moody_practical"
    palette_hex: list[str] = Field(default_factory=lambda: ["#0B1018", "#E6B47C", "#2A445C"])
    typography_style: Literal["editorial_serif", "bold_impact", "kinetic_minimal", "handwritten_warm"] = "editorial_serif"
    transition_in: Literal["hard_cut", "mist_dissolve", "whip_pan", "light_leak", "chromatic_shift", "optical_bloom"] = "hard_cut"
    expected_motion_level: float = 0.5
    chapter_title: str = ""
    subtext: str = ""
    film_look: str = "kodak_2383_cool_dusk"
    lyric_motion_mode: Literal["ballad_drift", "kinetic_build", "line_karaoke", "word_punch"] = "ballad_drift"
    env_anchor: str = ""
    matte_ratio: float = 0.0


class CreativeDirection(BaseModel):
    director_provider: str
    model_name: str
    song_title: str
    artist: str
    concept_summary: str
    visual_identity: str
    aspect_ratio: Literal["16:9", "9:16"] = "16:9"
    color_script: list[str] = Field(default_factory=list)
    hero_keywords: list[str] = Field(default_factory=list)
    scenes: list[SceneDirective]
    estimated_tokens: int = 0
    estimated_cost_usd: float = 0.0
    fallback_used: bool = False
    fallback_reason: str = ""
    visual_theme: str = "poetic_cinema_realism"
    film_look: str = "kodak_2383_cool_dusk"
    environment_thread: str = ""
    typography_pairing: dict[str, str] = Field(default_factory=dict)


class AssetRecord(BaseModel):
    asset_id: str
    sha256: str
    provider: str
    source_type: Literal["stock_video", "ai_video", "blender_3d", "procedural_video"]
    source_id: str
    source_url: str = ""
    query_or_prompt: str = ""
    local_path: str
    frames_dir: str = ""
    license_name: str
    attribution: str = ""
    commercial_ok: bool = True
    width: int
    height: int
    fps: float
    duration: float
    frame_count: int
    mean_motion_flow: float = 0.0
    perceptual_hash: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    usage_count: int = 1


class EvaluationScores(BaseModel):
    asset_id: str
    scene_id: str
    semantic_relevance: float
    emotional_alignment: float
    photorealism: float
    sharpness: float
    composition: float
    motion_quality: float
    continuity: float
    repetition_penalty: float
    composite_score: float
    passed: bool
    rejection_reasons: list[str] = Field(default_factory=list)
    frame_metrics: dict[str, Any] = Field(default_factory=dict)
    lyric_relevance: float = 0.0
    aesthetic_quality: float = 0.0
    graphic_integration: float = 0.85


class RenderSceneBinding(BaseModel):
    scene_id: str
    start: float
    end: float
    source_type: str
    provider: str
    asset_id: str
    asset_sha256: str
    frames_dir: str
    frame_count: int
    asset_fps: float
    clip_duration: float
    camera_motion: str
    transition_in: str
    palette_hex: list[str]
    typography_style: str
    grade_preset: dict[str, float] = Field(default_factory=dict)
    chapter_title: str = ""
    section_label: str = ""
    lyric_motion_mode: str = "ballad_drift"
    film_look: str = "kodak_2383_cool_dusk"
    matte_ratio: float = 0.0


class SceneManifestV2(BaseModel):
    schema_version: str = "2.0.0"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    song_hash: str
    config_hash: str
    width: int
    height: int
    fps: int
    duration: float
    audio_path: str
    song_intelligence: SongIntelligence
    creative_direction: CreativeDirection
    scene_bindings: list[RenderSceneBinding]
    locked_assets: dict[str, AssetRecord]
    frozen_checksums: dict[str, str]
    eval_reports: list[EvaluationScores]


def _env_path(name: str, default: Path) -> Path:
    """Path from environment variable `name` (made absolute), else `default`."""
    value = os.environ.get(name, "").strip()
    return Path(value).expanduser().resolve() if value else default


class BudgetConfig(BaseModel):
    max_ai_video_clips: int = 2
    max_ai_cost_usd: float = 1.50
    max_stock_candidates_per_scene: int = 5
    max_retries_per_scene: int = 3
    max_gemini_calls: int = 4
    cache_ttl_days: int = 30
    prefer_free_stock_first: bool = True
    allow_procedural_fallback: bool = True


class EngineConfig(BaseModel):
    workspace_root: Path = Field(default_factory=lambda: _env_path("MVE_WORKSPACE", Path.cwd()))
    cache_root: Path = Field(default_factory=lambda: _env_path("MVE_CACHE_DIR", Path.cwd() / "mve_v2_cache"))
    lemo_root: Path = Field(default_factory=lambda: _env_path("MVE_LEMO_ROOT", Path.cwd() / "lemo-opuscar"))
    audio_python: Path = Field(default_factory=lambda: _env_path("MVE_AUDIO_PYTHON", Path(sys.executable)))
    fonts_dir: Path = Field(default_factory=lambda: _env_path("MVE_FONTS_DIR", Path.cwd() / "fonts"))
    aspect_ratio: Literal["16:9", "9:16"] = "16:9"
    fps: int = 24
    workers: int = 3
    director_provider: str = "auto"  # auto | gemini | openai_compat | semantic_local
    allow_ai_video: bool = True
    allow_stock_video: bool = True
    allow_procedural_video: bool = True
    allow_gemini_vision: bool = True  # send frames and lyrics to Gemini for scoring
    min_eval_score: float = 0.56
    budget: BudgetConfig = Field(default_factory=BudgetConfig)
