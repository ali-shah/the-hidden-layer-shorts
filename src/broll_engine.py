"""
Curated Motion Video B-Roll & 3D Cutaway Engine for The Hidden Layer (Low-RAM).
Visual priority per beat:
  1. Local curated video clip (assets/broll/<topic_id>/beat_XX.{mp4,webm})
  2. Pexels HD portrait stock video API (when PEXELS_API_KEY is configured)
  3. Pixabay HD stock video API (when PIXABAY_API_KEY is configured)
  4. Bespoke 3D Blender/UE5-style cutaway art (assets/broll/<topic_id>/beat_XX.jpg)
     — ideal for internal engineering cutaways no stock camera can film
  5. Verified real-world Wikimedia Commons video clip (strictly quality-gated for
     brightness/contrast so black frames are automatically rejected)
"""

import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import numpy as np
import requests
from PIL import Image

WIDTH, HEIGHT = 1080, 1920
USER_AGENT = "TheHiddenLayerShortsBot/1.0 (https://github.com/the-hidden-layer)"


class BeatVisualSource:
    """References a normalized 1080x1920 video clip on disk (or fallback image)."""

    def __init__(
        self,
        kind: str,
        image: Optional[Image.Image] = None,
        video_path: Optional[Path] = None,
        source_label: str = "procedural",
    ) -> None:
        self.kind = kind  # "video", "image", or "procedural"
        self.image = image
        self.video_path = video_path
        self.source_label = source_label


def _probe_video_duration(video_path: Path) -> float:
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return float(out)
    except Exception:
        return 0.0


def _passes_visual_quality_gate(mp4_path: Path) -> bool:
    """Reject black, blank, or corrupted video clips by sampling 2 frames."""
    try:
        for seek in ("1.0", "3.0"):
            raw = subprocess.check_output(
                [
                    "ffmpeg",
                    "-ss",
                    seek,
                    "-i",
                    str(mp4_path),
                    "-vframes",
                    "1",
                    "-f",
                    "rawvideo",
                    "-pix_fmt",
                    "rgb24",
                    "-",
                ],
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
            if len(raw) < WIDTH * HEIGHT * 3:
                return False
            arr = np.frombuffer(raw, dtype=np.uint8)
            if float(arr.mean()) < 18.0 or float(arr.std()) < 14.0:
                return False
        return True
    except Exception:
        return False


def _normalize_video_clip(
    raw_video: Path,
    out_mp4: Path,
    duration_sec: float,
    fps: int = 30,
    preserve_story_span: bool = False,
) -> Optional[Path]:
    """Transcode & center-crop any raw video clip into a 1080x1920 30fps MP4 on disk."""
    clip_dur = _probe_video_duration(raw_video)
    if preserve_story_span and clip_dur > 0.5:
        # Smoothly stretch/fit the entire first_frame -> last_frame transition across the exact beat duration
        # (never loop back to frame 0, which would break chained story continuity!)
        pts_factor = max(0.5, min(3.0, duration_sec / clip_dur))
        vf = (
            f"setpts={pts_factor:.5f}*PTS,"
            f"framerate=fps={fps}:interp_start=0:interp_end=255:scene=100,"
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={WIDTH}:{HEIGHT},"
            "eq=contrast=1.03:saturation=1.04:brightness=-0.01,"
            "tpad=stop_mode=clone:stop_duration=0.6"
        )
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(raw_video),
            "-t",
            f"{duration_sec + 0.5:.2f}",
            "-vf",
            vf,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            str(out_mp4),
        ]
    else:
        seek_sec = 2.0 if clip_dur > (duration_sec + 4.0) else 0.0
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            f"{seek_sec:.2f}",
            "-stream_loop",
            "-1",
            "-i",
            str(raw_video),
            "-t",
            f"{duration_sec + 0.5:.2f}",
            "-vf",
            (
                f"fps={fps},"
                f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop={WIDTH}:{HEIGHT},"
                "eq=contrast=1.08:saturation=1.08:brightness=-0.04"
            ),
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            str(out_mp4),
        ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        if out_mp4.exists() and out_mp4.stat().st_size > 20_000 and _passes_visual_quality_gate(out_mp4):
            return out_mp4
    except Exception:
        pass
    out_mp4.unlink(missing_ok=True)
    return None


def _fetch_pexels_video(query: str, cache_path: Path, used_urls: Set[str]) -> Optional[Path]:
    api_key = os.getenv("PEXELS_API_KEY", "").strip()
    if not api_key or not query:
        return None
    try:
        resp = requests.get(
            "https://api.pexels.com/videos/search",
            headers={"Authorization": api_key, "User-Agent": USER_AGENT},
            params={"query": query, "orientation": "portrait", "per_page": 8, "size": "medium"},
            timeout=15,
        )
        resp.raise_for_status()
        for v in resp.json().get("videos", []):
            files = sorted(
                v.get("video_files", []),
                key=lambda f: abs((f.get("height") or 0) - 1920),
            )
            for vf in files:
                link = vf.get("link")
                if link and link not in used_urls and vf.get("file_type") == "video/mp4":
                    r = requests.get(link, timeout=30)
                    r.raise_for_status()
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    cache_path.write_bytes(r.content)
                    used_urls.add(link)
                    return cache_path
    except Exception as exc:
        print(f"[broll] Pexels video skipped for '{query}': {exc}", flush=True)
    return None


def _fetch_pixabay_video(query: str, cache_path: Path, used_urls: Set[str]) -> Optional[Path]:
    api_key = os.getenv("PIXABAY_API_KEY", "").strip()
    if not api_key or not query:
        return None
    try:
        resp = requests.get(
            "https://pixabay.com/api/videos/",
            headers={"User-Agent": USER_AGENT},
            params={"key": api_key, "q": query, "per_page": 8, "safesearch": "true"},
            timeout=15,
        )
        resp.raise_for_status()
        for hit in resp.json().get("hits", []):
            vids = hit.get("videos", {})
            chosen = vids.get("medium") or vids.get("large") or vids.get("small")
            link = chosen.get("url") if chosen else None
            if link and link not in used_urls:
                r = requests.get(link, timeout=30)
                r.raise_for_status()
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_bytes(r.content)
                used_urls.add(link)
                return cache_path
    except Exception as exc:
        print(f"[broll] Pixabay video skipped for '{query}': {exc}", flush=True)
    return None


def _fetch_wikimedia_video(query: str, cache_path: Path, used_urls: Set[str]) -> Optional[Path]:
    if not query:
        return None
    try:
        resp = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            headers={"User-Agent": USER_AGENT},
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": f"{query} filetype:video",
                "gsrnamespace": 6,
                "gsrlimit": 10,
                "prop": "imageinfo",
                "iiprop": "url|size|mime|duration",
                "format": "json",
            },
            timeout=12,
        )
        resp.raise_for_status()
        pages = resp.json().get("query", {}).get("pages", {})
        candidates = []
        for page in pages.values():
            title_l = page.get("title", "").lower()
            # Filter out weather maps, data charts, and lectures
            if any(bad in title_l for bad in ("map", "carbon", "chart", "lecture", "graph", "noaa", "satellite")):
                continue
            infos = page.get("imageinfo", [])
            if not infos:
                continue
            info = infos[0]
            mime = info.get("mime", "")
            url = info.get("url", "")
            size = info.get("size", 0)
            w = info.get("width", 0)
            h = info.get("height", 0)
            dur = float(info.get("duration") or 0.0)
            if (
                url
                and url not in used_urls
                and mime in ("video/webm", "video/mp4", "application/ogg")
                and max(w, h) >= 640
                and 150_000 <= size <= 22_000_000
                and dur >= 3.0
            ):
                score = (1000 if h >= w else 0) + min(w, 1920) - (size / 500_000)
                candidates.append((score, url, mime))

        candidates.sort(key=lambda x: x[0], reverse=True)
        for _, url, mime in candidates[:3]:
            ext = ".mp4" if "mp4" in mime else (".webm" if "webm" in mime else ".ogv")
            out_file = cache_path.with_suffix(ext)
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=25)
            if r.status_code == 200 and len(r.content) > 100_000:
                out_file.parent.mkdir(parents=True, exist_ok=True)
                out_file.write_bytes(r.content)
                used_urls.add(url)
                return out_file
    except Exception as exc:
        print(f"[broll] Wikimedia video skipped for '{query}': {exc}", flush=True)
    return None


def resolve_beat_visuals(
    topic: Dict[str, Any],
    timed_beats: List[Dict[str, Any]],
    root_dir: Path,
    work_dir: Path,
    fps: int = 30,
    video_engine: str = "auto",
) -> List[BeatVisualSource]:
    """
    Resolve high-quality motion video B-roll (Gemini Omni / Veo 3.1 / Pexels / Pixabay / local MP4)
    and bespoke 3D cutaway scenes for every beat, with strict black-frame rejection.
    """
    topic_id = topic["id"]
    broll_dir = root_dir / "assets" / "broll" / topic_id
    engine_dir = broll_dir / video_engine if video_engine in ("omni", "veo", "flow") else None
    cache_dir = work_dir / "broll_video_cache"
    norm_dir = work_dir / "broll_normalized"
    cache_dir.mkdir(parents=True, exist_ok=True)
    norm_dir.mkdir(parents=True, exist_ok=True)

    hero_img: Optional[Image.Image] = None
    hero_rel = topic.get("hero_image", "")
    if hero_rel and (root_dir / hero_rel).exists():
        hero_img = Image.open(root_dir / hero_rel).convert("RGB")

    used_urls: Set[str] = set()
    sources: List[BeatVisualSource] = []

    for idx, beat in enumerate(timed_beats):
        dur = max(1.5, float(beat.get("duration", 6.0)) + 0.6)
        query = beat.get("video_query") or beat.get("broll_query", "")
        alt_query = beat.get("alt_video_query", "")
        norm_mp4 = norm_dir / f"beat_{idx:02d}_norm.mp4"

        # 0. AI-generated engine-specific clip (assets/broll/<topic>/<omni|veo|flow>/beat_XX.mp4)
        if engine_dir is not None:
            ai_vid = engine_dir / f"beat_{idx:02d}.mp4"
            if ai_vid.exists():
                exact_beat_dur = max(1.5, float(beat.get("duration", 8.0)))
                out = _normalize_video_clip(
                    ai_vid, norm_mp4, exact_beat_dur, fps=fps, preserve_story_span=True
                )
                if out:
                    sources.append(BeatVisualSource("video", video_path=out, source_label=f"{video_engine}:{ai_vid.name}"))
                    continue

        # 1. Local curated video clip (assets/broll/<topic_id>/beat_XX.{mp4,webm})
        for ext in (".mp4", ".webm"):
            local_vid = broll_dir / f"beat_{idx:02d}{ext}"
            if local_vid.exists():
                out = _normalize_video_clip(local_vid, norm_mp4, dur, fps=fps)
                if out:
                    sources.append(BeatVisualSource("video", video_path=out, source_label=f"local_video:{local_vid.name}"))
                    break
        if len(sources) > idx:
            continue

        # 2. Pexels HD Portrait Stock Video (curated cinema B-roll when PEXELS_API_KEY is set)
        if query:
            p_vid = _fetch_pexels_video(query, cache_dir / f"pexels_{idx:02d}.mp4", used_urls)
            if p_vid:
                out = _normalize_video_clip(p_vid, norm_mp4, dur, fps=fps)
                if out:
                    sources.append(BeatVisualSource("video", video_path=out, source_label=f"pexels_video:{query}"))
                    continue

        # 3. Pixabay HD Stock Video (curated cinema B-roll when PIXABAY_API_KEY is set)
        if query:
            px_vid = _fetch_pixabay_video(query, cache_dir / f"pixabay_{idx:02d}.mp4", used_urls)
            if px_vid:
                out = _normalize_video_clip(px_vid, norm_mp4, dur, fps=fps)
                if out:
                    sources.append(BeatVisualSource("video", video_path=out, source_label=f"pixabay_video:{query}"))
                    continue

        # 4. Bespoke 3D Blender/UE5-style cutaway scene (always crisp, zero off-topic noise)
        local_jpg = broll_dir / f"beat_{idx:02d}.jpg"
        if local_jpg.exists():
            sources.append(BeatVisualSource("image", image=Image.open(local_jpg).convert("RGB"), source_label=f"3d_cutaway:{local_jpg.name}"))
            continue

        # 5. Verified Wikimedia Commons video clip (quality-gated against black/map clips)
        for q_try in [q for q in (query, alt_query) if q]:
            w_vid = _fetch_wikimedia_video(q_try, cache_dir / f"wiki_{idx:02d}", used_urls)
            if w_vid:
                out = _normalize_video_clip(w_vid, norm_mp4, dur, fps=fps)
                if out:
                    sources.append(BeatVisualSource("video", video_path=out, source_label=f"wiki_video:{q_try}"))
                    break
        if len(sources) > idx:
            continue

        # 6. Hero cutaway or procedural fallback
        if hero_img is not None:
            sources.append(BeatVisualSource("image", image=hero_img, source_label="hero_cutaway"))
        else:
            sources.append(BeatVisualSource("procedural", source_label="procedural"))

    return sources
