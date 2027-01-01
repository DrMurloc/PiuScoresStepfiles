"""Takes in the step files the public mirror has for Phoenix 2 and this repository doesn't.
python take_in.py look|take [--root <this repository>] [--list <where the charts list goes>]
Only files under "17 - PHOENIX 2/" that aren't here at that path count. One that is here is never touched: it was repaired by hand.
Prints one line of JSON: songs, charts, and the mirror's commit and day."""
import argparse, base64, hashlib, json, os, pathlib, re, sys, urllib.parse, urllib.request
MIRROR, BRANCH, FOLDER = 'rayden-61/PIU-Simfiles', 'stepp1-phoenix', '17 - PHOENIX 2/'
NOT_ARCADE = re.compile(r'UCS|HIDDEN|QUEST|INFINITY|TRAIN|COOP|CO-OP', re.I)


def ask(path):
    r = urllib.request.Request(f'https://api.github.com/repos/{MIRROR}/{path}', headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'step-files'})
    if os.environ.get('GITHUB_TOKEN'): r.add_header('Authorization', f"Bearer {os.environ['GITHUB_TOKEN']}")
    with urllib.request.urlopen(r, timeout=60) as a: return json.load(a)


def tag(text, name):
    m = re.search(rf'#{name}:((?:\\.|[^\\;])*);', text, re.S)
    return re.sub(r'\\(.)', r'\1', m[1]).strip() if m else ''


def charts_of(text):
    head, *blocks = re.split(r'#NOTEDATA:\s*;', text); song, kind = tag(head, 'TITLE'), tag(head, 'SONGTYPE').upper(); seen = set()
    for b in blocks:
        steps, level = tag(b, 'STEPSTYPE').lower(), tag(b, 'METER')
        if NOT_ARCADE.search(tag(b, 'DESCRIPTION') + ' ' + tag(b, 'CHARTNAME')) or steps not in ('pump-single', 'pump-double', 'pump-halfdouble') or not level.isdigit() or int(level) > 29: continue
        t = 'Single' if steps == 'pump-single' else 'Double'
        if (t, level) in seen: continue
        seen.add((t, level)); yield {'id': None, 'type': t, 'shorthand': f'{t[0]}{level}', 'level': int(level), 'song': {'name': song, 'type': {'SHORTCUT': 'ShortCut', 'FULLSONG': 'FullSong', 'REMIX': 'Remix'}.get(kind, 'Arcade'), 'imagePath': None}}


def main():
    p = argparse.ArgumentParser(); p.add_argument('what', choices=('look', 'take')); p.add_argument('--root', default='.'); p.add_argument('--list'); a = p.parse_args(); root = pathlib.Path(a.root) / 'simfiles'
    last = ask(f'commits?sha={BRANCH}&per_page=1')[0]; tree = ask(f"git/trees/{last['sha']}?recursive=1")
    if tree.get('truncated'): sys.exit("The mirror's list of files came back cut short")
    new = [x for x in tree['tree'] if x['path'].startswith(FOLDER) and x['path'].endswith('.ssc') and not (root / x['path']).exists()]; songs, charts = [], []
    for x in new:
        if '..' in pathlib.PurePosixPath(x['path']).parts: sys.exit(f"Not a path to write to: {x['path']}")
        raw = base64.b64decode(ask(f"git/blobs/{x['sha']}")['content'])
        if hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest() != x['sha']: sys.exit(f"{x['path']} didn't arrive whole")
        mine = list(charts_of(raw.decode('utf-8-sig')))
        if not mine: sys.exit(f"{x['path']} has no chart of the arcade")
        songs.append(mine[0]['song']['name']); charts += mine
        if a.what == 'take': (root / x['path']).parent.mkdir(parents=True, exist_ok=True); (root / x['path']).write_bytes(raw)
    if a.what == 'take' and a.list and charts:
        note = f"Step files taken in from {MIRROR}@{last['sha'][:8]}, their charts by the files' own headers"
        pathlib.Path(a.list).write_text(json.dumps({'page': '1', 'count': str(len(charts)), 'totalResults': str(len(charts)), 'note': note, 'results': charts}, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'songs': songs, 'charts': len(charts), 'commit': last['sha'][:8], 'day': last['commit']['committer']['date'][:10]}, ensure_ascii=False))


if __name__ == '__main__': main()
