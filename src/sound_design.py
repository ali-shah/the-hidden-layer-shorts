"""
Scene-Matched Foley SFX, Real Ambient Audio & Cinematic Underscore Engine
for The Hidden Layer.

For EVERY beat in a Short:
  - Generates or fetches environmental sound matching what is visually on screen
    (e.g., birds chirping, jet cabin rumble & altitude wind, pressurized air bleed
    hiss, glass fracture crack, deep skull sub-bass resonance, night traffic &
    passing cars, electromagnetic coil hum & relay clicks, bicycle freewheel ticks).
  - Smoothly crossfades scene ambience at every cut.
  - Layers a subtle cinematic documentary score underneath and sidechain-ducks
    both under a warm, deep manly broadcast vocal chain (-14 LUFS).
"""

import math
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import requests

SAMPLE_RATE = 48000
USER_AGENT = "TheHiddenLayerShortsBot/1.0 (https://github.com/the-hidden-layer)"


def _midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def _band_filter(signal: np.ndarray, lo_hz: float = 0.0, hi_hz: float = 0.0) -> np.ndarray:
    n = len(signal)
    if n < 8:
        return signal
    freqs = np.fft.rfftfreq(n, d=1.0 / SAMPLE_RATE)
    gain = np.ones_like(freqs)
    if hi_hz > 0:
        gain *= 1.0 / np.sqrt(1.0 + (freqs / max(20.0, hi_hz)) ** 4)
    if lo_hz > 0:
        gain *= 1.0 / np.sqrt(1.0 + (lo_hz / np.maximum(freqs, 1e-3)) ** 4)
        gain[0] = 0.0
    return np.fft.irfft(np.fft.rfft(signal) * gain, n=n)


def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray) -> None:
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    if peak > 0.96:
        scale = 0.96 / peak
        left = left * scale
        right = right * scale
    interleaved = np.empty((len(left) * 2,), dtype=np.int16)
    interleaved[0::2] = np.clip(left * 32767.0, -32768, 32767).astype(np.int16)
    interleaved[1::2] = np.clip(right * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(interleaved.tobytes())


def _fetch_real_ambient_audio(query: str, dur_sec: float, cache_dir: Path) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """Fetch a real recorded CC0/CC-BY ambient sound from Wikimedia Commons if available."""
    if not query:
        return None
    try:
        resp = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            headers={"User-Agent": USER_AGENT},
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": f"{query} filetype:audio",
                "gsrnamespace": 6,
                "gsrlimit": 4,
                "prop": "imageinfo",
                "iiprop": "url|mime|size",
                "format": "json",
            },
            timeout=10,
        )
        resp.raise_for_status()
        pages = resp.json().get("query", {}).get("pages", {})
        for p in pages.values():
            infos = p.get("imageinfo", [])
            if not infos:
                continue
            info = infos[0]
            url = info.get("url", "")
            size = info.get("size", 0)
            if not url or size > 10_000_000 or size < 10_000:
                continue
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=15)
            if r.status_code != 200:
                continue
            raw_path = cache_dir / f"sfx_{abs(hash(url)) % 99999}.ogg"
            wav_path = raw_path.with_suffix(".wav")
            raw_path.write_bytes(r.content)
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-stream_loop",
                    "-1",
                    "-i",
                    str(raw_path),
                    "-t",
                    f"{dur_sec:.2f}",
                    "-ar",
                    str(SAMPLE_RATE),
                    "-ac",
                    "2",
                    "-c:a",
                    "pcm_s16le",
                    str(wav_path),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            with wave.open(str(wav_path), "rb") as wf:
                data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32768.0
            if len(data) >= 2000:
                stereo = data.reshape(-1, 2)
                return stereo[:, 0], stereo[:, 1]
    except Exception:
        pass
    return None


def _synth_scene_foley(
    cue: str,
    n: int,
    rng: np.random.Generator,
    cache_dir: Path,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Synthesize realistic environmental / Foley audio matching the exact B-roll cue.
    """
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    dur_sec = n / SAMPLE_RATE
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    # Real recorded nature ambience for birds / wind if requested
    if cue == "birds_chirping":
        real = _fetch_real_ambient_audio("birds chirping garden", dur_sec, cache_dir)
        if real is not None:
            l, r = real
            m = min(n, len(l))
            left[:m] += l[:m] * 0.45
            right[:m] += r[:m] * 0.45
            return left, right
        # Procedural realistic multi-bird chirping + light breeze
        breeze = _band_filter(rng.normal(0, 1, n), lo_hz=180, hi_hz=900) * 0.08
        left += breeze
        right += breeze
        for _ in range(max(4, int(dur_sec * 2.2))):
            pos = int(rng.uniform(0.15, max(0.2, dur_sec - 0.3)) * SAMPLE_RATE)
            clen = int(rng.uniform(0.09, 0.22) * SAMPLE_RATE)
            if pos + clen >= n:
                continue
            ct = np.arange(clen, dtype=np.float64) / SAMPLE_RATE
            f0 = rng.uniform(2600, 4400)
            f1 = f0 + rng.uniform(-900, 1400)
            freq_sweep = np.linspace(f0, f1, clen) + 280 * np.sin(2 * math.pi * 24 * ct)
            phase = 2 * math.pi * np.cumsum(freq_sweep) / SAMPLE_RATE
            env = np.sin(np.linspace(0, math.pi, clen)) ** 1.4
            chirp = np.sin(phase) * env * 0.22
            pan = rng.uniform(0.2, 0.8)
            left[pos : pos + clen] += chirp * (1.0 - pan)
            right[pos : pos + clen] += chirp * pan
        return left, right

    if cue in ("cabin_wind", "jet_flyby"):
        # Authentic commercial jet cabin low turbine hum + high-altitude air rush
        n1 = rng.normal(0, 1, n)
        n2 = rng.normal(0, 1, n)
        cabin_rumble = _band_filter(n1, lo_hz=45, hi_hz=260) * 0.34
        wind_l = _band_filter(n1, lo_hz=350, hi_hz=1600) * (0.12 + 0.05 * np.sin(2 * math.pi * 0.35 * t))
        wind_r = _band_filter(n2, lo_hz=350, hi_hz=1600) * (0.12 + 0.05 * np.cos(2 * math.pi * 0.31 * t))
        turbine = (
            0.09 * np.sin(2 * math.pi * 88.0 * t)
            + 0.05 * np.sin(2 * math.pi * 176.5 * t)
            + 0.03 * np.sin(2 * math.pi * 264.0 * t)
        )
        swell = 0.65 + 0.45 * np.sin(np.linspace(0, math.pi, n)) if cue == "jet_flyby" else 1.0
        left = (cabin_rumble + wind_l + turbine) * swell
        right = (cabin_rumble + wind_r + turbine) * swell
        return left, right

    if cue in ("pressure_hiss", "air_bleed_hiss"):
        # Focused pressurized cabin air hiss / pinhole pneumatic flow
        n1 = rng.normal(0, 1, n)
        n2 = rng.normal(0, 1, n)
        lo, hi = (1200, 5200) if cue == "air_bleed_hiss" else (240, 2200)
        hiss_l = _band_filter(n1, lo_hz=lo, hi_hz=hi) * (0.22 + 0.07 * np.sin(2 * math.pi * 0.9 * t))
        hiss_r = _band_filter(n2, lo_hz=lo, hi_hz=hi) * (0.22 + 0.07 * np.cos(2 * math.pi * 0.8 * t))
        sub_load = 0.14 * np.sin(2 * math.pi * 62.0 * t)
        left = hiss_l + sub_load
        right = hiss_r + sub_load
        return left, right

    if cue in ("mechanical_layers", "plastic_tap"):
        # Clean studio mechanical separation clicks + subtle cabin presence
        air = _band_filter(rng.normal(0, 1, n), lo_hz=120, hi_hz=700) * 0.10
        left += air
        right += air
        click_times = [0.4, 1.3, 2.2, 3.6] if cue == "mechanical_layers" else [0.7, 2.4]
        for ct_sec in click_times:
            i0 = int(ct_sec * SAMPLE_RATE)
            clen = min(int(0.06 * SAMPLE_RATE), n - i0)
            if clen <= 0:
                continue
            ct = np.arange(clen, dtype=np.float64) / SAMPLE_RATE
            click = np.exp(-ct * 75.0) * (
                np.sin(2 * math.pi * 920 * ct) + 0.6 * np.sin(2 * math.pi * 2400 * ct)
            ) * 0.25
            left[i0 : i0 + clen] += click
            right[i0 : i0 + clen] += click
        return left, right

    if cue == "glass_crack":
        # Sharp high-frequency glass fracture burst + sudden altitude wind rush
        wind = _band_filter(rng.normal(0, 1, n), lo_hz=280, hi_hz=2400) * 0.20
        left += wind
        right += wind
        # Dramatic crack impact at 0.35s + secondary fracture ticks
        for offset, amp in [(0.35, 0.55), (0.48, 0.30), (0.62, 0.22), (0.95, 0.18)]:
            i0 = int(offset * SAMPLE_RATE)
            clen = min(int(0.18 * SAMPLE_RATE), n - i0)
            if clen <= 0:
                continue
            ct = np.arange(clen, dtype=np.float64) / SAMPLE_RATE
            burst = _band_filter(rng.normal(0, 1, clen), lo_hz=1800, hi_hz=8500) * np.exp(-ct * 28.0) * amp
            ping = np.sin(2 * math.pi * rng.uniform(3200, 5400) * ct) * np.exp(-ct * 22.0) * (amp * 0.4)
            left[i0 : i0 + clen] += burst + ping
            right[i0 : i0 + clen] += burst * 0.9 + ping
        return left, right

    if cue == "frost_mist":
        # Delicate icy crystal sparkle + soft vapor airflow
        mist = _band_filter(rng.normal(0, 1, n), lo_hz=1800, hi_hz=6200) * 0.14
        left += mist
        right += mist
        for _ in range(int(dur_sec * 4)):
            i0 = int(rng.uniform(0.1, max(0.2, dur_sec - 0.2)) * SAMPLE_RATE)
            clen = min(int(0.14 * SAMPLE_RATE), n - i0)
            if clen <= 0:
                continue
            ct = np.arange(clen, dtype=np.float64) / SAMPLE_RATE
            hz = rng.uniform(3400, 6200)
            shimmer = np.sin(2 * math.pi * hz * ct) * np.exp(-ct * 24.0) * 0.11
            pan = rng.uniform(0.2, 0.8)
            left[i0 : i0 + clen] += shimmer * (1.0 - pan)
            right[i0 : i0 + clen] += shimmer * pan
        return left, right

    if cue in ("phone_chime", "mic_room", "air_waves"):
        # Soft room tone + subtle acoustic air / smartphone chime on beat start
        room = _band_filter(rng.normal(0, 1, n), lo_hz=90, hi_hz=950) * 0.10
        left += room
        right += room
        if cue == "phone_chime":
            for i_note, (st, hz) in enumerate([(0.20, 880.0), (0.34, 1318.5)]):
                i0 = int(st * SAMPLE_RATE)
                clen = min(int(0.32 * SAMPLE_RATE), n - i0)
                if clen > 0:
                    ct = np.arange(clen, dtype=np.float64) / SAMPLE_RATE
                    tone = np.sin(2 * math.pi * hz * ct) * np.exp(-ct * 11.0) * 0.24
                    left[i0 : i0 + clen] += tone
                    right[i0 : i0 + clen] += tone
        return left, right

    if cue == "bone_sub":
        # Deep warm internal skull/chest resonant bass vibration
        sub = (
            0.26 * np.sin(2 * math.pi * 68.0 * t)
            + 0.16 * np.sin(2 * math.pi * 102.0 * t)
            + 0.08 * np.sin(2 * math.pi * 136.0 * t)
        ) * (0.75 + 0.25 * np.sin(2 * math.pi * 1.4 * t))
        left += sub
        right += sub
        return left, right

    if cue in ("night_traffic", "bicycle_freewheel"):
        # Realistic nighttime street ambience + soft passing car doppler / bike ticks
        city = _band_filter(rng.normal(0, 1, n), lo_hz=60, hi_hz=620) * 0.22
        left += city
        right += city
        if cue == "night_traffic":
            # Soft passing car tire whoosh sweeping left -> right
            pass_env = np.exp(-((t - dur_sec * 0.45) / 0.85) ** 2)
            car_noise = _band_filter(rng.normal(0, 1, n), lo_hz=140, hi_hz=1100) * pass_env * 0.28
            pan_r = np.clip(t / max(0.5, dur_sec), 0.15, 0.85)
            left += car_noise * (1.0 - pan_r)
            right += car_noise * pan_r
        else:
            # Subtle metallic bicycle freewheel clicks
            for k in range(int(dur_sec * 12)):
                i0 = int((k / 12.0) * SAMPLE_RATE)
                clen = min(int(0.012 * SAMPLE_RATE), n - i0)
                if clen > 0:
                    ct = np.arange(clen, dtype=np.float64) / SAMPLE_RATE
                    tick = np.sin(2 * math.pi * 3800 * ct) * np.exp(-ct * 260.0) * 0.14
                    left[i0 : i0 + clen] += tick
                    right[i0 : i0 + clen] += tick
        return left, right

    if cue == "electric_hum":
        # 60 Hz inductive coil hum + crisp traffic controller relay click
        hum = (
            0.14 * np.sin(2 * math.pi * 60.0 * t)
            + 0.09 * np.sin(2 * math.pi * 120.0 * t)
            + 0.05 * np.sin(2 * math.pi * 180.0 * t)
        )
        left += hum
        right += hum
        # Relay switch click at 0.55s and 2.5s
        for st in (0.55, 2.5):
            i0 = int(st * SAMPLE_RATE)
            clen = min(int(0.03 * SAMPLE_RATE), n - i0)
            if clen > 0:
                ct = np.arange(clen, dtype=np.float64) / SAMPLE_RATE
                rel = np.sin(2 * math.pi * 1950 * ct) * np.exp(-ct * 140.0) * 0.28
                left[i0 : i0 + clen] += rel
                right[i0 : i0 + clen] += rel
        return left, right

    # Subtle ambient air fallback
    air = _band_filter(rng.normal(0, 1, n), lo_hz=120, hi_hz=900) * 0.10
    return air, air


def generate_scene_soundscape(
    duration_sec: float,
    timed_beats: List[Dict[str, Any]],
    out_wav: Path,
    work_dir: Path,
    seed: int = 42,
) -> Path:
    """
    Build a rich dual-layer background soundtrack:
      Layer A: Per-beat scene-matched Foley & environmental ambience (crossfaded at cuts)
      Layer B: Subtle cinematic documentary underscore (warm pads + light pulse)
    """
    rng = np.random.default_rng(seed)
    n = int(math.ceil(duration_sec * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    sfx_cache = work_dir / "sfx_cache"
    sfx_cache.mkdir(parents=True, exist_ok=True)

    # === LAYER A: Scene-matched Foley & Ambient SFX per beat ===
    foley_l = np.zeros(n, dtype=np.float64)
    foley_r = np.zeros(n, dtype=np.float64)
    xfade = int(0.32 * SAMPLE_RATE)

    for idx, beat in enumerate(timed_beats):
        cue = beat.get("sound_cue", "cabin_wind")
        b_start = max(0, int(beat["start"] * SAMPLE_RATE) - (xfade // 2 if idx > 0 else 0))
        b_end = n if idx == len(timed_beats) - 1 else min(n, int(beat["end"] * SAMPLE_RATE) + xfade // 2)
        seg_n = b_end - b_start
        if seg_n <= 0:
            continue

        sl, sr = _synth_scene_foley(cue, seg_n, rng, sfx_cache)
        env = np.ones(seg_n, dtype=np.float64)
        f = min(xfade, seg_n // 3)
        if f > 0:
            if idx > 0:
                env[:f] = np.sin(np.linspace(0.0, math.pi / 2.0, f)) ** 2
            if idx < len(timed_beats) - 1:
                env[-f:] = np.cos(np.linspace(0.0, math.pi / 2.0, f)) ** 2

        foley_l[b_start:b_end] += sl * env
        foley_r[b_start:b_end] += sr * env

    # === LAYER B: Subtle Cinematic Documentary Underscore ===
    music_l = np.zeros(n, dtype=np.float64)
    music_r = np.zeros(n, dtype=np.float64)
    chords = [
        [38, 50, 57, 60, 64],  # Dm9
        [34, 46, 53, 57, 62],  # Bbmaj7
        [41, 53, 57, 60, 67],  # Fmaj9
        [36, 48, 55, 60, 62],  # Csus2
    ]
    chord_dur = 4.0
    for c_idx in range(int(math.ceil(duration_sec / chord_dur))):
        i0 = int(c_idx * chord_dur * SAMPLE_RATE)
        i1 = min(n, int((c_idx + 1) * chord_dur * SAMPLE_RATE))
        seg_n = i1 - i0
        if seg_n <= 0:
            continue
        seg_t = np.arange(seg_n, dtype=np.float64) / SAMPLE_RATE
        env = np.ones(seg_n, dtype=np.float64)
        fade = min(int(0.65 * SAMPLE_RATE), seg_n // 3)
        if fade > 0:
            env[:fade] = np.sin(np.linspace(0.0, math.pi / 2.0, fade)) ** 2
            if i1 < n:
                env[-fade:] = np.cos(np.linspace(0.0, math.pi / 2.0, fade)) ** 2

        sl = np.zeros(seg_n, dtype=np.float64)
        sr = np.zeros(seg_n, dtype=np.float64)
        for ni, midi in enumerate(chords[c_idx % len(chords)]):
            hz = _midi_to_hz(midi)
            wt = 0.24 if ni == 0 else (0.14 if ni == 1 else 0.09)
            ph_l = 2 * math.pi * (hz * 0.997) * seg_t + rng.uniform(0, 6.28)
            ph_r = 2 * math.pi * (hz * 1.003) * seg_t + rng.uniform(0, 6.28)
            sl += wt * (np.sin(ph_l) + 0.25 * np.sin(2 * ph_l))
            sr += wt * (np.sin(ph_r) + 0.25 * np.sin(2 * ph_r))
        music_l[i0:i1] += sl * env
        music_r[i0:i1] += sr * env

    music_l = _band_filter(music_l, lo_hz=45, hi_hz=760)
    music_r = _band_filter(music_r, lo_hz=45, hi_hz=760)

    # Combine Foley (prominent, scene-accurate) + Cinematic Pad (subtle emotional glue)
    left = foley_l * 0.68 + music_l * 0.28
    right = foley_r * 0.68 + music_r * 0.28

    # Smooth micro fade-in (0.20s) and crisp end fade-out (0.22s) so sound stays full to the end
    fi = min(int(0.20 * SAMPLE_RATE), n // 4)
    fo = min(int(0.22 * SAMPLE_RATE), n // 6)
    if fi > 0:
        left[:fi] *= np.linspace(0.0, 1.0, fi)
        right[:fi] *= np.linspace(0.0, 1.0, fi)
    if fo > 0:
        curve = np.linspace(1.0, 0.0, fo) ** 1.2
        left[-fo:] *= curve
        right[-fo:] *= curve

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    _write_stereo_wav(out_wav, left, right)
    return out_wav


def _read_stereo_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float64) / 32768.0


def _active_rms(stereo: np.ndarray, threshold: float = 0.015) -> float:
    """Measure RMS only over active frames (ignoring silent pauses between sentences)."""
    mono = np.mean(np.abs(stereo), axis=1)
    active = stereo[mono > threshold]
    if len(active) < 1000:
        active = stereo
    return float(np.sqrt(np.mean(active ** 2)))


def mix_voice_and_soundscape(
    voice_wav: Path,
    soundscape_wav: Path,
    out_m4a: Path,
) -> Path:
    """
    Master a loud, commanding, deep manly documentary narrator with rich chest
    resonance and crisp presence, mixed sample-for-sample with a steady,
    consistent background soundscape (-17 dB below active narration).
    Avoids FFmpeg loudnorm/amix tail-dropout completely so audio stays 100%
    present right through the final frame.
    """
    voiced_eq_wav = out_m4a.with_name("voice_polished.wav")
    # 1. Apply deep manly broadcast vocal chain (zero lookahead truncation)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(voice_wav),
            "-af",
            (
                "highpass=f=55,"
                "equalizer=f=95:t=q:w=1.0:g=4.5,"
                "equalizer=f=180:t=q:w=1.2:g=2.5,"
                "equalizer=f=3000:t=q:w=1.3:g=2.8,"
                "equalizer=f=6800:t=q:w=1.6:g=-1.8,"
                "acompressor=threshold=-20dB:ratio=3.0:attack=6:release=90:makeup=3dB"
            ),
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(voiced_eq_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 2. Sample-exact level-calibrated mix in NumPy
    v = _read_stereo_wav(voiced_eq_wav)
    bg = _read_stereo_wav(soundscape_wav)

    n = max(len(v), len(bg))
    if len(v) < n:
        v = np.vstack([v, np.zeros((n - len(v), 2), dtype=np.float64)])
    if len(bg) < n:
        bg = np.vstack([bg, np.zeros((n - len(bg), 2), dtype=np.float64)])

    # Normalize active speech to -13.5 dBFS RMS (loud & commanding)
    v_rms = _active_rms(v, threshold=0.015)
    target_v_rms = 10.0 ** (-13.5 / 20.0)
    v = v * (target_v_rms / max(v_rms, 1e-6))

    # Lock background soundscape at steady -31.0 dBFS RMS (17.5 dB below speech, constant)
    bg_rms = _active_rms(bg, threshold=0.002)
    target_bg_rms = 10.0 ** (-31.0 / 20.0)
    bg = bg * (target_bg_rms / max(bg_rms, 1e-6))

    mixed = v + bg
    # Transparent soft-clip limiter preserving headroom at -0.8 dBFS (0.91)
    mixed = 0.91 * np.tanh(mixed / 0.91)

    mixed_wav = out_m4a.with_name("master_mix_48k.wav")
    _write_stereo_wav(mixed_wav, mixed[:, 0], mixed[:, 1])

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(mixed_wav),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            str(SAMPLE_RATE),
            str(out_m4a),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return out_m4a
