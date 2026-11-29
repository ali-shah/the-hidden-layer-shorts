"""
Topic discovery & daily scheduler for The Hidden Layer.
Selects non-repeating topics for Morning, Afternoon, and Evening slots.
Supports automatic expansion via Gemini or OpenAI API when API keys are set.
"""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests

ROOT = Path(__file__).resolve().parent.parent
BANK_PATH = ROOT / "data" / "topics_bank.json"
HISTORY_PATH = ROOT / "data" / "published_history.json"


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _discover_topic_with_llm(slot: str, used_titles: List[str]) -> Optional[Dict[str, Any]]:
    """Generate a fresh <60s explainer topic via Gemini or OpenAI if configured."""
    pillar_map = {
        "morning": "Everyday Engineering (hidden mechanics of objects people use daily)",
        "afternoon": "Human Body & Brain (surprising biology or perception glitches)",
        "evening": "Hidden Physics & Nature (counterintuitive science reveals)",
    }
    pillar = pillar_map.get(slot, "Everyday Engineering")
    prompt = f"""You write viral <55-second YouTube Shorts scripts in the style of @WatchTheWhySide (The Why Side).
Create ONE completely original topic in the pillar: {pillar}.
Do NOT repeat any of these existing titles: {used_titles[-30:]}.

Rules:
- Total narration across all 7-8 beats MUST be 150 to 165 words (so it runs 52-58 seconds — close to 1 minute while staying strictly under 60s).
- Beat 1 MUST be an instant 0-3 second curiosity hook (no greetings, drop straight into a vivid everyday moment).
- Final beat MUST be a memorable one-sentence mic-drop callback.
- Return STRICT JSON only (no markdown fences) matching this schema:
{{
  "id": "kebab-case-slug",
  "slot_preference": "{slot}",
  "pillar": "{pillar.split(' (')[0]}",
  "title": "Curiosity-gap title under 55 chars",
  "hook": "Exact first beat narration",
  "thumbnail_headline": "3-5 ALL CAPS PUNCHY WORDS",
  "hero_image": "",
  "accent_color": "#FFB020",
  "secondary_color": "#38BDF8",
  "beats": [
    {{"label": "SHORT UPPERCASE LABEL", "diagram": "pressure_layers", "metric": "SHORT FACT METRIC", "video_query": "3-4 word video B-roll search query", "sound_cue": "one of: cabin_wind, pressure_hiss, mechanical_layers, air_bleed_hiss, glass_crack, frost_mist, jet_flyby, birds_chirping, phone_chime, mic_room, air_waves, bone_sub, night_traffic, electric_hum, bicycle_freewheel", "narration": "1-2 short punchy sentences."}}
  ],
  "seo": {{
    "description": "2-sentence SEO summary + CTA + #shorts #science #howthingswork #thehiddenlayer",
    "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "science shorts", "how things work"],
    "category_id": "28"
  }}
}}"""

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    raw_text = ""
    if gemini_key:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={gemini_key}"
        )
        resp = requests.post(
            url,
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=45,
        )
        resp.raise_for_status()
        raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    elif openai_key:
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {openai_key}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.9,
            },
            timeout=45,
        )
        resp.raise_for_status()
        raw_text = resp.json()["choices"][0]["message"]["content"]
    else:
        return None

    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip())
    return json.loads(cleaned)


def pick_topic_for_slot(slot: str, force_discover: bool = False) -> Dict[str, Any]:
    """Return the next unpublished topic for the given slot (morning/afternoon/evening)."""
    bank: List[Dict[str, Any]] = load_json(BANK_PATH, [])
    history: List[Dict[str, Any]] = load_json(HISTORY_PATH, [])
    used_ids = {item["id"] for item in history}
    used_titles = [item.get("title", "") for item in history] + [t.get("title", "") for t in bank]

    if not force_discover:
        # 1) Prefer an unpublished topic matching this slot
        for topic in bank:
            if topic["id"] not in used_ids and topic.get("slot_preference") == slot:
                return topic
        # 2) Otherwise pick any unpublished topic in the bank
        for topic in bank:
            if topic["id"] not in used_ids:
                return topic

    # 3) If bank is exhausted (or --discover requested), generate a brand-new topic via LLM
    generated = _discover_topic_with_llm(slot, used_titles)
    if generated:
        bank.append(generated)
        save_json(BANK_PATH, bank)
        return generated

    raise RuntimeError(
        "All topics in data/topics_bank.json have been published and no GEMINI_API_KEY "
        "or OPENAI_API_KEY is configured for automatic topic discovery."
    )


def mark_published(topic: Dict[str, Any], slot: str, youtube_id: Optional[str] = None) -> None:
    history: List[Dict[str, Any]] = load_json(HISTORY_PATH, [])
    history.append(
        {
            "id": topic["id"],
            "title": topic["title"],
            "slot": slot,
            "youtube_id": youtube_id,
            "published_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    save_json(HISTORY_PATH, history)
