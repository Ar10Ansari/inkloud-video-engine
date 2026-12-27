"""Real moving-video validation, normalization (bt709 WxH), and deterministic frame-pack extraction."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image


@dataclass(frozen=True)
class VideoProbe:
    width: int
    height: int
    fps: float
    duration: float
    frame_count: int
    codec: str


def probe_video(path: Path) -> VideoProbe:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_frames,duration:format=duration",
            "-of", "json", str(path),
        ],
        text=True,
    )
    data = json.loads(out)
    streams = data.get("streams") or []
    if not streams:
        raise ValueError(f"No video stream in '{path}'")
    st = streams[0]
    fps_str = st.get("r_frame_rate", "24/1")
    num, den = (fps_str.split("/") + ["1"])[:2]
    fps = float(num) / max(1.0, float(den))
    dur = float(st.get("duration") or data.get("format", {}).get("duration") or 0.0)
    nb = st.get("nb_frames")
    frames = int(nb) if (nb and str(nb).isdigit()) else int(round(dur * fps))
    return VideoProbe(
        width=int(st["width"]),
        height=int(st["height"]),
        fps=round(fps, 3),
        duration=round(dur, 3),
        frame_count=frames,
        codec=str(st.get("codec_name", "unknown")),
    )


def sample_video_frames_rgb(path: Path, sample_count: int = 12, max_w: int = 320) -> list[np.ndarray]:
    """Decode evenly spaced video frames directly into RGB numpy arrays via FFmpeg pipe."""
    vp = probe_video(path)
    if vp.frame_count < 2 or vp.duration < 0.2:
        raise ValueError(f"File '{path}' is not a multi-frame moving video ({vp})")

    scale_h = max(2, int(round(max_w * vp.height / max(1, vp.width))) & ~1)
    fps_sample = max(0.5, sample_count / max(0.5, min(vp.duration, 10.0)))
    raw = subprocess.check_output(
        [
            "ffmpeg", "-v", "error", "-i", str(path),
            "-t", f"{min(vp.duration, 10.0):.3f}",
            "-vf", f"fps={fps_sample:.3f},scale={max_w}:{scale_h}:flags=bilinear",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ]
    )
    frame_bytes = max_w * scale_h * 3
    n = len(raw) // frame_bytes
    frames: list[np.ndarray] = []
    for i in range(n):
        buf = np.frombuffer(raw[i * frame_bytes : (i + 1) * frame_bytes], dtype=np.uint8)
        frames.append(buf.reshape((scale_h, max_w, 3)))
    return frames


def compute_motion_profile(frames: list[np.ndarray]) -> dict[str, float]:
    """Measure genuine inter-frame motion & reject static / still-image zoomed clips."""
    if len(frames) < 3:
        return {"mean_diff": 0.0, "flow_std": 0.0, "zoom_only_score": 1.0, "perceptual_hash_diff": 0.0}

    diffs = []
    center_vs_border_ratios = []
    for i in range(1, len(frames)):
        a = frames[i - 1].astype(np.float32) / 255.0
        b = frames[i].astype(np.float32) / 255.0
        delta = np.abs(a - b)
        mean_d = float(np.mean(delta))
        diffs.append(mean_d)

        # Distinguish genuine non-rigid / local camera scene motion vs pure center-anchor image zoom
        h, w, _ = delta.shape
        cy0, cy1 = h // 3, (2 * h) // 3
        cx0, cx1 = w // 3, (2 * w) // 3
        center_d = float(np.mean(delta[cy0:cy1, cx0:cx1]))
        border_d = max(1e-5, float(np.mean(delta) * 2.0 - center_d))
        center_vs_border_ratios.append(center_d / border_d)

    mean_diff = float(np.mean(diffs))
    diff_std = float(np.std(diffs))
    non_zero_pairs = sum(1 for d in diffs if d > 0.0025) / len(diffs)
    return {
        "mean_diff": round(mean_diff, 5),
        "flow_std": round(diff_std, 5),
        "active_motion_fraction": round(non_zero_pairs, 4),
        "center_border_ratio": round(float(np.mean(center_vs_border_ratios)), 4),
    }


def detect_black_border_crop(src_path: Path, vp: VideoProbe) -> str | None:
    """Detect baked-in black pillarbox/letterbox bars across sampled frames and return FFmpeg crop filter."""
    try:
        frames = sample_video_frames_rgb(src_path, sample_count=6, max_w=320)
    except Exception:
        return None
    if not frames:
        return None

    sh, sw, _ = frames[0].shape
    # Max across time & RGB channels detects even rare bright highlights while ignoring dead black mattes
    temporal_max = np.max(np.stack(frames, axis=0), axis=(0, 3))
    col_p92 = np.percentile(temporal_max, 92, axis=0)
    row_p92 = np.percentile(temporal_max, 92, axis=1)

    active_cols = np.where(col_p92 > 14)[0]
    active_rows = np.where(row_p92 > 14)[0]
    if len(active_cols) < 16 or len(active_rows) < 16:
        return None

    # Trim 1 sampled px inside active area when border matte was present to remove gray compression edge
    sx0 = int(active_cols[0])
    sx1 = int(active_cols[-1]) + 1
    sy0 = int(active_rows[0])
    sy1 = int(active_rows[-1]) + 1
    if sx0 > 1 or sx1 < sw - 1:
        sx0 = min(sx0 + 1, sx1 - 16)
        sx1 = max(sx1 - 1, sx0 + 16)
    if sy0 > 1 or sy1 < sh - 1:
        sy0 = min(sy0 + 1, sy1 - 16)
        sy1 = max(sy1 - 1, sy0 + 16)

    scale_x = vp.width / float(sw)
    scale_y = vp.height / float(sh)
    x0 = max(0, int(round(sx0 * scale_x)) & ~1)
    y0 = max(0, int(round(sy0 * scale_y)) & ~1)
    cw = min(vp.width - x0, int(round((sx1 - sx0) * scale_x)) & ~1)
    ch = min(vp.height - y0, int(round((sy1 - sy0) * scale_y)) & ~1)

    if cw < int(0.55 * vp.width) or ch < int(0.55 * vp.height):
        return None
    if cw >= vp.width - 8 and ch >= vp.height - 8:
        return None
    return f"crop={cw}:{ch}:{x0}:{y0}"


def normalize_video_clip(
    src_path: Path,
    dst_mp4: Path,
    target_w: int,
    target_h: int,
    target_fps: int = 24,
    max_duration: float = 10.0,
) -> VideoProbe:
    """Transcode candidate clip cleanly to border-free centered cover crop, bt709 yuv420p MP4."""
    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    vp_raw = probe_video(src_path)
    border_crop = detect_black_border_crop(src_path, vp_raw)
    vf_parts = [f"fps={target_fps}"]
    if border_crop:
        vf_parts.append(border_crop)
    vf_parts.extend([
        f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase:flags=lanczos",
        f"crop={target_w}:{target_h}",
    ])
    vf = ",".join(vf_parts)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(src_path),
            "-t", f"{max_duration:.3f}",
            "-an",
            "-vf", vf,
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart",
            str(dst_mp4),
        ],
        check=True,
    )
    return probe_video(dst_mp4)


def extract_frame_pack(
    mp4_path: Path,
    frames_dir: Path,
    pack_w: int = 1280,
    pack_h: int = 720,
    pack_fps: int = 24,
) -> int:
    """Decode normalized moving MP4 into indexed JPEG frames for 100% deterministic Chromium lookup."""
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("f_*.jpg"):
        old.unlink()

    scale_expr = f"fps={pack_fps},scale={pack_w}:{pack_h}:flags=lanczos"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(mp4_path),
            "-vf", scale_expr,
            "-q:v", "3",
            str(frames_dir / "f_%04d.jpg"),
        ],
        check=True,
    )
    count = len(list(frames_dir.glob("f_*.jpg")))
    if count < 4:
        raise RuntimeError(f"Frame pack extraction failed (<4 frames) for {mp4_path}")
    return count


def compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    """Compute perceptual 64-bit difference hash (dHash) across a keyframe."""
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
    arr = np.asarray(gray, dtype=np.int16)
    bits = (arr[:, 1:] > arr[:, :-1]).flatten()
    val = 0
    for b in bits:
        val = (val << 1) | int(b)
    return f"{val:016x}"
