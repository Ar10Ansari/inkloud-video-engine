"""Gemini AI Creative Director powered by google-genai structured JSON outputs."""

from __future__ import annotations

import json
import os
from typing import Literal

from pydantic import BaseModel, Field

from mve_v2.config import (
    BudgetConfig,
    CreativeDirection,
    SceneDirective,
    SongIntelligence,
    get_logger,
    redact_secrets,
)
from mve_v2.director.base import (
    CreativeDirectorProvider,
    DirectorError,
    MissingCredentialError,
    snap_scenes_to_beats,
)

log = get_logger("mve_v2.director.gemini")


class _GeminiSceneSpec(BaseModel):
    section_index: int
    chapter_title: str = ""
    subtext: str = ""
    visual_concept: str
    narrative_role: str
    search_queries: list[str] = Field(min_length=2, max_length=4)
    ai_video_prompt: str
    procedural_world: Literal[
        "nocturnal_rain_street",
        "atmospheric_clouds_storm",
        "ocean_moonlight_swell",
        "warm_film_studio_silhouette",
        "volumetric_crimson_horizon",
        "glowing_ember_stage",
    ]
    source_preference: Literal["hybrid", "stock_first", "ai_first", "procedural"]
    camera_motion: str
    lighting: str
    palette_hex: list[str] = Field(min_length=3, max_length=3)
    typography_style: Literal["editorial_serif", "bold_impact", "kinetic_minimal", "handwritten_warm"]
    lyric_motion_mode: Literal["ballad_drift", "kinetic_build", "line_karaoke", "word_punch"] = "ballad_drift"
    transition_in: Literal["hard_cut", "mist_dissolve", "whip_pan", "light_leak", "chromatic_shift", "optical_bloom"]
    expected_motion_level: float = Field(ge=0.05, le=1.0)


class _GeminiDirectionSchema(BaseModel):
    concept_summary: str
    visual_identity: str
    film_look: str = "kodak_2383_cool_dusk"
    environment_thread: str = ""
    hero_keywords: list[str] = Field(min_length=3, max_length=10)
    scenes: list[_GeminiSceneSpec]


class GeminiCreativeDirector(CreativeDirectorProvider):
    """Primary AI Creative Director using Gemini (`gemini-2.5-flash` / `gemini-2.5-pro`)."""

    name = "gemini"

    def __init__(self, model_name: str = "gemini-2.5-flash"):
        self.model_name = model_name

    @staticmethod
    def _resolve_api_key() -> str:
        return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()

    def is_available(self) -> tuple[bool, str]:
        if not self._resolve_api_key():
            return False, "Missing GEMINI_API_KEY / GOOGLE_API_KEY in environment"
        try:
            from google import genai  # noqa: F401
        except ImportError:
            return False, "google-genai package is not installed in active interpreter"
        return True, f"Gemini SDK ready ({self.model_name})"

    def _build_song_dossier(self, si: SongIntelligence, aspect_ratio: str) -> str:
        sections_summary = []
        for s in si.sections:
            lines = [si.phrases[pi].text for pi in s.phrase_indices if pi < len(si.phrases)]
            sections_summary.append({
                "section_index": s.index,
                "label": s.label,
                "start": s.start,
                "end": s.end,
                "energy_mean": s.energy_mean,
                "valence": s.valence_score,
                "arousal": s.arousal_score,
                "percussiveness": s.percussiveness,
                "spectral_brightness": s.spectral_brightness,
                "detected_imagery": s.dominant_imagery,
                "lyrics": lines,
            })
        dossier = {
            "song_title": si.song_title,
            "artist": si.artist,
            "aspect_ratio": aspect_ratio,
            "duration_sec": si.duration,
            "tempo_bpm": si.tempo_bpm,
            "key_and_mode": f"{si.musical_key} {si.musical_mode}",
            "genres": si.genre_candidates,
            "overall_mood": si.overall_mood,
            "emotional_arc": si.emotional_arc,
            "languages": si.language_profile,
            "instrumentation": si.instrumentation_profile,
            "global_motifs": si.lyric_motifs,
            "sections": sections_summary,
        }
        return (
            "You are a world-class music video creative director and cinematographer. "
            "Given this acoustic, structural, and multilingual lyric analysis dossier, craft a unified, emotionally cohesive visual film plan. "
            "Rules:\n"
            "1. Before emitting scenes, commit to ONE unified film_look, environment_thread, and cohesive color progression.\n"
            "2. Interpret metaphors, cultural idioms (Hindi/Urdu/Punjabi/English), and emotional subtext rather than literal clichés (e.g. regret/fleeting time -> hourglass/rain-on-glass/misty receding roads, not cheerful daytime beaches).\n"
            "3. Emit concrete, filmable live-action stock queries cleanly without filler words.\n"
            "4. Never include on-screen text inside ai_video_prompt; describe camera movement, lighting, lens, motion, texture.\n"
            "5. Ensure adjacent scenes connect visually in environment and light.\n"
            f"\nDOSSIER JSON:\n{json.dumps(dossier, ensure_ascii=False, indent=2)}"
        )

    def direct(
        self,
        intelligence: SongIntelligence,
        aspect_ratio: str = "16:9",
        budget: BudgetConfig | None = None,
    ) -> CreativeDirection:
        ok, reason = self.is_available()
        if not ok:
            raise MissingCredentialError(reason)

        from google import genai
        from google.genai import types

        api_key = self._resolve_api_key()
        client = genai.Client(api_key=api_key)
        prompt = self._build_song_dossier(intelligence, aspect_ratio)

        try:
            resp = client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=_GeminiDirectionSchema,
                    temperature=0.65,
                ),
            )
            payload = _GeminiDirectionSchema.model_validate_json(resp.text)
        except Exception as exc:
            raise DirectorError(f"Gemini generation failed: {redact_secrets(str(exc))}") from exc

        usage = getattr(resp, "usage_metadata", None)
        in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
        out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
        total_tok = in_tok + out_tok
        # Approximate flash pricing ($0.15/M input, $0.60/M output)
        est_cost = round((in_tok * 0.15 + out_tok * 0.60) / 1_000_000.0, 6)

        sec_map = {s.index: s for s in intelligence.sections}
        scenes: list[SceneDirective] = []
        color_script: list[str] = []

        for gsc in payload.scenes:
            sec = sec_map.get(gsc.section_index)
            if sec is None:
                continue
            color_script.append(gsc.palette_hex[1])
            sec_phrases = [intelligence.phrases[pi].text for pi in sec.phrase_indices if pi < len(intelligence.phrases)]
            scenes.append(
                SceneDirective(
                    scene_id=f"scene_{sec.index:02d}",
                    section_index=sec.index,
                    section_label=sec.label,
                    start=sec.start,
                    end=sec.end,
                    lyric_focus=" / ".join(sec_phrases[:3]) or f"[{sec.label.upper()}]",
                    emotional_tone=f"{sec.label}: {intelligence.overall_mood}",
                    visual_concept=gsc.visual_concept,
                    narrative_role=gsc.narrative_role,
                    search_queries=gsc.search_queries,
                    ai_video_prompt=gsc.ai_video_prompt,
                    procedural_world=gsc.procedural_world,
                    source_preference=gsc.source_preference,
                    camera_motion=gsc.camera_motion,
                    lighting=gsc.lighting,
                    palette_hex=gsc.palette_hex,
                    typography_style=gsc.typography_style,
                    transition_in=gsc.transition_in,
                    expected_motion_level=gsc.expected_motion_level,
                    chapter_title=gsc.chapter_title or f"0{sec.index + 1} — {sec.label.upper()}",
                    subtext=gsc.subtext or sec.emotional_subtext,
                    film_look=payload.film_look,
                    lyric_motion_mode=gsc.lyric_motion_mode,
                    env_anchor=payload.environment_thread,
                    matte_ratio=2.05 if aspect_ratio == "16:9" and "ballad" in " ".join(intelligence.genre_candidates) else 0.0,
                )
            )

        if len(scenes) != len(intelligence.sections):
            raise DirectorError(
                f"Gemini returned {len(scenes)} valid scenes for {len(intelligence.sections)} song sections."
            )

        return CreativeDirection(
            director_provider=self.name,
            model_name=self.model_name,
            song_title=intelligence.song_title,
            artist=intelligence.artist,
            concept_summary=payload.concept_summary,
            visual_identity=payload.visual_identity,
            aspect_ratio=aspect_ratio,  # type: ignore[arg-type]
            color_script=color_script,
            hero_keywords=payload.hero_keywords,
            scenes=snap_scenes_to_beats(scenes, intelligence),
            estimated_tokens=total_tok,
            estimated_cost_usd=est_cost,
            film_look=payload.film_look,
            environment_thread=payload.environment_thread,
        )
