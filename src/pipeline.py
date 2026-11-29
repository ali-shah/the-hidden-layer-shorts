"""
Main orchestrator for The Hidden Layer daily 3x YouTube Shorts pipeline.

Usage:
  python3 src/pipeline.py --slot morning
  python3 src/pipeline.py --slot afternoon --upload
  python3 src/pipeline.py --all-slots              # Renders Morning, Afternoon & Evening locally
"""

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv

from animator import generate_thumbnails, render_short_video
from broll_engine import resolve_beat_visuals
from sound_design import generate_scene_soundscape, mix_voice_and_soundscape
from topic_finder import mark_published, pick_topic_for_slot
from tts_engine import generate_voiceover
from youtube_uploader import upload_short

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"


def run_slot(
    slot: str,
    do_upload: bool = False,
    discover: bool = False,
    video_engine: str = "auto",
) -> dict:
    print(f"\n=== [{slot.upper()}] Selecting topic (video_engine={video_engine}) ===", flush=True)
    topic = pick_topic_for_slot(slot, force_discover=discover)
    print(f"Topic: {topic['title']} ({topic['pillar']})", flush=True)

    date_tag = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    suffix = f"_{video_engine}" if video_engine in ("omni", "veo", "flow") else ""
    job_dir = OUTPUT_DIR / f"{date_tag}_{slot}_{topic['id']}{suffix}"
    work_dir = job_dir / "work"
    job_dir.mkdir(parents=True, exist_ok=True)

    print(f"[{slot.upper()}] Synthesizing deep expressive male narration + exact word timings...", flush=True)
    voice_wav, timed_beats, word_timings, total_dur = generate_voiceover(topic["beats"], work_dir)
    print(
        f"[{slot.upper()}] Voiceover duration: {total_dur:.2f}s "
        f"({len(word_timings)} synced words, <60s Shorts compliant)",
        flush=True,
    )

    if video_engine in ("omni", "veo"):
        from ai_video_engine import generate_story_clips

        print(f"[{slot.upper()}] Generating continuous story clips with {video_engine.upper()}...", flush=True)
        generate_story_clips(
            engine=video_engine,
            topic=topic,
            timed_beats=timed_beats,
            root_dir=ROOT,
            resolution=os.getenv("AI_VIDEO_RESOLUTION", "720p"),
        )

    print(f"[{slot.upper()}] Resolving per-beat REAL MOTION VIDEO B-roll clips...", flush=True)
    beat_visuals = resolve_beat_visuals(
        topic=topic,
        timed_beats=timed_beats,
        root_dir=ROOT,
        work_dir=work_dir,
        fps=30,
        video_engine=video_engine,
    )
    scene_summary = [bv.source_label for bv in beat_visuals]
    video_count = sum(1 for bv in beat_visuals if bv.kind == "video")
    print(
        f"[{slot.upper()}] Visual storyboard ({video_count}/{len(scene_summary)} live video clips): {scene_summary}",
        flush=True,
    )

    print(f"[{slot.upper()}] Synthesizing scene-matched Foley SFX + cinematic underscore...", flush=True)
    seed = int(hashlib.sha256(topic["id"].encode("utf-8")).hexdigest()[:8], 16)
    soundscape_wav = generate_scene_soundscape(
        duration_sec=total_dur,
        timed_beats=timed_beats,
        out_wav=work_dir / "scene_soundscape.wav",
        work_dir=work_dir,
        seed=seed,
    )
    master_audio = mix_voice_and_soundscape(
        voice_wav=voice_wav,
        soundscape_wav=soundscape_wav,
        out_m4a=work_dir / "master_mix.m4a",
    )

    print(f"[{slot.upper()}] Rendering full-bleed 1080x1920 video-B-roll Short...", flush=True)
    video_path = job_dir / f"{topic['id']}{suffix}_short.mp4"
    render_short_video(
        topic=topic,
        timed_beats=timed_beats,
        word_timings=word_timings,
        beat_visuals=beat_visuals,
        master_audio_path=master_audio,
        total_duration=total_dur,
        output_mp4=video_path,
        root_dir=ROOT,
        voice_wav_path=voice_wav,
    )

    print(f"[{slot.upper()}] Generating high-CTR thumbnails...", flush=True)
    thumb_9x16, thumb_16x9 = generate_thumbnails(topic, job_dir, ROOT)

    metadata_out = {
        "slot": slot,
        "video_engine": video_engine,
        "topic_id": topic["id"],
        "pillar": topic["pillar"],
        "title": topic["title"],
        "hook": topic["hook"],
        "duration_seconds": round(total_dur, 2),
        "synced_words": len(word_timings),
        "video_broll_clips": video_count,
        "visual_scenes": scene_summary,
        "sound_cues": [b.get("sound_cue", "") for b in timed_beats],
        "video_file": str(video_path),
        "thumbnail_9x16": str(thumb_9x16),
        "thumbnail_16x9": str(thumb_16x9),
        "seo": topic["seo"],
        "upload_result": None,
    }

    if do_upload:
        print(f"[{slot.upper()}] Uploading directly to YouTube via Data API v3...", flush=True)
        privacy = os.getenv("DEFAULT_PRIVACY", "public")
        upload_res = upload_short(
            video_path=video_path,
            topic=topic,
            thumbnail_path=thumb_16x9,
            privacy_status=privacy,
        )
        metadata_out["upload_result"] = upload_res
        mark_published(topic, slot=slot, youtube_id=upload_res["video_id"])
        print(f"[{slot.upper()}] LIVE ON YOUTUBE: {upload_res['url']}", flush=True)
    else:
        print(f"[{slot.upper()}] Local render complete (pass --upload to publish to YouTube).", flush=True)

    meta_path = job_dir / "seo_package.json"
    meta_path.write_text(json.dumps(metadata_out, indent=2), encoding="utf-8")
    return metadata_out


def main() -> None:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description="The Hidden Layer — Automated 3x/day YouTube Shorts")
    parser.add_argument("--slot", choices=["morning", "afternoon", "evening"], default="morning")
    parser.add_argument("--all-slots", action="store_true", help="Run morning, afternoon, and evening sequentially")
    parser.add_argument(
        "--video-engine",
        choices=["auto", "omni", "veo", "flow"],
        default=os.getenv("VIDEO_ENGINE", "auto"),
        help="Visual engine: 'omni' (Gemini Omni 1.2 Flash), 'veo' (Veo 3.1 GA), 'flow' (Google Flow clips), or 'auto'",
    )
    parser.add_argument("--upload", action="store_true", help="Upload directly to YouTube Data API v3")
    parser.add_argument("--discover", action="store_true", help="Force LLM topic discovery")
    args = parser.parse_args()

    slots = ["morning", "afternoon", "evening"] if args.all_slots else [args.slot]
    results = []
    for s in slots:
        results.append(run_slot(s, do_upload=args.upload, discover=args.discover, video_engine=args.video_engine))

    print("\n=== PIPELINE SUMMARY ===", flush=True)
    for r in results:
        print(
            f"- [{r['slot'].upper()} | {r['video_engine']}] {r['title']} ({r['duration_seconds']}s, "
            f"{r['video_broll_clips']}/{len(r['visual_scenes'])} live video clips) -> {r['video_file']}",
            flush=True,
        )


if __name__ == "__main__":
    main()
