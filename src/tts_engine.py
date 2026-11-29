"""
Deep, Expressive Male Narrator TTS Engine for The Hidden Layer.
- Primary (free): Microsoft `en-US-RogerNeural` (deep, lively manly baritone)
  with dynamic per-beat prosody (pitch/rate variation across hook, tension,
  explanation, and mic-drop payoff so narration sounds human, never monotone!)
  and exact millisecond `WordBoundary` timestamps.
- Optional Pro Tier: ElevenLabs API (`ELEVENLABS_API_KEY`) with character-to-word
  alignment when configured.
- Cleanly decodes every beat to 48kHz stereo PCM WAV (zero pitch/speed drift)
  and enforces the <58.8s YouTube Shorts length guard.
"""

import asyncio
import base64
import json
import os
import re
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Tuple

import edge_tts
import numpy as np
import requests

SAMPLE_RATE = 48000
DEFAULT_VOICE = os.getenv("TTS_VOICE", "en-US-ChristopherNeural")
DEFAULT_BASE_PITCH = int(os.getenv("TTS_PITCH_HZ", "-12"))
DEFAULT_BASE_RATE = int(os.getenv("TTS_RATE_PCT", "0"))
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB")  # Adam (deep male)


def _format_signed(val: int, unit: str) -> str:
    return f"+{val}{unit}" if val >= 0 else f"{val}{unit}"


def _beat_prosody(beat_idx: int, total_beats: int, base_rate: int, base_pitch: int) -> Tuple[str, str]:
    """
    Give each narrative beat subtle human prosody variation so the narrator sounds
    expressive and dramatic rather than flat/monotone:
      - Beat 0 (Hook): slightly deeper & measured for instant intrigue
      - Middle beats: engaging conversational flow with slight momentum on reveals
      - Final beat (Payoff): deeper, unhurried mic-drop delivery
    """
    if beat_idx == 0:
        r, p = base_rate - 2, base_pitch - 1
    elif beat_idx == total_beats - 1:
        r, p = base_rate - 3, base_pitch - 2
    elif beat_idx == total_beats - 3:
        # Climax / fail-safe reveal beat
        r, p = base_rate + 3, base_pitch + 1
    elif beat_idx % 2 == 1:
        r, p = base_rate + 1, base_pitch
    else:
        r, p = base_rate + 2, base_pitch - 1
    return _format_signed(r, "%"), _format_signed(p, "Hz")


async def _synth_edge_with_boundaries(
    text: str, out_mp3: Path, voice: str, rate: str, pitch: str
) -> List[Dict[str, Any]]:
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        pitch=pitch,
        boundary="WordBoundary",
    )
    word_events: List[Dict[str, Any]] = []
    with out_mp3.open("wb") as audio_file:
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_file.write(chunk["data"])
            elif ctype == "WordBoundary":
                start = chunk["offset"] / 1e7
                dur = chunk["duration"] / 1e7
                word_events.append(
                    {
                        "word": chunk["text"],
                        "start": start,
                        "end": start + dur,
                    }
                )
    if not out_mp3.exists() or out_mp3.stat().st_size < 1000:
        raise RuntimeError("Edge-TTS produced empty audio")
    return word_events


def _synth_elevenlabs_with_timestamps(text: str, out_mp3: Path) -> List[Dict[str, Any]]:
    """Optional ultra-realistic ElevenLabs narrator with exact word timestamps."""
    api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}/with-timestamps"
    resp = requests.post(
        url,
        headers={"xi-api-key": api_key, "Content-Type": "application/json"},
        json={
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.42, "similarity_boost": 0.80, "style": 0.35},
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    out_mp3.write_bytes(base64.b64decode(data["audio_base64"]))

    # Reconstruct word boundaries from character-level alignment
    align = data.get("alignment", {})
    chars = align.get("characters", [])
    starts = align.get("character_start_times_seconds", [])
    ends = align.get("character_end_times_seconds", [])
    words: List[Dict[str, Any]] = []
    cur_chars: List[str] = []
    w_start = 0.0
    w_end = 0.0
    for ch, st, en in zip(chars, starts, ends):
        if ch.isspace():
            if cur_chars:
                words.append({"word": "".join(cur_chars), "start": w_start, "end": w_end})
                cur_chars = []
        else:
            if not cur_chars:
                w_start = st
            cur_chars.append(ch)
            w_end = en
    if cur_chars:
        words.append({"word": "".join(cur_chars), "start": w_start, "end": w_end})
    return words


def _decode_to_pcm48k_stereo(src_path: Path, dst_wav: Path) -> np.ndarray:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(src_path),
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(dst_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    with wave.open(str(dst_wav), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2)


def _trim_trailing_silence(
    samples: np.ndarray,
    last_word_end: float,
    tail_pad_sec: float = 0.09,
) -> np.ndarray:
    if last_word_end <= 0:
        return samples
    keep_samples = int((last_word_end + tail_pad_sec) * SAMPLE_RATE)
    if 0 < keep_samples < len(samples):
        trimmed = samples[:keep_samples].copy()
        fade_n = min(int(0.015 * SAMPLE_RATE), len(trimmed))
        if fade_n > 0:
            fade = np.linspace(1.0, 0.0, fade_n).reshape(-1, 1)
            trimmed[-fade_n:] = (trimmed[-fade_n:].astype(np.float64) * fade).astype(np.int16)
        return trimmed
    return samples


def _synth_espeak_fallback(text: str, out_wav: Path) -> List[Dict[str, Any]]:
    bin_name = "espeak-ng" if shutil.which("espeak-ng") else "espeak"
    tmp_wav = out_wav.with_suffix(".raw.wav")
    subprocess.run(
        [bin_name, "-v", "en-us+m3", "-s", "158", "-p", "34", "-w", str(tmp_wav), text],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    samples = _decode_to_pcm48k_stereo(tmp_wav, out_wav)
    tmp_wav.unlink(missing_ok=True)
    dur = len(samples) / SAMPLE_RATE
    words = text.split()
    weights = [max(1, len(re.findall(r"[aeiouy]+", w.lower()))) for w in words]
    total_w = max(1, sum(weights))
    cursor = 0.05
    usable = max(0.2, dur - 0.1)
    events: List[Dict[str, Any]] = []
    for w, wt in zip(words, weights):
        wdur = usable * (wt / total_w)
        events.append({"word": w, "start": cursor, "end": cursor + wdur})
        cursor += wdur
    return events


def _synthesize_pass(
    beats: List[Dict[str, Any]],
    work_dir: Path,
    voice: str,
    base_rate: int,
    base_pitch: int,
    pause_sec: float = 0.24,
    outro_tail_sec: float = 0.30,
) -> Tuple[Path, List[Dict[str, Any]], List[Dict[str, Any]], float]:
    work_dir.mkdir(parents=True, exist_ok=True)
    chunks: List[np.ndarray] = []
    timed_beats: List[Dict[str, Any]] = []
    all_words: List[Dict[str, Any]] = []

    lead_samples = int(0.14 * SAMPLE_RATE)
    chunks.append(np.zeros((lead_samples, 2), dtype=np.int16))
    sample_cursor = lead_samples
    pause_samples = int(pause_sec * SAMPLE_RATE)

    use_eleven = bool(os.getenv("ELEVENLABS_API_KEY", "").strip())
    use_edge = True
    n_beats = len(beats)

    for idx, beat in enumerate(beats):
        mp3_path = work_dir / f"beat_{idx:02d}.mp3"
        wav_path = work_dir / f"beat_{idx:02d}.wav"
        rate_str, pitch_str = _beat_prosody(idx, n_beats, base_rate, base_pitch)
        word_events: List[Dict[str, Any]] = []

        if use_eleven:
            try:
                word_events = _synth_elevenlabs_with_timestamps(beat["narration"], mp3_path)
                samples = _decode_to_pcm48k_stereo(mp3_path, wav_path)
            except Exception as exc:
                print(f"[tts] ElevenLabs error ({exc}); falling back to {voice}.")
                use_eleven = False

        if not use_eleven:
            if use_edge:
                try:
                    word_events = asyncio.run(
                        _synth_edge_with_boundaries(
                            beat["narration"], mp3_path, voice, rate_str, pitch_str
                        )
                    )
                    samples = _decode_to_pcm48k_stereo(mp3_path, wav_path)
                except Exception as exc:
                    print(f"[tts] Edge-TTS unavailable ({type(exc).__name__}); using offline fallback.")
                    use_edge = False
                    word_events = _synth_espeak_fallback(beat["narration"], wav_path)
                    samples = _decode_to_pcm48k_stereo(wav_path, wav_path)
            else:
                word_events = _synth_espeak_fallback(beat["narration"], wav_path)
                samples = _decode_to_pcm48k_stereo(wav_path, wav_path)

        last_end = word_events[-1]["end"] if word_events else (len(samples) / SAMPLE_RATE)
        samples = _trim_trailing_silence(samples, last_end, tail_pad_sec=0.09)

        beat_start_sec = sample_cursor / SAMPLE_RATE
        beat_dur_sec = len(samples) / SAMPLE_RATE
        beat_end_sec = beat_start_sec + beat_dur_sec

        shifted_words: List[Dict[str, Any]] = []
        for we in word_events:
            item = {
                "word": we["word"],
                "start": round(beat_start_sec + we["start"], 4),
                "end": round(beat_start_sec + we["end"], 4),
                "beat_index": idx,
            }
            shifted_words.append(item)
            all_words.append(item)

        timed_beats.append(
            {
                **beat,
                "index": idx,
                "start": round(beat_start_sec, 4),
                "end": round(beat_end_sec, 4),
                "duration": round(beat_dur_sec, 4),
                "words": shifted_words,
            }
        )

        chunks.append(samples)
        sample_cursor += len(samples)

        if idx < n_beats - 1:
            chunks.append(np.zeros((pause_samples, 2), dtype=np.int16))
            sample_cursor += pause_samples

    outro_samples = int(outro_tail_sec * SAMPLE_RATE)
    chunks.append(np.zeros((outro_samples, 2), dtype=np.int16))

    full_pcm = np.vstack(chunks)
    voice_wav = work_dir / "voiceover_48k.wav"
    with wave.open(str(voice_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(full_pcm.tobytes())

    total_duration = len(full_pcm) / SAMPLE_RATE
    (work_dir / "word_timings.json").write_text(
        json.dumps({"duration": total_duration, "voice": voice, "words": all_words}, indent=2),
        encoding="utf-8",
    )
    return voice_wav, timed_beats, all_words, total_duration


def generate_voiceover(
    beats: List[Dict[str, Any]],
    work_dir: Path,
    voice: str = DEFAULT_VOICE,
    base_rate: int = DEFAULT_BASE_RATE,
    base_pitch: int = DEFAULT_BASE_PITCH,
) -> Tuple[Path, List[Dict[str, Any]], List[Dict[str, Any]], float]:
    """
    Generate deep, expressive 48kHz stereo male narration with exact word timings.
    Automatically adjusts base pacing slightly if duration exceeds 58.8s.
    """
    for rate_bump in (0, 5, 10, 15):
        voice_wav, timed_beats, all_words, total_dur = _synthesize_pass(
            beats=beats,
            work_dir=work_dir,
            voice=voice,
            base_rate=base_rate + rate_bump,
            base_pitch=base_pitch,
        )
        if total_dur <= 58.8:
            return voice_wav, timed_beats, all_words, total_dur
        print(f"[tts] Duration {total_dur:.2f}s exceeded 58.8s at +{rate_bump}%; tightening pacing...")

    raise ValueError(
        f"Voiceover duration {total_dur:.2f}s still exceeds 58.8s YouTube Shorts limit."
    )
