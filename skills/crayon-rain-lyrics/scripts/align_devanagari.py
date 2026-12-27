"""Force-align exact Devanagari lyrics to a Demucs vocal stem using torchaudio MMS_FA.

Preserves every original Devanagari word verbatim while mapping each word 1-to-1 into
the 29-token lowercase Latin alphabet required by torchaudio.pipelines.MMS_FA.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import numpy as np
import torch
import torchaudio

# Phonetic Devanagari -> MMS_FA lowercase Latin transliteration table
CONSONANTS = {
    "\u0915": "k",   "\u0916": "kh",  "\u0917": "g",   "\u0918": "gh",  "\u0919": "n",
    "\u091A": "ch",  "\u091B": "chh", "\u091C": "j",   "\u091D": "jh",  "\u091E": "n",
    "\u091F": "t",   "\u0920": "th",  "\u0921": "d",   "\u0922": "dh",  "\u0923": "n",
    "\u0924": "t",   "\u0925": "th",  "\u0926": "d",   "\u0927": "dh",  "\u0928": "n",
    "\u092A": "p",   "\u092B": "ph",  "\u092C": "b",   "\u092D": "bh",  "\u092E": "m",
    "\u092F": "y",   "\u0930": "r",   "\u0932": "l",   "\u0935": "v",
    "\u0936": "sh",  "\u0937": "sh",  "\u0938": "s",   "\u0939": "h",
    "\u0958": "k",   "\u0959": "kh",  "\u095A": "g",   "\u095B": "z",
    "\u095C": "r",   "\u095D": "rh",  "\u095E": "f",   "\u095F": "y",
}

VOWELS = {
    "\u0905": "a",  "\u0906": "aa", "\u0907": "i",  "\u0908": "ee",
    "\u0909": "u",  "\u090A": "oo", "\u090B": "ri", "\u090F": "e",
    "\u0910": "ai", "\u0913": "o",  "\u0914": "au", "\u090D": "e", "\u0911": "o",
}

MATRAS = {
    "\u093E": "aa", "\u093F": "i",  "\u0940": "ee", "\u0941": "u",
    "\u0942": "oo", "\u0943": "ri", "\u0947": "e",  "\u0948": "ai",
    "\u094B": "o",  "\u094C": "au", "\u0945": "e",  "\u0949": "o",
}

NUKTA_BASE = {
    "\u0915": "\u0958", "\u0916": "\u0959", "\u0917": "\u095A",
    "\u091C": "\u095B", "\u0921": "\u095C", "\u0922": "\u095D",
    "\u092B": "\u095E", "\u092F": "\u095F",
}

HALANT = "\u094D"
NUKTA = "\u093C"
NASALS = {"\u0901", "\u0902", "\u0903"}


def devanagari_to_roman(word: str) -> str:
    """Convert one Devanagari word to clean lowercase Latin tokens valid in MMS_FA."""
    w = unicodedata.normalize("NFC", word.strip())
    if "-" in w:
        return "".join(devanagari_to_roman(part) for part in w.split("-") if part.strip()) or "a"
    # Keep ASCII letters if already Romanized
    if re.fullmatch(r"[A-Za-z'\-]+", w):
        return re.sub(r"[^a-z']", "", w.lower())

    chars = list(w)
    # Pre-merge base + nukta when input uses decomposed form
    merged: list[str] = []
    i = 0
    while i < len(chars):
        if i + 1 < len(chars) and chars[i + 1] == NUKTA and chars[i] in NUKTA_BASE:
            merged.append(NUKTA_BASE[chars[i]])
            i += 2
        else:
            merged.append(chars[i])
            i += 1

    out: list[str] = []
    n = len(merged)
    for idx, ch in enumerate(merged):
        nxt = merged[idx + 1] if idx + 1 < n else ""
        if ch in CONSONANTS:
            out.append(CONSONANTS[ch])
            if nxt != HALANT and nxt not in MATRAS:
                # Suppress final word-ending schwa except single-consonant words
                if idx < n - 1 or len(merged) <= 1:
                    out.append("a")
        elif ch in VOWELS:
            out.append(VOWELS[ch])
        elif ch in MATRAS:
            out.append(MATRAS[ch])
        elif ch in ("\u0901", "\u0902"):
            out.append("n")
        elif ch == "\u0903":
            out.append("h")
        elif "a" <= ch.lower() <= "z":
            out.append(ch.lower())
    token = re.sub(r"[^a-z']", "", "".join(out))
    return token or "a"


def load_audio_mono_16k(path: str) -> tuple[torch.Tensor, int]:
    """Load WAV via scipy/wave or ffmpeg fallback at 16 kHz mono (avoids torchcodec dependency)."""
    from scipy.io import wavfile

    try:
        sr, data = wavfile.read(path)
        if data.dtype == np.int16:
            arr = data.astype(np.float32) / 32768.0
        elif data.dtype == np.int32:
            arr = data.astype(np.float32) / 2147483648.0
        else:
            arr = data.astype(np.float32)
        if arr.ndim == 2:
            arr = arr.mean(axis=1)
        wav = torch.from_numpy(arr).unsqueeze(0)
    except Exception:
        tmp = str(Path(path).with_suffix(".tmp_16k.wav"))
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", tmp],
            check=True,
        )
        sr, data = wavfile.read(tmp)
        arr = (data.astype(np.float32) / 32768.0) if data.dtype == np.int16 else data.astype(np.float32)
        if arr.ndim == 2:
            arr = arr.mean(axis=1)
        wav = torch.from_numpy(arr).unsqueeze(0)
        os.remove(tmp)
    if sr != 16000:
        wav = torchaudio.functional.resample(wav, sr, 16000)
        sr = 16000
    return wav, sr


def align_words(vocals_wav: str, lyrics_txt: str, out_json: str, start_sec: float = 0.0, end_sec: float = 0.0) -> None:
    raw_lines = [ln.strip() for ln in Path(lyrics_txt).read_text(encoding="utf-8").splitlines() if ln.strip()]
    word_records = []
    roman_words = []
    for li, line in enumerate(raw_lines):
        tokens = [t for t in re.split(r"\s+", line) if t]
        for wi, tok in enumerate(tokens):
            clean_punct = tok.strip("।,!?\"'()[]")
            rom = devanagari_to_roman(clean_punct or tok)
            word_records.append({"id": f"w{len(word_records):03d}", "line": li, "line_word": wi, "text": tok, "roman": rom})
            roman_words.append(rom)

    bundle = torchaudio.pipelines.MMS_FA
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = bundle.get_model().to(device)
    tokenizer = bundle.get_tokenizer()
    aligner = bundle.get_aligner()

    wav, sr = load_audio_mono_16k(vocals_wav)
    total_sec = wav.shape[1] / sr
    s_idx = int(max(0.0, start_sec) * sr)
    e_idx = int(end_sec * sr) if end_sec > start_sec else wav.shape[1]
    wav_slice = wav[:, s_idx:e_idx]
    offset_sec = s_idx / sr

    with torch.inference_mode():
        emission, _ = model(wav_slice.to(device))

    token_lists = tokenizer(roman_words)
    aligned = aligner(emission[0].cpu(), token_lists)
    ratio = wav_slice.shape[1] / emission.shape[1] / sr

    samples = wav_slice[0].numpy()
    warnings = []
    for rec, spans in zip(word_records, aligned):
        if not spans:
            raise RuntimeError(f"Empty alignment span for word: {rec}")
        t0 = round(offset_sec + spans[0].start * ratio, 3)
        t1 = round(offset_sec + spans[-1].end * ratio, 3)
        rec["start"] = t0
        rec["end"] = max(round(t0 + 0.08, 3), t1)
        seg_audio = samples[int((t0 - offset_sec) * sr) : int((rec["end"] - offset_sec) * sr)]
        peak_db = float(20.0 * np.log10(np.max(np.abs(seg_audio)) + 1e-9)) if seg_audio.size else -90.0
        rec["vocal_peak_db"] = round(peak_db, 2)
        if peak_db < -35.0:
            warnings.append(f"{rec['id']} '{rec['text']}' ({t0}-{rec['end']}s) low vocal peak {peak_db:.1f} dB")

    payload = {
        "audio_duration": round(total_sec, 3),
        "sample_rate": sr,
        "lines": raw_lines,
        "words": word_records,
        "low_energy_warnings": warnings,
    }
    Path(out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Aligned {len(word_records)} Devanagari words across {len(raw_lines)} lines -> {out_json}")
    if warnings:
        print("WARNINGS (inspect vocal RMS):", *warnings, sep="\n  ")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--vocals", required=True, help="Demucs vocals.wav path")
    p.add_argument("--lyrics", required=True, help="UTF-8 Devanagari lyrics txt (1 line per visual line)")
    p.add_argument("--out", required=True, help="Output words.json path")
    p.add_argument("--start", type=float, default=0.0, help="Optional vocal start crop (seconds)")
    p.add_argument("--end", type=float, default=0.0, help="Optional vocal end crop (seconds)")
    args = p.parse_args()
    align_words(args.vocals, args.lyrics, args.out, args.start, args.end)


if __name__ == "__main__":
    main()
