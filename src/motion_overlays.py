"""
Real-time animated physics overlays, telemetry HUD callouts, and procedural
explainer motion layers drawn smoothly on top of full-bleed 9:16 B-roll
(inspired by @WatchTheWhySide's 3D documentary motion graphics).
"""

import math
from typing import Any, Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1080, 1920


def draw_beat_motion_overlay(
    frame: Image.Image,
    beat: Dict[str, Any],
    beat_prog: float,
    t: float,
    accent: Tuple[int, int, int],
    secondary: Tuple[int, int, int],
    f_metric_big: ImageFont.FreeTypeFont,
    f_metric_sub: ImageFont.FreeTypeFont,
) -> Image.Image:
    """
    Composite live animated physics elements (airflow particles, pressure arrows,
    sound waves, magnetic field pulses, and sleek callout metrics) directly over
    the full-bleed 9:16 scene.
    """
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    diagram = beat.get("diagram", "")

    # 1. Animated Physics Motion Layers specific to the beat's mechanism
    if diagram in ("pressure_layers", "cabin_force"):
        # Animated outward pressure arrows pushing right -> left across center
        for row_i in range(4):
            y = 640 + row_i * 150
            phase = (t * 1.4 + row_i * 0.25) % 1.0
            x_head = int(820 - phase * 360)
            x_tail = x_head + 130
            alpha = int(215 * math.sin(phase * math.pi))
            col = (*accent, alpha)
            od.line([(x_tail, y), (x_head, y)], fill=col, width=7)
            od.polygon(
                [(x_head - 22, y), (x_head + 8, y - 16), (x_head + 8, y + 16)],
                fill=col,
            )

    elif diagram == "three_panes":
        # Animated 3-layer highlight brackets sliding smoothly into place
        slide = min(1.0, beat_prog / 0.25)
        labels = ["OUTER", "MIDDLE", "INNER"]
        xs = [250, 540, 830]
        for idx, (lx, lbl) in enumerate(zip(xs, labels)):
            pop = max(0.0, min(1.0, (beat_prog - idx * 0.14) / 0.16))
            if pop <= 0:
                continue
            alpha = int(235 * pop)
            y = int(1180 + (1.0 - pop) * 30)
            col = accent if idx == 1 else secondary
            od.rounded_rectangle([lx - 86, y - 28, lx + 86, y + 28], radius=18, fill=(10, 15, 30, int(195 * pop)), outline=(*col, alpha), width=3)
            bb = f_metric_sub.getbbox(lbl)
            tw = bb[2] - bb[0]
            od.text((lx - tw // 2, y - 15), lbl, font=f_metric_sub, fill=(*col, alpha))

    elif diagram in ("breather_hole", "moisture_vent"):
        # Glowing airflow / moisture particles streaming smoothly through the breather pinhole
        for pi in range(18):
            p = (t * 0.65 + pi / 18.0) % 1.0
            # S-curve path converging near lower-center pinhole (x=540, y=1080)
            if diagram == "breather_hole":
                px = int(540 + 180 * math.sin(p * math.pi * 1.4) * (1.0 - 0.5 * p))
                py = int(1160 - p * 680)
                pcol = secondary
            else:
                px = int(470 + 140 * math.sin(p * math.pi * 1.2 + pi))
                py = int(480 + p * 740)
                pcol = secondary
            rad = 5 + (pi % 4) * 2
            alpha = int(225 * math.sin(p * math.pi))
            od.ellipse([px - rad * 2, py - rad * 2, px + rad * 2, py + rad * 2], fill=(*pcol, alpha // 4))
            od.ellipse([px - rad, py - rad, px + rad, py + rad], fill=(*pcol, alpha))

    elif diagram == "backup_pane":
        # Pulsing emerald shield sweep across the intact middle pane
        pulse = 0.5 + 0.5 * math.sin(t * 6.0)
        y_sweep = int(420 + ((t * 360) % 780))
        od.line([(560, y_sweep), (760, y_sweep)], fill=(34, 211, 153, int(130 + 90 * pulse)), width=5)

    elif diagram in ("sound_waves", "air_path", "bone_path", "bass_boost", "mic_strip", "ear_test"):
        # Animated acoustic wave rings + live dual-track frequency spectrum
        cx, cy = 540, 820
        is_bone = diagram in ("bone_path", "bass_boost", "ear_test")
        wcol = accent if is_bone else secondary
        # Expanding concentric sound pressure rings
        for ri in range(5):
            phase = (t * (0.75 if is_bone else 1.25) + ri * 0.2) % 1.0
            rad = int(50 + phase * 360)
            alpha = int(210 * (1.0 - phase))
            width = 7 if is_bone else 4
            od.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(*wcol, alpha), width=width)

        # Animated bass vs treble mini-EQ meter on upper right for bass_boost / mic_strip
        if diagram in ("bass_boost", "mic_strip"):
            box_x, box_y = 650, 440
            od.rounded_rectangle([box_x, box_y, box_x + 350, box_y + 190], radius=22, fill=(10, 15, 30, 195), outline=(*wcol, 210), width=3)
            hdr = "SKULL BASS BOOST" if diagram == "bass_boost" else "MIC (AIR ONLY)"
            od.text((box_x + 24, box_y + 18), hdr, font=f_metric_sub, fill=(*wcol, 245))
            for bi in range(10):
                bx = box_x + 30 + bi * 30
                if diagram == "bass_boost":
                    # Low freqs (left) boosted tall in amber
                    level = (0.95 - bi * 0.06) * (0.75 + 0.25 * math.sin(t * 9.0 + bi))
                    bcol = accent if bi < 4 else secondary
                else:
                    # Low freqs stripped away!
                    level = (0.18 if bi < 4 else 0.72) * (0.75 + 0.25 * math.sin(t * 9.0 + bi))
                    bcol = (100, 116, 139) if bi < 4 else secondary
                bh = int(16 + level * 95)
                od.rounded_rectangle([bx, box_y + 168 - bh, bx + 18, box_y + 168], radius=6, fill=(*bcol, 230))

    elif diagram in ("traffic_signal", "copper_loop", "magnetic_field", "eddy_currents", "bike_gap", "pro_tip"):
        # Animated octagonal inductive copper coil + pulsing electromagnetic field rings
        cx, cy = 540, 880
        # Draw pulsing magnetic field ripples radiating from the road loop
        for ri in range(4):
            phase = (t * 0.95 + ri * 0.25) % 1.0
            rx = int(130 + phase * 300)
            ry = int(75 + phase * 175)
            alpha = int(205 * (1.0 - phase))
            fcol = accent if diagram == "eddy_currents" else secondary
            od.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=(*fcol, alpha), width=5)

        # Live frequency shift indicator for magnetic_field / eddy_currents
        if diagram in ("magnetic_field", "eddy_currents", "bike_gap"):
            bx, by = 60, 440
            od.rounded_rectangle([bx, by, bx + 420, by + 150], radius=22, fill=(10, 15, 30, 200), outline=(*accent, 220), width=3)
            if diagram == "magnetic_field":
                freq_val = f"{50.0 + 0.1 * math.sin(t * 4):.1f} kHz"
                status = "IDLE FIELD · NO CAR"
                scol = secondary
            elif diagram == "eddy_currents":
                shift = min(1.0, beat_prog / 0.45)
                freq_val = f"{50.0 + shift * 6.4:.1f} kHz"
                status = "STEEL DETECTED → GREEN"
                scol = (34, 197, 94)
            else:
                freq_val = "50.1 kHz"
                status = "LOW METAL · IGNORED"
                scol = (248, 113, 113)
            od.text((bx + 26, by + 20), status, font=f_metric_sub, fill=(*scol, 250))
            od.text((bx + 26, by + 64), freq_val, font=f_metric_big, fill=(255, 255, 255, 255))

    # 2. Sleek Floating Telemetry / Fact Metric Chip (per-beat callout badge, top-left safe zone)
    metric = beat.get("metric", "")
    if metric:
        pop = min(1.0, beat_prog / 0.14)
        fade_out = 1.0 if beat_prog < 0.88 else max(0.0, (1.0 - beat_prog) / 0.12)
        vis = pop * fade_out
        if vis > 0.05:
            slide_x = int((1.0 - pop) * -45)
            mx = 58 + slide_x
            my = 265
            mb = f_metric_sub.getbbox(metric)
            mw = mb[2] - mb[0] + 54
            od.rounded_rectangle(
                [mx, my, mx + mw, my + 58],
                radius=16,
                fill=(10, 15, 30, int(195 * vis)),
                outline=(*accent, int(230 * vis)),
                width=2,
            )
            # Small glowing status dot
            od.ellipse([mx + 18, my + 22, mx + 32, my + 36], fill=(*accent, int(255 * vis)))
            od.text((mx + 42, my + 14), metric, font=f_metric_sub, fill=(248, 250, 252, int(250 * vis)))

    return Image.alpha_composite(frame.convert("RGBA"), overlay).convert("RGB")
