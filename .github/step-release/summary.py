"""python summary.py <release before.zip> <new.zip> <taken.json> <summary.json>: what the admin home says about a release. Stops when the new one has lost a chart."""
import json, sys, zipfile
before, now = (zipfile.ZipFile(p) for p in sys.argv[1:3]); taken = json.load(open(sys.argv[3], encoding='utf-8'))
names = lambda z: {n for n in z.namelist() if n.endswith('.json') and '/' not in n}
a, b = names(before), names(now); steps = lambda z, n: json.loads(z.read(n))[:2]
out = {'version': now.read('version.txt').decode().strip(), 'before': before.read('version.txt').decode().strip(), 'charts': len(b), 'new': len(b - a), 'missing': sorted(n[:-5] for n in a - b),
       'unchanged': sum(steps(before, n) == steps(now, n) for n in a & b), 'songs': taken['songs'], 'taken': taken['charts'], 'day': taken['day']}
json.dump(out, open(sys.argv[4], 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print({k: v if k != 'missing' else len(v) for k, v in out.items()})
if out['missing']: sys.exit(f"{len(out['missing'])} charts of the release before are missing: {', '.join(out['missing'][:10])}")
if out['new'] < taken['charts']: sys.exit(f"{taken['charts']} charts were taken in and only {out['new']} are new in the release")
