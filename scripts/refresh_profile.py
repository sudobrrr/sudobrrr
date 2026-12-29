#!/usr/bin/env python3
"""Refresh the profile hero from live GitHub data.

Fetches profile / contribution / PR / repo / pinned data, converts the current
avatar into a 128x65 binary (0/1) ASCII portrait, rebuilds the two static hero
SVGs, writes site/data.json + site/avatar.png for the browser-rendered page, and
optionally updates marked STATS / PINNED / ORGS blocks in README.md if present.

Environment: GH_TOKEN or GITHUB_TOKEN (fine-grained token with read access to
the profile; Actions' GITHUB_TOKEN works).
Local preview:  python scripts/refresh_profile.py --fixture-data data.json --avatar avatar.png
"""
from __future__ import annotations

import argparse
import html
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hero_svg  # noqa: E402

API = 'https://api.github.com'
LOGIN = 'sudobrrr'
COLS, ROWS = 128, 65

STACK = [
    {'layer': 'KERNEL', 'repos': ['raspberrypi/linux']},
    {'layer': 'STORAGE', 'repos': ['ForgeDB']},
    {'layer': 'AUDIO', 'repos': ['cppaudio']},
    {'layer': 'RENDER', 'repos': ['freiren-elytra-mod']},
    {'layer': 'VISION', 'repos': ['signal-violation', 'Radar-Data-Synthesis-']},
]

PIN_LONG = {
    'sudobrrr/ForgeDB': '<code>C</code> — storage-engine prototype: 4 KB pages, fixed 40-byte records, slotted free list for deletes. One fixed schema; no query language, indexes or transactions.',
    'sudobrrr/shaders': '<code>GLSL</code> — small original sky-shader study (90 lines). An experiment, not a shaderpack.',
}


# --------------------------------------------------------------------- HTTP
def http(url, token=None, data=None, method=None, accept='application/vnd.github+json'):
    headers = {'User-Agent': 'sudobrrr-profile-refresh', 'Accept': accept}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    body = None
    if data is not None:
        body = json.dumps(data).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        if r.headers.get_content_type() == 'application/json' or url.startswith(API):
            return json.loads(raw.decode('utf-8'))
        return raw


def search_get(url, token, tries=3):
    """GitHub search API is tightly rate-limited (30 req/min authenticated). Retry politely."""
    for attempt in range(tries):
        try:
            return http(url, token)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and attempt < tries - 1:
                print('search %d on %s - retrying in 30s' % (e.code, url), file=sys.stderr)
                time.sleep(30)
                continue
            raise
        except Exception as e:  # noqa: BLE001
            if attempt < tries - 1:
                print('search error %s - retrying in 5s' % e, file=sys.stderr)
                time.sleep(5)
                continue
            raise


def graphql(token, query, variables=None):
    payload = {'query': query, 'variables': variables or {}}
    res = http(API + '/graphql', token, payload, 'POST')
    if 'errors' in res:
        raise RuntimeError('GraphQL: %s' % res['errors'][:2])
    return res['data']


# --------------------------------------------------------------------- avatar
def avatar_bytes(url, token):
    try:
        raw = http(url, token, accept='image/png,image/*')
        if isinstance(raw, (bytes, bytearray)) and len(raw) > 1000:
            return raw
    except Exception as e:  # noqa: BLE001
        print('avatar fetch fallback:', e)
    raw = http('https://github.com/%s.png?size=460' % LOGIN, None, accept='image/png')
    return raw


def floyd_steinberg(a, levels=3):
    a = a.astype(np.float32).copy()
    rows, cols = a.shape
    for y in range(rows):
        for x in range(cols):
            old = a[y, x]
            new = min(1.0, max(0.0, np.round(old * (levels - 1)) / (levels - 1)))
            err = old - new
            a[y, x] = new
            if x + 1 < cols:
                a[y, x + 1] += err * 7 / 16
            if y + 1 < rows:
                if x > 0:
                    a[y + 1, x - 1] += err * 3 / 16
                a[y + 1, x] += err * 5 / 16
                if x + 1 < cols:
                    a[y + 1, x + 1] += err * 1 / 16
    return a


def avatar_grid(raw):
    src = Image.open(io.BytesIO(raw)).convert('RGB')
    g = src.convert('L').filter(ImageFilter.UnsharpMask(radius=3, percent=170, threshold=2))
    g = ImageOps.autocontrast(g, cutoff=0.5)
    g = g.resize((COLS, ROWS), Image.Resampling.BOX)
    a = np.asarray(g, dtype=np.float32) / 255.0
    q = np.clip(np.round(floyd_steinberg(a) * 2), 0, 2).astype(int)
    # 0 -> blank, 1 -> grey '1', 2 -> white '0'
    return [''.join({0: ' ', 1: '1', 2: '0'}[int(v)] for v in row) for row in q]


# --------------------------------------------------------------------- fetch
def scrape_contributions(login, cur_year):
    """Fallback when GraphQL contributions are unavailable: public contribution pages."""
    years = []
    for y in range(2018, cur_year + 1):
        url = 'https://github.com/users/%s/contributions?from=%d-01-01&to=%d-12-31' % (login, y, y)
        try:
            raw = http(url, None, accept='text/html')
            text = raw.decode('utf-8', 'ignore') if isinstance(raw, (bytes, bytearray)) else str(raw)
            m = re.search(r'([\d,]+)\s+contributions?\s+in', text)
            years.append([str(y), int(m.group(1).replace(',', '')) if m else 0])
        except Exception as e:  # noqa: BLE001
            print('contrib scrape failed', y, e, file=sys.stderr)
    return years


def fetch_live(login, token):
    out = {'login': login}
    now = datetime.now(timezone.utc)
    cur_year = now.year

    g1 = None
    try:
        g1 = graphql(token, '''
          query($login:String!){
            user(login:$login){
              login name avatarUrl createdAt
              contributionsCollection{ contributionYears }
              pinnedItems(first:6, types:REPOSITORY){ nodes{ ... on Repository {
                nameWithOwner description url primaryLanguage{ name } } } }
            }
          }''', {'login': login})['user']
    except Exception as e:  # noqa: BLE001
        print('graphql user query failed, falling back:', e, file=sys.stderr)

    years, totals = [], {}
    if g1:
        out['name'] = g1.get('name') or login
        out['avatar_url'] = g1.get('avatarUrl')
        years = sorted(set(g1.get('contributionsCollection', {}).get('contributionYears', [])) | {cur_year})
        fields = []
        for y in years:
            fields.append('y%s: contributionsCollection(from:"%d-01-01T00:00:00Z", to:"%d-12-31T23:59:59Z"){ contributionCalendar{ totalContributions } }' % (y, y, y))
        try:
            g2 = graphql(token, 'query($login:String!){ user(login:$login){ %s } }' % ' '.join(fields), {'login': login})['user']
            for y in years:
                node = g2.get('y%s' % y) or {}
                totals[y] = int(node.get('contributionCalendar', {}).get('totalContributions', 0))
        except Exception as e:  # noqa: BLE001
            print('graphql per-year query failed, falling back:', e, file=sys.stderr)
        out['_pinned_nodes'] = [n for n in (g1.get('pinnedItems', {}).get('nodes') or []) if isinstance(n, dict)]
    if not any(totals.values()):
        scraped = scrape_contributions(login, cur_year)
        years = [int(y) for y, _ in scraped]
        totals = {int(y): v for y, v in scraped}
    if years:
        out['years'] = [[str(y), totals.get(y, 0)] for y in years]
        out['stats'] = {
            'year': cur_year,
            'contributions': sum(totals.values()),
            'contributions_this_year': totals.get(cur_year, 0),
        }
    out.setdefault('_pinned_nodes', [])

    user = http(API + '/users/' + login, token)
    out['stats']['repos'] = int(user.get('public_repos', 0))
    repos = []
    for page in range(1, 4):
        chunk = http(API + '/users/%s/repos?per_page=100&type=owner&page=%d' % (login, page), token)
        repos.extend(chunk)
        if len(chunk) < 100:
            break
    out['stats']['original_repos'] = sum(1 for r in repos if not r.get('fork'))

    # pull requests
    prs = []
    for page in range(1, 11):
        res = search_get(API + '/search/issues?q=%s&per_page=100&page=%d' % (
            urllib.parse.quote('author:%s type:pr' % login), page), token)
        prs.extend(res.get('items', []))
        if len(prs) >= res.get('total_count', 0) or len(res.get('items', [])) < 100:
            break
    pr_items = []
    for it in prs:
        repo_full = it.get('repository_url', '').split('/repos/')[-1]
        owner, _, rname = repo_full.partition('/')
        merged_at = (it.get('pull_request') or {}).get('merged_at')
        pr_items.append({
            'number': it.get('number'), 'state': it.get('state'), 'title': it.get('title', ''),
            'repo': repo_full, 'owner': owner, 'url': it.get('html_url', ''), 'merged': bool(merged_at),
        })
    out['stats']['prs'] = len(pr_items)
    out['stats']['merged'] = sum(1 for p in pr_items if p['merged'])
    out['stats']['upstream_merged'] = sum(1 for p in pr_items if p['merged'] and p['repo'] == 'raspberrypi/linux')
    out['stats']['open'] = sum(1 for p in pr_items if p['state'] == 'open')

    try:
        iss = search_get(API + '/search/issues?q=%s&per_page=1' % urllib.parse.quote('author:%s type:issue' % login), token)
        out['stats']['issues'] = int(iss.get('total_count', 0))
    except Exception as e:  # noqa: BLE001
        print('issues fetch failed:', e)

    # unique authored commits (dedupe across forks)
    try:
        shas = set()
        for page in range(1, 11):
            res = search_get(API + '/search/commits?q=%s&per_page=100&page=%d' % (
                urllib.parse.quote('author:%s' % login), page), token)
            items = res.get('items', [])
            for it in items:
                shas.add(it.get('sha'))
            if len(items) < 100 or page * 100 >= res.get('total_count', 0):
                break
            time.sleep(3.2)
        out['stats']['commits'] = len(shas)
    except Exception as e:  # noqa: BLE001
        print('commits fetch failed:', e)

    # owners -> organisations (via PR authors' repo owners, excluding self)
    owners = {}
    for p in pr_items:
        if p['owner'] and p['owner'] != login:
            owners[p['owner']] = owners.get(p['owner'], 0) + 1
    orgs = []
    for owner, cnt in sorted(owners.items(), key=lambda kv: (-kv[1], kv[0])):
        try:
            u = http(API + '/users/' + owner, token)
            if u.get('type') == 'Organization':
                orgs.append(owner)
        except Exception as e:  # noqa: BLE001
            print('owner lookup failed', owner, e)
    out['orgs'] = orgs

    # pinned enrichment
    merged_by_repo = {}
    for p in pr_items:
        if p['merged']:
            merged_by_repo.setdefault(p['repo'], []).append(p['number'])
    open_by_repo = {}
    for p in pr_items:
        if p['state'] == 'open':
            open_by_repo.setdefault(p['repo'], p)
    pinned = []
    for n in out['_pinned_nodes']:
        name = n.get('nameWithOwner', '')
        lang = (n.get('primaryLanguage') or {}).get('name') or ''
        desc = (n.get('description') or '').strip()
        note = ''
        if name == 'sudobrrr/ForgeDB':
            note = 'C · storage engine'
        elif name == 'sudobrrr/shaders':
            note = 'GLSL · sky-shader study'
        elif name == 'raspberrypi/linux':
            note = 'C · %d merged upstream' % len(merged_by_repo.get(name, []))
        elif name in open_by_repo:
            note = ('%s · open PR' % lang).strip(' ·')
        else:
            short = re.sub(r'\s+', ' ', desc)
            note = (lang + ' · ' + short) if short else (lang or 'repository')
            if len(note) > 32:
                note = note[:29].rstrip() + '…'
        pinned.append({
            'repo': name, 'lang': lang, 'note': note, 'url': n.get('url') or ('https://github.com/' + name),
            'desc': desc, 'merged_prs': sorted(merged_by_repo.get(name, [])),
            'open_pr': ({'number': open_by_repo[name]['number'], 'url': open_by_repo[name]['url'],
                         'title': open_by_repo[name]['title']} if name in open_by_repo else None),
        })
    out['pinned'] = pinned
    out['stack'] = STACK
    return out


# --------------------------------------------------------------------- README (HTML tags only)
def h_esc(s):
    return html.escape(str(s), quote=True)


def md_links_for(p):
    name = p['repo']
    if name == 'raspberrypi/linux':
        link = 'https://github.com/raspberrypi/linux/pulls?q=is%3Apr+author%3Asudobrrr'
        merged = p.get('merged_prs') or []
        refs = ', '.join('<a href="https://github.com/raspberrypi/linux/pull/%d">#%d</a>' % (n, n) for n in merged)
        return link, refs
    if p.get('open_pr'):
        return p['open_pr']['url'], ''
    return p.get('url') or ('https://github.com/' + name), ''


def readme_pinned(data):
    items = []
    for p in data.get('pinned', [])[:5]:
        name = p['repo']
        url, refs = md_links_for(p)
        lang = p.get('lang') or ''
        disp = name.split('/')[-1] if name.startswith(data.get('login', 'sudobrrr') + '/') else name
        if name in PIN_LONG:
            body = PIN_LONG[name]
        elif name == 'raspberrypi/linux':
            mn = len(p.get('merged_prs') or [])
            body = '<code>C</code> — %d merged upstream patches%s; more open there.' % (mn, (' (' + refs + ')') if refs else '')
        elif p.get('open_pr'):
            title = re.sub(r'\s+', ' ', p['open_pr'].get('title', '')).strip()
            body = '<code>%s</code> — open PR <a href="%s">#%s</a>%s.' % (
                h_esc(lang or 'code'), h_esc(p['open_pr']['url']), h_esc(p['open_pr']['number']),
                (': ' + h_esc(title)) if title else '')
        else:
            desc = (p.get('desc') or '').strip()
            body = ('<code>%s</code> — %s' % (h_esc(lang), h_esc(desc))) if (lang and desc) else (h_esc(desc) or ('<code>%s</code>' % h_esc(lang) if lang else 'repository'))
        items.append('<li><a href="%s"><strong>%s</strong></a> %s</li>' % (h_esc(url), h_esc(disp), body))
    return '<ul>\n' + '\n'.join(items) + '\n</ul>'


def readme_orgs(data):
    parts = ['<a href="https://github.com/%s">@%s</a>' % (h_esc(o), h_esc(o)) for o in data.get('orgs', [])]
    return ('<p>' + ' · '.join(parts) + ' — organisations where I have opened pull requests.</p>') if parts else '<p>—</p>'


def readme_stats(data):
    st = data.get('stats', {})
    line1 = ('<p><strong>%s</strong> contributions · <strong>%s</strong> public commits · <strong>%s</strong> PRs raised '
             '(<strong>%s</strong> merged, <strong>%s</strong> upstream in <code>raspberrypi/linux</code>) · '
             '<strong>%s</strong> issues · <strong>%s</strong> public repos (<strong>%s</strong> original)</p>') % (
        hero_svg.fmt_int(st.get('contributions', 0)), hero_svg.fmt_int(st.get('commits', 0)),
        st.get('prs', 0), st.get('merged', 0), st.get('upstream_merged', 0), st.get('issues', 0),
        st.get('repos', 0), st.get('original_repos', 0))
    line2 = ('<p><sub>Auto-refreshed daily by GitHub Actions. Contributions = GitHub contribution graph, '
             'public (commits, PRs, issues, reviews). Commits = unique commits from GitHub commit search, deduped '
             'across forks; default branches only. Open PRs are described by status below rather than by count.</sub></p>')
    return line1 + '\n' + line2


def readme_stack(data):
    login = data.get('login', 'sudobrrr')
    items = []
    for row in data.get('stack', []):
        links = []
        for r in row.get('repos', []):
            full = r if '/' in r else (login + '/' + r)
            links.append('<a href="https://github.com/%s">%s</a>' % (h_esc(full), h_esc(r)))
        label = (row.get('layer') or '').capitalize()
        items.append('<li><strong>%s</strong> — %s</li>' % (h_esc(label), ' · '.join(links)))
    return '<ul>\n' + '\n'.join(items) + '\n</ul>'


def replace_block(text, name, content):
    pat = re.compile(r'(<!-- %s:START -->)(.*?)(<!-- %s:END -->)' % (name, name), re.S)
    if not pat.search(text):
        return text  # optional Markdown block; the hero SVG + site carry the data
    return pat.sub(lambda m: m.group(1) + '\n' + content + '\n' + m.group(3), text, count=1)


def write_if_changed(path, content, binary=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        old = path.read_bytes()
        new = content if isinstance(content, bytes) else content.encode('utf-8')
        if old == new:
            return False
    if binary or isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding='utf-8', newline='\n')
    return True


# --------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fixture-data', help='local JSON shaped like data.json (skips network)')
    ap.add_argument('--avatar', help='local avatar image (only with --fixture-data)')
    ap.add_argument('--root', default=str(ROOT))
    args = ap.parse_args()
    root = Path(args.root)
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    now = datetime.now(timezone.utc)

    existing_path = root / 'assets' / 'data.json'
    existing = json.loads(existing_path.read_text(encoding='utf-8')) if existing_path.exists() else {}

    if args.fixture_data:
        data = json.loads(Path(args.fixture_data).read_text(encoding='utf-8'))
        data.pop('_pinned_nodes', None)
        raw_avatar = Path(args.avatar).read_bytes()
        data.setdefault('generated_at', now.strftime('%Y-%m-%dT%H:%M:%SZ'))
    else:
        if not token:
            print('warning: no GH_TOKEN/GITHUB_TOKEN, GraphQL refresh will fail', file=sys.stderr)
        try:
            data = fetch_live(LOGIN, token)
        except Exception as e:  # noqa: BLE001
            print('refresh failed, keeping previous data:', e, file=sys.stderr)
            data = existing
            if not data:
                raise
        data.pop('_pinned_nodes', None)
        est = existing.get('stats', {})
        data.setdefault('stats', {})
        for k in ('year', 'contributions', 'contributions_this_year', 'commits', 'prs', 'merged',
                  'upstream_merged', 'open', 'issues', 'repos', 'original_repos'):
            if k not in data['stats']:
                data['stats'][k] = est.get(k, 0)
        if not data.get('years'):
            data['years'] = existing.get('years', [])
        if not data.get('pinned'):
            data['pinned'] = existing.get('pinned', [])
        if not data.get('name'):
            data['name'] = existing.get('name', LOGIN)
        data['generated_at'] = now.strftime('%Y-%m-%dT%H:%M:%SZ')
        raw_avatar = avatar_bytes(data.get('avatar_url') or '', token if token else None)

    grid = avatar_grid(raw_avatar)
    data['login'] = data.get('login') or LOGIN
    data['portrait'] = {'cols': COLS, 'rows': ROWS}
    data['stack'] = data.get('stack') or STACK
    data['site'] = 'https://%s.github.io/%s/' % (data['login'], data['login'])

    changed = []
    for theme in ('light', 'dark'):
        svg = hero_svg.build(theme, data, grid)
        if write_if_changed(root / 'assets' / ('hero-%s.svg' % theme), svg):
            changed.append('assets/hero-%s.svg' % theme)
    data_json = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    if write_if_changed(root / 'assets' / 'data.json', data_json):
        changed.append('assets/data.json')
    if write_if_changed(root / 'site' / 'data.json', data_json):
        changed.append('site/data.json')
    if write_if_changed(root / 'site' / 'avatar.png', raw_avatar, binary=True):
        changed.append('site/avatar.png')
    readme = (root / 'README.md').read_text(encoding='utf-8')
    new_readme = replace_block(readme, 'STATS', readme_stats(data))
    new_readme = replace_block(new_readme, 'PINNED', readme_pinned(data))
    new_readme = replace_block(new_readme, 'ORGS', readme_orgs(data))
    new_readme = replace_block(new_readme, 'STACK', readme_stack(data))
    if write_if_changed(root / 'README.md', new_readme):
        changed.append('README.md')
    print('refreshed', data.get('generated_at'), '| changed:', ', '.join(changed) if changed else 'nothing')


if __name__ == '__main__':
    main()
