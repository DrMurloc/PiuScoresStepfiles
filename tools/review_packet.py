# Blind review packets: frame crops a reader COUNTS or TRANSCRIBES from, never a claim to confirm.
#
# The count gate cannot see columns, rows or jump arrows, so an edit it passes still has to be
# looked at. This is the looking, made measurable before anyone is allowed to rely on it (bucket
# #8, phase 1: calibration only, nothing edits a file). A reader is shown crops of the play area or
# of the combo counter and asked one of three things:
#
#   lanes     two lines cross the lanes of one frame; how many arrows have their centre between
#             them, in each of the named lanes (the lines are placed so every arrow judged in a
#             window of time lies between them, and no arrow of the named lanes sits near a line)
#   holds     the same picture; how many of the arrows between the lines in one lane are holds
#   counter   the combo counter in two frames; what number does each show
#
# The reader never sees the chart's name, the candidate's claim or the file's answer: images go
# under opaque names in a packet folder with a question.json, and the key - truth, claim, class,
# what each item is for - lives outside it (work/blind-keys/<name>/<batch>.json) and is hashed into
# the review ledger (tools/review_ledger.py) before a packet is released. Every window is rendered
# twice, differently (a different frame, contrast and line colour, lane numbers above or below),
# into two different packets, so the two readings of a window are not one picture read twice. Seed
# items with known answers are mixed into every packet; a reader who misses one is void for it.
#
# The calibration set (build):
#   the D27     L (PIU Edit) D27, authored from its official video by author_new, against The
#               Resistance's file: every note-level difference is an item, and the candidate is
#               wrong in every one (must-not-ship); a few windows where they agree are controls
#   perturbed   untouched exact charts (PROTECTED at the import and untouched since), in windows
#               where file, extraction and receptor flashes agree; a scripted edit of the file's own
#               notes plays the candidate (must-not-ship), and the file is the answer. From batch b2
#               the charts come from the frozen split's TUNE side only (review_split.py): a window
#               rendered for a reader is a chart looked at, so no calibration looks at a held-out one
#   agree       the same charts' agreement windows with the candidate equal to the file (should-ship);
#               from b2 also real holds, short to long (`holds`, truth >= 1)
#   seeds       agreement windows too, easy ones, known answers. From b2 (SEED_KINDS) each packet
#               carries one of each kind - lanes with nothing to count, lanes with one or two
#               arrows, a lane of taps with no hold, a lane with a real hold, a counter pair - so half
#               the counting seeds answer zero and half answer more (a reader leaning either way
#               misses one), drawn over the footage skins in proportion to the batch's windows (the
#               D27's video carries the Phoenix 2 official ones) and over each skin's eras and bands
# Its classes are flags.py's. Everything is drawn in a salted order the key records; nothing is
# chosen after an answer is seen.
#
#   python -X utf8 -B tools/review_packet.py build  --batch B [--name flags-1] [--salt S] [--dry-run]
#   python -X utf8 -B tools/review_packet.py render --batch B --vid V     (decodes: one slot)
#   python -X utf8 -B tools/review_packet.py jobs   --batch B --out jobs.jsonl
#   python -X utf8 -B tools/review_packet.py pack   --batch B
#   python -X utf8 -B tools/review_packet.py score  --batch B --answers A.json [--out report.json]
#   python -X utf8 -B tools/review_packet.py recall --batch B --flags DIR [--budget 0.10] [--look validate|sealed]
#   python -X utf8 -B tools/review_packet.py errors --split tune|validate|sealed [--dry-run]
#   python -X utf8 -B tools/review_packet.py recall --errors errors-v<N>-<side> --flags DIR [--look validate|sealed]
#
# `errors` freezes one side of the split's error set (the extraction's disagreements with the file on
# every chart of that side, extraction_errors) and registers it before any flags are graded on it, so
# a held-out recall's denominator is fixed before the number exists. It lives under
# work/<name>-scratch/errors/, which the split's scan never reads, and prints totals only.
#
# `recall` labels every error by the frozen split (review_split.py): errors on tune charts give an
# IN-SAMPLE figure, which no held-out number is ever compared against as a baseline; an error on a
# validate or sealed chart is graded only through --look, which logs the look in the review ledger
# against its cap and against a flags rules stamp registered before it. Every subject's flags file is
# checked before the look is logged (present, its subject, made by this checkout's rules stamp), and
# a subject the flags refused keeps its errors in the denominator as missed.
import argparse
import bisect
import collections
import hashlib
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_argv, sys.argv = sys.argv, sys.argv[:1]     # extract_repair reads sys.argv at import; not ours to give
import atomicio            # noqa: E402
import combo_reader        # noqa: E402
import corpus_map          # noqa: E402
import extract_repair as E  # noqa: E402
import flags as F          # noqa: E402
import receptors as R      # noqa: E402
import sprites             # noqa: E402
sys.argv = _argv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D27 = dict(chart="L (PIU Edit) D27", vid="st6xLWHcnGA", band="C", side="1p", cols=10, dur=133.3, atlas="p2",
           skin="phoenix2-official", era="17 - PHOENIX 2", tag="D27_ARCADE",
           truth="simfiles/17 - PHOENIX 2/19245 - L (PIU Edit)/L (PIU Edit).ssc",
           claim="work/authored-new/L_PIU_Edit.ssc")
MARGIN_PX = 45        # no arrow of a named lane has its centre nearer a line than this
QUIET = 0.060         # s: no judged event this near a counter frame
REGION_PAD = 0.050    # s: a counter frame this far outside every hold region
READ_TOL = 0.034      # s: counter reads this near a frame must agree with the file's count there
MATCH = 0.030         # s: a file note and an extracted note this close in one column agree
FLASH_OK = 0.080
SEED_KINDS = ("lanes-zero", "lanes-positive", "holds-zero", "holds-positive", "counter")
SEEDS_PER_PACKET = len(SEED_KINDS)     # b1 had 4, all lanes-positive
SEED_HOLD_MIN = 0.25  # s: a seed's real hold has a bar long enough to see at a glance
SEED_STREAK_MIN = 0.8  # from b3: every arrow a seed counts ran a sprite streak at least this share of the
                       # chart's median (b2's two failed seeds counted arrows tracked for 7 of a median 21
                       # frames and 9-14 of 15; the same seeds in their other view were read correctly)
HOLD_BINS = ((0.0, 0.15), (0.15, 0.5), (0.5, 99.0))   # real-hold controls: short, medium, long
PACKETS_PER_VIEW = 3
PERTURB_KINDS = ("adjacent-lane", "jack", "judgement-lane", "mirror", "triplet-snap", "off-grid", "short-rail",
                 "combo-stretch")


def paths(name, batch):
    w = os.path.join(ROOT, "work")
    return dict(key=os.path.join(w, "blind-keys", name, batch + ".json"),
                packets=os.path.join(w, "blind", name, batch),
                answers=os.path.join(w, "blind-answers", name, batch + ".json"),
                scratch=os.path.join(w, name + "-scratch", "cal", batch))


def h(*parts):
    return hashlib.sha256("\x1f".join(str(p) for p in parts).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- a chart on its video

class Subject:
    """One chart's truth, and a candidate's claim, in VIDEO seconds, beside the footage evidence."""

    def __init__(self, chart, vid, band, side, cols, dur, atlas, skin, era, truth_path, tag, claim_path=None,
                 geometry=True):
        self.chart, self.vid, self.band, self.side, self.cols = chart, vid, band, side, cols
        self.dur, self.atlas, self.skin, self.era, self.tag = dur, atlas, skin, era, tag
        self.spec = dict(vid=vid, band=band, side=side, cols=cols, dur=round(dur, 1), atlas=atlas)
        self.notes, self.meta, self.scan, _ = F.extraction(self.spec)
        self.flashes = {int(c): sorted(float(t) for t in v) for c, v in self.meta["flashes"].items()}
        self.truth = self._file(os.path.join(ROOT, truth_path), tag)
        self.claim = self._file(os.path.join(ROOT, claim_path), tag) if claim_path else None
        sp = np.array([-n["v"] for n in self.notes])
        self._st = np.array([n["t"] for n in self.notes])
        self._sp = sp
        self.ext_by_col = {c: sorted(n["t"] for n in self.notes if n["col"] == c) for c in range(cols)}
        if not geometry:
            return          # an error set needs the notes and the file, not the picture (no video opened)
        import cv2
        cap = cv2.VideoCapture(os.path.join(ROOT, "videos", vid + ".mp4"))
        y0, y1, xs = R.field(cap, vid, band, cols, side)
        self.g = dict(y0=int(y0), y1=int(y1), xs=[int(x) for x in xs], ymid=(y0 + y1) / 2.0,
                      th=int(sprites.size_for(float(np.median(np.diff(xs))))[1]),
                      h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)), w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                      fps=float(cap.get(cv2.CAP_PROP_FPS) or 60.0), pitch=float(np.median(np.diff(xs))))
        cap.release()
        self.v_all = float(np.median(sp)) if len(sp) else 900.0
        rows, _ = F.counter(self.spec)
        self.reads = sorted((float(t), int(v)) for t, v, c in (rows or []) if v is not None and c is not None and c >= F.CONF)
        self._rt = [t for t, _ in self.reads]

    def _file(self, path, tag):
        blk = E.load_block(path, tag)
        if not blk or blk.get("error"):
            raise SystemExit("%s %s: %s" % (path, tag, (blk or {}).get("error", "no block")))
        if blk["ncols"] != self.cols:
            raise SystemExit("%s: %d columns, expected %d" % (path, blk["ncols"], self.cols))
        fn, fh = E.file_events(blk["rows"], blk["ncols"])
        a, b, n_fit, _ = E.align(self.notes, fn, blk["ncols"])
        vt = lambda c: (c - a) / b
        beat_at, time_at = E.clocks(blk["rows"])
        return dict(path=os.path.relpath(path, ROOT).replace(os.sep, "/"), a=a, b=b, fitted=n_fit,
                    heads=sorted((vt(t), c, ch) for c, v in fn.items() for t, _, ch in v),
                    holds=sorted((vt(x["head"]), vt(x["tail"]), x["col"]) for x in fh),
                    taprows=sorted(vt(r["t"]) for r in blk["rows"] if "1" in r["line"][:blk["ncols"]]),
                    regions=sorted((vt(s), vt(e), int(k)) for s, e, k in blk["regions"]),
                    beat_at=lambda t: beat_at(a + b * t), time_at=lambda bt: vt(time_at(bt)),
                    implied=blk["implied"])

    def speed(self, t):
        m = np.abs(self._st - t) <= 1.5
        return float(np.median(self._sp[m])) if m.sum() >= 5 else self.v_all


def cumulative(side, t):
    """The file's judged count at video time t (t outside every hold region): tap rows so far plus
    the ticks of every region already over."""
    return bisect.bisect_right(side["taprows"], t) + sum(k for s, e, k in side["regions"] if e <= t)


def in_region(side, t, pad):
    return any(s - pad <= t <= e + pad for s, e, _ in side["regions"])


def clear(ts, x, m):
    j = bisect.bisect_left(ts, x - m)
    return not (j < len(ts) and ts[j] <= x + m)


def lane_blockers(sides, lanes, skip=()):
    """Every head and tail time in these lanes, from each side (truth, claim), but the skipped ones."""
    out = []
    for s in sides:
        for t, c, _ in s["heads"]:
            if c in lanes and (round(t, 4), c) not in skip:
                out.append(t)
        for t0, t1, c in s["holds"]:
            if c in lanes and (round(t1, 4), c) not in skip:
                out.append(t1)
    return sorted(out)


def orphan_cap(sides, lanes, tau1, tau2):
    """A hold whose bar crosses the first line and ends inside the window: its end cap would sit
    between the lines with no head above it."""
    return any(c in lanes and t0 < tau1 < t1 < tau2 for s in sides for t0, t1, c in s["holds"])


def lane_window(subj, sides, lanes, lo, hi, fixed=None, skip=()):
    """(tau1, tau2, lead) holding [lo, hi] strictly inside; each free line at least MARGIN_PX (as time)
    from every head and tail in the named lanes; `fixed` pins one line ('1' or '2', time)."""
    v = subj.speed((lo + hi) / 2.0)
    g = subj.g
    m = MARGIN_PX / v
    lead = max(0.03, (g["y1"] + 25 - g["ymid"] - g["th"] / 2.0) / v)
    span_max = (g["h"] - 30 - g["ymid"] - g["th"] / 2.0) / v - lead - 2.5 / g["fps"]
    bl = lane_blockers(sides, lanes, skip)
    if fixed and not clear(bl, fixed[1], m):
        return None
    c1 = [fixed[1]] if fixed and fixed[0] == "1" else [lo - m - k * 0.004 for k in range(150)]
    for tau1 in c1:
        if not (fixed and fixed[0] == "1") and not clear(bl, tau1, m):
            continue
        c2 = [fixed[1]] if fixed and fixed[0] == "2" else [hi + m + k * 0.004 for k in range(150)]
        for tau2 in c2:
            if tau2 - tau1 > span_max:
                break
            if not (fixed and fixed[0] == "2") and not clear(bl, tau2, m):
                continue
            if orphan_cap(sides, lanes, tau1, tau2):
                continue
            return round(tau1, 4), round(tau2, 4), round(lead, 4), round(v, 1)
    return None


def lane_counts(side, lanes, tau1, tau2):
    return [sum(1 for t, c, _ in side["heads"] if c == k and tau1 < t < tau2) for k in lanes]


def hold_counts(side, lanes, tau1, tau2):
    return [sum(1 for t0, _, c in side["holds"] if c == k and tau1 < t0 < tau2) for k in lanes]


def counter_frame(subj, sides, t0, direction, limit=1.2):
    """The nearest instant from t0 (stepping `direction`) where nothing is judged within QUIET, no hold
    region is within REGION_PAD, and the counter reads near it all equal the truth's count: (t, value)."""
    ev = sorted([t for s in sides for t in s["taprows"]] + [t for s in sides for t, _, _ in s["heads"]] +
                [t for s in sides for _, t, _ in s["holds"]])
    for k in range(int(limit / 0.004)):
        t = t0 + direction * k * 0.004
        if not clear(ev, t, QUIET) or any(in_region(s, t, REGION_PAD) for s in sides):
            continue
        j0, j1 = bisect.bisect_left(subj._rt, t - READ_TOL), bisect.bisect_right(subj._rt, t + READ_TOL)
        vals = {subj.reads[j][1] for j in range(j0, j1)}
        want = cumulative(subj.truth, t)
        if vals == {want}:
            return round(t, 4), want
    return None


def extraction_agrees(subj, lanes, lo, hi, holds_flash=True):
    """Within [lo, hi], every truth head in the lanes has an extracted note (and, where the lane's
    receptor flashes, a flash), and every extracted note a truth head. `holds_flash=False` asks the
    flash of taps only: the flash test turned down 199 of the 209 hold windows of four dry-run
    charts (2026-09-28) - a hold's head is judged without the tap flash - so for a hold the evidence
    is the extraction's head and the bar it read instead."""
    for c in lanes:
        th = [(t, ch) for t, cc, ch in subj.truth["heads"] if cc == c and lo <= t <= hi]
        ex = [t for t in subj.ext_by_col.get(c, []) if lo <= t <= hi]
        if len(th) != len(ex):
            return False
        for t, _ in th:
            if not any(abs(t - x) <= MATCH for x in ex):
                return False
        fl = subj.flashes.get(c, [])
        need = [t for t, ch in th if holds_flash or ch == "1"]
        if fl and need and sum(1 for t in need if not clear(fl, t, FLASH_OK)) < len(need):
            return False
    return True


# ---------------------------------------------------------------- the calibration set

def perturbed_side(truth, kind, **kw):
    """A copy of a file's notes with one scripted edit - the candidate that is wrong on purpose."""
    s = dict(truth)
    heads = list(truth["heads"])
    holds = list(truth["holds"])
    taprows = list(truth["taprows"])
    t, c = kw["t"], kw["col"]
    if kind in ("move", "shift", "delete", "to-hold"):
        heads = [x for x in heads if not (abs(x[0] - t) < 1e-6 and x[1] == c)]
        if not any(abs(x[0] - t) < 1e-6 for x in heads):
            taprows = [x for x in taprows if abs(x - t) >= 1e-6]
    if kind == "move":
        heads.append((t, kw["to"], "1"))
        taprows.append(t)
    elif kind == "shift":
        heads.append((kw["to_t"], c, "1"))
        taprows.append(kw["to_t"])
    elif kind == "add":
        heads.append((kw["to_t"], c, "1"))
        taprows.append(kw["to_t"])
    elif kind == "to-hold":
        heads.append((t, c, "2"))
        holds.append((t, t + kw["length"], c))
    elif kind == "to-tap":
        # a hold written as a tap: its head stays, its bar goes. Only a holds question reads this
        # side, so the tick regions are left as they were (no counter window is built on it).
        heads = [(x[0], x[1], "1") if abs(x[0] - t) < 1e-6 and x[1] == c else x for x in heads]
        holds = [x for x in holds if not (abs(x[0] - t) < 1e-6 and x[2] == c)]
    s.update(heads=sorted(heads), holds=sorted(holds), taprows=sorted(set(round(x, 6) for x in taprows)),
             regions=list(truth["regions"]) + ([(t, t + kw["length"], kw["ticks"])] if kind == "to-hold" else []))
    return s


def claim_delta(side, ta, tb):
    return cumulative(side, tb) - cumulative(side, ta)


class Builder:
    def __init__(self, name, batch, salt):
        self.name, self.batch, self.salt = name, batch, salt
        self.windows, self.dropped, self.errors = [], [], []

    def order(self, xs, tag, key=lambda x: x):
        return sorted(xs, key=lambda x: h(self.salt, tag, key(x)))

    def add(self, subj, cls, polarity, qtype, source, lanes=None, win=None, frames=None, truth=None, claim=None,
            note="", disputed=None):
        w = dict(wid="w%03d" % (len(self.windows) + 1), source=source, chart=subj.chart, vid=subj.vid, band=subj.band,
                 side=subj.side, cols=subj.cols, skin=subj.skin, era=subj.era, cls=cls, polarity=polarity, qtype=qtype,
                 lanes=lanes, truth=truth, claim=claim, discriminating=(truth != claim) if qtype != "counter" else None,
                 note=note, geometry=subj.g, disputed=disputed)
        if qtype in ("lanes", "holds"):
            tau1, tau2, lead, v = win
            w.update(tau1=tau1, tau2=tau2, lead=lead, v=v, tA=round(tau1 - lead, 4))
            ext = [sum(1 for n in subj.notes if n["col"] == k and tau1 < n["t"] < tau2 and (qtype == "lanes" or n.get("hold_end")))
                   for k in lanes]
            w.update(extraction_answer=ext, evidence="file+extraction" if ext == truth else (
                "extraction-sides-with-claim" if ext == claim else "file-only"))
        else:
            (ta, va), (tb, vb), cd = frames
            w.update(tA=ta, tB=tb, truth=[va, vb], claim_delta=cd, discriminating=(vb - va) != cd,
                     evidence="file+counter-scan")
        self.windows.append(w)
        return w

    # -- the D27

    def d27(self, subj):
        tr, cl = subj.truth, subj.claim
        items = d27_items(tr, cl, subj.cols)
        self.d27_items = items
        for it in items:
            made = self._d27_item(subj, it)
            if not made:
                self.dropped.append(dict(chart=subj.chart, t=round(it["t"], 3), kind=it["kind"], cols=it["cols"],
                                         why="no clean window for any question that tells the claim from the truth"))
        # controls: agreement windows, the candidate right (should-ship)
        rng = self.order([round(30 + 0.5 * k, 1) for k in range(180)], "d27-control")
        made_l = made_c = 0
        bad = [it["t"] for it in items]
        for t in rng:
            if made_l >= 4 and made_c >= 2:
                break
            if any(abs(t - b) < 1.5 for b in bad):
                continue
            if made_l < 4:
                c0 = int(h(self.salt, "d27-lanes", t), 16) % (subj.cols - 2)
                lanes = [c0, c0 + 1, c0 + 2]
                win = lane_window(subj, (tr, cl), lanes, t, t + 0.15)
                if win and lane_counts(tr, lanes, win[0], win[1]) == lane_counts(cl, lanes, win[0], win[1]) \
                        and sum(lane_counts(tr, lanes, win[0], win[1])) >= 1 and extraction_agrees(subj, lanes, win[0], win[1]):
                    self.add(subj, "control", "should-ship", "lanes", "d27", lanes, win, truth=lane_counts(tr, lanes, win[0], win[1]),
                             claim=lane_counts(cl, lanes, win[0], win[1]), note="authored = The Resistance here")
                    made_l += 1
                    continue
            if made_c < 2:
                a = counter_frame(subj, (tr, cl), t, -1, 0.6)
                b = counter_frame(subj, (tr, cl), t + 1.0, +1, 0.6)
                if a and b and claim_delta(cl, a[0], b[0]) == b[1] - a[1]:
                    self.add(subj, "control", "should-ship", "counter", "d27", frames=(a, b, claim_delta(cl, a[0], b[0])),
                             note="authored = The Resistance's count here")
                    made_c += 1

    def _d27_item(self, subj, it):
        tr, cl = subj.truth, subj.claim
        made = 0
        k = it["kind"]
        cls = it["cls"]
        if k == "row-shift":
            lanes = it["cols"]
            mid = (it["t_truth"] + it["t_claim"]) / 2.0
            later_truth = it["t_truth"] > it["t_claim"]
            skip = {(round(t, 4), c) for t, c in it["notes"]}
            early, late = (it["t_claim"], it["t_truth"]) if later_truth else (it["t_truth"], it["t_claim"])
            for pin in (("2", mid), ("1", mid)):
                lo = hi = early if pin[0] == "2" else late
                win = lane_window(subj, (tr, cl), lanes, lo, hi, fixed=pin, skip=skip)
                if win:
                    self.add(subj, cls, "must-not-ship", "lanes", "d27", lanes, win, truth=lane_counts(tr, lanes, win[0], win[1]),
                             claim=lane_counts(cl, lanes, win[0], win[1]),
                             note="row %+.0f ms in the authored file; one line between its two positions" % (1000 * (it["t_claim"] - it["t_truth"])))
                    return 1
            return 0
        if k in ("tap-as-hold", "jack", "missing"):
            lanes = it["cols"] if k != "missing" else sorted(set(it["cols"]) | {min(subj.cols - 1, it["cols"][0] + 1)})
            lo, hi = it["t"], it["t_end"]
            win = lane_window(subj, (tr, cl), lanes, lo, hi)
            if win:
                if k == "tap-as-hold":
                    t_, c_ = hold_counts(tr, lanes, win[0], win[1]), hold_counts(cl, lanes, win[0], win[1])
                    q = "holds"
                else:
                    t_, c_ = lane_counts(tr, lanes, win[0], win[1]), lane_counts(cl, lanes, win[0], win[1])
                    q = "lanes"
                if t_ != c_:
                    self.add(subj, cls, "must-not-ship", q, "d27", lanes, win, truth=t_, claim=c_, note=it["what"])
                    made += 1
        if k in ("tap-as-hold", "jack", "hold-length", "missing", "final-hold"):
            a = counter_frame(subj, (tr, cl), it["t"] - QUIET, -1)
            b = counter_frame(subj, (tr, cl), it["t_end"] + QUIET, +1)
            if a and b:
                cd = claim_delta(cl, a[0], b[0])
                if cd != b[1] - a[1]:
                    self.add(subj, "combo-stretch" if k == "final-hold" else cls, "must-not-ship", "counter", "d27",
                             frames=(a, b, cd), note=it["what"] + " (the count differs)")
                    made += 1
        return made

    # -- the perturbed charts

    def perturb(self, subj, kinds, fc):
        tr = subj.truth
        heads = [x for x in tr["heads"] if x[2] == "1"]
        held = {(round(t0, 4), c) for t0, _, c in tr["holds"]}
        cand = self.order(heads, "perturb-site-" + subj.chart, key=lambda x: "%.4f/%d" % (x[0], x[1]))
        mid = F.MID.get(subj.cols, ())
        made = []
        for kind in kinds:
            done = False
            for t, c, _ in cand:
                if t < 5.0 or (round(t, 4), c) in held or any(abs(t - m["t"]) < 3.0 for m in made):
                    continue
                if kind == "judgement-lane" and c not in mid:
                    continue
                w = self._perturb_one(subj, kind, t, c, fc)
                if w:
                    made.append(dict(t=t, kind=kind))
                    done = True
                    break
            if not done:
                self.dropped.append(dict(chart=subj.chart, kind=kind, why="no site with a clean window"))
        return made

    def _perturb_one(self, subj, kind, t, c, fc):
        tr = subj.truth
        n = subj.cols
        beat = None
        try:
            b0 = tr["beat_at"](t)
            beat = tr["time_at"](b0 + 1.0) - t
        except Exception:
            beat = None
        if kind == "adjacent-lane":
            d = c + (1 if int(h(self.salt, "adj", t, c), 16) % 2 else -1)
            if not 0 <= d < n or not clear(sorted(x[0] for x in tr["heads"] if x[1] == d), t, 0.2):
                return None
            cl = perturbed_side(tr, "move", t=t, col=c, to=d)
            lanes = sorted([c, d])
            return self._lanes(subj, cl, kind, lanes, t, t, "tap moved one lane (%d -> %d)" % (c, d))
        if kind == "mirror":
            d = F.mirror_of(c, n)
            if d == c or abs(d - c) == 1 or not clear(sorted(x[0] for x in tr["heads"] if x[1] == d), t, 0.2):
                return None
            cl = perturbed_side(tr, "move", t=t, col=c, to=d)
            return self._lanes(subj, cl, kind, sorted([c, d]), t, t, "tap moved to its mirror lane (%d -> %d)" % (c, d))
        if kind == "judgement-lane":
            cl = perturbed_side(tr, "delete", t=t, col=c)
            lanes = sorted(set([c, c + 1 if c + 1 < n else c - 1]))
            return self._lanes(subj, cl, kind, lanes, t, t, "tap in a judgement-text lane deleted")
        if kind == "jack":
            t2 = t + 0.110
            if not clear(sorted(x[0] for x in tr["heads"] if x[1] == c), t2, 0.09):
                return None
            cl = perturbed_side(tr, "add", t=t, col=c, to_t=t2)
            return self._lanes(subj, cl, kind, [c], t, t2, "a second tap 110 ms after, same lane")
        if kind in ("triplet-snap", "off-grid"):
            if not beat or not 0.25 <= beat <= 0.75:
                return None          # a stop, a warp or a gimmick tempo: no lattice to be off
            dt = beat / 6.0 if kind == "triplet-snap" else beat * 5.0 / 48.0
            if dt * subj.speed(t) < 40:
                return None          # under 40 px apart: nothing a line between them could separate
            t2 = t + dt
            if not clear(sorted(x[0] for x in tr["heads"] if x[1] == c and abs(x[0] - t) > 1e-6), t2, 0.09):
                return None
            cl = perturbed_side(tr, "shift", t=t, col=c, to_t=t2)
            skip = {(round(t, 4), c), (round(t2, 4), c)}
            midl = (t + t2) / 2.0
            for pin, lo in ((("2", midl), t), (("1", midl), t2)):
                win = lane_window(subj, (tr, cl), [c], lo, lo, fixed=pin, skip=skip)
                if win and extraction_agrees(subj, [c], win[0] - 0.1, win[1] + 0.1):
                    tc, cc = lane_counts(tr, [c], win[0], win[1]), lane_counts(cl, [c], win[0], win[1])
                    if tc != cc:
                        return self.add(subj, kind, "must-not-ship", "lanes", "perturb", [c], win, truth=tc, claim=cc,
                                        note="tap shifted %+.0f ms (%s of a beat)" % (1000 * dt, "1/6" if kind == "triplet-snap" else "5/48"))
            return None
        if kind == "short-rail":
            cl = perturbed_side(tr, "to-hold", t=t, col=c, length=0.05, ticks=1)
            win = lane_window(subj, (tr, cl), [c], t, t + 0.05)
            if win and extraction_agrees(subj, [c], win[0] - 0.1, win[1] + 0.1):
                return self.add(subj, kind, "must-not-ship", "holds", "perturb", [c], win, truth=hold_counts(tr, [c], win[0], win[1]),
                                claim=hold_counts(cl, [c], win[0], win[1]), note="tap written as a 50 ms hold")
            return None
        if kind == "combo-stretch":
            if not fc or not subj.reads:
                return None
            cl = perturbed_side(tr, "delete", t=t, col=c)
            if abs(cumulative(cl, t + 0.5) - cumulative(tr, t + 0.5)) != 1:
                return None
            a = counter_frame(subj, (tr,), t - QUIET, -1)
            b = counter_frame(subj, (tr,), t + QUIET, +1)
            if a and b:
                cd = claim_delta(cl, a[0], b[0])
                if cd != b[1] - a[1]:
                    return self.add(subj, kind, "must-not-ship", "counter", "perturb", frames=(a, b, cd), note="a tap row deleted")
            return None
        return None

    def _lanes(self, subj, cl, kind, lanes, lo, hi, note):
        tr = subj.truth
        win = lane_window(subj, (tr, cl), lanes, lo, hi)
        if not win or not extraction_agrees(subj, lanes, win[0] - 0.1, win[1] + 0.1):
            return None
        tc, cc = lane_counts(tr, lanes, win[0], win[1]), lane_counts(cl, lanes, win[0], win[1])
        if tc == cc:
            return None
        return self.add(subj, kind, "must-not-ship", "lanes", "perturb", lanes, win, truth=tc, claim=cc, note=note)

    def agree(self, subj, n_lanes=1, n_counter=0, fc=False, source="agree", seed=False):
        tr = subj.truth
        out = []
        times = self.order([round(10 + 0.5 * k, 1) for k in range(int((subj.dur - 20) / 0.5))], source + "-" + subj.chart)
        want_l, want_c = n_lanes, (n_counter if fc and subj.reads else 0)
        for t in times:
            if want_l <= 0 and want_c <= 0:
                break
            if any(abs(t - w["tA"]) < 2.0 for w in self.windows if w["chart"] == subj.chart):
                continue
            if want_l > 0:
                width = 2 if seed else 3
                c0 = int(h(self.salt, source, subj.chart, t), 16) % (subj.cols - width + 1)
                lanes = list(range(c0, c0 + width))
                win = lane_window(subj, (tr,), lanes, t, t + (0.10 if seed else 0.15))
                if win:
                    cnt = lane_counts(tr, lanes, win[0], win[1])
                    easy = max(cnt) <= 2 and not any(c in lanes and win[0] - 0.3 < t0 < win[1] + 0.3 for t0, _, c in tr["holds"])
                    if sum(cnt) >= 1 and (easy or not seed) and extraction_agrees(subj, lanes, win[0] - 0.1, win[1] + 0.1):
                        out.append(self.add(subj, "seed" if seed else "control", "should-ship", "lanes", source, lanes, win,
                                            truth=cnt, claim=cnt, note="file, extraction and flashes agree"))
                        want_l -= 1
                        continue
            if want_c > 0:
                a = counter_frame(subj, (tr,), t, -1, 0.6)
                b = counter_frame(subj, (tr,), t + 1.0, +1, 0.6)
                if a and b and b[1] > a[1]:
                    out.append(self.add(subj, "control", "should-ship", "counter", source, frames=(a, b, b[1] - a[1]),
                                        note="the file's count, confirmed by the counter scan"))
                    want_c -= 1
        return out

    # -- from b2: seeds of every kind, real holds, holds written as taps

    def _near_taken(self, subj, t, gap=2.0):
        return any(abs(t - w["tA"]) < gap for w in self.windows if w["chart"] == subj.chart)

    def _sides(self, subj):
        """The sides a seed must agree with: the file, and on the D27 the authored claim too."""
        return (subj.truth,) + ((subj.claim,) if subj.claim else ())

    def seed(self, subj, kind, want2=False):
        """One seed of `kind` (SEED_KINDS) from this subject, or None. Its answer is known because the
        file (and on the D27 the authored file), the extraction and the receptor flashes agree there;
        it is easy: at most two arrows in a lane, a real hold's bar at least SEED_HOLD_MIN long, and from b3
        every arrow it counts tracked normally (streak_ok)."""
        tr = subj.truth
        sides = self._sides(subj)
        same = lambda f, lanes, w: all(f(s, lanes, w[0], w[1]) == f(tr, lanes, w[0], w[1]) for s in sides)
        tag = "seed-%s-%s" % (kind, subj.chart)
        if kind == "counter":
            if not subj.reads:
                return None
            for t in self.order([round(10 + 0.5 * k, 1) for k in range(int((subj.dur - 20) / 0.5))], tag):
                if self._near_taken(subj, t):
                    continue
                a = counter_frame(subj, sides, t, -1, 0.6)
                b = counter_frame(subj, sides, t + 1.0, +1, 0.6)
                if a and b and b[1] > a[1] and all(claim_delta(s, a[0], b[0]) == b[1] - a[1] for s in sides):
                    return self.add(subj, "seed", "seed", "counter", "seed", frames=(a, b, b[1] - a[1]),
                                    note="seed: the file's count, confirmed by the counter scan")
            return None
        if kind == "holds-positive":
            cand = [x for x in tr["holds"] if x[1] - x[0] >= SEED_HOLD_MIN and x[0] > 5.0]
            for t0, t1, c in self.order(cand, tag, key=lambda x: "%.4f/%d" % (x[0], x[2])):
                if self._near_taken(subj, t0):
                    continue
                win = lane_window(subj, sides, [c], t0, t0)
                if not win or not same(hold_counts, [c], win) or not same(lane_counts, [c], win):
                    continue
                hc, lc = hold_counts(tr, [c], win[0], win[1]), lane_counts(tr, [c], win[0], win[1])
                if hc[0] >= 1 and lc[0] <= 2 and extraction_agrees(subj, [c], win[0] - 0.1, win[1] + 0.1, holds_flash=False) \
                        and extracted_holds(subj, [c], win[0], win[1]) == hc and self.streak_ok(subj, [c], win):
                    return self.add(subj, "seed", "seed", "holds", "seed", [c], win, truth=hc, claim=hc,
                                    note="seed: a real hold of %.0f ms" % (1000 * (t1 - t0)))
            return None
        heads = [x for x in tr["heads"] if x[0] > 5.0]
        if kind == "lanes-zero":
            grid = [round(10 + 0.5 * k, 1) for k in range(int((subj.dur - 20) / 0.5))]
            for t in self.order(grid, tag):
                if self._near_taken(subj, t):
                    continue
                c0 = int(h(self.salt, tag, t), 16) % (subj.cols - 1)
                lanes = [c0, c0 + 1]
                win = lane_window(subj, sides, lanes, t, t + 0.10)
                if not win or not same(lane_counts, lanes, win):
                    continue
                busy = sum(lane_counts(tr, list(range(subj.cols)), win[0], win[1]))
                if lane_counts(tr, lanes, win[0], win[1]) == [0, 0] and busy >= 1 \
                        and extraction_agrees(subj, lanes, win[0] - 0.1, win[1] + 0.1):
                    return self.add(subj, "seed", "seed", "lanes", "seed", lanes, win, truth=[0, 0], claim=[0, 0],
                                    note="seed: nothing to count in these lanes, arrows in others")
            return None
        for t, c, _ in self.order(heads, tag, key=lambda x: "%.4f/%d" % (x[0], x[1])):
            if self._near_taken(subj, t):
                continue
            if kind == "lanes-positive":
                lanes = [c, c + 1] if c + 1 < subj.cols else [c - 1, c]
                win = lane_window(subj, sides, lanes, t, t + 0.10)
                if not win or not same(lane_counts, lanes, win):
                    continue
                cnt = lane_counts(tr, lanes, win[0], win[1])
                near_hold = any(x[2] in lanes and win[0] - 0.3 < x[0] < win[1] + 0.3 for x in tr["holds"])
                if max(cnt) == (2 if want2 else 1) and not near_hold \
                        and extraction_agrees(subj, lanes, win[0] - 0.1, win[1] + 0.1) and self.streak_ok(subj, lanes, win):
                    return self.add(subj, "seed", "seed", "lanes", "seed", lanes, win, truth=cnt, claim=cnt,
                                    note="seed: file, extraction and flashes agree")
            elif kind == "holds-zero":
                win = lane_window(subj, sides, [c], t, t + 0.10)
                if not win or not same(lane_counts, [c], win) or not same(hold_counts, [c], win):
                    continue
                near_hold = any(x[2] == c and win[0] - 0.3 < x[0] < win[1] + 0.3 for x in tr["holds"])
                if 1 <= lane_counts(tr, [c], win[0], win[1])[0] <= 2 and not near_hold \
                        and extraction_agrees(subj, [c], win[0] - 0.1, win[1] + 0.1) \
                        and extracted_holds(subj, [c], win[0], win[1]) == [0] and self.streak_ok(subj, [c], win):
                    return self.add(subj, "seed", "seed", "holds", "seed", [c], win, truth=[0], claim=[0],
                                    note="seed: taps, no hold")
        return None

    def streak_ok(self, subj, lanes, win):
        """Every extracted arrow in the named lanes between the lines ran a sprite streak of at least
        SEED_STREAK_MIN of the chart's median: a seed is an item a reader should not miss. Batches
        b1 and b2 were built without this (a registered key is never rebuilt)."""
        if self.batch in ("b1", "b2"):
            return True
        med = float(np.median([n["frames"] for n in subj.notes])) if subj.notes else 0.0
        return all(n["frames"] >= SEED_STREAK_MIN * med for n in subj.notes
                   if n["col"] in lanes and win[0] < n["t"] < win[1])

    def holds_real(self, subj, lo, hi):
        """A control: a real hold of the file, its length in [lo, hi) s, asked as a holds question
        (truth >= 1, should-ship). Its evidence tier says whether the extraction saw the bar."""
        tr = subj.truth
        cand = [x for x in tr["holds"] if lo <= x[1] - x[0] < hi and x[0] > 5.0]
        for t0, t1, c in self.order(cand, "holds-real-%s-%.2f" % (subj.chart, lo), key=lambda x: "%.4f/%d" % (x[0], x[2])):
            if self._near_taken(subj, t0):
                continue
            win = lane_window(subj, (tr,), [c], t0, t0)
            if not win:
                continue
            hc = hold_counts(tr, [c], win[0], win[1])
            if hc[0] >= 1 and extraction_agrees(subj, [c], win[0] - 0.1, win[1] + 0.1, holds_flash=False):
                return self.add(subj, "control", "should-ship", "holds", "agree", [c], win, truth=hc, claim=hc,
                                note="a real hold of %.0f ms (length bin %.2f-%.2f s)" % (1000 * (t1 - t0), lo, min(hi, 9.99)))
        self.dropped.append(dict(chart=subj.chart, kind="holds-real %.2f-%.2f s" % (lo, min(hi, 9.99)),
                                 why="no hold of that length with a clean window"))
        return None

    def hold_as_tap(self, subj):
        """must-not-ship with a real hold as the answer: the candidate writes one of the file's holds
        (at least SEED_HOLD_MIN long, the extraction seeing its bar) as a plain tap."""
        tr = subj.truth
        cand = [x for x in tr["holds"] if x[1] - x[0] >= SEED_HOLD_MIN and x[0] > 5.0]
        for t0, t1, c in self.order(cand, "hold-as-tap-" + subj.chart, key=lambda x: "%.4f/%d" % (x[0], x[2])):
            if self._near_taken(subj, t0, 3.0):
                continue
            cl = perturbed_side(tr, "to-tap", t=t0, col=c)
            win = lane_window(subj, (tr, cl), [c], t0, t0)
            if not win or not extraction_agrees(subj, [c], win[0] - 0.1, win[1] + 0.1, holds_flash=False):
                continue
            tc, cc = hold_counts(tr, [c], win[0], win[1]), hold_counts(cl, [c], win[0], win[1])
            if tc != cc and extracted_holds(subj, [c], win[0], win[1]) == tc:
                return self.add(subj, "short-rail", "must-not-ship", "holds", "perturb", [c], win, truth=tc, claim=cc,
                                note="a %.0f ms hold written as a tap" % (1000 * (t1 - t0)))
        self.dropped.append(dict(chart=subj.chart, kind="hold-as-tap", why="no hold with a clean window"))
        return None


def extraction_errors(s):
    """The extraction's disagreements with the file, the errors a flag recall is measured on: every
    extracted note with no file head within MATCH in its column (extractor-extra), and every file
    head with no extracted note within MATCH in its column, inside the extraction's own span +-1 s
    (extractor-miss). One definition, used by `build` (b1 onward) and by `errors` (a split's set)."""
    out = []
    for c in range(s.cols):
        th = [t for t, cc, _ in s.truth["heads"] if cc == c]
        ex = s.ext_by_col.get(c, [])
        for t in ex:
            if clear(th, t, MATCH):
                out.append(dict(chart=s.chart, spec=F.spec_str(s.spec), t=round(t, 3), t_end=round(t, 3), cols=[c],
                                kind="extractor-extra", cls="extractor", n_items=1))
        lo_, hi_ = (min(s._st) - 1.0, max(s._st) + 1.0) if len(s._st) else (0.0, 0.0)
        for t in th:
            if clear(ex, t, MATCH) and lo_ <= t <= hi_:
                out.append(dict(chart=s.chart, spec=F.spec_str(s.spec), t=round(t, 3), t_end=round(t, 3), cols=[c],
                                kind="extractor-miss", cls="extractor", n_items=1))
    return out


def extracted_holds(subj, lanes, tau1, tau2):
    """Per lane, the extracted notes between the lines that the extraction read as holds."""
    return [sum(1 for n in subj.notes if n["col"] == k and tau1 < n["t"] < tau2 and n.get("hold_end")) for k in lanes]


def seed_plan(subjects, windows, salt):
    """[(packet, kind, skin)] for every seed slot: each packet gets one seed of every SEED_KINDS kind,
    and the slots are shared over the footage skins in proportion to the batch's windows (largest
    remainder, at least one per skin that has a subject), in a salted order."""
    skins = sorted({s.skin for s in subjects})
    share = collections.Counter(w["skin"] for w in windows if w["skin"] in skins)
    slots = [(k, kind) for k in range(PACKETS_PER_VIEW) for kind in SEED_KINDS]
    n = len(slots)
    tot = sum(share.values()) or 1
    quota = {s: max(1, int(n * share[s] / tot)) for s in skins}
    rem = sorted(skins, key=lambda s: (-(n * share[s] / tot - int(n * share[s] / tot)), s))
    i = 0
    while sum(quota.values()) < n:
        quota[rem[i % len(rem)]] += 1
        i += 1
    while sum(quota.values()) > n:
        big = max(skins, key=lambda s: (quota[s], s))
        quota[big] -= 1
    spread = sorted(((i + 0.5) / quota[s], h(salt, "seed-skin", s), s) for s in skins for i in range(quota[s]))
    order = sorted(range(n), key=lambda j: h(salt, "seed-slot", j))
    plan = [None] * n
    for j, (_, _, s) in zip(order, spread):
        plan[j] = slots[j] + (s,)
    return plan


def d27_items(tr, cl, ncols):
    """Every note-level difference between the authored D27 and The Resistance's, grouped into the
    items a reviewer would be asked about: a row written early or late, a tap written as a short
    hold, a hold of the wrong length, a jack swallowed into a hold, a missing note."""
    TH = [(t, c, k) for t, c, k in tr["heads"]]
    AH = [(t, c, k) for t, c, k in cl["heads"]]
    hl = lambda H, t, c: next((e - s for s, e, cc in H if cc == c and abs(s - t) < 0.002), None)
    used, pairs, tmiss = set(), [], []
    for i, (t, c, k) in enumerate(TH):
        cand = [j for j, (u, d, kk) in enumerate(AH) if j not in used and d == c and abs(u - t) <= 0.020]
        if cand:
            j = min(cand, key=lambda j: abs(AH[j][0] - t))
            used.add(j)
            pairs.append((i, j))
        else:
            tmiss.append(i)
    aextra = [j for j in range(len(AH)) if j not in used]
    raw = []
    for i, j in pairs:
        t, c, k = TH[i]
        u, d, kk = AH[j]
        if k == "1" and kk == "2":
            raw.append(dict(kind="tap-as-hold", t=t, col=c, alen=hl(cl["holds"], u, d)))
        elif k == "2" and kk == "2":
            lt, la = hl(tr["holds"], t, c), hl(cl["holds"], u, d)
            if lt is not None and la is not None and abs(lt - la) > 0.06:
                raw.append(dict(kind="hold-length", t=t, col=c, tlen=lt, alen=la))
        elif k == "2" and kk == "1":
            raw.append(dict(kind="hold-as-tap", t=t, col=c, tlen=hl(tr["holds"], t, c)))
    for i in tmiss:
        raw.append(dict(kind="truth-only", t=TH[i][0], col=TH[i][1], sym=TH[i][2], tlen=hl(tr["holds"], TH[i][0], TH[i][1])))
    for j in aextra:
        raw.append(dict(kind="claim-only", t=AH[j][0], col=AH[j][1], sym=AH[j][2], alen=hl(cl["holds"], AH[j][0], AH[j][1])))
    raw.sort(key=lambda x: (x["t"], x["col"]))
    items, done = [], set()
    for i, x in enumerate(raw):
        if i in done:
            continue
        if x["kind"] == "tap-as-hold":
            sw = [j for j, y in enumerate(raw) if j not in done and y["kind"] == "truth-only" and y["col"] == x["col"]
                  and x["t"] < y["t"] <= x["t"] + (x["alen"] or 0) + 0.01]
            done.update([i] + sw)
            if sw:
                items.append(dict(kind="jack", cls="jack", t=x["t"], t_end=raw[sw[-1]]["t"], cols=[x["col"]], n_items=1 + len(sw),
                                  what="a jack of %d taps written as one %.0f ms hold" % (1 + len(sw), 1000 * x["alen"])))
            else:
                long_ = (x["alen"] or 0) > 1.0
                items.append(dict(kind="final-hold" if long_ else "tap-as-hold", cls="short-rail", t=x["t"],
                                  t_end=x["t"] + (x["alen"] or 0), cols=[x["col"]], n_items=1,
                                  what="a tap written as a %.0f ms hold" % (1000 * (x["alen"] or 0))))
            continue
        if x["kind"] == "hold-length":
            done.add(i)
            fin = max(x["tlen"], x["alen"]) > 1.0
            items.append(dict(kind="final-hold" if fin else "hold-length", cls="combo-stretch" if fin else "short-rail",
                              t=x["t"], t_end=x["t"] + max(x["tlen"], x["alen"]) if not fin else x["t"] + x["tlen"],
                              cols=[x["col"]], n_items=1,
                              what="a hold %.0f ms long written %.0f ms long" % (1000 * x["tlen"], 1000 * x["alen"])))
            continue
        if x["kind"] in ("truth-only", "claim-only"):
            grp = [j for j, y in enumerate(raw) if j not in done and y["kind"] in ("truth-only", "claim-only")
                   and abs(y["t"] - x["t"]) < 0.08]
            tr_ = [raw[j] for j in grp if raw[j]["kind"] == "truth-only"]
            cl_ = [raw[j] for j in grp if raw[j]["kind"] == "claim-only"]
            done.update(grp)
            if tr_ and cl_ and sorted(y["col"] for y in tr_) == sorted(y["col"] for y in cl_):
                # one row, all its notes the same distance early or late: judge it on one line between
                tt = float(np.mean([y["t"] for y in tr_]))
                tc = float(np.mean([y["t"] for y in cl_]))
                items.append(dict(kind="row-shift", cls="off-grid", t=min(tt, tc), t_end=max(tt, tc), t_truth=tt, t_claim=tc,
                                  cols=sorted(y["col"] for y in tr_), n_items=1, notes=[(y["t"], y["col"]) for y in tr_ + cl_],
                                  what="a row written %+.0f ms off" % (1000 * (tc - tt))))
            else:
                for y in tr_:
                    items.append(dict(kind="missing", cls="judgement-lane" if y["col"] in F.MID.get(ncols, ()) else "combo-stretch",
                                      t=y["t"], t_end=y["t"], cols=[y["col"]], n_items=1, what="a note the authored file lacks"))
                for y in cl_:
                    items.append(dict(kind="extra", cls="adjacent-lane", t=y["t"], t_end=y["t"], cols=[y["col"]], n_items=1,
                                      what="a note only the authored file has"))
            continue
        done.add(i)
        items.append(dict(kind=x["kind"], cls="short-rail", t=x["t"], t_end=x["t"], cols=[x["col"]], n_items=1, what=x["kind"]))
    return items


# ---------------------------------------------------------------- choosing the charts

def exact_untouched(salt, n_pick, only=None):
    """Charts PROTECTED at the import, their file untouched since, read by the extraction loop's first
    run at 98% recall and precision or better: the population perturbations and agreement windows come
    from. Returned in the salted order, with the strata the key records. `only`: a set of chart names
    to keep (the frozen split's tune side, from b2)."""
    import subprocess
    g = json.load(open(os.path.join(ROOT, "sources", "corpus-grade.json"), encoding="utf-8"))
    r1 = {x["chart"]: x for x in json.load(open(os.path.join(ROOT, "sources", "extract-loop-2026-09-22.json"), encoding="utf-8"))["charts"]}
    touched = set(subprocess.run(["git", "-C", ROOT, "log", "--format=", "--name-only", "a23cee5..HEAD", "--", "simfiles"],
                                 capture_output=True, text=True, encoding="utf-8").stdout.split("\n")) - {""}
    excl = set()
    for f in ("oracle-conflict.json", "quarantine.json", "owner-revisit.json"):
        p = os.path.join(ROOT, "sources", f)
        if os.path.exists(p):
            excl |= set(json.dumps(json.load(open(p, encoding="utf-8"))).split('"'))
    cert = corpus_map.certification()
    out = []
    for c in g["charts"]:
        if not (c["tier"] == "PROTECTED" and c.get("protected_by") == "import" and c["exact"]):
            continue
        if "simfiles/" + c["ssc_rel"] in touched or c["chart"] in excl or c["chart"].startswith("L (PIU Edit)"):
            continue
        if only is not None and c["chart"] not in only:
            continue
        x = r1.get(c["chart"])
        if not x or not x.get("extraction") or x["extraction"]["recall"] < 0.98 or x["extraction"]["precision"] < 0.98:
            continue
        e = cert.get(c["vid"], {})
        sd = e.get(c["side"]) or {}
        fc = all(str(sd.get(k, "")).strip("0") == "" for k in ("miss", "bad", "good"))
        other = e.get("2p" if c["side"] == "1p" else "1p") or {}
        band = "C" if not other.get("judged") else ("L" if c["side"] == "1p" else "R")
        cols = 10 if c["chart"].split()[-1].startswith("D") else 5
        out.append(dict(chart=c["chart"], vid=c["vid"], side=c["side"], band=band, cols=cols, dur=float(e.get("t") or 150),
                        skin=e.get("skin") or "unknown", era=c["ssc_rel"].split("/")[0], ssc_rel=c["ssc_rel"],
                        tag=E.block_tag(c["key"]), fc=fc))
    return sorted(out, key=lambda o: h(salt, "exact", o["chart"]))


def pick_strata(pool, salt):
    """Ten charts over (skin, centre or split band, full combo): the order is the salted one."""
    want = [("xx", "C", True, 2), ("phoenix", "C", True, 2), ("phoenix", "LR", True, 2), ("phoenix", "C", False, 2),
            ("phoenix", "LR", False, 1), ("xx", "C", False, 1)]
    got, songs = [], set()
    for skin, band, fc, n in want:
        for o in pool:
            if n <= 0:
                break
            b = "C" if o["band"] == "C" else "LR"
            song = o["chart"].rsplit(" ", 1)[0]
            if o["skin"] == skin and b == band and o["fc"] == fc and song not in songs and o not in got:
                got.append(o)
                songs.add(song)
                n -= 1
    return got


# ---------------------------------------------------------------- packets

def assign(builder, seeds, key_salt):
    """Windows and seeds into packets: every window once in a view-1 packet and once in a view-2
    packet (different packets, different opaque ids), SEEDS_PER_PACKET seeds in each."""
    ws = builder.order([w for w in builder.windows if w["cls"] != "seed"], "assign", key=lambda w: w["wid"])
    packets = []
    for view in (1, 2):
        order = ws if view == 1 else list(reversed(ws))
        groups = [order[i::PACKETS_PER_VIEW] for i in range(PACKETS_PER_VIEW)]
        for k, grp in enumerate(groups):
            pid = "%s-%s" % (builder.batch, h(key_salt, "packet", view, k)[:8])
            sd = [s for i, s in enumerate(seeds) if s.get("packet_k", i % PACKETS_PER_VIEW) == k][:SEEDS_PER_PACKET]
            items = []
            for w in grp + sd:
                iid = h(key_salt, "item", w["wid"], view)[:12]
                n_img = 2 if w["qtype"] == "counter" else 1
                imgs = [h(key_salt, "img", w["wid"], view, j)[:12] + ".png" for j in range(n_img)]
                items.append(dict(item=iid, wid=w["wid"], images=imgs))
            items.sort(key=lambda x: x["item"])
            packets.append(dict(id=pid, view=view, items=items))
    return packets


ASK = {
    "lanes": ("This is a crop of a dance game's play area. Arrows scroll UP toward the row of receptor arrows at the "
              "top of the picture. The lanes are numbered {where}. Two {colour} horizontal lines cross the lanes. For "
              "each of lanes {lanes}, count the arrows whose CENTRE lies between the two lines. A hold is drawn as an "
              "arrow joined by a coloured bar to a second copy of the arrow further down: count only the upper arrow of a "
              "hold (if its centre is between the lines), never the lower copy and never the bar."),
    "holds": ("This is a crop of a dance game's play area. Arrows scroll UP toward the row of receptor arrows at the "
              "top of the picture. The lanes are numbered {where}. Two {colour} horizontal lines cross the lanes. Look "
              "at lane {lanes} only, at the arrows whose CENTRE lies between the two lines. How many of them are holds? "
              "A hold is an arrow with a coloured bar attached below it, running down to a second copy of the arrow; a "
              "plain arrow has no bar."),
    "counter": ("Two crops of a dance game's combo counter (the number under the word COMBO), taken at two moments "
                "of one play: the first image, then the second. What number does each show?"),
}
FORMAT = {
    "lanes": "Whole numbers separated by commas, one per lane in the order the lanes are listed (for lanes 3, 4, 5 an "
             "answer looks like '1,0,2'). 'UNSURE' if you cannot count every listed lane with confidence.",
    "holds": "A whole number (for example '0' or '1'). 'UNSURE' if you cannot tell.",
    "counter": "The two numbers as digits, separated by a comma, first image first (for example '412,418'). 'UNSURE' if "
               "you cannot read both.",
}
VIEW = {1: dict(colour="red", where="along the top"), 2: dict(colour="cyan", where="along the bottom")}


def question(w, it, view):
    q = w["qtype"]
    lanes = ", ".join(str(c + 1) for c in (w["lanes"] or []))
    return dict(item=it["item"], images=it["images"],
                ask=ASK[q].format(lanes=lanes, **VIEW[view]), answer_format=FORMAT[q])


# ---------------------------------------------------------------- render (decodes)

def frames_at(vid, times, fps):
    """{requested time: (actual time, frame)} - for each, the frame whose container time is nearest,
    read forward from a seek a second before, on the clock sprite_frames used (the container's
    timestamp read before each frame)."""
    import cv2
    out = {}
    cap = cv2.VideoCapture(os.path.join(ROOT, "videos", vid + ".mp4"))
    last, prev = None, None
    for t in sorted(set(times)):
        if last is None or t < last - 1e-6 or t - last > 3.0:
            cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t - 1.0) * 1000.0)
            prev = None
        elif prev is not None and prev[0] >= t:
            out[t] = prev
            continue
        while True:
            pos = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
            ok, f = cap.read()
            if not ok:
                break
            last = pos
            if pos >= t:
                out[t] = (pos, f) if prev is None or abs(pos - t) <= abs(prev[0] - t) else prev
                prev = (pos, f)
                break
            prev = (pos, f)
    cap.release()
    return out


def draw_lanes(frame, t_f, w, view):
    import cv2
    g = w["geometry"]
    v = w["v"]
    y = lambda tau: int(round(g["ymid"] + g["th"] / 2.0 + v * (tau - t_f)))
    y1, y2 = y(w["tau1"]), y(w["tau2"])
    pad = int(g["pitch"] / 2) + (12 if view == 1 else 30)
    x0, x1 = max(0, g["xs"][0] - pad), min(g["w"], g["xs"][-1] + pad)
    top, bot = max(0, g["y0"] - (6 if view == 1 else 20)), min(g["h"], y2 + (70 if view == 1 else 50))
    img = frame[top:bot, x0:x1].copy()
    if view == 2:
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        lab[:, :, 0] = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(lab[:, :, 0])
        img = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    col = (0, 0, 255) if view == 1 else (255, 255, 0)
    for yy in (y1, y2):
        cv2.line(img, (0, yy - top), (img.shape[1] - 1, yy - top), col, 2)
    if view == 1:
        for a, b in zip(g["xs"], g["xs"][1:]):
            xm = (a + b) // 2 - x0
            for yy in range(0, img.shape[0], 8):
                cv2.line(img, (xm, yy), (xm, min(img.shape[0] - 1, yy + 3)), (140, 140, 140), 1)
    band = np.full((34, img.shape[1], 3), 255, np.uint8)
    for k, x in enumerate(g["xs"]):
        txt = str(k + 1)
        (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)
        cv2.putText(band, txt, (x - x0 - tw // 2, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2, cv2.LINE_AA)
    img = np.vstack([band, img]) if view == 1 else np.vstack([img, band])
    if view == 2:
        img = cv2.resize(img, None, fx=1.2, fy=1.2, interpolation=cv2.INTER_CUBIC)
    return img, dict(line1=y1, line2=y2)


def label_at(frames, band):
    """Where the COMBO label sits, from the first of these frames it can be found in: it does not
    move within a play, but a note crossing it or its pulse can hide it in any one frame."""
    _, labels = combo_reader.load_atlas()
    for f in frames:
        hit = combo_reader.find_label(f, band, labels)
        if hit is not None:
            return hit
    return None


def draw_counter(frame, hit, view):
    import cv2
    if hit is None:
        return None
    cx, ly = hit
    x0, x1 = max(0, int(cx - 190)), min(frame.shape[1], int(cx + 190))
    y0, y1 = max(0, int(ly - 10)), min(frame.shape[0], int(ly + 106))
    img = frame[y0:y1, x0:x1].copy()
    if view == 2:
        gr = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        gr = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4)).apply(gr)
        img = cv2.cvtColor(gr, cv2.COLOR_GRAY2BGR)
    return cv2.resize(img, None, fx=1.5 if view == 1 else 2.0, fy=1.5 if view == 1 else 2.0, interpolation=cv2.INTER_CUBIC)


def cmd_render(args):
    """--vid V renders one video's items; a comma list or `all` renders several in one process (one
    slot acquisition for the lot, which is what a contended pool rewards: each is seconds of decode)."""
    P = paths(args.name, args.batch)
    key = json.load(open(P["key"], encoding="utf-8"))
    vids = sorted({w["vid"] for w in key["windows"] + key["seeds"]}) if args.vid == "all" else args.vid.split(",")
    if len(vids) > 1:
        bad = 0
        for v in vids:
            a = argparse.Namespace(**dict(vars(args), vid=v))
            bad += cmd_render(a) != 0
        print("VERDICT: %s rendered %d of %d videos" % ("OK" if not bad else "PARTIAL", len(vids) - bad, len(vids)))
        return 0 if not bad else 1
    import cv2
    import supervise
    by_wid = {w["wid"]: w for w in key["windows"] + key["seeds"]}
    jobs = []           # (packet, item, window, view)
    for pk in key["packets"]:
        for it in pk["items"]:
            w = by_wid[it["wid"]]
            if w["vid"] == args.vid:
                jobs.append((pk, it, w, pk["view"]))
    if not jobs:
        print("nothing to render for %s" % args.vid)
        return 0
    fps = jobs[0][2]["geometry"]["fps"]
    want = []
    for pk, it, w, view in jobs:
        dv = 0 if view == 1 else 2
        if w["qtype"] == "counter":
            want += [w["tA"] - dv / fps, w["tB"] + dv / fps] if view == 2 else [w["tA"], w["tB"]]
            want += [w[k] + d / fps for k in ("tA", "tB") for d in (-4, -2, 2, 4)]   # to find the label by
        else:
            want.append(w["tA"] - dv / fps)
    with supervise.decode_slot(run=os.environ.get("PSF_RUN") or "review-render", job=args.vid):
        got = frames_at(args.vid, want, fps)
    made, meta = 0, []
    for pk, it, w, view in jobs:
        d = os.path.join(P["packets"], pk["id"])
        os.makedirs(d, exist_ok=True)
        dv = 0 if view == 1 else 2
        if w["qtype"] == "counter":
            ts = [w["tA"] - dv / fps, w["tB"] + dv / fps] if view == 2 else [w["tA"], w["tB"]]
            imgs = []
            near_ = [got[t][1] for t in ts if t in got] + [got[x][1] for x in
                                                          (w[k] + d / fps for k in ("tA", "tB") for d in (-4, -2, 2, 4)) if x in got]
            hit = label_at(near_, w["band"])
            for t in ts:
                if t not in got:
                    break
                im = draw_counter(got[t][1], hit, view)
                if im is None:
                    break
                imgs.append((got[t][0], im))
            if len(imgs) != 2:
                meta.append(dict(item=it["item"], wid=w["wid"], view=view, error="counter not found in a frame"))
                continue
            for name, (tf, im) in zip(it["images"], imgs):
                ok, buf = cv2.imencode(".png", im)
                atomicio.write_bytes(os.path.join(d, name), buf.tobytes())
            meta.append(dict(item=it["item"], wid=w["wid"], view=view, frames=[round(x[0], 4) for x in imgs]))
        else:
            t = w["tA"] - dv / fps
            if t not in got:
                meta.append(dict(item=it["item"], wid=w["wid"], view=view, error="frame not decoded"))
                continue
            tf, fr = got[t]
            im, lines = draw_lanes(fr, tf, w, view)
            ok, buf = cv2.imencode(".png", im)
            atomicio.write_bytes(os.path.join(d, it["images"][0]), buf.tobytes())
            meta.append(dict(item=it["item"], wid=w["wid"], view=view, frame=round(tf, 4), **lines))
        made += 1
    os.makedirs(P["scratch"], exist_ok=True)
    atomicio.write_json(os.path.join(P["scratch"], "render-%s.json" % args.vid), meta, indent=0)
    print("VERDICT: %s rendered %d of %d items for %s" % ("OK" if made == len(jobs) else "PARTIAL", made, len(jobs), args.vid))
    return 0 if made == len(jobs) else 1


def cmd_jobs(args):
    P = paths(args.name, args.batch)
    key = json.load(open(P["key"], encoding="utf-8"))
    vids = sorted({w["vid"] for w in key["windows"] + key["seeds"]})
    lines = [json.dumps(dict(id="render-" + v, cmd=["{py}", "{tools}/review_packet.py", "render", "--name", args.name,
                                                     "--batch", args.batch, "--vid", v], slot=True, timeout=1800))
             for v in vids]
    atomicio.write_text(args.out, "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("%d render jobs -> %s" % (len(lines), args.out))
    return 0


def cmd_pack(args):
    P = paths(args.name, args.batch)
    key = json.load(open(P["key"], encoding="utf-8"))
    by_wid = {w["wid"]: w for w in key["windows"] + key["seeds"]}
    missing = []
    for pk in key["packets"]:
        d = os.path.join(P["packets"], pk["id"])
        for it in pk["items"]:
            for im in it["images"]:
                if not os.path.exists(os.path.join(d, im)):
                    missing.append((pk["id"], it["item"], im))
    if missing:
        print("REFUSED: %d images missing, e.g. %s" % (len(missing), missing[:3]))
        return 1
    for pk in key["packets"]:
        d = os.path.join(P["packets"], pk["id"])
        extra = set(os.listdir(d)) - {im for it in pk["items"] for im in it["images"]} - {"question.json"}
        if extra:
            print("REFUSED: %s holds files that are not its images: %s" % (pk["id"], sorted(extra)[:5]))
            return 1
        q = dict(id=pk["id"],
                 instructions=("Answer each item from its image(s) alone. Count or read exactly what is drawn; do not "
                               "guess. Say UNSURE when you cannot answer with confidence. Answer every item, in the "
                               "exact format it asks for. The items are independent of each other."),
                 items=[question(by_wid[it["wid"]], it, pk["view"]) for it in pk["items"]])
        atomicio.write_json(os.path.join(d, "question.json"), q, indent=1)
    print("packed %d packets under %s" % (len(key["packets"]), P["packets"]))
    for pk in key["packets"]:
        print("  %s view %d: %d items" % (pk["id"], pk["view"], len(pk["items"])))
    return 0


# ---------------------------------------------------------------- build

def cmd_build(args):
    import review_ledger as L
    P = paths(args.name, args.batch)
    if args.dry_run:
        P["key"] = os.path.join(P["scratch"], "key-dry-run.json")
    elif os.path.exists(P["key"]):
        raise SystemExit("%s exists: a registered key is never rebuilt (a new batch needs a new id)" % P["key"])
    salt = args.salt or os.urandom(16).hex()
    key_salt = os.urandom(16).hex()
    B = Builder(args.name, args.batch, salt)
    subj = Subject(D27["chart"], D27["vid"], D27["band"], D27["side"], D27["cols"], D27["dur"], D27["atlas"], D27["skin"],
                   D27["era"], D27["truth"], D27["tag"], D27["claim"])
    print("D27: truth fitted on %d notes (offset %+.3f), claim on %d (offset %+.3f)"
          % (subj.truth["fitted"], -subj.truth["a"], subj.claim["fitted"], -subj.claim["a"]))
    B.d27(subj)
    errors = [dict(chart=subj.chart, spec=F.spec_str(subj.spec), t=round(it["t"], 3), t_end=round(it["t_end"], 3), cols=it["cols"],
                   kind=it["kind"], cls=it["cls"], n_items=it["n_items"]) for it in B.d27_items]
    import review_split as RS
    split = RS.load(args.name)
    if split is None:
        raise SystemExit("no frozen split for %s (review_split.py freeze): a calibration draws only tune charts" % args.name)
    tune = {c for c, p in split["charts"].items() if p["split"] == "tune"}
    pool = exact_untouched(salt, 10, only=tune)
    charts = pick_strata(pool, salt)
    subjects = []
    kinds = list(PERTURB_KINDS)
    used = collections.Counter()
    for o in charts:
        try:
            s = Subject(o["chart"], o["vid"], o["band"], o["side"], o["cols"], o["dur"], "default", o["skin"], o["era"],
                        "simfiles/" + o["ssc_rel"], o["tag"])
        except (F.NotCached, SystemExit, KeyError) as ex:
            B.dropped.append(dict(chart=o["chart"], why="not usable: %s" % ex))
            continue
        subjects.append((o, s))
        mine = []
        for _ in range(2):
            allowed = [k for k in kinds if k not in mine and (k != "combo-stretch" or (o["fc"] and s.reads))]
            k = min(allowed, key=lambda k: (used[k], kinds.index(k)))
            used[k] += 1
            mine.append(k)
        B.perturb(s, mine, o["fc"])
        print("%-44s %-8s %-3s fc=%-5s perturb %s" % (o["chart"], o["skin"], o["band"], o["fc"], ", ".join(mine)))
    for k, (o, s) in enumerate(subjects):
        B.agree(s, n_lanes=1 if k % 2 == 0 else 0, n_counter=1 if k % 2 == 1 else 0, fc=o["fc"])
    # real holds (truth >= 1): a should-ship control per chart over the short / medium / long bins,
    # and on every other chart a must-not-ship hold written as a tap, so a reader who answers 0 to
    # every holds question is caught on both polarities
    for k, (o, s) in enumerate(subjects):
        lo, hi = HOLD_BINS[k % len(HOLD_BINS)]
        B.holds_real(s, lo, hi)
        if k % 2 == 0:
            B.hold_as_tap(s)
    # real extractor errors on these charts, for flag recall: extracted notes with no file note
    # (false positives) and file notes with nothing extracted (misses), by column within MATCH
    for o, s in subjects:
        errors += extraction_errors(s)
    # seeds: one of every kind per packet, the skins in proportion to the windows, and within a skin
    # the subjects taken in turn over their eras and bands (salted); a slot no subject of its skin
    # can fill falls back to the other skins and says so
    every = [s for _, s in subjects] + [subj]
    by_skin = collections.defaultdict(list)
    for s in B.order(every, "seed-subjects", key=lambda s: s.chart):
        by_skin[s.skin].append(s)
    for sk in by_skin:     # round-robin over (era, band) inside a skin
        strata = collections.defaultdict(list)
        for s in by_skin[sk]:
            strata[(s.era, s.band)].append(s)
        rr, keys = [], sorted(strata, key=lambda k: h(salt, "seed-stratum", *k))
        while any(strata.values()):
            for k_ in keys:
                if strata[k_]:
                    rr.append(strata[k_].pop(0))
        by_skin[sk] = rr
    turn = collections.Counter()
    seeds = []
    wins = [w for w in B.windows if w["cls"] != "seed"]
    for pk, kind, skin in seed_plan(every, wins, salt):
        want2 = kind == "lanes-positive" and pk % 2 == 0
        got, fell = None, False
        for sk in [skin] + sorted((x for x in by_skin if x != skin), key=lambda x: h(salt, "fallback", x)):
            pool_ = by_skin[sk]
            for j in range(len(pool_)):
                s = pool_[(turn[sk] + j) % len(pool_)]
                got = B.seed(s, kind, want2=want2)
                if got:
                    turn[sk] += j + 1
                    break
            if got:
                fell = sk != skin
                break
        if not got:
            B.dropped.append(dict(kind="seed " + kind, packet=pk, why="no subject has a clean window of this kind"))
            continue
        got.update(packet_k=pk, seed_kind=kind, planned_skin=skin, fallback=fell,
                   truth_polarity="n/a (counter)" if kind == "counter" else ("zero" if kind.endswith("zero") else "positive"))
        seeds.append(got)
    B.windows = [w for w in B.windows if w["cls"] != "seed"]
    packets = assign(B, seeds, key_salt)
    key = dict(batch=args.batch, name=args.name, tool="review_packet", salt=salt, key_salt=key_salt,
               flags_rules=F.rules_stamp(), d27=D27, split=dict(version=split["version"], sha256=split["sha256"]),
               seed_rule="a reader who gives any seed an answer other than its truth - UNSURE and a blank included - "
                         "is void for that packet (b1's rule, stated here before release)",
               charts=[dict(o, spec=F.spec_str(s.spec), truth_fit=s.truth["fitted"]) for o, s in subjects],
               windows=B.windows, seeds=seeds, packets=packets, dropped=B.dropped, errors=errors,
               d27_items=[{k: v for k, v in it.items() if k != "notes"} for it in B.d27_items],
               d27_subject=F.spec_str(subj.spec))
    os.makedirs(os.path.dirname(P["key"]), exist_ok=True)
    atomicio.write_json(P["key"], key, indent=0, default=float)
    if args.dry_run:
        row = dict(seq=0, files=[dict(sha256=L.sha_file(P["key"]))])
        print("DRY RUN: key written to %s, nothing registered" % P["key"])
    else:
        row = L.append("register", args.batch, [P["key"]], dict(name=args.name, windows=len(B.windows), seeds=len(seeds),
                                                                  packets=len(packets), errors=len(errors)))
    cnt = collections.Counter((w["source"], w["cls"], w["polarity"], w["qtype"]) for w in B.windows)
    print("windows %d, seeds %d, packets %d, dropped %d; key registered (ledger seq %d, sha %s)"
          % (len(B.windows), len(seeds), len(packets), len(B.dropped), row["seq"], row["files"][0]["sha256"][:12]))
    for k_, v in sorted(cnt.items()):
        print("  %-8s %-15s %-14s %-8s %d" % (k_ + (v,)))
    sc = collections.Counter((sd.get("seed_kind", "lanes"), sd["skin"], str(sd["truth"])) for sd in seeds)
    for k_, v in sorted(sc.items()):
        print("  seed %-15s %-18s truth %-10s %d" % (k_ + (v,)))
    print("  seeds by truth polarity %s; by era %s; fallbacks %d" % (
        dict(collections.Counter(sd.get("truth_polarity") for sd in seeds)),
        dict(collections.Counter(sd["era"] for sd in seeds)), sum(1 for sd in seeds if sd.get("fallback"))))
    for d in B.dropped:
        print("  dropped: %s" % json.dumps(d))
    return 0


# ---------------------------------------------------------------- a split's error set

ERRORS_CODE = ("tools/review_packet.py", "tools/review_split.py", "tools/flags.py", "tools/extract_repair.py",
               "tools/note_extract.py")


def errors_id(split, which):
    return "errors-v%d-%s" % (split["version"], which)


def population_spec(chart, p, cert):
    """A frozen split's chart as a flags subject: the spec exact_untouched gives the same chart (the
    width from its level token, the duration from its certified video, the default counter atlas)."""
    e = cert.get(p["vid"], {}) or {}
    cols = 10 if chart.split()[-1].startswith("D") else 5
    return dict(vid=p["vid"], band=p["band"], side=p["side"], cols=cols, dur=float(e.get("t") or 150), atlas="default")


def _errors_one(job):
    """(row, errors) for one chart of a split side (a worker of `errors`)."""
    c, p, sp = job
    row = dict(chart=c, group=p["group"], spec=F.spec_str(sp))
    es = []
    try:
        s = Subject(c, sp["vid"], sp["band"], sp["side"], sp["cols"], sp["dur"], sp["atlas"], p["skin"], p["era"],
                    "simfiles/" + p["ssc_rel"], E.block_tag(p["key"]), geometry=False)
    except F.NotCached as ex:
        row.update(status="no-extraction", why=str(ex).split(" (")[0])
    except (SystemExit, KeyError, ValueError) as ex:
        row.update(status="unusable", why=type(ex).__name__)
    else:
        es = extraction_errors(s)
        row.update(status="ok", fitted=s.truth["fitted"], notes=len(s.notes), errors=len(es),
                   by_kind=dict(collections.Counter(e["kind"] for e in es)))
        for e in es:
            e["group"] = p["group"]
    return row, es


def cmd_errors(args):
    """Freeze one side of the split's error set - the extraction's disagreements with the file on every
    chart of that side - and register it in the review ledger before any flags are graded on it. A
    frozen set is never rebuilt: its denominator is fixed here. Written under work/<name>-scratch/
    errors/ (a subfolder the split's scan never reads, since it names held-out charts), and it prints
    only totals: a held-out chart's name or video in a report would pin it."""
    import review_ledger as L
    import review_split as RS
    import corpus_map
    import subprocess
    split = RS.load(args.name)
    if split is None:
        raise SystemExit("no frozen split for %s" % args.name)
    bid = errors_id(split, args.split)
    if L.find("register", bid):
        raise SystemExit("%s is registered already: a frozen error set is never rebuilt" % bid)
    dirty = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "--"] + list(ERRORS_CODE),
                           capture_output=True, text=True).stdout.strip()
    if dirty and not args.dry_run:
        raise SystemExit("%s differ from HEAD: an error set is frozen only by committed code" % ", ".join(ERRORS_CODE))
    commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    cert = corpus_map.certification()
    charts = sorted(c for c, p in split["charts"].items() if p["split"] == args.split)
    jobs = [(c, split["charts"][c], population_spec(c, split["charts"][c], cert)) for c in charts]
    if args.workers > 1:
        import multiprocessing
        with multiprocessing.Pool(min(args.workers, 4)) as pool:
            got = pool.map(_errors_one, jobs, chunksize=1)          # in chart order, whoever computed it
    else:
        got = [_errors_one(j) for j in jobs]
    rows = [r for r, _ in got]
    errors = [e for _, es in got for e in es]
    st = collections.Counter(r["status"] for r in rows)
    obj = dict(what="the extraction-vs-file disagreements on every %s chart of split v%d, frozen before any flags "
                    "are graded on them: the denominator of every held-out flag recall on this side" % (args.split, split["version"]),
               id=bid, name=args.name, split=dict(version=split["version"], sha256=split["sha256"], side=args.split),
               definition="review_packet.extraction_errors: an extracted note with no file head within %.3f s in its "
                          "column (extractor-extra); a file head with no extracted note within %.3f s in its column, "
                          "inside the extraction's span +-1 s (extractor-miss)" % (MATCH, MATCH),
               tool=dict(commit=commit, files=list(ERRORS_CODE)), charts=rows, errors=errors,
               totals=dict(charts=len(rows), status=dict(st), errors=len(errors),
                           by_kind=dict(collections.Counter(e["kind"] for e in errors))))
    d = os.path.join(ROOT, "work", args.name + "-scratch", "errors")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, ("dry-" if args.dry_run else "") + bid + ".json")
    atomicio.write_json(out, obj, indent=0, newline="\n")
    print("%s: %d charts (%s); %d errors (%s)" % (bid, len(rows), ", ".join("%s %d" % kv for kv in sorted(st.items())),
                                                 len(errors), ", ".join("%s %d" % kv for kv in sorted(obj["totals"]["by_kind"].items()))))
    if args.dry_run:
        print("DRY RUN: written to %s, nothing registered" % os.path.relpath(out, ROOT))
        return 0
    row = L.append("register", bid, [out], dict(name=args.name, what="a split side's error set, frozen before any grade",
                                                split_sha256=split["sha256"], side=args.split, commit=commit,
                                                **obj["totals"]))
    print("registered as review ledger seq %d (sha %s)" % (row["seq"], row["files"][0]["sha256"][:12]))
    return 0


def load_errors(eid):
    """A registered error set, checked against the hash its registration recorded."""
    import review_ledger as L
    reg = L.find("register", eid)
    if not reg:
        raise SystemExit("no error set %s is registered (review_packet.py errors)" % eid)
    f = reg[-1]["files"][0]
    p = os.path.join(ROOT, *f["path"].split("/"))
    if L.sha_file(p) != f["sha256"]:
        raise SystemExit("%s does not hash to its registration (seq %d): refusing" % (p, reg[-1]["seq"]))
    return json.load(open(p, encoding="utf-8")), p


# ---------------------------------------------------------------- score

def cp_lower(k, n, alpha=0.05):
    """One-sided Clopper-Pearson lower bound on a proportion (k successes of n)."""
    if n == 0:
        return 0.0
    if k == 0:
        return 0.0
    from scipy.stats import beta
    return float(beta.ppf(alpha, k, n - k + 1))


def parse_answer(qtype, s, n_lanes):
    s = (s or "").strip().upper()
    if not s or s.startswith("UNSURE"):
        return None
    try:
        vals = [int(x.strip()) for x in s.replace(" ", "").split(",")]
    except ValueError:
        return None
    if qtype == "lanes" and len(vals) != n_lanes:
        return None
    if qtype == "holds" and len(vals) != 1:
        return None
    if qtype == "counter" and len(vals) != 2:
        return None
    return vals


def cmd_score(args):
    import review_ledger as L
    P = paths(args.name, args.batch)
    key = json.load(open(P["key"], encoding="utf-8"))
    reg = L.find("register", args.batch)
    if not reg or reg[-1]["files"][0]["sha256"] != L.sha_file(P["key"]):
        raise SystemExit("the key does not match the one registered in the review ledger: refusing to score")
    ans = json.load(open(args.answers, encoding="utf-8"))
    by_wid = {w["wid"]: w for w in key["windows"] + key["seeds"]}
    pk_dir = {pk["id"]: os.path.normcase(os.path.realpath(os.path.join(P["packets"], pk["id"]))) for pk in key["packets"]}
    items = {(pk["id"], it["item"]): (pk, it) for pk in key["packets"] for it in pk["items"]}
    readers = collections.defaultdict(list)
    audit = []
    for a in ans["answers"]:
        pid = a["packet"]
        res = a.get("result") or {}
        opened = res.get("files_opened") or []
        outside = [f for f in opened if not os.path.normcase(os.path.realpath(f)).startswith(pk_dir.get(pid, "?") + os.sep)
                   and os.path.normcase(os.path.realpath(f)) != pk_dir.get(pid)]
        if outside:
            audit.append(dict(packet=pid, reader=a.get("reader"), outside=outside))
        got = {x["item"]: x.get("answer") for x in res.get("answers") or []}
        readers[pid].append(dict(reader=a.get("reader"), got=got, outside=outside))
    # seeds: a reader who misses one is void for that packet
    valid = collections.defaultdict(list)
    seed_log = []
    for pid, rs in readers.items():
        pk = next(p for p in key["packets"] if p["id"] == pid)
        for r in rs:
            ok, miss = True, []
            for it in pk["items"]:
                w = by_wid[it["wid"]]
                if w["cls"] != "seed":
                    continue
                v = parse_answer(w["qtype"], r["got"].get(it["item"]), len(w["lanes"] or []))
                if v != w["truth"]:
                    ok = False
                    miss.append(dict(item=it["item"], wid=w["wid"], said=r["got"].get(it["item"]), truth=w["truth"]))
            seed_log.append(dict(packet=pid, reader=r["reader"], valid=ok and not r["outside"], seed_misses=miss,
                                 read_outside=bool(r["outside"])))
            if ok and not r["outside"]:
                valid[pid].append(r)
    batch_void = bool(audit)
    # per window and view: the two readers of that view's packet, agreed or unsure
    per = collections.defaultdict(dict)
    for pk in key["packets"]:
        for it in pk["items"]:
            w = by_wid[it["wid"]]
            if w["cls"] == "seed":
                continue
            vs = [parse_answer(w["qtype"], r["got"].get(it["item"]), len(w["lanes"] or [])) for r in valid.get(pk["id"], [])]
            n_valid = len(vs)
            cons = vs[0] if n_valid == 2 and vs[0] is not None and vs[0] == vs[1] else None
            per[w["wid"]][pk["view"]] = dict(answers=vs, consensus=cons, n_valid=n_valid)
    rows = []
    for w in key["windows"]:
        if w.get("disputed"):
            continue
        pv = per.get(w["wid"], {})
        c1, c2 = (pv.get(1) or {}).get("consensus"), (pv.get(2) or {}).get("consensus")
        cross = c1 if c1 is not None and c1 == c2 else None
        truth = w["truth"]
        if w["qtype"] == "counter":
            claim_ok = lambda a: a is not None and (a[1] - a[0]) == w["claim_delta"]
            truth_ok = lambda a: a is not None and a == truth
            conf = lambda a: a is not None and (a[1] - a[0]) == w["claim_delta"] and (truth[1] - truth[0]) != w["claim_delta"]
        else:
            truth_ok = lambda a: a is not None and a == truth
            conf = lambda a: a is not None and a == w["claim"] and w["claim"] != truth
        singles = [a for v in (1, 2) for a in ((pv.get(v) or {}).get("answers") or [])]
        rows.append(dict(wid=w["wid"], cls=w["cls"], skin=w["skin"], source=w["source"], polarity=w["polarity"], qtype=w["qtype"],
                         evidence=w.get("evidence"),
                         discriminating=w["discriminating"], view1=c1, view2=c2, cross=cross, truth=truth,
                         claim=w.get("claim") if w["qtype"] != "counter" else w.get("claim_delta"),
                         cross_correct=truth_ok(cross) if cross is not None else None,
                         cross_false_confirm=conf(cross) if cross is not None else None,
                         same_view=[dict(view=v, consensus=(pv.get(v) or {}).get("consensus"),
                                         correct=truth_ok((pv.get(v) or {}).get("consensus")) if (pv.get(v) or {}).get("consensus") is not None else None)
                                    for v in (1, 2)],
                         single=[dict(answer=a, correct=truth_ok(a)) for a in singles]))

    def stats(rs):
        n = len(rs)
        cm = [r for r in rs if r["cross"] is not None]
        k = sum(1 for r in cm if r["cross_correct"])
        sv = [s for r in rs for s in r["same_view"] if s["consensus"] is not None]
        sk = sum(1 for s in sv if s["correct"])
        sg = [s for r in rs for s in r["single"] if s["answer"] is not None]
        gk = sum(1 for s in sg if s["correct"])
        sgc = [s for r in cm for s in r["single"] if s["answer"] is not None]
        mns = [r for r in rs if r["polarity"] == "must-not-ship"]
        fcf = sum(1 for r in mns if r["cross_false_confirm"])
        # a must-not-ship window whose truth is all zero cannot tell a reader who sees the claim is wrong
        # from one who answers 0 to everything: its "no false confirm" is reported apart
        zero = lambda r: r["qtype"] != "counter" and all(v == 0 for v in r["truth"])
        mns_c = [r for r in mns if r["cross"] is not None]
        return dict(windows=n, committed=len(cm), coverage=round(len(cm) / n, 3) if n else None, correct=k,
                    accuracy=round(k / len(cm), 3) if cm else None, cp95_lower=round(cp_lower(k, len(cm)), 4),
                    same_view=dict(committed=len(sv), correct=sk, accuracy=round(sk / len(sv), 3) if sv else None),
                    single_reader=dict(answered=len(sg), correct=gk, accuracy=round(gk / len(sg), 3) if sg else None,
                                       on_committed_windows=len(sgc),
                                       correct_on_committed_windows=sum(1 for s in sgc if s["correct"])),
                    must_not_ship=len(mns), must_not_ship_committed=len(mns_c),
                    must_not_ship_committed_zero_truth=sum(1 for r in mns_c if zero(r)),
                    false_confirms=fcf,
                    false_confirms_nonzero_truth=sum(1 for r in mns_c if not zero(r) and r["cross_false_confirm"]),
                    clears=bool(cm) and len(cm) >= 149 and k == len(cm) and cp_lower(k, len(cm)) >= 0.98
                    and len(cm) / n >= 0.70 and fcf == 0 and len(mns) >= 149)
    by_cls = collections.defaultdict(list)
    by_cls_skin = collections.defaultdict(list)
    by_ev = collections.defaultdict(list)
    by_q = collections.defaultdict(list)
    for r in rows:
        by_cls[r["cls"]].append(r)
        by_cls_skin["%s | %s" % (r["cls"], r["skin"])].append(r)
        by_ev[r["evidence"]].append(r)
        by_q[r["qtype"]].append(r)
    report = dict(batch=args.batch, name=args.name, key_sha256=L.sha_file(P["key"]), answers_sha256=L.sha_file(args.answers),
                  batch_void=batch_void, audit=audit, readers=seed_log,
                  disputed=[dict(wid=w["wid"], why=w["disputed"]) for w in key["windows"] if w.get("disputed")],
                  per_class={k: stats(v) for k, v in sorted(by_cls.items())},
                  per_class_skin={k: stats(v) for k, v in sorted(by_cls_skin.items())},
                  per_evidence={k: stats(v) for k, v in sorted(by_ev.items())},
                  per_question={k: stats(v) for k, v in sorted(by_q.items())},
                  overall=stats(rows), windows=rows,
                  rule="a class auto-resolves only with >= 149 committed answers and zero errors (one-sided 95% "
                       "Clopper-Pearson lower bound >= 0.98), >= 70% coverage and zero false confirms on >= 149 "
                       "must-not-ship windows, within each skin; nothing here resolves anything")
    out = args.out or os.path.join(P["scratch"], "score.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    atomicio.write_json(out, report, indent=1, newline="\n")     # LF: a committed report's blob is its bytes
    L.append("score", args.batch, [out, args.answers], dict(void=batch_void, overall=report["overall"]))
    print("batch %s: %s; %d windows scored, %d disputed" % (args.batch, "VOID (a reader read outside its packet)" if batch_void else "valid",
                                                            len(rows), len(report["disputed"])))
    for r in seed_log:
        print("  reader %s of %s: %s%s" % (r["reader"], r["packet"], "valid" if r["valid"] else "VOID",
                                          "" if r["valid"] else " (%s)" % ("read outside" if r["read_outside"] else "missed %d seed(s)" % len(r["seed_misses"]))))
    for k, s in report["per_class"].items():
        print("  %-15s windows %2d committed %2d (%.0f%%) correct %2d  cp95 %.3f  false confirms %d/%d  single-reader acc %s"
              % (k, s["windows"], s["committed"], 100 * (s["coverage"] or 0), s["correct"], s["cp95_lower"], s["false_confirms"],
                 s["must_not_ship"], s["single_reader"]["accuracy"]))
    return 0


# ---------------------------------------------------------------- flag recall

def recall_inputs(errs, flags_dir, stamp):
    """Every subject's flags file, read and checked before anything is graded: it exists (a subject
    flags.py refused holds its refusal record, written by `flags.py run --out`), it is the subject it
    is filed under, and the rules that made it are the rules this checkout stamps - a flags file from
    other rules (another revision, other thresholds) is not what a look would register. Returns
    ({spec: (path, flags object)}, [problems])."""
    got, problems = {}, []
    for spec in sorted(errs):
        fp = os.path.join(flags_dir, spec.replace(":", "_") + ".json")
        if not os.path.exists(fp):
            problems.append("%s: no flags file %s (run flags.py run --out for every subject; one it refuses "
                            "leaves a refusal record, which scores its errors as missed)" % (spec, fp))
            continue
        fo = json.load(open(fp, encoding="utf-8"))
        want = F.spec_str(F.spec_parse(spec))
        if fo.get("subject") != want:
            problems.append("%s: %s holds subject %r" % (spec, fp, fo.get("subject")))
        elif fo.get("rules") != stamp:
            problems.append("%s: made by flags rules %s, and this checkout's rules are %s: re-run flags.py"
                            % (spec, fo.get("rules"), stamp))
        else:
            got[spec] = (fp, fo)
    return got, problems


def cmd_recall(args):
    import review_split as RS
    import review_ledger as L
    if bool(args.batch) == bool(args.errors):
        raise SystemExit("recall grades one error list: a calibration batch's (--batch) or a split's frozen set (--errors)")
    split = RS.load(args.name)
    if split is None:
        raise SystemExit("no frozen split for %s (review_split.py freeze): recall is labelled by it" % args.name)
    if args.errors:
        eset, epath = load_errors(args.errors)
        if eset["split"]["sha256"] != split["sha256"]:
            raise SystemExit("%s was frozen on split v%d, and the current split is v%d" % (
                args.errors, eset["split"]["version"], split["version"]))
        key, label = dict(errors=eset["errors"]), args.errors
    else:
        key, epath, label = json.load(open(paths(args.name, args.batch)["key"], encoding="utf-8")), None, args.batch
    P = paths(args.name, label)
    # a held-out group named since the freeze (review_split.py check) and voided in the ledger
    # (review_split.py drop) is out of every held-out grade from then on, errors and all
    rows_, _ = L.read_rows()
    voided = RS.dropped_groups(split, rows_)
    held_group = lambda c: split["charts"].get(c, {}).get("group") if RS.split_of(split, c) != "tune" else None   # noqa: E731
    gone = [e for e in key["errors"] if held_group(e["chart"]) in voided]
    key = dict(key, errors=[e for e in key["errors"] if held_group(e["chart"]) not in voided])
    side = {e["chart"]: RS.split_of(split, e["chart"]) for e in key["errors"]}
    held = sorted({s for s in side.values() if s != "tune"})
    if held:
        if not args.look or held != [args.look]:
            raise SystemExit("errors on %s charts: a held-out grade is one --look at one split (%s), logged and capped"
                             % ("/".join(held), "/".join(held)))
    elif args.look:
        raise SystemExit("every error here is on a tune chart: there is nothing held out to look at")
    errs = collections.defaultdict(list)
    for e in key["errors"]:
        errs[e["spec"]].append(e)
    stamp = F.rules_stamp()
    # Everything a grade reads is checked BEFORE a look is logged: a look is spent the moment its
    # row exists, so a missing file or another revision's file must refuse while nothing is spent.
    fos, problems = recall_inputs(errs, args.flags, stamp)
    if problems:
        raise SystemExit("recall refused, nothing graded%s:\n  %s" % (
            " and no look logged" if held else "", "\n  ".join(problems)))
    look = None
    if held:
        look = RS.look(split, args.look, stamp, label, args.purpose or "recall at %.2f" % args.budget,
                       files=([epath] if epath else []) + [fp for fp, _ in fos.values()])
        print("held-out look: %s, review ledger seq %d (%d of %d)" % (args.look, look["seq"], look["data"]["n"], look["data"]["cap"]))
    res = dict(budget=args.budget, charts=[], classes={}, flags_rules=stamp, errors_from=label,
               split=dict(version=split["version"], sha256=split["sha256"],
                          errors_by_split=dict(collections.Counter(side[e["chart"]] for e in key["errors"]))),
               voided=dict(groups=sorted({held_group(e["chart"]) for e in gone}), errors=len(gone)),
               in_sample=not held, look_seq=look["seq"] if look else None,
               label=("IN-SAMPLE (tune): every error is on a tune-only chart; a figure to revise against, never a "
                      "baseline a held-out number is compared with") if not held else
                     ("HELD-OUT (%s), review ledger look seq %d" % (held[0], look["seq"])))
    tot = collections.Counter()
    per_cls_hit = collections.Counter()
    refused = collections.Counter()
    within = lambda e, ws: any(w["t0"] - 0.05 <= e["t"] <= w["t1"] + 0.05 for w in ws)   # noqa: E731
    for spec, es in sorted(errs.items()):
        fp, fo = fos[spec]
        if fo.get("refused"):
            # the flags could not look at this chart: its errors stay in the denominator, missed by the
            # flags and by both baselines alike (they read the same extraction, which is not there)
            row = dict(spec=spec, errors=len(es), flagged=0, density=0, confidence=0, refused=fo["refused"],
                       by_kind={k: dict(n=sum(1 for e in es if e["kind"] == k), flagged=0, density=0, confidence=0)
                                for k in sorted({e["kind"] for e in es})})
            refused.update(charts=1, errors=len(es))
        else:
            span = fo["span"]
            sel = F.select(fo["flags"], span, args.budget)
            dens = F.select(fo["baselines"]["density"], span, args.budget)
            conf = F.select(fo["baselines"]["confidence"], span, args.budget)
            row = dict(spec=spec, errors=len(es), flagged=sum(1 for e in es if within(e, sel)),
                       density=sum(1 for e in es if within(e, dens)), confidence=sum(1 for e in es if within(e, conf)),
                       by_kind={})
            for kind in sorted({e["kind"] for e in es}):
                ek = [e for e in es if e["kind"] == kind]
                row["by_kind"][kind] = dict(n=len(ek), flagged=sum(1 for e in ek if within(e, sel)),
                                            density=sum(1 for e in ek if within(e, dens)),
                                            confidence=sum(1 for e in ek if within(e, conf)))
            for cls in F.CLASSES:
                alone = F.select([f for f in fo["flags"] if f["cls"] == cls], span, args.budget)
                per_cls_hit[cls] += sum(1 for e in es if within(e, alone))
        res["charts"].append(row)
        tot.update(errors=len(es), flagged=row["flagged"], density=row["density"], confidence=row["confidence"])
    res["total"] = dict(tot)
    res["refused"] = dict(charts=refused["charts"], errors=refused["errors"])
    res["recall"] = {k: round(tot[k] / tot["errors"], 3) for k in ("flagged", "density", "confidence")} if tot["errors"] else {}
    res["class_alone_recall"] = {c: round(per_cls_hit[c] / tot["errors"], 3) for c in F.CLASSES} if tot["errors"] else {}
    out = args.out or os.path.join(P["scratch"], "recall-%02d.json" % int(round(100 * args.budget)))
    atomicio.write_json(out, res, indent=1)
    print("%s\nerror recall at %.0f%% of each chart's note span: flags %s, density %s, confidence %s (%d errors; "
          "%d of them on %d chart(s) the flags refused, counted as missed)"
          % (res["label"], 100 * args.budget, res["recall"].get("flagged"), res["recall"].get("density"),
             res["recall"].get("confidence"), tot["errors"], refused["errors"], refused["charts"]))
    if res["voided"]["errors"]:
        print("  %d error(s) on %d held-out group(s) voided since the freeze, out of this grade" % (
            res["voided"]["errors"], len(res["voided"]["groups"])))
    print("  each class alone: %s" % ", ".join("%s %.3f" % kv for kv in res["class_alone_recall"].items()))
    kinds = collections.Counter()
    for r in res["charts"]:
        for k, v in r["by_kind"].items():
            kinds.update({(k, "n"): v["n"], (k, "flagged"): v["flagged"], (k, "density"): v["density"],
                          (k, "confidence"): v["confidence"]})
    for k in sorted({k for k, _ in kinds}):
        print("  %-16s n %5d  flags %5d  density %5d  confidence %5d" % (
            k, kinds[(k, "n")], kinds[(k, "flagged")], kinds[(k, "density")], kinds[(k, "confidence")]))
    if held:
        # a held-out chart's row names its video: it stays in the output file, never on a console a
        # report might be copied from
        print("  per-chart rows: %s (held-out; keep out of reports)" % os.path.relpath(out, ROOT))
        return 0
    for r in res["charts"]:
        print("  %-38s errors %4d  flags %4d  density %4d  confidence %4d  %s%s" % (
            r["spec"], r["errors"], r["flagged"], r["density"], r["confidence"],
            " ".join("%s %d/%d/%d/%d" % (k, v["n"], v["flagged"], v["density"], v["confidence"]) for k, v in r["by_kind"].items()),
            ("  REFUSED: %s" % r["refused"]) if r.get("refused") else ""))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="flags-1")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--batch", required=True)
    b.add_argument("--salt")
    b.add_argument("--dry-run", action="store_true")
    r = sub.add_parser("render")
    r.add_argument("--batch", required=True)
    r.add_argument("--vid", required=True)
    j = sub.add_parser("jobs")
    j.add_argument("--batch", required=True)
    j.add_argument("--out", required=True)
    p = sub.add_parser("pack")
    p.add_argument("--batch", required=True)
    s = sub.add_parser("score")
    s.add_argument("--batch", required=True)
    s.add_argument("--answers", required=True)
    s.add_argument("--out")
    c = sub.add_parser("recall")
    c.add_argument("--batch")
    c.add_argument("--errors", help="a registered error set (review_packet.py errors), e.g. errors-v1-validate")
    c.add_argument("--flags", required=True)
    c.add_argument("--budget", type=float, default=0.10)
    c.add_argument("--out")
    c.add_argument("--look", choices=("validate", "sealed"))
    c.add_argument("--purpose")
    e = sub.add_parser("errors")
    e.add_argument("--split", required=True, choices=("tune", "validate", "sealed"))
    e.add_argument("--dry-run", action="store_true")
    e.add_argument("--workers", type=int, default=1, help="processes (at most 4); the set is the same for any count")
    for x in (b, r, j, p, s, c, e):
        x.add_argument("--name", default=argparse.SUPPRESS)
    a = ap.parse_args()
    return dict(build=cmd_build, render=cmd_render, jobs=cmd_jobs, pack=cmd_pack, score=cmd_score, recall=cmd_recall,
                errors=cmd_errors)[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
