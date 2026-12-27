"""Automated Hybrid Visual Selection, Evaluation, Rejection & Retry Coordinator."""

from __future__ import annotations

import json
from pathlib import Path

from mve_v2.assets import AssetCache
from mve_v2.assets.providers import (
    FalAiVideoProvider,
    GeminiVeoProvider,
    NasaMediaStockProvider,
    PexelsStockProvider,
    PixabayStockProvider,
    ProceduralShaderVideoProvider,
    ProviderFetchRequest,
    VisualProvider,
    WikimediaCommonsStockProvider,
)
from mve_v2.config import (
    AssetRecord,
    CreativeDirection,
    EngineConfig,
    EvaluationScores,
    RenderSceneBinding,
    SceneDirective,
    get_logger,
)
from mve_v2.evaluator.metrics import evaluate_frame_quality
from mve_v2.evaluator.repetition import compute_repetition_penalty
from mve_v2.evaluator.semantic import evaluate_semantic_and_emotion, gemini_api_key
from mve_v2.optimize import BudgetTracker

log = get_logger("mve_v2.evaluator.engine")


class VisualEvaluationCoordinator:
    """Sources moving footage across providers, scores candidates, and rejects low-quality visuals."""

    def __init__(
        self,
        cfg: EngineConfig,
        cache: AssetCache,
        providers: list[VisualProvider] | None = None,
        budget_tracker: BudgetTracker | None = None,
    ):
        self.cfg = cfg
        self.cache = cache
        self.budget = budget_tracker or BudgetTracker(cfg.budget)
        if providers is not None:
            self.providers = providers
        else:
            built: list[VisualProvider] = []
            if cfg.allow_stock_video:
                built.extend([
                    PexelsStockProvider(cache),
                    PixabayStockProvider(cache),
                    WikimediaCommonsStockProvider(cache),
                    NasaMediaStockProvider(cache),
                ])
            if cfg.allow_ai_video:
                built.extend([
                    FalAiVideoProvider(cache),
                    GeminiVeoProvider(cache),
                ])
            if cfg.allow_procedural_video:
                built.append(ProceduralShaderVideoProvider(cache, cfg))
            self.providers = built

    def _evaluate_candidate(
        self,
        asset: AssetRecord,
        scene: SceneDirective,
        chosen_so_far: list[AssetRecord],
        prev_frames: list | None,
    ) -> tuple[EvaluationScores, list]:
        cv_scores, frames, cv_rejects, metrics = evaluate_frame_quality(asset, scene, prev_frames)
        use_vision = self.cfg.allow_gemini_vision and bool(gemini_api_key()) and self.budget.can_call_gemini()
        if use_vision:
            self.budget.record_gemini(0, 0.0)  # counts the attempt; vision cost is not estimated
        sem_score, emo_score, vision_real, sem_rejects = evaluate_semantic_and_emotion(
            asset, scene, frames, use_gemini_vision=use_vision
        )
        rep_pen, rep_rejects = compute_repetition_penalty(asset, chosen_so_far)

        photoreal = cv_scores["photorealism"] if vision_real is None else round(0.5 * cv_scores["photorealism"] + 0.5 * vision_real, 4)
        # Authentic stock photography / 3D render bonus when crisp & natural motion confirmed
        stock_bonus = 0.04 if (asset.source_type in ("stock_video", "blender_3d") and photoreal >= 0.72 and cv_scores["sharpness"] >= 0.55) else 0.0
        raw_composite = (
            0.25 * sem_score
            + 0.18 * emo_score
            + 0.18 * photoreal
            + 0.14 * cv_scores["sharpness"]
            + 0.10 * cv_scores["composition"]
            + 0.10 * cv_scores["motion_quality"]
            + 0.05 * cv_scores["continuity"]
            + stock_bonus
            - 0.30 * rep_pen
        )
        composite = round(max(0.0, min(1.0, raw_composite)), 4)

        all_rejects = cv_rejects + sem_rejects + rep_rejects
        if composite < self.cfg.min_eval_score:
            all_rejects.append(f"below_threshold({composite:.3f}<{self.cfg.min_eval_score:.3f})")

        passed = len(all_rejects) == 0
        aesthetic_quality = round(0.45 * cv_scores["composition"] + 0.35 * photoreal + 0.20 * cv_scores["sharpness"], 4)
        report = EvaluationScores(
            asset_id=asset.asset_id,
            scene_id=scene.scene_id,
            semantic_relevance=sem_score,
            emotional_alignment=emo_score,
            photorealism=photoreal,
            sharpness=cv_scores["sharpness"],
            composition=cv_scores["composition"],
            motion_quality=cv_scores["motion_quality"],
            continuity=cv_scores["continuity"],
            repetition_penalty=rep_pen,
            composite_score=composite,
            passed=passed,
            rejection_reasons=all_rejects,
            frame_metrics=metrics,
            lyric_relevance=sem_score,
            aesthetic_quality=aesthetic_quality,
            graphic_integration=round(0.55 * cv_scores["composition"] + 0.45 * emo_score, 4),
        )
        return report, frames

    def _ordered_providers_for_scene(self, scene: SceneDirective) -> list[VisualProvider]:
        concept_low = f"{scene.visual_concept} {' '.join(scene.search_queries)}".lower()
        allow_nasa = any(k in concept_low for k in ("milky way", "galaxy", "cosmos", "aurora", "nebula", "starfield", "astronomy"))
        stock = [
            p for p in self.providers
            if p.source_type == "stock_video" and (allow_nasa or p.provider_name != "nasa_media")
        ]
        ai = [p for p in self.providers if p.source_type == "ai_video"]
        proc = [p for p in self.providers if p.source_type == "procedural_video"]

        if scene.source_preference == "ai_first":
            return ai + stock + proc
        if scene.source_preference == "procedural":
            return proc + stock
        if self.cfg.budget.prefer_free_stock_first or scene.source_preference in ("hybrid", "stock_first"):
            return stock + ai + proc
        return stock + ai + proc

    def resolve_and_evaluate_all(
        self,
        direction: CreativeDirection,
        target_w: int,
        target_h: int,
        work_dir: Path,
    ) -> tuple[list[RenderSceneBinding], dict[str, AssetRecord], list[EvaluationScores], list[EvaluationScores]]:
        """Source, evaluate, reject & finalize verified moving video assets for every scene."""
        work_dir = Path(work_dir)
        work_dir.mkdir(parents=True, exist_ok=True)
        chosen_assets: list[AssetRecord] = []
        chosen_ids: set[str] = set()
        locked_map: dict[str, AssetRecord] = {}
        accepted_reports: list[EvaluationScores] = []
        all_eval_history: list[EvaluationScores] = []
        bindings: list[RenderSceneBinding] = []
        prev_frames = None

        for idx, scene in enumerate(direction.scenes):
            best_asset: AssetRecord | None = None
            best_report: EvaluationScores | None = None
            best_frames = None

            # 1. Check reusable cached real-footage clips first (never let cached procedural skip live stock)
            reusable: list[AssetRecord] = []
            for q in scene.search_queries:
                reusable.extend(
                    self.cache.find_reusable(
                        q,
                        target_w=target_w,
                        target_h=target_h,
                        ttl_days=self.cfg.budget.cache_ttl_days,
                        exclude_asset_ids=chosen_ids,
                    )
                )
            seen_r: set[str] = set()
            candidates: list[AssetRecord] = []
            allow_cached_proc = scene.source_preference == "procedural"
            allowed_cached = {
                "stock_video": self.cfg.allow_stock_video,
                "ai_video": self.cfg.allow_ai_video,
                "procedural_video": self.cfg.allow_procedural_video,
            }
            for r in reusable:
                if not allowed_cached.get(r.source_type, True):
                    continue
                if not allow_cached_proc and r.source_type == "procedural_video":
                    continue
                if r.asset_id not in seen_r:
                    seen_r.add(r.asset_id)
                    candidates.append(r)

            for cand in candidates[:4]:
                rep, frames = self._evaluate_candidate(cand, scene, chosen_assets, prev_frames)
                all_eval_history.append(rep)
                if rep.passed and (best_report is None or rep.composite_score > best_report.composite_score):
                    best_asset, best_report, best_frames = cand, rep, frames

            # 2. Fetch live hybrid candidates if no high-scoring cache hit passed
            if best_asset is None:
                req = ProviderFetchRequest(
                    scene=scene,
                    target_w=target_w,
                    target_h=target_h,
                    fps=self.cfg.fps,
                    seed=idx + 1,
                    work_dir=work_dir,
                )
                for prov in self._ordered_providers_for_scene(scene):
                    ok, _ = prov.is_available()
                    if not ok:
                        continue
                    if prov.source_type == "ai_video":
                        # Every generation request counts, whether or not its clip is accepted.
                        if not self.budget.can_generate_ai_video():
                            continue
                        self.budget.record_ai_video()
                    fetch_lim = 4 if prov.provider_name == "wikimedia_commons" else 2
                    fetched = prov.fetch_candidates(req, limit=fetch_lim)
                    for cand in fetched:
                        if cand.asset_id in chosen_ids:
                            continue
                        rep, frames = self._evaluate_candidate(cand, scene, chosen_assets, prev_frames)
                        all_eval_history.append(rep)
                        if not rep.passed:
                            log.info("REJECTED [%s] %s (%s): %s", scene.scene_id, cand.asset_id, cand.provider, "; ".join(rep.rejection_reasons))
                        if rep.passed and (best_report is None or rep.composite_score > best_report.composite_score):
                            best_asset, best_report, best_frames = cand, rep, frames
                        # Accept first high-confidence live-action stock/AI match cleanly to avoid wasted calls
                        if best_report and best_report.passed and best_report.composite_score >= 0.68:
                            break
                    if best_asset is not None:
                        break

            # 3. Last-resort verified procedural clip iterating across unused worlds so zero duplicates remain
            if best_asset is None and self.cfg.budget.allow_procedural_fallback:
                alt_worlds = [
                    scene.procedural_world,
                    "ocean_moonlight_swell",
                    "atmospheric_clouds_storm",
                    "warm_film_studio_silhouette",
                    "volumetric_crimson_horizon",
                    "glowing_ember_stage",
                    "nocturnal_rain_street",
                ]
                seen_w: set[str] = set()
                ordered_w = [w for w in alt_worlds if w and not (w in seen_w or seen_w.add(w))]
                for prov in [p for p in self.providers if p.source_type == "procedural_video"]:
                    for world_cand in ordered_w:
                        alt_scene = scene.model_copy(update={"procedural_world": world_cand})
                        req = ProviderFetchRequest(
                            scene=alt_scene,
                            target_w=target_w,
                            target_h=target_h,
                            fps=self.cfg.fps,
                            seed=100 + idx,
                            work_dir=work_dir,
                        )
                        for cand in prov.fetch_candidates(req, limit=1):
                            if cand.asset_id in chosen_ids:
                                continue
                            rep, frames = self._evaluate_candidate(cand, alt_scene, chosen_assets, prev_frames)
                            all_eval_history.append(rep)
                            if rep.passed and (best_report is None or rep.composite_score > best_report.composite_score):
                                best_asset, best_report, best_frames = cand, rep, frames
                                break
                            if best_report is None:
                                best_asset, best_report, best_frames = cand, rep, frames
                        if best_report and best_report.passed:
                            break
                    if best_report and best_report.passed:
                        break

            if best_asset is None or best_report is None:
                raise RuntimeError(f"Scene {scene.scene_id} failed visual sourcing across all configured providers")

            self.cache.bump_usage(best_asset.asset_id)
            chosen_assets.append(best_asset)
            chosen_ids.add(best_asset.asset_id)
            locked_map[best_asset.asset_id] = best_asset
            accepted_reports.append(best_report)
            prev_frames = best_frames

            bindings.append(
                RenderSceneBinding(
                    scene_id=scene.scene_id,
                    start=scene.start,
                    end=scene.end,
                    source_type=best_asset.source_type,
                    provider=best_asset.provider,
                    asset_id=best_asset.asset_id,
                    asset_sha256=best_asset.sha256,
                    frames_dir=best_asset.frames_dir,
                    frame_count=best_asset.frame_count,
                    asset_fps=best_asset.fps,
                    clip_duration=best_asset.duration,
                    camera_motion=scene.camera_motion,
                    transition_in=scene.transition_in,
                    palette_hex=scene.palette_hex,
                    typography_style=scene.typography_style,
                    grade_preset={
                        "contrast": 1.03 if ("noir" in scene.film_look or "storm" in scene.emotional_tone) else 1.01,
                        "saturation": 0.97 if ("melancholic" in scene.emotional_tone or "regret" in scene.subtext) else 1.01,
                        "grain": 0.005,
                    },
                    chapter_title=scene.chapter_title or f"0{idx + 1} — {scene.section_label.upper()}",
                    section_label=scene.section_label,
                    lyric_motion_mode=scene.lyric_motion_mode,
                    film_look=scene.film_look,
                    matte_ratio=scene.matte_ratio,
                )
            )
            log.info(
                "SELECTED [%s] %s (%s) score=%.3f mot=%.4f",
                scene.scene_id,
                best_asset.asset_id,
                best_asset.provider,
                best_report.composite_score,
                best_asset.mean_motion_flow,
            )

        (work_dir / "eval_history.json").write_text(
            json.dumps([r.model_dump() for r in all_eval_history], indent=2), encoding="utf-8"
        )
        return bindings, locked_map, accepted_reports, all_eval_history
