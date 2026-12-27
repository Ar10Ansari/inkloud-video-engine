"""Holistic Data-Driven Audio, Poetic Subtext & Cinematographic Creative Director.

Computes unified whole-song visual identity, coherent environment thread, film LUT
stock look, poetic narrative acts, paired typography, and filmable live-action stock
queries from SongIntelligence features.
"""

from __future__ import annotations

import hashlib

from mve_v2.config import (
    BudgetConfig,
    CreativeDirection,
    MusicalSection,
    SceneDirective,
    SongIntelligence,
)
from mve_v2.director.base import CreativeDirectorProvider, snap_scenes_to_beats

# Cohesive filmable cinema concepts mapped from emotional motifs & subtext (stock search queries)
_MOTIF_VISUALS: dict[str, dict[str, object]] = {
    "passage_of_time_regret": {
        "concept": "Raindrops streaking across nocturnal city glass and misty golden twilight mist fading with passing hours",
        "chapter": "THE WEIGHT OF HOURS",
        "env_anchor": "nocturnal_solitude_and_time",
        "queries": ["raindrops window night", "rainy night", "golden hour mist"],
        "ai_prompt": "50mm anamorphic close-up of raindrops tracing wet city window bokeh at blue hour with soft amber streetlamp reflections, shallow DOF, subtle dust in air, Kodak 2383 grain",
        "world": "warm_film_studio_silhouette",
        "palette": ["#121614", "#D97A54", "#F2EDE4"],
    },
    "diverging_paths_solitude": {
        "concept": "Solitary movement along dimly lit night streets and rain-swept sidewalks drifting into quiet dusk sea",
        "chapter": "DIVERGING PATHS",
        "env_anchor": "twilight_road_and_sky",
        "queries": ["empty street night", "heavy rain", "sunset sea"],
        "ai_prompt": "Slow tracking anamorphic wide shot gliding along rain-slicked dusk street with sparse silhouettes walking beneath warm sodium streetlamps, muted slate and amber shadows, 24fps film finish",
        "world": "ocean_moonlight_swell",
        "palette": ["#0B1218", "#E6B47C", "#E9E3D8"],
    },
    "intimate_memory_dusk": {
        "concept": "Golden hour light piercing forest mist and soft evening bokeh recalling unspoken closeness",
        "chapter": "DUSK MEMORY",
        "env_anchor": "blue_hour_reflections",
        "queries": ["golden hour mist", "raindrops window night", "candle flame"],
        "ai_prompt": "Macro shallow-focus shot of golden-hour light filtering through rising mist beside wet glass reflecting dim warm amber bokeh, gentle breathing focus shift, 16mm grain",
        "world": "warm_film_studio_silhouette",
        "palette": ["#11151B", "#C88A56", "#F4EFE6"],
    },
    "rain": {
        "concept": "Pedestrians crossing rain-drenched avenues and raindrops gathering against glass in twilight glow",
        "chapter": "QUIET RAINFALL",
        "env_anchor": "nocturnal_rain_surfaces",
        "queries": ["heavy rain", "raindrops window night", "rainy night"],
        "ai_prompt": "35mm anamorphic night scene in gentle steady rainfall, wet slate pavement and distant silhouettes reflecting warm amber glow, slow push-in, subtle film grain",
        "world": "nocturnal_rain_street",
        "palette": ["#0A121B", "#5B8EC9", "#F0B97A"],
    },
    "night": {
        "concept": "Nocturnal quiet along damp empty streets illuminated by solitary streetlamps",
        "chapter": "NOCTILUCENT NIGHT",
        "env_anchor": "nocturnal_horizon_sky",
        "queries": ["city street night", "rainy night", "night traffic"],
        "ai_prompt": "Static wide nocturnal cinema composition along damp cobblestone street beneath warm streetlamps and quiet blue-hour mist, natural shadow roll-off",
        "world": "atmospheric_clouds_storm",
        "palette": ["#090E16", "#E8C391", "#F2ECE1"],
    },
    "street_city": {
        "concept": "Kinetic urban boulevard flowing through nocturnal architectural corridors and headlights",
        "chapter": "MIDNIGHT TRANSIT",
        "env_anchor": "metropolitan_night_roads",
        "queries": ["night traffic", "city street night", "city night skyline"],
        "ai_prompt": "Low-angle tracking shot moving along wet metropolitan highway at midnight, natural car taillights streaking past concrete overpasses, 35mm cinema grain",
        "world": "nocturnal_rain_street",
        "palette": ["#0B0C10", "#E04F33", "#D8A657"],
    },
    "ocean_water": {
        "concept": "Twilight ocean swells catching soft silver and muted rose reflections along open dusk horizon",
        "chapter": "TIDAL DRIFT",
        "env_anchor": "twilight_open_water",
        "queries": ["sunset sea waves", "calm sea dusk", "ocean waves sunset"],
        "ai_prompt": "Steady wide-lens ocean swells beneath soft twilight clouds, wind-skimmed surface catching dim amber horizon light, 24fps film grain",
        "world": "ocean_moonlight_swell",
        "palette": ["#061019", "#6EA8D9", "#F2DEC4"],
    },
    "eyes_gaze": {
        "concept": "Intimate chiaroscuro warmth lit by practical amber candle or dusk reflection",
        "chapter": "UNSPOKEN GAZE",
        "env_anchor": "intimate_chiaroscuro",
        "queries": ["candle flame", "golden hour mist", "raindrops window night"],
        "ai_prompt": "Close-up editorial frame in dim practical tungsten key light, subtle bokeh amber warmth drifting softly in shallow focus, 85mm anamorphic lens",
        "world": "glowing_ember_stage",
        "palette": ["#120B12", "#D97C8B", "#F2E2CE"],
    },
    "solitude_ache": {
        "concept": "Quiet dusk horizon across fading coastline waters and rolling evening mist",
        "chapter": "STILLNESS & ECHO",
        "env_anchor": "mist_charcoal_stillness",
        "queries": ["calm sea dusk", "golden hour mist", "rainy night"],
        "ai_prompt": "Wide painterly cinema frame of quiet twilight harbor and mist rolling softly across distant shoreline in natural dusky color, crisp detail",
        "world": "warm_film_studio_silhouette",
        "palette": ["#141D1A", "#D95F3B", "#EFEBE2"],
    },
    "time_memory": {
        "concept": "Fleeting hours traced across rain-washed night streets, coastal dusk light, and quiet city windows",
        "chapter": "FLEETING HOURS",
        "env_anchor": "twilight_time_passage",
        "queries": ["city street night", "rainy night", "calm sea dusk"],
        "ai_prompt": "Warm tungsten shutter light drifting across timeless room shadow and dusk sky haze outside glass, optical halation, quiet slow push-in",
        "world": "ocean_moonlight_swell",
        "palette": ["#161311", "#E9B375", "#F4EFE6"],
    },
    "fire_passion": {
        "concept": "Crimson-lit storm haze illuminating drifting embers and dramatic night silhouettes",
        "chapter": "EMBER & PULSE",
        "env_anchor": "crimson_kinetic_dark",
        "queries": ["lightning storm", "fire embers dark", "night traffic"],
        "ai_prompt": "Atmospheric swirling embers and dark crimson cloud billows backlit by deep wine-red horizon glow, slow-motion 50mm macro cinema",
        "world": "volumetric_crimson_horizon",
        "palette": ["#170407", "#D93829", "#FF9A5C"],
    },
    "bloom_spring": {
        "concept": "Golden dusk light piercing soft mist over calm foliage and drifting wind",
        "chapter": "WARM AFTERGLOW",
        "env_anchor": "golden_mist_horizon",
        "queries": ["sunset timelapse", "mist forest", "ocean waves sunset"],
        "ai_prompt": "Backlit golden hour mist drifting through quiet forest canopy catching warm rose-amber rim light, dreamy anamorphic bokeh",
        "world": "atmospheric_clouds_storm",
        "palette": ["#1A1016", "#E88D7A", "#F6D9B8"],
    },
    "music_stage": {
        "concept": "Moody backlit performance shadow with warm overhead spotlights piercing quiet haze",
        "chapter": "RESONANCE",
        "env_anchor": "chiaroscuro_stage",
        "queries": ["guitar playing dark", "concert stage lights", "candle flame"],
        "ai_prompt": "Tight shallow-DOF shot across acoustic strings and warm amber rim light cutting through quiet studio haze, 35mm film grain",
        "world": "glowing_ember_stage",
        "palette": ["#151B18", "#E0462E", "#F5DEC3"],
    },
    "conflict_power": {
        "concept": "High-contrast nocturnal metropolis beneath charged thunderclouds and lightning flashes",
        "chapter": "DOMINION",
        "env_anchor": "electric_storm_metropolis",
        "queries": ["lightning storm", "night traffic", "city night skyline"],
        "ai_prompt": "High-contrast tracking shot above dark urban skyscrapers under charged thunderclouds and sharp amber highway trails",
        "world": "volumetric_crimson_horizon",
        "palette": ["#090A0D", "#E84028", "#F4F1EA"],
    },
    "urban_defiance_velocity": {
        "concept": "Obsidian nocturnal architecture, glowing highway arteries, and global skyline ambition",
        "chapter": "NOCTURNAL VELOCITY",
        "env_anchor": "metropolitan_night_skyline",
        "queries": ["city night skyline", "city street night", "night traffic"],
        "ai_prompt": "Low-angle tracking shot gliding along wet obsidian downtown avenue framed by warm sodium towers and red taillight trails",
        "world": "nocturnal_rain_street",
        "palette": ["#090B0E", "#E84028", "#F4F1EA"],
    },
}

_FONT_PAIRINGS: dict[str, dict[str, str]] = {
    "editorial_serif": {
        "display": "Instrument Serif",
        "emphasis": "Instrument Serif Italic",
        "body": "Instrument Sans",
        "mono": "IBM Plex Mono",
    },
    "bold_impact": {
        "display": "Big Shoulders",
        "emphasis": "Poppins",
        "body": "Outfit",
        "mono": "JetBrains Mono",
    },
    "kinetic_minimal": {
        "display": "Bricolage Grotesque",
        "emphasis": "Instrument Serif Italic",
        "body": "Work Sans",
        "mono": "DM Mono",
    },
    "handwritten_warm": {
        "display": "Lora Italic",
        "emphasis": "Nothing You Could Do",
        "body": "IBM Plex Serif",
        "mono": "IBM Plex Mono",
    },
}


class AudioSemanticDirector(CreativeDirectorProvider):
    """Autonomous holistic Creative Director translating musical/poetic subtext into coherent film direction."""

    name = "semantic_local"

    def is_available(self) -> tuple[bool, str]:
        return True, "Holistic Audio+Subtext Creative Director ready"

    @staticmethod
    def _establish_art_direction(si: SongIntelligence, aspect_ratio: str) -> dict[str, object]:
        primary_genre = si.genre_candidates[0] if si.genre_candidates else "contemporary_cinematic"
        spoken_dur = sum(max(0.25, p.end - p.start) for p in si.phrases) or si.duration
        wps = len(si.words) / max(1.0, spoken_dur)
        subtext_counts: dict[str, int] = {}
        for p in si.phrases:
            for st in p.subtext_tags:
                subtext_counts[st] = subtext_counts.get(st, 0) + 1
        dominant_subtext = max(subtext_counts.items(), key=lambda kv: kv[1])[0] if subtext_counts else "intimate_memory_dusk"

        if primary_genre == "hip_hop_rap":
            typo_style = "bold_impact"
            film_look = "obsidian_sodium_noir"
            visual_theme = "urban_nocturnal_realism"
            env_thread = "metropolitan_night_transit_and_storm_architecture"
            matte_ratio = 0.0
        elif "melancholic" in si.overall_mood or "regret" in dominant_subtext or "solitude" in dominant_subtext:
            typo_style = "editorial_serif"
            film_look = "kodak_2383_cool_dusk"
            visual_theme = "poetic_melancholic_realism"
            env_thread = "quiet_rain_twilight_time_and_receding_horizons"
            matte_ratio = 0.0
        elif "ballad" in primary_genre or "lofi" in primary_genre:
            typo_style = "handwritten_warm" if "intimate" in si.overall_mood else "editorial_serif"
            film_look = "amber_tungsten_grain"
            visual_theme = "intimate_analog_memory"
            env_thread = "warm_practical_glow_mist_and_open_horizon"
            matte_ratio = 0.0
        else:
            typo_style = "kinetic_minimal"
            film_look = "indigo_moonlight_cinema"
            visual_theme = "contemporary_atmospheric_cinema"
            env_thread = "dusk_skies_architectural_motion_and_light"
            matte_ratio = 0.0

        # Select kinetic reading speed mode safely under 20 cps guideline
        if wps > 2.3:
            motion_mode = "line_karaoke"
        elif primary_genre == "hip_hop_rap" and si.tempo_bpm >= 110:
            motion_mode = "word_punch"
        elif "ballad" in primary_genre or typo_style in ("editorial_serif", "handwritten_warm"):
            motion_mode = "ballad_drift"
        else:
            motion_mode = "kinetic_build"

        return {
            "primary_genre": primary_genre,
            "dominant_subtext": dominant_subtext,
            "typo_style": typo_style,
            "pairing": _FONT_PAIRINGS[typo_style],
            "film_look": film_look,
            "visual_theme": visual_theme,
            "env_thread": env_thread,
            "motion_mode": motion_mode,
            "matte_ratio": matte_ratio,
        }

    @staticmethod
    def _pick_motif_for_section(
        sec: MusicalSection,
        si: SongIntelligence,
        used_motifs: list[str],
        art: dict[str, object],
    ) -> str:
        candidates: list[str] = []
        if sec.emotional_subtext in _MOTIF_VISUALS:
            candidates.append(sec.emotional_subtext)
        candidates.extend(sec.dominant_imagery)
        for p_idx in sec.phrase_indices:
            if p_idx < len(si.phrases):
                candidates.extend(si.phrases[p_idx].subtext_tags)
        candidates.extend(si.lyric_motifs)

        for m in candidates:
            if m in _MOTIF_VISUALS and m not in used_motifs:
                return m

        genre = str(art["primary_genre"])
        if genre == "hip_hop_rap":
            progression = ["music_stage", "urban_defiance_velocity", "street_city", "conflict_power", "fire_passion", "night"]
            acoustic = next((m for m in progression if m not in used_motifs), ("conflict_power" if sec.arousal_score >= 0.52 else "street_city"))
        elif "regret" in str(art["dominant_subtext"]) or "melancholic" in si.overall_mood:
            progression = ["passage_of_time_regret", "diverging_paths_solitude", "intimate_memory_dusk", "night", "solitude_ache"]
            acoustic = next((m for m in progression if m not in used_motifs), "night")
        elif sec.spectral_brightness > 0.55 and sec.valence_score > 0.55:
            acoustic = "bloom_spring"
        elif sec.energy_mean < 0.36:
            acoustic = "solitude_ache" if si.musical_mode == "minor" else "ocean_water"
        elif sec.percussiveness > 0.44:
            acoustic = "fire_passion"
        else:
            acoustic = "night" if "night" not in used_motifs else "rain"

        if acoustic not in used_motifs:
            return acoustic
        for m in list(candidates) + ["night", "diverging_paths_solitude", "rain", "ocean_water", acoustic]:
            if m in _MOTIF_VISUALS and m not in used_motifs[-1:]:
                return m
        return acoustic

    @staticmethod
    def _build_scene_queries(motif: str, sec: MusicalSection, aspect_ratio: str) -> list[str]:
        return list(_MOTIF_VISUALS[motif]["queries"])[:3]

    @staticmethod
    def _subdivide_long_sections(sections: list[MusicalSection], si: SongIntelligence) -> list[MusicalSection]:
        """Subdivide sustained >7.2s sections along phrase gaps & beats for responsive visual pacing."""
        expanded: list[MusicalSection] = []
        for sec in sections:
            dur = sec.end - sec.start
            if dur <= 7.2:
                expanded.append(sec)
                continue
            cuts_needed = max(2, min(6, int(round(dur / 5.4))))
            step = dur / cuts_needed
            cut_points: list[float] = [sec.start]
            for k in range(1, cuts_needed):
                raw_t = sec.start + k * step
                # Prefer snapping split cleanly just before a nearby lyric phrase onset
                near_ph = [
                    max(sec.start + 2.4, ph.start - 0.14)
                    for ph in si.phrases
                    if abs(ph.start - raw_t) <= 1.5 and (sec.start + 2.4) < ph.start < (sec.end - 2.4)
                ]
                beat_ts = [b.t for b in si.beats]
                if near_ph:
                    t_cut = min(near_ph, key=lambda t: abs(t - raw_t))
                elif beat_ts:
                    t_cut = min(beat_ts, key=lambda b: abs(b - raw_t))
                else:
                    t_cut = raw_t
                if t_cut - cut_points[-1] >= 3.2 and sec.end - t_cut >= 3.0:
                    cut_points.append(round(t_cut, 3))
            cut_points.append(sec.end)

            for sub_i in range(len(cut_points) - 1):
                s_a, s_b = cut_points[sub_i], cut_points[sub_i + 1]
                sub_pi = [
                    pi for pi in sec.phrase_indices
                    if pi < len(si.phrases) and s_a <= 0.5 * (si.phrases[pi].start + si.phrases[pi].end) < s_b
                ]
                sub_tags: list[str] = []
                for pi in sub_pi:
                    for tag in si.phrases[pi].subtext_tags:
                        if tag not in sub_tags:
                            sub_tags.append(tag)
                sub_sec = sec.model_copy(
                    update={
                        "index": len(expanded),
                        "start": s_a,
                        "end": s_b,
                        "phrase_indices": sub_pi,
                        "metaphorical_concept": sub_tags[0] if sub_tags else sec.metaphorical_concept,
                        "narrative_phase": f"{sec.narrative_phase}_{sub_i + 1}" if sec.narrative_phase else f"act_{sub_i + 1}",
                    }
                )
                expanded.append(sub_sec)
        return expanded

    def direct(
        self,
        intelligence: SongIntelligence,
        aspect_ratio: str = "16:9",
        budget: BudgetConfig | None = None,
    ) -> CreativeDirection:
        art = self._establish_art_direction(intelligence, aspect_ratio)
        narrative_sections = self._subdivide_long_sections(intelligence.sections, intelligence)
        scenes: list[SceneDirective] = []
        used_motifs: list[str] = []
        prev_primary_q = ""
        used_worlds: list[str] = []
        color_script: list[str] = []
        all_worlds = [
            "ocean_moonlight_swell",
            "warm_film_studio_silhouette",
            "glowing_ember_stage",
            "volumetric_crimson_horizon",
            "atmospheric_clouds_storm",
            "nocturnal_rain_street",
        ]

        for idx, sec in enumerate(narrative_sections):
            motif = self._pick_motif_for_section(sec, intelligence, used_motifs, art)
            used_motifs.append(motif)
            spec = _MOTIF_VISUALS[motif]
            chosen_world = str(spec["world"])
            if chosen_world in used_worlds:
                fresh = [w for w in all_worlds if w not in used_worlds]
                chosen_world = fresh[0] if fresh else all_worlds[(idx + 1) % len(all_worlds)]
            used_worlds.append(chosen_world)
            pal = list(spec["palette"])
            color_script.append(pal[1])

            if sec.arousal_score >= 0.68:
                cam = "dynamic_tracking_push"
                trans = "whip_pan" if idx > 0 and sec.percussiveness > 0.42 else "chromatic_shift"
            elif sec.energy_mean <= 0.36:
                cam = "handheld_breath" if idx == 0 else "static_contemplative"
                trans = "hard_cut" if intelligence.instrumentation_profile["percussive_drive"] < 0.30 else "mist_dissolve"
            else:
                cam = "anamorphic_drift" if "ballad" in str(art["primary_genre"]) else "slow_push"
                trans = "light_leak" if idx == 1 else ("optical_bloom" if sec.spectral_brightness > 0.42 else "mist_dissolve")

            if idx == 0:
                trans = "hard_cut"

            sec_phrases = [intelligence.phrases[pi].text for pi in sec.phrase_indices if pi < len(intelligence.phrases)]
            lyric_focus = " / ".join(sec_phrases[:3]) if sec_phrases else f"[{sec.label.upper()} INSTRUMENTAL]"
            chapter = f"0{idx + 1} — {spec['chapter']}"

            subtext_note = sec.metaphorical_concept or str(art["dominant_subtext"])
            ai_prompt = (
                f"{spec['ai_prompt']}; subtext: {subtext_note.replace('_', ' ')}; "
                f"look {art['film_look'].replace('_', ' ')}; palette {pal[0]}/{pal[1]}; "
                f"aspect {aspect_ratio}; camera {cam.replace('_', ' ')}; continuous natural film motion, zero text."
            )

            queries = self._build_scene_queries(motif, sec, aspect_ratio)
            seed_rot = int(hashlib.sha1(f"{intelligence.audio_sha256}:{idx}".encode()).hexdigest()[:4], 16) % max(1, len(queries))
            if seed_rot and idx > 0:
                queries = queries[seed_rot:] + queries[:seed_rot]
            if prev_primary_q and queries and queries[0] == prev_primary_q and len(queries) > 1:
                queries = queries[1:] + queries[:1]
            if queries:
                prev_primary_q = queries[0]

            scenes.append(
                SceneDirective(
                    scene_id=f"scene_{idx:02d}",
                    section_index=sec.index,
                    section_label=sec.label,
                    start=sec.start,
                    end=sec.end,
                    lyric_focus=lyric_focus,
                    emotional_tone=f"{sec.label}: {sec.emotional_subtext or intelligence.overall_mood}",
                    visual_concept=str(spec["concept"]),
                    narrative_role=f"Act {idx + 1} ({sec.narrative_phase or sec.label}) — {subtext_note.replace('_', ' ')}",
                    search_queries=queries,
                    ai_video_prompt=ai_prompt,
                    procedural_world=chosen_world,
                    source_preference="hybrid",
                    camera_motion=cam,
                    lighting="chiaroscuro_tungsten" if sec.energy_mean < 0.45 else "atmospheric_rim_backlit",
                    palette_hex=pal,
                    typography_style=art["typo_style"],  # type: ignore[arg-type]
                    transition_in=trans,  # type: ignore[arg-type]
                    expected_motion_level=round(min(1.0, max(0.18, sec.arousal_score * 0.85 + 0.12)), 3),
                    chapter_title=chapter,
                    subtext=subtext_note,
                    film_look=str(art["film_look"]),
                    lyric_motion_mode=art["motion_mode"],  # type: ignore[arg-type]
                    env_anchor=str(spec.get("env_anchor", art["env_thread"])),
                    matte_ratio=float(art["matte_ratio"]),
                )
            )

        snapped = snap_scenes_to_beats(scenes, intelligence)
        # Collect rich semantic emphasis keywords across all phrases for downstream graphics + audit
        hero_words: list[str] = []
        for ph in intelligence.phrases:
            for ew in ph.emphasis_words:
                clean = ew.strip().lower()
                if clean and clean not in hero_words:
                    hero_words.append(clean)
        for m in intelligence.lyric_motifs:
            if m not in hero_words and len(hero_words) < 12:
                hero_words.append(m)

        return CreativeDirection(
            director_provider=self.name,
            model_name="holistic-cinema-v2",
            song_title=intelligence.song_title,
            artist=intelligence.artist,
            concept_summary=(
                f"Cohesive {str(art['visual_theme']).replace('_', ' ')} film in {intelligence.musical_key} "
                f"{intelligence.musical_mode} ({intelligence.tempo_bpm:.0f} BPM) tracing '{intelligence.emotional_arc.replace('_', ' ')}'."
            ),
            visual_identity=(
                f"{str(art['film_look']).replace('_', ' ')} unifying '{str(art['env_thread']).replace('_', ' ')}' "
                f"with '{art['typo_style']}' paired motion typography."
            ),
            aspect_ratio=aspect_ratio,  # type: ignore[arg-type]
            color_script=color_script,
            hero_keywords=hero_words[:14] or ["atmosphere", "light", "motion"],
            scenes=snapped,
            estimated_tokens=0,
            estimated_cost_usd=0.0,
            visual_theme=str(art["visual_theme"]),
            film_look=str(art["film_look"]),
            environment_thread=str(art["env_thread"]),
            typography_pairing=dict(art["pairing"]),
        )
