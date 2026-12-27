"""Phase 3 tests: Gemini / OpenAI-compat / Semantic Creative Director routing & visual distinctiveness."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from mve_v2.config import (
    BeatEvent,
    EngineConfig,
    MusicalSection,
    PhraseTiming,
    SongIntelligence,
    WordTiming,
)
from mve_v2.director import (
    AudioSemanticDirector,
    DirectingOrchestrator,
    GeminiCreativeDirector,
    MissingCredentialError,
)


def _make_song(
    title: str,
    bpm: float,
    mode: str,
    genre: str,
    mood: str,
    motifs: list[str],
    lyrics: list[tuple[str, list[str], float, float]],
) -> SongIntelligence:
    phrases = []
    words = []
    sections = []
    t_cur = 0.0
    for idx, (text, tags, e, p_drive) in enumerate(lyrics):
        t_end = round(t_cur + 10.0, 2)
        phrases.append(
            PhraseTiming(index=idx, text=text, start=t_cur + 0.5, end=t_end - 0.5, sentiment=mood, arousal=e, imagery_tags=tags)
        )
        words.append(
            WordTiming(id=f"w{idx}", phrase=idx, phrase_word=0, text=text.split()[0], roman="tok", start=t_cur + 0.5, end=t_cur + 1.2)
        )
        sections.append(
            MusicalSection(
                index=idx,
                label="chorus" if e > 0.7 else ("intro" if idx == 0 else "verse"),
                start=t_cur,
                end=t_end,
                energy_mean=e,
                energy_peak=min(1.0, e + 0.15),
                valence_score=0.25 if mode == "minor" else 0.75,
                arousal_score=e,
                percussiveness=p_drive,
                spectral_brightness=0.35 if mode == "minor" else 0.65,
                tempo_local=bpm,
                dominant_imagery=tags,
                phrase_indices=[idx],
            )
        )
        t_cur = t_end

    beats = [BeatEvent(t=round(i * (60.0 / bpm), 3), strength=1.0) for i in range(int(t_cur / (60.0 / bpm)))]
    return SongIntelligence(
        song_title=title,
        artist="Test Artist",
        audio_path="dummy.wav",
        audio_sha256="deadbeef" * 8,
        duration=t_cur,
        tempo_bpm=bpm,
        musical_key="F#",
        musical_mode=mode,  # type: ignore[arg-type]
        genre_candidates=[genre],
        overall_mood=mood,
        emotional_arc="escalating_crescendo",
        language_profile={"english": 0.5, "roman_indic": 0.5, "devanagari": 0.0},
        instrumentation_profile={"percussive_drive": 0.45, "sub_bass_weight": 0.5, "harmonic_warmth": 0.4, "air_brightness": 0.4},
        lyric_motifs=motifs,
        beats=beats,
        onset_peaks=[2.0, 12.0],
        energy_curve=[0.5] * 100,
        rms_curve=[0.5] * 100,
        spectral_centroid_curve=[0.4] * 100,
        percussive_ratio_curve=[0.4] * 100,
        sections=sections,
        phrases=phrases,
        words=words,
    )


def test_different_songs_yield_distinct_creative_directions() -> None:
    ballad = _make_song(
        title="Monsoon Ballad",
        bpm=84.0,
        mode="minor",
        genre="indie_acoustic_ballad",
        mood="melancholic_cinematic_longing",
        motifs=["rain", "solitude_ache", "ocean_water"],
        lyrics=[
            ("thandi shaam aayi", ["night", "solitude_ache"], 0.25, 0.2),
            ("halki boondein", ["rain"], 0.42, 0.28),
            ("door samandar", ["ocean_water"], 0.62, 0.35),
        ],
    )
    hiphop = _make_song(
        title="Urban Anthem",
        bpm=134.0,
        mode="minor",
        genre="hip_hop_rap",
        mood="defiant_gritty_nocturnal",
        motifs=["street_city", "conflict_power", "fire_passion"],
        lyrics=[
            ("neon skyline after dark", ["street_city"], 0.58, 0.52),
            ("hold the crown and fight", ["conflict_power"], 0.85, 0.68),
            ("fire burning ashes", ["fire_passion"], 0.90, 0.72),
        ],
    )

    director = AudioSemanticDirector()
    d_ballad = director.direct(ballad, aspect_ratio="16:9")
    d_hiphop = director.direct(hiphop, aspect_ratio="9:16")

    assert d_ballad.scenes[0].typography_style == "editorial_serif"
    assert d_hiphop.scenes[0].typography_style == "bold_impact"
    assert d_ballad.color_script != d_hiphop.color_script
    assert d_ballad.scenes[0].search_queries != d_hiphop.scenes[0].search_queries
    assert d_ballad.scenes[-1].end == ballad.duration
    assert d_hiphop.scenes[-1].end == hiphop.duration


def test_orchestrator_failover_when_credentials_missing(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)

    song = _make_song(
        title="Test Song",
        bpm=120.0,
        mode="major",
        genre="modern_pop_cinema",
        mood="luminous_uplifting",
        motifs=["bloom_spring", "eyes_gaze"],
        lyrics=[("gulaabi khwab", ["bloom_spring"], 0.6, 0.4), ("chamakti aankhein", ["eyes_gaze"], 0.75, 0.48)],
    )
    orch = DirectingOrchestrator(EngineConfig(aspect_ratio="9:16"))
    res = orch.direct(song, out_dir=tmp_path)
    assert res.director_provider == "semantic_local"
    assert res.fallback_used is True
    assert "gemini" in res.fallback_reason.lower()
    assert (tmp_path / "creative_direction.json").exists()


def test_gemini_director_structured_output_and_cost(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("google.genai")
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyMockedTestKeyOnlyForSchemaValidation123")
    song = _make_song(
        title="Gemini Test",
        bpm=100.0,
        mode="minor",
        genre="contemporary_cinematic",
        mood="atmospheric_intimate",
        motifs=["rain", "street_city"],
        lyrics=[("lonely wet alley", ["rain"], 0.4, 0.3), ("neon skyline", ["street_city"], 0.75, 0.5)],
    )

    mock_payload = {
        "concept_summary": "A late-night walk fading from solitary rain toward backlit neon heights.",
        "visual_identity": "Anamorphic 35mm night blues warming to amber practicals.",
        "hero_keywords": ["solitude", "rain", "neon", "echo"],
        "scenes": [
            {
                "section_index": 0,
                "visual_concept": "Wet cobblestones reflecting single streetlamp.",
                "narrative_role": "Opening isolation",
                "search_queries": ["rain streetlamp night puddle", "lonely walker dark alley rain", "wet night sidewalk bokeh"],
                "ai_video_prompt": "Slow tracking shot along rain-soaked cobblestone street at midnight, warm amber puddle reflections",
                "procedural_world": "nocturnal_rain_street",
                "source_preference": "hybrid",
                "camera_motion": "slow_push",
                "lighting": "tungsten_sodium_key",
                "palette_hex": ["#081018", "#3B6B9B", "#E8B06F"],
                "typography_style": "editorial_serif",
                "transition_in": "hard_cut",
                "expected_motion_level": 0.4,
            },
            {
                "section_index": 1,
                "visual_concept": "Elevated nocturnal skyline emerging through rain haze.",
                "narrative_role": "Chorus emotional peak",
                "search_queries": ["night city skyline fog aerial", "neon signs rain reflection street", "traffic lights night bokeh"],
                "ai_video_prompt": "Wide aerial glide toward wet glowing skyscraper canyons in night drizzle, teal and amber contrast",
                "procedural_world": "volumetric_crimson_horizon",
                "source_preference": "hybrid",
                "camera_motion": "dynamic_tracking_push",
                "lighting": "neon_chromatic_rim",
                "palette_hex": ["#10070C", "#D93829", "#F4EFE9"],
                "typography_style": "editorial_serif",
                "transition_in": "whip_pan",
                "expected_motion_level": 0.8,
            },
        ],
    }

    fake_resp = SimpleNamespace(
        text=json.dumps(mock_payload),
        usage_metadata=SimpleNamespace(prompt_token_count=1200, candidates_token_count=450),
    )

    class _FakeModels:
        def generate_content(self, **kwargs):
            return fake_resp

    class _FakeClient:
        def __init__(self, api_key: str):
            self.models = _FakeModels()

    director = GeminiCreativeDirector("gemini-2.5-flash")
    assert director.is_available()[0] is True
    with patch("google.genai.Client", _FakeClient):
        cd = director.direct(song, aspect_ratio="16:9")

    assert cd.director_provider == "gemini"
    assert cd.estimated_tokens == 1650
    assert cd.estimated_cost_usd > 0
    assert len(cd.scenes) == 2
    assert cd.scenes[0].start == 0.0
    assert cd.scenes[-1].end == song.duration
