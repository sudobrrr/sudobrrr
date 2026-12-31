#!/usr/bin/env python3
"""Convert assets/pp.jpg into a lightweight, GitHub-README-optimized animated ASCII SVG."""

import html
from pathlib import Path
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "pp.jpg"
OUT = ROOT / "assets" / "pp.svg"

# High-detail grid tuned for compact SVG size & fast GitHub camo rendering
COLS = 132
ROWS = 76
PAD_X = 20
TOP_BAR = 44
BOT_BAR = 34
PORTRAIT_W = 600
PORTRAIT_H = 600
W = PORTRAIT_W + PAD_X * 2  # 640
H = TOP_BAR + PORTRAIT_H + BOT_BAR  # 678

CELL_W = PORTRAIT_W / COLS
CELL_H = PORTRAIT_H / ROWS
FONT_SIZE = 7.2

RAMP = " .':,;~-=+*!?%#&$@"
N_COLORS = 24
BANDS = 6


def build_svg(src_path: Path, out_path: Path) -> None:
    img = Image.open(src_path).convert("RGB")
    img = ImageEnhance.Contrast(img).enhance(1.20)
    img = ImageEnhance.Sharpness(img).enhance(1.35)

    small = img.resize((COLS, ROWS), Image.Resampling.LANCZOS)

    # Quantize to N_COLORS
    q_img = small.quantize(colors=N_COLORS, method=Image.Quantize.MEDIANCUT)
    palette = q_img.getpalette()[: N_COLORS * 3]
    pal_idx = np.array(q_img, dtype=np.int32)
    rgb = np.array(small, dtype=np.float32)

    # Luminance + edge detail
    lum = (0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]) / 255.0
    gray = np.array(small.convert("L").filter(ImageFilter.FIND_EDGES), dtype=np.float32) / 255.0

    chars = np.empty((ROWS, COLS), dtype="<U1")
    for r in range(ROWS):
        for c in range(COLS):
            val = min(1.0, max(0.08, float(lum[r, c]) * 0.86 + float(gray[r, c]) * 0.28))
            chars[r, c] = RAMP[int(val * (len(RAMP) - 1))]

    # Smooth isolated 1-cell color speckles so <tspan> runs are longer & SVG is much smaller
    pal_rgb_arr = np.array(palette, dtype=np.float32).reshape(N_COLORS, 3)
    smoothed = pal_idx.copy()
    for r in range(ROWS):
        for c in range(1, COLS - 1):
            left, mid, right = pal_idx[r, c - 1], pal_idx[r, c], pal_idx[r, c + 1]
            if left == right and mid != left:
                # Merge isolated 1-px color island if color difference is modest
                dist = np.linalg.norm(pal_rgb_arr[mid] - pal_rgb_arr[left])
                if dist < 42.0:
                    smoothed[r, c] = left
    pal_idx = smoothed

    # Build compact CSS color classes (c0..c23)
    color_css = []
    pal_rgb = []
    for i in range(N_COLORS):
        pr, pg, pb = palette[i * 3 : i * 3 + 3]
        if pr < 24 and pg < 24 and pb < 28:
            pr, pg, pb = max(pr, 28), max(pg, 30), max(pb, 38)
        pal_rgb.append((pr, pg, pb))
        color_css.append(f".c{i}{{fill:#{pr:02x}{pg:02x}{pb:02x}}}")

    # Group rows into BANDS animated <g> layers (only 6 animated groups!)
    band_rows = [[] for _ in range(BANDS)]
    for r in range(ROWS):
        y = TOP_BAR + (r + 0.78) * CELL_H
        spans = []
        c = 0
        while c < COLS:
            ci = int(pal_idx[r, c])
            seg_chars = []
            while c < COLS and (int(pal_idx[r, c]) == ci or chars[r, c] == " "):
                seg_chars.append(chars[r, c])
                c += 1
            spans.append(f'<tspan class="c{ci}">{html.escape("".join(seg_chars), quote=False)}</tspan>')
        band_rows[r % BANDS].append(
            f'<text x="{PAD_X}" y="{y:.1f}" textLength="{PORTRAIT_W}" lengthAdjust="spacing">{"".join(spans)}</text>'
        )

    band_groups = "".join(
        f'<g class="w{b}">{"".join(band_rows[b])}</g>' for b in range(BANDS)
    )

    # Select ~28 crisp morphing highlight glyphs, grouped into just 3 animated <g> layers
    rng = np.random.default_rng(42)
    morph_glyphs = ["*", "+", "0", "1", "✦"]
    morph_groups = [[], [], []]
    count = 0
    for r in range(2, ROWS - 2, 2):
        for c in range(2, COLS - 2, 2):
            pr, pg, pb = pal_rgb[pal_idx[r, c]]
            l = lum[r, c]
            is_blue = pb > 145 and pb > pr + 45 and rng.random() < 0.045
            is_splatter = l > 0.83 and rng.random() < 0.075
            is_gold = pr > 150 and pg > 110 and pb < 100 and rng.random() < 0.16
            if is_blue or is_splatter or is_gold:
                g = morph_glyphs[int(rng.integers(0, len(morph_glyphs)))]
                x = PAD_X + c * CELL_W
                y_top = TOP_BAR + r * CELL_H
                y = TOP_BAR + (r + 0.78) * CELL_H
                morph_groups[count % 3].append(
                    f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{CELL_W:.1f}" height="{CELL_H:.1f}" fill="#0b0b0a"/>'
                    f'<text class="c{pal_idx[r, c]}" x="{x:.1f}" y="{y:.1f}">{html.escape(g, quote=False)}</text>'
                )
                count += 1

    morph_svg = "".join(
        f'<g class="m{i + 1}">{"".join(morph_groups[i])}</g>' for i in range(3)
    )

    wave_css = "".join(
        f".w{i}{{animation:wave 4.2s ease-in-out {-i * (4.2 / BANDS):.2f}s infinite}}"
        for i in range(BANDS)
    )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Animated ASCII portrait of sudobrrr">
  <defs>
    <clipPath id="pc"><rect x="{PAD_X}" y="{TOP_BAR}" width="{PORTRAIT_W}" height="{PORTRAIT_H}" rx="6"/></clipPath>
    <linearGradient id="sg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#5b8cff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#7aa7ff" stop-opacity=".12"/>
      <stop offset="100%" stop-color="#5b8cff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="vg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0b0b0a" stop-opacity=".35"/>
      <stop offset="12%" stop-color="#0b0b0a" stop-opacity="0"/>
      <stop offset="88%" stop-color="#0b0b0a" stop-opacity="0"/>
      <stop offset="100%" stop-color="#0b0b0a" stop-opacity=".45"/>
    </linearGradient>
  </defs>
  <style>
    .ui{{font-family:'JetBrains Mono','Fira Code','SF Mono',Consolas,monospace;font-size:10px;letter-spacing:1.4px}}
    .ascii{{font-family:'JetBrains Mono','Fira Code','SF Mono',Consolas,monospace;font-size:{FONT_SIZE}px;font-weight:600}}
    {"".join(color_css)}
    @keyframes wave{{0%,100%{{opacity:.85}}50%{{opacity:1}}}}
    {wave_css}
    @keyframes scan{{0%{{transform:translateY({TOP_BAR - 44}px)}}100%{{transform:translateY({TOP_BAR + PORTRAIT_H}px)}}}}
    .scan{{animation:scan 5.4s linear infinite}}
    @keyframes morph{{0%,64%,100%{{opacity:0}}72%,90%{{opacity:1}}}}
    .m1{{animation:morph 2.3s steps(1) 0s infinite}}
    .m2{{animation:morph 2.9s steps(1) .8s infinite}}
    .m3{{animation:morph 3.3s steps(1) 1.5s infinite}}
    @keyframes blink{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
    .cur{{animation:blink 1.1s steps(1) infinite}}
    @keyframes pdot{{0%,100%{{opacity:.35}}50%{{opacity:1}}}}
    .dot{{animation:pdot 2s ease-in-out infinite}}
  </style>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="#0b0b0a" stroke="#282825"/>
  <text class="ui" x="{PAD_X}" y="27" fill="#9a958c">FIG. 01 // SUDOBRRR</text>
  <text class="ui" x="{W - PAD_X - 12}" y="27" text-anchor="end" fill="#6f8cff">ASCII · ANIMATED</text>
  <rect class="cur" x="{W - PAD_X - 7}" y="18" width="6.5" height="10.5" fill="#6f8cff"/>
  <rect x="{PAD_X}" y="38" width="{PORTRAIT_W}" height="1" fill="#1e1e1c"/>
  <g clip-path="url(#pc)">
    <rect x="{PAD_X}" y="{TOP_BAR}" width="{PORTRAIT_W}" height="{PORTRAIT_H}" fill="#0b0b0a"/>
    <g class="ascii" xml:space="preserve">{band_groups}{morph_svg}</g>
    <rect class="scan" x="{PAD_X}" y="0" width="{PORTRAIT_W}" height="44" fill="url(#sg)"/>
    <rect x="{PAD_X}" y="{TOP_BAR}" width="{PORTRAIT_W}" height="{PORTRAIT_H}" fill="url(#vg)"/>
  </g>
  <rect x="{PAD_X}" y="{TOP_BAR + PORTRAIT_H + 6}" width="{PORTRAIT_W}" height="1" fill="#1e1e1c"/>
  <circle class="dot" cx="{PAD_X + 4}" cy="{H - 14}" r="3" fill="#4a6fe3"/>
  <text class="ui" x="{PAD_X + 14}" y="{H - 10.5}" fill="#9a958c">{COLS}×{ROWS} · {COLS * ROWS:,} CELLS</text>
  <text class="ui" x="{W - PAD_X}" y="{H - 10.5}" text-anchor="end" fill="#5f5c56">PURE SVG + CSS</text>
</svg>
'''
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes, {count} morph cells)")


if __name__ == "__main__":
    build_svg(SRC, OUT)
