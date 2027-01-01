"""python compare.py <release before.zip> <new.zip>: where the new release differs, chart by chart. Paths on the machine are not a difference."""
import json, sys, zipfile
a, b = (zipfile.ZipFile(p) for p in sys.argv[1:3])
charts = lambda z: {n[:-5] for n in z.namelist() if n.endswith('.json') and '/' not in n}
A, B = charts(a), charts(b)
both = sorted(A & B)
print(f'release before {len(A)} charts, new one {len(B)}; only in the release before {len(A - B)}, only in the new one {len(B - A)}')
for name, only in (('only in the new one', sorted(B - A)), ('only in the release before', sorted(A - B))):
    if only: print(f'  {name}:', ', '.join(only[:12]))
FEET, NOTES = lambda d: [x[-1] for p in d[:2] for x in p], lambda d: [x[:-1] for p in d[:2] for x in p]
same = notes = feet = arrows = moved = 0
fields, examples = {}, {}
def near(x, y):
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool): return abs(x - y) <= 1e-6 * max(1, abs(x), abs(y))
    if type(x) is not type(y): return False
    if isinstance(x, list): return len(x) == len(y) and all(map(near, x, y))
    if isinstance(x, dict): return x.keys() == y.keys() and all(near(x[k], y[k]) for k in x)
    return x == y
for k in both:
    x, y = (json.loads(z.read(k + '.json')) for z in (a, b))
    for d in (x, y): d[2]['ssc_file'] = d[2]['ssc_file'].replace('\\', '/').split('simfiles/')[-1]
    ok = True
    if NOTES(x) != NOTES(y): notes += 1; ok = False
    else:
        fx, fy = FEET(x), FEET(y); arrows += len(fx); n = sum(p != q for p, q in zip(fx, fy)); moved += n
        if n: feet += 1; ok = False
    for f in sorted(x[2].keys() | y[2].keys()):
        if not near(x[2].get(f), y[2].get(f)): fields[f] = fields.get(f, 0) + 1; examples.setdefault(f, (k, x[2].get(f), y[2].get(f))); ok = False
    same += ok
print(f'\n{same} of {len(both)} charts are the same in everything')
print(f'notes differ on {notes} charts; feet differ on {feet} charts, {moved} of {arrows} arrows')
print('fields that differ, and on how many charts:', fields or 'none')
for f, (k, p, q) in examples.items(): print(f'  {f} | {k}\n    before {str(p)[:300]}\n    new    {str(q)[:300]}')
for n in ('chart-table', 'stepchart-skills', 'tierlists'):
    try: p, q = (json.loads(z.read(f'page-content/{n}.json')) for z in (a, b)); print(f'page-content/{n}:', 'the same' if near(p, q) else 'differs')
    except KeyError as e: print(f'page-content/{n}: missing', e)
