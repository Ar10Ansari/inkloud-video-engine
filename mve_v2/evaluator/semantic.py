"""Multimodal semantic & emotional congruence evaluation (Gemini Vision + objective signal alignment)."""

from __future__ import annotations

import json
import os
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image
from pydantic import BaseModel, Field

from mve_v2.config import AssetRecord, SceneDirective, get_logger, redact_secrets

log = get_logger("mve_v2.evaluator.semantic")

_SYNONYM_GROUPS = (
    {"ocean", "sea", "waves", "samandar", "water", "coastal", "tide", "ripples"},
    {"rain", "raindrops", "drizzle", "storm", "wet", "puddle", "baarish", "clouds", "fog", "mist"},
    {"night", "dark", "dusk", "twilight", "nocturnal", "shaam", "midnight", "evening"},
    {"city", "street", "alley", "urban", "skyline", "rooftop", "road", "boulevard", "traffic", "highway"},
    {"lonely", "solitary", "alone", "silhouette", "person", "walking", "figure"},
    {"fire", "embers", "crimson", "red", "flame", "smoke", "sparks", "candle"},
    {"flower", "petals", "rose", "bloom", "spring", "sunset", "pastel", "golden"},
    {"guitar", "music", "stage", "concert", "studio", "spotlight", "strings"},
    {"time", "clock", "hourglass", "pendulum", "samay", "ghadi", "waqt", "hours", "ticking", "sand"},
    {"path", "paths", "road", "roads", "raasta", "safar", "journey", "rail"},
    {"stars", "milky", "galaxy", "sky", "cosmos", "aurora", "noctilucent"},
    {"forest", "trees", "mountain", "valley", "mist", "fog"},
)

_OFF_THEME_INTROSPECTIVE = {
    "fishing", "boats", "swimmers", "beach", "handgun", "police", "parade",
    "football", "wedding", "laboratory", "museum", "iss", "shuttle",
    "spacecraft", "astronaut", "aboard", "nasa", "orbital",
}


class _GeminiVisionGrade(BaseModel):
    semantic_relevance: float = Field(ge=0.0, le=1.0)
    lyric_relevance: float = Field(ge=0.0, le=1.0)
    emotional_alignment: float = Field(ge=0.0, le=1.0)
    photorealism: float = Field(ge=0.0, le=1.0)
    aesthetic_quality: float = Field(ge=0.0, le=1.0)
    has_watermarks_or_text: bool
    has_plastic_ai_or_distortion: bool = False
    brief_reason: str


def _hex_to_rgb(hx: str) -> tuple[float, float, float]:
    h = hx.lstrip("#")
    if len(h) != 6:
        return (0.2, 0.2, 0.25)
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def _expand_tokens(text: str) -> set[str]:
    import re
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    base = {t for t in cleaned.split() if len(t) >= 3}
    expanded = set(base)
    for grp in _SYNONYM_GROUPS:
        if base & grp:
            expanded |= grp
    return expanded


def _local_semantic_and_emotion_eval(
    asset: AssetRecord,
    scene: SceneDirective,
    frames: list[np.ndarray],
) -> tuple[float, float, list[str]]:
    """Measure literal semantic token overlap + true RGB color-luminance-motion emotion congruence."""
    # 1. Grounded semantic query/concept alignment
    scene_text = " ".join(scene.search_queries + [scene.visual_concept, scene.lyric_focus, scene.procedural_world, scene.subtext])
    asset_text = " ".join([asset.query_or_prompt, asset.source_id, asset.attribution])
    s_tok = _expand_tokens(scene_text)
    a_tok = _expand_tokens(asset_text)
    overlap = len(s_tok & a_tok) / max(1, min(len(s_tok), len(a_tok), 6))
    semantic_score = float(np.clip(0.20 + 0.80 * overlap, 0.0, 1.0))

    # 2. Emotional alignment from measured frame brightness, warmth, contrast vs target palette/tone
    mid = frames[len(frames) // 2].astype(np.float32) / 255.0
    mean_rgb = np.mean(mid, axis=(0, 1))
    luma = float(0.299 * mean_rgb[0] + 0.587 * mean_rgb[1] + 0.114 * mean_rgb[2])

    pal_rgbs = [_hex_to_rgb(h) for h in scene.palette_hex[:2]]
    target_luma = float(np.mean([0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] for c in pal_rgbs]))

    # Compare dark/nocturnal/crimson tone expectations vs measured RGB warmth & top-sky daylight
    warmth = float(mean_rgb[0] - mean_rgb[2])
    top_slice = mid[: max(1, mid.shape[0] // 3), :, :]
    sky_luma = float(np.mean(0.299 * top_slice[:, :, 0] + 0.587 * top_slice[:, :, 1] + 0.114 * top_slice[:, :, 2]))
    concept_low = (scene.visual_concept + " " + " ".join(scene.search_queries)).lower()
    wants_dark = (
        any(k in concept_low for k in ("dark", "night", "dusk", "twilight", "mist", "charcoal", "shadow", "midnight", "nocturnal", "rain"))
        or target_luma < 0.35
    )
    # Overcast rain, dusk blue hour, and hazy sunset light often land around luma 0.36-0.50;
    # score moody atmospheric light gently instead of harshly penalizing dusk/rain clips.
    dark_match = 1.0 - max(0.0, luma - 0.50) * 1.5 if wants_dark else 1.0 - max(0.0, 0.18 - luma) * 1.8

    wants_warm = any(k in concept_low for k in ("amber", "ember", "crimson", "fire", "gold", "rose", "warm"))
    wants_cool = any(k in concept_low for k in ("ocean", "blue", "rain", "moon", "mist"))
    temp_match = 0.85
    if wants_warm and warmth < -0.10:
        temp_match = max(0.35, 0.85 + warmth)
    elif wants_cool and warmth > 0.16:
        temp_match = max(0.40, 0.90 - warmth)

    emotion_score = float(np.clip(0.55 * dark_match + 0.45 * temp_match, 0.0, 1.0))
    rejects: list[str] = []
    # Only reject unmistakably glaring midday footage when a dark/dusk mood is requested,
    # allowing realistic rainy, overcast dusk, and wet-window bokeh scenes through.
    if wants_dark and (luma > 0.56 or sky_luma > 0.66):
        rejects.append(f"daylight_clip_on_dark_scene(luma={luma:.3f},sky={sky_luma:.3f})")
    if any(k in scene.subtext for k in ("regret", "solitude", "memory", "intimate", "time")) and (a_tok & _OFF_THEME_INTROSPECTIVE):
        rejects.append(f"subtext_subject_mismatch({','.join(sorted(a_tok & _OFF_THEME_INTROSPECTIVE))})")
    min_sem = 0.44 if asset.provider in ("wikimedia_commons", "nasa_media") else 0.36
    if semantic_score < min_sem:
        rejects.append(f"low_semantic_relevance({semantic_score:.3f})")
    if emotion_score < 0.38:
        rejects.append(f"emotional_palette_mismatch({emotion_score:.3f})")
    return round(semantic_score, 4), round(emotion_score, 4), rejects


def gemini_api_key() -> str:
    return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()


def evaluate_semantic_and_emotion(
    asset: AssetRecord,
    scene: SceneDirective,
    frames: list[np.ndarray],
    use_gemini_vision: bool = True,
) -> tuple[float, float, float | None, list[str]]:
    """Evaluate frame visuals against lyrics & emotional direction cleanly (Gemini Vision + local checks)."""
    api_key = gemini_api_key()
    local_sem, local_emo, local_rej = _local_semantic_and_emotion_eval(asset, scene, frames)

    if use_gemini_vision and api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            parts: list[object] = [
                f"Evaluate whether these 3 video frames fit this music video scene cleanly.\n"
                f"Lyrics: {scene.lyric_focus}\n"
                f"Subtext & Metaphor: {scene.subtext} — {scene.narrative_role}\n"
                f"Concept: {scene.visual_concept}\n"
                f"Emotional Tone: {scene.emotional_tone}\n"
                f"Score semantic_relevance, lyric_relevance, emotional_alignment, photorealism, and aesthetic_quality accurately (0.0-1.0). "
                f"Set has_watermarks_or_text=true if ANY logo, watermark, or on-screen text appears. "
                f"Set has_plastic_ai_or_distortion=true if anatomy looks warped, synthetic textures look plastic, or focus is unnatural."
            ]
            picks = [frames[0], frames[len(frames) // 2], frames[-1]]
            for fr in picks:
                buf = BytesIO()
                Image.fromarray(fr).save(buf, format="JPEG", quality=85)
                parts.append(types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"))

            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=parts,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=_GeminiVisionGrade,
                    temperature=0.1,
                ),
            )
            vg = _GeminiVisionGrade.model_validate_json(resp.text)
            rejects = list(local_rej)
            if vg.has_watermarks_or_text:
                rejects.append(f"gemini_vision_watermark_or_text({vg.brief_reason})")
            if vg.has_plastic_ai_or_distortion:
                rejects.append(f"gemini_vision_plastic_ai({vg.brief_reason})")
            if vg.semantic_relevance < 0.45 or vg.lyric_relevance < 0.45:
                rejects.append(f"gemini_vision_low_relevance({vg.lyric_relevance:.2f})")
            sem = round(0.45 * vg.semantic_relevance + 0.30 * vg.lyric_relevance + 0.25 * local_sem, 4)
            emo = round(0.65 * vg.emotional_alignment + 0.35 * local_emo, 4)
            real = round(0.60 * vg.photorealism + 0.40 * vg.aesthetic_quality, 4)
            return sem, emo, real, rejects
        except Exception as exc:
            log.warning("Gemini Vision eval skipped cleanly (%s); using objective signal score", redact_secrets(str(exc)))

    return local_sem, local_emo, None, local_rej
