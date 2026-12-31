#!/usr/bin/env python3
"""Generate separate section SVGs (assets/stats.svg, assets/orgs.svg) from assets/data.json."""

import base64
import html
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "assets" / "data.json"
STATS_OUT = ROOT / "assets" / "stats.svg"
ORGS_OUT = ROOT / "assets" / "orgs.svg"

ORGS = [
    "raspberrypi",
    "canonical",
    "i-am-bee",
    "LMCache",
    "sgl-project",
    "vllm-project",
]


def fetch_org_logo_b64(org: str) -> str | None:
    url = f"https://github.com/{org}.png?size=40"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "sudobrrr-readme-builder"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            return base64.b64encode(resp.read()).decode("ascii")
    except Exception:
        return None


def build_stats_svg(data: dict) -> str:
    W, H = 560, 373
    PAD = 24
    RW = W - PAD * 2
    login = data.get("login", "sudobrrr")
    st = data.get("stats", {})
    years = data.get("years", [])

    # Stats row
    stat_items = [
        (f"{int(st.get('contributions', 0)):,}", "CONTRIBUTIONS"),
        (f"{int(st.get('commits', 0)):,}", "COMMITS"),
        (f"{int(st.get('prs', 0)):,}", "PULL REQUESTS"),
        (f"{int(st.get('repos', 0)):,}", "PUBLIC REPOS"),
    ]
    stats_svg = []
    col_w = RW / 4
    for i, (val, label) in enumerate(stat_items):
        sx = PAD + i * col_w
        stats_svg.append(
            f'<text class="sans" x="{sx:.1f}" y="138" font-size="28" font-weight="700" fill="#f2f0e8">{val}</text>'
        )
        stats_svg.append(
            f'<text class="ui" x="{sx:.1f}" y="155" font-size="9.5" fill="#7c7870">{label}</text>'
        )

    sub_stats = (
        f"{st.get('merged', 0)} merged · {st.get('upstream_merged', 0)} merged upstream · "
        f"{st.get('open', 0)} open · {st.get('issues', 0)} issues"
    )

    # Contributions bar chart
    chart_svg = []
    if years:
        y_first, y_last = years[0][0], years[-1][0]
        total_c = f"{int(st.get('contributions', 0)):,} TOTAL"
        chart_svg.append(
            f'<text class="ui" x="{PAD}" y="218" font-size="10" fill="#9a958c">CONTRIBUTIONS / {y_first}—{y_last}</text>'
        )
        chart_svg.append(
            f'<text class="ui" x="{W - PAD}" y="218" font-size="10" text-anchor="end" fill="#f2f0e8">{total_c}</text>'
        )

        base_y = 338
        max_h = 88.0
        max_v = max(1, max(v for _, v in years))
        peak_i = max(range(len(years)), key=lambda k: years[k][1])
        peak_y, peak_v = years[peak_i]
        cur_y, cur_v = years[-1]

        bar_area_w = 328.0
        step = bar_area_w / max(1, len(years))
        bw = min(21.0, step * 0.56)

        chart_svg.append(
            f'<rect x="{PAD}" y="{base_y}" width="{bar_area_w - 6:.1f}" height="1" fill="#282825"/>'
        )
        for i, (yr, v) in enumerate(years):
            bx = PAD + i * step
            if v == 0:
                chart_svg.append(
                    f'<rect x="{bx + bw / 2 - 1:.1f}" y="{base_y - 3}" width="2" height="2" fill="#44423d"/>'
                )
            else:
                bh = max(4.0, (v / max_v) * max_h)
                by = base_y - bh
                if i == peak_i:
                    fill = "#93b4ff"
                elif i == len(years) - 1:
                    fill = "#f2f0e8"
                else:
                    fill = "#5f636e"
                chart_svg.append(
                    f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{fill}"/>'
                )
            lbl_col = "#f2f0e8" if i == len(years) - 1 else "#6f6b63"
            chart_svg.append(
                f'<text class="ui" x="{bx + bw / 2:.1f}" y="{base_y + 16}" font-size="9.5" text-anchor="middle" fill="{lbl_col}">{str(yr)[-2:]}</text>'
            )

        info_x = PAD + bar_area_w + 18
        chart_svg.append(
            f'<text class="ui" x="{info_x:.1f}" y="288" font-size="10" fill="#7c7870">PEAK / <tspan fill="#f2f0e8">{peak_y} — {peak_v}</tspan></text>'
        )
        chart_svg.append(
            f'<text class="ui" x="{info_x:.1f}" y="308" font-size="10" fill="#7c7870">{cur_y} — <tspan fill="#93b4ff">{cur_v}</tspan></text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{html.escape(login)} GitHub stats and contributions">
  <style>
    .sans{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}}
    .ui{{font-family:'JetBrains Mono','Fira Code','SF Mono',Consolas,monospace;letter-spacing:1.1px}}
  </style>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="#0b0b0a" stroke="#282825"/>
  <text class="sans" x="{PAD}" y="66" font-size="44" font-weight="700" letter-spacing="-1" fill="#f2f0e8">{html.escape(login)}</text>
  <text class="ui" x="{W - PAD}" y="64" font-size="13" text-anchor="end" fill="#9a958c">engineer</text>
  <rect x="{PAD}" y="90" width="{RW}" height="1" fill="#22221f"/>
  {"".join(stats_svg)}
  <text class="ui" x="{PAD}" y="176" font-size="10" fill="#7c7870">{html.escape(sub_stats)}</text>
  <rect x="{PAD}" y="192" width="{RW}" height="1" fill="#22221f"/>
  {"".join(chart_svg)}
</svg>
'''


def build_orgs_svg() -> str:
    W, H = 928, 84
    PAD = 18
    pill_y = 36
    pill_h = 32
    inner_w = W - PAD * 2
    gap = 8

    labels = [f"@{o}" for o in ORGS]
    weights = [len(lb) + 5.5 for lb in labels]
    total_w_units = sum(weights)
    avail_w = inner_w - gap * (len(ORGS) - 1)

    clip_defs = []
    pills_svg = []
    cx = float(PAD)
    for idx, (org, lbl, wt) in enumerate(zip(ORGS, labels, weights)):
        pw = avail_w * (wt / total_w_units)
        pills_svg.append(
            f'<rect x="{cx:.1f}" y="{pill_y}" width="{pw:.1f}" height="{pill_h}" rx="7" fill="#151514" stroke="#2c2c28"/>'
        )
        logo_b64 = fetch_org_logo_b64(org)
        lx = cx + 8
        ly = pill_y + 6
        if logo_b64:
            cid = f"oc{idx}"
            clip_defs.append(
                f'<clipPath id="{cid}"><rect x="{lx:.1f}" y="{ly}" width="20" height="20" rx="4"/></clipPath>'
            )
            pills_svg.append(
                f'<image href="data:image/png;base64,{logo_b64}" x="{lx:.1f}" y="{ly}" width="20" height="20" clip-path="url(#{cid})"/>'
            )
        else:
            pills_svg.append(
                f'<rect x="{lx:.1f}" y="{ly}" width="20" height="20" rx="4" fill="#262830"/>'
            )
            pills_svg.append(
                f'<text class="ui" x="{lx + 10:.1f}" y="{ly + 13.5}" font-size="10" text-anchor="middle" fill="#93b4ff">{org[0].upper()}</text>'
            )
        pills_svg.append(
            f'<text class="org" x="{lx + 27:.1f}" y="{pill_y + 20}" font-size="11.5" fill="#e5e2da">{html.escape(lbl)}</text>'
        )
        cx += pw + gap

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Organisations contributed to">
  <defs>{"".join(clip_defs)}</defs>
  <style>
    .ui{{font-family:'JetBrains Mono','Fira Code','SF Mono',Consolas,monospace;letter-spacing:1.1px}}
    .org{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;font-weight:500}}
  </style>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="#0b0b0a" stroke="#282825"/>
  <text class="ui" x="{PAD}" y="22" font-size="9.5" fill="#7c7870">CONTRIBUTED / RAISED PRS TO</text>
  <text class="ui" x="{W - PAD}" y="22" font-size="9.5" text-anchor="end" fill="#5f5c56">{len(ORGS)} ORGANISATIONS</text>
  {"".join(pills_svg)}
</svg>
'''


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    stats_svg = build_stats_svg(data)
    orgs_svg = build_orgs_svg()
    STATS_OUT.write_text(stats_svg, encoding="utf-8")
    ORGS_OUT.write_text(orgs_svg, encoding="utf-8")
    print(f"Wrote {STATS_OUT} ({STATS_OUT.stat().st_size:,} bytes)")
    print(f"Wrote {ORGS_OUT} ({ORGS_OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
