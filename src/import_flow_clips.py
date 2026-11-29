"""
One-command local Google Flow clip importer + 40s YouTube Short renderer.

Accepts EITHER:
  - A `.zip` archive downloaded from Google Flow / Drive
  - A directory (such as `~/Downloads`) containing `beat_00.mp4..beat_04.mp4`
    OR the 5 most recently downloaded `.mp4` clips from Google Flow.

Examples:
    python3 src/import_flow_clips.py --slot afternoon --source ~/Downloads --render
    python3 src/import_flow_clips.py --slot afternoon --source ~/Downloads/flow_clips.zip --render --upload
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
TOPICS_FILE = ROOT / "data" / "topics_bank.json"


def _load_topic_for_slot(slot: str) -> Dict[str, Any]:
    topics: List[Dict[str, Any]] = json.loads(TOPICS_FILE.read_text(encoding="utf-8"))
    for t in topics:
        if t.get("slot_preference") == slot:
            return t
    raise ValueError(f"No topic found for slot '{slot}' in {TOPICS_FILE}")


def _collect_mp4s(source: Path, expected_count: int) -> List[Path]:
    mp4s = [
        p
        for p in source.rglob("*.mp4")
        if "__MACOSX" not in p.parts and not p.name.startswith("._")
    ]
    if not mp4s:
        raise FileNotFoundError(f"No .mp4 clips found under {source}")

    # 1. Exact beat_00.mp4 .. beat_04.mp4 match first
    by_name = {p.name.lower(): p for p in mp4s}
    exact = [by_name.get(f"beat_{i:02d}.mp4") for i in range(expected_count)]
    if all(exact):
        return [p for p in exact if p is not None]

    # 2. Otherwise pick the N most recent MP4s and sort them oldest -> newest (Clip 1 -> Clip N)
    if len(mp4s) < expected_count:
        raise RuntimeError(
            f"Found only {len(mp4s)} .mp4 file(s) in {source}, but need {expected_count} clips."
        )
    newest_n = sorted(mp4s, key=lambda p: p.stat().st_mtime, reverse=True)[:expected_count]
    return sorted(newest_n, key=lambda p: p.stat().st_mtime)


def import_clips(slot: str, source: Path) -> Path:
    topic = _load_topic_for_slot(slot)
    expected = len(topic["beats"])
    target_dir = ROOT / "assets" / "broll" / topic["id"] / "flow"
    target_dir.mkdir(parents=True, exist_ok=True)

    source = source.expanduser().resolve()
    if not source.exists():
        raise FileNotFoundError(f"Source path does not exist: {source}")

    if source.is_file() and source.suffix.lower() == ".zip":
        with tempfile.TemporaryDirectory() as tmp:
            with zipfile.ZipFile(source) as zf:
                zf.extractall(tmp)
            selected = _collect_mp4s(Path(tmp), expected)
            for idx, clip in enumerate(selected):
                dest = target_dir / f"beat_{idx:02d}.mp4"
                shutil.copy2(clip, dest)
                print(f"  [import] {clip.name} -> {dest.relative_to(ROOT)}")
    else:
        selected = _collect_mp4s(source, expected)
        for idx, clip in enumerate(selected):
            dest = target_dir / f"beat_{idx:02d}.mp4"
            shutil.copy2(clip, dest)
            print(f"  [import] {clip.name} -> {dest.relative_to(ROOT)}")

    print(f"[import] Imported {expected} Google Flow clips into {target_dir}")
    return target_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Import Google Flow MP4 clips and render the 40s Short")
    parser.add_argument("--slot", choices=["morning", "afternoon", "evening"], required=True)
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("~/Downloads"),
        help="Path to a .zip archive or folder (e.g. ~/Downloads) containing the 5 Flow MP4 clips",
    )
    parser.add_argument("--render", action="store_true", help="Immediately render the finished 1080x1920 Short")
    parser.add_argument("--upload", action="store_true", help="Also upload directly to YouTube (requires --render)")
    args = parser.parse_args()

    import_clips(args.slot, args.source)

    if args.render:
        cmd = [sys.executable, str(ROOT / "src" / "pipeline.py"), "--slot", args.slot, "--video-engine", "flow"]
        if args.upload:
            cmd.append("--upload")
        print(f"[import] Running: {' '.join(cmd)}", flush=True)
        subprocess.run(cmd, cwd=str(ROOT), check=True)


if __name__ == "__main__":
    main()
