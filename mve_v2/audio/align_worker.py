"""Phase 2 GPU/ML Audio Worker — Demucs stem split, MMS_FA alignment, and Librosa musical intelligence.

Runs in any Python that has torch, torchaudio, demucs and librosa; it does not import the
rest of mve_v2. Emits a raw JSON payload for AudioAnalyzer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import librosa
import numpy as np
import torch
import torchaudio
from scipy.io import wavfile

# Import the sibling module directly: going through the mve_v2 package would pull in pydantic,
# which an audio-only environment may not have.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from multilingual import to_mms_token  # noqa: E402

# Krumhansl-Schmuckler pitch class profiles (C = index 0)
_PITCH_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_wav_mono_16k(path: Path) -> tuple[torch.Tensor, int]:
    sr, data = wavfile.read(str(path))
    if data.dtype == np.int16:
        arr = data.astype(np.float32) / 32768.0
    elif data.dtype == np.int32:
        arr = data.astype(np.float32) / 2147483648.0
    elif data.dtype == np.uint8:
        arr = (data.astype(np.float32) - 128.0) / 128.0
    else:
        arr = data.astype(np.float32)
    if arr.ndim == 2:
        arr = arr.mean(axis=1)
    wav = torch.from_numpy(arr).unsqueeze(0)
    if sr != 16000:
        wav = torchaudio.functional.resample(wav, sr, 16000)
        sr = 16000
    return wav, sr


def separate_vocals_cached(mix_wav: Path, cache_dir: Path) -> tuple[Path, Path]:
    """Run Demucs two-stems vocal separation once per audio content hash."""
    wav_hash = _file_sha256(mix_wav)[:16]
    stem_dir = cache_dir / "stems" / wav_hash
    vocals = stem_dir / "htdemucs" / mix_wav.stem / "vocals.wav"
    no_vocals = stem_dir / "htdemucs" / mix_wav.stem / "no_vocals.wav"
    if vocals.exists() and vocals.stat().st_size > 1000 and no_vocals.exists():
        return vocals, no_vocals

    stem_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, "-m", "demucs.separate",
        "--two-stems=vocals",
        "-n", "htdemucs",
        "--out", str(stem_dir),
        str(mix_wav),
    ]
    subprocess.run(cmd, check=True)
    if not vocals.exists():
        # Demucs output directory uses sanitized stem name
        found = list(stem_dir.rglob("vocals.wav"))
        if not found:
            raise FileNotFoundError(f"Demucs did not emit vocals.wav inside {stem_dir}")
        vocals = found[0]
        no_vocals = vocals.with_name("no_vocals.wav")
    return vocals, no_vocals


def estimate_key_and_mode(y: np.ndarray, sr: int) -> tuple[str, str]:
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    chroma_vec = np.mean(chroma, axis=1)
    best_score = -1e9
    best_key = "C"
    best_mode = "minor"
    for shift in range(12):
        rot = np.roll(chroma_vec, -shift)
        maj_corr = float(np.corrcoef(rot, _MAJOR_PROFILE)[0, 1])
        min_corr = float(np.corrcoef(rot, _MINOR_PROFILE)[0, 1])
        if maj_corr > best_score:
            best_score, best_key, best_mode = maj_corr, _PITCH_NAMES[shift], "major"
        if min_corr > best_score:
            best_score, best_key, best_mode = min_corr, _PITCH_NAMES[shift], "minor"
    return best_key, best_mode


def detect_musical_sections(
    duration: float,
    energy_10hz: np.ndarray,
    perc_ratio_10hz: np.ndarray,
    centroid_10hz: np.ndarray,
    phrases: list[dict],
    beats: list[dict],
    tempo_bpm: float,
) -> list[dict]:
    """Identify structural sections anchored by musical novelty & phrase pauses."""
    n = len(energy_10hz)
    times = np.arange(n) / 10.0

    # Novelty from smoothed multi-feature first-order diff
    win = 15  # 1.5 s smoothing
    kernel = np.ones(win) / win
    e_sm = np.convolve(energy_10hz, kernel, mode="same")
    p_sm = np.convolve(perc_ratio_10hz, kernel, mode="same")
    c_sm = np.convolve(centroid_10hz, kernel, mode="same")
    novelty = np.abs(np.gradient(e_sm)) * 2.0 + np.abs(np.gradient(p_sm)) + np.abs(np.gradient(c_sm))

    # Rhythmic editorial section pacing (~4.5-7.5s acts for music videos rather than 14s static holds)
    target_sections = max(4, min(14, int(round(duration / 5.5))))
    beat_times = np.array([b["t"] for b in beats]) if beats else np.array([])

    cuts = [0.0]
    min_gap = max(3.6, duration / (target_sections + 1.2))
    cand_indices = np.argsort(novelty)[::-1]
    for idx in cand_indices:
        t_cand = float(times[idx])
        if t_cand < 3.4 or t_cand > duration - 3.4:
            continue
        if all(abs(t_cand - c) >= min_gap for c in cuts):
            # Snap onto nearest musical beat within 0.6s if available
            if len(beat_times):
                nearest_b = float(beat_times[np.argmin(np.abs(beat_times - t_cand))])
                if abs(nearest_b - t_cand) <= 0.65:
                    t_cand = nearest_b
            cuts.append(round(t_cand, 3))
        if len(cuts) >= target_sections:
            break
    cuts.append(round(duration, 3))
    cuts = sorted(set(cuts))

    energies = []
    for i in range(len(cuts) - 1):
        i0 = int(cuts[i] * 10)
        i1 = max(i0 + 1, int(cuts[i + 1] * 10))
        energies.append(float(np.mean(energy_10hz[i0:i1])))
    e_hi = max(energies) if energies else 1.0
    e_lo = min(energies) if energies else 0.0

    sections: list[dict] = []
    for i in range(len(cuts) - 1):
        s0, s1 = cuts[i], cuts[i + 1]
        i0 = int(s0 * 10)
        i1 = max(i0 + 1, min(n, int(s1 * 10)))
        e_mean = float(np.mean(energy_10hz[i0:i1]))
        e_peak = float(np.max(energy_10hz[i0:i1]))
        p_mean = float(np.mean(perc_ratio_10hz[i0:i1]))
        c_mean = float(np.mean(centroid_10hz[i0:i1]))

        in_sec_phrases = [
            p["index"]
            for p in phrases
            if (0.5 * (p["start"] + p["end"])) >= s0 and (0.5 * (p["start"] + p["end"])) < s1
        ]
        norm_e = (e_mean - e_lo) / max(1e-4, e_hi - e_lo)
        if i == 0 and len(in_sec_phrases) <= 1 and s1 - s0 < 10.0:
            label = "intro"
        elif i == len(cuts) - 2 and len(in_sec_phrases) <= 1 and s1 - s0 < 10.0:
            label = "outro"
        elif norm_e >= 0.72:
            label = "chorus" if len(in_sec_phrases) > 0 else "drop"
        elif norm_e >= 0.45:
            label = "pre_chorus" if i > 0 and i < len(cuts) - 2 else "verse"
        else:
            label = "bridge" if 0 < i < len(cuts) - 2 else "verse"

        sections.append({
            "index": i,
            "label": label,
            "start": round(s0, 3),
            "end": round(s1, 3),
            "energy_mean": round(e_mean, 4),
            "energy_peak": round(e_peak, 4),
            "valence_score": round(float(np.clip(0.35 + 0.4 * c_mean - 0.1 * (1.0 - e_mean), 0.0, 1.0)), 4),
            "arousal_score": round(float(np.clip(0.55 * e_mean + 0.45 * p_mean, 0.0, 1.0)), 4),
            "percussiveness": round(p_mean, 4),
            "spectral_brightness": round(c_mean, 4),
            "tempo_local": round(tempo_bpm, 2),
            "phrase_indices": in_sec_phrases,
        })
    return sections


def run_worker(mix_wav: Path, lyrics_json: Path, cache_dir: Path, out_json: Path) -> None:
    phrases_raw: list[str] = json.loads(lyrics_json.read_text(encoding="utf-8"))
    vocals_wav, no_vocals_wav = separate_vocals_cached(mix_wav, cache_dir)

    words: list[dict] = []
    roman_tokens: list[str] = []
    for pi, ph in enumerate(phrases_raw):
        for wi, tok in enumerate(ph.split()):
            rom = to_mms_token(tok.strip(".,!?;:\"'()[]"))
            words.append({"id": f"w{len(words):03d}", "phrase": pi, "phrase_word": wi, "text": tok, "roman": rom})
            roman_tokens.append(rom)

    # Load mix & vocals for GPU MMS_FA forced alignment
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    bundle = torchaudio.pipelines.MMS_FA
    model = bundle.get_model().to(device)
    tokenizer = bundle.get_tokenizer()
    aligner = bundle.get_aligner()

    wav_v, sr_v = _load_wav_mono_16k(vocals_wav)
    with torch.inference_mode():
        emission, _ = model(wav_v.to(device))
    aligned = aligner(emission[0].cpu(), tokenizer(roman_tokens))
    ratio = wav_v.shape[1] / emission.shape[1] / sr_v
    v_np = wav_v.squeeze(0).numpy()
    for rec, spans in zip(words, aligned):
        st = round(spans[0].start * ratio, 3)
        en = round(max(st + 0.08, spans[-1].end * ratio), 3)
        s0, s1 = int(st * sr_v), min(len(v_np), int(en * sr_v))
        w_rms = float(np.sqrt(np.mean(v_np[s0:s1] ** 2))) if s1 > s0 else 0.0
        rec["start"] = st
        rec["end"] = en
        rec["vocal_rms"] = round(w_rms, 4)

    phrase_recs = []
    for pi, ph in enumerate(phrases_raw):
        pws = [w for w in words if w["phrase"] == pi]
        phrase_recs.append({"index": pi, "text": ph, "start": pws[0]["start"], "end": pws[-1]["end"]})

    # Librosa full acoustic intelligence on mix + stems
    y, sr = librosa.load(str(mix_wav), sr=22050)
    duration = round(float(len(y) / sr), 3)
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    tempo_bpm = round(float(np.atleast_1d(tempo)[0]), 2)

    hop = 2205  # exact 10 Hz feature grid (10 frames/sec)
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=hop)[0]
    y_harm, y_perc = librosa.effects.hpss(y)
    rms_harm = librosa.feature.rms(y=y_harm, hop_length=hop)[0]
    rms_perc = librosa.feature.rms(y=y_perc, hop_length=hop)[0]

    n_10hz = int(np.ceil(duration * 10))
    def _norm_pad(arr: np.ndarray, scale_max: float | None = None) -> np.ndarray:
        mx = scale_max or max(1e-6, float(np.percentile(arr, 98)))
        normed = np.clip(arr / mx, 0.0, 1.0)
        if len(normed) >= n_10hz:
            return normed[:n_10hz]
        return np.pad(normed, (0, n_10hz - len(normed)), mode="edge")

    energy_10hz = _norm_pad(rms)
    centroid_10hz = _norm_pad(centroid, scale_max=5500.0)
    perc_ratio_10hz = _norm_pad(rms_perc / (rms_harm + rms_perc + 1e-6), scale_max=1.0)

    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    beat_times = [round(float(librosa.frames_to_time(bf, sr=sr)), 3) for bf in beat_frames]
    beat_strengths = [round(float(onset_env[min(bf, len(onset_env) - 1)]), 3) for bf in beat_frames]
    beats = [{"t": t, "strength": s} for t, s in zip(beat_times, beat_strengths)]

    onset_frames = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, wait=8, pre_avg=6, post_avg=6, delta=0.35)
    onset_peaks = [round(float(librosa.frames_to_time(of, sr=sr)), 3) for of in onset_frames]

    key_name, mode_name = estimate_key_and_mode(y_harm if np.any(y_harm) else y, sr)

    # Instrumentation cues via frequency bands on STFT
    S = np.abs(librosa.stft(y, n_fft=2048))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    total_pow = float(np.mean(S) + 1e-8)
    bass_band = float(np.mean(S[(freqs >= 30) & (freqs < 180), :]) / total_pow)
    mid_band = float(np.mean(S[(freqs >= 180) & (freqs < 2000), :]) / total_pow)
    high_band = float(np.mean(S[(freqs >= 2000) & (freqs < 8000), :]) / total_pow)
    inst_profile = {
        "percussive_drive": round(float(np.mean(perc_ratio_10hz)), 3),
        "sub_bass_weight": round(float(np.clip(bass_band * 0.35, 0.0, 1.0)), 3),
        "harmonic_warmth": round(float(np.clip(mid_band * 0.45, 0.0, 1.0)), 3),
        "air_brightness": round(float(np.clip(high_band * 1.4, 0.0, 1.0)), 3),
    }

    sections = detect_musical_sections(
        duration, energy_10hz, perc_ratio_10hz, centroid_10hz, phrase_recs, beats, tempo_bpm
    )

    payload = {
        "audio_sha256": _file_sha256(mix_wav),
        "duration": duration,
        "tempo_bpm": tempo_bpm,
        "musical_key": key_name,
        "musical_mode": mode_name,
        "instrumentation_profile": inst_profile,
        "beats": beats,
        "onset_peaks": onset_peaks,
        "energy_curve": [round(float(x), 4) for x in energy_10hz],
        "rms_curve": [round(float(x), 4) for x in energy_10hz],
        "spectral_centroid_curve": [round(float(x), 4) for x in centroid_10hz],
        "percussive_ratio_curve": [round(float(x), 4) for x in perc_ratio_10hz],
        "sections": sections,
        "phrases": phrase_recs,
        "words": words,
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"AudioWorker OK | {duration}s | {tempo_bpm} BPM | {key_name} {mode_name} | {len(sections)} sections | {len(words)} words")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--mix-wav", required=True)
    p.add_argument("--lyrics-json", required=True)
    p.add_argument("--cache-dir", required=True)
    p.add_argument("--out-json", required=True)
    args = p.parse_args()
    run_worker(Path(args.mix_wav), Path(args.lyrics_json), Path(args.cache_dir), Path(args.out_json))


if __name__ == "__main__":
    main()
