"""Prepare Google Flow images and video clips for Crayon Rain Lyrics.

1. Copies still images to PNG without changing them.
2. Extracts 1920x1080 30 fps frame sequences preserving untouched bt709 colours.
3. Generates per-frame pedestrian foreground mattes for Scene 1 (walk_clip) so road text
   renders behind the walker.
"""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np


def clean_image(src: Path, dst: Path) -> None:
    img = cv2.imread(str(src), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Could not read image: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dst), img, [cv2.IMWRITE_PNG_COMPRESSION, 3])
    print(f"Prepared image -> {dst}")


def extract_clean_clip(src_clip: Path, out_frames_dir: Path) -> list[Path]:
    raw_dir = out_frames_dir.parent / (out_frames_dir.name + "_raw")
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_frames_dir.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(src_clip),
            "-vf", "fps=30,scale=1920:1080:flags=lanczos",
            "-color_primaries", "bt709", "-color_trc", "bt709",
            str(raw_dir / "%05d.png"),
        ],
        check=True,
    )

    frames = sorted(raw_dir.glob("*.png"))
    cleaned_paths = []
    for f in frames:
        img = cv2.imread(str(f), cv2.IMREAD_COLOR)
        out_path = out_frames_dir / f.name
        cv2.imwrite(str(out_path), img, [cv2.IMWRITE_PNG_COMPRESSION, 3])
        cleaned_paths.append(out_path)
    print(f"Extracted {len(cleaned_paths)} frames @ 30fps -> {out_frames_dir}")
    return cleaned_paths


def build_person_mattes(walk_frames_dir: Path, mask_dir: Path) -> None:
    """Create per-frame person silhouette mattes (class 15 in DeepLabV3 COCO/VOC)."""
    import torch
    import torchvision

    mask_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    weights = torchvision.models.segmentation.DeepLabV3_ResNet101_Weights.DEFAULT
    model = torchvision.models.segmentation.deeplabv3_resnet101(weights=weights).to(device).eval()
    preprocess = weights.transforms()

    from PIL import Image
    prev_mask = None
    for fp in sorted(walk_frames_dir.glob("*.png")):
        pil = Image.open(fp).convert("RGB")
        inp = preprocess(pil).unsqueeze(0).to(device)
        with torch.inference_mode():
            logits = model(inp)["out"][0]
            probs = torch.softmax(logits, dim=0)[15].cpu().numpy()  # class 15 = person
        probs_full = cv2.resize(probs, (1920, 1080), interpolation=cv2.INTER_LINEAR)
        if prev_mask is not None:
            probs_full = 0.75 * probs_full + 0.25 * prev_mask
        prev_mask = probs_full
        alpha = np.clip((probs_full - 0.35) / 0.30, 0.0, 1.0)
        alpha_u8 = (cv2.GaussianBlur(alpha, (5, 5), 0) * 255).astype(np.uint8)
        cv2.imwrite(str(mask_dir / fp.name), alpha_u8)
    print(f"Generated Scene 1 person mattes -> {mask_dir}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--work-dir", required=True)
    p.add_argument("--walk-clip")
    p.add_argument("--spring-clip")
    p.add_argument("--images", nargs="*", default=[], help="name=path pairs")
    p.add_argument("--mattes", action="store_true", help="Also generate Scene 1 person mattes")
    args = p.parse_args()

    root = Path(args.work_dir)
    for item in args.images:
        name, path = item.split("=", 1)
        clean_image(Path(path), root / "clean_images" / f"{name}.png")
    if args.walk_clip:
        extract_clean_clip(Path(args.walk_clip), root / "frames" / "walk")
        if args.mattes:
            build_person_mattes(root / "frames" / "walk", root / "frames" / "walk_mask")
    if args.spring_clip:
        extract_clean_clip(Path(args.spring_clip), root / "frames" / "spring")


if __name__ == "__main__":
    main()
