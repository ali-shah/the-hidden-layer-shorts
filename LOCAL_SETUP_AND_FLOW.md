# Local Setup & Google Flow Desktop Workflow — The Hidden Layer

Run this repository locally on your Mac, Windows, or Linux machine to use **Google AI Pro's Google Flow credits** (either with **Antigravity Desktop's built-in Browser Subagent** or manually) and render broadcast-ready **~40-second `1080×1920` YouTube Shorts** with deep male narration, steady scene-matched Foley SFX, millisecond-synced captions, and optional direct YouTube upload.

---

## 1. One-Time Local Setup (~2 minutes)

### Prerequisites
- **Python 3.11+**
- **FFmpeg** on your `PATH`:
  - **macOS:** `brew install ffmpeg`
  - **Ubuntu/Debian:** `sudo apt-get update && sudo apt-get install -y ffmpeg fonts-dejavu-core`
  - **Windows:** `winget install Gyan.FFmpeg`

### Clone & Install
```bash
git clone https://github.com/ali-shah/the-hidden-layer-shorts.git
cd the-hidden-layer-shorts
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Generate / Refresh All Google Flow Packs (Already Pre-Generated in `flow_packs/`)
```bash
python3 src/export_flow_pack.py --all-slots
```
This creates three ready-to-use folders:
- `flow_packs/morning_airplane-window-hole/` (6 chained keyframes + `FLOW_PROMPTS.txt` + `flow_manifest.json`)
- `flow_packs/afternoon_recorded-voice-weird/` (6 chained keyframes + `FLOW_PROMPTS.txt` + `flow_manifest.json`)
- `flow_packs/evening_traffic-light-inductive-loop/` (6 chained keyframes + `FLOW_PROMPTS.txt` + `flow_manifest.json`)

---

## 2. Generate Clips in Google Flow (Using Local Antigravity Desktop Browser Subagent)

Open this cloned repo folder in **Antigravity Desktop (Local Mode)** and paste the prompt below (swap `afternoon_recorded-voice-weird` for `evening_traffic-light-inductive-loop` or `morning_airplane-window-hole` anytime):

> Read `flow_packs/afternoon_recorded-voice-weird/flow_manifest.json`.
>
> Use your browser subagent to operate Google Flow directly:
> 1. Open `https://labs.google/fx/tools/flow` in the built-in browser.
> 2. Check whether I am logged in. If authentication is required, pause and let me complete the sign-in.
> 3. Navigate to the video creation workspace and select **Frames to Video** (`First Frame` + `Last Frame`).
> 4. Set **Aspect Ratio = `9:16` (Portrait)**, **Duration = `8 seconds`**, **Model = `Veo 3.1 Lite` (or `Veo 3.1 Fast`)**, and **Outputs = `1`**.
> 5. For each of the 5 clips in `flow_manifest.json`:
>    - Upload `first_frame_path` as the First Frame and `last_frame_path` as the Last Frame.
>    - Wait for both image previews to load and verify them.
>    - Paste the clip's exact `prompt` from `flow_manifest.json`.
>    - Click **Generate** and wait for generation to complete.
>    - Verify the generated clip appears in my Flow project and download it as `beat_00.mp4` through `beat_04.mp4` (or into `assets/broll/recorded-voice-weird/flow/`).
>
> Important: Operate strictly through the browser UI; do not bypass Google's security restrictions; do not purchase credits or initiate payments; do not publish, share, or delete anything without my permission; stop and report any unexpected error immediately.

---

## 3. One-Command Local Render (and Optional YouTube Upload)

Once your 5 Google Flow `.mp4` clips are downloaded (either in `~/Downloads` or zipped as `download.zip`):

```bash
# Afternoon Short (~40s) — imports the 5 clips & renders 1080x1920 MP4 + thumbnails
python3 src/import_flow_clips.py --slot afternoon --source ~/Downloads --render

# Or directly from a .zip downloaded from Google Flow:
python3 src/import_flow_clips.py --slot afternoon --source ~/Downloads/download.zip --render

# Evening Short (~40s):
python3 src/import_flow_clips.py --slot evening --source ~/Downloads --render

# Add --upload to publish straight to YouTube (after one-time OAuth setup via src/auth_youtube.py):
python3 src/import_flow_clips.py --slot afternoon --source ~/Downloads --render --upload
```

Your finished Short MP4, `9:16` + `16:9` thumbnails, and `seo_package.json` will be saved in `output/<date>_<slot>_<topic_id>_flow/`.

---

## 4. Optional: 100% Unattended API Mode (Gemini Omni 1.2 Flash)
If you claim your Google AI Pro **\$10/month free API credits** in [Google AI Studio](https://aistudio.google.com), copy `.env.example` to `.env`, add `GEMINI_API_KEY=...`, and run completely hands-free:
```bash
python3 src/pipeline.py --slot afternoon --video-engine omni
```
