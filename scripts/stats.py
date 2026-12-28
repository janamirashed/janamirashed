"""Updates live GitHub stats & contribution heatmap inside assets/terminal.svg. Run daily by .github/workflows/stats.yml."""
import datetime, html, json, os, pathlib, re, urllib.request, xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
TERMINAL_SVG = ROOT / 'assets' / 'terminal.svg'
HEAT = ['#411734', '#7d2934', '#b84a39', '#e95420', '#ffd479']


def replace_text_by_id(svg, elem_id, new_text):
    pattern = rf'(<text\b[^>]*\bid="{re.escape(elem_id)}"[^>]*>).*?(</text>)'
    updated, count = re.subn(
        pattern,
        lambda m: f'{m.group(1)}{html.escape(str(new_text))}{m.group(2)}',
        svg,
        count=1,
        flags=re.S,
    )
    if count != 1:
        raise ValueError(f'Expected 1 element with id="{elem_id}", found {count}')
    return updated


def render_heatmap(weeks, ox=24.0, oy=952.0, cell=12.5, gap=3.5, loop=24.0):
    step = cell + gap
    slice_weeks = weeks[-53:]
    n_cols = max(1, len(slice_weeks))
    top = max([n for w in slice_weeks for n in w] + [1])
    cols = []
    for wi, w in enumerate(slice_weeks):
        x = ox + wi * step
        rects = []
        for di, n in enumerate(w):
            lvl = 0 if n == 0 else min(4, 1 + int(n * 3.99 / top))
            y = oy + di * step
            rects.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2.5" fill="{HEAT[lvl]}"/>'
            )
        t_start = 8.8 + (wi / n_cols) * 2.4
        t_full = min(22.9, t_start + 0.22)
        k1 = f'{t_start / loop:.4f}'
        k2 = f'{t_full / loop:.4f}'
        anim = (
            f'<animate attributeName="opacity" values="0.16;0.16;1;1;0.16" '
            f'keyTimes="0;{k1};{k2};0.9667;1" dur="{loop:.1f}s" repeatCount="indefinite"/>'
        )
        cols.append(f'<g opacity="0.16">{"".join(rects)}{anim}</g>')
    return ''.join(cols)


def draw(d, svg_path=TERMINAL_SVG):
    svg = svg_path.read_text(encoding='utf-8')
    weeks = d.get('weeks', [])
    total_contribs = sum(map(sum, weeks))
    today_stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%a %b %d %H:%M:%S %Y')
    values = {
        'stat-commits': d['commits'],
        'stat-stars': d['stars'],
        'stat-prs': d['prs'],
        'stat-repos': d['repos'],
        'stat-streak': f"{d['streak']}d",
        'stat-contribs': f'{total_contribs} contributions this year',
        'last-login': f'Last login: {today_stamp} from alexandria.eg',
    }
    for elem_id, val in values.items():
        svg = replace_text_by_id(svg, elem_id, val)

    # Keep the 6 equal language strip labels fresh (no percentages)
    langs = [nm for nm, _ in d.get('languages', [])[:6]]
    for i, nm in enumerate(langs):
        svg = replace_text_by_id(svg, f'lang-{i}', nm)

    # Update warm Ubuntu contribution heatmap grid
    if weeks:
        grid_svg = render_heatmap(weeks)
        svg, count = re.subn(
            r'(<!--CONTRIB_START-->).*?(<!--CONTRIB_END-->)',
            lambda m: f'{m.group(1)}{grid_svg}{m.group(2)}',
            svg,
            count=1,
            flags=re.S,
        )
        if count != 1:
            raise ValueError(f'Expected 1 #contrib-grid group, found {count}')

    ET.fromstring(svg)
    svg_path.write_text(svg, encoding='utf-8')


QUERY = '''query($login:String!){user(login:$login){
 pullRequests{totalCount}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount nodes{stargazerCount
  languages(first:10){edges{size node{name}}}}}
 contributionsCollection{totalCommitContributions contributionCalendar{weeks{contributionDays{contributionCount}}}}}}'''


def fetch(login, token):
    req = urllib.request.Request(
        'https://api.github.com/graphql',
        json.dumps({'query': QUERY, 'variables': {'login': login}}).encode(),
        {'Authorization': f'bearer {token}'},
    )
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
    return {
        'commits': cc['totalCommitContributions'],
        'stars': sum(r['stargazerCount'] for r in repos['nodes']),
        'prs': u['pullRequests']['totalCount'],
        'repos': repos['totalCount'],
        'streak': streak,
        'weeks': weeks,
        'languages': [(n, round(s * 100 / total)) for n, s in sorted(sizes.items(), key=lambda k: -k[1])[:6]],
    }


if __name__ == '__main__':
    draw(fetch(os.environ['LOGIN'], os.environ['TOKEN']))
