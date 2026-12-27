"""Phase 2 tests: multilingual lyric semantics, secret redaction, and live CUDA audio intelligence."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest

from mve_v2.audio import (
    AudioAnalyzer,
    analyze_phrase_semantics,
    detect_language_profile,
    parse_lyrics_phrases,
    to_mms_token,
)
from mve_v2.config import EngineConfig, redact_secrets

SAMPLE_AUDIO = Path(os.environ.get("MVE_TEST_AUDIO") or "no-sample-audio")

# Invented for this test; not from any song.
SAMPLE_LYRICS = """[Verse 1]
Neeli raat ka | dheema shehar
Khidki par baarish | chhat par shor
Chai thandi hui | kursi khaali
Main akela yahan | dil udaas hai
"""


def test_secret_redaction_strips_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyFakeSecretValueForTesting9999")
    msg = "Calling Gemini key=AIzaSyFakeSecretValueForTesting9999 failed Bearer my_secret_tok_12345"
    clean = redact_secrets(msg)
    assert "AIzaSyFakeSecretValueForTesting9999" not in clean
    assert "my_secret_tok_12345" not in clean


def test_multilingual_transliteration_and_semantics() -> None:
    phrases = parse_lyrics_phrases(SAMPLE_LYRICS)
    assert phrases[0] == "Neeli raat ka"
    assert "[Verse 1" not in " ".join(phrases)

    assert to_mms_token("आवाज़") == "aavaaz"  # precomposed or combining nukta
    assert to_mms_token("रास्ता") == "raastaa"
    assert to_mms_token("gulaabi") == "gulaabi"

    lang = detect_language_profile(phrases)
    assert lang["roman_indic"] > 0.3

    sem_rain = analyze_phrase_semantics("neela samandar, gehri lehar")
    assert "ocean_water" in sem_rain["imagery_tags"]

    sem_sad = analyze_phrase_semantics("Main akela yahan, dil udaas hai")
    assert "solitude_ache" in sem_sad["imagery_tags"]
    assert sem_sad["sentiment"] in ("melancholic", "intense_conflicted")


@pytest.mark.skipif(not SAMPLE_AUDIO.exists(), reason="set MVE_TEST_AUDIO to an audio file of 15 s or more")
def test_live_audio_intelligence_pipeline(tmp_path: Path) -> None:
    cfg = EngineConfig(cache_root=tmp_path / "cache")
    analyzer = AudioAnalyzer(cfg)
    si = analyzer.analyze(
        audio_path=SAMPLE_AUDIO,
        lyrics_text=SAMPLE_LYRICS,
        song_title="Sample",
        artist="Test Artist",
        work_dir=tmp_path / "work",
        start_sec=0.0,
        duration_sec=15.0,
    )
    assert 14.0 <= si.duration <= 16.0
    assert si.tempo_bpm > 40.0
    assert si.musical_mode in ("major", "minor")
    assert len(si.sections) >= 2
    assert len(si.phrases) == len(parse_lyrics_phrases(SAMPLE_LYRICS))
    assert all(w.end > w.start for w in si.words)
    assert len(si.beats) >= 5
    assert len(si.energy_curve) > 50
    assert (tmp_path / "work" / "song_intelligence.json").exists()
