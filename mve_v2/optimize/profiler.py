"""Phase 7 Pipeline Stage Timing, Performance & Savings Profiler."""

from __future__ import annotations

import json
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator


@dataclass
class StageProfiler:
    timings: dict[str, float] = field(default_factory=dict)
    counters: dict[str, int] = field(default_factory=dict)

    @contextmanager
    def span(self, name: str) -> Iterator[None]:
        t0 = time.perf_counter()
        try:
            yield
        finally:
            self.timings[name] = round(time.perf_counter() - t0, 3)

    def inc(self, key: str, amt: int = 1) -> None:
        self.counters[key] = self.counters.get(key, 0) + amt

    def report(self, extra: dict[str, object] | None = None, out_path: Path | None = None) -> dict[str, object]:
        total = round(sum(self.timings.values()), 3)
        payload: dict[str, object] = {
            "total_wall_sec": total,
            "stage_timings_sec": self.timings,
            "counters": self.counters,
        }
        if extra:
            payload.update(extra)
        if out_path:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload
