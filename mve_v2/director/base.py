"""Abstract Creative Director interface and temporal/beat snapping utilities."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Sequence

from mve_v2.config import (
    BudgetConfig,
    CreativeDirection,
    SceneDirective,
    SongIntelligence,
)


class DirectorError(RuntimeError):
    """Base error raised by Creative Director providers."""


class MissingCredentialError(DirectorError):
    """Raised when a configured remote AI director lacks an API key."""


class CreativeDirectorProvider(ABC):
    """Abstract interface implemented by Gemini, OpenAI-compat, and local semantic directors."""

    name: str = "base"

    @abstractmethod
    def is_available(self) -> tuple[bool, str]:
        """Return (available, human_reason) without leaking secrets."""

    @abstractmethod
    def direct(
        self,
        intelligence: SongIntelligence,
        aspect_ratio: str = "16:9",
        budget: BudgetConfig | None = None,
    ) -> CreativeDirection:
        """Analyze complete SongIntelligence and emit full structured CreativeDirection."""


def snap_scenes_to_beats(
    scenes: Sequence[SceneDirective],
    intelligence: SongIntelligence,
    max_snap_sec: float = 0.45,
) -> list[SceneDirective]:
    """Snap internal scene cut points onto nearest musical beats cleanly without overlaps or gaps."""
    if not scenes:
        return []

    dur = intelligence.duration
    beat_ts = [b.t for b in intelligence.beats]
    fixed: list[SceneDirective] = []

    raw = sorted(scenes, key=lambda s: s.start)
    for idx, sc in enumerate(raw):
        st = 0.0 if idx == 0 else fixed[-1].end
        if idx == len(raw) - 1:
            en = round(dur, 3)
        else:
            en = sc.end
            if beat_ts:
                nearest = min(beat_ts, key=lambda bt: abs(bt - en))
                if abs(nearest - en) <= max_snap_sec and nearest > st + 2.0 and nearest < dur - 1.5:
                    en = round(nearest, 3)
            en = max(st + 1.5, min(dur - 0.5, round(en, 3)))
        fixed.append(sc.model_copy(update={"start": round(st, 3), "end": round(en, 3)}))

    # Guarantee final boundary matches exact audio duration
    if fixed:
        fixed[-1] = fixed[-1].model_copy(update={"end": round(dur, 3)})
    return fixed
