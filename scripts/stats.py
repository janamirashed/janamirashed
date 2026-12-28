"""Updates live GitHub stats inside assets/terminal.svg. Run daily by .github/workflows/stats.yml."""
import datetime, html, json, os, pathlib, re, urllib.request, xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
TERMINAL_SVG = ROOT / 'assets' / 'terminal.svg'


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


def draw(d, svg_path=TERMINAL_SVG):
    svg = svg_path.read_text(encoding='utf-8')
    total_contribs = sum(map(sum, d.get('weeks', [])))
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
