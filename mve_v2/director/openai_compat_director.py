"""OpenAI-compatible Creative Director adapter (supports cloud endpoints or local Ollama/vLLM)."""

from __future__ import annotations

import json
import os

import httpx

from mve_v2.config import (
    BudgetConfig,
    CreativeDirection,
    SceneDirective,
    SongIntelligence,
    redact_secrets,
)
from mve_v2.director.base import (
    CreativeDirectorProvider,
    DirectorError,
    MissingCredentialError,
    snap_scenes_to_beats,
)


class OpenAICompatCreativeDirector(CreativeDirectorProvider):
    """Provider-agnostic Creative Director calling OpenAI Chat Completions JSON mode."""

    name = "openai_compat"

    def __init__(
        self,
        model_name: str = "gpt-4o-mini",
        base_url: str | None = None,
        api_key_env: str = "OPENAI_API_KEY",
    ):
        self.model_name = model_name
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.api_key_env = api_key_env

    def is_available(self) -> tuple[bool, str]:
        key = os.environ.get(self.api_key_env, "").strip()
        if not key and "localhost" not in self.base_url and "127.0.0.1" not in self.base_url:
            return False, f"Missing {self.api_key_env}"
        return True, f"OpenAI-compatible endpoint ready ({self.model_name})"

    def direct(
        self,
        intelligence: SongIntelligence,
        aspect_ratio: str = "16:9",
        budget: BudgetConfig | None = None,
    ) -> CreativeDirection:
        ok, reason = self.is_available()
        if not ok:
            raise MissingCredentialError(reason)

        api_key = os.environ.get(self.api_key_env, "local-dev").strip() or "local-dev"
        sections = [
            {
                "section_index": s.index,
                "label": s.label,
                "start": s.start,
                "end": s.end,
                "energy": s.energy_mean,
                "valence": s.valence_score,
                "arousal": s.arousal_score,
                "imagery": s.dominant_imagery,
                "lyrics": [intelligence.phrases[pi].text for pi in s.phrase_indices if pi < len(intelligence.phrases)],
            }
            for s in intelligence.sections
        ]
        user_msg = (
            "Return JSON with keys concept_summary, visual_identity, hero_keywords (list[str]), "
            "and scenes (one object per section with section_index, visual_concept, narrative_role, "
            "search_queries (3 strings), ai_video_prompt, procedural_world, source_preference, "
            "camera_motion, lighting, palette_hex (3 hex), typography_style, transition_in, expected_motion_level).\n"
            f"Song: {intelligence.song_title} ({intelligence.overall_mood}, {intelligence.tempo_bpm} BPM, aspect {aspect_ratio}).\n"
            f"Sections:\n{json.dumps(sections, ensure_ascii=False)}"
        )

        try:
            r = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": self.model_name,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": "You are an expert music video creative director outputting valid JSON."},
                        {"role": "user", "content": user_msg},
                    ],
                    "temperature": 0.65,
                },
                timeout=45.0,
            )
            r.raise_for_status()
            data = r.json()
            raw_obj = json.loads(data["choices"][0]["message"]["content"])
        except Exception as exc:
            raise DirectorError(f"OpenAI-compatible request failed: {redact_secrets(str(exc))}") from exc

        usage = data.get("usage", {})
        tokens = int(usage.get("total_tokens", 0) or 0)
        sec_map = {s.index: s for s in intelligence.sections}
        scenes: list[SceneDirective] = []
        color_script: list[str] = []

        for item in raw_obj.get("scenes", []):
            sec = sec_map.get(int(item["section_index"]))
            if sec is None:
                continue
            pal = list(item.get("palette_hex") or ["#0B1018", "#E6B47C", "#2A445C"])[:3]
            color_script.append(pal[1])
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
                    visual_concept=str(item["visual_concept"]),
                    narrative_role=str(item["narrative_role"]),
                    search_queries=list(item["search_queries"])[:3],
                    ai_video_prompt=str(item["ai_video_prompt"]),
                    procedural_world=str(item.get("procedural_world", "nocturnal_rain_street")),
                    source_preference=item.get("source_preference", "hybrid"),
                    camera_motion=str(item.get("camera_motion", "slow_push")),
                    lighting=str(item.get("lighting", "moody_practical")),
                    palette_hex=pal,
                    typography_style=item.get("typography_style", "editorial_serif"),
                    transition_in=item.get("transition_in", "hard_cut"),
                    expected_motion_level=float(item.get("expected_motion_level", 0.5)),
                )
            )

        if len(scenes) != len(intelligence.sections):
            raise DirectorError("OpenAI-compat response scene count did not match song sections.")

        return CreativeDirection(
            director_provider=self.name,
            model_name=self.model_name,
            song_title=intelligence.song_title,
            artist=intelligence.artist,
            concept_summary=str(raw_obj["concept_summary"]),
            visual_identity=str(raw_obj["visual_identity"]),
            aspect_ratio=aspect_ratio,  # type: ignore[arg-type]
            color_script=color_script,
            hero_keywords=list(raw_obj.get("hero_keywords") or intelligence.lyric_motifs[:5]),
            scenes=snap_scenes_to_beats(scenes, intelligence),
            estimated_tokens=tokens,
            estimated_cost_usd=round(tokens * 0.000001, 6),
        )
