"""Compile & register verified Blender 3D EEVEE frame sequences into MVE V2 AssetCache."""

from __future__ import annotations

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
from mve_v2.config import AssetRecord, get_logger

log = get_logger("mve_v2.assets.blender_ingest")


def ingest_blender_frame_sequence(
    cache: AssetCache,
    asset_id: str,
    frames_src_dir: Path,
    query_or_prompt: str,
    attribution: str,
    target_w: int,
    target_h: int,
    fps: int = 24,
    license_name: str = "CC0 (Blender 5.3.1 + Poly Haven)",
) -> AssetRecord:
    """Encode, normalize, motion-check, extract frame pack & register a Blender 3D clip."""
    frames_src_dir = Path(frames_src_dir)
    src_frames = sorted(frames_src_dir.glob("f_*.jpg"))
    if not src_frames:
        src_frames = sorted(frames_src_dir.glob("f_*.png"))
    if len(src_frames) < 12:
        raise ValueError(f"Blender sequence '{asset_id}' has insufficient frames ({len(src_frames)}) in {frames_src_dir}")

    ext = src_frames[0].suffix
    raw_mp4 = frames_src_dir / f"{asset_id}_raw.mp4"
    norm_mp4 = cache.media_dir / f"{asset_id}_{target_w}x{target_h}.mp4"

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-framerate", str(fps),
            "-i", str(frames_src_dir / f"f_%04d{ext}"),
            "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
            str(raw_mp4),
        ],
        check=True,
    )

    vp = normalize_video_clip(raw_mp4, norm_mp4, target_w, target_h, target_fps=fps, max_duration=10.0)
    sampled = sample_video_frames_rgb(norm_mp4, sample_count=10)
    mot = compute_motion_profile(sampled)
    if mot["mean_diff"] < 0.0015:
        raise RuntimeError(f"Blender shot '{asset_id}' failed motion check (mean_diff={mot['mean_diff']:.5f})")

    pack_w, pack_h = (720, 1280) if target_h > target_w else (1280, 720)
    frames_dir = cache.frames_root / asset_id
    fcount = extract_frame_pack(norm_mp4, frames_dir, pack_w=pack_w, pack_h=pack_h, pack_fps=fps)
    mid_img = sorted(frames_dir.glob("f_*.jpg"))[fcount // 2]
    with Image.open(mid_img) as im:
        dhash = compute_dhash(im)

    rec = AssetRecord(
        asset_id=asset_id,
        sha256=file_sha256(norm_mp4),
        provider="blender_eevee_polyhaven",
        source_type="blender_3d",
        source_id=asset_id,
        source_url="https://polyhaven.com",
        query_or_prompt=query_or_prompt,
        local_path=str(norm_mp4),
        frames_dir=str(frames_dir),
        license_name=license_name,
        attribution=attribution,
        commercial_ok=True,
        width=int(vp.width),
        height=int(vp.height),
        fps=float(vp.fps),
        duration=float(vp.duration),
        frame_count=fcount,
        mean_motion_flow=float(mot["mean_diff"]),
        perceptual_hash=dhash,
    )
    return cache.register(rec)
