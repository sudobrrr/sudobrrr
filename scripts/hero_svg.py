#!/usr/bin/env python3
"""Build the static, lightweight README hero SVGs (light + dark) from live data.

No CSS animation, no scripts: fast on GitHub. Interactive ASCII rendering lives
on the GitHub Pages site (site/index.html).
"""
import html
import math
from datetime import datetime

W, H = 960, 640
PX, PY, PW, PH = 28, 116, 422, 492
FS, LH, CW = 5.6, 6.2, 3.08
COLS, ROWS = 128, 65
GW = COLS * CW
GX = PX + (PW - GW) / 2
GY = 148.0
GH = ROWS * LH

PALE = '#f2f0e8'
PALE_MID = '#9a958c'
PALE_DIM = '#5f5c56'
GLYPH_MID = '#8f8b81'
THEMES = {
    'light': {'card': '#fbfaf6', 'ink': '#111110', 'mid': '#6f6b63', 'faint': '#c9c4b9'},
    'dark': {'card': '#101010', 'ink': '#f1efe8', 'mid': '#938e84', 'faint': '#2c2a27'},
}


def f(v):
    if isinstance(v, str):
        return v
    s = ('%.3f' % v).rstrip('0').rstrip('.')
    return s if s not in ('-0', '') else '0'


def esc(s):
    return html.escape(str(s), quote=False)


def tx(s, x, y, size, cls, weight=None, anchor=None, extra=''):
    a = 'x="%s" y="%s" font-size="%s"' % (f(x), f(y), f(size))
    if weight:
        a += ' font-weight="%s"' % weight
    if anchor:
        a += ' text-anchor="%s"' % anchor
    return '<text %s class="%s"%s>%s</text>' % (a, cls, extra, esc(s))


def rule(x1, x2, y, cls='ff'):
    return '<rect class="%s" x="%s" y="%s" width="%s" height="1"/>' % (cls, f(x1), f(y), f(x2 - x1))


def fmt_int(n):
    return '{:,}'.format(int(n))


def date_label(iso):
    try:
        d = datetime.strptime(iso[:10], '%Y-%m-%d')
        return '%02d.%02d.%d' % (d.day, d.month, d.year)
    except Exception:
        return iso[:10]


def short_year(y):
    y = str(y)
    return y[-2:] if len(y) == 4 else y


def portrait_layers(grid):
    """grid: list of ROWS strings with chars ' ', '1', '0'. Returns SVG text rows."""
    if isinstance(grid, str):
        grid = grid.splitlines()

    def rows(cond, ch):
        out = []
        for r, row in enumerate(grid[:ROWS]):
            s = ''.join(ch if cond(c) else ' ' for c in row[:COLS])
            if not s.strip():
                continue
            cy = GY + (r + 0.5) * LH + 1.9
            out.append('<text x="%s" y="%s" textLength="%s" lengthAdjust="spacing">%s</text>' % (
                f(GX), f(cy), f(GW), s))
        return ''.join(out)

    return rows(lambda c: c == '0', '0'), rows(lambda c: c == '1', '1')


def build(theme, data, grid):
    th = THEMES[theme]
    login = data.get('login', 'sudobrrr')
    st = data.get('stats', {})
    years = data.get('years', [])
    pinned = data.get('pinned', [])
    orgs = data.get('orgs', [])
    stack = data.get('stack', [])
    snap = date_label(data.get('generated_at', ''))
    s = []

    # ---------------------------------------------------------------- header
    s.append(tx('PROOF / SYSTEMS BUILDER', 28, 34, 9.2, 'm fm ls14'))
    s.append(tx(login, 26, 89, 60, 's fi wmk', weight='700'))
    s.append(tx('LIVE FROM GITHUB / REFRESHED DAILY', 932, 36, 8.8, 'm fm ls13', anchor='end'))
    s.append(tx('Kernel patches. C/C++ systems. Renderers. Applied ML.', 932, 61, 10.6, 's fi', weight='500', anchor='end'))
    s.append(rule(28, 932, 100))

    # ---------------------------------------------------------------- panel
    s.append('<rect x="28" y="116" width="422" height="492" fill="#0b0b0a"/>')
    s.append('<rect x="28.5" y="116.5" width="421" height="491" fill="none" stroke="#ffffff" stroke-opacity=".10" stroke-width="1"/>')
    s.append(tx('FIG. 01 / ASCII PORTRAIT', 42, 137, 8.4, 'm ls14', extra=' fill="%s"' % PALE_MID))
    s.append(tx('128 × 65 · 0/1', 436, 137, 8.4, 'm ls12', anchor='end', extra=' fill="%s"' % PALE_MID))
    s.append('<rect x="42" y="566" width="394" height="1" fill="#3a3835" opacity=".8"/>')
    s.append(tx('FROM @%s AVATAR' % login, 42, 582, 8.0, 'm ls10', extra=' fill="%s"' % PALE_MID))
    s.append(tx('TEXT ONLY · 8,320 CELLS', 436, 582, 8.0, 'm ls10', anchor='end', extra=' fill="%s"' % PALE_DIM))
    z, o = portrait_layers(grid)
    s.append('<g class="m" font-size="%s" fill="%s" xml:space="preserve">%s</g>' % (f(FS), PALE, z))
    s.append('<g class="m" font-size="%s" fill="%s" xml:space="preserve">%s</g>' % (f(FS), GLYPH_MID, o))

    # ---------------------------------------------------------------- stats
    RX, RR = 470, 932
    cells = [fmt_int(st.get('contributions', 0)), fmt_int(st.get('commits', 0)),
             fmt_int(st.get('prs', 0)), fmt_int(st.get('repos', 0))]
    labels = ['CONTRIBUTIONS', 'COMMITS', 'PULL REQUESTS', 'PUBLIC REPOS']
    for i, (num, lab) in enumerate(zip(cells, labels)):
        x = RX + i * 116
        s.append(tx(num, x, 145, 25, 's fi wnum', weight='700'))
        s.append(tx(lab, x, 159.5, 8.6, 'm fm ls13', weight='600'))
    sub = '%s merged · %s merged upstream · %s open · %s issues' % (
        st.get('merged', 0), st.get('upstream_merged', 0), st.get('open', 0), st.get('issues', 0))
    s.append(tx(sub, RX, 181, 10.2, 'm fm', weight='500'))
    s.append(rule(RX, RR, 191))

    # ---------------------------------------------------------------- years
    cy = str(st.get('year', datetime.utcnow().year))
    s.append(tx('CONTRIBUTIONS / %s—%s' % (years[0][0], years[-1][0]) if years else 'CONTRIBUTIONS', RX, 209, 9.5, 'm fm ls13'))
    s.append(tx(fmt_int(st.get('contributions', 0)) + ' TOTAL', RR, 209, 9.5, 'm fi ls13', weight='600', anchor='end'))
    s.append(rule(RX, RX + 155, 259))
    if years:
        n = len(years)
        step = min(18.0, 155.0 / max(1, n - 1)) if n > 1 else 18.0
        bw = max(5.0, step * 0.61)
        maxv = max(1, max(v for _, v in years))
        peak_i = max(range(n), key=lambda k: years[k][1])
        peak_y, peak_v = years[peak_i]
        for i, (yr, v) in enumerate(years):
            x = RX + i * step
            if v == 0:
                s.append('<rect class="ff" x="%s" y="257.5" width="1.5" height="1.5"/>' % f(x + bw / 2 - 0.75))
            else:
                h = max(2.0, v / maxv * 32)
                s.append('<rect x="%s" y="%s" width="%s" height="%s" class="%s"/>' % (
                    f(x), f(259 - h), f(bw), f(h), 'fi' if i == n - 1 else 'fm'))
            s.append(tx(short_year(yr), x + bw / 2, 272, 8.2, 'm %s' % ('fi' if i == n - 1 else 'fm'), anchor='middle'))
        s.append(tx('PEAK / %s — %s' % (peak_y, fmt_int(peak_v)), 654, 227, 9.8, 'm fi', weight='600'))
        s.append(tx('%s — %s' % (cy, fmt_int(st.get('contributions_this_year', years[-1][1]))), 654, 242, 9.6, 'm fm', weight='500'))
        head = '%s–%s — %s' % (short_year(years[0][0]), short_year(years[max(0, min(2, n - 1))][0]),
                              fmt_int(sum(v for _, v in years[:3])))
        s.append(tx(head, 654, 257, 9.6, 'm fm', weight='500'))
    s.append(rule(RX, RR, 281))

    # ---------------------------------------------------------------- pinned
    s.append(tx('PINNED / %02d' % len(pinned), RX, 299, 9.5, 'm fm ls13'))
    s.append(tx('LANG · NOTE', RR, 299, 9.0, 'm fm ls13', anchor='end'))
    for i, p in enumerate(pinned[:5]):
        y = 322 + i * 21
        name = p.get('repo', '')
        owner, _, repo = name.rpartition('/')
        owner = (owner + '/') if owner else ''
        s.append('<text x="%s" y="%s" font-size="12.5" class="m"><tspan class="fm">%s</tspan><tspan class="fi" font-weight="700">%s</tspan></text>' % (
            f(RX), f(y), esc(owner), esc(repo)))
        s.append(tx(p.get('note', ''), RR, y, 10.2, 'm fm', anchor='end'))
    s.append(rule(RX, RR, 417))

    # ---------------------------------------------------------------- orgs
    s.append(tx('CONTRIBUTED TO', RX, 434, 9.5, 'm fm ls13'))
    s.append(tx('via pull requests', RR, 434, 9.0, 'm fm ls10', anchor='end'))
    if orgs:
        fs, gap, padL, dot, gapIn, padR, pillH, top = 10.2, 8.0, 9.0, 4.2, 4.2, 9.0, 23, 444
        fixed = padL + dot + gapIn + padR
        avail = RR - RX
        widest = max(len(o) + 1 for o in orgs)
        base_cw = fs * 0.55
        need = sum(fixed + (len(o) + 1) * base_cw for o in orgs) + gap * (len(orgs) - 1)
        if need > avail:
            k = max(0.55, (avail - gap * (len(orgs) - 1) - fixed * len(orgs)) / max(1e-6, sum((len(o) + 1) * base_cw for o in orgs)))
            fs = max(7.0, fs * k)
            gap = max(4.0, gap * k)
            base_cw = fs * 0.55
        x = RX
        for org in orgs:
            label = '@' + org
            tl = len(label) * base_cw
            w = fixed + tl
            if x + w > RR + 0.5:
                break
            s.append('<rect x="%s" y="%s" width="%s" height="%s" rx="4" fill="none" class="sf" stroke-width="1"/>' % (f(x), f(top), f(w), f(pillH)))
            s.append('<circle cx="%s" cy="%s" r="2.1" class="fm"/>' % (f(x + padL + 2.1), f(top + pillH / 2)))
            s.append(tx(label, x + padL + dot + gapIn, top + 15.6, fs, 'm fi', extra=' textLength="%s" lengthAdjust="spacing"' % f(tl)))
            x += w + gap
    s.append(rule(RX, RR, 480))

    # ---------------------------------------------------------------- stack (repo names only)
    s.append(tx('STACK', RX, 497, 9.5, 'm fm ls13'))
    s.append(tx('REPOSITORIES', RR, 497, 9.0, 'm fm ls13', anchor='end'))
    for i, row in enumerate(stack[:5]):
        yb = 504 + i * 20 + 13.4 - 0.4
        repos = row.get('repos', [])
        s.append(tx(row.get('layer', ''), RX, yb, 9.8, 'm fm ls10', weight='600'))
        s.append(tx(' · '.join(repos), RR, yb, 9.5, 'm fi', anchor='end'))

    css = '''
svg{--card:%s;--ink:%s;--mid:%s;--faint:%s}
.m{font-family:Consolas,"Cascadia Mono","SFMono-Regular",Menlo,"Liberation Mono",monospace}
.s{font-family:"Helvetica Neue",Helvetica,Arial,sans-serif}
.fi{fill:var(--ink)}.fm{fill:var(--mid)}.ff{fill:var(--faint)}.card{fill:var(--card)}.sf{stroke:var(--faint)}
.ls10{letter-spacing:.1em}.ls12{letter-spacing:.12em}.ls13{letter-spacing:.13em}.ls14{letter-spacing:.14em}
.wnum{letter-spacing:-0.8px}.wmk{letter-spacing:-2.8px}
#p text{white-space:pre}
''' % (th['card'], th['ink'], th['mid'], th['faint'])
    desc = ('Monochrome GitHub proof card: a 128 by 65 binary ASCII portrait of @%s on a dark panel, beside '
            'contributions, commits, pull requests, public repos, yearly contribution bars, pinned repositories, '
            'contributed-to organisations and the stack repositories.' % login)
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 640" width="960" height="640" role="img" aria-labelledby="hTitle hDesc">',
           '<title id="hTitle">%s — binary ASCII portrait and GitHub proof</title>' % esc(login),
           '<desc id="hDesc">%s</desc>' % esc(desc),
           '<style><![CDATA[%s]]></style>' % css.strip(),
           '<rect class="card" width="960" height="640"/>']
    out.extend(s)
    out.append('</svg>')
    return '\n'.join(out) + '\n'
