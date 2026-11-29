"""
AI Cinema Video Generator for The Hidden Layer:
Supports BOTH Google's flagship video models for seamless, interlinked ~40s-55s Shorts:

  1. Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash` / `gemini-omni-flash-preview`)
     via Gemini Interactions API (`google-genai >= 3.0.0`).
     - Uses `GEMINI_API_KEY` (paid tier)
     - Chains consecutive photorealistic 3D cutaway keyframes (`start_frame -> end_frame`)
       into smooth 3-10s `9:16` cinema transitions so the whole Short flows as ONE story!
  2. Veo 3.1 GA (`veo-3.1-generate-001` / `veo-3.1-fast-generate-001`) via Vertex AI
     - Uses `GOOGLE_CLOUD_PROJECT` + GCP credentials
     - Supports 4s/6s/8s `9:16` first+last frame interpolation.
"""

import base64
import math
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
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
    custom_motion = beat.get("motion_prompt", "")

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

    action = custom_motion if custom_motion else f"Scene '{label}': visually illustrate {narration}"
    return (
        f"{framing}"
        f"Topic: {topic['title']}. {action} "
        "Keep camera movement silky smooth and physically grounded. "
        "No on-screen text, no labels, no watermarks, no spoken dialogue — subtle realistic ambient sound only."
    )


def _upload_and_wait(client: genai.Client, file_path: Path) -> Any:
    uploaded = client.files.upload(file=str(file_path))
    for _ in range(60):
        info = client.files.get(name=uploaded.name)
        state = getattr(info, "state", None)
        state_str = str(state).upper() if state else ""
        if "ACTIVE" in state_str or not state_str:
            return info
        if "FAILED" in state_str:
            raise RuntimeError(f"Gemini Files upload failed for {file_path.name}")
        time.sleep(2)
    return uploaded


def _download_omni_video(client: genai.Client, video_obj: Any, api_key: str) -> bytes:
    """Download video bytes from an Interaction output_video object (inline data or URI)."""
    raw_data = getattr(video_obj, "data", None)
    if raw_data:
        return base64.b64decode(raw_data) if isinstance(raw_data, str) else bytes(raw_data)

    uri = getattr(video_obj, "uri", None)
    name = getattr(video_obj, "name", None)
    if name:
        try:
            return client.files.download(file=name)
        except Exception:
            pass
    if uri:
        try:
            return client.files.download(file=uri)
        except Exception:
            r = requests.get(uri, headers={"x-goog-api-key": api_key}, timeout=120)
            r.raise_for_status()
            return r.content
    raise RuntimeError(f"No downloadable data/uri on output_video: {video_obj}")


def generate_beat_clip_omni(
    client: genai.Client,
    api_key: str,
    prompt: str,
    duration_sec: int,
    out_mp4: Path,
    first_frame: Optional[Path] = None,
    last_frame: Optional[Path] = None,
    model: str = "gemini-omni-1.2-flash",
    resolution: str = "720p",
) -> Path:
    """Generate a single 9:16 cinema clip using Gemini Omni Flash Interactions API."""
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

    models_to_try = [model]
    for fallback_m in ("gemini-omni-1.2-flash", "gemini-omni-flash-preview"):
        if fallback_m not in models_to_try:
            models_to_try.append(fallback_m)

    interaction = None
    last_err: Optional[Exception] = None
    for m_id in models_to_try:
        for attempt in range(2):
            try:
                cand = client.interactions.create(
                    model=m_id,
                    input=inputs,
                    background=True,
                    store=True,
                    response_format={
                        "type": "video",
                        "aspect_ratio": "9:16",
                        "resolution": resolution,
                        "duration": f"{dur}s",
                        "delivery": "uri",
                    },
                    api_version="v1beta",
                    timeout=600.0,
                )
                print(f"    [OMNI] Job {cand.id} started on {m_id} ({dur}s, {resolution})", flush=True)

                # Poll until completed
                for _ in range(120):
                    status = str(getattr(cand, "status", "")).lower()
                    if status in ("completed", "succeeded"):
                        interaction = cand
                        break
                    if status in ("failed", "cancelled", "error"):
                        errs = getattr(cand, "errors", None)
                        raise RuntimeError(
                            f"Gemini Omni job {cand.id} failed on {m_id} (status={status}): {errs}"
                        )
                    time.sleep(5)
                    cand = client.interactions.get(id=cand.id, api_version="v1beta")

                if interaction is not None:
                    break
            except Exception as exc:
                last_err = exc
                err_s = str(exc)
                if "RESOURCE_EXHAUSTED" in err_s or "429" in err_s:
                    if attempt == 0:
                        print(f"    [OMNI] {m_id} returned RESOURCE_EXHAUSTED; retrying after 10s...", flush=True)
                        time.sleep(10)
                        continue
                    print(f"    [OMNI] {m_id} exhausted; trying next Omni model...", flush=True)
                    break
                if "404" in err_s or "NOT_FOUND" in err_s:
                    print(f"    [OMNI] {m_id} unavailable on this key; trying next Omni model...", flush=True)
                    break
                raise
        if interaction is not None:
            break

    if interaction is None:
        raise RuntimeError(f"Failed Omni video generation across {models_to_try}: {last_err}")

    out_vid = getattr(interaction, "output_video", None)
    if out_vid is None:
        # Check steps / content fallback
        for step in (getattr(interaction, "steps", None) or []):
            items = getattr(step, "content", None) or getattr(step, "outputs", None) or []
            for item in items:
                if getattr(item, "type", "") == "video":
                    out_vid = item
                    break
            if out_vid is not None:
                break

    if out_vid is None:
        raise RuntimeError(
            f"Gemini Omni completed (status={getattr(interaction, 'status', None)}) with no video output. "
            f"Errors: {getattr(interaction, 'errors', None)}"
        )

    # Wait briefly if the output file is still marked processing
    if getattr(out_vid, "processing", False) and getattr(out_vid, "name", None):
        for _ in range(30):
            finfo = client.files.get(name=out_vid.name)
            if "ACTIVE" in str(getattr(finfo, "state", "")).upper():
                break
            time.sleep(2)

    video_bytes = _download_omni_video(client, out_vid, api_key)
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
        out_mp4.write_bytes(client.files.download(file=vid_obj))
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
    `omni` (Gemini Omni 1.2 Flash) or `veo` (Veo 3.1 GA on Vertex AI).
    Chains start_frame -> end_frame across beats so the entire Short flows as ONE story!
    """
    engine = engine.lower().strip()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if engine == "omni":
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is required for Gemini Omni Flash.")
        client = genai.Client(api_key=api_key)
        model_id = os.getenv("OMNI_MODEL", "gemini-omni-1.2-flash")
    elif engine == "veo":
        project = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
        location = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1").strip()
        if not project:
            raise RuntimeError("GOOGLE_CLOUD_PROJECT (+ GCP credentials) is required for Veo 3.1 GA.")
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

        start_rel = beat.get("start_frame")
        end_rel = beat.get("end_frame")
        start_img = (root_dir / start_rel) if start_rel else (broll_base / f"beat_{idx:02d}.jpg")
        end_img = (root_dir / end_rel) if end_rel else (broll_base / f"beat_{idx + 1:02d}.jpg")
        has_start = start_img.exists()
        has_end = end_img.exists()

        next_beat = timed_beats[idx + 1] if idx + 1 < len(timed_beats) else None
        prompt = _build_story_motion_prompt(topic, beat, next_beat, has_start, has_end)
        dur = max(4, min(10, int(math.ceil(beat.get("duration", 8.0)))))

        print(
            f"  [{engine.upper()}] Generating beat {idx + 1}/{len(timed_beats)} "
            f"({dur}s, {resolution}, start={start_img.name if has_start else 'none'} -> end={end_img.name if has_end else 'none'})...",
            flush=True,
        )
        if engine == "omni":
            generate_beat_clip_omni(
                client=client,
                api_key=api_key,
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
