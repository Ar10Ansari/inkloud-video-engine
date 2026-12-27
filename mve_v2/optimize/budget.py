"""Phase 7 Cost, Inference Budget & Query Deduplication Controller."""

from __future__ import annotations

from dataclasses import dataclass, field

from mve_v2.config import BudgetConfig


@dataclass
class BudgetTracker:
    cfg: BudgetConfig
    gemini_calls: int = 0
    ai_video_clips: int = 0
    stock_queries: int = 0
    cache_hits: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    query_history: set[str] = field(default_factory=set)

    def can_call_gemini(self) -> bool:
        return self.gemini_calls < self.cfg.max_gemini_calls

    def record_gemini(self, tokens: int, cost_usd: float) -> None:
        self.gemini_calls += 1
        self.total_tokens += max(0, tokens)
        self.estimated_cost_usd = round(self.estimated_cost_usd + max(0.0, cost_usd), 6)

    def can_generate_ai_video(self, est_clip_cost: float = 0.35) -> bool:
        if self.ai_video_clips >= self.cfg.max_ai_video_clips:
            return False
        if self.estimated_cost_usd + est_clip_cost > self.cfg.max_ai_cost_usd:
            return False
        return True

    def record_ai_video(self, cost_usd: float = 0.35) -> None:
        self.ai_video_clips += 1
        self.estimated_cost_usd = round(self.estimated_cost_usd + cost_usd, 6)

    def should_skip_duplicate_query(self, query: str) -> bool:
        norm = " ".join(query.lower().split())
        if norm in self.query_history:
            return True
        self.query_history.add(norm)
        self.stock_queries += 1
        return False

    def record_cache_hit(self) -> None:
        self.cache_hits += 1

    def summary(self) -> dict[str, object]:
        return {
            "gemini_calls": self.gemini_calls,
            "ai_video_clips": self.ai_video_clips,
            "stock_queries": self.stock_queries,
            "cache_hits": self.cache_hits,
            "total_tokens": self.total_tokens,
            "estimated_cost_usd": self.estimated_cost_usd,
        }
