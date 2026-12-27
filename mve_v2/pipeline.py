"""End-to-End Autonomous Music Video Engine V2 Pipeline."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from mve_v2.assets import AssetCache
from mve_v2.audio import AudioAnalyzer
from mve_v2.config import EngineConfig, SceneManifestV2, get_logger
from mve_v2.director import DirectingOrchestrator
from mve_v2.evaluator import VisualEvaluationCoordinator
from mve_v2.optimize import BudgetTracker, StageProfiler
from mve_v2.renderer import RenderBridge
from mve_v2.timeline import ManifestBuilder

log = get_logger("mve_v2.pipeline")


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "music-video"


def run_music_video_v2(
    audio_path: Path,
    lyrics_text: str,
    song_title: str,
    artist: str = "Unknown",
    out_dir: Path | None = None,
    cfg: EngineConfig | None = None,
    start_sec: float = 0.0,
    duration_sec: float | None = None,
    render_full: bool = True,
) -> dict[str, object]:
    """Fully automatic Music Video V2 production: Analyze -> Direct -> Source -> Evaluate -> Freeze -> Render."""
    cfg = cfg or EngineConfig()
    slug = _slugify(f"{song_title}-{cfg.aspect_ratio.replace(':', 'x')}")
    # Absolute, because the Node render scripts run with cwd=lemo_root.
    stage_dir = (Path(out_dir) if out_dir else (cfg.workspace_root / f"{slug}-v2")).resolve()
    stage_dir.mkdir(parents=True, exist_ok=True)
    work_dir = stage_dir / "_v2_work"
    work_dir.mkdir(parents=True, exist_ok=True)

    target_w, target_h = (1080, 1920) if cfg.aspect_ratio == "9:16" else (1920, 1080)
    profiler = StageProfiler()
    budget = BudgetTracker(cfg.budget)
    cache = AssetCache(cfg.cache_root)

    # Phase 2: Audio & Multilingual Intelligence
    with profiler.span("phase2_audio_intelligence"):
        analyzer = AudioAnalyzer(cfg)
        song_intel = analyzer.analyze(
            audio_path=audio_path,
            lyrics_text=lyrics_text,
            song_title=song_title,
            artist=artist,
            work_dir=work_dir,
            start_sec=start_sec,
            duration_sec=duration_sec,
        )

    # Phase 3: AI Creative Director
    with profiler.span("phase3_creative_direction"):
        director = DirectingOrchestrator(cfg)
        direction = director.direct(song_intel, out_dir=work_dir)
        if direction.estimated_tokens > 0 or direction.director_provider in ("gemini", "openai_compat"):
            budget.record_gemini(direction.estimated_tokens, direction.estimated_cost_usd)

    # Phase 4 & 5: Hybrid Moving-Video Sourcing + Visual Quality Evaluation & Rejection
    with profiler.span("phase4_5_hybrid_source_and_eval"):
        coordinator = VisualEvaluationCoordinator(cfg, cache, budget_tracker=budget)
        bindings, locked_assets, accepted_evals, eval_history = coordinator.resolve_and_evaluate_all(
            direction=direction,
            target_w=target_w,
            target_h=target_h,
            work_dir=work_dir,
        )
        for rec in locked_assets.values():
            if rec.usage_count > 1:
                budget.record_cache_hit()
        profiler.inc("eval_candidates_total", len(eval_history))
        profiler.inc("eval_candidates_rejected", sum(1 for r in eval_history if not r.passed))
        profiler.inc("scenes_locked", len(bindings))

    # Phase 6a: Versioned Manifest V2 & Checksum Freeze
    with profiler.span("phase6_manifest_and_staging"):
        manifest = ManifestBuilder(cfg, cache).build_and_freeze(
            song_intel=song_intel,
            direction=direction,
            bindings=bindings,
            locked_assets=locked_assets,
            eval_reports=accepted_evals,
            stage_dir=stage_dir,
        )
        bridge = RenderBridge(cfg)
        bridge.stage_templates_and_fonts(stage_dir)
        contact_sheet = bridge.render_stills_and_contact_sheet(stage_dir, manifest)
        bridge.verify_readability(stage_dir, manifest)

    render_verif: dict[str, object] = {}
    if render_full:
        with profiler.span("phase6_deterministic_render_and_mux"):
            render_verif = bridge.render_full_film(stage_dir, manifest, slug=slug)

    perf_report = profiler.report(
        extra={
            "song_title": song_title,
            "aspect_ratio": cfg.aspect_ratio,
            "fps": cfg.fps,
            "duration_sec": song_intel.duration,
            "director_provider": direction.director_provider,
            "budget": budget.summary(),
            "stage_dir": str(stage_dir),
            "contact_sheet": str(contact_sheet),
        },
        out_path=stage_dir / "performance_and_cost_report.json",
    )

    return {
        "stage_dir": str(stage_dir),
        "manifest_path": str(stage_dir / "scene_manifest.v2.json"),
        "contact_sheet": str(contact_sheet),
        "render_verification": render_verif,
        "performance_report": perf_report,
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Intelligent Music Video Engine V2")
    p.add_argument("--audio", required=True, type=Path)
    p.add_argument("--lyrics", required=True, type=Path)
    p.add_argument("--title", required=True)
    p.add_argument("--artist", default="Unknown")
    p.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"])
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--director", default="auto")
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--duration", type=float, default=None)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--stills-only", action="store_true")
    args = p.parse_args()

    cfg = EngineConfig(
        aspect_ratio=args.aspect,
        fps=args.fps,
        workers=args.workers,
        director_provider=args.director,
    )
    lyrics_txt = args.lyrics.read_text(encoding="utf-8")
    summary = run_music_video_v2(
        audio_path=args.audio,
        lyrics_text=lyrics_txt,
        song_title=args.title,
        artist=args.artist,
        out_dir=args.out,
        cfg=cfg,
        start_sec=args.start,
        duration_sec=args.duration,
        render_full=not args.stills_only,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
