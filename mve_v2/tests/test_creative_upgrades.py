"""Tests for V2 Premium Creative Intelligence, Subtext Matching, Derivatives & Motion Graphics Stage."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from mve_v2.assets import AssetCache, file_sha256
from mve_v2.assets.normalize import compute_dhash
from mve_v2.assets.providers import ProviderFetchRequest, WikimediaCommonsStockProvider
from mve_v2.audio.multilingual import analyze_phrase_semantics, to_mms_token
from mve_v2.config import (
    AssetRecord,
    BeatEvent,
    CreativeDirection,
    EngineConfig,
    EvaluationScores,
    MusicalSection,
    PhraseTiming,
    RenderSceneBinding,
    SceneDirective,
    SongIntelligence,
    WordTiming,
)
from mve_v2.director import AudioSemanticDirector
from mve_v2.evaluator.semantic import evaluate_semantic_and_emotion
from mve_v2.renderer import RenderBridge
from mve_v2.tests.markers import needs_renderer
from mve_v2.timeline import ManifestBuilder


def _make_sample_song(
    title: str,
    bpm: float,
    mode: str,
    genre: str,
    mood: str,
    phrases_spec: list[tuple[str, float, float]],
    words_per_sec: float = 1.4,
) -> SongIntelligence:
    phrases: list[PhraseTiming] = []
    words: list[WordTiming] = []
    sections: list[MusicalSection] = []
    t_cur = 1.8  # preserve >1.35s cold open
    word_counter = 0

    for idx, (text, e, perc) in enumerate(phrases_spec):
        sem = analyze_phrase_semantics(text, repeated_words={"raasta", "safar"})
        t_start = round(t_cur, 2)
        dur = max(1.4, len(text.split()) / words_per_sec)
        t_end = round(t_start + dur, 2)
        phrases.append(
            PhraseTiming(
                index=idx,
                text=text,
                start=t_start,
                end=t_end,
                sentiment=str(sem["sentiment"]),
                arousal=float(sem["arousal"]),
                imagery_tags=list(sem["imagery_tags"]),
                subtext_tags=list(sem["subtext_tags"]),
                metaphor_frame=str(sem["metaphor_frame"]),
                emphasis_words=list(sem["emphasis_words"]),
            )
        )
        ws = text.split()
        step = (t_end - t_start) / max(1, len(ws))
        for wi, tok in enumerate(ws):
            words.append(
                WordTiming(
                    id=f"w{word_counter}",
                    phrase=idx,
                    phrase_word=wi,
                    text=tok,
                    roman=to_mms_token(tok),
                    start=round(t_start + wi * step, 3),
                    end=round(t_start + (wi + 1) * step, 3),
                )
            )
            word_counter += 1
        sections.append(
            MusicalSection(
                index=idx,
                label="chorus" if idx == len(phrases_spec) - 1 else "verse",
                start=0.0 if idx == 0 else t_start,
                end=t_end + 1.2,
                energy_mean=e,
                energy_peak=min(1.0, e + 0.15),
                valence_score=0.25 if mode == "minor" else 0.7,
                arousal_score=e,
                percussiveness=perc,
                spectral_brightness=0.35 if mode == "minor" else 0.65,
                tempo_local=bpm,
                dominant_imagery=list(sem["imagery_tags"]),
                phrase_indices=[idx],
                emotional_subtext=str((sem["subtext_tags"] or ["introspective_longing"])[0]),
                metaphorical_concept=str(sem["metaphor_frame"]),
                narrative_phase="establishing_atmosphere" if idx == 0 else "emotional_reckoning",
            )
        )
        t_cur = t_end + 1.2

    beats = [BeatEvent(t=round(i * (60.0 / bpm), 3), strength=1.2) for i in range(int(t_cur / (60.0 / bpm)))]
    return SongIntelligence(
        song_title=title,
        artist="Test Artist",
        audio_path="dummy.wav",
        audio_sha256="cafebabe" * 8,
        duration=round(t_cur, 2),
        tempo_bpm=bpm,
        musical_key="E",
        musical_mode=mode,  # type: ignore[arg-type]
        genre_candidates=[genre],
        overall_mood=mood,
        emotional_arc="escalating_crescendo",
        language_profile={"english": 0.3, "roman_indic": 0.7, "devanagari": 0.0},
        instrumentation_profile={"percussive_drive": 0.35, "sub_bass_weight": 0.5, "harmonic_warmth": 0.7, "air_brightness": 0.4},
        lyric_motifs=["time_memory", "solitude_ache"],
        beats=beats,
        onset_peaks=[2.0, 6.0],
        energy_curve=[0.45] * 120,
        rms_curve=[0.45] * 120,
        spectral_centroid_curve=[0.4] * 120,
        percussive_ratio_curve=[0.3] * 120,
        sections=sections,
        phrases=phrases,
        words=words,
    )


def test_subtext_metaphor_and_emphasis_words() -> None:
    sem = analyze_phrase_semantics("waqt beet chala, door raasta, raasta", repeated_words={"raasta"})
    assert "passage_of_time_regret" in sem["subtext_tags"]
    assert "diverging_paths_longing" in sem["subtext_tags"]
    assert sem["metaphor_frame"] in (
        "irreversible_time_and_quiet_remorse",
        "unspoken_distance_and_diverging_paths",
    )
    emp = set(sem["emphasis_words"])
    assert "waqt" in emp or "raasta" in emp
    assert "te" not in emp and "da" not in emp

    dev = analyze_phrase_semantics("आँखों में बारिश और तन्हाई")
    assert "rain" in dev["imagery_tags"] or "night" in dev["imagery_tags"] or len(dev["emphasis_words"]) >= 1


def test_holistic_direction_distinct_across_genres() -> None:
    director = AudioSemanticDirector()
    ballad = _make_sample_song(
        title="Ballad Cut",
        bpm=96.0,
        mode="minor",
        genre="indie_acoustic_ballad",
        mood="melancholic_cinematic_longing",
        phrases_spec=[
            ("purani yaadein thami rahin", 0.32, 0.20),
            ("deewar ghadi chalti rahi", 0.45, 0.28),
            ("lamba safar, door kinara", 0.52, 0.32),
        ],
        words_per_sec=1.3,
    )
    hiphop = _make_sample_song(
        title="City Cypher",
        bpm=148.0,
        mode="minor",
        genre="hip_hop_rap",
        mood="defiant_gritty_nocturnal",
        phrases_spec=[
            ("neon lights along the highway under a bright city skyline", 0.65, 0.55),
            ("we take the crown tonight and we fight to win the battle", 0.88, 0.74),
        ],
        words_per_sec=3.1,
    )

    dir_b = director.direct(ballad, aspect_ratio="16:9")
    dir_h = director.direct(hiphop, aspect_ratio="9:16")

    assert dir_b.film_look != dir_h.film_look
    assert dir_b.typography_pairing["display"] != dir_h.typography_pairing["display"]
    assert dir_b.scenes[0].lyric_motion_mode == "ballad_drift"
    assert dir_h.scenes[0].lyric_motion_mode == "line_karaoke"  # auto-protects rapid >2.3 wps legibility
    assert dir_b.scenes[0].chapter_title and "PROCEDURAL" not in dir_b.scenes[0].chapter_title
    assert dir_b.scenes[0].matte_ratio == 0.0 and dir_h.scenes[0].matte_ratio == 0.0


def test_evaluator_subtext_mismatch_veto_and_wikimedia_derivatives(tmp_path: Path) -> None:
    import numpy as np

    cache = AssetCache(tmp_path / "cache")
    mp4 = tmp_path / "dummy.mp4"
    mp4.write_bytes(b"placeholder-for-unit-test")

    wrong_asset = AssetRecord(
        asset_id="beach_boats_01",
        sha256=file_sha256(mp4),
        provider="wikimedia_commons",
        source_type="stock_video",
        source_id="beach",
        query_or_prompt="Ocean surface waves beaches tourists fishing boats | sunset beach",
        local_path=str(mp4),
        frames_dir=str(tmp_path),
        license_name="CC0",
        attribution="'File:Fishing boats on beach swimmers.ogv' (CC0)",
        width=1280,
        height=720,
        fps=24.0,
        duration=5.0,
        frame_count=120,
    )
    scene = SceneDirective(
        scene_id="scene_01",
        section_index=1,
        section_label="chorus",
        start=0.0,
        end=8.0,
        lyric_focus="deewar ghadi chalti rahi",
        emotional_tone="melancholic",
        visual_concept="Irreversible passage of time reflected in twilight mist and hourglass shadow",
        narrative_role="reckoning",
        search_queries=["hourglass", "milky way timelapse", "sunset timelapse"],
        ai_video_prompt="hourglass dusk shadow",
        procedural_world="warm_film_studio_silhouette",
        palette_hex=["#121614", "#D97A54", "#F2EDE4"],
        subtext="irreversible_time_and_quiet_remorse",
    )
    dark_frame = np.full((72, 128, 3), 24, dtype=np.uint8)
    _, _, _, rejects = evaluate_semantic_and_emotion(
        wrong_asset, scene, [dark_frame, dark_frame, dark_frame], use_gemini_vision=False
    )
    assert any("subtext_subject_mismatch" in r for r in rejects)

    # Verify Wikimedia filter skips trailers/gunfire while honoring derivative query parameters
    prov = WikimediaCommonsStockProvider(cache)
    fake_json = {
        "query": {
            "pages": {
                "1": {"pageid": 1, "title": "File:Official Trailer Rain Prime Video.webm", "videoinfo": [{"width": 1920, "height": 1080, "size": 5000000, "duration": 10, "extmetadata": {"LicenseShortName": {"value": "CC BY 4.0"}}}]},
                "2": {"pageid": 2, "title": "File:Raindrops Night Traffic Gunfire Arrest.webm", "videoinfo": [{"width": 1920, "height": 1080, "size": 5000000, "duration": 10, "extmetadata": {"LicenseShortName": {"value": "CC0"}}}]},
            }
        }
    }
    req = ProviderFetchRequest(scene=scene, target_w=1920, target_h=1080, fps=24, seed=1, work_dir=tmp_path)
    with patch("mve_v2.assets.providers.stock.httpx.get") as mock_get:
        mock_get.return_value.json.return_value = fake_json
        mock_get.return_value.raise_for_status = lambda: None
        res = prov.fetch_candidates(req, limit=2)
        assert res == []
        called_params = mock_get.call_args.kwargs["params"]
        assert "derivatives" in called_params["viprop"]


@needs_renderer
def test_upgraded_stage_fonts_cold_open_and_readcheck(tmp_path: Path) -> None:
    cfg = EngineConfig(cache_root=tmp_path / "cache", aspect_ratio="16:9", fps=24)
    cache = AssetCache(cfg.cache_root)

    frames_dir = tmp_path / "frames_mov"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for i in range(12):
        im = Image.new("RGB", (640, 360), (14, 22, 34))
        d = ImageDraw.Draw(im)
        d.ellipse([70 + i * 22, 100, 190 + i * 22, 220], fill=(195, 110, 75))
        im.save(frames_dir / f"f_{i + 1:04d}.jpg", quality=92)
    mp4 = tmp_path / "mov.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-framerate", "24", "-i", str(frames_dir / "f_%04d.jpg"), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(mp4)],
        check=True,
    )
    rec = cache.register(
        AssetRecord(
            asset_id="mov01",
            sha256=file_sha256(mp4),
            provider="test_provider",
            source_type="stock_video",
            source_id="mov01",
            query_or_prompt="hourglass dusk",
            local_path=str(mp4),
            frames_dir=str(frames_dir),
            license_name="CC0",
            width=640,
            height=360,
            fps=24.0,
            duration=0.5,
            frame_count=12,
            mean_motion_flow=0.04,
            perceptual_hash=compute_dhash(Image.open(frames_dir / "f_0006.jpg")),
        )
    )

    song = _make_sample_song(
        title="Cold Open Cinema",
        bpm=96.0,
        mode="minor",
        genre="indie_acoustic_ballad",
        mood="melancholic_cinematic_longing",
        phrases_spec=[("purani yaadein thami rahin", 0.38, 0.25)],
    )
    direction = AudioSemanticDirector().direct(song, aspect_ratio="16:9")
    sc = direction.scenes[0]
    binding = RenderSceneBinding(
        scene_id=sc.scene_id,
        start=sc.start,
        end=sc.end,
        source_type="stock_video",
        provider="test_provider",
        asset_id="mov01",
        asset_sha256=rec.sha256,
        frames_dir=str(frames_dir),
        frame_count=12,
        asset_fps=24.0,
        clip_duration=0.5,
        camera_motion=sc.camera_motion,
        transition_in="hard_cut",
        palette_hex=sc.palette_hex,
        typography_style=sc.typography_style,
        chapter_title=sc.chapter_title,
        section_label=sc.section_label,
        lyric_motion_mode=sc.lyric_motion_mode,
        film_look=sc.film_look,
        matte_ratio=sc.matte_ratio,
    )

    stage_dir = tmp_path / "stage_v3"
    manifest = ManifestBuilder(cfg, cache).build_and_freeze(
        song_intel=song,
        direction=direction,
        bindings=[binding],
        locked_assets={"mov01": rec},
        eval_reports=[
            EvaluationScores(
                asset_id="mov01",
                scene_id=sc.scene_id,
                semantic_relevance=0.88,
                emotional_alignment=0.86,
                photorealism=0.90,
                sharpness=0.85,
                composition=0.84,
                motion_quality=0.85,
                continuity=0.88,
                repetition_penalty=0.0,
                composite_score=0.87,
                passed=True,
                lyric_relevance=0.88,
                aesthetic_quality=0.86,
                graphic_integration=0.85,
            )
        ],
        stage_dir=stage_dir,
    )
    bridge = RenderBridge(cfg)
    bridge.stage_templates_and_fonts(stage_dir)
    for name in ("InstrumentSerif-Regular.ttf", "InstrumentSerif-Italic.ttf"):
        if (cfg.fonts_dir / name).exists():  # fonts are optional and not shipped
            assert (stage_dir / "fonts" / name).exists()

    sheet = bridge.render_stills_and_contact_sheet(stage_dir, manifest)
    assert sheet.exists() and (stage_dir / "stills" / "t_0.81.jpg").exists()
    bridge.verify_readability(stage_dir, manifest)

    tl_json = json.loads((stage_dir / "timeline.json").read_text(encoding="utf-8"))
    assert tl_json["film_look"] == "kodak_2383_cool_dusk"
    assert tl_json["typography_pairing"]["display"] == "Instrument Serif"


def test_v4_clarity_occlusion_hud_removal_and_pacing(tmp_path: Path) -> None:
    import numpy as np
    from mve_v2.evaluator.metrics import evaluate_frame_quality

    # 1. Overcast / dusk raindrops luma (0.39) is accepted; harsh daylight (0.68) rejected
    mp4 = tmp_path / "rain.mp4"
    mp4.write_bytes(b"placeholder")
    rain_asset = AssetRecord(
        asset_id="rain_01",
        sha256=file_sha256(mp4),
        provider="wikimedia_commons",
        source_type="stock_video",
        source_id="rain_01",
        query_or_prompt="Raindrops against city window at dusk night | raindrops window night",
        local_path=str(mp4),
        frames_dir=str(tmp_path / "f_rain"),
        license_name="CC0",
        width=1280,
        height=720,
        fps=24.0,
        duration=6.0,
        frame_count=144,
    )
    scene_regret = SceneDirective(
        scene_id="scene_00",
        section_index=0,
        section_label="chorus",
        start=0.0,
        end=5.5,
        lyric_focus="purani yaadein thami rahin",
        emotional_tone="melancholic",
        visual_concept="Raindrops streaking across nocturnal city window glass at dusk",
        narrative_role="Act 1",
        search_queries=["raindrops window night"],
        ai_video_prompt="raindrops window dusk",
        procedural_world="warm_film_studio_silhouette",
        palette_hex=["#121614", "#D97A54", "#F2EDE4"],
        subtext="irreversible_time_and_quiet_remorse",
    )
    overcast_dusk = np.full((72, 128, 3), 100, dtype=np.uint8)  # ~0.392 luma
    harsh_midday = np.full((72, 128, 3), 178, dtype=np.uint8)   # ~0.698 luma
    _, _, _, r_ok = evaluate_semantic_and_emotion(rain_asset, scene_regret, [overcast_dusk, overcast_dusk], use_gemini_vision=False)
    _, _, _, r_bright = evaluate_semantic_and_emotion(rain_asset, scene_regret, [harsh_midday, harsh_midday], use_gemini_vision=False)
    assert not any("daylight_clip_on_dark_scene" in r for r in r_ok)
    assert any("daylight_clip_on_dark_scene" in r for r in r_bright)

    # 2. Occluded frame mid-clip (like black barrier crossing timelapse) is rejected
    occ_dir = tmp_path / "f_occ"
    occ_dir.mkdir(parents=True, exist_ok=True)
    for i in range(12):
        val = (2, 2, 2) if i >= 8 else (85, 105, 130)
        im = Image.new("RGB", (320, 180), val)
        d = ImageDraw.Draw(im)
        if i < 8:
            d.rectangle([20 + i * 10, 40, 110 + i * 10, 130], fill=(170, 190, 210))
        im.save(occ_dir / f"f_{i + 1:04d}.jpg", quality=92)
    occ_rec = rain_asset.model_copy(update={"asset_id": "occ_01", "frames_dir": str(occ_dir), "frame_count": 12})
    _, _, cv_rejs, _ = evaluate_frame_quality(occ_rec, scene_regret)
    assert any("occluded_or_black_frame" in r for r in cv_rejs)

    # 3. Long 18s single chorus is subdivided into >=3 cohesive non-repeating sub-scenes
    long_song = _make_sample_song(
        title="Long Chorus",
        bpm=96.0,
        mode="minor",
        genre="indie_acoustic_ballad",
        mood="melancholic_cinematic_longing",
        phrases_spec=[
            ("purani yaadein thami rahin", 0.35, 0.24),
            ("deewar ghadi chalti rahi", 0.42, 0.28),
            ("lamba safar, door kinara", 0.50, 0.34),
        ],
    )
    single_long_sec = long_song.sections[0].model_copy(
        update={"start": 0.0, "end": 18.0, "phrase_indices": list(range(len(long_song.phrases)))}
    )
    long_song = long_song.model_copy(update={"duration": 18.0, "sections": [single_long_sec]})
    dir_long = AudioSemanticDirector().direct(long_song, aspect_ratio="16:9")
    assert len(dir_long.scenes) >= 3
    assert all((sc.end - sc.start) <= 8.5 for sc in dir_long.scenes)

    # 4. Stage script has zero debug HUD / timestamp rendering code
    stage_js = (Path(__file__).resolve().parents[1] / "renderer" / "templates" / "v2_stage.js").read_text(encoding="utf-8")
    assert "drawEditorialHud" not in stage_js

