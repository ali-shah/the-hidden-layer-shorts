# The Hidden Layer (`@TheHiddenLayer`) — Automated 3x/Day YouTube Shorts Factory

An end-to-end automated YouTube Shorts production and publishing pipeline inspired by `@WatchTheWhySide` (*The Why Side*). Runs **3 times daily** (Morning, Afternoon, Evening) via GitHub Actions, producing ~50–58s vertical `1080×1920` animated explainers and uploading them directly to your YouTube channel via **YouTube Data API v3**.

## What the Pipeline Does Automatically

1. **Daily Topic Selection & Infinite Expansion** (`src/topic_finder.py`):
   - Picks non-repeating topics from `data/topics_bank.json` matched to **Morning** (*Everyday Engineering*), **Afternoon** (*Human Body & Brain*), and **Evening** (*Hidden Physics*).
   - Automatically generates brand-new viral `<60s` scripts via **Gemini** (`GEMINI_API_KEY`) or **OpenAI** (`OPENAI_API_KEY`) once the starter bank is published, and tracks every upload in `data/published_history.json`.
2. **Deep, Expressive Male Narration + Exact Word Sync** (`src/tts_engine.py`):
   - Uses `en-US-ChristopherNeural` (`-12Hz` pitch) with dynamic per-beat prosody and millisecond **`WordBoundary`** timestamps (with optional `ELEVENLABS_API_KEY` upgrade).
   - Strictly enforces YouTube Shorts' `<60s` limit (~52–58s sweet spot).
3. **Multi-Scene Video B-Roll & 3D Cutaways** (`src/broll_engine.py`, `src/motion_overlays.py`, `src/animator.py`):
   - Full-bleed `1080×1920` 30fps multi-scene video cuts every 5–7s with smooth cross-dissolves, live animated physics overlays, frosted telemetry chips, and millisecond-synced floating captions.
   - Automatically pulls curated HD motion video B-roll via **Pexels** (`PEXELS_API_KEY`) or **Pixabay** (`PIXABAY_API_KEY`), with local 3D cutaways and luma-checked Wikimedia Commons video clips as built-in fallbacks.
4. **Scene-Matched Foley SFX + Broadcast Audio Mastering** (`src/sound_design.py`):
   - Generates per-beat environmental sound matching the visuals (`cabin_wind`, `pressure_hiss`, `glass_crack`, `frost_mist`, `birds_chirping`, `night_traffic`, `electric_hum`, `bone_sub`, etc.) layered with a subtle cinematic underscore.
   - Sample-exact mastering locks active narration loud & clear (`-13.5 dBFS`) with rich `95 Hz` / `180 Hz` chest warmth while keeping background ambience steady (`-31.0 dBFS`) right through the final frame.
5. **Direct Hands-Free YouTube Publishing** (`src/youtube_uploader.py`, `.github/workflows/daily-shorts.yml`):
   - Uploads MP4 + SEO title, description, tags, and custom thumbnail directly to your YouTube channel at **8:00 AM**, **1:00 PM**, and **7:00 PM EST** daily.

---

## Quick Local Run

```bash
pip install -r requirements.txt
cp .env.example .env
# Render Morning, Afternoon, and Evening Shorts locally:
python3 src/pipeline.py --all-slots
```

---

## 10-Minute Setup to Enable Direct 3x/Day YouTube Uploads

### Step 1 — Create Your YouTube Channel
1. Create a channel at [youtube.com/channel_switcher](https://www.youtube.com/channel_switcher):
   - Name: **The Hidden Layer** · Handle: `@TheHiddenLayer`
   - Upload `assets/brand/channel_avatar.jpg` (profile photo) and `assets/brand/channel_banner.jpg` (banner).
2. Verify your phone number in **YouTube Studio → Settings → Channel → Feature eligibility** (unlocks custom thumbnails).

### Step 2 — Create Google Cloud OAuth Credentials
1. Open [Google Cloud Console](https://console.cloud.google.com/) → create a project → enable **YouTube Data API v3**.
2. Go to **APIs & Services → OAuth consent screen** → choose **External** → add your Gmail as a **Test User**.
3. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID → Desktop app** → download `client_secret.json`.
4. Run once on your computer:
   ```bash
   pip install google-auth-oauthlib
   python3 src/auth_youtube.py --client-secrets client_secret.json
   ```
   Sign into your new YouTube channel account in the browser and copy the 3 printed credentials.

### Step 3 — Add Repository Secrets on GitHub
Go to **Settings → Secrets and variables → Actions → New repository secret** and add:

| Secret Name | Required? | Purpose |
| :--- | :---: | :--- |
| `YOUTUBE_CLIENT_ID` | **Required** | YouTube Data API v3 OAuth client ID |
| `YOUTUBE_CLIENT_SECRET` | **Required** | YouTube Data API v3 OAuth client secret |
| `YOUTUBE_REFRESH_TOKEN` | **Required** | Long-lived refresh token from `src/auth_youtube.py` |
| `GEMINI_API_KEY` *(or `OPENAI_API_KEY`)* | Recommended | Unlimited automatic daily topic & script generation |
| `PEXELS_API_KEY` *(or `PIXABAY_API_KEY`)* | Recommended | Free curated HD vertical motion video B-roll per beat |
| `ELEVENLABS_API_KEY` | Optional | Commercial studio voiceover upgrade |

Once added, go to the **Actions** tab → **Daily 3x YouTube Shorts Publisher** → click **Run workflow** to test your first live Short immediately!
