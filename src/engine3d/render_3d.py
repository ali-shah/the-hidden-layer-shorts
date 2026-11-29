"""
Continuous 3D Blender-Style Story Video Renderer Driver for The Hidden Layer.
Uses multi-process parallel headless Chrome WebGL2 rendering (2 workers across CPU cores)
to render a continuous 1-minute 3D PBR story in ~2 minutes, then stitches & encodes
to crisp 1080x1920 H.264 High Profile (CRF 18) muxed with our mastered audio track.
"""

import base64
import concurrent.futures
import functools
import http.server
import math
import os
import shutil
import socketserver
import subprocess
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ENGINE_DIR = Path(__file__).resolve().parent
FONT_BOLD_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


def _start_local_server(directory: Path) -> Tuple[socketserver.TCPServer, int]:
    handler = functools.partial(_QuietHandler, directory=str(directory))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def _find_chrome() -> Optional[str]:
    for cand in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(cand)
        if found:
            return found
    return None


def _hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    s = hex_str.lstrip("#")
    return tuple(int(s[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    if Path(FONT_BOLD_PATH).exists():
        return ImageFont.truetype(FONT_BOLD_PATH, size)
    return ImageFont.load_default()  # type: ignore[return-value]


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    words = text.split()
    lines, cur = [], []
    for w in words:
        trial = " ".join(cur + [w])
        if font.getbbox(trial)[2] <= max_w or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def _render_chunk_worker(
    worker_id: int,
    port: int,
    init_payload: Dict[str, Any],
    start_frame: int,
    end_frame: int,
    fps: int,
    chunk_mp4: Path,
    climax_frame_idx: int,
    climax_out: Path,
) -> Path:
    """Render frames [start_frame, end_frame) in a dedicated headless Chrome WebGL2 worker."""
    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "-r",
        str(fps),
        "-i",
        "-",
        "-vf",
        "scale=1080:1920:flags=lanczos",
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        str(chunk_mp4),
    ]
    proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None

    chrome_exe = _find_chrome()
    launch_kwargs: Dict[str, Any] = {
        "args": [
            "--use-gl=angle",
            "--use-angle=swiftshader",
            "--enable-webgl",
            "--ignore-gpu-blocklist",
            "--no-sandbox",
        ]
    }
    if chrome_exe:
        launch_kwargs["executable_path"] = chrome_exe

    chunk_len = end_frame - start_frame
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kwargs)
            page = browser.new_page(viewport={"width": 720, "height": 1280})
            page.goto(f"http://127.0.0.1:{port}/renderer.html", wait_until="load")
            page.wait_for_function("window.__ENGINE_READY__ === true", timeout=20000)
            page.evaluate("(d) => window.initStory(d)", init_payload)

            for offset, f_idx in enumerate(range(start_frame, end_frame)):
                t = f_idx / fps
                data_url = page.evaluate("(ts) => window.renderFrameDataURL(ts)", t)
                jpg = base64.b64decode(data_url.split(",", 1)[1])
                proc.stdin.write(jpg)
                if f_idx == climax_frame_idx:
                    climax_out.write_bytes(jpg)
                if offset > 0 and offset % 120 == 0:
                    pct = (offset / max(1, chunk_len)) * 100.0
                    print(f"    [3D worker {worker_id}] {offset}/{chunk_len} frames ({pct:.0f}%)", flush=True)

            browser.close()
    finally:
        proc.stdin.close()

    stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"Worker {worker_id} FFmpeg failed (code {ret}): {stderr_out[-400:]}")
    return chunk_mp4


def render_3d_story_video(
    topic: Dict[str, Any],
    timed_beats: List[Dict[str, Any]],
    word_timings: List[Dict[str, Any]],
    master_audio_path: Path,
    total_duration: float,
    output_mp4: Path,
    thumb_dir: Path,
    fps: int = 24,
) -> Tuple[Path, Path, Path]:
    """
    Render a continuous 1080x1920 3D Blender-style animated story Short using
    parallel Chrome WebGL2 workers, stitch seamlessly, mux mastered audio, and
    generate 9:16 + 16:9 thumbnails directly from the 3D climax shot.
    """
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    thumb_dir.mkdir(parents=True, exist_ok=True)
    chunks_dir = thumb_dir / "work" / "chunks3d"
    chunks_dir.mkdir(parents=True, exist_ok=True)

    server, port = _start_local_server(ENGINE_DIR)
    total_frames = int(math.ceil(total_duration * fps))
    climax_frame_idx = int(total_frames * 0.68)
    raw_climax = chunks_dir / "climax_raw.jpg"

    init_payload = {
        "topic": topic,
        "timed_beats": timed_beats,
        "word_timings": word_timings,
        "total_duration": total_duration,
    }

    workers = 1 if (os.cpu_count() or 2) <= 2 else 2
    step = math.ceil(total_frames / workers)
    ranges = [
        (i, i * step, min(total_frames, (i + 1) * step))
        for i in range(workers)
        if i * step < total_frames
    ]

    chunk_files: List[Path] = []
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [
                pool.submit(
                    _render_chunk_worker,
                    wid,
                    port,
                    init_payload,
                    s_f,
                    e_f,
                    fps,
                    chunks_dir / f"part_{wid:02d}.mp4",
                    climax_frame_idx,
                    raw_climax,
                )
                for wid, s_f, e_f in ranges
            ]
            chunk_files = [f.result() for f in futs]
    finally:
        server.shutdown()

    # Seamlessly concat lossless video parts + mux with mastered 48kHz audio
    concat_txt = chunks_dir / "parts.txt"
    concat_txt.write_text("\n".join(f"file '{cf.resolve()}'" for cf in chunk_files) + "\n", encoding="utf-8")

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-i",
            str(master_audio_path),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(output_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    t9, t16 = _build_thumbnails_from_3d(topic, raw_climax, thumb_dir)
    raw_climax.unlink(missing_ok=True)
    return output_mp4, t9, t16


def _build_thumbnails_from_3d(
    topic: Dict[str, Any],
    climax_jpg: Path,
    out_dir: Path,
) -> Tuple[Path, Path]:
    accent = _hex_to_rgb(topic.get("accent_color", "#FFB020"))
    secondary = _hex_to_rgb(topic.get("secondary_color", "#38BDF8"))
    headline = topic.get("thumbnail_headline", topic["title"]).upper()

    base = Image.open(climax_jpg).convert("RGB") if climax_jpg.exists() else Image.new("RGB", (720, 1280), (6, 11, 24))

    # 9:16 Thumbnail
    t9 = base.resize((1080, 1920), Image.Resampling.LANCZOS)
    d9 = ImageDraw.Draw(t9)
    f_big = _load_font(86)
    lines = _wrap_text(headline, f_big, 960)
    y = 220
    for idx, line in enumerate(lines):
        lw = f_big.getbbox(line)[2]
        col = accent if idx == len(lines) - 1 else (255, 255, 255)
        d9.text(((1080 - lw) // 2, y), line, font=f_big, fill=col, stroke_width=8, stroke_fill=(5, 9, 20))
        y += 100
    thumb_9x16 = out_dir / "thumbnail_9x16.jpg"
    t9.save(thumb_9x16, quality=94)

    # 16:9 Thumbnail
    t16 = Image.new("RGB", (1280, 720), (6, 11, 24))
    d16 = ImageDraw.Draw(t16)
    crop_h = int(base.height * 0.62)
    top = (base.height - crop_h) // 2
    right_art = base.crop((0, top, base.width, top + crop_h)).resize((580, 640), Image.Resampling.LANCZOS)
    t16.paste(right_art, (660, 40))
    d16.rounded_rectangle([656, 36, 1244, 684], radius=24, outline=secondary, width=4)

    f_badge = _load_font(28)
    d16.rounded_rectangle([58, 68, 410, 122], radius=22, fill=accent)
    d16.text((84, 79), "THE HIDDEN LAYER", font=f_badge, fill=(6, 11, 24))

    f_t16 = _load_font(74)
    lines16 = _wrap_text(headline, f_t16, 560)
    y16 = 200
    for idx, line in enumerate(lines16):
        col = accent if idx == len(lines16) - 1 else (255, 255, 255)
        d16.text((58, y16), line, font=f_t16, fill=col, stroke_width=6, stroke_fill=(5, 9, 20))
        y16 += 90
    thumb_16x9 = out_dir / "thumbnail_16x9.jpg"
    t16.save(thumb_16x9, quality=94)
    return thumb_9x16, thumb_16x9
