"""Phase 2 High-Level Audio & Lyric Intelligence Analyzer.

Bridges clean WAV preparation (FFmpeg), CUDA Demucs/MMS_FA/Librosa feature extraction
(`align_worker.py`), multilingual lyric understanding, and genre/mood synthesis.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from mve_v2.audio.multilingual import (
    analyze_phrase_semantics,
    detect_language_profile,
    parse_lyrics_phrases,
)
from mve_v2.config import (
    BeatEvent,
    EngineConfig,
    MusicalSection,
    PhraseTiming,
    SongIntelligence,
    WordTiming,
    get_logger,
)

log = get_logger("mve_v2.audio.analyzer")


def _infer_genres_and_mood(raw: dict, phrases: list[PhraseTiming]) -> tuple[list[str], str, str]:
    bpm = raw["tempo_bpm"]
    perc = raw["instrumentation_profile"]["percussive_drive"]
    bass = raw["instrumentation_profile"]["sub_bass_weight"]
    warmth = raw["instrumentation_profile"]["harmonic_warmth"]
    bright = raw["instrumentation_profile"]["air_brightness"]
    mode = raw["musical_mode"]
    wps = len(raw["words"]) / max(1.0, raw["duration"])

    genres: list[str] = []
    if wps > 2.3 and (perc > 0.36 or bass > 0.45):
        genres.append("hip_hop_rap")
    if warmth > 0.35 and perc < 0.38 and wps <= 2.3:
        genres.append("indie_acoustic_ballad")
    if 90 <= bpm <= 135 and bright > 0.25 and perc >= 0.30:
        genres.append("modern_pop_cinema")
    if bpm < 92 and warmth > 0.30:
        genres.append("ambient_lofi_soul")
    if not genres:
        genres.append("contemporary_cinematic" if perc < 0.42 else "alt_groove")

    neg_count = sum(1 for p in phrases if "melancholic" in p.sentiment or "conflicted" in p.sentiment)
    regret_count = sum(1 for p in phrases if "passage_of_time_regret" in getattr(p, "subtext_tags", []) or "diverging_paths_solitude" in getattr(p, "subtext_tags", []))
    avg_energy = sum(raw["energy_curve"]) / max(1, len(raw["energy_curve"]))

    if "hip_hop_rap" in genres and avg_energy > 0.45:
        overall_mood = "defiant_gritty_nocturnal"
    elif regret_count >= max(1, len(phrases) // 3) or (mode == "minor" and neg_count >= max(1, len(phrases) // 4)):
        overall_mood = "melancholic_cinematic_longing" if avg_energy < 0.62 else "stormy_heartbreak"
    elif mode == "major" and avg_energy > 0.52 and neg_count == 0:
        overall_mood = "luminous_uplifting"
    else:
        overall_mood = "atmospheric_intimate"

    # Compute first half vs peak/last half arc
    secs = raw["sections"]
    if len(secs) >= 3:
        e0 = secs[0]["energy_mean"]
        e_peak = max(s["energy_mean"] for s in secs)
        e_end = secs[-1]["energy_mean"]
        if e_peak - e0 > 0.12 and e_end < e_peak - 0.08:
            arc = "slow_burn_build_to_hollow_fade"
        elif e_peak - e0 > 0.12:
            arc = "escalating_crescendo"
        else:
            arc = "sustained_hypnotic_pulse"
    else:
        arc = "focused_vignette"
    return genres, overall_mood, arc


class AudioAnalyzer:
    """Extracts deterministic SongIntelligence from audio + lyrics."""

    def __init__(self, cfg: EngineConfig | None = None):
        self.cfg = cfg or EngineConfig()

    def _pick_ml_python(self) -> str:
        # Use the active Python if torch/demucs/librosa are present; otherwise the configured audio runtime
        required = ("torch", "torchaudio", "demucs", "librosa")
        if all(importlib.util.find_spec(m) is not None for m in required):
            return sys.executable
        cand = self.cfg.audio_python
        if cand and Path(cand).exists():
            return str(cand)
        raise RuntimeError(
            f"No Python runtime found with {required}. Checked current interpreter and {self.cfg.audio_python}"
        )

    def prepare_wav_slice(
        self,
        audio_path: Path,
        out_wav: Path,
        start_sec: float = 0.0,
        duration_sec: float | None = None,
        fade_out_sec: float = 0.5,
    ) -> Path:
        """Convert audio input (or temporal slice) to clean 44.1kHz stereo WAV with optional tail fade."""
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        probe_dur = self._probe_duration(audio_path)
        slice_dur = min(duration_sec, probe_dur - start_sec) if duration_sec else (probe_dur - start_sec)
        slice_dur = max(1.0, slice_dur)

        af_parts = []
        if fade_out_sec > 0 and slice_dur > fade_out_sec + 0.5:
            fade_st = max(0.0, slice_dur - fade_out_sec)
            af_parts.append(f"afade=t=out:st={fade_st:.3f}:d={fade_out_sec:.3f}:curve=hsin")

        cmd = ["ffmpeg", "-y", "-v", "error"]
        if start_sec > 0:
            cmd.extend(["-ss", f"{start_sec:.3f}"])
        cmd.extend(["-i", str(audio_path), "-t", f"{slice_dur:.3f}", "-ar", "44100", "-ac", "2"])
        if af_parts:
            cmd.extend(["-af", ",".join(af_parts)])
        cmd.append(str(out_wav))
        subprocess.run(cmd, check=True)
        return out_wav

    @staticmethod
    def _probe_duration(path: Path) -> float:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            text=True,
        ).strip()
        return float(out)

    def analyze(
        self,
        audio_path: Path,
        lyrics_text: str,
        song_title: str,
        artist: str = "Unknown",
        work_dir: Path | None = None,
        start_sec: float = 0.0,
        duration_sec: float | None = None,
    ) -> SongIntelligence:
        audio_path = Path(audio_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        phrases_str = parse_lyrics_phrases(lyrics_text)
        if not phrases_str:
            raise ValueError("Lyrics contained no alignable phrases after parsing.")

        work = Path(work_dir) if work_dir else (self.cfg.cache_root / "audio_work" / audio_path.stem)
        work.mkdir(parents=True, exist_ok=True)
        mix_wav = work / "mix.wav"

        # Cache-aware WAV slice preparation
        self.prepare_wav_slice(audio_path, mix_wav, start_sec=start_sec, duration_sec=duration_sec)
        ml_py = self._pick_ml_python()
        worker_script = Path(__file__).with_name("align_worker.py")
        out_json = work / "worker_audio.json"

        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
            json.dump(phrases_str, tf, ensure_ascii=False)
            lyrics_json = Path(tf.name)

        try:
            log.info("Running Phase 2 CUDA/ML audio worker for '%s' via %s", song_title, Path(ml_py).name)
            subprocess.run(
                [
                    ml_py,
                    str(worker_script),
                    "--mix-wav", str(mix_wav),
                    "--lyrics-json", str(lyrics_json),
                    "--cache-dir", str(self.cfg.cache_root),
                    "--out-json", str(out_json),
                ],
                check=True,
            )
        finally:
            lyrics_json.unlink(missing_ok=True)

        raw = json.loads(out_json.read_text(encoding="utf-8"))

        import re
        from mve_v2.audio.multilingual import to_mms_token

        word_freq: dict[str, int] = {}
        for p in raw["phrases"]:
            for tok in re.findall(r"[A-Za-z0-9\u0900-\u097F']+", p["text"]):
                low = re.sub(r"[^a-z]", "", to_mms_token(tok))
                if len(low) >= 4:
                    word_freq[low] = word_freq.get(low, 0) + 1
        repeated_words = {w for w, cnt in word_freq.items() if cnt >= 2}

        phrase_models: list[PhraseTiming] = []
        all_motifs: list[str] = []
        for p in raw["phrases"]:
            sem = analyze_phrase_semantics(p["text"], repeated_words=repeated_words)
            tags = list(sem["imagery_tags"])
            for t in tags:
                if t not in all_motifs:
                    all_motifs.append(t)
            phrase_models.append(
                PhraseTiming(
                    index=p["index"],
                    text=p["text"],
                    start=p["start"],
                    end=p["end"],
                    sentiment=str(sem["sentiment"]),
                    arousal=float(sem["arousal"]),
                    imagery_tags=tags,
                    subtext_tags=list(sem.get("subtext_tags") or []),
                    metaphor_frame=str(sem.get("metaphor_frame") or ""),
                    emphasis_words=list(sem.get("emphasis_words") or []),
                )
            )

        sections: list[MusicalSection] = []
        total_secs = max(1, len(raw["sections"]))
        for idx, s in enumerate(raw["sections"]):
            sec_tags: list[str] = []
            sec_subtexts: list[str] = []
            sec_frames: list[str] = []
            for pi in s["phrase_indices"]:
                if pi < len(phrase_models):
                    for tg in phrase_models[pi].imagery_tags:
                        if tg not in sec_tags:
                            sec_tags.append(tg)
                    for stg in phrase_models[pi].subtext_tags:
                        if stg not in sec_subtexts:
                            sec_subtexts.append(stg)
                    if phrase_models[pi].metaphor_frame:
                        sec_frames.append(phrase_models[pi].metaphor_frame)
            if idx == 0:
                n_phase = "establishing_atmosphere"
            elif idx == total_secs - 1:
                n_phase = "linger_aftermath" if s.get("energy_mean", 0.5) < 0.55 else "climactic_resolution"
            elif s.get("label") in ("chorus", "drop") or s.get("arousal_score", 0.5) > 0.65:
                n_phase = "emotional_reckoning"
            else:
                n_phase = "deepening_tension"

            sections.append(
                MusicalSection(
                    **s,
                    dominant_imagery=sec_tags,
                    emotional_subtext=sec_subtexts[0] if sec_subtexts else "introspective_longing",
                    metaphorical_concept=sec_frames[0] if sec_frames else "reflective_human_narrative",
                    narrative_phase=n_phase,
                )
            )

        genres, mood, arc = _infer_genres_and_mood(raw, phrase_models)
        lang_profile = detect_language_profile(phrases_str)

        si = SongIntelligence(
            song_title=song_title,
            artist=artist,
            audio_path=str(mix_wav),
            audio_sha256=raw["audio_sha256"],
            duration=raw["duration"],
            tempo_bpm=raw["tempo_bpm"],
            musical_key=raw["musical_key"],
            musical_mode=raw["musical_mode"],
            genre_candidates=genres,
            overall_mood=mood,
            emotional_arc=arc,
            language_profile=lang_profile,
            instrumentation_profile=raw["instrumentation_profile"],
            lyric_motifs=all_motifs,
            beats=[BeatEvent(**b) for b in raw["beats"]],
            onset_peaks=raw["onset_peaks"],
            energy_curve=raw["energy_curve"],
            rms_curve=raw["rms_curve"],
            spectral_centroid_curve=raw["spectral_centroid_curve"],
            percussive_ratio_curve=raw["percussive_ratio_curve"],
            sections=sections,
            phrases=phrase_models,
            words=[WordTiming(**w) for w in raw["words"]],
        )
        (work / "song_intelligence.json").write_text(si.model_dump_json(indent=2), encoding="utf-8")
        return si
