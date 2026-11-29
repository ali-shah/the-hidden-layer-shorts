"""
Export ready-to-upload Google Flow packs (`flow_packs/<slot>_<topic_id>/`)
containing cleanly ordered start/end keyframes, copy-paste `FLOW_PROMPTS.txt`,
and a machine-readable `flow_manifest.json` for local Antigravity browser workflows.

Usage:
    python3 src/export_flow_pack.py --slot afternoon
    python3 src/export_flow_pack.py --all-slots --zip
"""

from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
TOPICS_FILE = ROOT / "data" / "topics_bank.json"
FLOW_PACKS_DIR = ROOT / "flow_packs"


def _load_topic_for_slot(slot: str) -> Dict[str, Any]:
    topics: List[Dict[str, Any]] = json.loads(TOPICS_FILE.read_text(encoding="utf-8"))
    for t in topics:
        if t.get("slot_preference") == slot:
            return t
    raise ValueError(f"No topic found for slot '{slot}' in {TOPICS_FILE}")


def _clean_prompt(beat: Dict[str, Any]) -> str:
    base = beat.get("motion_prompt", "").strip()
    if not base:
        base = f"Smooth unbroken 3D documentary camera transition illustrating {beat.get('narration', '')}"
    suffix = " Silky cinematic camera motion, no text, no labels, no watermarks, no spoken dialogue."
    if "no spoken dialogue" not in base.lower():
        base = base.rstrip(".") + "." + suffix
    return base


def export_slot(slot: str, make_zip: bool = False, zip_out_dir: Path | None = None) -> Path:
    topic = _load_topic_for_slot(slot)
    topic_id = topic["id"]
    pack_dir = FLOW_PACKS_DIR / f"{slot}_{topic_id}"
    pack_dir.mkdir(parents=True, exist_ok=True)

    # Collect unique ordered keyframes referenced by the 5 beats
    beats = topic["beats"]
    ordered_src: List[Path] = []
    seen: Dict[str, str] = {}

    for beat in beats:
        for key in ("start_frame", "end_frame"):
            rel = beat.get(key)
            if not rel:
                continue
            src = ROOT / rel
            if not src.exists():
                raise FileNotFoundError(f"Missing keyframe for {topic_id}: {src}")
            if rel not in seen:
                idx = len(ordered_src) + 1
                arcname = f"{idx:02d}_{src.stem}.jpg"
                seen[rel] = arcname
                ordered_src.append(src)
                shutil.copy2(src, pack_dir / arcname)

    manifest_clips = []
    prompt_lines = [
        "=" * 72,
        f"THE HIDDEN LAYER — GOOGLE FLOW VIDEO PACK (~40s SHORT | {slot.upper()})",
        f"Topic: {topic['title']}",
        "=" * 72,
        "",
        "GOOGLE FLOW SETTINGS (Set these BEFORE clicking Generate):",
        "  • URL:           https://labs.google/fx/tools/flow",
        "  • Mode:          Frames to Video  (First Frame + Last Frame)",
        "  • Aspect Ratio:  9:16 (Portrait)",
        "  • Duration:      8 seconds",
        "  • Model:         Veo 3.1 Lite (10 credits/clip) or Veo 3.1 Fast (20 credits/clip)",
        "  • Outputs:       1  (IMPORTANT: change from 2 -> 1 so you don't pay double credits!)",
        "",
    ]

    for idx, beat in enumerate(beats):
        first_file = seen[beat["start_frame"]]
        last_file = seen[beat["end_frame"]]
        prompt = _clean_prompt(beat)
        save_as = f"beat_{idx:02d}.mp4"

        manifest_clips.append(
            {
                "clip_index": idx + 1,
                "save_as": save_as,
                "label": beat.get("label", ""),
                "first_frame": first_file,
                "first_frame_path": str((pack_dir / first_file).relative_to(ROOT).as_posix()),
                "last_frame": last_file,
                "last_frame_path": str((pack_dir / last_file).relative_to(ROOT).as_posix()),
                "duration_seconds": 8,
                "aspect_ratio": "9:16",
                "outputs": 1,
                "prompt": prompt,
            }
        )

        prompt_lines.extend(
            [
                "-" * 72,
                f"CLIP {idx + 1} of {len(beats)}  ->  Save as: {save_as}",
                f"  Scene:       {beat.get('label', '')}",
                f"  First Frame: {first_file}",
                f"  Last Frame:  {last_file}",
                "  Prompt:",
                f"  {prompt}",
                "",
            ]
        )

    prompt_lines.extend(
        [
            "=" * 72,
            "WHEN DONE — RENDER THE FINAL 40-SECOND SHORT LOCALLY IN ONE COMMAND:",
            f"  python3 src/import_flow_clips.py --slot {slot} --source ~/Downloads --render",
            "=" * 72,
            "",
        ]
    )

    (pack_dir / "FLOW_PROMPTS.txt").write_text("\n".join(prompt_lines), encoding="utf-8")

    manifest = {
        "slot": slot,
        "topic_id": topic_id,
        "title": topic["title"],
        "flow_url": "https://labs.google/fx/tools/flow",
        "settings": {
            "mode": "Frames to Video (First Frame + Last Frame)",
            "aspect_ratio": "9:16",
            "duration_seconds": 8,
            "outputs_per_clip": 1,
            "recommended_model": "Veo 3.1 Lite or Veo 3.1 Fast",
        },
        "target_clips_dir": f"assets/broll/{topic_id}/flow",
        "clips": manifest_clips,
    }
    (pack_dir / "flow_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"[flow-pack] Exported {slot.upper()} -> {pack_dir} ({len(ordered_src)} frames, {len(beats)} clips)")

    if make_zip:
        out_base = zip_out_dir if zip_out_dir else FLOW_PACKS_DIR
        out_base.mkdir(parents=True, exist_ok=True)
        zip_path = out_base / f"{slot}_{topic_id}_flow_pack.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(pack_dir.iterdir()):
                if item.is_file():
                    zf.write(item, arcname=item.name)
        print(f"[flow-pack] Zipped -> {zip_path} ({zip_path.stat().st_size / (1024*1024):.2f} MB)")

    return pack_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Export Google Flow keyframe + prompt packs")
    parser.add_argument("--slot", choices=["morning", "afternoon", "evening"], default="afternoon")
    parser.add_argument("--all-slots", action="store_true", help="Export morning, afternoon, and evening")
    parser.add_argument("--zip", action="store_true", help="Also create a .zip archive per slot")
    parser.add_argument("--zip-dir", type=Path, default=None, help="Optional directory to write .zip files")
    args = parser.parse_args()

    slots = ["morning", "afternoon", "evening"] if args.all_slots else [args.slot]
    for s in slots:
        export_slot(s, make_zip=args.zip, zip_out_dir=args.zip_dir)


if __name__ == "__main__":
    main()
