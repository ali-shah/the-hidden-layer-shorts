"""
AI Cinema Video Generator for The Hidden Layer:
Supports BOTH Google's flagship video models for seamless, interlinked 1-minute Shorts:

  1. Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash`) via Gemini Interactions API
     - Uses `GEMINI_API_KEY` (paid tier; ~$0.07/s at 720p, ~$0.10/s at 1080p)
     - Supports first-frame -> last-frame smooth transitions (3-10s) across our
       photorealistic 3D cutaway keyframes so all 8 beats flow as ONE story!
  2. Veo 3.1 GA (`veo-3.1-generate-001` / `veo-3.1-fast-generate-001`) via Vertex AI
     - Uses `GOOGLE_CLOUD_PROJECT` + `GOOGLE_APPLICATION_CREDENTIALS` (or gcloud ADC)
     - Supports 4s/6s/8s 9:16 clips with first-frame + last-frame interpolation!

Each generated clip is cached in `assets/broll/<topic_id>/<engine>/beat_XX.mp4`
and plugged directly into our existing word-synced caption + deep-male narrator pipeline.
"""

import base64
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import types


def _build_story_motion_prompt(
    topic: Dict[str, Any],
    beat: Dict[str, Any],
    next_beat: Optional[Dict[str, Any]],
    has_start_frame: bool,
    has_end_frame: bool,
) -> str:
    """Build a cohesive, continuous Blender/cinema motion prompt linking consecutive beats."""
    label = beat.get("label", "")
    narration = beat.get("narration", "")
    next_label = next_beat.get("label", "") if next_beat else ""

    if has_start_frame and has_end_frame:
        framing = (
            "Use the first image as the starting frame and the second image as the final frame, "
            "creating one smooth, unbroken, cinematic 3D documentary camera transition between them. "
        )
    elif has_start_frame:
        framing = (
            "Use this image as the starting frame. Animate it in a single unbroken, cinematic 3D "
            "documentary shot with fluid camera motion and realistic physical movement. "
        )
    else:
        framing = (
            "Single unbroken cinematic photorealistic 3D engineering documentary shot (Unreal Engine 5 / "
            "Blender Cycles aesthetic, dark midnight studio lighting, glowing amber & cyan physics details). "
        )

    continuity = f" Smoothly lead into the next story beat ({next_label})." if next_label else " Conclude with a dramatic sweeping cinematic pullback."
    return (
        f"{framing}"
        f"Topic: {topic['title']}. Scene: {label}. "
        f"Visual action matching narration: {narration}{continuity} "
        "No on-screen text, no watermarks, no dialogue, subtle realistic ambient physics sound only."
    )


def _upload_and_wait(client: genai.Client, file_path: Path) -> Any:
    uploaded = client.files.upload(file=str(file_path))
    for _ in range(60):
        info = client.files.get(name=uploaded.name)
        state = getattr(info, "state", None)
        state_str = str(state).upper() if state else ""
        if "ACTIVE" in state_str:
            return info
        if "FAILED" in state_str:
            raise RuntimeError(f"Gemini Files upload failed for {file_path.name}")
        time.sleep(2)
    return uploaded


def generate_beat_clip_omni(
    client: genai.Client,
    prompt: str,
    duration_sec: int,
    out_mp4: Path,
    first_frame: Optional[Path] = None,
    last_frame: Optional[Path] = None,
    model: str = "gemini-omni-1.2-flash",
    resolution: str = "720p",
) -> Path:
    """Generate a single 9:16 clip using Gemini Omni 1.2 Flash Interactions API."""
    # Omni caps first+last frame interpolation at 10s, single-frame/text at 15s
    max_dur = 10 if (first_frame and last_frame) else 15
    dur = max(3, min(max_dur, int(round(duration_sec))))

    inputs: List[Any] = []
    if first_frame and first_frame.exists():
        f1 = _upload_and_wait(client, first_frame)
        inputs.append({"type": "image", "uri": f1.uri, "mime_type": "image/jpeg"})
    if last_frame and last_frame.exists() and first_frame:
        f2 = _upload_and_wait(client, last_frame)
        inputs.append({"type": "image", "uri": f2.uri, "mime_type": "image/jpeg"})
    inputs.append({"type": "text", "text": prompt})

    interaction = client.interactions.create(
        model=model,
        input=inputs,
        response_modalities=["video"],
        response_format={
            "type": "video",
            "aspect_ratio": "9:16",
            "resolution": resolution,
            "duration": dur,
            "delivery": "uri",
        },
        timeout=600.0,
    )

    # Poll if background/in-progress
    while getattr(interaction, "status", "") in ("in_progress", "pending", "running"):
        time.sleep(5)
        interaction = client.interactions.get(id=interaction.id)

    # Extract video URI or inline bytes from interaction outputs
    video_bytes: Optional[bytes] = None
    out_vid = getattr(interaction, "output_video", None)
    if out_vid is not None:
        if getattr(out_vid, "data", None):
            video_bytes = base64.b64decode(out_vid.data) if isinstance(out_vid.data, str) else out_vid.data
        elif getattr(out_vid, "uri", None):
            video_bytes = client.files.download(file=out_vid.uri)

    if video_bytes is None:
        for item in (getattr(interaction, "outputs", None) or []):
            if getattr(item, "type", "") == "video":
                if getattr(item, "data", None):
                    video_bytes = base64.b64decode(item.data) if isinstance(item.data, str) else item.data
                    break
                if getattr(item, "uri", None):
                    video_bytes = client.files.download(file=item.uri)
                    break

    if not video_bytes:
        raise RuntimeError(f"Gemini Omni 1.2 Flash returned no video content (status={getattr(interaction, 'status', None)})")

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.write_bytes(video_bytes)
    return out_mp4


def generate_beat_clip_veo(
    client: genai.Client,
    prompt: str,
    duration_sec: int,
    out_mp4: Path,
    first_frame: Optional[Path] = None,
    last_frame: Optional[Path] = None,
    model: str = "veo-3.1-generate-001",
    resolution: str = "720p",
) -> Path:
    """Generate a single 9:16 clip using Veo 3.1 GA on Google Cloud Vertex AI."""
    # Veo 3.1 supports 4, 6, or 8 second durations
    dur = 8 if duration_sec >= 7 else (6 if duration_sec >= 5 else 4)

    img_arg = types.Image.from_file(location=str(first_frame)) if (first_frame and first_frame.exists()) else None
    cfg_kwargs: Dict[str, Any] = {
        "aspect_ratio": "9:16",
        "resolution": resolution,
        "duration_seconds": dur,
        "generate_audio": True,
    }
    if last_frame and last_frame.exists() and img_arg is not None:
        cfg_kwargs["last_frame"] = types.Image.from_file(location=str(last_frame))

    operation = client.models.generate_videos(
        model=model,
        prompt=prompt,
        image=img_arg,
        config=types.GenerateVideosConfig(**cfg_kwargs),
    )

    while not operation.done:
        time.sleep(8)
        operation = client.operations.get(operation)

    resp = getattr(operation, "response", None) or getattr(operation, "result", None)
    gen_vids = getattr(resp, "generated_videos", None) if resp else None
    if not gen_vids:
        raise RuntimeError(f"Veo 3.1 ({model}) returned no generated videos: {getattr(operation, 'error', None)}")

    vid_obj = gen_vids[0].video
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if getattr(vid_obj, "video_bytes", None):
        out_mp4.write_bytes(vid_obj.video_bytes)
    else:
        data = client.files.download(file=vid_obj)
        out_mp4.write_bytes(data)
    return out_mp4


def generate_story_clips(
    engine: str,
    topic: Dict[str, Any],
    timed_beats: List[Dict[str, Any]],
    root_dir: Path,
    resolution: str = "720p",
) -> List[Path]:
    """
    Generate interconnected AI video clips for every beat in the Short using
    either `omni` (Gemini Omni 1.2 Flash) or `veo` (Veo 3.1 GA on Vertex AI).
    Uses consecutive 3D cutaway keyframes (beat_i -> beat_{i+1}) so scenes morph
    smoothly into one continuous story!
    """
    engine = engine.lower().strip()
    if engine == "omni":
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is required for Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash`). "
                "Get a paid Gemini API key at https://aistudio.google.com/apikey and set GEMINI_API_KEY."
            )
        client = genai.Client(api_key=api_key)
        model_id = os.getenv("OMNI_MODEL", "gemini-omni-1.2-flash")
    elif engine == "veo":
        project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
        location = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1").strip()
        if not project:
            raise RuntimeError(
                "GOOGLE_CLOUD_PROJECT (+ GCP credentials via GOOGLE_APPLICATION_CREDENTIALS or gcloud ADC) "
                "is required for Veo 3.1 GA (`veo-3.1-generate-001`), as Veo 3.1 Preview in Gemini API "
                "was retired Oct 22, 2026 in favor of Vertex AI GA / Gemini Omni 1.2 Flash."
            )
        client = genai.Client(vertexai=True, project=project, location=location)
        model_id = os.getenv("VEO_MODEL", "veo-3.1-generate-001")
    else:
        raise ValueError(f"Unsupported AI video engine: {engine}. Use 'omni' or 'veo'.")

    broll_base = root_dir / "assets" / "broll" / topic["id"]
    out_dir = broll_base / engine
    out_dir.mkdir(parents=True, exist_ok=True)

    clips: List[Path] = []
    for idx, beat in enumerate(timed_beats):
        out_mp4 = out_dir / f"beat_{idx:02d}.mp4"
        if out_mp4.exists() and out_mp4.stat().st_size > 100_000:
            print(f"  [{engine.upper()}] Using cached clip {out_mp4.name}", flush=True)
            clips.append(out_mp4)
            continue

        start_img = broll_base / f"beat_{idx:02d}.jpg"
        end_img = broll_base / f"beat_{idx + 1:02d}.jpg"
        has_start = start_img.exists()
        has_end = end_img.exists()

        next_beat = timed_beats[idx + 1] if idx + 1 < len(timed_beats) else None
        prompt = _build_story_motion_prompt(topic, beat, next_beat, has_start, has_end)
        dur = max(4, int(round(beat.get("duration", 7.0))))

        print(
            f"  [{engine.upper()}] Generating beat {idx + 1}/{len(timed_beats)} "
            f"({dur}s, {resolution}, model={model_id})...",
            flush=True,
        )
        if engine == "omni":
            generate_beat_clip_omni(
                client=client,
                prompt=prompt,
                duration_sec=dur,
                out_mp4=out_mp4,
                first_frame=start_img if has_start else None,
                last_frame=end_img if has_end else None,
                model=model_id,
                resolution=resolution,
            )
        else:
            generate_beat_clip_veo(
                client=client,
                prompt=prompt,
                duration_sec=dur,
                out_mp4=out_mp4,
                first_frame=start_img if has_start else None,
                last_frame=end_img if has_end else None,
                model=model_id,
                resolution=resolution,
            )
        clips.append(out_mp4)

    return clips
