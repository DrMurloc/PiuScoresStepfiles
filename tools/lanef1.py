# The held-out gate of bucket #4 (lanes): per-chart F1 of the extraction through a lane rule's
# lanes against the count-exact file, and the pad sides of the official split screens.
#
# A lane rule (lanefit.py) says the lanes now sit on receptors - twin agreement, library NCC - but
# not that the extraction got better. This scores that, per chart, the way the rule's registration
# pre-registered it (sources/lanes/rules.jsonl): the extraction's F1 at 45 ms, column and time,
# against the count-exact file, through the BEFORE lanes and through the rule's lanes, with the same
# extractor (note_extract, unmodified: its FLOORS, its contrast scaling, its floor choice by the
# receptor flashes) and nothing else different.
#
# The extractor is note_extract._read itself. Only three things are injected, in the scoring
# process and nowhere else:
#   receptors.field       returns the lane set being scored (never fits, never writes a .inset fit)
#   receptors.field_key   names that lane set ("lanes-1:<rule>:<derived key>"), so nothing that
#                         keys on the fit could hand back the .inset fit's cache
#   receptors.geometry    returns nothing, so _read never shares its scan (the shared receptor
#                         caches are never written; a write guard refuses any write outside this
#                         tool's own cache folder)
# and sprites.anchors is memoised: its 96-seek median of the receptor band does not depend on the
# lanes, so it is computed once per video (anchor_image) and cut per lane set exactly as
# sprites._anchor_templates cuts it. `selfcheck` proves the cut equal to sprites._anchor_templates,
# and the extraction through injected lanes equal to production's own sprite pass.
#
# Matching is the extraction loop's own: extract_repair.align (the file's own notes fix the clock,
# then a line, slope within 1%) and extract_repair.match (one-to-one nearest per column within
# TOL = 45 ms). F1 = 2 * matched / (file notes + extracted notes). A chart whose extraction fails
# scores 0, and no chart leaves its half.
#
# Official singles uploads show two fields and the map's stored side is never read: a chart's F1 is
# taken under the assignment of the video's charts to its fields that maximises the summed F1, made
# separately through each lane set (so the BEFORE lanes get their best assignment too); a one-chart
# singles video takes its better field. The same 2x2 matrix decides the side: it counts only when
# the diagonal beats both off-diagonals by >= SIDE_MARGIN and clears SIDE_FLOOR.
#
#   lanef1.py plan --half seen|validate|sealed [--charts A,B] [--heldout-look WHAT]
#                                     lanes per chart (the BEFORE fit from the cache, the rule's fit),
#                                     one supervised job per video; a held-out half only with a look
#   lanef1.py extract --plan P --vid V   (a supervised job, one decode slot) every lane set of V
#   lanef1.py score --plan P [--look WHAT]  the per-chart F1, the gate, the sides; a held-out half is
#                                     scored once, with its look logged
#   lanef1.py selfcheck --vid V --band B --ncols N --side S [--dur D]   the harness against production
#   lanef1.py register                register the scorer's code stamp before any held-out look
#   lanef1.py plan-sides [--limit N]  both fields of every official singles upload with no held-out chart
#   lanef1.py sides --plans P.. --scores S.. [--write]   sources/official-sides.json (stored sides only compared)
import argparse
import contextlib
import functools
import hashlib
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict

import cv2
import numpy as np

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import atomicio as A                                  # noqa: E402
import cachekey                                       # noqa: E402
import corpus_map                                     # noqa: E402
import extract_repair as X                            # noqa: E402
import laneband as LB                                 # noqa: E402
import lanefit as F                                   # noqa: E402
import note_extract as NE                             # noqa: E402
import receptors as R                                 # noqa: E402
import sprites                                        # noqa: E402

SCORER = "f1-45ms-v1"
DEV_ROOT = os.path.join(ROOT, "work", "lanes", "f1")              # seen / tune: development data
HELDOUT_ROOT = os.path.join(ROOT, "work", "lanes", "heldout", "f1")  # never a development input
SIDE_MARGIN = 0.30    # a side counts when the diagonal beats both off-diagonals by this much
SIDE_FLOOR = 0.60     # and the diagonal clears this F1
SIGN_P = 0.01         # the pre-registered gate (rules.jsonl, r1-oob-sym-respan)
MEDIAN_GAIN = 0.05
ANCHOR_N = 96         # sprites.anchors' default frame count, which note_extract uses


# ---------------------------------------------------------------- the write guard

def guard_writes(*roots):
    """Refuse every write outside `roots` for the rest of this process (atomicio.forbid_writes: an
    audit hook, irreversible, links and junctions resolved), so a scoring process can never touch the
    shared receptor, sprite or fit caches whatever the extractor it runs would like to write."""
    for r in roots:
        os.makedirs(r, exist_ok=True)
    A.forbid_writes(allow=list(roots))


# ---------------------------------------------------------------- the anchors, memoised per video

def _anchor_image(path, y0, y1, n, pct):
    """sprites._anchor_templates' picture before it is cut: the per-pixel percentile of the band
    rows over n seeked frames, exactly as it takes them. Independent of the lanes."""
    cap = cv2.VideoCapture(path)
    dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 60)
    fr = []
    for k in range(n):
        cap.set(cv2.CAP_PROP_POS_MSEC, dur * (k + 0.5) / n * 1000)
        ok, f = cap.read()
        if ok:
            fr.append(cv2.cvtColor(f[y0:y1], cv2.COLOR_BGR2GRAY))
    cap.release()
    stack = np.stack(fr)
    return np.percentile(stack, pct, axis=0).astype(np.float32)


def anchor_image_params(vid, y0, y1, n, pct):
    return dict(cache="lanes-anchor-image", vid=vid, y0=int(y0), y1=int(y1), n=n, pct=pct,
                code=cachekey.code_stamp(sprites._anchor_templates, _anchor_image))


def anchor_image(path, vid, y0, y1, n, pct, root):
    params = anchor_image_params(vid, y0, y1, n, pct)
    ck = os.path.join(root, "anchorimg", "%s.%d-%d.k%s.npz" % (vid, y0, y1, cachekey.digest(params)))
    z = A.load_npz(ck, required=("m",), quiet=True)
    if z is not None:
        return z["m"]
    m = _anchor_image(path, y0, y1, n, pct)
    os.makedirs(os.path.dirname(ck), exist_ok=True)
    A.write_npz(ck, compressed=True, m=m)
    A.write_meta(ck, **params)
    return m


def cut_anchors(m, y0, y1, xs, th, tw, hp):
    """sprites._anchor_templates' cut of its picture (rest=0: every frame, so one picture for every
    column): each panel the mean of its one or two columns' crops, then the highpass."""
    out = []
    for k in range(5):
        got = []
        for i in (k, k + 5):
            if i >= len(xs):
                continue
            c = sprites.crop(m, (y1 - y0) / 2.0, xs[i], th, tw, pad=0)
            if c is not None:
                got.append(c)
        T = np.mean(got, axis=0).astype(np.float32) if got else None
        out.append(None if T is None else sprites.highpass(T, hp * th))
    return out


def memo_anchors(path, vid, band, y0, y1, xs, th, tw, n=ANCHOR_N, pct=50, hp=0.0, rest=0.0, field_key="", root=None):
    """sprites.anchors with its picture computed once per video and never written to the shared
    receptor cache. Same signature; the same arrays (selfcheck)."""
    if rest:
        raise ValueError("memo_anchors covers rest=0 only (note_extract.REST is %r)" % rest)
    cap = cv2.VideoCapture(path)
    frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    if frame_h <= 0:
        raise IOError("%s does not open (no frame height): no receptor templates can be cut from it" % path)
    m = anchor_image(path, os.path.basename(path)[:-4], y0, y1, n, pct, root)
    return cut_anchors(m, y0, y1, xs, th, tw, hp)


# ---------------------------------------------------------------- one lane set through the extractor

def extractor_code():
    """The stamp of everything between the lanes and the notes: the sprite pass, the anchors (and
    this memo of them), the floor choice, the cleaning, the holds."""
    return cachekey.code_stamp(NE._read, NE.anchor_set, NE.sprite_frames, NE.at_floor, NE.colour_floor, NE.track,
                               NE.notes_from_tracks, NE.flash_agreement, NE._cand, NE._clean, NE.mark_holds,
                               R.onsets, R.rails, sprites.peaks, sprites.colourfulness, sprites.highpass,
                               sprites.size_for, sprites.crop, sprites._anchor_templates, _anchor_image, cut_anchors,
                               memo_anchors)


def extractor_params():
    return dict(code=extractor_code(), floors=list(NE.FLOORS), reference=NE.REFERENCE, tie=NE.TIE, scale=NE.SCALE,
                sep=NE.SEP, anchor=NE.ANCHOR, hipass=NE.HIPASS, rest=NE.REST, merge=NE.MERGE, refine=NE.REFINE,
                top=NE.TOP, bottom=NE.BOTTOM, min_track=NE.MIN_TRACK)


def laneset(vid, band, ncols, side, fit, rule, dur):
    xs = [int(x) for x in fit["xs"]]
    return dict(vid=vid, band=band, ncols=int(ncols), side=side, y0=int(fit["y0"]), y1=int(fit["y1"]), xs=xs,
                rule=rule, key=F.derived_key(fit, rule), dur=round(float(dur), 3))


def laneset_id(ls):
    return "%s.%s.%d.%s.%s" % (ls["vid"], ls["band"], ls["ncols"], ls["side"], ls["key"])


def notes_path(ls, root):
    d = cachekey.digest(dict(lanes=ls["key"], vid=ls["vid"], band=ls["band"], ncols=ls["ncols"], side=ls["side"],
                             dur=ls["dur"], extractor=extractor_params()))
    return os.path.join(root, "notes", "%s.%s.%d.%s.%s.k%s.json" % (ls["vid"], ls["band"], ls["ncols"], ls["side"],
                                                                     ls["key"], d))


@contextlib.contextmanager
def injected(ls, root):
    saved = (R.field, R.field_key, R.geometry, sprites.anchors)
    lanes = (ls["y0"], ls["y1"], list(ls["xs"]))

    def field(cap, vid, band, ncols, side="1p", n=64):
        if (vid, band, ncols, side) != (ls["vid"], ls["band"], ls["ncols"], ls["side"]):
            raise AssertionError("field() asked for %s, the lane set is %s" % ((vid, band, ncols, side), laneset_id(ls)))
        return lanes[0], lanes[1], list(lanes[2])

    R.field = field
    R.field_key = lambda *a, **k: "lanes-1:%s:%s" % (ls["rule"], ls["key"])
    R.geometry = lambda *a, **k: (None, None, None)
    sprites.anchors = functools.partial(memo_anchors, root=root)
    try:
        yield
    finally:
        R.field, R.field_key, R.geometry, sprites.anchors = saved


def extract_laneset(ls, root, force=False):
    """The notes note_extract._read finds through this lane set (cached under `root` by the lane
    set's derived key and the extractor's stamp). A failure is a result too: it scores 0."""
    path = notes_path(ls, root)
    if not force:
        got = A.load_json(path, required=("ok", "notes"), quiet=True)
        if got is not None:
            return got
    t = time.time()
    with injected(ls, root):
        try:
            notes, meta = NE._read(ls["vid"], ls["band"], ls["ncols"], ls["side"], float(ls["dur"]), True)
            out = dict(ok=True, notes=notes, floor=meta["floor"], colour=meta["colour"], holds=meta["holds"],
                       fps=meta["fps"], n_flash=sum(len(v) for v in meta["flashes"].values()))
        except Exception as ex:
            out = dict(ok=False, error="%s: %s" % (type(ex).__name__, ex), notes=[])
    out.update(lanes=ls, extractor=extractor_params(), seconds=round(time.time() - t, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    A.write_json(path, out, encoding="utf-8")
    return out


# ---------------------------------------------------------------- the file and the F1

_BLOCKS = {}


def file_notes(name):
    if name not in _BLOCKS:
        o = corpus_map.chart_map()[name]
        ssc = os.path.join(ROOT, "simfiles", *o["ssc_rel"].split("/"))
        blk = X.load_block(ssc, X.block_tag(o["key"]))
        if not blk or blk.get("error"):
            raise RuntimeError("%s: %s" % (name, (blk or {}).get("error") or "block not found"))
        with open(ssc, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()[:16]
        fnotes, _ = X.file_events(blk["rows"], blk["ncols"])
        _BLOCKS[name] = (fnotes, blk["ncols"], dict(ssc=o["ssc_rel"], sha=sha, taps=blk["taps"], implied=blk["implied"]))
    return _BLOCKS[name]


def f1(notes, name):
    """The extraction against the file: extract_repair's alignment and its one-to-one matching per
    column at TOL (45 ms). F1 = 2 matched / (file notes + extracted notes)."""
    fnotes, ncols, _ = file_notes(name)
    n_file = sum(len(v) for v in fnotes.values())
    if not notes or not n_file:
        return dict(f1=0.0, matched=0, n_file=n_file, n_ext=len(notes or []))
    a, b, n_fit, seed = X.align(notes, fnotes, ncols)
    pairs, extra, missing, errs = X.match(notes, fnotes, ncols, a, b)
    m = len(pairs)
    return dict(f1=round(2.0 * m / (n_file + len(notes)), 6), recall=round(m / n_file, 4),
                precision=round(m / len(notes), 4), matched=m, n_file=n_file, n_ext=len(notes), a=round(a, 4),
                b=round(b, 5), n_fit=n_fit, err_median_ms=round(1000 * float(np.median(errs)), 1) if errs else None)


def assign(matrix, charts, fields):
    """The charts' fields: the assignment maximising the summed F1 (one chart: its better field).
    Returns {chart: field}. Ties go to the order the fields are listed in (1p first)."""
    if len(charts) == 1:
        c = charts[0]
        return {c: max(fields, key=lambda f: (matrix[c][f], -fields.index(f)))}
    if len(charts) == 2 and len(fields) == 2:
        a, b = charts
        d = matrix[a][fields[0]] + matrix[b][fields[1]]
        o = matrix[a][fields[1]] + matrix[b][fields[0]]
        return {a: fields[0], b: fields[1]} if d >= o else {a: fields[1], b: fields[0]}
    raise ValueError("no assignment for %d charts on %d fields" % (len(charts), len(fields)))


def side_verdict(matrix, charts, fields, got):
    """Whether the matrix decides the side: every assigned (diagonal) F1 clears SIDE_FLOOR and
    beats every off-diagonal entry by SIDE_MARGIN."""
    diag = [matrix[c][got[c]] for c in charts]
    off = [matrix[c][f] for c in charts for f in fields if f != got[c]]
    margin = min(diag) - max(off) if off else None
    decided = min(diag) >= SIDE_FLOOR and margin is not None and margin >= SIDE_MARGIN
    return dict(decided=decided, diag_min=round(min(diag), 4), off_max=round(max(off), 4) if off else None,
                margin=round(margin, 4) if margin is not None else None)


def sign_p(k, n):
    """One-sided sign test: P(X >= k) for X ~ Binomial(n, 1/2)."""
    if n == 0:
        return 1.0
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2.0 ** n


def scorer_code():
    return cachekey.code_stamp(f1, assign, side_verdict, sign_p, score_video, gate, X.align, X.match, X.file_events,
                               file_notes)


# ---------------------------------------------------------------- the plan

def _row_rule1(r, bands, libs):
    """lanefit's rule 1 on one census row (its registered code path, _w_rule1): the BEFORE fit from
    the cache and the lanes the rule hands out."""
    mb = LB.load(r["vid"])
    if mb is None:
        return dict(verdict="not-cached"), None, None, None
    before, err, same = F.recompute_row(r, mb)
    row = F._w_rule1((r["vid"], [r], bands, libs))[0]
    after = None
    if row["verdict"].endswith("accepted"):
        after = dict(before or {}, xs=row["xs_after"], y0=mb["y0"], y1=mb["y1"], pitch=row["after_pitch"])
    elif before is not None:
        after = before
    return row, before, after, mb


def plan_half(a):
    parts = F.read_frozen(F.PARTITIONS)
    census = F.read_frozen(F.CENSUS)
    bf = F.read_frozen(F.BANDS)
    libs = F.load_library()
    if F.library_sha() != bf["library"]["sha256"]:
        raise SystemExit("the receptor library does not match the frozen bands' record of it")
    reg = F.registered(F.RULE1)
    if reg is None or reg["code"] != F.r1_code():
        raise SystemExit("rule %s is not registered with code %s" % (F.RULE1, F.r1_code()))
    held = a.half in ("validate", "sealed")
    if held and not a.heldout_look:
        raise SystemExit("REFUSED: %s is held out - pass --heldout-look '<what this look is for>' (it is logged)" % a.half)
    if held and a.charts:
        raise SystemExit("REFUSED: a held-out half is planned whole - its denominator is fixed by the partitions")
    if held:
        sreg = F.registered(SCORER)
        if sreg is None or sreg["code"] != scorer_code():
            raise SystemExit("REFUSED: the scorer %s (code %s) is not registered - register it (lanef1.py register) "
                             "before a held-out look" % (SCORER, scorer_code()))
    names = sorted(n for n, c in parts["charts"].items() if c["partition"] == a.half and c["scorable"])
    if a.charts:
        want = a.charts.split("|")
        bad = [n for n in want if n not in names]
        if bad:
            raise SystemExit("not scorable %s charts: %s" % (a.half, bad))
        names = want
    meta = F.Meta()
    rows_by_key = {F.row_key(r): r for r in census["rows"]}
    plan_charts, plan_rows, lanesets, videos = {}, {}, {}, defaultdict(dict)
    for n in names:
        c = parts["charts"][n]
        if c["stratum"] == "misfit36":
            m = parts["misfit36"][n]
            vid, keys = m["vid"], ["%s.%s.%d.%s" % (m["vid"], m["band"], m["ncols"], m["side"])]
            dur = float(meta.cert[vid].get("t") or 150)
            layout, video_charts = "certified", [n]
        else:
            if len(c["vids"]) != 1:
                raise SystemExit("%s is on %d official videos - the plan scores one" % (n, len(c["vids"])))
            vid = c["vids"][0]
            ncols = F.ncols_of(n)
            video_charts = sorted(x["chart"] for x in meta.vmap[vid]["charts"])
            keys = ["%s.C.10.1p" % vid] if ncols == 10 else ["%s.C.5.1p" % vid, "%s.C.5.2p" % vid]
            layout = "official-doubles" if ncols == 10 else "official-singles-%d" % len(video_charts)
            mb = LB.load(vid)
            dur = mb["dur"] if mb is not None else None
        plan_charts[n] = dict(stratum=c["stratum"], vid=vid, rows=keys, layout=layout, video_charts=video_charts,
                              dur=dur)
        for k in keys:
            if k in plan_rows:
                continue
            r = rows_by_key.get(k)
            if r is None:
                plan_rows[k] = dict(verdict="no-census-row")
                continue
            row, before, after, mb = _row_rule1(r, bf["bands"], libs)
            pr = dict(verdict=row["verdict"], partition=r["partition"], template=r["template"],
                      before_pitch=before["pitch"] if before else None, after_pitch=after["pitch"] if after else None,
                      inv_before=row.get("inv_before"), inv_after=row.get("inv_after"))
            if dur is not None and before is not None:
                ls = laneset(r["vid"], r["band"], r["ncols"], r["side"], before, F.BEFORE_RULE, dur)
                pr["before"] = laneset_id(ls)
                lanesets[pr["before"]] = ls
                videos[r["vid"]][pr["before"]] = True
            if dur is not None and after is not None:
                rule = F.RULE1 if row["verdict"].endswith("accepted") else F.BEFORE_RULE
                ls = laneset(r["vid"], r["band"], r["ncols"], r["side"], after, rule, dur)
                pr["after"] = laneset_id(ls)
                lanesets[pr["after"]] = ls
                videos[r["vid"]][pr["after"]] = True
            plan_rows[k] = pr
    # partner charts on a two-chart official singles video are scored for the assignment only
    stamp = time.strftime("%Y%m%d-%H%M%S")
    root = HELDOUT_ROOT if held else DEV_ROOT
    out = a.out or os.path.join(root, "%s-%s" % (a.half, stamp))
    plan = dict(what="lanef1 plan: per-chart lanes (BEFORE from the median-band cache, the rule's from lanefit rule 1) "
                     "for the F1 gate", half=a.half, created=stamp, rule=F.RULE1, rule_code=F.r1_code(),
                scorer=SCORER, scorer_code=scorer_code(), extractor=extractor_params(),
                census_sha256=census["sha256"], partitions_sha256=parts["sha256"], bands_sha256=bf["sha256"],
                cache_root=os.path.relpath(root, ROOT).replace("\\", "/"), n_charts=len(plan_charts),
                charts=plan_charts, rows=plan_rows, lanesets=lanesets,
                videos={v: sorted(ks) for v, ks in sorted(videos.items())})
    os.makedirs(out, exist_ok=True)
    A.write_json(os.path.join(out, "plan.json"), plan, encoding="utf-8", indent=1)
    jobs = []
    for v, ks in sorted(videos.items()):
        jobs.append(dict(id="f1-%s" % v, cmd=["{py}", "tools/lanef1.py", "extract", "--plan",
                                               os.path.relpath(os.path.join(out, "plan.json"), ROOT).replace("\\", "/"),
                                               "--vid", v],
                         slot=True, timeout=10800, meta=dict(lanesets=len(ks))))
    A.write_text(os.path.join(out, "jobs.jsonl"), "".join(json.dumps(j) + "\n" for j in jobs), encoding="utf-8",
                 newline="\n")
    v = Counter(r["verdict"] for r in plan_rows.values())
    print("planned %d %s charts, %d rows (%s), %d lane sets on %d videos -> %s" % (
        len(plan_charts), a.half, len(plan_rows), ", ".join("%s %d" % kv for kv in sorted(v.items())), len(lanesets),
        len(videos), os.path.relpath(out, ROOT)))
    if held:
        F.append_chained(F.LOOKS, dict(date=time.strftime("%Y-%m-%dT%H:%M:%S"), rule=F.RULE1, half=a.half, kind="look",
                                       what="rule 1 (%s) on the %s half's scorable charts, the lanes for the F1 look: "
                                            "%s" % (F.r1_code(), a.half, a.heldout_look),
                                       result="%d charts, %d rows: %s" % (len(plan_charts), len(plan_rows),
                                                                          ", ".join("%s %d" % kv for kv in sorted(v.items())))))
    return 0


# ---------------------------------------------------------------- extraction (a supervised job)

def cmd_extract(a):
    plan = A.load_json(a.plan, quiet=True)
    root = os.path.join(ROOT, plan["cache_root"])
    guard_writes(root)
    ids = plan["videos"].get(a.vid)
    if not ids:
        print("no lane sets for", a.vid)
        return 2
    # (supervise already runs this at BelowNormal; importing it here would run its shadowed-module
    # check, which needs a temp folder the write guard refuses)
    bad = 0
    for lid in ids:
        ls = plan["lanesets"][lid]
        got = extract_laneset(ls, root)
        if not got["ok"]:
            bad += 1
        print("%s %s: %s" % (lid, ls["rule"], ("%d notes, floor %.3f, %.0fs" % (len(got["notes"]), got["floor"],
                                                                                   got.get("seconds", 0)))
                                               if got["ok"] else "FAILED " + got["error"]), flush=True)
    print("VERDICT: %s" % ("OK" if not bad else "SOME_FAILED"))
    return 0


# ---------------------------------------------------------------- scoring

def score_video(plan, vid, charts, version, root):
    """{chart: (F1 record, field)} for the charts `charts` on one video through one lane-set
    version ('before' or 'after'), with the video's assignment and its side verdict."""
    pc = plan["charts"][charts[0]]
    rows = pc["rows"]
    fields = [k.rsplit(".", 1)[1] for k in rows]
    notes = {}
    for k, fld in zip(rows, fields):
        lid = plan["rows"][k].get(version)
        if lid is None:
            notes[fld] = None
            continue
        got = A.load_json(notes_path(plan["lanesets"][lid], root), required=("ok", "notes"), quiet=True)
        notes[fld] = got
    vc = pc["video_charts"]
    matrix = {c: {} for c in vc}
    for c in vc:
        for fld in fields:
            got = notes[fld]
            if got is None or not got["ok"]:
                matrix[c][fld] = dict(f1=0.0, missing=got is None, error=None if got is None else got["error"])
            else:
                try:
                    matrix[c][fld] = f1(got["notes"], c)
                except Exception as ex:          # a partner chart's file that does not convert
                    matrix[c][fld] = dict(f1=0.0, error="file: %s" % ex)
    m = {c: {f: matrix[c][f]["f1"] for f in fields} for c in vc}
    got = assign(m, vc, fields)
    side = side_verdict(m, vc, fields, got) if len(fields) == 2 else None
    return {c: (matrix[c][got[c]], got[c]) for c in charts}, matrix, got, side


def gate(res):
    """The pre-registered gate over per-chart records {chart: dict(before, after, status)}."""
    changed = [(c, r) for c, r in res.items() if r["after"] != r["before"] and r["status"] != "rescued-raise"]
    rises = sum(1 for _, r in changed if r["after"] > r["before"])
    falls = sum(1 for _, r in changed if r["after"] < r["before"])
    p = sign_p(rises, rises + falls)
    refit = [r["after"] - r["before"] for r in res.values() if r["status"] == "re-fitted"]
    med = float(np.median(refit)) if refit else None
    inband_changed = [c for c, r in res.items() if r["status"] == "unchanged-lanes" and r["after"] != r["before"]]
    ok = (rises > falls and p <= SIGN_P) and (med is not None and med >= MEDIAN_GAIN) and not inband_changed
    return dict(passed=ok, rises=rises, falls=falls, sign_p=p, median_change_refitted=med, n_refitted=len(refit),
                inband_changed=len(inband_changed), rescued_raises=sum(1 for r in res.values()
                                                                        if r["status"] == "rescued-raise"),
                unchanged_lanes=sum(1 for r in res.values() if r["status"] == "unchanged-lanes"),
                n=len(res))


def chart_status(plan, n):
    rows = [plan["rows"][k] for k in plan["charts"][n]["rows"]]
    if any(r["verdict"].startswith("rescued-raise:") and r["verdict"].endswith("accepted") for r in rows):
        return "rescued-raise"
    if any(r["verdict"] == "accepted" for r in rows):
        return "re-fitted"
    if all(r.get("before") is not None and r.get("before") == r.get("after") for r in rows):
        return "unchanged-lanes"
    return "unreadable"


def cmd_score(a):
    plan = A.load_json(a.plan, quiet=True)
    root = os.path.join(ROOT, plan["cache_root"])
    held = plan["half"] in ("validate", "sealed")
    if held:
        if not a.look:
            print("REFUSED: %s is held out - pass --look '<what>' (scored once, logged)" % plan["half"])
            return 2
        if plan["scorer_code"] != scorer_code() or plan["extractor"] != extractor_params():
            print("REFUSED: the scorer or the extractor changed since the plan")
            return 2
        with open(F.LOOKS, encoding="utf-8") as f:
            prior = [json.loads(ln) for ln in f if ln.strip()]
        if any(x.get("kind") == "look" and x.get("half") == plan["half"] and x.get("scorer") == SCORER for x in prior):
            print("REFUSED: the %s half has been scored by %s already - it is scored once" % (plan["half"], SCORER))
            return 2
    missing = [lid for lid, ls in plan["lanesets"].items()
               if A.load_json(notes_path(ls, root), required=("ok", "notes"), quiet=True) is None]
    if missing and not a.partial:
        print("REFUSED: %d lane sets have no extraction yet (run the jobs, or --partial for a development look): %s"
              % (len(missing), missing[:5]))
        return 2
    by_video = defaultdict(list)
    for n, c in plan["charts"].items():
        by_video[(c["vid"], tuple(c["rows"]))].append(n)
    res, sides = {}, {}
    for (vid, _), charts in sorted(by_video.items()):
        charts = sorted(charts)
        rec = {}
        for version in ("before", "after"):
            got, matrix, asg, side = score_video(plan, vid, charts, version, root)
            rec[version] = (got, matrix, asg, side)
        for n in charts:
            b, bf_ = rec["before"][0][n]
            af, af_ = rec["after"][0][n]
            res[n] = dict(status=chart_status(plan, n), before=b["f1"], after=af["f1"], before_rec=b, after_rec=af,
                          field_before=bf_, field_after=af_, layout=plan["charts"][n]["layout"],
                          stratum=plan["charts"][n]["stratum"],
                          file=file_notes(n)[2] if b.get("n_file") or af.get("n_file") else None)
        if rec["after"][3] is not None:
            vc = plan["charts"][charts[0]]["video_charts"]
            sides[vid] = dict(charts=vc, assignment=rec["after"][2], verdict=rec["after"][3],
                              matrix={c: {f: rec["after"][1][c][f]["f1"] for f in rec["after"][1][c]} for c in vc},
                              assignment_before=rec["before"][2], verdict_before=rec["before"][3])
    g = gate(res)
    out = dict(what="lanef1 score", half=plan["half"], scorer=SCORER, scorer_code=scorer_code(),
               plan=os.path.relpath(a.plan, ROOT).replace("\\", "/"), date=time.strftime("%Y-%m-%dT%H:%M:%S"),
               missing_lanesets=len(missing), gate=g, charts=res, sides=sides)
    dest = os.path.join(os.path.dirname(a.plan), "score%s.json" % ("-partial" if missing else ""))
    A.write_json(dest, out, encoding="utf-8", indent=1)
    st = Counter(r["status"] for r in res.values())
    print("%s: %d charts (%s); %d lane sets missing" % (plan["half"], len(res), dict(st), len(missing)))
    print("gate: rises %d, falls %d, sign-test p %.3g; median change over %d re-fitted %s; in-band changed %d; "
          "rescued raises %d -> %s" % (g["rises"], g["falls"], g["sign_p"], g["n_refitted"],
                                       "%+.4f" % g["median_change_refitted"] if g["median_change_refitted"] is not None
                                       else "-", g["inband_changed"], g["rescued_raises"],
                                       "PASS" if g["passed"] else "FAIL"))
    print("wrote", os.path.relpath(dest, ROOT))
    if not held and a.verbose:
        for n, r in sorted(res.items(), key=lambda kv: kv[1]["after"] - kv[1]["before"]):
            print("  %-48s %-22s %-14s %.3f -> %.3f  %s->%s" % (n[:48], r["layout"], r["status"], r["before"], r["after"],
                                                                r["field_before"], r["field_after"]))
        for v, s in sorted(sides.items()):
            print("  side %s %s %s %s" % (v, s["assignment"], s["verdict"], s["matrix"]))
    if held:
        F.append_chained(F.LOOKS, dict(date=time.strftime("%Y-%m-%dT%H:%M:%S"), rule=F.RULE1, half=plan["half"],
                                       kind="look", scorer=SCORER,
                                       what="F1 look (%s, scorer %s, extractor %s) on the %s half: %s" % (
                                           SCORER, scorer_code(), extractor_params()["code"], plan["half"], a.look),
                                       result="%s: rises %d, falls %d, sign p %.3g, median change over %d re-fitted %s, "
                                              "in-band changed %d, rescued raises %d, unchanged lanes %d, n %d; lane sets "
                                              "missing %d" % ("PASS" if g["passed"] else "FAIL", g["rises"], g["falls"],
                                                             g["sign_p"], g["n_refitted"],
                                                             "%+.4f" % g["median_change_refitted"]
                                                             if g["median_change_refitted"] is not None else "-",
                                                             g["inband_changed"], g["rescued_raises"],
                                                             g["unchanged_lanes"], g["n"], len(missing))))
    return 0 if g["passed"] else 1


# ---------------------------------------------------------------- the sides of the official split screens

FIELD_SIDE = {"1p": "Left", "2p": "Right"}     # 1p is the left field, 2p the right (receptors.field)


def plan_sides(a):
    """Every official singles upload that carries no held-out chart (a held-out video's side comes
    from its half's look): both fields through the lanes the rule hands out, one job per video,
    two-chart videos first. Tune-side data only, under work/lanes/f1/."""
    parts = F.read_frozen(F.PARTITIONS)
    census = F.read_frozen(F.CENSUS)
    bf = F.read_frozen(F.BANDS)
    libs = F.load_library()
    if F.library_sha() != bf["library"]["sha256"]:
        raise SystemExit("the receptor library does not match the frozen bands' record of it")
    reg = F.registered(F.RULE1)
    if reg is None or reg["code"] != F.r1_code():
        raise SystemExit("rule %s is not registered with code %s" % (F.RULE1, F.r1_code()))
    held = {n for n, c in parts["charts"].items() if c["partition"] in ("validate", "sealed")}
    meta = F.Meta()
    rows_by_key = {F.row_key(r): r for r in census["rows"]}
    todo = []
    for vid, e in meta.vmap.items():
        names = [x["chart"] for x in e["charts"]]
        if "Official" not in (e.get("channel") or "") or vid not in meta.have or not names:
            continue
        if any(F.ncols_of(n) != 5 for n in names) or len(names) > 2 or any(n in held for n in names):
            continue
        todo.append((-len(names), vid, sorted(names)))
    todo.sort()
    if a.limit:
        todo = todo[:a.limit]
    plan_charts, plan_rows, lanesets, videos = {}, {}, {}, defaultdict(dict)
    for _, vid, names in todo:
        mb = LB.load(vid)
        dur = mb["dur"] if mb is not None else None
        keys = ["%s.C.5.1p" % vid, "%s.C.5.2p" % vid]
        for n in names:
            plan_charts[n] = dict(stratum=None, vid=vid, rows=keys, layout="official-singles-%d" % len(names),
                                  video_charts=names, dur=dur)
        for k in keys:
            r = rows_by_key.get(k)
            if r is None:
                plan_rows[k] = dict(verdict="no-census-row")
                continue
            row, before, after, _ = _row_rule1(r, bf["bands"], libs)
            pr = dict(verdict=row["verdict"], partition=r["partition"], template=r["template"],
                      before_pitch=before["pitch"] if before else None, after_pitch=after["pitch"] if after else None)
            if dur is not None and after is not None:
                rule = F.RULE1 if row["verdict"].endswith("accepted") else F.BEFORE_RULE
                ls = laneset(r["vid"], r["band"], r["ncols"], r["side"], after, rule, dur)
                pr["after"] = laneset_id(ls)
                lanesets[pr["after"]] = ls
                videos[r["vid"]][pr["after"]] = True
            plan_rows[k] = pr
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = a.out or os.path.join(DEV_ROOT, "sides-%s" % stamp)
    plan = dict(what="lanef1 sides plan: both fields of every official singles upload carrying no held-out chart, "
                     "through the lanes rule 1 hands out", half="sides", created=stamp, rule=F.RULE1,
                rule_code=F.r1_code(), scorer=SCORER, scorer_code=scorer_code(), extractor=extractor_params(),
                census_sha256=census["sha256"], partitions_sha256=parts["sha256"], bands_sha256=bf["sha256"],
                cache_root=os.path.relpath(DEV_ROOT, ROOT).replace("\\", "/"), n_charts=len(plan_charts),
                charts=plan_charts, rows=plan_rows, lanesets=lanesets,
                videos={v: sorted(ks) for v, ks in videos.items()})
    os.makedirs(out, exist_ok=True)
    A.write_json(os.path.join(out, "plan.json"), plan, encoding="utf-8", indent=1)
    rel = os.path.relpath(os.path.join(out, "plan.json"), ROOT).replace("\\", "/")
    jobs = [dict(id="sides-%s" % v, cmd=["{py}", "tools/lanef1.py", "extract", "--plan", rel, "--vid", v], slot=True,
                 timeout=10800, meta=dict(lanesets=len(videos[v]))) for _, v, _ in todo if v in videos]
    A.write_text(os.path.join(out, "jobs.jsonl"), "".join(json.dumps(j) + "\n" for j in jobs), encoding="utf-8",
                 newline="\n")
    print("sides plan: %d videos (%d two-chart), %d lane sets -> %s" % (
        len(jobs), sum(1 for x in todo if x[0] == -2 and x[1] in videos), len(lanesets), os.path.relpath(out, ROOT)))
    return 0


def side_entry(vid, charts, asg, verdict, matrix, stored, source):
    fields = {c: FIELD_SIDE[asg[c]] for c in charts}
    known = {c: stored.get(c) for c in charts if stored.get(c)}
    return dict(charts=charts, sides=fields, decided=verdict["decided"], margin=verdict["margin"],
                diag_min=verdict["diag_min"], off_max=verdict["off_max"], matrix=matrix, stored=known,
                agrees=None if not verdict["decided"] or not known else all(known[c] == fields[c] for c in known),
                source=source)


def cmd_sides(a):
    """sources/official-sides.json from a sides plan's extractions and the halves' scores: per video the
    field each chart is on by the 2x2 matrix through the rule's lanes, whether that counts (every
    assigned F1 >= SIDE_FLOOR, beating every off-diagonal entry by >= SIDE_MARGIN), and the map's stored
    side beside it - read only to list a disagreement for the owner, never to decide, never applied."""
    meta = F.Meta()
    stored = {x["chart"]: x.get("side") or "" for e in meta.vmap.values() for x in e["charts"]}
    videos = {}
    for p in a.plans or []:
        plan = A.load_json(p, quiet=True)
        root = os.path.join(ROOT, plan["cache_root"])
        by = defaultdict(list)
        for n, c in plan["charts"].items():
            by[c["vid"]].append(n)
        for vid, charts in sorted(by.items()):
            charts = sorted(charts)
            if any(plan["rows"][k].get("after") is None or A.load_json(
                    notes_path(plan["lanesets"][plan["rows"][k]["after"]], root), required=("ok",), quiet=True) is None
                   for k in plan["charts"][charts[0]]["rows"]):
                continue
            _, matrix, asg, verdict = score_video(plan, vid, charts, "after", root)
            m = {c: {f: matrix[c][f]["f1"] for f in matrix[c]} for c in charts}
            videos[vid] = side_entry(vid, charts, asg, verdict, m, stored, os.path.relpath(p, ROOT).replace("\\", "/"))
    for p in a.scores or []:
        s = A.load_json(p, quiet=True)
        for vid, x in s.get("sides", {}).items():
            videos[vid] = side_entry(vid, x["charts"], x["assignment"], x["verdict"], x["matrix"], stored,
                                     os.path.relpath(p, ROOT).replace("\\", "/"))
    c = Counter((len(v["charts"]), v["decided"], v["agrees"]) for v in videos.values())
    out = dict(what="the pad side of each chart on the official singles uploads, decided by the 2x2 column+time F1 "
                    "matrix (lanef1.py) through the lanes rule 1 hands out; never from the map's stored sides, the "
                    "title order or the lower-level-is-Left convention. 'stored' is the map's side, shown only so a "
                    "disagreement can go to the owner; nothing here is applied to the map.",
               date=time.strftime("%Y-%m-%d"), scorer=SCORER, scorer_code=scorer_code(), rule=F.RULE1,
               rule_code=F.r1_code(), criteria=dict(side_floor=SIDE_FLOOR, side_margin=SIDE_MARGIN),
               field_side=FIELD_SIDE, counts={"%d charts, decided %s, agrees %s" % k: v for k, v in sorted(
                   c.items(), key=str)}, videos=dict(sorted(videos.items())))
    if a.write:
        A.write_json(os.path.join(ROOT, "sources", "official-sides.json"), out, encoding="utf-8", indent=1,
                     ensure_ascii=False, sort_keys=True)
    for k, v in out["counts"].items():
        print("  %-45s %d" % (k, v))
    dis = {v: x for v, x in videos.items() if x["agrees"] is False}
    print("%d videos, %d decided, %d disagree with the stored side%s" % (
        len(videos), sum(1 for x in videos.values() if x["decided"]), len(dis),
        "".join("\n  %s %s: matrix says %s, stored %s (margin %.2f)" % (v, x["charts"], x["sides"], x["stored"],
                                                                      x["margin"]) for v, x in sorted(dis.items()))))
    return 0


# ---------------------------------------------------------------- selfcheck and registration

def cmd_selfcheck(a):
    """The harness against production on one video with a cached .inset fit (never a held-out one):
    (1) the memoised anchors equal sprites._anchor_templates, array for array; (2) the extraction
    through the injected BEFORE lanes (the median-band arithmetic, equal to the .inset bytes) equals
    note_extract._read's own through receptors.field, which reads that .inset fit; (3) a second
    extraction through the same lanes is identical (determinism)."""
    census = F.read_frozen(F.CENSUS)
    key = "%s.%s.%d.%s" % (a.vid, a.band, a.ncols, a.side)
    r = next((x for x in census["rows"] if F.row_key(x) == key), None)
    if r is None or r["partition"] not in ("tune", "seen"):
        print("REFUSED: %s is not a tune or seen census row" % key)
        return 2
    root = os.path.join(DEV_ROOT, "selfcheck")
    guard_writes(root)
    mb = LB.load(a.vid)
    fit, err, same = F.recompute_row(r, mb)
    print("BEFORE fit from the cache: %s; equal to the cached .inset bytes: %s" % (err or fit["pitch"], same))
    if not same:
        return 1
    path = os.path.join(ROOT, "videos", a.vid + ".mp4")
    tw, th = sprites.size_for(float(np.median(np.diff(fit["xs"]))))
    t = time.time()
    real = sprites._anchor_templates(path, fit["y0"], fit["y1"], fit["xs"], th, tw, ANCHOR_N, NE.ANCHOR, NE.HIPASS,
                                     NE.REST)
    mine = memo_anchors(path, a.vid + "." + a.side, a.band, fit["y0"], fit["y1"], fit["xs"], th, tw, pct=NE.ANCHOR,
                        hp=NE.HIPASS, rest=NE.REST, root=root)
    ok1 = all((x is None and y is None) or (x is not None and y is not None and x.dtype == y.dtype
                                             and np.array_equal(x, y)) for x, y in zip(real, mine))
    print("(1) memoised anchors equal sprites._anchor_templates: %s (%.0fs)" % (ok1, time.time() - t))
    dur = a.dur or mb["dur"]
    ls = laneset(a.vid, a.band, a.ncols, a.side, fit, F.BEFORE_RULE, dur)
    t = time.time()
    mine = extract_laneset(ls, root, force=True)
    print("    harness: %s notes (%.0fs)" % (len(mine["notes"]) if mine["ok"] else mine["error"], time.time() - t))
    # production: receptors.field reads the cached .inset fit (it exists: nothing is fitted or
    # written), sprites.anchors the real one (its cached templates, or a fresh cut: the guard refuses
    # a write, so the video must have its templates cached), geometry() off so no scan is shared
    saved = R.geometry
    R.geometry = lambda *x, **k: (None, None, None)
    t = time.time()
    try:
        notes, meta = NE._read(a.vid, a.band, a.ncols, a.side, float(ls["dur"]), True)
    finally:
        R.geometry = saved
    ok2 = mine["ok"] and json.loads(json.dumps(notes)) == json.loads(json.dumps(mine["notes"])) \
        and meta["floor"] == mine["floor"]
    print("(2) extraction through the injected lanes equals production's: %s (%d notes, floor %.3f; %.0fs)"
          % (ok2, len(notes), meta["floor"], time.time() - t))
    again = extract_laneset(ls, root, force=True)
    ok3 = again["ok"] and again["notes"] == mine["notes"]
    print("(3) a second extraction through the same lanes is identical: %s" % ok3)
    ok = ok1 and ok2 and ok3
    print("VERDICT: %s" % ("SELFCHECK_OK" if ok else "SELFCHECK_FAILED"))
    return 0 if ok else 1


def cmd_register(a):
    got = F.registered(SCORER)
    if got and got["code"] == scorer_code():
        print("already registered:", SCORER, scorer_code())
        return 0
    F.append_chained(F.RULES, dict(
        rule=SCORER, kind="scorer", code=scorer_code(), extractor=extractor_params(),
        date=time.strftime("%Y-%m-%dT%H:%M:%S"),
        params=dict(tol_s=X.TOL, side_margin=SIDE_MARGIN, side_floor=SIDE_FLOOR, sign_p=SIGN_P, median_gain=MEDIAN_GAIN),
        statement="The F1 the lane rules' held-out gate reads (r1-oob-sym-respan's pre-registered effect). Per chart: "
                  "note_extract._read, unmodified, through a lane set injected as receptors.field (the BEFORE fit "
                  "recomputed from the median-band cache; the rule's fit), the anchors' 96-seek picture memoised per "
                  "video and cut as sprites._anchor_templates cuts it; the notes aligned to the file by "
                  "extract_repair.align and matched one-to-one per column within %.0f ms by extract_repair.match; "
                  "F1 = 2 matched / (file notes + extracted notes); a failed extraction scores 0. Official singles: the "
                  "video's charts assigned to its two fields by the summed-F1 maximum, separately through each lane "
                  "set (one chart: its better field); the map's stored side is never read. A side counts when every "
                  "assigned F1 is >= %.2f and beats every off-diagonal entry by >= %.2f. The gate: among charts whose "
                  "F1 changes (rescued raises excluded and reported), rises outnumber falls with a one-sided sign test "
                  "p <= %.2f; the median change over re-fitted charts >= +%.2f; no chart whose lanes the rule left "
                  "unchanged changes." % (1000 * X.TOL, SIDE_FLOOR, SIDE_MARGIN, SIGN_P, MEDIAN_GAIN)))
    print("registered", SCORER, scorer_code())
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--half", required=True, choices=("seen", "validate", "sealed"))
    p.add_argument("--charts", help="'|'-separated chart names (development halves only)")
    p.add_argument("--heldout-look")
    p.add_argument("--out")
    p = sub.add_parser("extract")
    p.add_argument("--plan", required=True)
    p.add_argument("--vid", required=True)
    p = sub.add_parser("score")
    p.add_argument("--plan", required=True)
    p.add_argument("--look")
    p.add_argument("--partial", action="store_true", help="development halves: score what is extracted so far")
    p.add_argument("--verbose", action="store_true")
    p = sub.add_parser("selfcheck")
    p.add_argument("--vid", required=True)
    p.add_argument("--band", required=True)
    p.add_argument("--ncols", type=int, required=True)
    p.add_argument("--side", required=True)
    p.add_argument("--dur", type=float)
    p = sub.add_parser("plan-sides")
    p.add_argument("--limit", type=int)
    p.add_argument("--out")
    p = sub.add_parser("sides")
    p.add_argument("--plans", nargs="*", help="sides plans (their extractions)")
    p.add_argument("--scores", nargs="*", help="the halves' score.json files (their side matrices)")
    p.add_argument("--write", action="store_true", help="write sources/official-sides.json")
    sub.add_parser("register")
    argv = list(sys.argv[1:] if argv is None else argv)
    # a YouTube id may start with "-": take the value after --vid literally
    if "--vid" in argv:
        i = argv.index("--vid")
        if i + 1 < len(argv) and argv[i + 1].startswith("-"):
            argv[i:i + 2] = ["--vid=" + argv[i + 1]]
    a = ap.parse_args(argv)
    if a.cmd == "score" and a.partial and a.look:
        print("REFUSED: a held-out look is never partial")
        return 2
    return {"plan": plan_half, "extract": cmd_extract, "score": cmd_score, "selfcheck": cmd_selfcheck,
            "register": cmd_register, "plan-sides": plan_sides, "sides": cmd_sides}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
