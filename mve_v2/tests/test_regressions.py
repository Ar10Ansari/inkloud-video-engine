"""Regressions: relative output folder, offline switches, spending limits, licence match."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from mve_v2 import pipeline
from mve_v2.assets import AssetCache, is_license_allowed
from mve_v2.assets.providers import VisualProvider
from mve_v2.config import AssetRecord, BudgetConfig, CreativeDirection, EngineConfig, SceneDirective
from mve_v2.evaluator import VisualEvaluationCoordinator, engine
from mve_v2.optimize import BudgetTracker


def test_relative_out_dir_is_made_absolute(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    seen: dict[str, Path] = {}

    class _Stop(Exception):
        pass

    class _Analyzer:
        def __init__(self, cfg):
            pass

        def analyze(self, **kwargs):
            seen["work_dir"] = kwargs["work_dir"]
            raise _Stop

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pipeline, "AudioAnalyzer", _Analyzer)
    with pytest.raises(_Stop):
        pipeline.run_music_video_v2(Path("song.wav"), "line", "Title", out_dir=Path("out-dir"),
                                    cfg=EngineConfig(cache_root=tmp_path / "cache"))
    assert seen["work_dir"] == tmp_path.resolve() / "out-dir" / "_v2_work"


def _scene(idx: int) -> SceneDirective:
    return SceneDirective(
        scene_id=f"scene_{idx:02d}", section_index=idx, section_label="verse",
        start=idx * 4.0, end=idx * 4.0 + 4.0, lyric_focus="rain", emotional_tone="calm",
        visual_concept="rain", narrative_role="test", search_queries=["rain window"],
        ai_video_prompt="rain", procedural_world="nocturnal_rain_street", source_preference="ai_first",
    )


class _RejectedAi(VisualProvider):
    """AI provider whose clips are never returned, so nothing is ever selected."""

    provider_name = "fake_ai"
    source_type = "ai_video"

    def __init__(self):
        self.calls = 0

    def is_available(self):
        return True, "ready"

    def fetch_candidates(self, req, limit=1):
        self.calls += 1
        return []


@pytest.mark.parametrize("budget, expected", [
    (BudgetConfig(max_ai_video_clips=2, allow_procedural_fallback=False), 2),
    (BudgetConfig(max_ai_video_clips=9, max_ai_cost_usd=0.40, allow_procedural_fallback=False), 1),
])
def test_ai_requests_are_capped_even_when_rejected(tmp_path: Path, budget: BudgetConfig, expected: int) -> None:
    cfg = EngineConfig(cache_root=tmp_path, budget=budget)
    provider = _RejectedAi()
    tracker = BudgetTracker(cfg.budget)
    for attempt in range(3):
        coord = VisualEvaluationCoordinator(cfg, AssetCache(tmp_path), providers=[provider], budget_tracker=tracker)
        direction = CreativeDirection(
            director_provider="semantic_local", model_name="t", song_title="t", artist="t",
            concept_summary="t", visual_identity="t", scenes=[_scene(attempt)],
        )
        with pytest.raises(RuntimeError):
            coord.resolve_and_evaluate_all(direction, 640, 360, tmp_path / "work")
    assert provider.calls == expected


def test_gemini_vision_respects_switch_and_call_limit(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")
    used: list[bool] = []
    scores = {k: 0.9 for k in ("photorealism", "sharpness", "composition", "motion_quality", "continuity")}
    monkeypatch.setattr(engine, "evaluate_frame_quality", lambda *a: (scores, [np.zeros((4, 4, 3))], [], {}))

    def _semantic(asset, scene, frames, use_gemini_vision=True):
        used.append(use_gemini_vision)
        return 0.9, 0.9, None, []

    monkeypatch.setattr(engine, "evaluate_semantic_and_emotion", _semantic)
    asset = AssetRecord(asset_id="a", sha256="0", provider="p", source_type="stock_video", source_id="a",
                        local_path="a.mp4", license_name="CC0", width=640, height=360, fps=24.0,
                        duration=4.0, frame_count=96)
    off = EngineConfig(cache_root=tmp_path, allow_gemini_vision=False)
    VisualEvaluationCoordinator(off, AssetCache(tmp_path), providers=[])._evaluate_candidate(asset, _scene(0), [], None)
    limited = EngineConfig(cache_root=tmp_path, budget=BudgetConfig(max_gemini_calls=1))
    coord = VisualEvaluationCoordinator(limited, AssetCache(tmp_path), providers=[])
    coord._evaluate_candidate(asset, _scene(0), [], None)
    coord._evaluate_candidate(asset, _scene(0), [], None)
    assert used == [False, True, False]


def test_licence_names_match_whole_words_only() -> None:
    assert is_license_allowed("Limited use") is False
    assert is_license_allowed("Use permitted on request") is False
    assert is_license_allowed("MIT") is True
    assert is_license_allowed("CC BY-SA 4.0") is True


def test_align_worker_imports_without_pydantic() -> None:
    worker = Path(__file__).resolve().parents[1] / "audio" / "align_worker.py"
    code = (
        "import runpy, sys, types\n"
        "for n in ('numpy', 'torch', 'torchaudio', 'librosa', 'scipy', 'scipy.io', 'scipy.io.wavfile'):\n"
        "    m = types.ModuleType(n)\n"
        "    m.__getattr__ = lambda a: type(a, (), {'array': staticmethod(lambda *x, **k: None)})\n"
        "    sys.modules[n] = m\n"
        "sys.modules['pydantic'] = None\n"
        "sys.modules['numpy'].array = lambda *a, **k: None\n"
        f"sys.path.insert(0, {str(worker.parent)!r})\n"
        f"runpy.run_path({str(worker)!r}, run_name='probe')\n"
        "assert 'mve_v2' not in sys.modules\n"
    )
    subprocess.run([sys.executable, "-B", "-c", code], check=True)
