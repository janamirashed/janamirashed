"""Draws the pixel statistics cards from GitHub's API. Run daily by .github/workflows/stats.yml."""
import html, json, os, pathlib, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent
BG, CREAM, PINK, GOLD, TEAL, LILAC = '#14123a', '#fff6cf', '#ff4f81', '#ffd166', '#6ee7d8', '#b69cff'
SANS = "font-family=\"-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif\""

def rect(x, y, w, h, c, inner=''):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}">{inner}</rect>'

def text(s, x, y, scale, c, anchor='start'):
    size = {2: 16, 4: 34}.get(scale, scale * 8)
    weight = '700' if scale >= 4 or c in (TEAL, LILAC, PINK, GOLD) else '500'
    return f'<text x="{x}" y="{y + size}" {SANS} font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{c}">{html.escape(s)}</text>'

def save(name, h, body):
    (ROOT / f'assets/{name}.svg').write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {h}" width="1200" height="{h}">'
        + rect(0, 0, 1200, h, BG) + body + '</svg>')

def draw(d):
    """d: stats dict, or None before the first run."""
    v = lambda k: '--' if d is None else str(d[k])
    body = ''
    for i, (label, key, c) in enumerate([('commits', 'commits', PINK), ('stars', 'stars', GOLD), ('pull reqs', 'prs', TEAL),
                                         ('repos', 'repos', LILAC), ('streak', 'streak', PINK)]):
        x = 40 + i * 228
        body += rect(x, 24, 208, 8, c) + text(v(key), x + 104, 52, 4, CREAM, 'middle')
        body += text(label, x + 104, 108, 2, c, 'middle')
    body += text('commits: last 12 months / streak: days', 40, 156, 2, '#8a84b8')
    save('stats', 200, body)

    langs = d['languages'] if d else []
    body = text('most used languages', 40, 10, 2, TEAL) + rect(260, 20, 900, 2, '#29225a')
    if not langs:
        body += text('waiting for the first run...', 40, 56, 2, CREAM)
    for i, (name, pct) in enumerate(langs):
        y = 52 + i * 44
        c = [PINK, GOLD, TEAL, LILAC, '#8ee36b', '#ff9f5a'][i]
        body += text(name[:14], 40, y + 6, 2, CREAM)
        for b in range(30):  # health-bar blocks that light up one by one
            lit = b < max(1, round(pct * 30 / 100))
            anim = f'<animate attributeName="opacity" values="0;1" dur="0.1s" begin="{b * 0.05:.2f}s" fill="freeze"/>' if lit else ''
            body += rect(290 + b * 26, y, 20, 28, c if lit else '#29225a', anim)
        body += text(f'{pct}%', 1090, y + 6, 2, c)
    save('languages', max(120, 52 + len(langs) * 44 + 16), body)

    weeks = d['weeks'] if d else [[0] * 7 for _ in range(53)]
    top = max([n for w in weeks for n in w] + [1])
    body = ''
    dur_s = 28.0  # 4.0s per row across 7 rows
    for x, w in enumerate(weeks[-53:]):
        for y, n in enumerate(w):
            c = '#29225a' if n == 0 else ['#5b2d78', '#d0506e', '#ff9f5a', GOLD][min(3, int(n * 4 / top))]
            if n == 0:
                body += rect(42 + x * 21, 24 + y * 21, 17, 17, c)
            else:
                t_eat = (y * 4.0 + (x / 52.0) * 3.70) / dur_s
                t1 = max(0.005, min(0.92, t_eat))
                t2 = min(0.94, t1 + 0.012)
                anim = (
                    f'<animate attributeName="opacity" values="1;1;0.15;0.15;1" '
                    f'keyTimes="0;{t1:.4f};{t2:.4f};0.96;1" dur="{dur_s:.1f}s" repeatCount="indefinite"/>'
                )
                body += rect(42 + x * 21, 24 + y * 21, 17, 17, c, anim)

    # Pac-Man and a pixel ghost eating through all 7 rows of the contribution grid
    pacman_open = (
        '<path d="M10,10 L19,4 A10,10 0 1,0 19,16 Z" fill="#ffd166"/>'
        '<rect x="10" y="3" width="2" height="2" fill="#14123a"/>'
    )
    pacman_closed = (
        '<circle cx="10" cy="10" r="10" fill="#ffd166"/>'
        '<rect x="10" y="3" width="2" height="2" fill="#14123a"/>'
    )
    ghost = (
        '<path d="M2,10 A8,8 0 0,1 18,10 L18,19 L15,16 L12,19 L8,16 L5,19 L2,16 Z" fill="#ff4f81"/>'
        '<rect x="5" y="7" width="3" height="3" fill="#fff6cf"/>'
        '<rect x="11" y="7" width="3" height="3" fill="#fff6cf"/>'
        '<rect x="7" y="8" width="1.5" height="1.5" fill="#14123a"/>'
        '<rect x="12.5" y="8" width="1.5" height="1.5" fill="#14123a"/>'
    )
    pac_vals, pac_kt, gh_vals = [], [], []
    for row in range(7):
        ry = 22 + row * 21
        t_start = (row * 4.0) / dur_s
        t_end = (row * 4.0 + 3.84) / dur_s
        pac_vals.extend([f"30 {ry}", f"1155 {ry}"])
        gh_vals.extend([f"-10 {ry}", f"1115 {ry}"])
        pac_kt.extend([f"{t_start:.4f}", f"{t_end:.4f}"])
    pac_vals.append("30 22")
    gh_vals.append("-10 22")
    pac_kt.append("1")
    kt_str = ";".join(pac_kt)
    body += (
        f'<g><animateTransform attributeName="transform" type="translate" values="{";".join(pac_vals)}" keyTimes="{kt_str}" dur="{dur_s:.1f}s" repeatCount="indefinite"/>'
        f'<g>{pacman_open}<animate attributeName="opacity" values="1;0" calcMode="discrete" dur="0.24s" repeatCount="indefinite"/></g>'
        f'<g>{pacman_closed}<animate attributeName="opacity" values="0;1" calcMode="discrete" dur="0.24s" repeatCount="indefinite"/></g>'
        '</g>'
        f'<g><animateTransform attributeName="transform" type="translate" values="{";".join(gh_vals)}" keyTimes="{kt_str}" dur="{dur_s:.1f}s" repeatCount="indefinite"/>'
        f'{ghost}</g>'
    )
    total = '--' if d is None else str(sum(map(sum, weeks)))
    body += text(f'{total} contributions this year', 42, 190, 2, CREAM)
    save('contrib', 230, body)

QUERY = '''query($login:String!){user(login:$login){
 pullRequests{totalCount}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount nodes{stargazerCount
  languages(first:10){edges{size node{name}}}}}
 contributionsCollection{totalCommitContributions contributionCalendar{weeks{contributionDays{contributionCount}}}}}}'''

def fetch(login, token):
    req = urllib.request.Request('https://api.github.com/graphql',
        json.dumps({'query': QUERY, 'variables': {'login': login}}).encode(), {'Authorization': f'bearer {token}'})
    u = json.load(urllib.request.urlopen(req))['data']['user']
    repos, cc = u['repositories'], u['contributionsCollection']
    weeks = [[x['contributionCount'] for x in w['contributionDays']] for w in cc['contributionCalendar']['weeks']]
    days = [n for w in weeks for n in w]
    if days and days[-1] == 0:
        days.pop()  # today is not over yet
    streak = next((i for i, n in enumerate(reversed(days)) if n == 0), len(days))
    sizes = {}
    for r in repos['nodes']:
        for e in r['languages']['edges']:
            sizes[e['node']['name']] = sizes.get(e['node']['name'], 0) + e['size']
    total = sum(sizes.values()) or 1
    return {'commits': cc['totalCommitContributions'], 'stars': sum(r['stargazerCount'] for r in repos['nodes']),
            'prs': u['pullRequests']['totalCount'], 'repos': repos['totalCount'], 'streak': streak, 'weeks': weeks,
            'languages': [(n, round(s * 100 / total)) for n, s in sorted(sizes.items(), key=lambda k: -k[1])[:6]]}

if __name__ == '__main__':
    draw(fetch(os.environ['LOGIN'], os.environ['TOKEN']))
