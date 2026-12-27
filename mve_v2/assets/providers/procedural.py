"""Procedural Moving-Video Generator using WebGL2 / GLSL ES 3.00 via lemo-opuscar."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from mve_v2.assets.cache import AssetCache, file_sha256
from mve_v2.assets.normalize import (
    compute_dhash,
    compute_motion_profile,
    extract_frame_pack,
    normalize_video_clip,
    sample_video_frames_rgb,
)
from mve_v2.assets.providers.base import ProviderFetchRequest, VisualProvider
from mve_v2.config import AssetRecord, EngineConfig, get_logger

log = get_logger("mve_v2.assets.providers.procedural")


class ProceduralShaderVideoProvider(VisualProvider):
    """Generates genuine moving volumetric/atmospheric MP4 footage via Playwright WebGL2."""

    provider_name = "procedural_glsl"
    source_type = "procedural_video"

    def __init__(self, cache: AssetCache, cfg: EngineConfig | None = None):
        self.cache = cache
        self.cfg = cfg or EngineConfig()
        self.shader_dir = Path(__file__).resolve().parents[2] / "renderer" / "shaders"

    def is_available(self) -> tuple[bool, str]:
        video_mjs = self.cfg.lemo_root / "core" / "render" / "video.mjs"
        clip_html = self.shader_dir / "shader_clip.html"
        if not video_mjs.exists() or not clip_html.exists():
            return False, "Missing video.mjs or shader_clip.html"
        return True, "Procedural WebGL2 moving video generator ready"

    def fetch_candidates(self, req: ProviderFetchRequest, limit: int = 1) -> list[AssetRecord]:
        ok, why = self.is_available()
        if not ok:
            log.warning("ProceduralShaderVideoProvider unavailable: %s", why)
            return []

        world = req.scene.procedural_world or "nocturnal_rain_street"
        mode = "1.0" if ("storm" in req.scene.emotional_tone or "crimson" in req.scene.visual_concept.lower()) else "0.0"
        bass = f"{min(1.0, max(0.15, req.scene.expected_motion_level)):.2f}"
        rw, rh = (720, 1280) if req.target_h > req.target_w else (1280, 720)
        dur = 4.0

        glsl_path = self.shader_dir / f"{world}.glsl"
        glsl_ver = hashlib.sha1(glsl_path.read_bytes()).hexdigest()[:8] if glsl_path.exists() else "v0"
        cache_key = hashlib.sha1(f"{world}:{glsl_ver}:{mode}:{bass}:{rw}x{rh}:{req.fps}:{dur}".encode()).hexdigest()[:12]
        asset_id = f"proc_{world}_{cache_key}"
        existing = self.cache.get(asset_id)
        if existing and Path(existing.local_path).exists() and Path(existing.frames_dir).exists():
            return [existing]

        stage_dir = req.work_dir / "proc_stage" / asset_id
        stage_dir.mkdir(parents=True, exist_ok=True)
        # video.mjs expects index.html inside demo folder
        shutil.copy2(self.shader_dir / "shader_clip.html", stage_dir / "index.html")
        shutil.copy2(self.shader_dir / "shader_worlds.js", stage_dir / "shader_worlds.js")

        raw_mp4 = stage_dir / "raw_proc.mp4"
        norm_mp4 = self.cache.media_dir / f"{asset_id}.mp4"
        query_q = f"world={world}&mode={mode}&bass={bass}&dur={dur}"

        subprocess.run(
            [
                "node",
                str(self.cfg.lemo_root / "core" / "render" / "video.mjs"),
                str(stage_dir),
                "--size", f"{rw}x{rh}",
                "--fps", str(req.fps),
                "--workers", "2",
                "--q", query_q,
                "--out", str(raw_mp4),
            ],
            cwd=str(self.cfg.lemo_root),
            check=True,
        )

        vp = normalize_video_clip(raw_mp4, norm_mp4, req.target_w, req.target_h, target_fps=req.fps, max_duration=dur)
        frames = sample_video_frames_rgb(norm_mp4, sample_count=10)
        mot = compute_motion_profile(frames)
        if mot["mean_diff"] < 0.0015:
            log.warning("Procedural shader '%s' yielded low inter-frame motion (%.5f)", world, mot["mean_diff"])
            return []

        frames_dir = self.cache.frames_root / asset_id
        fcount = extract_frame_pack(norm_mp4, frames_dir, pack_w=rw, pack_h=rh, pack_fps=req.fps)
        dhash = compute_dhash(Image.open(sorted(frames_dir.glob("f_*.jpg"))[fcount // 2]))

        rec = self.cache.register(
            AssetRecord(
                asset_id=asset_id,
                sha256=file_sha256(norm_mp4),
                provider=self.provider_name,
                source_type="procedural_video",
                source_id=world,
                source_url=f"glsl://{world}",
                query_or_prompt=f"{world} {req.scene.visual_concept}",
                local_path=str(norm_mp4),
                frames_dir=str(frames_dir),
                license_name="Procedural Engine (MIT Shader Library)",
                attribution="MVE V2 WebGL2 Volumetric Shader Engine",
                commercial_ok=True,
                width=vp.width,
                height=vp.height,
                fps=vp.fps,
                duration=vp.duration,
                frame_count=fcount,
                mean_motion_flow=mot["mean_diff"],
                perceptual_hash=dhash,
            )
        )
        return [rec]
