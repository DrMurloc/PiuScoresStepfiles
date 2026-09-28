# The whole-trace tick pricer (loop bucket #10). NOT gate code: nothing the corpus grade, the trace
# audit, loopcommit or supervise imports imports this file, so it can change without moving the gate
# (tick_repair.py is gate code - trace_audit imports it for its counter reads - which is why the
# pricer lives here and only borrows from it).
#
#   python -X utf8 -B tools/trace_pricer.py chart "<chart>" [--file <ssc>] [--all] [--proto] [--json]
#   python -X utf8 -B tools/trace_pricer.py harness freeze            (the injection population, frozen)
#   python -X utf8 -B tools/trace_pricer.py harness run --split tune|validate|sealed|all [--pricer v1|proto] [--workers N]
#   python -X utf8 -B tools/trace_pricer.py golden record|check
#   python -X utf8 -B tools/trace_pricer.py survey --only "<chart>" [--redo]         (one near miss: price, author, audit)
#   python -X utf8 -B tools/trace_pricer.py jobs --out <jobs.jsonl>                   (the near-miss survey as supervise jobs)
#   python -X utf8 -B tools/trace_pricer.py ledger [--date YYYY-MM-DD]                (the survey's records -> sources/)
#   python -X utf8 -B tools/trace_pricer.py version
#
# WHAT IT PRICES. The tick loop (tick_repair.py) reads each hold region from the counter within 0.6 s
# of it on both sides and prices it by the climb in between. This reads the WHOLE trace instead: on a
# play the counter counted, a read minus the file's own running count F(cut) is the file's cumulative
# error there, so the whole play is one piecewise-constant level (the research prototype's
# trace_dp/trace_cover, 2026-09-26). Each hold region is then priced by the level of the nearest
# vouched read before it and after it; regions with no vouched read between them are one cluster.
# It keeps the tick loop's refusals - a cluster of more than 4 regions or 4 s is a window (its total is
# measured, its interior is not), a bracket more than 0.6 s from its region with taps inside it is not
# read (a tap error there would be charged to the hold), the two sides must be one run, two adjacent
# clusters priced opposite ways share a misread plateau and both are refused - and adds:
#   * the trace audit's quiet margin: a read counts only 80 ms clear of every judged event and of
#     every hold region (tick_repair's 35 ms lets a player's early or late hits read as a level);
#   * the reader's known misreads (a 9 read as 5 or 8 in any digit, dropped digits, a truncation
#     shadow, a rail's leading 1) are dropped first, each only where the read is exactly that misread
#     of the value the file and the play's tracked level predict (the trace audit's rule), and the
#     level fit also takes a read as agreeing with a level when it is exactly the 9-as-5 misread of
#     that level's value, in any digit - how the pricer forgives 9-as-5 until bucket #3's atlas reads
#     a 9 - but never 9-as-8, which on a one-value plateau is a shift of one: the size of a tick error;
#   * a read vouches for a bracket only where its PLATEAU does: every quiet read between the two
#     judged events around it agrees with one fitted level, and at least 3 do (2 in a half);
#   * NO closure: a read at or after the file's last judged event is dropped (there the counter rests
#     at maxcombo, the certified total itself), and the end of the play is no anchor, so a cluster
#     with no read after it is unpriced. (The prototype priced the last cluster from the certified
#     total, and every one of its wrong ships in the injection harness was that cluster.) The one
#     anchor is the start of a region nothing is judged before: both counts are 0 there by definition;
#   * strict halves: the even frames of the scan and the odd frames, each priced on its own, must
#     both price every edited cluster, with the same member regions and the same difference.
# A chart CLOSES when the priced differences sum to the whole deficit (so every edit is a measured
# number and the unread clusters are, in total, right as they stand), on a play with GOODs, BADs or
# MISSes every cluster was priced, and every edited cluster passes strict halves.
#
# WHAT IT AUTHORS. Per edited cluster, the single integer #TICKCOUNTS rate over the cluster's span
# under which the converter derives the price (searched over every integer rate with the converter's
# own post-loop count, lattice_reauthor.Counts; never tick_repair.rate_cluster, whose two-rate
# fallback can hit any target), the rate after the span left as it was; failing that, one release
# moved by one of the block's own rows (tick_repair.try_tail), only toward where the rail the
# extraction saw ends. The candidate must then derive the price on every edited cluster, the file's
# own ticks everywhere else, and the certified count in total.
#
# BOTH FILES. A chart whose extraction candidate applied edits is priced and authored on the
# candidate AND on the original file. When one closes and the other does not, it parks; and every
# stretch where the two files judge differently (the carried note edits that change the count) must
# lie in a cluster both price, at the same price (its own counter step).
#
# WHAT A SHIP NEEDS BEYOND THAT. The trace audit, exactly as the gate runs it (trace_audit.audit_chart
# on the candidate against the import a23cee5: FLAT, every edit covered, the whole trace not OFF),
# and again with the audit's bracket widened to cover this pricer's own brackets (the reads that
# priced an edit may not vouch for it: FLAT then means the counter OUTSIDE the priced brackets
# agrees). A ship that edits while other clusters stay unpriced also needs a blind spot-check of the
# edited clusters' two plateaus (packets, never an expected value shown). Every ship is PROVISIONAL.
#
# GUARDS. No scan is ever made (a missing or incomplete scan parks the chart), no frame is decoded (a
# clock the census cannot serve parks it; the audit runs with decoding off), a survey job writes
# nothing outside this loop's scratch and the audit's (atomicio.forbid_writes), ORACLE_CONFLICT,
# quarantine, owner-revisit and identity-overlay charts are out of every population, and every record
# is stamped with the pricer version, the census, the base files, the scan, its seal and the atlas;
# a resume and the ledger both re-check every stamp against today's inputs (stamps_current), so
# neither serves a stale record. The pricer version hashes this file's syntax tree without its docstrings
# (comments are never in it), so a record outlives an edit to the prose and no edit to the code.
# SCAN_POLICY lets the pricer READ a legacy scan (no completion sidecar) while the owner rules on it,
# which relaxes the bucket's guard 1 ("only sealed #3 scans are read"); a SHIP-CANDIDATE still needs
# a sealed scan (SHIP_NEEDS_SEALED_SCAN), and a chart that would be one on a legacy scan parks with its
# evidence kept. A held-out split of a population whose looks are spent is refused (SPENT).
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bisect
import hashlib
import json
import random
import re
import time
from collections import Counter

import atomicio as A           # noqa: E402
import combo_reader as CR      # noqa: E402
import corpus_map              # noqa: E402
import extract_repair as E     # noqa: E402  (piu-annotate on the path; refuses a converter without the lattice)
import guards as G             # noqa: E402
import tick_repair as T        # noqa: E402  (chain/runs, the clock, the display lag, the schedule writer, try_tail)
import trace_audit as TA       # noqa: E402  (load_events, misread, segment, the clock index, audit_chart)

ROOT = E.ROOT
TOOLS = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(ROOT, "work", "tickrepair-1-scratch")
NEAR_SOURCE = os.path.join(ROOT, "sources", "tick-loop-2026-09-23.json")      # the 75 near misses (records with a clock and reads)
EXTRACT_CENSUS = os.path.join(ROOT, "sources", "extract-loop-2026-09-23.json")  # which near misses carry an extraction candidate
GOLDEN = os.path.join(ROOT, "sources", "tick-golden-2026-09-28.json")

PARAMS = dict(
    conf=0.60,            # the reader's confidence floor (tick_repair.CONF, trace_audit's conf)
    quiet=0.080,          # s: a read's cut this close to a judged event is not used (trace_audit's quiet)
    hold_margin=0.080,    # s: nor one inside a hold region or this close to one (trace_audit's hold_margin)
    penalty=6,            # the level fit's cost per level change, in disagreeing reads (trace_dp / trace_audit)
    level_min=3,          # a level needs this many reads to be fitted at all
    seg_min=4,            # a fitted segment keeps this many agreeing reads, or is dropped
    span=0.60,            # s: a bracket further than this from its region may not carry a tap
    window_regions=4,     # a cluster priced as one may hold this many regions...
    window_seconds=4.0,   # ...over this long
    rate_max=128,         # ticks per beat the single-rate search goes to
    bracket_floor=0.60,   # s: the strict audit's bracket is never narrower than the gate's
    start_anchor=True,    # a region with nothing judged before it is read from level 0 (both counts are 0 there)
    confusions=[[9, 5, [0, 1, 2, 3]], [9, 8, [0, 1, 2, 3]]],   # the audit's misread table (true, read, digit positions): the drop filter
    fit_confusions=[[9, 5, [0, 1, 2, 3]]],                      # what the level fit forgives: 9-as-5 only (see segment)
    plateau_min=3,        # a bracket's plateau (the reads between two events) needs this many agreeing reads, none against
    plateau_min_half=2,   # ...and this many in one half of the frames
)
SCAN_POLICY = "complete"   # "sealed": a scan with its completion sidecar only; "complete": also a legacy scan that
                           # parses and reaches within 3 s of its video's end (fsck's rule), sha-pinned in the record.
                           # "complete" relaxes the bucket's guard 1 for PRICING only, pending the owner's scan-policy ruling
SHIP_NEEDS_SEALED_SCAN = True   # guard 1 for every SHIP-CANDIDATE whatever SCAN_POLICY reads: a chart that would be a
                                # candidate on a legacy scan is a PARK ("legacy scan (awaiting the scan-policy ruling)"),
                                # every piece of its evidence kept; only the owner's ruling changes this


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def _lf(path):
    with open(path, "rb") as f:
        return f.read().replace(b"\r\n", b"\n")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def _code_digest(path):
    """sha256 of a module's syntax tree with its docstrings removed: what the code does, not how its
    prose reads (comments never reach the tree)."""
    import ast
    tree = ast.parse(_lf(path))
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                and isinstance(body[0].value.value, str):
            node.body = body[1:] or [ast.Pass()]
    return sha(ast.dump(tree, include_attributes=False).encode())


def pricer_version():
    """sha256 over this file's code (docstrings and comments aside), every other tools/ module it reads
    a verdict through (trace_audit's own closure walk, from this file; their bytes, LF), the converter's
    modules and PARAMS: a record written by any other pricer is stale."""
    files = TA.tool_closure("trace_pricer.py")
    h = hashlib.sha256()
    for f in files:
        d = _code_digest(os.path.join(TOOLS, f)) if f == "trace_pricer.py" else sha(_lf(os.path.join(TOOLS, f)))
        h.update(("tools/%s\0" % f).encode() + d.encode() + b"\n")
    for k, v in sorted(TA.AUDIT_SOURCES.items()):
        if k.startswith("piu_annotate/"):
            h.update(("%s\0%s\n" % (k, v)).encode())
    h.update(json.dumps(dict(PARAMS, scan_policy=SCAN_POLICY), sort_keys=True).encode())
    return h.hexdigest()


# ---------------------------------------------------------------- inputs

def scan_state(vid, band):
    """(rows, stamp) for a band's counter scan, or (None, why). Never scans: a missing, broken or
    incomplete scan is a park (guard: --no-scan)."""
    path = CR.scan_path(vid, band)
    if not os.path.exists(path):
        return None, "no counter scan for %s band %s (the pricer never scans)" % (vid, band)
    rows = A.read_jsonl(path, quiet=True)
    if rows is None:
        return None, "the counter scan for %s band %s is broken (read as missing)" % (vid, band)
    sidecar = A.load_json(A.done_path(path), quiet=True) if os.path.exists(A.done_path(path)) else None
    last = float(rows[-1][0]) if rows else None
    dur = video_seconds(vid)
    stamp = dict(path=os.path.relpath(path, ROOT).replace(os.sep, "/"), sha256=sha(open(path, "rb").read()),
                 atlas=CR.atlas_digest(), sealed=sidecar is not None, rows=len(rows), last=last, video_seconds=dur)
    if sidecar is None:
        if SCAN_POLICY == "sealed":
            return None, "the scan for %s band %s has no completion sidecar (policy: sealed only)" % (vid, band)
        if last is None or dur is None or last < dur - 3.0:
            return None, "the legacy scan for %s band %s ends at %s of a %s s video (fsck: incomplete)" % (vid, band, last, dur)
    elif sidecar.get("stopped") not in (None, "end of video") and (last is None or dur is None or last < dur - 3.0):
        return None, "the sealed scan for %s band %s stopped early (%s)" % (vid, band, sidecar.get("stopped"))
    return rows, stamp


_DUR = {}


def video_seconds(vid):
    """The cached video's length from its container (opening it is not a decode)."""
    if vid not in _DUR:
        import cv2
        cap = cv2.VideoCapture(os.path.join(ROOT, "videos", vid + ".mp4"))
        fps, n = cap.get(cv2.CAP_PROP_FPS) or 0, cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        cap.release()
        _DUR[vid] = round(n / fps, 4) if fps and n else None
    return _DUR[vid]


def clock_for(c, ev):
    """The video clock for this file from the extraction and tick loops' census records (newest
    first), served only when measured on the same video and side and when the file's timing still
    matches the file it was measured on - trace_audit.audit_chart's own rule. Never measured here."""
    for cand in TA.alignment_index().get(c["chart"], []):
        if cand["fitted_on"] < TA.PARAMS["min_fit"] or (cand.get("vid"), cand.get("side")) != (c["vid"], c["side"]):
            continue
        ref = TA.blob_path(cand["commit"], c["ssc_rel"])
        ref_ev = TA.load_events(ref, E.block_tag(c["key"])) if ref else None
        if not ref_ev or ref_ev.get("error"):
            continue
        ok, worst = TA.same_clock(ev, ref_ev, TA.PARAMS["timing_tol"])
        if ok:
            return dict(source=cand["source"], commit=cand["commit"], offset=cand["offset"], clock=cand["clock"], fitted_on=cand["fitted_on"])
    return None


def load_inputs(c, path, clock=None, scan=None):
    """Everything the pricer reads for one chart and one file, or dict(park=why)."""
    tag = E.block_tag(c["key"])
    data = open(path, "rb").read()
    ev = TA.load_events(path, tag)
    if ev.get("error"):
        return dict(park="file: " + ev["error"])
    play = TA.play_of(c["vid"], c["side"])
    if not play:
        return dict(park="no maxcombo on the result screen")
    corrupt = G.footage_corrupt_reason(c["vid"], play["band"])
    if corrupt:
        return dict(park=corrupt, verdict="FOOTAGE_CORRUPT")
    rows, st = scan if scan is not None else scan_state(c["vid"], play["band"])
    if rows is None:
        return dict(park=st)
    clk = clock or clock_for(c, ev)
    if not clk:
        return dict(park="no video clock the census can serve for this file (the pricer never measures one)")
    raw = [(i, float(t), int(v)) for i, (t, v, cf) in enumerate(rows) if v is not None and cf >= PARAMS["conf"] and 4 <= v <= play["maxcombo"]]
    return dict(chart=c["chart"], key=c["key"], expected=c["expected"], play=play, ev=ev, raw=raw, clock=clk, scan=st,
                block_sha=G.block_sha_text(data, tag), header_sha=TA.hashlib.sha256(TA._header(data).encode("utf-8")).hexdigest(),
                file_sha=sha(data.replace(b"\r\n", b"\n")))


def events_view(ev, regions=None, times=None):
    """The pricer's view of a file's judged events: all event times, the hold regions [(t0, t1, ticks)],
    the tap and head times outside every region, the tap times (for the lag)."""
    regions = regions if regions is not None else [tuple(r) for r in ev["regions"]]
    times = times if times is not None else ev["times"]
    outside = [t for t, k in zip(ev["times"], ev["kinds"]) if k != "tick" and not any(a - 1e-3 <= t <= b + 1e-3 for a, b, _ in regions)]
    return dict(times=sorted(times), regions=regions, taps_only=sorted(outside), tap_times=ev["tap_times"])


# ---------------------------------------------------------------- the trace

def monotone(play):
    """No BAD or MISS: nothing resets the counter (a GOOD neither breaks nor increments it)."""
    return play["clean"] or ((play.get("bad") or 0) + (play.get("miss") or 0)) == 0


def prepare(inp, view):
    """The clock with its display lag, measured once on every read (tick_repair.measure_lag on the
    chart's isolated taps), for the full trace and both halves alike."""
    b = 1 + inp["clock"]["clock"] / 100.0
    a = -inp["clock"]["offset"] * b
    clock = T.Clock(a, b)
    reads = [(t, v) for _, t, v in inp["raw"]]
    first = [(t, v, 0) for t, v in T.chain(reads)] if monotone(inp["play"]) else T.runs(reads)
    lag, n_lag = T.measure_lag(first, view["tap_times"], [dict(t0=r[0], t1=r[1]) for r in view["regions"]], clock)
    clock.lag = lag
    return clock, n_lag


def marks_of(inp, view, clock, sub=None, P=PARAMS):
    """The agreeing reads of the fitted levels: [(cut, run, level)] sorted, from the whole scan or
    one parity of its frames (sub 0 even, 1 odd)."""
    play = inp["play"]
    E_ = view["times"]
    last = E_[-1] if E_ else -1e9
    mono = monotone(play)

    def F(cut):
        return bisect.bisect_right(E_, cut)
    raw = [(t, v) for i, t, v in inp["raw"] if sub is None or i % 2 == sub]
    # the known misreads out first, each against the value the file and the tracked level predict
    keep, recent, level = [], [], 0
    for t, v in raw:
        cut = clock.cut(t)
        f = F(cut)
        k = bisect.bisect_left(E_, cut - P["quiet"])
        quiet = not (k < len(E_) and E_[k] <= cut + P["quiet"])
        bases = {0, level} if mono else {level}
        if any(TA.misread(v, f + L + d, P) for L in bases for d in ((0,) if quiet else (-1, 0, 1))):
            continue
        keep.append((t, v))
        if quiet:
            recent = (recent + [v - f])[-9:]
            if len(recent) >= 5:
                level = Counter(recent).most_common(1)[0][0]
    reads = [(t, v, 0) for t, v in T.chain(keep)] if mono else T.runs(keep)
    holds = [(r[0] - P["hold_margin"], r[1] + P["hold_margin"]) for r in view["regions"]]
    per = {}
    for t, v, run in reads:
        cut = clock.cut(t)
        if cut >= last or TA.in_spans(cut, holds):
            continue            # no rest reads: the counter at rest is the certified total itself
        k = bisect.bisect_left(E_, cut - P["quiet"])
        if k < len(E_) and E_[k] <= cut + P["quiet"]:
            continue
        per.setdefault(run, []).append((cut, v - F(cut), v, F(cut)))
    if not mono:
        for run, pts in per.items():
            base = Counter(e for _, e, _, _ in pts).most_common(1)[0][0]
            per[run] = [q for q in pts if not TA.misread(q[2], q[3] + base, P)]
    # A read is a mark only where its PLATEAU vouches for it: the quiet reads between two consecutive
    # judged events all show one value, so every one of them must agree with one kept level, and at
    # least plateau_min (plateau_min_half in a half) must. A kept segment can otherwise lend its level
    # to two stray frames just past a hold (an injected +1 on ESCAPE S15 was charged to the next
    # cluster by the two reads between them: the level either side was strong, the plateau was not).
    need = P["plateau_min"] if sub is None else P["plateau_min_half"]
    marks = []
    for run, pts in per.items():
        pts = sorted(pts)
        level_of = {}
        for s in segment(pts, P):
            for i in s["idx"]:
                level_of[i] = s["level"]
        plateaus = {}
        for i, q in enumerate(pts):
            plateaus.setdefault(q[3], []).append(i)       # q[3] = F(cut): one value between two events
        for f, ix in plateaus.items():
            lv = {level_of.get(i) for i in ix}
            if len(lv) != 1 or None in lv or len(ix) < need:
                continue
            for i in ix:
                marks.append((pts[i][0], run, level_of[i]))
    marks.sort()
    return marks


def segment(pts, P=PARAMS):
    """pts [(cut, err, value, F)] sorted -> [{level, reads: [cut, ...]}]: trace_audit.segment's
    piecewise-constant fit (a disagreeing read costs 1, a change of level `penalty`), except that a
    read also agrees with a level when it is exactly the 9-as-5 misread of the value that level
    predicts, in any digit, or one of the structural misreads (dropped digits, the truncation shadow,
    a rail's leading 1) - the research prototype's forgiveness, over every digit (`fit_confusions`).
    Never 9-as-8 here: between two events the counter shows ONE value, so a whole plateau whose
    value ends in 8 would agree with the level one above - exactly the size of a tick error (an
    injected +1 on ESCAPE S15 shipped wrongly that way). The drop filter before the fit keeps the
    audit's full table; dropping a read can hide no step, since a real one moves every read.
    Levels are the errors at least level_min reads show exactly; segments keep seg_min agreeing
    reads or are dropped."""
    if not pts:
        return []
    cnt = Counter(e for _, e, _, _ in pts)
    levels = [lv for lv, n in cnt.items() if n >= P["level_min"]] or [cnt.most_common(1)[0][0]]
    L = len(levels)
    PF = dict(P, confusions=P["fit_confusions"])

    def agree(p, lv):
        return p[1] == lv or TA.misread(p[2], p[3] + lv, PF)
    cost = [0 if agree(pts[0], lv) else 1 for lv in levels]
    back = []
    for i in range(1, len(pts)):
        bk_ = min(range(L), key=lambda k: cost[k])
        bc = cost[bk_]
        nc, bk = [], []
        for k in range(L):
            m = 0 if agree(pts[i], levels[k]) else 1
            if cost[k] <= bc + P["penalty"]:
                nc.append(cost[k] + m); bk.append(k)
            else:
                nc.append(bc + P["penalty"] + m); bk.append(bk_)
        cost = nc
        back.append(bk)
    k = min(range(L), key=lambda k: cost[k])
    path = [k]
    for bk in reversed(back):
        k = bk[k]
        path.append(k)
    path = path[::-1]
    segs = []
    for i, k in enumerate(path):
        lv = levels[k]
        if not segs or segs[-1]["level"] != lv:
            segs.append(dict(level=lv, reads=[], idx=[]))
        if agree(pts[i], lv):
            segs[-1]["reads"].append(pts[i][0])
            segs[-1]["idx"].append(i)
    return [s for s in segs if len(s["reads"]) >= P["seg_min"]]


def price(view, marks, P=PARAMS):
    """The clusters and their prices from the marks (trace_cover.price, without its closure anchors)."""
    regions = view["regions"]
    taps_only = view["taps_only"]
    mt = [m[0] for m in marks]
    n = len(regions)
    out, i = [], 0
    while i < n:
        r0 = regions[i][0]
        k = bisect.bisect_left(mt, r0) - 1
        A_ = marks[k] if k >= 0 else None
        anchor = None
        if A_ is None and P["start_anchor"] and bisect.bisect_left(view["times"], r0 - 2e-3) == 0:
            # nothing is judged before this region: the file's count and the counter's are both 0 there
            # by definition (not closure - the certified total says nothing about it); the counter draws
            # nothing below 4, so this is the one level no read can show
            A_ = (r0, 0, 0)
            anchor = "nothing is judged before it: both counts are 0 there"
        j = i
        while True:
            r1 = regions[j][1]
            k2 = bisect.bisect_right(mt, r1)
            nxt = regions[j + 1][0] if j + 1 < n else 1e18
            if k2 < len(marks) and marks[k2][0] < nxt:
                B_ = marks[k2]
                break
            if j + 1 >= n:
                B_ = None
                break
            j += 1
        mem = list(range(i, j + 1))
        t0, t1 = regions[i][0], regions[j][1]
        ticks = sum(regions[q][2] for q in mem)
        why, taps_between = None, None
        if A_ is None or B_ is None:
            why = "no reading " + ("before" if A_ is None else "") + (" and " if A_ is None and B_ is None else "") + ("after" if B_ is None else "")
        elif A_[1] != B_[1]:
            why = "the combo broke between the readings (run %d -> %d)" % (A_[1], B_[1])
        elif len(mem) > P["window_regions"] or t1 - t0 > P["window_seconds"]:
            why = "window: %d regions over %.1f s priced as one - the interior is unobservable" % (len(mem), t1 - t0)
        else:
            taps_between = bisect.bisect_left(taps_only, B_[0]) - bisect.bisect_right(taps_only, A_[0])
            if (B_[0] - t1 > P["span"] or t0 - A_[0] > P["span"]) and taps_between:
                why = "a reading %.2f s before / %.2f s after with %d tap(s) between - a tap error there would be charged to the hold" % (
                    t0 - A_[0], B_[0] - t1, taps_between)
        rec = dict(regions=mem, t0=round(t0, 4), t1=round(t1, 4), ticks=ticks, before=None, after=None, diff=None, price=None, why=why,
                   taps_between=taps_between)
        if A_ is not None:
            rec["before"] = dict(cut=round(A_[0], 3), run=A_[1], level=A_[2], **({"anchor": anchor} if anchor else {}))
        if B_ is not None:
            rec["after"] = dict(cut=round(B_[0], 3), run=B_[1], level=B_[2])
        if not why:
            d = B_[2] - A_[2]
            if ticks + d < 0:
                rec["why"] = "the readings price it below zero (%d): one of them is a misread" % (ticks + d)
            else:
                rec["diff"], rec["price"] = d, ticks + d
        out.append(rec)
        i = j + 1
    for k in range(len(out) - 1):
        x, y = out[k], out[k + 1]
        if x["diff"] and y["diff"] and x["diff"] * y["diff"] < 0:
            why = "priced %+d and %+d either side of one reading - a misread of that plateau" % (x["diff"], y["diff"])
            for z in (x, y):
                z.update(diff=None, price=None, why=why)
    return out


def sig(clusters):
    return {tuple(c["regions"]): c["diff"] for c in clusters if c["diff"] is not None}


def judge(inp, view, halves="strict", P=PARAMS):
    """Price the full trace and both halves; the chart CLOSES or parks with why."""
    clock, n_lag = prepare(inp, view)
    full = price(view, marks_of(inp, view, clock, None, P), P)
    D = inp["expected"] - len(view["times"])
    priced = [c for c in full if c["diff"] is not None]
    S = sum(c["diff"] for c in priced)
    edits = [c for c in priced if c["diff"]]
    out = dict(deficit=D, lag=clock.lag, lag_taps=n_lag, clusters=full, priced=len(priced), unpriced=len(full) - len(priced),
               priced_regions=sum(len(c["regions"]) for c in priced), regions=len(view["regions"]), diff_sum=S, edits=len(edits))
    if S != D:
        return dict(out, verdict="PARK", reason="priced %d of %d clusters; their differences sum to %+d against a deficit of %+d" % (
            len(priced), len(full), S, D))
    if not inp["play"]["clean"] and len(priced) < len(full):
        return dict(out, verdict="PARK", reason="closes on %d of %d clusters, but the play is not a full combo (maxcombo %d of %d judged): an unread cluster could hide a GOOD or a break" % (
            len(priced), len(full), inp["play"]["maxcombo"], inp["play"]["judged"]))
    if halves:
        hs = [sig(price(view, marks_of(inp, view, clock, s, P), P)) for s in (0, 1)]
        out["halves"] = [{str(list(k)): v for k, v in h.items() if k in {tuple(c["regions"]) for c in edits}} for h in hs]
        for c in edits:
            key = tuple(c["regions"])
            a, b = hs[0].get(key), hs[1].get(key)
            bad = (a != c["diff"] or b != c["diff"]) if halves == "strict" else (a is not None and b is not None and a != b)
            if bad:
                return dict(out, verdict="PARK", reason="halves: the cluster at %.2f-%.2fs is priced %+d by every frame, %s by the even frames and %s by the odd" % (
                    c["t0"], c["t1"], c["diff"], "unpriced" if a is None else "%+d" % a, "unpriced" if b is None else "%+d" % b))
    if not edits:
        return dict(out, verdict="EXACT" if D == 0 else "PARK", reason="no cluster priced off the file" + ("" if D == 0 else " (deficit %+d)" % D))
    return dict(out, verdict="CLOSES", reason="%d edited cluster(s), %d of %d clusters priced, the differences sum to the deficit %+d%s" % (
        len(edits), len(priced), len(full), D, ", strict halves" if halves == "strict" else ""))


# ---------------------------------------------------------------- the research prototype (baseline only)

def proto_judge(inp, view, strict=True):
    """trace_cover.price + b8_inject's gate as the research ran them (35 ms JIT, 9-as-5 forgiven in the
    fit, the closure anchors at both ends, halves by read index): the injection baseline's pricer,
    run on this harness's own population so the baseline is apples to apples. Never used to ship."""
    import collections
    JIT, Pn = 0.035, 6
    clean = inp["play"]["clean"]
    b = 1 + inp["clock"]["clock"] / 100.0
    a = -inp["clock"]["offset"] * b
    E_ = view["times"]
    regions = view["regions"]
    taps_only = view["taps_only"]
    raw = [(t, v) for _, t, v in inp["raw"]]
    reads = [(t, v, 0) for t, v in T.chain(raw)] if clean else T.runs(raw)
    clock = T.Clock(a, b)
    lag, _ = T.measure_lag(reads, view["tap_times"], [dict(t0=r[0], t1=r[1]) for r in regions], clock)
    D = inp["expected"] - len(E_)

    def segment(pts):
        cnt = collections.Counter(e for _, e, _ in pts)
        levels = [l for l, n in cnt.items() if n >= 3] or [cnt.most_common(1)[0][0]]

        def agree(e, v, l):
            return e == l or (v % 10 == 5 and e + 4 == l) or ((v // 10) % 10 == 5 and e + 40 == l)
        L = len(levels)
        cost = [0 if agree(pts[0][1], pts[0][2], l) else 1 for l in levels]
        back = []
        for i in range(1, len(pts)):
            bk_ = min(range(L), key=lambda k: cost[k]); bc = cost[bk_]
            nc, bk = [], []
            e, v = pts[i][1], pts[i][2]
            for k in range(L):
                m = 0 if agree(e, v, levels[k]) else 1
                if cost[k] <= bc + Pn:
                    nc.append(cost[k] + m); bk.append(k)
                else:
                    nc.append(bc + Pn + m); bk.append(bk_)
            cost = nc; back.append(bk)
        k = min(range(L), key=lambda k: cost[k]); path = [k]
        for bk in reversed(back):
            k = bk[k]; path.append(k)
        path = path[::-1]
        segs = []
        for i, k in enumerate(path):
            lv = levels[k]
            if not segs or segs[-1]["level"] != lv:
                segs.append(dict(level=lv, reads=[]))
            if agree(pts[i][1], pts[i][2], lv):
                segs[-1]["reads"].append(pts[i][0])
        return [s for s in segs if len(s["reads"]) >= 4]

    def pr(sub):
        per = {}
        for idx, (t, v, run) in enumerate(reads):
            if sub is not None and idx % 2 != sub:
                continue
            cut = a + b * (t - lag)
            k = bisect.bisect_left(E_, cut - JIT)
            if k < len(E_) and E_[k] <= cut + JIT:
                continue
            per.setdefault(run, []).append((cut, v - bisect.bisect_right(E_, cut), v))
        marks = []
        for run, pts in per.items():
            if pts:
                for s in segment(sorted(pts)):
                    for c in s["reads"]:
                        marks.append((c, run, s["level"]))
        marks.sort()
        mt = [m[0] for m in marks]
        n = len(regions)
        cl, i = [], 0
        while i < n:
            r0 = regions[i][0]
            k = bisect.bisect_left(mt, r0) - 1
            A_ = marks[k] if k >= 0 else ((-1e9, 0, 0) if clean else None)
            jdx = i
            while True:
                r1 = regions[jdx][1]
                k2 = bisect.bisect_right(mt, r1)
                nxt = regions[jdx + 1][0] if jdx + 1 < n else 1e9
                if k2 < len(marks) and marks[k2][0] < nxt:
                    B_ = marks[k2]; break
                if jdx + 1 >= n:
                    B_ = (1e9, 0, D) if clean else None; break
                jdx += 1
            mem = list(range(i, jdx + 1))
            t0, t1 = regions[i][0], regions[jdx][1]
            why = None
            if A_ is None or B_ is None:
                why = "no reading"
            elif A_[1] != B_[1]:
                why = "reset"
            elif len(mem) > 4 or t1 - t0 > 4.0:
                why = "window"
            else:
                lo, hi = max(A_[0], -1e8), min(B_[0], 1e8)
                tb = bisect.bisect_left(taps_only, hi) - bisect.bisect_right(taps_only, lo)
                if (hi - t1 > 0.6 or t0 - lo > 0.6) and tb:
                    why = "far"
            cl.append(dict(regions=mem, diff=None if why else B_[2] - A_[2], t0=t0, t1=t1))
            i = jdx + 1
        for k in range(len(cl) - 1):
            x, y = cl[k], cl[k + 1]
            if x["diff"] and y["diff"] and x["diff"] * y["diff"] < 0:
                x["diff"] = y["diff"] = None
        return cl
    full = pr(None)
    priced = [c for c in full if c["diff"] is not None]
    S = sum(c["diff"] for c in priced)
    edits = [c for c in priced if c["diff"]]
    out = dict(deficit=D, clusters=full, diff_sum=S)
    if S != D:
        return dict(out, verdict="PARK", reason="sum")
    hs = [sig(pr(s)) for s in (0, 1)]
    for c in edits:
        key = tuple(c["regions"])
        x, y = hs[0].get(key), hs[1].get(key)
        if (strict and (x != c["diff"] or y != c["diff"])) or (not strict and x is not None and y is not None and x != y):
            return dict(out, verdict="PARK", reason="halves")
    return dict(out, verdict="CLOSES" if edits else ("EXACT" if D == 0 else "PARK"), reason="")


# ---------------------------------------------------------------- the injection harness

HARNESS_DIR = os.path.join(SCRATCH, "harness")
POPULATION = os.path.join(HARNESS_DIR, "population-v2.json")   # v1 (2026-09-28 07:20) held out three research-seen charts; no look was taken on it
SEED = 20260928
PER_CHART = 6          # regions injected per chart (each +1 and, where a tick is there to take, -1): the research protocol
HELDOUT_LOOKS = os.path.join(HARNESS_DIR, "heldout-looks.jsonl")   # next to the population: every look at a held-out split, hash-chained
# A population whose held-out splits have been looked at by more than the one pricer they were drawn to
# grade is spent: every later revision is graded on a freshly drawn population, never on these splits
# again (the full account of each look is in HELDOUT_LOOKS). Keyed by the population file's LF sha256.
SPENT = {
    "fb33a493b3270003a9c6230456f8011f71d58fd4d038eba1f65999594ef9dff5":
        "population v2: validate and sealed were looked at by the research prototype (07:43, split all), by pricer "
        "a4e89b1a (07:46 validate, 07:48 sealed) and by the rejected 35 ms revision-2 candidate c4e3e7f5 (08:06 "
        "validate, 08:07 sealed), 2026-09-28. Spent for every later revision: draw population v3 with every v2 "
        "chart forced into tune.",
}
HELDOUT = ("validate", "sealed", "all")
_POP_SHA = {}


def population_sha(path=None):
    path = path or POPULATION
    if path not in _POP_SHA:
        _POP_SHA[path] = sha(_lf(path))
    return _POP_SHA[path]


def heldout_refusal(split, path=None):
    """Why a run on this split of the population is refused, or None: a held-out split of a spent
    population is never priced again, by any pricer, through `harness run` or around it."""
    if split in HELDOUT and population_sha(path) in SPENT:
        return "refused: %s's held-out splits are spent - %s" % (os.path.basename(path or POPULATION), SPENT[population_sha(path)])
    return None


def append_look(row):
    """One held-out look onto HELDOUT_LOOKS, chained to the line before it (lanefit's format)."""
    prev = "0" * 64
    text = open(HELDOUT_LOOKS, encoding="utf-8").read() if os.path.exists(HELDOUT_LOOKS) else ""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if lines:
        prev = sha(lines[-1].encode("utf-8"))
    A.write_text(HELDOUT_LOOKS, text + json.dumps(dict(row, prev=prev), sort_keys=True, ensure_ascii=False) + "\n",
                 encoding="utf-8", newline="\n")


def excluded():
    """Charts out of every population: ORACLE_CONFLICT, quarantine, owner-revisit - and the identity
    overlays' re-keys and withdrawals, read from whichever overlay files sources/ holds (none on main at
    882e1ad; merge round 1 lands 2026-09-27's)."""
    out = {}
    oc = json.load(open(os.path.join(ROOT, "sources", "oracle-conflict.json"), encoding="utf-8"))
    for c in oc.get("charts", []):
        out[c["chart"]] = "ORACLE_CONFLICT"
    for name in TA.quarantine()[0]:
        out[name] = "quarantine"
    for name in (TA.owner_revisit() or {}):
        out[name] = "owner-revisit"
    import glob
    # the identity overlays: the committed ones, and the copies of the ones merge round 1 accepted
    # (loops/merge-r1, read with `git show`, never checked out) until they reach this branch; with
    # merge-r1's rebuilt ORACLE_CONFLICT likewise - a superset, so a chart the round re-keys or
    # withdraws is out before any population is drawn
    for p in sorted(glob.glob(os.path.join(ROOT, "sources", "identity-overlay-*.json")) + glob.glob(os.path.join(SCRATCH, "identity-overlay-*.json"))):
        for r in json.load(open(p, encoding="utf-8")).get("rows", []):
            if r.get("chart"):
                out.setdefault(r["chart"], "identity overlay " + os.path.basename(p))
    extra = os.path.join(SCRATCH, "oracle-conflict.merge-r1.json")
    if os.path.exists(extra):
        for c in json.load(open(extra, encoding="utf-8")).get("charts", []):
            out.setdefault(c["chart"], "ORACLE_CONFLICT (merge-r1)")
    return out


RESEARCH_CODE = [os.path.join(ROOT, "work", "research-2026-09-26", "b8circ"), os.path.join(ROOT, "work", "research-2026-09-26", "repairloops")]


def named_in_docs():
    """Chart names the docs or tools spell out - and the whole-trace research's own code and its
    wrong-ship list (work/research-2026-09-26/b8circ, repairloops) - tune-only, never held out (the
    cross-cutting rule). v1 of the population scanned docs/ and tools/ only, so three charts the
    research had already looked at (Altale S12, ESCAPE S15 in validate, Stardream D11 in sealed) were
    held out; v2 was drawn before any held-out look to put them in tune."""
    text = ""
    for d in [os.path.join(ROOT, "docs"), os.path.join(ROOT, "tools")] + RESEARCH_CODE:
        for dp, _, fs in os.walk(d):
            for f in fs:
                if f.endswith((".md", ".py")) or f == "b8_inject_wrong.json":
                    try:
                        text += open(os.path.join(dp, f), encoding="utf-8", errors="replace").read()
                    except OSError:
                        pass
    return text


def family(name):
    """A song family: the chart name without its level, SHORT CUT / FULL SONG marks and pt./2 suffixes."""
    s = re.sub(r"\s+[SD]P?\d+$", "", name)
    s = re.sub(r"\s*-\s*(SHORT CUT|FULL SONG|REMIX)\s*-\s*", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def split_of(name, named):
    if name in named:
        return "tune"
    h = int(hashlib.sha256(("tickrepair-1 split v1\0" + family(name)).encode()).hexdigest(), 16) % 10   # the same deal as v1
    return "tune" if h < 5 else ("validate" if h < 8 else "sealed")


def _pop_job(c):
    path = os.path.join(ROOT, "simfiles", *c["ssc_rel"].split("/"))
    try:
        inp = load_inputs(c, path)
    except Exception as ex:
        return dict(chart=c["chart"], out="error %s: %s" % (type(ex).__name__, str(ex)[:120]))
    if inp.get("park"):
        return dict(chart=c["chart"], out=inp["park"])
    if not inp["play"]["clean"]:
        return dict(chart=c["chart"], out="not a full combo")
    if inp["ev"]["implied"] != c["expected"]:
        return dict(chart=c["chart"], out="not exact")
    if not inp["ev"]["regions"]:
        return dict(chart=c["chart"], out="no hold regions")
    return dict(chart=c["chart"], out="ok", key=c["key"], block_sha=inp["block_sha"], header_sha=inp["header_sha"], file_sha=inp["file_sha"],
                scan=inp["scan"], clock=inp["clock"], regions=len(inp["ev"]["regions"]),
                minus_ok=[k for k, r in enumerate(inp["ev"]["regions"]) if r[2] > 0])


def harness_freeze(workers):
    """The injection population, frozen before any pricer is graded on it: every certified chart exact
    now, on a full-combo play, with a complete scan and a census clock, less the excluded charts; split
    tune / validate / sealed by song family (charts the docs or tools name are tune-only), and the
    injection plan drawn with a fixed seed."""
    if os.path.exists(POPULATION):
        sys.exit("refused: %s exists - a frozen population is never re-drawn (write a v2)" % POPULATION)
    ex = excluded()
    named = named_in_docs()
    allc = E.charts()
    jobs = []
    for n, c in sorted(allc.items()):
        if n in ex:
            continue
        play = TA.play_of(c["vid"], c["side"])
        if not play or not play["clean"] or not os.path.exists(CR.scan_path(c["vid"], play["band"])):
            continue            # cheap filters first: a full combo with a scan on disk
        jobs.append(c)
    print("%d certified, %d excluded, %d full combos with a scan to load" % (len(allc), len(ex), len(jobs)), flush=True)
    res = TA.pool_map(_pop_job, jobs, workers)
    ok = [r for r in res if r["out"] == "ok"]
    rng = random.Random(SEED)
    plan = []
    for r in ok:
        ks = list(range(r["regions"]))
        rng.shuffle(ks)
        for k in ks[:PER_CHART]:
            plan.append(dict(chart=r["chart"], region=k, sign=+1))
            if k in r["minus_ok"]:
                plan.append(dict(chart=r["chart"], region=k, sign=-1))
    splits = {r["chart"]: split_of(r["chart"], named) for r in ok}
    doc = dict(version=2, frozen=time.strftime("%Y-%m-%d %H:%M:%S"), seed=SEED, per_chart=PER_CHART,
               rule="exact now (implied == certified), full combo, complete scan (policy %s), a census clock; excluded: ORACLE_CONFLICT, quarantine, owner-revisit, identity overlays" % SCAN_POLICY,
               excluded={k: v for k, v in sorted(ex.items())},
               skipped=dict(Counter(r["out"].split(" (")[0].split(":")[0][:60] for r in res if r["out"] != "ok")),
               charts=[dict(r, split=splits[r["chart"]]) for r in ok], plan=plan,
               split_counts=dict(Counter(splits.values())),
               injections=dict(Counter(splits[p["chart"]] for p in plan)))
    os.makedirs(HARNESS_DIR, exist_ok=True)
    A.write_json(POPULATION, doc, encoding="utf-8", ensure_ascii=False, indent=1)
    print("frozen %d charts (%s), %d injections (%s); population sha %s" % (
        len(ok), doc["split_counts"], len(plan), doc["injections"], sha(_lf(POPULATION))[:16]))


def inject(inp, k, sign):
    """The file with one tick added to (sign +1: at the region's middle) or taken from (-1: the tick
    nearest its middle) region k; the counter untouched - so the true edit is known."""
    ev = inp["ev"]
    regions = [tuple(r) for r in ev["regions"]]
    r0, r1, tk = regions[k]
    times = list(ev["times"])
    if sign > 0:
        times.append((r0 + r1) / 2)
    else:
        inside = [t for t, kd in zip(ev["times"], ev["kinds"]) if kd == "tick" and r0 - 1e-6 <= t <= r1 + 1e-6]
        if not inside:
            return None
        times.remove(min(inside, key=lambda t: abs(t - (r0 + r1) / 2)))
    regions[k] = (r0, r1, tk + sign)
    return events_view(ev, regions=regions, times=sorted(times))


def classify(v, k, sign):
    if v["verdict"] == "PARK":
        return "park-halves" if v.get("reason", "").startswith("halves") else "park"
    if v["verdict"] != "CLOSES":
        return v["verdict"].lower()
    edits = [c for c in v["clusters"] if c["diff"]]
    ok = len(edits) == 1 and k in edits[0]["regions"] and edits[0]["diff"] == -sign
    return "ship-correct" if ok else "ship-WRONG"


def _harness_job(job):
    c, rows, pricer = job
    why = heldout_refusal(c.get("split"))
    if why:
        raise RuntimeError(why)       # a script that calls the job directly is refused too
    inp = load_inputs(c["c"], os.path.join(ROOT, "simfiles", *c["c"]["ssc_rel"].split("/")), clock=c["clock"])
    if inp.get("park"):
        return [dict(chart=c["c"]["chart"], region=p["region"], sign=p["sign"], out="input: " + inp["park"]) for p in rows]
    if (inp["block_sha"], inp["scan"]["sha256"]) != (c["block_sha"], c["scan"]["sha256"]):
        return [dict(chart=c["c"]["chart"], region=p["region"], sign=p["sign"], out="STALE: the file or scan changed since the freeze") for p in rows]
    out = []
    for p in rows:
        view = inject(inp, p["region"], p["sign"])
        if view is None:
            out.append(dict(chart=c["c"]["chart"], region=p["region"], sign=p["sign"], out="no tick to take"))
            continue
        res = {}
        for mode in ("strict", "loose"):
            v = judge(inp, view, halves=mode) if pricer == "v1" else proto_judge(inp, view, strict=mode == "strict")
            res[mode] = classify(v, p["region"], p["sign"])
            if res[mode] == "ship-WRONG":
                res[mode + "_edits"] = [(c_["regions"], c_["diff"]) for c_ in v["clusters"] if c_["diff"]]
        out.append(dict(chart=c["c"]["chart"], region=p["region"], sign=p["sign"], **res))
    return out


def harness_run(split, pricer, workers):
    pop = A.load_json(POPULATION)
    if pop is None:
        sys.exit("no frozen population: run `harness freeze` first")
    why = heldout_refusal(split)
    if why:
        sys.exit(why)
    allc = E.charts()
    charts = {r["chart"]: r for r in pop["charts"] if split == "all" or r["split"] == split}
    by = {}
    for p in pop["plan"]:
        if p["chart"] in charts:
            by.setdefault(p["chart"], []).append(p)
    jobs = [(dict(charts[n], c=allc[n]), rows, pricer) for n, rows in sorted(by.items())]
    t0 = time.time()
    res = [x for part in TA.pool_map(_harness_job, jobs, workers) for x in part]
    summary = {}
    for mode in ("strict", "loose"):
        cnt = Counter(r.get(mode, r.get("out")) for r in res)
        ships = cnt["ship-correct"] + cnt["ship-WRONG"]
        summary[mode] = dict(counts=dict(cnt), ships=ships, wrong=cnt["ship-WRONG"],
                             wrong_rate=round(cnt["ship-WRONG"] / ships, 4) if ships else None)
    doc = dict(population_sha=sha(_lf(POPULATION)), split=split, pricer=pricer,
               pricer_version=pricer_version() if pricer == "v1" else "research prototype (trace_cover.price + b8_inject gate)",
               summary=summary, wrong=[r for r in res if "ship-WRONG" in (r.get("strict"), r.get("loose"))],
               seconds=round(time.time() - t0, 1))
    path = os.path.join(HARNESS_DIR, "run-%s-%s.json" % (pricer, split))
    A.write_json(path, doc, encoding="utf-8", ensure_ascii=False, indent=1)
    if split in HELDOUT:
        append_look(dict(date=time.strftime("%Y-%m-%dT%H:%M:%S"), kind="look", population=os.path.basename(POPULATION),
                         population_sha=doc["population_sha"], split=split, pricer=pricer, pricer_version=doc["pricer_version"],
                         run=os.path.relpath(path, ROOT).replace(os.sep, "/"), run_sha=sha(_lf(path)),
                         result={m: "%d ships, %d wrong" % (summary[m]["ships"], summary[m]["wrong"]) for m in summary}))
    for mode in ("strict", "loose"):
        s = summary[mode]
        print("%-6s %s: ships %d, wrong %d (%s)  %s" % (mode, pricer, s["ships"], s["wrong"],
                                                      "%.1f%%" % (100 * s["wrong_rate"]) if s["wrong_rate"] is not None else "-", s["counts"]))
    print("-> %s (%.0fs)" % (os.path.relpath(path, ROOT), time.time() - t0))


# ---------------------------------------------------------------- authoring

TMP = os.path.join(SCRATCH, "tmp")


def _scratch(key, text):
    os.makedirs(TMP, exist_ok=True)
    p = os.path.join(TMP, "tmp-%s.%d.ssc" % (key, os.getpid()))
    A.write_text(p, text, encoding="utf-8", newline="")
    return p


def convert(text, key, tag):
    p = _scratch(key, text)
    try:
        blk = E.load_block(p, tag)
    finally:
        try:
            os.remove(p)
        except OSError:
            pass
    return None if not blk or blk.get("error") else blk


def single_rate(text, key, tag, b0, b1, target):
    """The single integer #TICKCOUNTS rate over [b0, b1) - the rate after b1 left as it was - under
    which the converter's own post-loop count gives the span `target` events, nearest the rate it has;
    or None. Never two rates (tick_repair.rate_cluster's fallback can hit any target)."""
    import lattice_reauthor as L
    p = _scratch(key, text)
    try:
        cnt = L.Counts(p, tag)
    finally:
        try:
            os.remove(p)
        except OSError:
            pass
    b0, b1 = L.exact(b0), L.exact(b1)
    idx = [k for k, (a, b) in enumerate(cnt.bounds) if a >= b0 - 1e-6 and b <= b1 + 1e-6]
    if not idx:
        return None
    ref = L.rate_at(cnt.base, b0)
    top = min(4 * PARAMS["rate_max"], int(2 * target / max(b1 - b0, 1e-6)) + 12)
    hits = [r for r in range(top + 1) if sum(cnt.counts(L.with_region(dict(cnt.base), b0, b1, [(b0, r)]))[k] for k in idx) == target]
    if not hits:
        return None
    r = min(hits, key=lambda x: (abs(x - ref), x))
    return T.write_schedule(text, tag, L.with_region(dict(cnt.base), b0, b1, [(b0, r)])), r, ref


def rails_seen(c, blk):
    """{(col, head beat): where the rail on screen ends, chart time} from the extraction's cached pass
    (tick_repair's obs_tail), with every frame read refused - or (None, why)."""
    import note_extract
    note_extract.CACHE = True
    try:
        with TA.frames_off():
            notes, meta = note_extract.extract(c["chart"], quiet=True)
    except TA.DecodeRefused:
        return None, "the extraction's cached pass cannot serve the rails without decoding"
    except Exception as ex:
        return None, "note extraction failed: %s: %s" % (type(ex).__name__, str(ex)[:120])
    ncols = blk["ncols"]
    fnotes, _ = E.file_events(blk["rows"], ncols)
    a, b, n_fit, _ = E.align(notes, fnotes, ncols)
    clock = T.Clock(a, b)
    pairs, _, _, _ = E.match(notes, fnotes, ncols, a, b)
    out = {}
    for i, col, (ft, fb, sym) in pairs:
        n = notes[i]
        if sym == "2" and n.get("hold_end") is not None and n.get("rail_len", 0) >= E.RAIL_LEN and n.get("rail_occ", 0) >= E.RAIL_OCC:
            out[(col, round(fb, 6))] = clock.chart(n["hold_end"])
    return out, None


def author(c, path, view, v):
    """The file with every edited cluster authored to its price (a single rate, else one release
    row), checked through the converter; (text, edits, after, None) or (None, edits, None, why)."""
    tag = E.block_tag(c["key"])
    key = c["key"]
    text = open(path, encoding="utf-8", newline="").read()
    blk = E.load_block(path, tag)
    regs = T.regions_of(blk)
    if len(regs) != len(view["regions"]) or any(abs(r["t0"] - x[0]) > 2e-3 or abs(r["t1"] - x[1]) > 2e-3 or r["ticks"] != x[2]
                                                for r, x in zip(regs, view["regions"])):
        return None, [], None, "the converter's region table and the trace's disagree"
    T.OUT = TMP                         # try_tail's scratch files go under this loop's scratch, not work/tick-loop
    pad = (blk["ncols"] - blk["width"]) // 2
    edits, rails = [], None
    for cl in v["clusters"]:
        if not cl["diff"]:
            continue
        first, last = regs[cl["regions"][0]], regs[cl["regions"][-1]]
        if first["b0"] is None or last["b1"] is None:
            return None, edits, None, "the cluster at %.2fs has no beat at a boundary" % cl["t0"]
        got = single_rate(text, key, tag, first["b0"], last["b1"], cl["price"])
        if got:
            text, r, ref = got
            edits.append(dict(kind="rate", t0=cl["t0"], t1=cl["t1"], b0=first["b0"], b1=last["b1"], old=T.fmt_rate(ref), new=T.fmt_rate(r),
                              ticks=cl["ticks"], price=cl["price"], regions=cl["regions"]))
            continue
        if rails is None:
            rails, why = rails_seen(c, blk)
            if rails is None:
                return None, edits, None, "cluster at %.2fs: no single rate reaches %d, and %s" % (cl["t0"], cl["price"], why)
        tc = dict(regions=cl["regions"], t0=cl["t0"], t1=cl["t1"], ticks=cl["ticks"], ends=last["ends"], chained=last["chained"])
        got, why = T.try_tail(text, key, tag, tc, cl["price"], pad, blk["width"], rails)
        if not got:
            return None, edits, None, "cluster at %.2fs priced %d against %d: no single rate reaches it and %s" % (cl["t0"], cl["price"], cl["ticks"], why)
        text, done = got
        for d in done:
            edits.append(dict(d, kind="tail", t0=cl["t0"], t1=cl["t1"], ticks=cl["ticks"], price=cl["price"], regions=cl["regions"]))
    after = convert(text, key, tag)
    if not after:
        return None, edits, None, "the authored candidate did not convert"
    tails = {e["t0"] for e in edits if e["kind"] == "tail"}
    for cl in v["clusters"]:
        want = cl["price"] if cl["diff"] else cl["ticks"]
        if cl["t0"] in tails:
            # a moved release moves the region's end: the one region that starts where it did (the
            # tick loop's own check sums every region within 10 s after it, its neighbours included)
            got = next((tk for a, b, tk in after["regions"] if abs(a - cl["t0"]) < 1e-3), None)
        else:
            got = T.span_ticks(after, cl["t0"], cl["t1"])
        if got != want:
            return None, edits, None, "authored, but the cluster at %.2fs derives %s where it should derive %d" % (cl["t0"], got, want)
    if after["implied"] != c["expected"]:
        return None, edits, None, "authored to every price, yet the converter derives %d against %d" % (after["implied"], c["expected"])
    return text, edits, dict(taps=after["taps"], ticks=after["ticks"], implied=after["implied"]), None


# ---------------------------------------------------------------- the ship audit

def ship_ok(rec, expected):
    """corpus_grade.ship_verdict's rule on a trace_audit record (it is the gate's; restated here, not
    imported): FLAT, every edit FLAT and covered, the whole trace not OFF."""
    if (rec.get("file") or {}).get("implied") != expected:
        return False, "the audit counts %s events, the certified count is %s" % ((rec.get("file") or {}).get("implied"), expected)
    edits = rec.get("edits") or []
    whole = (rec.get("whole") or {}).get("verdict")
    if rec.get("verdict") == "FLAT" and whole != "OFF" and edits and all(e.get("verdict") == "FLAT" and e.get("covered") for e in edits):
        return True, "FLAT, %d edit(s), every one covered" % len(edits)
    bad = [e for e in edits if not (e.get("verdict") == "FLAT" and e.get("covered"))]
    return False, "%s - %s (%d of %d edit(s) not FLAT and covered)" % (rec.get("verdict"), str(rec.get("reason"))[:200], len(bad), len(edits))


def audits(c, cand_path, v):
    """The gate's audit (import base, default brackets) and the strict one (the bracket widened to
    cover this pricer's own brackets), decoding off. -> dict."""
    TA.DECODE = False
    width = PARAMS["bracket_floor"]
    for cl in v["clusters"]:
        if cl["diff"]:
            width = max(width, cl["t0"] - cl["before"]["cut"], cl["after"]["cut"] - cl["t1"])
    width = round(width + 0.01, 3)
    out = {}
    for name, P in (("gate", TA.PARAMS), ("strict", dict(TA.PARAMS, bracket=width))):
        try:
            rec = TA.audit_chart(c, new_path=cand_path, P=P)
        except Exception as ex:
            out[name] = dict(ok=False, why="UNAUDITED - the audit raised %s: %s" % (type(ex).__name__, str(ex)[:120]))
            continue
        ok, why = ship_ok(rec, c["expected"])
        out[name] = dict(ok=ok, why=why, verdict=rec.get("verdict"), bracket=P["bracket"], brackets=rec.get("brackets"),
                         edits=[{k: e.get(k) for k in ("lo", "hi", "basis", "verdict", "covered", "reason")} for e in rec.get("edits") or []],
                         whole=(rec.get("whole") or {}).get("verdict"), clock=(rec.get("clock") or {}).get("source"))
    return out


# ---------------------------------------------------------------- the near-miss survey

SURVEY_DIR = os.path.join(SCRATCH, "survey")


def near_misses():
    """The 75: tick-loop-2026-09-23's records that carry a clock and reads (its first run's worklist,
    the above-bar extraction parks within 10 of the count)."""
    return [r for r in json.load(open(NEAR_SOURCE, encoding="utf-8"))["charts"] if "alignment" in r and "reads" in r]


def census_stamp():
    return dict(near=sha(_lf(NEAR_SOURCE))[:16], extract=sha(_lf(EXTRACT_CENSUS))[:16],
                oracle=sha(_lf(os.path.join(ROOT, "sources", "oracle-manifest.json")))[:16])


def base_files(c):
    """[(label, path, why)]: the file, and the extraction candidate when the census applied edits to
    one (refused when it no longer matches the file outside its block)."""
    file_path = os.path.join(ROOT, "simfiles", *c["ssc_rel"].split("/"))
    out = [("file", file_path, None)]
    x = {r["chart"]: r for r in json.load(open(EXTRACT_CENSUS, encoding="utf-8"))["charts"]}.get(c["chart"]) or {}
    if x.get("applied") and x.get("candidate"):
        cand = os.path.join(ROOT, *x["candidate"].replace("\\", "/").split("/"))
        if not os.path.exists(cand):
            out.append(("candidate", None, "the extraction candidate %s is gone" % x["candidate"]))
        elif not E.same_outside(open(file_path, encoding="utf-8", newline="").read(), open(cand, encoding="utf-8", newline="").read(), E.block_tag(c["key"])):
            out.append(("candidate", None, "the extraction candidate no longer matches the file outside its block"))
        else:
            out.append(("candidate", cand, None))
    return out


def base_stamp(c):
    """{label: LF sha256[:16] of the base file, or None where base_files refused it}: what every
    non-SKIP record is stamped with, wherever it parks."""
    return {k: (sha(_lf(p))[:16] if p else None) for k, p, _ in base_files(c)}


def stamps_current(c, rec, version, cs):
    """None when every stamp the record carries still holds against today's inputs, else what moved:
    the pricer, the census, the exclusions (a SKIP), the scan (appeared, gone, changed, sealed since),
    the atlas (CR.atlas_digest()) and every base file. The resume and the ledger both ask this."""
    s = rec.get("stamp") or {}
    if s.get("pricer") != version:
        return "pricer"
    if s.get("census") != cs:
        return "census"
    if rec.get("verdict") == "SKIP":
        return None if c["chart"] in excluded() else "no longer excluded"
    if rec.get("verdict") == "ERROR":
        return None         # read nothing it could stamp; a resume never reuses one (survey_one), the ledger shows it
    if s.get("bases") != base_stamp(c):
        return "base file"
    play = TA.play_of(c["vid"], c["side"])
    st = scan_state(c["vid"], play["band"])[1] if play else None
    if "scan" not in s:
        return "a usable scan exists now" if isinstance(st, dict) else None
    if not isinstance(st, dict):
        return "the scan is gone or unusable (%s)" % st
    if st["sha256"][:16] != s["scan"]:
        return "scan"
    if st["sealed"] != s.get("scan_sealed"):
        return "scan seal"
    if s.get("atlas") != CR.atlas_digest():
        return "atlas"
    return None


def _candidate(rec, reason):
    """A SHIP-CANDIDATE only on a sealed scan (the bucket's guard 1, SHIP_NEEDS_SEALED_SCAN); on a legacy
    scan the same chart parks, its candidate, audits and evidence all kept for when the owner rules."""
    if SHIP_NEEDS_SEALED_SCAN and rec["stamp"].get("scan_sealed") is not True:
        return dict(rec, verdict="PARK", held="legacy scan", would_be="SHIP-CANDIDATE",
                    reason="legacy scan (awaiting the scan-policy ruling): " + reason)
    return dict(rec, verdict="SHIP-CANDIDATE", reason=reason)


def survey_chart(name, version):
    c = TA.resolve(name)
    rec = dict(chart=c["chart"], key=c["key"], ssc_rel=c["ssc_rel"], vid=c["vid"], side=c["side"], expected=c["expected"],
               stamp=dict(pricer=version, census=census_stamp()), verdict="PARK")
    ex = excluded()
    if c["chart"] in ex:
        return dict(rec, verdict="SKIP", reason=ex[c["chart"]])
    rec["stamp"]["bases"] = base_stamp(c)
    play = TA.play_of(c["vid"], c["side"])
    rows, st = scan_state(c["vid"], play["band"]) if play else (None, "no maxcombo on the result screen")
    if rows is None:
        return dict(rec, reason=st)
    rec["stamp"].update(scan=st["sha256"][:16], atlas=st["atlas"], scan_sealed=st["sealed"])
    rec["scan"] = st
    sides = {}
    for label, path, why in base_files(c):
        if path is None:
            sides[label] = dict(verdict="PARK", reason=why)
            continue
        inp = load_inputs(c, path, scan=(rows, st))
        if inp.get("park"):
            sides[label] = dict(verdict=inp.get("verdict", "PARK"), reason=inp["park"])
            continue
        view = events_view(inp["ev"])
        v = judge(inp, view)
        s = dict(path=os.path.relpath(path, ROOT).replace(os.sep, "/"), file_sha=inp["file_sha"][:16], block_sha=inp["block_sha"],
                 clock=inp["clock"], implied=inp["ev"]["implied"], **{k: v[k] for k in v if k != "clusters"})
        s["clusters"] = v["clusters"]
        if v["verdict"] == "CLOSES":
            text, edits, after, why = author(c, path, view, v)
            s["edits"] = edits
            if why:
                s.update(verdict="PARK", reason="authoring: " + why)
            else:
                s["after"] = after
                s["_text"] = text
        sides[label] = s
    rec["sides"] = {k: {x: y for x, y in s.items() if x != "_text"} for k, s in sides.items()}
    closes = {k: s["verdict"] == "CLOSES" for k, s in sides.items()}
    if sides and all(s.get("verdict") == "EXACT" for s in sides.values()):
        return dict(rec, verdict="EXACT", reason="already exact at %d, and the counter prices nothing off it" % c["expected"])
    if not any(closes.values()):
        return dict(rec, reason="; ".join("%s: %s" % (k, s.get("reason")) for k, s in sides.items()))
    if len(sides) == 2 and closes["file"] != closes["candidate"]:
        k = "file" if closes["file"] else "candidate"
        o = "candidate" if k == "file" else "file"
        return dict(rec, reason="the %s closes and the %s does not (%s)" % (k, o, sides[o].get("reason")))
    ship = "candidate" if "candidate" in sides else "file"
    if len(sides) == 2:
        # every stretch where the two files judge differently must be priced on both, at one price
        ev_f = TA.load_events(os.path.join(ROOT, *sides["file"]["path"].split("/")), E.block_tag(c["key"]))
        ev_c = TA.load_events(os.path.join(ROOT, *sides["candidate"]["path"].split("/")), E.block_tag(c["key"]))
        rec["carried"] = []
        for e in TA.diff_edits(ev_c, ev_f, TA.PARAMS):
            where = {}
            for k in ("file", "candidate"):
                hit = [cl for cl in sides[k]["clusters"] if cl["t0"] - 1e-3 <= e["hi"] and e["lo"] <= cl["t1"] + 1e-3]
                where[k] = hit[0] if len(hit) == 1 else None
            row = dict(lo=round(e["lo"], 3), hi=round(e["hi"], 3), net=e["plus"] - e["minus"],
                       file_price=(where["file"] or {}).get("price"), candidate_price=(where["candidate"] or {}).get("price"))
            rec["carried"].append(row)
            if row["file_price"] is None or row["candidate_price"] is None or row["file_price"] != row["candidate_price"]:
                return dict(rec, reason="a carried note edit at %.2f-%.2fs (net %+d) is not checked by its own counter step: priced %s on the file, %s on the candidate" % (
                    e["lo"], e["hi"], row["net"], row["file_price"], row["candidate_price"]))
    s = sides[ship]
    rec["ship_base"] = ship
    os.makedirs(os.path.join(SCRATCH, "cands"), exist_ok=True)
    cand_path = os.path.join(SCRATCH, "cands", c["key"] + ".ssc")
    A.write_text(cand_path, s["_text"], encoding="utf-8", newline="")
    rec["candidate"] = os.path.relpath(cand_path, ROOT).replace(os.sep, "/")
    rec["candidate_sha"] = sha(s["_text"].replace("\r\n", "\n").encode("utf-8"))[:16]
    au = audits(c, cand_path, s)
    rec["audit"] = au
    if not au["gate"]["ok"]:
        return dict(rec, reason="the gate's trace audit: " + au["gate"]["why"])
    if not au["strict"]["ok"]:
        return dict(rec, reason="the audit with this pricer's brackets (%.2f s): %s" % (au["strict"].get("bracket", 0), au["strict"]["why"]))
    if s["unpriced"]:
        rec["blind_needed"] = [dict(t0=cl["t0"], t1=cl["t1"], before=cl["before"], after=cl["after"]) for cl in s["clusters"] if cl["diff"]]
        return _candidate(rec, "every gate passes; %d cluster(s) stay unpriced, so the edited clusters' plateaus await a blind spot-check" % s["unpriced"])
    return _candidate(rec, "every gate passes (%s)" % au["gate"]["why"])


def survey_one(name):
    """One chart as a supervised job: a record under the survey dir, reused only when every stamp is
    today's (a stale record is recomputed, never served). Nothing outside this loop's scratch and the
    trace audit's own scratch may be written from here on (atomicio.forbid_writes): a cache the
    extraction or the audit would have to rebuild is a park, never a write into the shared caches."""
    A.forbid_writes(allow=[SCRATCH, TA.SCRATCH])
    version = pricer_version()
    c = TA.resolve(name)
    path = os.path.join(SURVEY_DIR, c["key"] + ".json")
    old = A.load_json(path, quiet=True) if os.path.exists(path) else None
    if old and old.get("verdict") != "ERROR" and "--redo" not in sys.argv and stamps_current(c, old, version, census_stamp()) is None:
        print("VERDICT: %s" % old["verdict"])
        print("%s: %s (every stamp current, record reused)" % (old["chart"], old.get("reason")))
        return
    t0 = time.time()
    try:
        rec = survey_chart(name, version)
    except Exception as ex:
        import traceback
        rec = dict(chart=name, key=c["key"], verdict="ERROR", reason="%s: %s" % (type(ex).__name__, str(ex)[:200]),
                   trace=traceback.format_exc()[-1500:], stamp=dict(pricer=version, census=census_stamp()))
    rec["seconds"] = round(time.time() - t0, 1)
    os.makedirs(SURVEY_DIR, exist_ok=True)
    A.write_json(path, rec, encoding="utf-8", ensure_ascii=False, indent=1, default=str)
    print("VERDICT: %s" % rec["verdict"])
    print("%s: %s" % (rec["chart"], rec.get("reason")))


def write_jobs(out):
    """The near-miss survey as supervise jobs: one chart each, 15 minutes, no decode slot (no frame is
    read; a cache miss parks)."""
    lines = []
    for r in near_misses():
        lines.append(json.dumps(dict(id="near-" + hashlib.sha1(r["chart"].encode()).hexdigest()[:10], timeout=900, slot=False,
                                     cwd=os.path.dirname(TOOLS).replace(os.sep, "/"),
                                     cmd=["{py}", "tools/trace_pricer.py", "survey", "--only", r["chart"]],
                                     meta=dict(chart=r["chart"]))))
    A.write_text(out, "\n".join(lines) + "\n", encoding="utf-8")
    print("%d jobs -> %s" % (len(lines), out))


def ledger(date):
    """The survey's records -> sources/tick-trace-<date>.json (named apart from tick-loop-*.json on
    purpose: trace_audit's clock index reads every tick-loop-*.json, and this ledger must not feed
    the gate a clock). Refuses a record any of whose stamps is not today's (stamps_current: the pricer,
    the census, the scan and its seal, the atlas, every base file). The header says the survey READ
    legacy scans with the bucket's guard 1 relaxed, pending the owner's scan-policy ruling."""
    version = pricer_version()
    cs = census_stamp()
    recs, stale = [], []
    for r in near_misses():
        c = TA.resolve(r["chart"])
        p = os.path.join(SURVEY_DIR, c["key"] + ".json")
        x = A.load_json(p, quiet=True) if os.path.exists(p) else None
        if not x:
            stale.append((r["chart"], "no record"))
            continue
        why = stamps_current(c, x, version, cs)
        if why:
            stale.append((r["chart"], "stale stamp: " + why))
            continue
        recs.append(x)
    if stale:
        sys.exit("refused: %d record(s) missing or stale, e.g. %s" % (len(stale), stale[:5]))
    slim = []
    for x in recs:
        y = {k: v for k, v in x.items() if k not in ("sides",)}
        y["sides"] = {k: {kk: vv for kk, vv in s.items() if kk not in ("clusters", "halves")} for k, s in (x.get("sides") or {}).items()}
        y["sides_clusters"] = {k: [cl for cl in s.get("clusters", []) if cl.get("diff") or cl.get("why")] for k, s in (x.get("sides") or {}).items()}
        slim.append(y)
    scans = Counter("none" if not (x.get("stamp") or {}).get("scan") else ("sealed" if x["stamp"].get("scan_sealed") else "legacy")
                    for x in slim)
    note = None
    if SCAN_POLICY != "sealed":
        note = ("GUARD 1 RELAXED, pending the owner's scan-policy ruling. Bucket #10's guard 1 reads only sealed #3 scans "
                "(a missing one is a PARK); this survey read under SCAN_POLICY %r, which also admits a legacy scan with no "
                "completion sidecar that parses and reaches within 3 s of its video's end (fsck's rule), its sha256 pinned in "
                "the record. %d record(s) rest on a legacy scan, %d on a sealed one, %d read none - so every PARK and EXACT "
                "below on a legacy scan is a reading of an unsealed scan. No SHIP-CANDIDATE is ever made on one "
                "(SHIP_NEEDS_SEALED_SCAN): a chart that would be one parks as 'legacy scan (awaiting the scan-policy ruling)' "
                "with its evidence kept (%d here)." % (SCAN_POLICY, scans["legacy"], scans["sealed"], scans["none"],
                                                      sum(1 for x in slim if x.get("held") == "legacy scan")))
    doc = dict(generated=date, tool="tools/trace_pricer.py survey (bucket #10, the whole-trace pricer)", pricer_version=version, census=cs,
               params=PARAMS, scan_policy=SCAN_POLICY, guard1_relaxed=SCAN_POLICY != "sealed", scan_policy_note=note,
               ship_needs_sealed_scan=SHIP_NEEDS_SEALED_SCAN,
               counts=dict(charts=len(slim), verdicts=dict(Counter(x["verdict"] for x in slim)), scans=dict(scans),
                           held_by_scan_policy=sum(1 for x in slim if x.get("held") == "legacy scan")),
               charts=sorted(slim, key=lambda x: x["chart"]))
    out = os.path.join(ROOT, "sources", "tick-trace-%s.json" % date)
    A.write_json(out, doc, encoding="utf-8", ensure_ascii=False, indent=1, default=str)
    print("%d records -> %s: %s" % (len(slim), os.path.relpath(out, ROOT), doc["counts"]["verdicts"]))


# ---------------------------------------------------------------- the tick-side golden set

# The failures the tick loop and the research prototype showed, pinned: each item names its inputs
# (the block, the song header, the scan, the clock) by hash and its expected output, and `golden check`
# fails when an output moves and refuses (STALE) when an input does. `must` is what the item exists to
# hold, checked at record time too: no-edit (an exact chart the pricer must not price off the file),
# park (a chart that must not close), not-wrong (an injection the pricer must not ship wrongly).
GOLDEN_ITEMS = [
    dict(name="Cleaner S13", chart="Cleaner S13", must="no-edit",
         why="a units 9 read as 5 priced the holds either side -4 and +4 four times over (tick_repair's opposite-signed refusal)"),
    dict(name="Iolite Sky D21", chart="Iolite Sky D21", must="no-edit",
         why="9xx read as 5xx for ten seconds priced its first two holds -5 and +4"),
    dict(name="Bluish Rose D14", chart="Bluish Rose D14", must="no-edit",
         why="25 regions over 67 s re-rated to lose one tick: an exact total with a fabricated interior (the window rule)"),
    dict(name="Cutie Song S11", chart="Cutie Song S11", must="no-edit",
         why="its last hold was priced from a plateau 57 s before it (the 0.6 s rule)"),
    dict(name="Conflict S6", chart="Conflict S6", must="park",
         why="a first tick-loop pass shipped it by pricing the last hold from a plateau 11 s earlier and from the closure anchor"),
    dict(name="Jogging S18", chart="Jogging S18", must="park",
         why="the half-rate span question (a notation fact, not a closure): must park in the ship lane"),
]
# the research prototype's 13 wrong ships under strict halves (work/research-2026-09-26/b8circ/b8_inject_wrong.json,
# reproduced 2026-09-28 into work/tickrepair-1-scratch/research/b8_inject_wrong.repro.json): chart, region, sign
RESEARCH_WRONG = [("Altale S12", 20, 1), ("Altale S12", 19, 1), ("Altale S12", 23, 1), ("ESCAPE S15", 36, 1),
                  ("Forgotten Vampire S13", 25, 1), ("Forgotten Vampire S13", 18, 1), ("Forgotten Vampire S13", 38, 1),
                  ("Forgotten Vampire S13", 15, 1), ("Overblow D19", 47, 1), ("Overblow D19", 40, 1), ("Overblow D19", 42, 1),
                  ("Stardream (feat. Romelon) D11", 14, -1), ("Timing S15", 54, 1)]


def golden_items():
    items = list(GOLDEN_ITEMS)
    for chart, k, s in RESEARCH_WRONG:
        items.append(dict(name="%s inject region %d %+d" % (chart, k, s), chart=chart, region=k, sign=s, must="not-wrong",
                          why="the research prototype shipped this injection wrongly (strict halves), pricing another cluster by the closure anchor"))
    return items


def golden_eval(item):
    """(pins, output) for one golden item under the current pricer."""
    c = TA.resolve(item["chart"])
    path = os.path.join(ROOT, "simfiles", *c["ssc_rel"].split("/"))
    inp = load_inputs(c, path)
    if inp.get("park"):
        return None, dict(verdict="PARK", reason="inputs: " + inp["park"])
    pins = dict(block_sha=inp["block_sha"], header_sha=inp["header_sha"], scan_sha256=inp["scan"]["sha256"],
                clock=[inp["clock"]["offset"], inp["clock"]["clock"]], atlas=inp["scan"]["atlas"])
    if "region" in item:
        view = inject(inp, item["region"], item["sign"])
        if view is None:
            return pins, dict(verdict="PARK", reason="no tick to take")
    else:
        view = events_view(inp["ev"])
    v = judge(inp, view)
    out = dict(verdict=v["verdict"], edits=[[c_["regions"], c_["diff"]] for c_ in v["clusters"] if c_["diff"]],
               priced=v["priced"], unpriced=v["unpriced"], deficit=v["deficit"])
    if "region" in item:
        out["class"] = classify(v, item["region"], item["sign"])
    return pins, out


def golden_holds(item, out):
    if item["must"] == "no-edit":
        return out["verdict"] == "EXACT" and not out.get("edits")
    if item["must"] == "park":
        return out["verdict"] == "PARK"
    if item["must"] == "not-wrong":
        return out.get("class") != "ship-WRONG"
    return False


def golden(op):
    version = pricer_version()
    if op == "record":
        rows, bad = [], []
        for it in golden_items():
            pins, out = golden_eval(it)
            ok = golden_holds(it, out)
            rows.append(dict(it, pins=pins, expected=out, holds=ok))
            print("%-5s %-58s %s %s" % ("ok" if ok else "FAIL", it["name"][:58], out["verdict"], out.get("class") or out.get("edits") or ""))
            if not ok or pins is None:
                bad.append(it["name"])
        if bad:
            sys.exit("refused: %d item(s) do not hold their `must` or have no inputs: %s" % (len(bad), bad))
        doc = dict(recorded=time.strftime("%Y-%m-%d"), pricer_version=version, params=PARAMS, scan_policy=SCAN_POLICY,
                   rule="each item's pins (block, song header, scan, clock, atlas) and expected output; `golden check` fails when an output moves, refuses when a pin does",
                   items=rows)
        A.write_json(GOLDEN, doc, encoding="utf-8", ensure_ascii=False, indent=1)
        print("%d items -> %s (sha %s)" % (len(rows), os.path.relpath(GOLDEN, ROOT), sha(_lf(GOLDEN))[:16]))
        return
    doc = A.load_json(GOLDEN)
    if doc is None:
        sys.exit("no golden set at %s" % GOLDEN)
    fails, stale = [], []
    for it in doc["items"]:
        pins, out = golden_eval(it)
        if pins != it["pins"]:
            stale.append(it["name"])
            print("STALE %-58s pins moved" % it["name"][:58])
            continue
        same = {k: out.get(k) for k in it["expected"]} == it["expected"]
        if not same or not golden_holds(it, out):
            fails.append(it["name"])
        print("%-5s %-58s %s" % ("ok" if same and golden_holds(it, out) else "FAIL", it["name"][:58], out["verdict"]))
    print("golden %s: %d items, %d fail, %d stale (pricer %s, recorded under %s)" % (
        sha(_lf(GOLDEN))[:16], len(doc["items"]), len(fails), len(stale), version[:12], doc["pricer_version"][:12]))
    if stale:
        sys.exit(2)
    if fails:
        sys.exit(1)


# ---------------------------------------------------------------- one chart, for a look

def show(v, top=200):
    print("verdict %s: %s" % (v["verdict"], v["reason"]))
    print("   deficit %+d, lag %.3f (%d taps), %d/%d clusters priced (%d/%d regions), diff sum %+d" % (
        v["deficit"], v["lag"], v["lag_taps"], v["priced"], v["priced"] + v["unpriced"], v["priced_regions"], v["regions"], v["diff_sum"]))
    for c in v["clusters"][:top]:
        if c["diff"] or c["why"] and "--all" in sys.argv:
            b, a = c["before"] or {}, c["after"] or {}
            print("   %7.2f-%7.2f regions %-12s ticks %3d  %s  [%s .. %s]" % (
                c["t0"], c["t1"], str(c["regions"])[:12], c["ticks"],
                ("diff %+d price %d" % (c["diff"], c["price"])) if c["diff"] is not None else ("UNPRICED " + (c["why"] or "")[:70]),
                "%.2f@%+d" % (b["cut"], b["level"]) if b else "-", "%.2f@%+d" % (a["cut"], a["level"]) if a else "-"))
    if v.get("halves"):
        print("   halves:", v["halves"])


def cmd_chart():
    name = sys.argv[2]
    c = TA.resolve(name)
    path = arg("--file") or os.path.join(ROOT, "simfiles", *c["ssc_rel"].split("/"))
    inp = load_inputs(c, path)
    if inp.get("park"):
        print("PARK (inputs):", inp["park"]); return
    view = events_view(inp["ev"])
    v = judge(inp, view, halves=arg("--halves", "strict"))
    if "--json" in sys.argv:
        print(json.dumps(v, indent=1, default=str)); return
    print("== %s  (%s)  clock %s  scan %s sealed=%s" % (c["chart"], os.path.relpath(path, ROOT), inp["clock"]["source"], inp["scan"]["path"], inp["scan"]["sealed"]))
    show(v)
    if "--proto" in sys.argv:
        p = proto_judge(inp, view)
        print("prototype:", p["verdict"], p["reason"], "diff sum %+d" % p["diff_sum"], [(c_["regions"], c_["diff"]) for c_ in p["clusters"] if c_["diff"]])


def main():
    op = sys.argv[1] if len(sys.argv) > 1 else ""
    workers = int(arg("--workers", 3))
    if op == "chart":
        cmd_chart()
    elif op == "harness" and sys.argv[2:3] == ["freeze"]:
        harness_freeze(workers)
    elif op == "harness" and sys.argv[2:3] == ["run"]:
        harness_run(arg("--split", "tune"), arg("--pricer", "v1"), workers)
    elif op == "golden":
        golden(sys.argv[2])
    elif op == "survey":
        survey_one(arg("--only"))
    elif op == "jobs":
        write_jobs(arg("--out"))
    elif op == "ledger":
        ledger(arg("--date", time.strftime("%Y-%m-%d")))
    elif op == "version":
        print(pricer_version())
    else:
        sys.exit(__doc__ if __doc__ else "usage: see the header of tools/trace_pricer.py")


if __name__ == "__main__":
    main()
