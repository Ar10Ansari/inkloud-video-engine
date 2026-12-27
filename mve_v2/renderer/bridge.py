"""Phase 6 Deterministic Renderer Bridge (Playwright Chromium + WebGL2 + lemo-opuscar + FFmpeg)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from mve_v2.config import EngineConfig, SceneManifestV2, get_logger

log = get_logger("mve_v2.renderer.bridge")

_TEMPLATE_FILES = ("index.html", "v2_stage.js", "grade_post.js", "grade_post_src.js")
_FONT_NAMES = (
    "EBGaramond.ttf",
    "Poppins-ExtraBold.ttf",
    "SpaceMono-Bold.ttf",
    "InstrumentSerif-Regular.ttf",
    "InstrumentSerif-Italic.ttf",
    "InstrumentSans-Regular.ttf",
    "InstrumentSans-Bold.ttf",
    "IBMPlexMono-Regular.ttf",
    "IBMPlexSerif-Regular.ttf",
    "BigShoulders-Bold.ttf",
    "Outfit-Bold.ttf",
    "JetBrainsMono-Bold.ttf",
    "BricolageGrotesque-Bold.ttf",
    "WorkSans-Bold.ttf",
    "DMMono-Regular.ttf",
    "Lora-Italic.ttf",
    "NothingYouCouldDo-Regular.ttf",
)


def _find_font_source(font_dirs: list[Path], font_name: str) -> Path | None:
    for d in font_dirs:
        candidate = d / font_name
        if candidate.exists():
            return candidate
    return None


class RenderBridge:
    """Materializes stage templates, verifies integrity/readability, and runs Chromium + FFmpeg renders."""

    def __init__(self, cfg: EngineConfig):
        self.cfg = cfg
        self.templates_dir = Path(__file__).with_name("templates")

    def stage_templates_and_fonts(self, stage_dir: Path) -> None:
        stage_dir = Path(stage_dir)
        for name in _TEMPLATE_FILES:
            shutil.copy2(self.templates_dir / name, stage_dir / name)

        fonts_dir = stage_dir / "fonts"
        fonts_dir.mkdir(parents=True, exist_ok=True)
        for fn in _FONT_NAMES:
            src = _find_font_source([self.cfg.fonts_dir, self.cfg.lemo_root / "core" / "fonts"], fn)
            if src is not None:
                shutil.copy2(src, fonts_dir / fn)
            else:
                log.warning("Optional font not found locally: %s", fn)

    @staticmethod
    def _sample_key_timestamps(manifest: SceneManifestV2, max_stills: int = 9) -> list[float]:
        ts: list[float] = []
        phrases = manifest.song_intelligence.phrases
        if phrases and phrases[0].start >= 1.35 and manifest.duration >= 3.0:
            ts.append(round(min(0.95, phrases[0].start * 0.45), 2))
        for sc in manifest.scene_bindings:
            mid = round(0.5 * (sc.start + sc.end), 2)
            if mid not in ts:
                ts.append(mid)
            if len(ts) < max_stills and (sc.end - sc.start) > 4.0:
                t_late = round(sc.end - 0.35, 2)
                if t_late > mid + 0.5 and t_late not in ts:
                    ts.append(t_late)
        if len(ts) > max_stills:
            step = max(1, len(ts) // max_stills)
            ts = ts[::step][:max_stills]
        return ts

    def render_stills_and_contact_sheet(self, stage_dir: Path, manifest: SceneManifestV2) -> Path:
        stage_dir = Path(stage_dir)
        times = self._sample_key_timestamps(manifest, max_stills=8)
        size_str = f"{manifest.width}x{manifest.height}"

        cmd = [
            "node",
            str(self.cfg.lemo_root / "core" / "render" / "still.mjs"),
            str(stage_dir),
            *[f"{t:.2f}" for t in times],
            "--size",
            size_str,
        ]
        subprocess.run(cmd, cwd=str(self.cfg.lemo_root), check=True)

        stills_dir = stage_dir / "stills"
        jpgs = [stills_dir / f"t_{t:.2f}.jpg" for t in times if (stills_dir / f"t_{t:.2f}.jpg").exists()]
        sheet_path = stills_dir / "contact_sheet.jpg"
        if jpgs:
            cols = 4 if manifest.height > manifest.width else 3
            tile_w = 480 if manifest.height > manifest.width else 640
            import sys
            subprocess.run(
                [
                    sys.executable,
                    str(self.cfg.lemo_root / "core" / "render" / "sheet.py"),
                    sheet_path.as_posix(),
                    *[p.as_posix() for p in jpgs],
                    "--cols",
                    str(cols),
                    "--w",
                    str(tile_w),
                ],
                check=True,
            )
        return sheet_path

    def verify_readability(self, stage_dir: Path, manifest: SceneManifestV2) -> None:
        size_str = f"{manifest.width}x{manifest.height}"
        subprocess.run(
            [
                "node",
                str(self.cfg.lemo_root / "core" / "render" / "readcheck.mjs"),
                str(stage_dir),
                "--size",
                size_str,
            ],
            cwd=str(self.cfg.lemo_root),
            check=True,
        )

    def render_full_film(
        self,
        stage_dir: Path,
        manifest: SceneManifestV2,
        slug: str,
    ) -> dict[str, object]:
        stage_dir = Path(stage_dir)
        out_dir = stage_dir / "out"
        out_dir.mkdir(parents=True, exist_ok=True)
        raw_video = out_dir / "video.mp4"
        master_mp4 = stage_dir / f"{slug}-master.mp4"
        whatsapp_mp4 = stage_dir / f"{slug}-whatsapp.mp4"
        poster_jpg = stage_dir / "poster.jpg"
        size_str = f"{manifest.width}x{manifest.height}"

        subprocess.run(
            [
                "node",
                str(self.cfg.lemo_root / "core" / "render" / "video.mjs"),
                str(stage_dir),
                "--size",
                size_str,
                "--fps",
                str(manifest.fps),
                "--workers",
                str(self.cfg.workers),
                "--out",
                str(raw_video),
            ],
            cwd=str(self.cfg.lemo_root),
            check=True,
        )

        # Call mux.sh with Git Bash on Windows (passing bt709 color discipline & subtle 1.0 grain)
        sh_exe = os.environ.get("MVE_SH", "").strip()
        if not sh_exe:
            program_files = os.environ.get("ProgramFiles", "")
            git_bash = Path(program_files) / "Git" / "bin" / "sh.exe"
            sh_exe = str(git_bash) if program_files and git_bash.exists() else "sh"
        env = os.environ.copy()
        env["LEMO_COLOR"] = "bt709"

        def _to_posix(p: Path) -> str:
            s = p.resolve().as_posix()
            if len(s) >= 2 and s[1] == ":":
                return "/" + s[0].lower() + s[2:]
            return s

        subprocess.run(
            [
                sh_exe,
                "core/render/mux.sh",
                _to_posix(raw_video),
                _to_posix(Path(manifest.audio_path)),
                _to_posix(master_mp4),
                str(manifest.fps),
                "0",
            ],
            cwd=str(self.cfg.lemo_root),
            env=env,
            check=True,
        )

        wa_w, wa_h = (720, 1280) if manifest.height > manifest.width else (1280, 720)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(master_mp4),
                "-vf", f"scale={wa_w}:{wa_h}:flags=lanczos",
                "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-level", "4.1",
                "-pix_fmt", "yuv420p", "-crf", "23", "-maxrate", "1500k", "-bufsize", "3000k",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "48000",
                "-movflags", "+faststart",
                str(whatsapp_mp4),
            ],
            check=True,
        )

        poster_t = round(min(2.0, manifest.duration * 0.25), 2)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-ss", f"{poster_t:.2f}",
                "-i", str(master_mp4),
                "-frames:v", "1", "-update", "1", "-q:v", "2",
                str(poster_jpg),
            ],
            check=True,
        )

        verification = self.verify_final_outputs(master_mp4, whatsapp_mp4)
        (stage_dir / "render_verification.json").write_text(json.dumps(verification, indent=2), encoding="utf-8")
        return verification

    @staticmethod
    def verify_final_outputs(master_mp4: Path, whatsapp_mp4: Path) -> dict[str, object]:
        def _probe(p: Path) -> dict[str, object]:
            out = subprocess.check_output(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,color_space,sample_rate,channels",
                    "-of", "json", str(p),
                ],
                text=True,
            )
            return json.loads(out)

        black_out = subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-i", str(master_mp4),
                "-vf", "blackdetect=d=0.1:pix_th=0.04", "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
        )
        black_hits = [ln for ln in (black_out.stderr or "").splitlines() if "blackdetect" in ln]
        m_size_mb = round(master_mp4.stat().st_size / (1024 * 1024), 2)
        w_size_mb = round(whatsapp_mp4.stat().st_size / (1024 * 1024), 2)

        return {
            "master_path": str(master_mp4),
            "master_mb": m_size_mb,
            "master_probe": _probe(master_mp4),
            "whatsapp_path": str(whatsapp_mp4),
            "whatsapp_mb": w_size_mb,
            "whatsapp_under_20mb": w_size_mb < 20.0,
            "whatsapp_probe": _probe(whatsapp_mp4),
            "black_frame_segments": black_hits,
            "black_frame_count": len(black_hits),
        }
