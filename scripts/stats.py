"""Draws the pixel statistics cards from GitHub's API. Run daily by .github/workflows/stats.yml."""
import json, os, pathlib, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent
GLYPHS = json.loads((ROOT / 'scripts/glyphs.json').read_text())
BG, CREAM, PINK, GOLD, TEAL, LILAC = '#14123a', '#fff6cf', '#ff4f81', '#ffd166', '#6ee7d8', '#b69cff'

def rect(x, y, w, h, c, inner=''):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}">{inner}</rect>'

def text(s, x, y, scale, c):
    return ''.join(rect(x + (i * 8 + px) * scale, y + py * scale, scale, scale, c)
                   for i, ch in enumerate(s) for px, py in GLYPHS.get(ch, []))

def save(name, h, body):
    (ROOT / f'assets/{name}.svg').write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {h}" width="1200" height="{h}" shape-rendering="crispEdges">'
        + rect(0, 0, 1200, h, BG) + body + '</svg>')

def draw(d):
    """d: stats dict, or None before the first run."""
    v = lambda k: '--' if d is None else str(d[k])
    body = ''
    for i, (label, key, c) in enumerate([('commits', 'commits', PINK), ('stars', 'stars', GOLD), ('pull reqs', 'prs', TEAL),
                                         ('repos', 'repos', LILAC), ('streak', 'streak', PINK)]):
        x = 40 + i * 228
        body += rect(x, 24, 208, 8, c) + text(v(key), x + 104 - len(v(key)) * 16, 58, 4, CREAM)
        body += text(label, x + 104 - len(label) * 8, 112, 2, c)
    body += text('commits: last 12 months / streak: days', 40, 160, 2, '#8a84b8')
    save('stats', 200, body)

    langs = d['languages'] if d else []
    body = text('most used languages', 40, 14, 2, TEAL) + rect(360, 20, 800, 2, '#29225a')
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
    for x, w in enumerate(weeks[-53:]):
        for y, n in enumerate(w):
            c = '#29225a' if n == 0 else ['#5b2d78', '#d0506e', '#ff9f5a', GOLD][min(3, int(n * 4 / top))]
            body += rect(42 + x * 21, 24 + y * 21, 17, 17, c)
    # a spark that sweeps across the year
    body += rect(42, 20, 6, 151, TEAL, '<animate attributeName="x" values="42;1150" dur="6s" repeatCount="indefinite"/>')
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
