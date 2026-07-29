"""
Video Compose Service — 封面片头 + 烧录字幕 → 成品短视频

优先使用 backend/bin/ffmpeg（带 libass / drawtext），
否则回退系统 ffmpeg。

清晰度策略：
- 保留源视频分辨率与帧率，不强制压到 1080x1920
- 仅在需要统一画幅时 pad，避免无故缩小
- 字幕烧录使用更高质量的 x264 参数
"""
from __future__ import annotations

import asyncio
import json
import logging
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from app.config import settings

logger = logging.getLogger(__name__)

PRODUCED_DIR = Path(settings.UPLOAD_DIR) / "produced"
COVER_INTRO_SECONDS = 1.8
# 仅当源视频异常小/探测失败时的兜底竖屏尺寸
FALLBACK_W = 1080
FALLBACK_H = 1920

# 项目自带完整版 ffmpeg（相对 backend 工作目录）
_LOCAL_FFMPEG = Path(__file__).resolve().parents[2] / "bin" / "ffmpeg"
_LOCAL_FFPROBE = Path(__file__).resolve().parents[2] / "bin" / "ffprobe"

# 画质优先：字幕烧录必须重编码，尽量少损源画质
_X264_PRESET = "medium"
_X264_CRF = "17"
_AUDIO_BITRATE = "192k"


@lru_cache(maxsize=1)
def _ffmpeg_bin() -> str:
    if _LOCAL_FFMPEG.exists():
        return str(_LOCAL_FFMPEG)
    return shutil.which("ffmpeg") or "ffmpeg"


@lru_cache(maxsize=1)
def _ffprobe_bin() -> str:
    if _LOCAL_FFPROBE.exists():
        return str(_LOCAL_FFPROBE)
    return shutil.which("ffprobe") or "ffprobe"


@lru_cache(maxsize=1)
def _has_libass() -> bool:
    try:
        r = subprocess.run(
            [_ffmpeg_bin(), "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        out = (r.stdout or "") + (r.stderr or "")
        return " subtitles " in out or "\nass " in out or " ass " in out
    except Exception:
        return False


def _probe_has_audio(video_path: Path) -> bool:
    try:
        r = subprocess.run(
            [
                _ffprobe_bin(), "-v", "error",
                "-select_streams", "a:0",
                "-show_entries", "stream=codec_type",
                "-of", "csv=p=0",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return "audio" in (r.stdout or "").lower()
    except Exception:
        return False


def _parse_fps(rate: Any) -> Optional[float]:
    if not rate or rate in ("0/0", "N/A"):
        return None
    try:
        if isinstance(rate, (int, float)):
            return float(rate) if float(rate) > 0 else None
        s = str(rate)
        if "/" in s:
            a, b = s.split("/", 1)
            den = float(b)
            if den == 0:
                return None
            val = float(a) / den
        else:
            val = float(s)
        if 5 <= val <= 120:
            return round(val, 3)
    except Exception:
        return None
    return None


def _probe_video_stream(video_path: Path) -> dict[str, Any]:
    """读取源视频宽高与帧率，用于保留清晰度。"""
    try:
        r = subprocess.run(
            [
                _ffprobe_bin(), "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate,avg_frame_rate",
                "-of", "json",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        data = json.loads(r.stdout or "{}")
        stream = (data.get("streams") or [{}])[0]
        w = int(stream.get("width") or 0)
        h = int(stream.get("height") or 0)
        fps = (
            _parse_fps(stream.get("avg_frame_rate"))
            or _parse_fps(stream.get("r_frame_rate"))
            or 30.0
        )
        return {"width": w, "height": h, "fps": fps}
    except Exception as e:
        logger.warning(f"probe video failed: {e}")
        return {"width": 0, "height": 0, "fps": 30.0}


def _even(n: int) -> int:
    """x264 要求宽高为偶数。"""
    return n if n % 2 == 0 else n - 1


def _output_geometry(source: Path) -> tuple[int, int, float]:
    """输出尺寸 = 源视频尺寸（保留清晰度）。探测失败时回退 1080x1920。"""
    info = _probe_video_stream(source)
    w, h, fps = int(info["width"]), int(info["height"]), float(info["fps"])
    if w < 320 or h < 320:
        logger.warning(f"源视频尺寸异常 {w}x{h}，回退 {FALLBACK_W}x{FALLBACK_H}")
        return FALLBACK_W, FALLBACK_H, 30.0
    w, h = _even(w), _even(h)
    logger.info(f"保留源视频画质: {w}x{h} @ {fps}fps")
    return w, h, fps


def _run(cmd: list[str], *, timeout: int, label: str, cwd: Optional[Path] = None) -> None:
    logger.info(f"{label}: {cmd[0]} ...")
    r = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=str(cwd) if cwd else None,
    )
    if r.returncode != 0:
        raise RuntimeError(f"{label}失败: {(r.stderr or r.stdout or '')[-1200:]}")


def _compose_sync(
    *,
    source_video: Path,
    cover_image: Path,
    subtitle_path: Optional[Path],
    output_path: Path,
    cover_seconds: float = COVER_INTRO_SECONDS,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _ffmpeg_bin()
    has_audio = _probe_has_audio(source_video)
    use_ass = bool(subtitle_path and subtitle_path.exists() and _has_libass())
    out_w, out_h, fps = _output_geometry(source_video)
    fit_vf = (
        f"scale={out_w}:{out_h}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2,"
        f"setsar=1,fps={fps}:round=near,format=yuv420p"
    )
    logger.info(
        f"Compose with {ffmpeg} libass={_has_libass()} subs={use_ass} "
        f"size={out_w}x{out_h} fps={fps} crf={_X264_CRF} preset={_X264_PRESET}"
    )

    with tempfile.TemporaryDirectory(prefix="compose_") as tmp:
        tmp_dir = Path(tmp)
        cover_clip = tmp_dir / "cover.mp4"
        main_clip = tmp_dir / "main.mp4"
        concat_list = tmp_dir / "list.txt"
        local_subs = tmp_dir / "subs.ass"

        # 1) 封面片头（与主视频同分辨率，避免拼接时二次缩放）
        _run(
            [
                ffmpeg, "-y",
                "-loop", "1", "-t", str(cover_seconds),
                "-i", str(cover_image),
                "-f", "lavfi", "-t", str(cover_seconds),
                "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-vf", fit_vf,
                "-c:v", "libx264", "-preset", _X264_PRESET, "-crf", _X264_CRF,
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", _AUDIO_BITRATE,
                "-shortest",
                str(cover_clip),
            ],
            timeout=120,
            label="封面片头",
        )

        # 2) 主视频 + 字幕烧录（保留源分辨率）
        vf_parts = [
            f"scale={out_w}:{out_h}:force_original_aspect_ratio=decrease:flags=lanczos",
            f"pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2",
            "setsar=1",
            f"fps={fps}:round=near",
            "format=yuv420p",
        ]
        cwd = None
        if use_ass and subtitle_path:
            content = subtitle_path.read_text(encoding="utf-8", errors="ignore")
            if subtitle_path.suffix.lower() == ".srt":
                local_subs = tmp_dir / "subs.srt"
                local_subs.write_text(content, encoding="utf-8")
                vf_parts.append("subtitles=subs.srt")
            else:
                local_subs.write_text(content, encoding="utf-8")
                vf_parts.append("ass=subs.ass")
            cwd = tmp_dir

        main_cmd = [
            ffmpeg, "-y",
            "-i", str(source_video.resolve()),
            "-vf", ",".join(vf_parts),
            "-c:v", "libx264", "-preset", _X264_PRESET, "-crf", _X264_CRF,
            "-pix_fmt", "yuv420p",
        ]
        if has_audio:
            main_cmd += [
                "-c:a", "aac", "-b:a", _AUDIO_BITRATE, "-ar", "44100", "-ac", "2",
            ]
        else:
            main_cmd += [
                "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:a", "aac", "-b:a", _AUDIO_BITRATE,
                "-shortest",
            ]
        main_cmd.append(str(main_clip))
        _run(main_cmd, timeout=900, label="字幕烧录", cwd=cwd)

        # 3) concat（同参数流可 copy，失败再重编码）
        concat_list.write_text(
            f"file '{cover_clip.resolve().as_posix()}'\n"
            f"file '{main_clip.resolve().as_posix()}'\n",
            encoding="utf-8",
        )
        try:
            _run(
                [
                    ffmpeg, "-y",
                    "-f", "concat", "-safe", "0",
                    "-i", str(concat_list),
                    "-c", "copy",
                    str(output_path),
                ],
                timeout=120,
                label="成品拼接",
            )
        except RuntimeError:
            _run(
                [
                    ffmpeg, "-y",
                    "-f", "concat", "-safe", "0",
                    "-i", str(concat_list),
                    "-c:v", "libx264", "-preset", _X264_PRESET, "-crf", _X264_CRF,
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", _AUDIO_BITRATE,
                    str(output_path),
                ],
                timeout=600,
                label="成品重编码拼接",
            )

    logger.info(f"Produced video: {output_path} ({output_path.stat().st_size} bytes)")
    return output_path


async def compose_produced_video(
    *,
    source_video: str,
    cover_image: str,
    subtitle_ass_path: Optional[str] = None,
    output_path: Optional[str] = None,
    video_id: Optional[int] = None,
) -> str:
    """生成成品：封面片头 + 烧录字幕主视频。返回成品绝对路径。"""
    src = Path(source_video)
    cover = Path(cover_image)
    if not src.exists():
        raise FileNotFoundError(f"源视频不存在: {src}")
    if not cover.exists():
        raise FileNotFoundError(f"封面图不存在: {cover}")

    PRODUCED_DIR.mkdir(parents=True, exist_ok=True)
    if output_path:
        out = Path(output_path)
    else:
        name = f"video_{video_id}.mp4" if video_id else f"{src.stem}_produced.mp4"
        out = PRODUCED_DIR / name

    sub = Path(subtitle_ass_path) if subtitle_ass_path else None
    return str(
        await asyncio.to_thread(
            _compose_sync,
            source_video=src,
            cover_image=cover,
            subtitle_path=sub if sub and sub.exists() else None,
            output_path=out,
        )
    )
