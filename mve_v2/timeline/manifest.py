"""Versioned Scene Manifest V2 builder, SHA-256 asset freezer & deterministic stage exporter."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

from mve_v2.assets import AssetCache
from mve_v2.config import (
    AssetRecord,
    CreativeDirection,
    EngineConfig,
    EvaluationScores,
    RenderSceneBinding,
    SceneManifestV2,
    SongIntelligence,
    get_logger,
)

log = get_logger("mve_v2.timeline.manifest")


def _link_or_copy(src: Path, dst: Path) -> None:
    if dst.exists():
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


class ManifestBuilder:
    """Constructs frozen SceneManifestV2 and materializes self-contained Playwright stage assets."""

    def __init__(self, cfg: EngineConfig, cache: AssetCache):
        self.cfg = cfg
        self.cache = cache

    def build_and_freeze(
        self,
        song_intel: SongIntelligence,
        direction: CreativeDirection,
        bindings: list[RenderSceneBinding],
        locked_assets: dict[str, AssetRecord],
        eval_reports: list[EvaluationScores],
        stage_dir: Path,
    ) -> SceneManifestV2:
        stage_dir = Path(stage_dir)
        stage_dir.mkdir(parents=True, exist_ok=True)

        # Verify every locked moving-video asset integrity before freezing
        frozen_checksums = self.cache.verify_all_checksums(locked_assets.keys())

        target_w, target_h = (1080, 1920) if self.cfg.aspect_ratio == "9:16" else (1920, 1080)
        cfg_digest = hashlib.sha256(self.cfg.model_dump_json().encode("utf-8")).hexdigest()[:16]

        # Materialize deterministic frame packs locally into stage/assets/<asset_id>/ using fast NTFS hardlinks
        assets_dir = stage_dir / "assets"
        assets_dir.mkdir(parents=True, exist_ok=True)
        for aid, rec in locked_assets.items():
            src_frames = sorted(Path(rec.frames_dir).glob("f_*.jpg"))
            if not src_frames:
                raise FileNotFoundError(f"Asset '{aid}' missing frame pack at {rec.frames_dir}")
            dst_sub = assets_dir / aid
            dst_sub.mkdir(parents=True, exist_ok=True)
            for fp in src_frames:
                _link_or_copy(fp, dst_sub / fp.name)

        manifest = SceneManifestV2(
            song_hash=song_intel.audio_sha256,
            config_hash=cfg_digest,
            width=target_w,
            height=target_h,
            fps=self.cfg.fps,
            duration=song_intel.duration,
            audio_path=song_intel.audio_path,
            song_intelligence=song_intel,
            creative_direction=direction,
            scene_bindings=bindings,
            locked_assets=locked_assets,
            frozen_checksums=frozen_checksums,
            eval_reports=eval_reports,
        )

        # Persist versioned manifest, immutable checksum lockfile & attribution CREDITS
        (stage_dir / "scene_manifest.v2.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        (stage_dir / "asset_lock.json").write_text(
            json.dumps({"song_hash": song_intel.audio_sha256, "checksums": frozen_checksums}, indent=2),
            encoding="utf-8",
        )

        # Lightweight stage runtime JSON for Playwright browser (fast fetch, zero redundant raw curves)
        stage_payload = {
            "schema_version": manifest.schema_version,
            "song_title": song_intel.song_title,
            "artist": song_intel.artist,
            "width": target_w,
            "height": target_h,
            "fps": self.cfg.fps,
            "duration": song_intel.duration,
            "tempo_bpm": song_intel.tempo_bpm,
            "overall_mood": song_intel.overall_mood,
            "visual_theme": direction.visual_theme,
            "film_look": direction.film_look,
            "typography_pairing": direction.typography_pairing,
            "concept_summary": direction.concept_summary,
            "hero_keywords": direction.hero_keywords,
            "beats": [b.model_dump() for b in song_intel.beats],
            "energy_fps": song_intel.envelope_fps,
            "energy_curve": song_intel.energy_curve,
            "phrases": [p.model_dump() for p in song_intel.phrases],
            "words": [w.model_dump() for w in song_intel.words],
            "scenes": [b.model_dump() for b in bindings],
        }
        (stage_dir / "timeline.json").write_text(json.dumps(stage_payload, ensure_ascii=False, indent=2), encoding="utf-8")

        credit_lines = [
            f"TITLE: {song_intel.song_title} — {song_intel.artist} (V2 Adaptive Cinema Engine)",
            f"AUDIO: {song_intel.audio_path} (sha256:{song_intel.audio_sha256[:12]})",
            f"DIRECTOR: {direction.director_provider} ({direction.model_name})",
            "",
            "VISUAL ASSETS & LICENSES:",
        ]
        for rec in locked_assets.values():
            credit_lines.append(
                f"- {rec.asset_id} | {rec.source_type} | {rec.license_name} | {rec.attribution} | sha256:{rec.sha256[:12]}"
            )
        credit_lines.append("")
        credit_lines.append("NOTICE: User must hold rights to the input musical audio track before redistribution.")
        (stage_dir / "CREDITS").write_text("\n".join(credit_lines) + "\n", encoding="utf-8")
        log.info("Materialized frozen SceneManifestV2 + %d locked moving assets -> %s", len(locked_assets), stage_dir)
        return manifest
