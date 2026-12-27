"""Licensed stock video providers (Pexels, Pixabay, Wikimedia Commons CC0/CC-BY).

Every clip is normalized into a true multi-frame MP4, verified for genuine inter-frame motion,
checked for strict commercial-safe licensing, checksummed, and registered in AssetCache.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import httpx
from PIL import Image

from mve_v2.assets.cache import AssetCache, file_sha256, is_license_allowed
from mve_v2.assets.normalize import (
    compute_dhash,
    compute_motion_profile,
    extract_frame_pack,
    normalize_video_clip,
    probe_video,
    sample_video_frames_rgb,
)
from mve_v2.assets.providers.base import ProviderFetchRequest, VisualProvider, retry_with_backoff
from mve_v2.config import AssetRecord, get_logger, redact_secrets

log = get_logger("mve_v2.assets.providers.stock")



def _user_agent() -> str:
    """Product name, plus the contact address or URL from MVE_CONTACT when set."""
    contact = os.environ.get("MVE_CONTACT", "").strip()
    return f"mve-v2/2.0 ({contact})" if contact else "mve-v2/2.0"



def _ingest_stock_candidate(
    cache: AssetCache,
    raw_path: Path,
    norm_mp4: Path,
    asset_id: str,
    provider_name: str,
    source_id: str,
    source_url: str,
    query: str,
    license_name: str,
    attribution: str,
    req: ProviderFetchRequest,
) -> AssetRecord | None:
    if not is_license_allowed(license_name):
        log.info("Skipping %s %s due to disallowed license '%s'", provider_name, source_id, license_name)
        return None

    vp_raw = probe_video(raw_path)
    if vp_raw.width < 480 or vp_raw.height < 360 or vp_raw.duration < 2.0:
        log.info("Skipping %s %s (too small/short: %dx%d, %.2fs)", provider_name, source_id, vp_raw.width, vp_raw.height, vp_raw.duration)
        return None

    # Allow HD 1080p landscape center-crops cleanly into 9:16 verticals when height >= 720
    src_ar = vp_raw.width / max(1, vp_raw.height)
    tgt_ar = req.target_w / max(1, req.target_h)
    max_ar_ratio = 3.25 if vp_raw.height >= 720 else 2.4
    if max(src_ar / tgt_ar, tgt_ar / src_ar) > max_ar_ratio:
        log.info("Skipping %s %s (aspect mismatch src=%.2f vs tgt=%.2f)", provider_name, source_id, src_ar, tgt_ar)
        return None

    vp = normalize_video_clip(raw_path, norm_mp4, req.target_w, req.target_h, target_fps=req.fps, max_duration=9.0)
    frames = sample_video_frames_rgb(norm_mp4, sample_count=10)
    mot = compute_motion_profile(frames)
    if mot["mean_diff"] < 0.0022 or mot["active_motion_fraction"] < 0.45:
        log.info("Skipping %s %s (insufficient real motion: diff=%.5f)", provider_name, source_id, mot["mean_diff"])
        return None

    sha = file_sha256(norm_mp4)
    final_id = f"{provider_name}_{sha[:12]}"
    frames_dir = cache.frames_root / final_id
    pw, ph = (720, 1280) if req.target_h > req.target_w else (1280, 720)
    fcount = extract_frame_pack(norm_mp4, frames_dir, pack_w=pw, pack_h=ph, pack_fps=req.fps)
    dhash = compute_dhash(Image.open(sorted(frames_dir.glob("f_*.jpg"))[fcount // 2]))

    return cache.register(
        AssetRecord(
            asset_id=final_id,
            sha256=sha,
            provider=provider_name,
            source_type="stock_video",
            source_id=source_id,
            source_url=source_url,
            query_or_prompt=query,
            local_path=str(norm_mp4),
            frames_dir=str(frames_dir),
            license_name=license_name,
            attribution=attribution,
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


class PexelsStockProvider(VisualProvider):
    """Official Pexels Video Search API provider (`PEXELS_API_KEY`)."""

    provider_name = "pexels"
    source_type = "stock_video"

    def __init__(self, cache: AssetCache):
        self.cache = cache

    @staticmethod
    def _api_key() -> str:
        return os.environ.get("PEXELS_API_KEY", "").strip()

    def is_available(self) -> tuple[bool, str]:
        if not self._api_key():
            return False, "Missing PEXELS_API_KEY"
        return True, "Pexels Video API ready"

    def fetch_candidates(self, req: ProviderFetchRequest, limit: int = 3) -> list[AssetRecord]:
        ok, why = self.is_available()
        if not ok:
            return []

        orientation = "portrait" if req.target_h > req.target_w else "landscape"
        out: list[AssetRecord] = []
        headers = {"Authorization": self._api_key(), "User-Agent": _user_agent()}
        cand_dir = req.work_dir / "candidates" / self.provider_name
        cand_dir.mkdir(parents=True, exist_ok=True)

        for q in req.scene.search_queries[:2]:
            if len(out) >= limit:
                break
            try:
                resp = retry_with_backoff(
                    lambda: httpx.get(
                        "https://api.pexels.com/videos/search",
                        headers=headers,
                        params={"query": q, "orientation": orientation, "size": "medium", "per_page": 6},
                        timeout=15.0,
                    )
                )
                resp.raise_for_status()
                for item in resp.json().get("videos", []):
                    if len(out) >= limit:
                        break
                    vid_id = str(item.get("id"))
                    files = sorted(
                        [f for f in item.get("video_files", []) if (f.get("width") or 0) >= 720 and f.get("file_type") == "video/mp4"],
                        key=lambda f: abs((f.get("width") or 1280) - req.target_w),
                    )
                    if not files:
                        continue
                    url = files[0]["link"]
                    raw_p = cand_dir / f"{req.scene.scene_id}_pexels_{vid_id}_raw.mp4"
                    norm_p = self.cache.media_dir / f"pexels_{vid_id}_{req.target_w}x{req.target_h}.mp4"
                    with httpx.stream("GET", url, timeout=45.0, follow_redirects=True) as dl:
                        dl.raise_for_status()
                        with raw_p.open("wb") as f:
                            for ch in dl.iter_bytes():
                                f.write(ch)
                    user = (item.get("user") or {}).get("name", "Pexels Contributor")
                    rec = _ingest_stock_candidate(
                        self.cache,
                        raw_p,
                        norm_p,
                        f"pexels_{vid_id}",
                        self.provider_name,
                        vid_id,
                        item.get("url", url),
                        q,
                        "Pexels License (Free commercial use)",
                        f"Video by {user} on Pexels",
                        req,
                    )
                    if rec:
                        out.append(rec)
            except Exception as exc:
                log.warning("Pexels query '%s' failed cleanly: %s", q, redact_secrets(str(exc)))
        return out


class PixabayStockProvider(VisualProvider):
    """Official Pixabay Video Search API provider (`PIXABAY_API_KEY`)."""

    provider_name = "pixabay"
    source_type = "stock_video"

    def __init__(self, cache: AssetCache):
        self.cache = cache

    @staticmethod
    def _api_key() -> str:
        return os.environ.get("PIXABAY_API_KEY", "").strip()

    def is_available(self) -> tuple[bool, str]:
        if not self._api_key():
            return False, "Missing PIXABAY_API_KEY"
        return True, "Pixabay Video API ready"

    def fetch_candidates(self, req: ProviderFetchRequest, limit: int = 3) -> list[AssetRecord]:
        ok, _ = self.is_available()
        if not ok:
            return []

        out: list[AssetRecord] = []
        cand_dir = req.work_dir / "candidates" / self.provider_name
        cand_dir.mkdir(parents=True, exist_ok=True)
        for q in req.scene.search_queries[:2]:
            if len(out) >= limit:
                break
            try:
                resp = retry_with_backoff(
                    lambda: httpx.get(
                        "https://pixabay.com/api/videos/",
                        params={"key": self._api_key(), "q": q, "per_page": 6, "safesearch": "true"},
                        headers={"User-Agent": _user_agent()},
                        timeout=15.0,
                    )
                )
                resp.raise_for_status()
                for hit in resp.json().get("hits", []):
                    if len(out) >= limit:
                        break
                    vid_id = str(hit.get("id"))
                    vids = hit.get("videos") or {}
                    stream = vids.get("medium") or vids.get("large") or vids.get("small") or {}
                    url = stream.get("url")
                    if not url:
                        continue
                    raw_p = cand_dir / f"{req.scene.scene_id}_pixabay_{vid_id}_raw.mp4"
                    norm_p = self.cache.media_dir / f"pixabay_{vid_id}_{req.target_w}x{req.target_h}.mp4"
                    with httpx.stream("GET", url, timeout=45.0, follow_redirects=True) as dl:
                        dl.raise_for_status()
                        with raw_p.open("wb") as f:
                            for ch in dl.iter_bytes():
                                f.write(ch)
                    user = hit.get("user", "Pixabay Contributor")
                    rec = _ingest_stock_candidate(
                        self.cache,
                        raw_p,
                        norm_p,
                        f"pixabay_{vid_id}",
                        self.provider_name,
                        vid_id,
                        hit.get("pageURL", url),
                        q,
                        "Pixabay Content License (Free commercial use)",
                        f"Video by {user} on Pixabay",
                        req,
                    )
                    if rec:
                        out.append(rec)
            except Exception as exc:
                log.warning("Pixabay query '%s' failed cleanly: %s", q, redact_secrets(str(exc)))
        return out


class WikimediaCommonsStockProvider(VisualProvider):
    """Unauthenticated Wikimedia Commons moving-video provider enforcing CC0/PD/CC-BY licenses."""

    provider_name = "wikimedia_commons"
    source_type = "stock_video"

    def __init__(self, cache: AssetCache):
        self.cache = cache

    def is_available(self) -> tuple[bool, str]:
        return True, "Wikimedia Commons public CC0/CC-BY video API ready"

    @staticmethod
    def _strip_html(raw: str) -> str:
        return re.sub(r"<[^>]+>", "", raw or "").strip()

    def fetch_candidates(self, req: ProviderFetchRequest, limit: int = 3) -> list[AssetRecord]:
        out: list[AssetRecord] = []
        cand_dir = req.work_dir / "candidates" / self.provider_name
        cand_dir.mkdir(parents=True, exist_ok=True)
        seen_ids: set[str] = set()
        # Expand queries: original trimmed phrases + concise 2-word essence backups for Wikimedia AND-search
        expanded_queries: list[str] = []
        for raw_q in req.scene.search_queries[:3]:
            cq = re.sub(r"\b(vertical|cinematic|landscape|9:16|16:9|slow motion|wide shot|dramatic)\b", "", raw_q, flags=re.I).strip()
            toks = cq.split()
            if toks:
                q_full = " ".join(toks[:3])
                if q_full not in expanded_queries:
                    expanded_queries.append(q_full)
                if len(toks) >= 2:
                    q_short = " ".join(toks[:2])
                    if q_short not in expanded_queries:
                        expanded_queries.append(q_short)

        bad_title_tokens = (
            "labels", "diagram", "chart", "press conference", "speech", "secretary",
            "wiki", "tutorial", "presentation", "parking", "ropeway", "cable car",
            "museum", "interview", "news", "map", "lecture", "celebration", "parade",
            "actuator", "polymer", "ncomms", "oscillating", "experiment", "laboratory",
            "microscope", "simulation", "molecule", "bacteria", "physics", "robotics",
            "plos", "specimen", "fluorescent", "larva", "microfluid", "srep", "arxiv",
            "gunfire", "handgun", "shooting", "arrest", "police", "bodycam", "suspect",
            "trailer", "prime video", "netflix", "teaser", "how to", "brush pack",
            "photoshop", "blender", "screencast", "fishing", "swimmers", "beach party",
            "nesdis", "cira", "earth from orbit", "hurricane", "typhoon", "tornado",
            "shoots", "officers", "rammed", "ramming", "deputies", "cricket",
            "crouch end", "baseball", "state of the union",
            "aboard the iss", "space shuttle", "spacecraft", "expedition ",
        )
        bad_cat_tokens = ("scientific", "nature communications", "plos", "biology", "physics", "chemistry", "laboratory", "academic")

        def _fetch_api_json(cq: str) -> dict:
            r = httpx.get(
                "https://commons.wikimedia.org/w/api.php",
                headers={"User-Agent": _user_agent()},
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": f"{cq} filetype:video",
                    "gsrnamespace": 6,
                    "gsrlimit": 10,
                    "prop": "videoinfo",
                    "viprop": "url|derivatives|size|extmetadata|mime",
                    "format": "json",
                },
                timeout=15.0,
            )
            r.raise_for_status()
            return r.json()

        def _download_stream(stream_url: str, dst: Path) -> None:
            with httpx.stream("GET", stream_url, headers={"User-Agent": _user_agent()}, timeout=45.0, follow_redirects=True) as dl:
                dl.raise_for_status()
                total_dl = 0
                with dst.open("wb") as f:
                    for ch in dl.iter_bytes():
                        total_dl += len(ch)
                        if total_dl > 52_000_000:
                            raise ValueError("Wikimedia video stream exceeded 52MB cap")
                        f.write(ch)

        for clean_q in expanded_queries[:6]:
            if len(out) >= limit:
                break
            try:
                data = retry_with_backoff(lambda cq=clean_q: _fetch_api_json(cq))
                pages = (data.get("query") or {}).get("pages") or {}
                q_words = {w.lower() for w in clean_q.split() if len(w) >= 3}
                q_added = 0
                for page in pages.values():
                    if len(out) >= limit or q_added >= 2:
                        break
                    pid = str(page.get("pageid"))
                    if pid in seen_ids:
                        continue
                    seen_ids.add(pid)
                    raw_title = str(page.get("title", ""))
                    title_low = raw_title.lower()
                    if any(b in title_low for b in bad_title_tokens):
                        continue
                    infos = page.get("videoinfo") or []
                    if not infos:
                        continue
                    vi = infos[0]
                    vw = int(vi.get("width") or 0)
                    vh = int(vi.get("height") or 0)
                    size_bytes = int(vi.get("size") or 0)
                    raw_dur = float(vi.get("duration") or 0.0)
                    if vw < 640 or vh < 360 or size_bytes <= 0 or (raw_dur > 0 and (raw_dur < 2.2 or raw_dur > 140.0)):
                        continue
                    meta = vi.get("extmetadata") or {}
                    cats = self._strip_html((meta.get("Categories") or {}).get("value", "")).lower()
                    if any(bc in cats for bc in bad_cat_tokens):
                        continue
                    lic = self._strip_html((meta.get("LicenseShortName") or {}).get("value", ""))
                    if not is_license_allowed(lic):
                        continue
                    desc = self._strip_html((meta.get("ImageDescription") or {}).get("value", ""))[:200]
                    clean_title_words = raw_title.replace("File:", "").rsplit(".", 1)[0].lower().replace("_", " ").replace("-", " ")
                    if q_words and not any(qw in clean_title_words for qw in q_words):
                        continue
                    author = self._strip_html((meta.get("Artist") or {}).get("value", "")) or "Wikimedia Contributor"

                    # Prefer crisp 720p-1080p transcoded derivatives when raw 4K/uncompressed file exceeds 36MB
                    url = vi.get("url")
                    if size_bytes > 36_000_000 or vw > 1920:
                        derivs = [
                            d for d in (vi.get("derivatives") or [])
                            if int(d.get("height") or 0) >= 480
                            and int(d.get("height") or 0) <= 1080
                            and ("webm" in str(d.get("type", "")).lower() or "mp4" in str(d.get("type", "")).lower())
                            and d.get("src")
                        ]
                        if derivs:
                            derivs.sort(key=lambda d: abs(int(d.get("height") or 720) - 720))
                            url = derivs[0]["src"]
                        elif size_bytes > 48_000_000:
                            continue
                    if not url:
                        continue

                    ext = ".webm" if ".webm" in url.lower() else (".ogv" if ".ogv" in url.lower() else ".mp4")
                    raw_p = cand_dir / f"{req.scene.scene_id}_wiki_{pid}{ext}"
                    norm_p = self.cache.media_dir / f"wiki_{pid}_{req.target_w}x{req.target_h}.mp4"
                    try:
                        retry_with_backoff(lambda u=url, p=raw_p: _download_stream(u, p))
                        factual_label = f"{raw_title.replace('File:', '').rsplit('.', 1)[0]} | {desc}"
                        rec = _ingest_stock_candidate(
                            self.cache,
                            raw_p,
                            norm_p,
                            f"wiki_{pid}",
                            self.provider_name,
                            pid,
                            vi.get("descriptionurl", url),
                            factual_label.strip(" |"),
                            lic,
                            f"'{raw_title}' by {author} ({lic}, Wikimedia Commons)",
                            req,
                        )
                        if rec:
                            out.append(rec)
                            q_added += 1
                    except Exception as dl_exc:
                        log.warning("Wikimedia candidate '%s' skipped cleanly: %s", raw_title, redact_secrets(str(dl_exc)))
            except Exception as exc:
                log.warning("Wikimedia query '%s' failed cleanly: %s", clean_q, redact_secrets(str(exc)))
        return out


class NasaMediaStockProvider(VisualProvider):
    """Official US Government Public-Domain NASA video search for sky/horizon/star/aurora imagery."""

    provider_name = "nasa_media"
    source_type = "stock_video"

    _CELESTIAL_HINTS = ("star", "stars", "milky", "aurora", "clouds", "sky", "cosmos", "horizon", "night", "twilight", "noctilucent")

    def __init__(self, cache: AssetCache):
        self.cache = cache

    def is_available(self) -> tuple[bool, str]:
        return True, "NASA Public Domain Video API ready"

    def fetch_candidates(self, req: ProviderFetchRequest, limit: int = 2) -> list[AssetRecord]:
        q_join = " ".join(req.scene.search_queries + [req.scene.visual_concept]).lower()
        if not any(tok in q_join for tok in self._CELESTIAL_HINTS):
            return []

        out: list[AssetRecord] = []
        cand_dir = req.work_dir / "candidates" / self.provider_name
        cand_dir.mkdir(parents=True, exist_ok=True)
        for raw_q in req.scene.search_queries[:2]:
            if len(out) >= limit:
                break
            q_terms = [w for w in raw_q.lower().split() if w in self._CELESTIAL_HINTS]
            if not q_terms:
                continue
            search_q = " ".join(q_terms[:2])
            try:
                resp = retry_with_backoff(
                    lambda sq=search_q: httpx.get(
                        "https://images-api.nasa.gov/search",
                        params={"q": sq, "media_type": "video", "page_size": 4},
                        headers={"User-Agent": _user_agent()},
                        timeout=12.0,
                    )
                )
                resp.raise_for_status()
                for item in (resp.json().get("collection") or {}).get("items") or []:
                    if len(out) >= limit:
                        break
                    data = (item.get("data") or [{}])[0]
                    nasa_id = str(data.get("nasa_id") or "")
                    title = str(data.get("title") or "")
                    col_href = item.get("href")
                    if not nasa_id or not col_href or any(b in title.lower() for b in ("press", "briefing", "interview", "animation", "mission")):
                        continue
                    asset_urls = httpx.get(col_href, headers={"User-Agent": _user_agent()}, timeout=10.0).json()
                    mp4s = [u for u in asset_urls if isinstance(u, str) and u.lower().endswith(".mp4") and "~orig" not in u.lower()]
                    if not mp4s:
                        mp4s = [u for u in asset_urls if isinstance(u, str) and u.lower().endswith(".mp4")]
                    if not mp4s:
                        continue
                    pick_url = next((u for u in mp4s if "~medium" in u.lower()), mp4s[0])
                    raw_p = cand_dir / f"{req.scene.scene_id}_nasa_{nasa_id}.mp4"
                    norm_p = self.cache.media_dir / f"nasa_{nasa_id}_{req.target_w}x{req.target_h}.mp4"
                    with httpx.stream("GET", pick_url, headers={"User-Agent": _user_agent()}, timeout=40.0, follow_redirects=True) as dl:
                        dl.raise_for_status()
                        total = 0
                        with raw_p.open("wb") as f:
                            for ch in dl.iter_bytes():
                                total += len(ch)
                                if total > 45_000_000:
                                    raise ValueError("NASA stream exceeded 45MB cap")
                                f.write(ch)
                    rec = _ingest_stock_candidate(
                        self.cache,
                        raw_p,
                        norm_p,
                        f"nasa_{nasa_id}",
                        self.provider_name,
                        nasa_id,
                        f"https://images.nasa.gov/details/{nasa_id}",
                        f"{title} | {' '.join(q_terms)}",
                        "Public Domain (NASA)",
                        f"'{title}' (NASA Public Domain)",
                        req,
                    )
                    if rec:
                        out.append(rec)
            except Exception as exc:
                log.warning("NASA media query '%s' failed cleanly: %s", search_q, redact_secrets(str(exc)))
        return out
