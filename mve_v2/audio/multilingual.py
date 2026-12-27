"""Multilingual lyric parsing, phonetic alignment mapping, and semantic imagery analysis.

Supports English, Devanagari Hindi, and Romanized Hinglish / Urdu / Punjabi lyrics.
"""

from __future__ import annotations

import re
import unicodedata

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

# Extensible multilingual visual-motif lexicon (English + Romanized Hindi/Urdu/Punjabi roots)
IMAGERY_LEXICON: dict[str, set[str]] = {
    "rain": {"rain", "drizzle", "storm", "wet", "clouds", "baarish", "barish", "boond", "badal", "toofan"},
    "night": {"night", "evening", "midnight", "dark", "moon", "dream", "raat", "shaam", "andhera", "chaand", "neend", "khwab"},
    "street_city": {"street", "road", "city", "alley", "skyline", "highway", "gali", "shehar", "sadak"},
    "ocean_water": {"ocean", "sea", "waves", "water", "river", "shore", "samandar", "lehar", "paani", "nadi", "darya", "kinara"},
    "eyes_gaze": {"eyes", "face", "look", "gaze", "aankh", "aankhon", "nazar", "chehra"},
    "solitude_ache": {"alone", "lonely", "missing", "wait", "akela", "tanhai", "udaas", "dukh", "dard", "intezaar"},
    "time_memory": {"time", "clock", "memory", "memories", "yesterday", "samay", "waqt", "ghadi", "yaad"},
    "fire_passion": {"fire", "flame", "embers", "burn", "ash", "red", "crimson", "aag", "pyaar", "ishq", "dil"},
    "bloom_spring": {"flower", "rose", "spring", "petals", "bloom", "breath", "phool", "bahaar", "saans"},
    "music_stage": {"song", "melody", "guitar", "beat", "mic", "stage", "spotlight", "geet", "saaz"},
    "conflict_power": {"fight", "battle", "win", "crown", "power", "king", "war", "jeet", "jung"},
}

# Deeper cultural & metaphorical subtext families (maps idioms -> cinematographic meaning, not literal clichés)
SUBTEXT_LEXICON: dict[str, set[str]] = {
    "passage_of_time_regret": {
        "regret", "hours", "clock", "yesterday", "late", "missed", "faded", "gone",
        "samay", "waqt", "ghadi", "beet", "intezaar",
    },
    "diverging_paths_longing": {
        "road", "roads", "path", "alone", "lost", "leaving", "parting", "apart",
        "raasta", "safar", "akela", "tanhai", "door", "judai",
    },
    "intimate_memory_dusk": {
        "evening", "twilight", "memory", "love", "heart",
        "shaam", "pyaar", "ishq", "dil", "yaad", "khwab", "nazar", "aankh", "chehra",
    },
    "urban_defiance_velocity": {
        "city", "street", "king", "crown", "game", "fight", "hustle", "power", "shehar",
    },
    "elemental_awe_wonder": {
        "ocean", "sky", "storm", "rain", "waves", "clouds", "stars",
        "samandar", "baarish", "aasmaan", "chaand", "taare", "phool",
    },
}

_METAPHOR_FRAME_DESC: dict[str, str] = {
    "passage_of_time_regret": "irreversible_time_and_quiet_remorse",
    "diverging_paths_longing": "unspoken_distance_and_diverging_paths",
    "intimate_memory_dusk": "fading_twilight_memory_and_tenderness",
    "urban_defiance_velocity": "kinetic_metropolitan_ambition_and_grit",
    "elemental_awe_wonder": "quiet_elemental_vastness_and_reflection",
}

_FUNCTION_STOPWORDS: set[str] = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from", "had", "has", "have",
    "he", "her", "his", "i", "if", "in", "is", "it", "its", "me", "my", "no", "not", "of", "on",
    "or", "our", "out", "she", "so", "that", "the", "their", "them", "they", "this", "to", "too",
    "up", "we", "what", "when", "who", "will", "with", "you", "your", "cant", "youre", "im", "dont",
    "si", "ki", "ka", "ke", "de", "di", "da", "te", "na", "naa", "hun", "ho", "hai", "hain",
    "main", "mein", "tu", "eh", "oh", "jo", "je", "ni", "vi", "ne", "se", "par", "ko", "kya",
    "kaisi", "kyun", "kis", "haan", "ab", "ye", "kar", "karo", "mat", "wala",
    "tera", "tere", "meri", "mere", "thoda",
}

ROMAN_INDIC_HINTS = {
    "hai", "hain", "na", "nahi", "si", "ki", "ka", "ke", "de", "di", "da", "te",
    "main", "mein", "tu", "tum", "tera", "tere", "meri", "mere", "hun", "ho", "kaisi", "kyun",
    "dil", "jaan", "shaam", "raat", "pyaar", "ishq", "pal", "yaar", "dukh", "wala", "se",
}

VALENCE_POS = {"love", "dream", "joy", "hope", "bloom", "smile", "pyaar", "ishq", "khush", "khushi", "bahaar", "khwab", "sukoon"}
VALENCE_NEG = {"broken", "cry", "pain", "tears", "lonely", "never", "dead", "regret", "nahi", "dard", "dukh", "udaas", "toote", "judai"}
AROUSAL_HIGH = {"storm", "fire", "fight", "run", "jump", "dance", "shout", "power", "battle", "aag", "toofan", "nacho"}


def to_mms_token(word: str) -> str:
    """Convert Latin or Devanagari word token into MMS_FA's lowercase alphabet."""
    w = unicodedata.normalize("NFC", word.strip())
    if "-" in w:
        return "".join(to_mms_token(p) for p in w.split("-") if p.strip()) or "a"
    w = w.replace("\u0435", "e").replace("\u0430", "a").replace("\u043E", "o").replace("\u2019", "'")
    if re.fullmatch(r"[A-Za-z0-9'\-]+", w):
        return re.sub(r"[^a-z']", "", w.lower()) or "a"

    chars = list(w)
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
            if nxt != HALANT and nxt not in MATRAS and (idx < n - 1 or len(merged) <= 1):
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


def parse_lyrics_phrases(lyrics_text: str) -> list[str]:
    """Parse user lyrics into display phrases, respecting | delimiters while ignoring [Section] tags."""
    phrases: list[str] = []
    for raw in lyrics_text.splitlines():
        ln = raw.strip()
        if not ln or (ln.startswith("[") and ln.endswith("]")):
            continue
        if "|" in ln:
            phrases.extend([p.strip() for p in ln.split("|") if p.strip()])
        else:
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


def _normalize_tokens(text: str) -> list[str]:
    cleaned = re.sub(r"[^A-Za-z0-9\u0900-\u097F\s]", " ", text.lower())
    return [tok for tok in cleaned.split() if tok]


def detect_language_profile(phrases: list[str]) -> dict[str, float]:
    """Estimate fraction of Devanagari, Romanized Hindi/Urdu/Punjabi, and English tokens."""
    total = 0
    dev = 0
    indic_rom = 0
    english_like = 0
    for ph in phrases:
        for tok in ph.split():
            if not tok.strip():
                continue
            total += 1
            if any("\u0900" <= c <= "\u097F" for c in tok):
                dev += 1
            else:
                low = re.sub(r"[^a-z]", "", tok.lower())
                if low in ROMAN_INDIC_HINTS or any(k in low for k in ("aa", "ee", "oo", "kh", "gh", "jh", "chh", "bh")):
                    indic_rom += 1
                else:
                    english_like += 1
    if total == 0:
        return {"english": 1.0, "roman_indic": 0.0, "devanagari": 0.0}
    return {
        "english": round(english_like / total, 3),
        "roman_indic": round(indic_rom / total, 3),
        "devanagari": round(dev / total, 3),
    }


def extract_emphasis_words(text: str, repeated_words: set[str] | None = None) -> list[str]:
    """Identify semantically salient or emotionally stressed words in a phrase cleanly."""
    raw_toks = text.split()
    scored: list[tuple[float, str]] = []
    seen_low: dict[str, int] = {}
    rep = repeated_words or set()

    for raw in raw_toks:
        clean = re.sub(r"[^A-Za-z0-9\u0900-\u097F']", "", raw).strip("'")
        low = re.sub(r"[^a-z0-9]", "", to_mms_token(clean))
        if not low or len(low) < 3 or low in _FUNCTION_STOPWORDS:
            continue
        seen_low[low] = seen_low.get(low, 0) + 1
        w = 0.0
        if low in VALENCE_NEG or low in VALENCE_POS or low in AROUSAL_HIGH:
            w += 2.2
        if any(low in s for s in SUBTEXT_LEXICON.values()):
            w += 2.0
        if any(low in s for s in IMAGERY_LEXICON.values()):
            w += 1.5
        if low in rep or seen_low[low] > 1:
            w += 1.4
        if clean and clean[0].isupper() and len(clean) > 3:
            w += 0.3
        if w >= 1.2:
            scored.append((w, clean.lower()))

    scored.sort(key=lambda x: -x[0])
    out: list[str] = []
    for _, word in scored:
        if word not in out:
            out.append(word)
        if len(out) >= 3:
            break
    if not out:
        # Pick longest non-stopword content word as natural lyrical focal accent
        content = [
            re.sub(r"[^A-Za-z0-9\u0900-\u097F'-]", "", t).strip("'").lower()
            for t in raw_toks
            if len(re.sub(r"[^a-z]", "", to_mms_token(t))) >= 4
            and re.sub(r"[^a-z]", "", to_mms_token(t)) not in _FUNCTION_STOPWORDS
        ]
        if content:
            out.append(max(content, key=len))
    return out


def analyze_phrase_semantics(text: str, repeated_words: set[str] | None = None) -> dict[str, object]:
    """Extract imagery motifs, poetic subtext, metaphor frame, emphasis words, and valence."""
    tokens = _normalize_tokens(text)
    roman_tokens = [to_mms_token(t) for t in tokens]
    probe = set(tokens) | set(roman_tokens)

    imagery: list[str] = []
    for tag, roots in IMAGERY_LEXICON.items():
        if probe & roots or any(any(r in w for r in roots if len(r) >= 4) for w in probe):
            imagery.append(tag)

    subtext_scores: list[tuple[int, str]] = []
    for stag, sroots in SUBTEXT_LEXICON.items():
        hits = len(probe & sroots) + sum(
            1 for w in probe if any(r in w for r in sroots if len(r) >= 5 and w != r)
        )
        if hits > 0:
            subtext_scores.append((hits, stag))
    subtext_scores.sort(key=lambda x: -x[0])
    subtext_tags = [t for _, t in subtext_scores[:3]]

    primary_subtext = subtext_tags[0] if subtext_tags else ("urban_defiance_velocity" if "street_city" in imagery else "intimate_memory_dusk")
    metaphor_frame = _METAPHOR_FRAME_DESC.get(primary_subtext, "cinematic_emotional_atmosphere")

    pos_hits = sum(1 for w in probe if w in VALENCE_POS)
    neg_hits = sum(1 for w in probe if w in VALENCE_NEG)
    arousal_hits = sum(1 for w in probe if w in AROUSAL_HIGH)

    if neg_hits > pos_hits or "passage_of_time_regret" in subtext_tags:
        sentiment = "melancholic" if arousal_hits == 0 else "intense_conflicted"
    elif pos_hits > neg_hits:
        sentiment = "warm_uplifting" if arousal_hits == 0 else "euphoric"
    elif arousal_hits > 0:
        sentiment = "assertive"
    else:
        sentiment = "contemplative"

    arousal = min(1.0, 0.32 + arousal_hits * 0.22 + (neg_hits * 0.08 if "!" in text or "?" in text else 0.0))
    emphasis = extract_emphasis_words(text, repeated_words=repeated_words)
    return {
        "sentiment": sentiment,
        "arousal": round(arousal, 3),
        "imagery_tags": imagery,
        "subtext_tags": subtext_tags,
        "metaphor_frame": metaphor_frame,
        "emphasis_words": emphasis,
    }
