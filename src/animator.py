"""
Full-bleed 9:16 Cinema & B-Roll Short Renderer for The Hidden Layer
(Modeled directly on @WatchTheWhySide's 3D cutaway & documentary Shorts).

Key features:
- 100% edge-to-edge full-screen 1080x1920 B-roll & 3D cutaway scenes (cuts every 4-7s)
- Distinct cinema camera choreography per beat + smooth 0.30s cross-dissolve transitions
- Live animated physics overlays (airflow streams, pressure arrows, sound waves, magnetic meters)
- Exact millisecond WordBoundary kinetic captions (zero audio/caption drift)
- Dual-aspect (9:16 + 16:9) high-CTR thumbnails
"""

import math
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from broll_engine import BeatVisualSource
from motion_overlays import draw_beat_motion_overlay

WIDTH, HEIGHT = 1080, 1920
FPS = 30
BG_COLOR = (11, 16, 32)
GRID_COLOR = (22, 34, 62)

_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
FONT_BOLD_CANDIDATES = [
    str(_FONTS_DIR / "DejaVuSans-Bold.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/arialbd.ttf",
]
FONT_REG_CANDIDATES = [
    str(_FONTS_DIR / "DejaVuSans.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/arial.ttf",
]


def hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    s = hex_str.lstrip("#")
    return tuple(int(s[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = FONT_BOLD_CANDIDATES if bold else FONT_REG_CANDIDATES
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()  # type: ignore[return-value]


def wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur: List[str] = []
    for w in words:
        trial = " ".join(cur + [w])
        bbox = font.getbbox(trial)
        if bbox[2] - bbox[0] <= max_width or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def _build_caption_phrases(
    word_timings: List[Dict[str, Any]],
    max_words: int = 3,
    max_chars: int = 21,
) -> List[Dict[str, Any]]:
    """Group exact WordBoundary events into punchy 2-3 word caption cards."""
    phrases: List[Dict[str, Any]] = []
    buf: List[Dict[str, Any]] = []

    def flush() -> None:
        if not buf:
            return
        phrases.append(
            {
                "words": list(buf),
                "start": buf[0]["start"],
                "end": buf[-1]["end"],
                "beat_index": buf[0]["beat_index"],
            }
        )
        buf.clear()

    for w in word_timings:
        if buf:
            prev = buf[-1]
            trial_len = sum(len(x["word"]) for x in buf) + len(buf) + len(w["word"])
            if (
                w["beat_index"] != prev["beat_index"]
                or (w["start"] - prev["end"]) > 0.45
                or len(buf) >= max_words
                or trial_len > max_chars
            ):
                flush()
        buf.append(w)
        if w["word"].endswith((".", "?", "!")):
            flush()
    flush()

    for i in range(len(phrases) - 1):
        cur_p = phrases[i]
        nxt_p = phrases[i + 1]
        if cur_p["beat_index"] == nxt_p["beat_index"]:
            gap = nxt_p["start"] - cur_p["end"]
            if 0 < gap < 0.35:
                cur_p["end"] = nxt_p["start"]
        else:
            cur_p["end"] = min(nxt_p["start"], cur_p["end"] + 0.16)

    if phrases:
        phrases[-1]["end"] += 0.35
    return phrases


def _build_cinematic_scrim() -> Image.Image:
    """
    Precompute full-bleed top & bottom cinematic gradient vignette (RGBA)
    so full-screen 3D/B-roll art stays vibrant in the center while top HUD
    and lower-third captions pop cleanly with high contrast.
    """
    alpha = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)
    # Soft top fade (0..310px)
    top_h = 310
    top_grad = np.linspace(195, 0, top_h, dtype=np.float32) ** 1.0
    alpha[:top_h, :] = top_grad.astype(np.uint8)[:, None]
    # Soft bottom fade (1180..1920px) for razor-sharp floating captions
    bot_start = 1180
    bot_h = HEIGHT - bot_start
    bot_grad = (np.linspace(0.0, 1.0, bot_h, dtype=np.float32) ** 1.25) * 230.0
    alpha[bot_start:, :] = bot_grad.astype(np.uint8)[:, None]

    rgba = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    rgba[:, :, 0] = 6
    rgba[:, :, 1] = 10
    rgba[:, :, 2] = 20
    rgba[:, :, 3] = alpha
    return Image.fromarray(rgba, mode="RGBA")


class _VideoClipReader:
    """Lazily streams 1080x1920 RGB frames from a normalized MP4 clip on disk (~6 MB RAM)."""

    def __init__(self, video_path: Path) -> None:
        self.video_path = video_path
        self.frame_bytes = WIDTH * HEIGHT * 3
        self.last_frame: Optional[Image.Image] = None
        self.proc = subprocess.Popen(
            [
                "ffmpeg",
                "-stream_loop",
                "-1",
                "-i",
                str(video_path),
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )

    def next_frame(self) -> Image.Image:
        assert self.proc.stdout is not None
        raw = self.proc.stdout.read(self.frame_bytes)
        if len(raw) == self.frame_bytes:
            self.last_frame = Image.frombytes("RGB", (WIDTH, HEIGHT), raw)
            return self.last_frame
        if self.last_frame is not None:
            return self.last_frame
        return Image.new("RGB", (WIDTH, HEIGHT), BG_COLOR)

    def close(self) -> None:
        try:
            if self.proc.stdout:
                self.proc.stdout.close()
            self.proc.terminate()
            self.proc.wait(timeout=2)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass


def _render_scene_frame(
    source: BeatVisualSource,
    beat_idx: int,
    beat_local_t: float,
    beat_prog: float,
    t: float,
    accent: Tuple[int, int, int],
    secondary: Tuple[int, int, int],
    readers: Dict[int, _VideoClipReader],
) -> Image.Image:
    """Render a full-bleed 1080x1920 cinema frame for one beat with dynamic motion."""
    if source.kind == "video" and source.video_path is not None:
        if beat_idx not in readers:
            readers[beat_idx] = _VideoClipReader(source.video_path)
        return readers[beat_idx].next_frame().copy()

    if source.kind == "image" and source.image is not None:
        img = source.image
        iw, ih = img.size
        target_ratio = WIDTH / HEIGHT
        img_ratio = iw / ih

        # 4 distinct cinema camera moves rotating across beats so every cut feels fresh
        move_type = beat_idx % 4
        # Subtle punch-in settling on beat cut
        cut_punch = 0.035 * math.exp(-beat_prog * 8.0)

        if move_type == 0:
            # Dramatic slow push-in
            zoom = 1.03 + 0.13 * beat_prog + cut_punch
            pan_x = 0.50 + 0.02 * math.sin(beat_prog * math.pi)
            pan_y = 0.49
        elif move_type == 1:
            # Pull-out reveal with slight rightward drift
            zoom = 1.16 - 0.11 * beat_prog + cut_punch
            pan_x = 0.47 + 0.06 * beat_prog
            pan_y = 0.50
        elif move_type == 2:
            # Macro diagonal glide upward
            zoom = 1.08 + 0.08 * beat_prog + cut_punch
            pan_x = 0.53 - 0.06 * beat_prog
            pan_y = 0.53 - 0.06 * beat_prog
        else:
            # Smooth center zoom + gentle tilt down
            zoom = 1.05 + 0.11 * beat_prog + cut_punch
            pan_x = 0.50
            pan_y = 0.46 + 0.07 * beat_prog

        if img_ratio > target_ratio:
            crop_h = ih / zoom
            crop_w = crop_h * target_ratio
        else:
            crop_w = iw / zoom
            crop_h = crop_w / target_ratio

        cx = max(crop_w / 2, min(iw - crop_w / 2, iw * pan_x))
        cy = max(crop_h / 2, min(ih - crop_h / 2, ih * pan_y))

        box = (
            int(cx - crop_w / 2),
            int(cy - crop_h / 2),
            int(cx + crop_w / 2),
            int(cy + crop_h / 2),
        )
        return img.crop(box).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)

    # Rich full-bleed procedural dark blueprint fallback (if no photo/video available)
    canvas = Image.new("RGB", (WIDTH, HEIGHT), BG_COLOR)
    cd = ImageDraw.Draw(canvas)
    scroll = int(t * 24) % 64
    for gx in range(-64, WIDTH + 64, 64):
        cd.line([(gx + scroll, 0), (gx + scroll, HEIGHT)], fill=GRID_COLOR, width=1)
    for gy in range(-64, HEIGHT + 64, 64):
        cd.line([(0, gy + scroll), (WIDTH, gy + scroll)], fill=GRID_COLOR, width=1)
    cx, cy = WIDTH // 2, HEIGHT // 2 - 80
    for r_i in range(5):
        rad = 110 + r_i * 95 + int(16 * math.sin(t * 2.2 + r_i))
        col = secondary if r_i % 2 == 0 else accent
        cd.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=col, width=3)
    return canvas


def _make_rounded_mask(w: int, h: int, radius: int) -> Image.Image:
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    return mask


def render_short_video(
    topic: Dict[str, Any],
    timed_beats: List[Dict[str, Any]],
    word_timings: List[Dict[str, Any]],
    beat_visuals: List[BeatVisualSource],
    master_audio_path: Path,
    total_duration: float,
    output_mp4: Path,
    root_dir: Path,
    voice_wav_path: Optional[Path] = None,
) -> Path:
    """Render a full-bleed 1080x1920 30fps multi-scene Short with exact word-synced captions."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    accent = hex_to_rgb(topic.get("accent_color", "#FFB020"))
    secondary = hex_to_rgb(topic.get("secondary_color", "#38BDF8"))

    phrases = _build_caption_phrases(word_timings, max_words=3, max_chars=21)
    scrim_rgba = _build_cinematic_scrim()

    # Typography
    f_step = load_font(26, bold=True)
    f_label = load_font(30, bold=True)
    f_hook = load_font(54, bold=True)
    f_caption = load_font(74, bold=True)
    f_metric_big = load_font(52, bold=True)
    f_metric_sub = load_font(26, bold=True)
    f_small = load_font(24, bold=False)

    total_frames = int(math.ceil(total_duration * FPS))
    transition_sec = 0.28

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(master_audio_path),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "19",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]

    proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None

    phrase_cursor = 0
    readers: Dict[int, _VideoClipReader] = {}

    try:
        for frame_idx in range(total_frames):
            t = frame_idx / FPS
            overall_prog = min(1.0, t / max(0.01, total_duration))

            # Locate current active beat
            active_beat = timed_beats[0]
            for b in timed_beats:
                if t >= b["start"]:
                    active_beat = b
                else:
                    break

            b_idx = active_beat["index"]
            b_local_t = max(0.0, t - active_beat["start"])
            b_prog = max(0.0, min(1.0, b_local_t / max(0.01, active_beat["duration"])))

            # Close video readers from older beats (>1 beat behind) to keep RAM tiny
            for old_idx in list(readers.keys()):
                if old_idx < b_idx - 1:
                    readers.pop(old_idx).close()

            # Render full-bleed current scene
            frame = _render_scene_frame(
                source=beat_visuals[b_idx],
                beat_idx=b_idx,
                beat_local_t=b_local_t,
                beat_prog=b_prog,
                t=t,
                accent=accent,
                secondary=secondary,
                readers=readers,
            )

            # Smooth cinematic cross-dissolve from previous beat at scene cuts
            if b_idx > 0 and b_local_t < transition_sec:
                prev_b = timed_beats[b_idx - 1]
                prev_local_t = max(0.0, t - prev_b["start"])
                prev_frame = _render_scene_frame(
                    source=beat_visuals[b_idx - 1],
                    beat_idx=b_idx - 1,
                    beat_local_t=prev_local_t,
                    beat_prog=1.0,
                    t=t,
                    accent=accent,
                    secondary=secondary,
                    readers=readers,
                )
                blend = b_local_t / transition_sec
                blend = blend * blend * (3.0 - 2.0 * blend)
                frame = Image.blend(prev_frame, frame, blend)

            # Apply live animated physics overlay (for AI cinema clips from Omni/Veo, keep ONLY the clean telemetry badge!)
            is_ai_cinema = beat_visuals[b_idx].source_label.startswith(("omni:", "veo:", "flow:"))
            overlay_beat = {**active_beat, "diagram": ""} if is_ai_cinema else active_beat
            frame = draw_beat_motion_overlay(
                frame=frame,
                beat=overlay_beat,
                beat_prog=b_prog,
                t=t,
                accent=accent,
                secondary=secondary,
                f_metric_big=f_metric_big,
                f_metric_sub=f_metric_sub,
            )

            # Apply sleek cinematic top/bottom vignette scrim
            frame = Image.alpha_composite(frame.convert("RGBA"), scrim_rgba).convert("RGB")
            draw = ImageDraw.Draw(frame)

            # Minimalist Top Chapter Pill (clean editorial look like @WatchTheWhySide)
            step_txt = f"{b_idx + 1:02d}/{len(timed_beats):02d}"
            label_txt = active_beat.get("label", "").upper()
            pill_txt = f"{step_txt}  •  {label_txt}"
            pb = f_label.getbbox(pill_txt)
            pw = pb[2] - pb[0]
            px = (WIDTH - pw) // 2
            draw.rounded_rectangle(
                [px - 28, 128, px + pw + 28, 184],
                radius=28,
                fill=(10, 15, 28),
                outline=accent,
                width=2,
            )
            draw.text((px, 138), pill_txt, font=f_label, fill=(248, 250, 252))

            # Punchy Opening Title Hook Card (first 2.5s only, smooth fade out)
            if t < 2.5:
                hook_alpha = 1.0 if t < 2.0 else max(0.0, (2.5 - t) / 0.5)
                if hook_alpha > 0.05:
                    hook_lines = wrap_text(topic["title"].upper(), f_hook, WIDTH - 140)
                    ho = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
                    hd = ImageDraw.Draw(ho)
                    bh = 44 + len(hook_lines) * 68
                    by = 340
                    hd.rounded_rectangle(
                        [66, by, WIDTH - 66, by + bh],
                        radius=26,
                        fill=(8, 12, 24, int(195 * hook_alpha)),
                        outline=(*accent, int(235 * hook_alpha)),
                        width=3,
                    )
                    ty = by + 22
                    for idx_l, hl in enumerate(hook_lines):
                        hb = f_hook.getbbox(hl)
                        hw = hb[2] - hb[0]
                        col = accent if idx_l == len(hook_lines) - 1 else (255, 255, 255)
                        hd.text(
                            ((WIDTH - hw) // 2, ty),
                            hl,
                            font=f_hook,
                            fill=(*col, int(255 * hook_alpha)),
                            stroke_width=4,
                            stroke_fill=(0, 0, 0, int(230 * hook_alpha)),
                        )
                        ty += 68
                    frame = Image.alpha_composite(frame.convert("RGBA"), ho).convert("RGB")
                    draw = ImageDraw.Draw(frame)

            # === EXACT MILLISECOND WORD-SYNCED FLOATING CAPTIONS ===
            while phrase_cursor < len(phrases) - 1 and t > phrases[phrase_cursor]["end"]:
                phrase_cursor += 1

            active_phrase = None
            if phrases:
                cand = phrases[phrase_cursor]
                if cand["start"] - 0.04 <= t <= cand["end"] + 0.05:
                    active_phrase = cand

            if active_phrase is not None:
                p_words = active_phrase["words"]
                active_wi = 0
                for wi, wobj in enumerate(p_words):
                    if t >= wobj["start"] - 0.02:
                        active_wi = wi

                lines_words: List[List[Tuple[int, str]]] = []
                cur_line: List[Tuple[int, str]] = []
                cur_w = 0
                space_w = f_caption.getbbox(" ")[2]
                for wi, wobj in enumerate(p_words):
                    wtxt = wobj["word"]
                    ww = f_caption.getbbox(wtxt)[2]
                    if cur_line and cur_w + space_w + ww > WIDTH - 120:
                        lines_words.append(cur_line)
                        cur_line = [(wi, wtxt)]
                        cur_w = ww
                    else:
                        cur_line.append((wi, wtxt))
                        cur_w += (space_w if len(cur_line) > 1 else 0) + ww
                if cur_line:
                    lines_words.append(cur_line)

                cap_y = 1410 if len(lines_words) == 1 else 1365
                for lw_items in lines_words:
                    full_line = " ".join(w for _, w in lw_items)
                    line_w = f_caption.getbbox(full_line)[2]
                    x_cursor = (WIDTH - line_w) // 2
                    for wi, wtxt in lw_items:
                        is_active = wi == active_wi
                        is_spoken = wi < active_wi
                        fill_col = accent if is_active else ((255, 255, 255) if is_spoken else (226, 232, 240))
                        # Soft drop shadow + crisp thick stroke for 100% mobile legibility over bright B-roll
                        draw.text(
                            (x_cursor + 4, cap_y + 5),
                            wtxt,
                            font=f_caption,
                            fill=(0, 0, 0),
                            stroke_width=8,
                            stroke_fill=(0, 0, 0),
                        )
                        draw.text(
                            (x_cursor, cap_y),
                            wtxt,
                            font=f_caption,
                            fill=fill_col,
                            stroke_width=7,
                            stroke_fill=(6, 10, 20),
                        )
                        x_cursor += f_caption.getbbox(wtxt + " ")[2]
                    cap_y += 96

            # Ultra-sleek bottom progress hairline + subtle watermark above YouTube Shorts UI
            prog_y = 1710
            draw.rounded_rectangle([80, prog_y, WIDTH - 80, prog_y + 8], radius=4, fill=(45, 58, 84))
            fill_w = max(12, int((WIDTH - 160) * overall_prog))
            draw.rounded_rectangle([80, prog_y, 80 + fill_w, prog_y + 8], radius=4, fill=accent)

            wm_txt = "@TheHiddenLayer"
            wb = f_small.getbbox(wm_txt)
            draw.text(((WIDTH - (wb[2] - wb[0])) // 2, prog_y + 22), wm_txt, font=f_small, fill=(180, 195, 215))

            proc.stdin.write(np.asarray(frame, dtype=np.uint8).tobytes())
    finally:
        for rdr in readers.values():
            rdr.close()
        proc.stdin.close()

    stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg render failed (code {ret}): {stderr_out[-600:]}")

    return output_mp4


def generate_thumbnails(
    topic: Dict[str, Any],
    out_dir: Path,
    root_dir: Path,
) -> Tuple[Path, Path]:
    """Generate both 9:16 Shorts cover thumbnail and 16:9 high-CTR thumbnail."""
    out_dir.mkdir(parents=True, exist_ok=True)
    accent = hex_to_rgb(topic.get("accent_color", "#FFB020"))
    secondary = hex_to_rgb(topic.get("secondary_color", "#38BDF8"))
    headline = topic.get("thumbnail_headline", topic["title"]).upper()

    # Prefer the most dramatic 3D cutaway scene if available
    hero_img: Optional[Image.Image] = None
    broll_cover = root_dir / "assets" / "broll" / topic["id"] / "beat_05.jpg"
    hero_rel = topic.get("hero_image", "")
    if broll_cover.exists():
        hero_img = Image.open(broll_cover).convert("RGB")
    elif hero_rel and (root_dir / hero_rel).exists():
        hero_img = Image.open(root_dir / hero_rel).convert("RGB")

    # 1) 9:16 Shorts Cover
    t9 = Image.new("RGB", (1080, 1920), BG_COLOR)
    if hero_img:
        t9 = hero_img.resize((1080, 1920), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for dy in range(520):
        alpha = int(215 * (1.0 - dy / 520))
        od.line([(0, dy), (1080, dy)], fill=(8, 12, 24, alpha))
    t9 = Image.alpha_composite(t9.convert("RGBA"), overlay).convert("RGB")
    d9 = ImageDraw.Draw(t9)
    f_big = load_font(86, bold=True)
    lines = wrap_text(headline, f_big, 960)
    y = 140
    for idx, line in enumerate(lines):
        lb = f_big.getbbox(line)
        lw = lb[2] - lb[0]
        col = accent if idx == len(lines) - 1 else (255, 255, 255)
        d9.text(((1080 - lw) // 2, y), line, font=f_big, fill=col, stroke_width=8, stroke_fill=(6, 10, 20))
        y += 100
    shorts_thumb = out_dir / "thumbnail_9x16.jpg"
    t9.save(shorts_thumb, quality=94)

    # 2) 16:9 Thumbnail
    t16 = Image.new("RGB", (1280, 720), BG_COLOR)
    d16 = ImageDraw.Draw(t16)
    for gx in range(0, 1280, 48):
        d16.line([(gx, 0), (gx, 720)], fill=GRID_COLOR, width=1)
    for gy in range(0, 720, 48):
        d16.line([(0, gy), (1280, gy)], fill=GRID_COLOR, width=1)
    if hero_img:
        crop_h = int(hero_img.height * 0.72)
        top = (hero_img.height - crop_h) // 2
        right_art = hero_img.crop((0, top, hero_img.width, top + crop_h)).resize((560, 640), Image.Resampling.LANCZOS)
        t16.paste(right_art, (680, 40), _make_rounded_mask(560, 640, 28))
        d16.rounded_rectangle([676, 36, 1244, 684], radius=32, outline=secondary, width=4)

    f_badge = load_font(30, bold=True)
    d16.rounded_rectangle([64, 70, 420, 126], radius=24, fill=accent)
    d16.text((90, 81), "THE HIDDEN LAYER", font=f_badge, fill=(11, 16, 32))

    f_t16 = load_font(76, bold=True)
    lines16 = wrap_text(headline, f_t16, 560)
    y16 = 200
    for idx, line in enumerate(lines16):
        col = accent if idx == len(lines16) - 1 else (255, 255, 255)
        d16.text((64, y16), line, font=f_t16, fill=col, stroke_width=6, stroke_fill=(6, 10, 22))
        y16 += 92

    landscape_thumb = out_dir / "thumbnail_16x9.jpg"
    t16.save(landscape_thumb, quality=94)

    return shorts_thumb, landscape_thumb
