"""Content-addressed asset ledger, SHA-256 verification, license guardrails & reuse cache."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

from mve_v2.config import AssetRecord, get_logger

log = get_logger("mve_v2.assets.cache")

ALLOWED_LICENSE_PREFIXES = (
    "cc0",
    "public domain",
    "cc-by",
    "cc by",
    "pexels",
    "pixabay",
    "mit",
    "ai generated",
    "procedural",
)
DISALLOWED_LICENSE_TOKENS = ("nc", "non-commercial", "noncommercial", "nd", "fair use", "all rights reserved", "editorial", "watermark")


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_license_allowed(license_name: str) -> bool:
    """Strictly allow open/free/commercial licenses while rejecting NC/ND/editorial/unknown."""
    low = (license_name or "").strip().lower()
    if not low or low == "unknown":
        return False
    if any(tok in low.replace("-", " ").split() for tok in ("nc", "nd")) or any(
        bad in low for bad in ("non-commercial", "noncommercial", "fair use", "all rights reserved", "editorial", "nonderivatives")
    ):
        return False
    # Allow ShareAlike if not NC/ND; CC BY / CC BY-SA / CC0 / PD / Pexels / Pixabay / Engine
    return any(re.search(rf"(?<![a-z0-9]){re.escape(pref)}(?![a-z0-9])", low) for pref in ALLOWED_LICENSE_PREFIXES)


class AssetCache:
    """Persistent JSON-backed asset ledger supporting semantic query reuse and SHA-256 locking."""

    def __init__(self, cache_root: Path):
        self.cache_root = Path(cache_root)
        self.media_dir = self.cache_root / "media"
        self.frames_root = self.cache_root / "frame_packs"
        self.index_path = self.cache_root / "cache_index.json"
        self.cache_root.mkdir(parents=True, exist_ok=True)
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self.frames_root.mkdir(parents=True, exist_ok=True)
        self._records: dict[str, AssetRecord] = {}
        self._load()

    def _load(self) -> None:
        if self.index_path.exists():
            try:
                raw = json.loads(self.index_path.read_text(encoding="utf-8"))
                self._records = {k: AssetRecord(**v) for k, v in raw.items()}
            except Exception as exc:
                log.warning("Could not parse cache_index.json cleanly (%s); starting fresh index", exc)
                self._records = {}

    def save(self) -> None:
        payload = {k: v.model_dump() for k, v in self._records.items()}
        self.index_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def register(self, record: AssetRecord) -> AssetRecord:
        if not is_license_allowed(record.license_name) or not record.commercial_ok:
            raise ValueError(f"Asset '{record.asset_id}' rejected by licensing policy: '{record.license_name}'")
        p = Path(record.local_path)
        if not p.exists():
            raise FileNotFoundError(f"Registered asset missing on disk: {p}")
        actual_sha = file_sha256(p)
        if record.sha256 and record.sha256 != actual_sha:
            raise ValueError(f"Checksum mismatch for '{record.asset_id}': expected {record.sha256}, got {actual_sha}")
        rec = record.model_copy(update={"sha256": actual_sha})
        self._records[rec.asset_id] = rec
        self.save()
        return rec

    def get(self, asset_id: str) -> AssetRecord | None:
        return self._records.get(asset_id)

    def all_records(self) -> list[AssetRecord]:
        return list(self._records.values())

    def find_reusable(
        self,
        query: str,
        target_w: int,
        target_h: int,
        ttl_days: int = 30,
        exclude_asset_ids: set[str] | None = None,
    ) -> list[AssetRecord]:
        """Return matching cached moving-video assets ranked by query token overlap & intact files."""
        q_tokens = {tok for tok in query.lower().replace("_", " ").split() if len(tok) >= 3}
        cutoff = datetime.now(timezone.utc) - timedelta(days=ttl_days)
        scored: list[tuple[int, AssetRecord]] = []
        exclude = exclude_asset_ids or set()
        want_portrait = target_h > target_w

        for rec in self._records.values():
            if rec.asset_id in exclude:
                continue
            if not Path(rec.local_path).exists():
                continue
            if rec.frames_dir and not Path(rec.frames_dir).exists():
                continue
            if (rec.height > rec.width) != want_portrait:
                continue
            try:
                created = datetime.fromisoformat(rec.created_at)
                if created < cutoff:
                    continue
            except Exception:
                pass
            r_tokens = {tok for tok in rec.query_or_prompt.lower().replace("_", " ").split() if len(tok) >= 3}
            overlap = len(q_tokens & r_tokens)
            if overlap >= max(2, len(q_tokens) // 2):
                scored.append((overlap, rec))

        scored.sort(key=lambda pair: (-pair[0], pair[1].usage_count))
        return [r for _, r in scored]

    def bump_usage(self, asset_id: str) -> None:
        rec = self._records.get(asset_id)
        if rec:
            self._records[asset_id] = rec.model_copy(update={"usage_count": rec.usage_count + 1})
            self.save()

    def verify_all_checksums(self, asset_ids: Iterable[str]) -> dict[str, str]:
        """Verify SHA-256 integrity of every frozen asset before rendering."""
        checksums: dict[str, str] = {}
        for aid in asset_ids:
            rec = self._records.get(aid)
            if rec is None:
                raise KeyError(f"Asset '{aid}' not found in AssetCache")
            p = Path(rec.local_path)
            if not p.exists():
                raise FileNotFoundError(f"Locked asset file missing: {p}")
            digest = file_sha256(p)
            if digest != rec.sha256:
                raise RuntimeError(f"Asset integrity failure for '{aid}': expected {rec.sha256}, got {digest}")
            checksums[aid] = digest
        return checksums
