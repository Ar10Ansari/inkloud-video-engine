"""Force-align |-split lyrics on Demucs vocals (MMS_FA) and extract librosa beat grid."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import unicodedata
from pathlib import Path

import librosa
import numpy as np
import torch
import torchaudio
from scipy.io import wavfile

# Phonetic Devanagari fallback if user supplies Devanagari instead of Romanized text
CONSONANTS = {
    "\u0915": "k", "\u0916": "kh", "\u0917": "g", "\u0918": "gh", "\u0919": "n",
    "\u091A": "ch", "\u091B": "chh", "\u091C": "j", "\u091D": "jh", "\u091E": "n",
    "\u091F": "t", "\u0920": "th", "\u0921": "d", "\u0922": "dh", "\u0923": "n",
    "\u0924": "t", "\u0925": "th", "\u0926": "d", "\u0927": "dh", "\u0928": "n",
    "\u092A": "p", "\u092B": "ph", "\u092C": "b", "\u092D": "bh", "\u092E": "m",
    "\u092F": "y", "\u0930": "r", "\u0932": "l", "\u0935": "v",
    "\u0936": "sh", "\u0937": "sh", "\u0938": "s", "\u0939": "h",
    "\u0958": "k", "\u0959": "kh", "\u095A": "g", "\u095B": "z",
    "\u095C": "r", "\u095D": "rh", "\u095E": "f", "\u095F": "y",
}
VOWELS = {
    "\u0905": "a", "\u0906": "aa", "\u0907": "i", "\u0908": "ee", "\u0909": "u",
    "\u090A": "oo", "\u090B": "ri", "\u090F": "e", "\u0910": "ai", "\u0913": "o", "\u0914": "au",
}
MATRAS = {
    "\u093E": "aa", "\u093F": "i", "\u0940": "ee", "\u0941": "u", "\u0942": "oo",
    "\u0943": "ri", "\u0947": "e", "\u0948": "ai", "\u094B": "o", "\u094C": "au",
}
HALANT = "\u094D"


def to_mms_token(word: str) -> str:
    w = unicodedata.normalize("NFC", word.strip())
    if "-" in w:
        return "".join(to_mms_token(p) for p in w.split("-") if p.strip()) or "a"
    # Normalize Unicode curly apostrophes and Cyrillic/homoglyph lookalikes if present
    w = w.replace("\u0435", "e").replace("\u0430", "a").replace("\u043E", "o").replace("\u2019", "'")
    if re.fullmatch(r"[A-Za-z0-9'\-]+", w):
        return re.sub(r"[^a-z']", "", w.lower()) or "a"
    out = []
    n = len(w)
    for idx, ch in enumerate(w):
        nxt = w[idx + 1] if idx + 1 < n else ""
        if ch in CONSONANTS:
            out.append(CONSONANTS[ch])
            if nxt != HALANT and nxt not in MATRAS and (idx < n - 1 or n <= 1):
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
    return re.sub(r"[^a-z']", "", "".join(out)) or "a"


def load_wav_16k(path: str) -> tuple[torch.Tensor, int]:
    sr, data = wavfile.read(path)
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


def parse_phrases(lyrics_path: str) -> list[str]:
    raw_lines = Path(lyrics_path).read_text(encoding="utf-8").splitlines()
    phrases: list[str] = []
    for raw in raw_lines:
        ln = raw.strip()
        if not ln or (ln.startswith("[") and ln.endswith("]")):
            continue
        if "|" in ln:
            parts = [p.strip() for p in ln.split("|") if p.strip()]
            phrases.extend(parts)
        else:
            # Split long lines cleanly on comma/clause boundaries (~3-6 words) if user omitted |
            toks = ln.split()
            if len(toks) > 6:
                chunks = [c.strip() for c in re.split(r",\s*", ln) if c.strip()]
                for ch in chunks:
                    wds = ch.split()
                    if len(wds) > 6:
                        mid = len(wds) // 2
                        phrases.append(" ".join(wds[:mid]))
                        phrases.append(" ".join(wds[mid:]))
                    else:
                        phrases.append(ch)
            else:
                phrases.append(ln)
    return phrases


def run_pipeline(vocals_wav: str, full_audio: str, lyrics_txt: str, out_json: str, start_sec: float = 0.0, end_sec: float = 0.0) -> None:
    phrases = parse_phrases(lyrics_txt)
    words = []
    roman = []
    for pi, ph in enumerate(phrases):
        for wi, tok in enumerate(ph.split()):
            rom = to_mms_token(tok.strip(".,!?;:\"'()[]"))
            words.append({"id": f"w{len(words):03d}", "phrase": pi, "phrase_word": wi, "text": tok, "roman": rom})
            roman.append(rom)

    bundle = torchaudio.pipelines.MMS_FA
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = bundle.get_model().to(device)
    tokenizer = bundle.get_tokenizer()
    aligner = bundle.get_aligner()

    wav, sr = load_wav_16k(vocals_wav)
    s_idx = int(max(0.0, start_sec) * sr)
    e_idx = int(end_sec * sr) if end_sec > start_sec else wav.shape[1]
    wav_slice = wav[:, s_idx:e_idx]
    offset_sec = s_idx / sr

    with torch.inference_mode():
        emission, _ = model(wav_slice.to(device))

    token_lists = tokenizer(roman)
    aligned = aligner(emission[0].cpu(), token_lists)
    ratio = wav_slice.shape[1] / emission.shape[1] / sr
    for rec, spans in zip(words, aligned):
        rec["start"] = round(offset_sec + spans[0].start * ratio, 3)
        rec["end"] = round(max(rec["start"] + 0.08, offset_sec + spans[-1].end * ratio), 3)

    phrase_recs = []
    for pi, ph in enumerate(phrases):
        pws = [w for w in words if w["phrase"] == pi]
        phrase_recs.append({"index": pi, "text": ph, "start": pws[0]["start"], "end": pws[-1]["end"]})

    # Track beats with librosa on the full mix slice
    y, lsr = librosa.load(full_audio, sr=22050, offset=start_sec, duration=(end_sec - start_sec) if end_sec > start_sec else None)
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=lsr)
    onset_env = librosa.onset.onset_strength(y=y, sr=lsr)
    beat_times = [round(float(start_sec + librosa.frames_to_time(bf, sr=lsr)), 3) for bf in beat_frames]
    beat_strengths = [round(float(onset_env[min(bf, len(onset_env) - 1)]), 3) for bf in beat_frames]

    payload = {
        "tempo_bpm": round(float(np.atleast_1d(tempo)[0]), 2),
        "beats": [{"t": t, "strength": s} for t, s in zip(beat_times, beat_strengths)],
        "phrases": phrase_recs,
        "words": words,
    }
    Path(out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Aligned {len(words)} words across {len(phrase_recs)} phrases | Tempo: {payload['tempo_bpm']} BPM | Beats: {len(beat_times)}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--vocals", required=True)
    p.add_argument("--mix", required=True)
    p.add_argument("--lyrics", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--end", type=float, default=0.0)
    args = p.parse_args()
    run_pipeline(args.vocals, args.mix, args.lyrics, args.out, args.start, args.end)


if __name__ == "__main__":
    main()
