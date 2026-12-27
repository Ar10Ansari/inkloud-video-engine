"""AI Video Generation Providers (Gemini Veo & fal.ai) with real motion validation & budget safety."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import httpx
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
from mve_v2.config import AssetRecord, get_logger, redact_secrets

log = get_logger("mve_v2.assets.providers.ai_video")


class GeminiVeoProvider(VisualProvider):
    """Generates genuine moving video via Google Gemini Veo API (`google-genai`)."""

    provider_name = "gemini_veo"
    source_type = "ai_video"

    def __init__(self, cache: AssetCache, model_name: str = "veo-2.0-generate-001"):
        self.cache = cache
        self.model_name = model_name

    @staticmethod
    def _api_key() -> str:
        return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()

    def is_available(self) -> tuple[bool, str]:
        if not self._api_key():
            return False, "Missing GEMINI_API_KEY / GOOGLE_API_KEY"
        try:
            from google import genai  # noqa: F401
        except ImportError:
            return False, "google-genai package missing"
        return True, f"Gemini Veo ready ({self.model_name})"

    def fetch_candidates(self, req: ProviderFetchRequest, limit: int = 1) -> list[AssetRecord]:
        ok, why = self.is_available()
        if not ok:
            log.info("Skipping %s: %s", self.provider_name, why)
            return []

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self._api_key())
        aspect = "9:16" if req.target_h > req.target_w else "16:9"

        try:
            op = client.models.generate_videos(
                model=self.model_name,
                prompt=req.scene.ai_video_prompt,
                config=types.GenerateVideosConfig(
                    aspect_ratio=aspect,
                    number_of_videos=1,
                ),
            )
            deadline = time.time() + 180.0
            while not getattr(op, "done", False):
                if time.time() > deadline:
                    raise TimeoutError("Veo generation timed out after 180s")
                time.sleep(6.0)
                op = client.operations.get(op)

            gen_resp = getattr(op, "response", None) or getattr(op, "result", None)
            videos = getattr(gen_resp, "generated_videos", None) or []
            if not videos:
                return []

            out_dir = req.work_dir / "candidates" / self.provider_name
            out_dir.mkdir(parents=True, exist_ok=True)
            raw_mp4 = out_dir / f"{req.scene.scene_id}_veo_raw.mp4"
            norm_mp4 = out_dir / f"{req.scene.scene_id}_veo.mp4"

            vid_obj = videos[0]
            client.files.download(file=vid_obj.video)
            vid_obj.video.save(str(raw_mp4))

            vp = normalize_video_clip(raw_mp4, norm_mp4, req.target_w, req.target_h, target_fps=req.fps, max_duration=8.0)
            frames = sample_video_frames_rgb(norm_mp4, sample_count=10)
            mot = compute_motion_profile(frames)
            if mot["mean_diff"] < 0.002:
                log.warning("Rejected Veo clip (insufficient real motion %.5f)", mot["mean_diff"])
                return []

            asset_id = f"veo_{file_sha256(norm_mp4)[:14]}"
            frames_dir = self.cache.frames_root / asset_id
            pw, ph = (720, 1280) if req.target_h > req.target_w else (1280, 720)
            fcount = extract_frame_pack(norm_mp4, frames_dir, pack_w=pw, pack_h=ph, pack_fps=req.fps)
            dhash = compute_dhash(Image.open(sorted(frames_dir.glob("f_*.jpg"))[fcount // 2]))

            rec = self.cache.register(
                AssetRecord(
                    asset_id=asset_id,
                    sha256=file_sha256(norm_mp4),
                    provider=self.provider_name,
                    source_type="ai_video",
                    source_id=asset_id,
                    source_url="gemini-veo",
                    query_or_prompt=req.scene.ai_video_prompt,
                    local_path=str(norm_mp4),
                    frames_dir=str(frames_dir),
                    license_name="AI Generated (Gemini Veo)",
                    attribution=self.model_name,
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
        except Exception as exc:
            log.warning("GeminiVeoProvider failed cleanly: %s", redact_secrets(str(exc)))
            return []


class FalAiVideoProvider(VisualProvider):
    """Generates moving AI video via fal.ai Queue REST API (Seedance 2.0 / Kling / LTX)."""

    provider_name = "fal_ai_video"
    source_type = "ai_video"

    def __init__(self, cache: AssetCache, endpoint_id: str = "bytedance/seedance-2.0/text-to-video"):
        self.cache = cache
        self.endpoint_id = endpoint_id

    @staticmethod
    def _api_key() -> str:
        return os.environ.get("FAL_KEY", "").strip()

    def is_available(self) -> tuple[bool, str]:
        if not self._api_key():
            return False, "Missing FAL_KEY"
        return True, f"fal.ai video queue ready ({self.endpoint_id})"

    def fetch_candidates(self, req: ProviderFetchRequest, limit: int = 1) -> list[AssetRecord]:
        ok, why = self.is_available()
        if not ok:
            log.info("Skipping %s: %s", self.provider_name, why)
            return []

        key = self._api_key()
        aspect = "9:16" if req.target_h > req.target_w else "16:9"
        headers = {"Authorization": f"Key {key}", "Content-Type": "application/json"}

        try:
            sub = httpx.post(
                f"https://queue.fal.run/{self.endpoint_id}",
                headers=headers,
                json={"prompt": req.scene.ai_video_prompt, "aspect_ratio": aspect, "duration": "5"},
                timeout=30.0,
            )
            sub.raise_for_status()
            meta = sub.json()
            status_url = meta.get("status_url")
            response_url = meta.get("response_url")
            if not status_url or not response_url:
                return []

            deadline = time.time() + 180.0
            while time.time() < deadline:
                st = httpx.get(status_url, headers=headers, timeout=20.0)
                st.raise_for_status()
                sj = st.json()
                if sj.get("status") == "COMPLETED":
                    break
                if sj.get("status") in ("FAILED", "CANCELLED"):
                    raise RuntimeError(f"fal job {sj.get('status')}")
                time.sleep(4.0)

            res = httpx.get(response_url, headers=headers, timeout=30.0)
            res.raise_for_status()
            rj = res.json()
            video_url = (rj.get("video") or {}).get("url") or (rj.get("data") or {}).get("video", {}).get("url")
            if not video_url:
                return []

            out_dir = req.work_dir / "candidates" / self.provider_name
            out_dir.mkdir(parents=True, exist_ok=True)
            raw_mp4 = out_dir / f"{req.scene.scene_id}_fal_raw.mp4"
            norm_mp4 = out_dir / f"{req.scene.scene_id}_fal.mp4"
            with httpx.stream("GET", video_url, timeout=60.0) as dl:
                dl.raise_for_status()
                with raw_mp4.open("wb") as f:
                    for ch in dl.iter_bytes():
                        f.write(ch)

            vp = normalize_video_clip(raw_mp4, norm_mp4, req.target_w, req.target_h, target_fps=req.fps, max_duration=8.0)
            frames = sample_video_frames_rgb(norm_mp4, sample_count=10)
            mot = compute_motion_profile(frames)
            if mot["mean_diff"] < 0.002:
                return []

            asset_id = f"fal_{file_sha256(norm_mp4)[:14]}"
            frames_dir = self.cache.frames_root / asset_id
            pw, ph = (720, 1280) if req.target_h > req.target_w else (1280, 720)
            fcount = extract_frame_pack(norm_mp4, frames_dir, pack_w=pw, pack_h=ph, pack_fps=req.fps)
            dhash = compute_dhash(Image.open(sorted(frames_dir.glob("f_*.jpg"))[fcount // 2]))

            rec = self.cache.register(
                AssetRecord(
                    asset_id=asset_id,
                    sha256=file_sha256(norm_mp4),
                    provider=self.provider_name,
                    source_type="ai_video",
                    source_id=asset_id,
                    source_url=video_url,
                    query_or_prompt=req.scene.ai_video_prompt,
                    local_path=str(norm_mp4),
                    frames_dir=str(frames_dir),
                    license_name="AI Generated (fal.ai)",
                    attribution=self.endpoint_id,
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
        except Exception as exc:
            log.warning("FalAiVideoProvider failed cleanly: %s", redact_secrets(str(exc)))
            return []
