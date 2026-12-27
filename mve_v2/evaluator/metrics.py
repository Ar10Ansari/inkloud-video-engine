"""Quantitative computer vision metrics: sharpness, realism/artifact checks, motion, continuity."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy import ndimage

from mve_v2.assets.normalize import compute_motion_profile
from mve_v2.config import AssetRecord, SceneDirective


def load_sampled_frames_from_dir(frames_dir: Path, max_samples: int = 10) -> list[np.ndarray]:
    files = sorted(frames_dir.glob("f_*.jpg"))
    if not files:
        raise FileNotFoundError(f"No extracted frames found in {frames_dir}")
    if len(files) <= max_samples:
        picks = files
    else:
        idxs = np.linspace(0, len(files) - 1, max_samples, dtype=int)
        picks = [files[int(i)] for i in idxs]

    out: list[np.ndarray] = []
    for p in picks:
        with Image.open(p) as im:
            out.append(np.asarray(im.convert("RGB").resize((384, 216), Image.Resampling.BILINEAR), dtype=np.uint8))
    return out


def _score_sharpness_and_artifacts(frames: list[np.ndarray]) -> tuple[float, float, dict[str, float]]:
    """Measure Laplacian focus, gradient clarity, macroblock artifacts & corner static watermark risk."""
    lap_vars: list[float] = []
    blockiness_vals: list[float] = []
    contrast_spans: list[float] = []
    clip_fracs: list[float] = []
    black_fracs: list[float] = []
    frame_maxes: list[float] = []

    for idx, fr in enumerate(frames):
        gray = (0.299 * fr[:, :, 0] + 0.587 * fr[:, :, 1] + 0.114 * fr[:, :, 2]).astype(np.float32)
        black_fracs.append(float(np.mean(gray < 14)))
        frame_maxes.append(float(np.max(gray)))
        if idx >= 6:
            continue
        lap = ndimage.laplace(gray)
        lap_vars.append(float(np.var(lap)))

        # Block boundary discontinuity (8x8 JPEG macroblocking severity)
        v_edges = np.mean(np.abs(gray[:, 8::8] - gray[:, 7:-1:8])) if gray.shape[1] > 16 else 0.0
        interior = np.mean(np.abs(gray[:, 2::8] - gray[:, 1:-1:8])) if gray.shape[1] > 16 else 1.0
        ratio = float(v_edges / max(0.5, interior))
        blockiness_vals.append(max(0.0, ratio - 1.15))

        p5, p95 = np.percentile(gray, [5, 95])
        contrast_spans.append(float((p95 - p5) / 255.0))
        clipped = float(np.mean((gray > 250) | (gray < 2)))
        clip_fracs.append(clipped)

    mean_lap = float(np.mean(lap_vars))
    # Atmospheric night scenes naturally have moderate texture; normalize cleanly with soft knee
    sharp_score = float(np.clip(np.log1p(mean_lap) / 6.2, 0.0, 1.0))

    mean_block = float(np.mean(blockiness_vals))
    mean_contrast = float(np.mean(contrast_spans))
    mean_clip = float(np.mean(clip_fracs))

    # Corner static bright text / watermark detector across motion frames
    watermark_risk = 0.0
    if len(frames) >= 4:
        f0 = frames[0].astype(np.float32)
        fN = frames[-1].astype(np.float32)
        h, w, _ = f0.shape
        corners = [
            (0, int(h * 0.14), 0, int(w * 0.22)),
            (int(h * 0.86), h, int(w * 0.78), w),
        ]
        for y0, y1, x0, x1 in corners:
            p0 = f0[y0:y1, x0:x1]
            pN = fN[y0:y1, x0:x1]
            corner_static = float(np.mean(np.abs(p0 - pN))) < 2.2
            bright_text = float(np.mean(np.max(p0, axis=2) > 210))
            if corner_static and 0.02 < bright_text < 0.85:
                watermark_risk = max(watermark_risk, 0.75)

    realism_score = float(
        np.clip(
            0.42 * min(1.0, mean_contrast / 0.45)
            + 0.33 * (1.0 - min(1.0, mean_block * 1.8))
            + 0.25 * (1.0 - min(1.0, mean_clip * 1.4))
            - 0.35 * watermark_risk,
            0.0,
            1.0,
        )
    )
    max_black = max(black_fracs) if black_fracs else 0.0
    min_black = min(black_fracs) if black_fracs else 0.0
    min_peak = min(frame_maxes) if frame_maxes else 255.0
    metrics = {
        "laplacian_var": round(mean_lap, 2),
        "macroblock_excess": round(mean_block, 4),
        "dynamic_contrast": round(mean_contrast, 4),
        "clipping_fraction": round(mean_clip, 4),
        "max_black_frame_fraction": round(max_black, 4),
        "black_occlusion_span": round(max_black - min_black, 4),
        "min_frame_peak": round(min_peak, 2),
        "corner_watermark_risk": round(watermark_risk, 3),
    }
    return sharp_score, realism_score, metrics


def _score_composition(frames: list[np.ndarray]) -> float:
    """Measure spatial structure, edge distribution, and text readability zone."""
    mid = frames[len(frames) // 2].astype(np.float32) / 255.0
    gray = 0.299 * mid[:, :, 0] + 0.587 * mid[:, :, 1] + 0.114 * mid[:, :, 2]
    sx = ndimage.sobel(gray, axis=1)
    sy = ndimage.sobel(gray, axis=0)
    mag = np.hypot(sx, sy)

    h, w = mag.shape
    # Check visual interest exists while center lyric band isn't blinding white chaos
    center_band = gray[int(h * 0.35) : int(h * 0.65), int(w * 0.2) : int(w * 0.8)]
    center_luma = float(np.mean(center_band))
    thirds_energy = float(np.mean(mag[int(h * 0.15) : int(h * 0.85), int(w * 0.15) : int(w * 0.85)]))

    structure_score = float(np.clip(thirds_energy / 0.18, 0.15, 1.0))
    # Dark-to-mid background luminance keeps crisp subtitle legibility
    legibility_bonus = 1.0 if center_luma < 0.55 else max(0.2, 1.0 - (center_luma - 0.55) * 1.8)
    return round(float(0.60 * structure_score + 0.40 * legibility_bonus), 4)


def _score_continuity(frames: list[np.ndarray], prev_frames: list[np.ndarray] | None) -> float:
    if not prev_frames:
        return 0.88
    a = prev_frames[-1].astype(np.float32) / 255.0
    b = frames[0].astype(np.float32) / 255.0
    luma_a = float(np.mean(a))
    luma_b = float(np.mean(b))
    luma_jump = abs(luma_a - luma_b)

    # 8-bin per-channel color histogram cosine similarity
    hist_a = np.concatenate([np.histogram(a[:, :, c], bins=8, range=(0, 1))[0] for c in range(3)]).astype(np.float32)
    hist_b = np.concatenate([np.histogram(b[:, :, c], bins=8, range=(0, 1))[0] for c in range(3)]).astype(np.float32)
    cos = float(np.dot(hist_a, hist_b) / max(1e-6, np.linalg.norm(hist_a) * np.linalg.norm(hist_b)))
    return round(float(np.clip(0.55 * (1.0 - min(1.0, luma_jump * 2.2)) + 0.45 * cos, 0.0, 1.0)), 4)


def evaluate_frame_quality(
    asset: AssetRecord,
    scene: SceneDirective,
    prev_frames: list[np.ndarray] | None = None,
) -> tuple[dict[str, float], list[np.ndarray], list[str], dict[str, Any]]:
    """Compute real CV scores & hard rejection flags on asset's extracted video frames."""
    frames = load_sampled_frames_from_dir(Path(asset.frames_dir), max_samples=12)
    mot = compute_motion_profile(frames)
    sharp, realism, art_metrics = _score_sharpness_and_artifacts(frames)
    comp = _score_composition(frames)
    cont = _score_continuity(frames, prev_frames)

    # Measure motion appropriateness against directive expected_motion_level
    raw_flow = mot["mean_diff"]
    active_frac = mot["active_motion_fraction"]
    if raw_flow < 0.0020 or active_frac < 0.35:
        motion_score = 0.05
    else:
        # Ideal cinema background inter-frame normalized delta ~ 0.004..0.09
        scaled = float(np.clip(raw_flow / 0.032, 0.25, 1.0))
        target_diff = abs(scaled - scene.expected_motion_level)
        motion_score = float(np.clip(1.0 - target_diff * 0.55, 0.25, 1.0)) * min(1.0, active_frac / 0.6)

    rejections: list[str] = []
    if motion_score < 0.22 or raw_flow < 0.0020:
        rejections.append(f"static_or_insufficient_motion(mean_diff={raw_flow:.5f})")
    if art_metrics["corner_watermark_risk"] >= 0.70:
        rejections.append("suspected_corner_watermark_or_static_logo")
    max_blk = art_metrics.get("max_black_frame_fraction", 0.0)
    blk_span = art_metrics.get("black_occlusion_span", 0.0)
    min_pk = art_metrics.get("min_frame_peak", 255.0)
    if asset.source_type == "stock_video" and ((blk_span >= 0.35 and max_blk >= 0.72) or (max_blk >= 0.85 and min_pk < 24.0)):
        rejections.append(f"occluded_or_black_frame(frac={max_blk:.3f},span={blk_span:.3f})")
    if asset.source_type == "stock_video" and art_metrics["laplacian_var"] < 26.0:
        rejections.append(f"empty_or_low_detail_clip(lap_var={art_metrics['laplacian_var']:.2f})")
    if sharp < 0.16:
        rejections.append(f"excessive_blur(sharpness={sharp:.3f})")
    if realism < 0.35:
        rejections.append(f"poor_exposure_or_artifacts(realism={realism:.3f})")

    scores = {
        "sharpness": round(sharp, 4),
        "photorealism": round(realism, 4),
        "composition": round(comp, 4),
        "motion_quality": round(motion_score, 4),
        "continuity": round(cont, 4),
    }
    metrics = {**art_metrics, **mot}
    return scores, frames, rejections, metrics
