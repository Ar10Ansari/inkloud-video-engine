"""Abstract interfaces & resilient retry helpers for hybrid visual providers."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, TypeVar

from mve_v2.config import AssetRecord, SceneDirective

T = TypeVar("T")


@dataclass
class ProviderFetchRequest:
    scene: SceneDirective
    target_w: int
    target_h: int
    fps: int
    seed: int
    work_dir: Path


class VisualProvider(ABC):
    """Abstract base for licensed stock, AI video generation, and procedural moving video providers."""

    provider_name: str = "base"
    source_type: str = "stock_video"

    @abstractmethod
    def is_available(self) -> tuple[bool, str]:
        """Return (is_ready, diagnostic_reason) without exposing secrets."""

    @abstractmethod
    def fetch_candidates(self, req: ProviderFetchRequest, limit: int = 3) -> list[AssetRecord]:
        """Retrieve or generate real moving-video AssetRecords ready for evaluation."""


def retry_with_backoff(fn: Callable[[], T], max_attempts: int = 3, base_delay: float = 1.0) -> T:
    """Retry transient network/rate-limit calls cleanly."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            if attempt < max_attempts:
                time.sleep(base_delay * attempt)
    assert last_exc is not None
    raise last_exc
