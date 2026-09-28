# The synthetic render sandbox (loop bucket #7): draw a KNOWN chart into real frames of the video it
# was certified on, and read the render back through the extractor, so that what no count can
# certify - where a hold's tail is, which column a jump arrow is in, whether a dense stretch was read
# note for note - gets a truth that is exact by construction.
#
# WHAT A RENDER IS. The video's own frames, with the chart's own objects taken out and synthetic ones
# drawn in their place:
#   - the BACKGROUND is the real frame. Every pixel the chart's own notes, hold bodies, tail caps and
#     receptor flashes cover in that frame (by the position model below, with a margin) is replaced
#     by the same pixel in the nearest frames before and after in which nothing of the chart covers
#     it, interpolated in time. Everything else - the BGA, the judgement words, the combo counter,
#     the song-select and result screens outside the chart - is the real pixel, untouched.
#   - the SPRITES are harvested from the same video: each column's note, the hold body (scrolling and
#     held), the tail end, and the receptor's response to a hit, a held hold and a release, each as a
#     per-pixel affine appearance C = P + g * B solved by least squares over real instances against
#     the cleaned background B (g = 0 opaque, g = 1 no effect, P alone additive light). Instances are
#     cut where the real sprite pass found the note, so the render inherits the video's own offsets.
#   - the POSITIONS follow the .ssc's own timing and visual model, as StepMania draws it: the song
#     beat from BPMS/STOPS/DELAYS/WARPS (the converter's arithmetic), the displayed beat from SCROLLS,
#     the SPEEDS multiplier tweened in time, and one pixels-per-displayed-beat and one clock offset
#     fitted to the real sprite pass's peaks - the scroll speed measured from real footage. A note's
#     centre sits on the receptor's at its chart time.
#
# WHAT IT READS BACK THROUGH. The render is handed to note_extract.sprite_frames as its video (a
# VideoCapture stand-in that serves rendered frames, with the real capture's own timestamps), and the
# pass it produces goes through the extractor's post-decode step AS THIS TREE HAS IT. This branch
# predates merge round 1, so that is the pre-merge production path: note_extract._read itself, with
# only its decode swapped for the render (and its one shared-cache write, receptors.save_scan, stubbed
# out). bucket #5's post_decode() has been on main since 94b24bc, with two rules the baseline below
# never ran; a tree that has it would not reproduce the baseline on the real side, so read_path()
# refuses to render or register on one. Every revision of this plan (r1, r2, r3) reads back through
# the pre-merge path; the branch does not take main until the sandbox is done with the baseline.
#
# WHAT IT IS GRADED AGAINST. Per chart, F1 at 45 ms under the extraction's own alignment (the same
# arithmetic bucket #5's bench scores its records with), against the real F1 of the same chart from
# the bench's baseline records (key 21672f3b79026df3: the original extractor, which is main's). The
# sim-to-real gate is pre-registered in sources/sandbox/plan-<v>.json before any render is graded:
# Spearman >= 0.7 between render F1 and real F1 on held-out songs, and the mix of error classes
# (tail caps, seen twice, >45 ms) within a fixed tolerance. Synthetic numbers never enter a ship, a
# certification or a credit: they are reported in a column of their own and nothing reads them back.
#
# Sprites and backgrounds come from dev videos only, where "dev" is read as bucket #5's TUNE split:
# every chart here, the sandbox's own holdout included, is a tune chart, and each is drawn into its
# own video with sprites harvested from that video. (The bucket's guard 1 says "dev videos"; that
# this means bucket #5's tune split, and not the sandbox's own dev half, is a reading the
# orchestrator is asked to confirm - under the other reading a holdout chart could take neither its
# backgrounds nor its sprites from its own video.) The sandbox's dev/holdout split is a second split
# INSIDE tune.
#
# THE HOLDOUT IS KEPT APART (plan v2). A component goes to dev whatever its hash says when any of
# its charts is named in the docs or the code (bucket #5's flag, and the same scan re-run at the
# freeze), is one of bucket #5's sentinels, shares a title family, video or song file with one of
# its canaries, or was read by sandbox development (TOUCHED below). Holdout records are never
# printed chart by chart: the look and the holdout report give aggregates only. A holdout record
# counts only if its real side reproduced the bench record (real_same_as_bench).
#
#   python -X utf8 -B tools/render_sim.py plan [--version v1|v2] [--dry-run]
#   python -X utf8 -B tools/render_sim.py render --rev r1 --chart "<chart>"
#   python -X utf8 -B tools/render_sim.py jobs --rev r1 --set dev|holdout --out <jobs.jsonl>
#   python -X utf8 -B tools/render_sim.py candidate --rev r2 --files F.. [--stamp-module M] [--note N]
#   python -X utf8 -B tools/render_sim.py register --rev r1
#   python -X utf8 -B tools/render_sim.py report --rev r1 --set dev [--json F]
#   python -X utf8 -B tools/render_sim.py look --rev r1 [--drift-scores-zero]   (the held-out look: logged, capped)
#   python -X utf8 -B tools/render_sim.py chain
import argparse
import bisect
import collections
import gzip
import hashlib
import json
import math
import os
import pickle
import re
import subprocess
import sys
import time
import unicodedata

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

import cv2            # noqa: E402
import numpy as np    # noqa: E402

import atomicio as A         # noqa: E402
import edit_notes            # noqa: E402
import extract_repair as X   # noqa: E402  (puts piu-annotate on the path; refuses a converter without the lattice)
import guards as G           # noqa: E402
import note_extract as NX    # noqa: E402
import receptors as R        # noqa: E402
import sprites as S          # noqa: E402
from cachekey import code_stamp  # noqa: E402
from piu_annotate.formats.sscfile import StepchartSSC  # noqa: E402
from piu_annotate.formats.ssc_to_chartstruct import BeatToLines, BeatToValueDict  # noqa: E402

SANDBOX = os.path.join(ROOT, "work", "sandbox")
PLAN_DIR = os.path.join(ROOT, "sources", "sandbox")
RUNS = os.path.join(PLAN_DIR, "runs.jsonl")
BENCH_MANIFEST = "sources/benchmark/manifest-v1.json"
BENCH_REF = "loops/bench-1"          # the branch bucket #5's manifest v1 was frozen on (the plans record it)
# Where bucket #5's frozen files are read from when this tree does not hold them, in order. Merge round
# 1 took bucket #5 into main (94b24bc) and deleted loops/bench-1; this branch predates the merge and
# must not take it (main's note_extract runs post_decode, so the real side would stop reproducing the
# baseline). Every file read this way is checked against the sha256 it was frozen at.
BENCH_REFS = (BENCH_REF, "main")
BENCH_SHA = "a887d2be48da9f1b03b32157ff88def7f6ebf14c1ebe566e34c417b2d6a9d26e"
BASELINE_KEY = "21672f3b79026df3"    # bench records of the original extractor (= main's _read)
TOL = 0.045

LOOK = 60             # frames: the background's next clear frame is looked for LOOK to 2*LOOK ahead
MARGIN = 6            # px around every real object the background removes, plus the model's p95 error
REAL_REACH = 80       # px: a real pass peak this close to a note the model places is that note, removed too
# The receptor's response to a hit, measured on the real scans of dev charts (the flash level around
# isolated taps): it rises 2-4 frames after the hit, holds a plateau to about +16, drops, bumps again
# around +20..+26 and is back at rest by about +30. The window covers all of it.
EV_TAP = (-6, 32)     # frames around a judged note's hit the receptor response is modelled over
EV_TAIL = (-2, 32)    # and around a release
TRACK_OWN = 38        # frames: a harvested response has no other event in its column this close
TRACK_NEXT = (6, 20)  # nor one in a neighbouring column from 6 frames before to 20 after (spill)
CAP_TRACK = 12        # response tracks kept per (kind, panel)
MIN_TRACKS = 4        # fewer than this and the panel falls back to every panel's tracks
CAP_NOTE = 60         # instances kept per (column, field band, beat phase) for a note
MIN_NOTE = 12         # fewer than this and the note model falls back (any phase, then any band)
# Where in the field a note is changes how it reads: on the dev charts' real passes a note's best
# correlation drops from 0.83-0.94 near the receptor and at the bottom to 0.49-0.81 in the rows
# where the judgement word and the combo are drawn over it. And a note's picture can move with the
# beat (Set Me Up S14: median correlation 0.67-0.92 by eighth of a beat). So the note is modelled
# per band of the field and per quarter beat.
NOTE_BANDS = (60, 210)  # box-top strip rows splitting the field into near / middle / far
PHASES = 4            # beat-phase bins
BODY_SLAB = 12        # rows of hold body per harvested instance
CAP_BODY = 160        # instances kept per column and state for a hold body, and for a tail end


def die(msg, code=2):
    print("render_sim: " + msg, file=sys.stderr)
    sys.exit(code)


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=repr)


def digest(obj, n=64):
    return hashlib.sha256(canon(obj).encode("utf-8")).hexdigest()[:n]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_gz_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    A.write_bytes(path, gzip.compress(canon(obj).encode("utf-8"), mtime=0))


def read_gz_json(path):
    try:
        with open(path, "rb") as f:
            return json.loads(gzip.decompress(f.read()).decode("utf-8"))
    except (OSError, ValueError, EOFError):
        return None


def chart_id(chart):
    return hashlib.sha1(chart.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- bucket #5's manifest (read-only)

def bench_file(rel, what):
    """One of bucket #5's frozen files: from this tree, else from the first of BENCH_REFS that has it.
    The caller checks it against the sha256 it was frozen at."""
    path = os.path.join(ROOT, *rel.split("/"))
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    for ref in BENCH_REFS:
        r = subprocess.run(["git", "show", "%s:%s" % (ref, rel)], cwd=ROOT, capture_output=True)
        if r.returncode == 0:
            return json.loads(r.stdout.decode("utf-8"))
    die("bucket #5's %s is neither in this tree nor on %s" % (what, " or ".join(BENCH_REFS)))


def bench_manifest():
    """Bucket #5's frozen manifest v1 (bench_file), checked against the sha256 it was frozen at, exactly
    as bench.py checks it."""
    m = bench_file(BENCH_MANIFEST, "manifest")
    body = dict(m)
    body.pop("sha256", None)
    if digest(body) != m.get("sha256") or m.get("sha256") != BENCH_SHA:
        die("bucket #5's manifest v1 does not hash to %s" % BENCH_SHA[:16])
    return m


def baseline_record(chart):
    return read_gz_json(os.path.join(ROOT, "work", "bench", "replay", BASELINE_KEY, chart_id(chart) + ".json.gz"))


# ---------------------------------------------------------------- the .ssc's timing and visual model

def _bvd(sc, key):
    return BeatToValueDict.from_string((sc.get(key) or "").strip().rstrip(";"))


class Timing:
    """The song beat at a chart time (the converter's arithmetic: BPMS, STOPS and DELAYS pause after
    their beat, a WARP advances the beat without time), the displayed beat (SCROLLS) and the SPEEDS
    multiplier (StepMania's GetDisplayedSpeedPercent: tweened in time from the prior ratio)."""

    def __init__(self, sc):
        bpms, stops, delays, warps = _bvd(sc, "BPMS"), _bvd(sc, "STOPS"), _bvd(sc, "DELAYS"), _bvd(sc, "WARPS")
        self.warps = warps
        beats = set([0.0]) | set(bpms) | set(stops) | set(delays)
        for s, l in warps.items():
            beats |= {s, s + l}
        beats = sorted(b for b in beats if b >= 0)
        in_warp = lambda b: warps.beat_in_any_range(b, inclusive_end=False)  # noqa: E731
        bpm = bpms.get(0.0, next(iter(sorted(bpms.items())))[1] if bpms else 120.0)
        self.bpm0 = bpm
        pb, pt, t = [], [], 0.0
        for k, b in enumerate(beats):
            bpm = bpms.get(b, bpm)
            nb = beats[k + 1] if k + 1 < len(beats) else b + 1.0
            pb.append(b)
            pt.append(t)
            if not in_warp(b):
                pause = stops.get(b, 0.0) + delays.get(b, 0.0)
                if pause > 0:
                    pb.append(b)
                    pt.append(t + pause)
                    t += pause
                t += (nb - b) * 60.0 / bpm
        self.bpm_last = bpm
        pb.append(beats[-1] + 1.0)
        pt.append(t)
        pb.append(pb[-1] + 1e5 * bpm / 60.0)
        pt.append(pt[-1] + 1e5)
        self.PB, self.PT = np.array(pb, dtype=float), np.array(pt, dtype=float)
        sc_ = sorted(_bvd(sc, "SCROLLS").items())
        if not sc_ or sc_[0][0] > 0:
            sc_ = [(0.0, 1.0)] + sc_
        self.SB = np.array([b for b, _ in sc_], dtype=float)
        self.SR = np.array([r for _, r in sc_], dtype=float)
        dc = [0.0]
        for k in range(1, len(self.SB)):
            dc.append(dc[-1] + (self.SB[k] - self.SB[k - 1]) * self.SR[k - 1])
        self.DC = np.array(dc, dtype=float)
        sp = []
        for item in (sc.get("SPEEDS") or "").strip().rstrip(";").split(","):
            parts = [p.strip() for p in item.split("=")]
            if len(parts) >= 2 and parts[0]:
                sp.append((float(parts[0]), float(parts[1]), float(parts[2]) if len(parts) > 2 and parts[2] else 0.0,
                           int(float(parts[3])) if len(parts) > 3 and parts[3] else 0))
        sp.sort()
        self.speeds = []
        for b, r, d, u in sp:
            st = self.time_of_beat(b)
            en = st + d if u == 1 else self.time_of_beat(b + d)
            self.speeds.append((b, r, d, st, en))

    def time_of_beat(self, b):
        """The time the song reaches beat b (the first arrival, before a stop there)."""
        b = float(b)
        if b <= self.PB[0]:
            return float(self.PT[0] + (b - self.PB[0]) * 60.0 / self.bpm0)
        j = int(np.searchsorted(self.PB, b, side="left"))
        if j < len(self.PB) and self.PB[j] == b:
            return float(self.PT[j])
        b0, b1, t0, t1 = self.PB[j - 1], self.PB[j], self.PT[j - 1], self.PT[j]
        return float(t0 + (b - b0) / (b1 - b0) * (t1 - t0))

    def beat_of_time(self, t):
        t = np.asarray(t, dtype=float)
        idx = np.clip(np.searchsorted(self.PT, t, side="right") - 1, 0, len(self.PT) - 2)
        t0, t1 = self.PT[idx], self.PT[idx + 1]
        b0, b1 = self.PB[idx], self.PB[idx + 1]
        span = np.where(t1 > t0, t1 - t0, 1.0)
        out = b0 + np.clip((t - t0) / span, 0.0, 1.0) * (b1 - b0)
        return np.where(t < self.PT[0], (t - self.PT[0]) * self.bpm0 / 60.0 + self.PB[0], out)

    def displayed(self, b):
        b = np.asarray(b, dtype=float)
        j = np.clip(np.searchsorted(self.SB, b, side="right") - 1, 0, len(self.SB) - 1)
        return self.DC[j] + (b - self.SB[j]) * self.SR[j]

    def speed(self, beat, t):
        """SPEEDS at a song beat and chart time (1.0 with none)."""
        beat, t = np.atleast_1d(np.asarray(beat, dtype=float)), np.atleast_1d(np.asarray(t, dtype=float))
        if not self.speeds:
            return np.ones_like(t)
        starts = np.array([s[0] for s in self.speeds])
        idx = np.clip(np.searchsorted(starts, beat, side="right") - 1, 0, len(self.speeds) - 1)
        out = np.empty_like(t)
        first_delay = self.speeds[0][2]
        for k in np.unique(idx):
            sel = idx == k
            b, r, d, st, en = self.speeds[int(k)]
            prior = 1.0 if k == 0 else self.speeds[int(k) - 1][1]
            tt = t[sel]
            v = np.full(tt.shape, r)
            if k == 0 and first_delay > 0:
                v = np.where(tt < st, 1.0, v)
            if k > 0 or first_delay > 0:
                dur = en - st
                frac = np.where(dur > 0, (tt - st) / (dur if dur > 0 else 1.0), 1.0)
                tween = (en >= tt) & (tt >= st)
                v = np.where(tween, prior + (r - prior) * frac, v)
            out[sel] = v
        return out


def chart_objects(ssc, tag, blk, timing):
    """What the game draws for this block: judged taps and hold heads/releases (the converter's rows),
    and drawn-only arrows (a fake-flagged cell, and any arrow inside a #FAKES or #WARPS range)."""
    fn, holds = X.file_events(blk["rows"], blk["ncols"])
    notes = []
    for c, v in fn.items():
        for t, b, ch in v:
            notes.append(dict(col=c, beat=float(b), t=float(t), kind="head" if ch == "2" else "tap", judged=True))
    hl = [dict(col=h["col"], head_beat=float(h["head_beat"]), tail_beat=float(h["tail_beat"]), head=float(h["head"]),
               tail=float(h["tail"])) for h in holds]
    drawn = []
    sc = StepchartSSC.from_song_ssc_file(ssc, tag)
    fakes = _bvd(sc, "FAKES")
    b2l = BeatToLines(sc)
    ncols = blk["ncols"]
    for b, line in b2l.beat_to_lines.items():
        if fakes.beat_in_any_range(b, inclusive_end=False) or timing.warps.beat_in_any_range(b, inclusive_end=False):
            for c, ch in enumerate(line[:ncols]):
                if ch in "12":
                    drawn.append(dict(col=c, beat=float(b)))
    try:
        text = open(ssc, encoding="utf-8", newline="").read()
        sections, i = edit_notes.find_block(text, tag)
        _, measures = edit_notes.parse_notes(sections[i])
        pad = (ncols - blk["width"]) // 2
        for mi, mrows in enumerate(measures):
            for r, row in enumerate(mrows):
                for col, cell in enumerate(edit_notes.cells(row)):
                    if edit_notes.drawn_fake(cell):
                        drawn.append(dict(col=col + pad, beat=4.0 * mi + 4.0 * r / len(mrows)))
    except SystemExit:
        pass
    for d in drawn:
        d.update(t=timing.time_of_beat(d["beat"]), kind="fake", judged=False)
    return notes + drawn, hl


# ---------------------------------------------------------------- where everything is, frame by frame

def pass_peaks(scored, kmax=12, with_q=False):
    """A sprite pass's peaks as a padded array [frame, column, k] of box-top rows (strip coords,
    full resolution), NaN-padded; with_q, their correlations too."""
    nf, nc = len(scored), len(scored[0]) if scored else 0
    rows = np.full((nf, nc, kmax), np.nan, dtype=np.float32)
    qs = np.full((nf, nc, kmax), np.nan, dtype=np.float32)
    for i, fr in enumerate(scored):
        for c, col in enumerate(fr):
            for k, (a, _b, q, _s) in enumerate(col[:kmax]):
                rows[i, c, k] = a
                qs[i, c, k] = q
    return (rows, qs) if with_q else rows


class Model:
    """The chart on this video: every object's box-top row in the strip (the coordinates the sprite
    pass reports) at every frame, from the .ssc's timing and visual model and a clock and scroll speed
    fitted to the real sprite pass."""

    def __init__(self, row, blk, ssc, got, align):
        ts, scored, fps, y0, y1, scan = got
        self.row = row
        self.ncols = int(row["ncols"])
        self.ts = np.asarray(ts, dtype=float)
        self.fps = float(fps or 60.0)
        self.y0, self.y1 = int(y0), int(y1)
        self.xs = [int(x) for x in scan["xs"]]
        self.pitch = float(np.median(np.diff(self.xs)))
        self.tw, self.th = S.size_for(self.pitch)
        self.x0 = [int(round(x - self.tw / 2.0)) for x in self.xs]
        self.s0 = self.y1 + NX.TOP                          # frame row of strip row 0
        self.strip_h = NX.BOTTOM - NX.TOP
        self.yj = (self.y0 + self.y1) / 2.0 - self.s0       # the judgement line, strip coords
        self.K = self.th / 2.0                              # box top above the line at the hit
        self.rw = max(int(self.pitch * 0.28), 20) + 3       # the receptor window's half width
        self.a, self.b = float(align[0]), float(align[1])
        sc = StepchartSSC.from_song_ssc_file(ssc, row["tag"])
        self.timing = Timing(sc)
        notes, holds = chart_objects(ssc, row["tag"], blk, self.timing)
        T = self.timing
        self.n_col = np.array([n["col"] for n in notes], dtype=int)
        self.n_D = T.displayed(np.array([n["beat"] for n in notes], dtype=float))
        self.n_t = np.array([n["t"] for n in notes], dtype=float)
        self.n_judged = np.array([n["judged"] for n in notes], dtype=bool)
        self.h_col = np.array([h["col"] for h in holds], dtype=int)
        self.h_Dh = T.displayed(np.array([h["head_beat"] for h in holds], dtype=float))
        self.h_Dt = T.displayed(np.array([h["tail_beat"] for h in holds], dtype=float))
        self.h_th = np.array([h["head"] for h in holds], dtype=float)
        self.h_tt = np.array([h["tail"] for h in holds], dtype=float)
        # a hold's head among the notes (while the hold is held it sits on the receptor)
        idx = {(int(c), round(float(t), 6)): k for k, (c, t) in enumerate(zip(self.n_col, self.n_t)) if self.n_judged[k]}
        self.h_note = np.array([idx.get((int(c), round(float(t), 6)), -1) for c, t in zip(self.h_col, self.h_th)], dtype=int)
        self.n_isHead = np.zeros(len(self.n_col), dtype=bool)
        self.n_isHead[[k for k in self.h_note if k >= 0]] = True
        self.ry0 = max(0, self.y0 - 4)
        self.ry1 = self.s0 + self.strip_h
        self.rx0 = max(0, self.xs[0] - int(self.pitch))
        self.rx1 = self.xs[-1] + int(self.pitch)
        self.peaks = pass_peaks(scored)
        self.real_peaks = self.peaks
        self.dt = np.zeros(len(self.ts))
        self.calib = self.calibrate()
        self.dt = self.frame_clock(self.calib["astar"], self.calib["ppb"])
        self.calib.update(self.fit_stats(self.calib["astar"], self.calib["ppb"], prefix="clocked_"))
        self.set_clock(self.calib["astar"], self.calib["ppb"])
        self._events()

    # -- the clock
    def frame_t(self, i):
        n = len(self.ts)
        return float(self.ts[i]) if i < n else float(self.ts[-1] + (i - n + 1) / self.fps)

    def clock(self, astar, frames=None):
        """Chart time at each frame: the fitted line plus the footage's own per-frame correction."""
        if frames is None:
            return astar + self.b * self.ts + self.dt
        return astar + self.b * self.ts[frames] + self.dt[frames]

    def set_clock(self, astar, ppb, extra=LOOK + 8):
        self.astar, self.ppb = float(astar), float(ppb)
        tt = np.concatenate([self.ts, self.ts[-1] + np.arange(1, extra + 1) / self.fps])
        dt = np.concatenate([self.dt, np.full(extra, self.dt[-1] if len(self.dt) else 0.0)])
        self.tstar = self.astar + self.b * tt + dt
        bs = self.timing.beat_of_time(self.tstar)
        self.Bs = bs
        self.Ds = self.timing.displayed(bs)
        self.SP = self.timing.speed(bs, self.tstar)
        # a judged object's hit frame: the first frame whose chart time reaches it
        self.n_hit = np.searchsorted(self.tstar, self.n_t, side="left")
        self.h_hit = np.searchsorted(self.tstar, self.h_th, side="left")
        self.h_rel = np.searchsorted(self.tstar, self.h_tt, side="left")

    def A(self, D, i):
        return self.yj - self.K + self.ppb * self.SP[i] * (D - self.Ds[i])

    # -- fitting the clock and the scroll speed to the real pass
    def _pairs(self, astar, ppb, K, margin=0):
        """(frame, note) pairs whose predicted box lies inside the strip, with the prediction."""
        tstar = self.clock(astar)
        bs = self.timing.beat_of_time(tstar)
        Ds = self.timing.displayed(bs)
        SP = self.timing.speed(bs, tstar)
        ii, nn, AA = [], [], []
        for k in np.nonzero(self.n_judged)[0]:
            lo = int(np.searchsorted(tstar, self.n_t[k] - 1.6))
            hi = int(np.searchsorted(tstar, self.n_t[k]))
            if hi <= lo:
                continue
            fr = np.arange(lo, hi)
            a_ = self.yj - K + ppb * SP[fr] * (self.n_D[k] - Ds[fr])
            ok = (a_ >= margin) & (a_ <= self.strip_h - self.th - margin)
            ii.append(fr[ok])
            nn.append(np.full(int(ok.sum()), k))
            AA.append(a_[ok])
        if not ii:
            return np.zeros(0, int), np.zeros(0, int), np.zeros(0)
        return np.concatenate(ii), np.concatenate(nn), np.concatenate(AA)

    def _nearest(self, ii, nn, AA):
        if not len(ii):
            return np.zeros(0), np.zeros(0)
        cand = self.peaks[ii, self.n_col[nn], :]
        d = np.abs(cand - AA[:, None])
        d = np.where(np.isnan(d), np.inf, d)
        k = np.argmin(d, axis=1)
        r = np.arange(len(k))
        return d[r, k], cand[r, k]

    def calibrate(self):
        """astar (chart time = astar + b * video time, with a note's centre on the receptor's at its
        chart time) and ppb (pixels per displayed beat), fitted to the real pass's peaks: a coarse
        search for the scroll speed on the extraction's own clock, a search for the clock, then both
        by least squares on the peaks the model lands on."""
        rate = []
        for k in np.nonzero(self.n_judged)[0][::7]:
            t = self.n_t[k]
            bs = self.timing.beat_of_time(np.array([t - 0.05, t]))
            ds = self.timing.displayed(bs)
            rate.append(abs(ds[1] - ds[0]) / 0.05 * abs(float(self.timing.speed(bs[1:], np.array([t]))[0])))
        rate = [r for r in rate if r > 0]
        rate = float(np.median(rate)) if rate else 2.0
        best = None
        for s in np.exp(np.linspace(np.log(250.0), np.log(4000.0), 160)):
            ppb = s / rate
            ii, nn, AA = self._pairs(self.a, ppb, 0.0, margin=4)
            if len(ii) < 50:
                continue
            d, _ = self._nearest(ii, nn, AA)
            score = int((d <= 4).sum())
            if best is None or score > best[0]:
                best = (score, ppb)
        if best is None:
            raise RuntimeError("no scroll speed puts the chart's notes on the pass's peaks")
        ppb = best[1]
        a_c = self.a - self.b * self.K / (ppb * rate)
        fit = None
        for da in np.arange(-0.060, 0.0605, 0.002):
            ii, nn, AA = self._pairs(a_c + da, ppb, self.K, margin=4)
            d, _ = self._nearest(ii, nn, AA)
            score = int((d <= 3).sum())
            if fit is None or score > fit[0]:
                fit = (score, a_c + da)
        astar = fit[1]
        for _ in range(5):
            ii, nn, AA = self._pairs(astar, ppb, self.K, margin=4)
            d, obs = self._nearest(ii, nn, AA)
            ok = d <= 6
            if ok.sum() < 30:
                break
            # A = yj - K + ppb * g(astar); linearised in (ppb, astar): dA = g dppb + ppb * dg/dastar dastar
            tt = self.clock(astar, ii[ok])
            h = 1e-3
            g0 = self._g(nn[ok], tt)
            dg = (self._g(nn[ok], tt + h) - g0) / h
            y = obs[ok] - (self.yj - self.K) - ppb * g0
            M = np.vstack([g0, ppb * dg]).T
            sol, *_ = np.linalg.lstsq(M, y, rcond=None)
            new_ppb, new_a = ppb + float(sol[0]), astar + float(sol[1])
            if not (0.7 * ppb < new_ppb < 1.4 * ppb) or abs(new_a - astar) > 0.03:
                break
            ppb, astar = new_ppb, new_a
        out = dict(astar=float(astar), ppb=float(ppb), a=self.a, b=self.b, K=self.K, px_per_s=float(ppb * rate))
        out.update(self.fit_stats(astar, ppb))
        return out

    def fit_stats(self, astar, ppb, prefix=""):
        ii, nn, AA = self._pairs(astar, ppb, self.K, margin=4)
        d, _ = self._nearest(ii, nn, AA)
        near = d[d <= 8]
        return {prefix + "pairs": int(len(d)), prefix + "within3": float((d <= 3).mean()) if len(d) else 0.0,
                prefix + "within8": float((d <= 8).mean()) if len(d) else 0.0,
                prefix + "res_med": float(np.median(near)) if len(near) else None,
                prefix + "res_p95": float(np.percentile(near, 95)) if len(near) else None}

    def frame_clock(self, astar, ppb, win=31, reach=24.0, spread=0.008, cap=0.04):
        """The footage's own clock, frame by frame: a recording that duplicates a frame and later drops
        one runs a whole frame off any straight line in between (1949 D22 sits 15.6 px - one frame at
        its scroll speed - off from 49.5 s to 57.7 s). Each frame's residual against the model (the
        median over the notes on screen, nearest peak within `reach` px) becomes a time correction,
        a running median over `win` frames, held across frames with no notes. Only a frame whose notes
        AGREE on it counts (interquartile spread under `spread` s, two notes or more): a clock error
        moves every note by the same time, a visual effect the model does not know (Galaxy Collapse
        D24 after its SPEEDS 999, 35 px off) moves them by different amounts and is not a clock."""
        n = len(self.ts)
        ii, nn, AA = self._pairs(astar, ppb, self.K, margin=4)
        d, obs = self._nearest(ii, nn, AA)
        ok = d <= reach
        if ok.sum() < 30:
            return np.zeros(n)
        tt = self.clock(astar, ii[ok])
        h = 1e-3
        speed = -ppb * (self._g(nn[ok], tt + h) - self._g(nn[ok], tt)) / h      # px per chart second, > 0
        good = speed > 50
        dt_pair = (obs[ok] - AA[ok])[good] / speed[good]      # content lower than predicted = chart time behind
        fr = ii[ok][good]
        per = np.full(n, np.nan)
        order = np.argsort(fr, kind="stable")
        fr, dt_pair = fr[order], dt_pair[order]
        bounds = np.searchsorted(fr, np.arange(n + 1))
        for i in range(n):
            if bounds[i + 1] - bounds[i] >= 2:
                v = dt_pair[bounds[i]:bounds[i + 1]]
                q1, q3 = np.percentile(v, [25, 75])
                if q3 - q1 < spread:
                    per[i] = np.median(v)
        have = np.nonzero(~np.isnan(per))[0]
        if not len(have):
            return np.zeros(n)
        filled = np.interp(np.arange(n), have, per[have])
        half = win // 2
        pad = np.concatenate([np.full(half, filled[0]), filled, np.full(half, filled[-1])])
        from numpy.lib.stride_tricks import sliding_window_view
        sm = np.median(sliding_window_view(pad, win), axis=1)
        return np.clip(-sm, -cap, cap)

    def _g(self, nn, tt):
        bs = self.timing.beat_of_time(tt)
        return self.timing.speed(bs, tt) * (self.n_D[nn] - self.timing.displayed(bs))

    # -- judged events at the receptor, per column
    def _events(self):
        ev = collections.defaultdict(list)       # col -> [(frame, kind, hold index)]
        for k in np.nonzero(self.n_judged & ~self.n_isHead)[0]:
            ev[int(self.n_col[k])].append((int(self.n_hit[k]), "tap", -1))
        for h in range(len(self.h_col)):
            c = int(self.h_col[h])
            ev[c].append((int(self.h_hit[h]), "head", h))
            ev[c].append((int(self.h_rel[h]), "tail", h))
        for c in ev:
            ev[c].sort()
        self.events = dict(ev)
        self.ev_frames = {c: [e[0] for e in v] for c, v in ev.items()}
        hc = collections.defaultdict(list)
        for h in range(len(self.h_col)):
            hc[int(self.h_col[h])].append((int(self.h_hit[h]), int(self.h_rel[h]), h))
        self.col_holds = {c: sorted(v) for c, v in hc.items()}
        self.col_hold_hits = {c: [x[0] for x in v] for c, v in self.col_holds.items()}

    def active(self, i, c):
        """The receptor's state in column c at frame i, oldest first: a hold held past its head's
        response ("held"), then every hit or release whose response window covers frame i, each as
        (kind, k frames since it, its frame, hold index)."""
        out = []
        hits = self.col_hold_hits.get(c)
        if hits:
            j = bisect.bisect_right(hits, i - EV_TAP[1] - 1) - 1
            if j >= 0:
                hit, rel, h = self.col_holds[c][j]
                if i < rel + EV_TAIL[0]:
                    out.append(("held", i - hit, hit, h))
        v = self.events.get(c)
        if v:
            fr = self.ev_frames[c]
            for q in range(bisect.bisect_left(fr, i - max(EV_TAP[1], EV_TAIL[1])),
                           bisect.bisect_right(fr, i - min(EV_TAP[0], EV_TAIL[0]))):
                f, kind, h = v[q]
                lo, hi = EV_TAIL if kind == "tail" else EV_TAP
                if lo <= i - f <= hi:
                    out.append((kind, i - f, f, h))
        return out

    def quiet(self, c, f, own, nxt, nxt_lo=0):
        """No other event in column c within `own` frames of frame f, and none in a neighbouring
        column from f - nxt_lo to f + nxt."""
        fr = self.ev_frames.get(c) or []
        for j in range(bisect.bisect_left(fr, f - own), bisect.bisect_right(fr, f + own)):
            if fr[j] != f:
                return False
        for cc in (c - 1, c + 1):
            fr = self.ev_frames.get(cc) or []
            if bisect.bisect_right(fr, f + nxt) > bisect.bisect_left(fr, f - nxt_lo):
                return False
        return True

    # -- what is on screen at frame i
    def objects(self, i):
        """Everything drawn at frame i: notes [(col, A)], holds [(col, A_head, A_tail, held)]."""
        t = self.tstar[i]
        A = self.A(self.n_D, i)
        lo, hi = self.ry0 - self.s0 - 2 * self.th, self.ry1 - self.s0 + 4
        vis = (A >= lo) & (A <= hi) & (~self.n_judged | (t < self.n_t))
        holds = []
        if len(self.h_col):
            Ah = self.A(self.h_Dh, i)
            At = self.A(self.h_Dt, i)
            for h in np.nonzero(t < self.h_tt)[0]:
                held = t >= self.h_th[h]
                ah = self.yj - self.K if held else Ah[h]
                top, bot = min(ah, At[h]), max(ah, At[h])
                if bot + 2 * self.th < lo or top > hi:
                    continue
                holds.append((int(self.h_col[h]), float(ah), float(At[h]), bool(held)))
                if held and self.h_note[h] >= 0:
                    vis[self.h_note[h]] = False
        notes = [(int(self.n_col[k]), float(A[k]), int(k)) for k in np.nonzero(vis)[0]]
        for c, ah, at, held in holds:
            if held:
                notes.append((c, ah, -1))
        return notes, holds

    def roi_row(self, s):
        return s + self.s0 - self.ry0

    def real_mask(self, i, margin):
        """Everything the chart's own objects cover at frame i, in the ROI."""
        H, W = self.ry1 - self.ry0, self.rx1 - self.rx0
        m = np.zeros((H, W), dtype=bool)
        i = min(i, len(self.tstar) - 1)
        notes, holds = self.objects(i)

        def box(r0, r1, c0, c1):
            r0, r1 = max(0, int(math.floor(r0))), min(H, int(math.ceil(r1)))
            c0, c1 = max(0, int(c0)), min(W, int(c1))
            if r1 > r0 and c1 > c0:
                m[r0:r1, c0:c1] = True
        near = collections.defaultdict(list)
        for c, a, _k in notes:
            r = self.roi_row(a)
            cx = self.x0[c] - self.rx0
            box(r - margin, r + self.th + margin, cx - margin, cx + self.tw + margin)
            near[c].append(a)
        # where the model and the footage part ways (a visual effect it does not know), the real note
        # is wherever the real pass found it: every real peak near a note the model places is removed too
        if i < len(self.real_peaks):
            for c, lst in near.items():
                cx = self.x0[c] - self.rx0
                for a in self.real_peaks[i, c]:
                    if a == a and any(abs(a - b) <= REAL_REACH for b in lst):
                        r = self.roi_row(float(a))
                        box(r - margin, r + self.th + margin, cx - margin, cx + self.tw + margin)
        for c, ah, at, held in holds:
            cx = self.x0[c] - self.rx0
            box(self.roi_row(min(ah, at)) - margin, self.roi_row(max(ah, at)) + 1.5 * self.th + margin,
                cx - margin, cx + self.tw + margin)
        for c in range(self.ncols):
            if self.active(i, c):
                cx = self.xs[c] - self.rx0
                box(0, self.s0 - self.ry0 + 8, cx - self.rw - margin, cx + self.rw + margin)
        return m


# ---------------------------------------------------------------- the background: the chart taken out

_REAL_CAP = [cv2.VideoCapture]


class Pipe:
    """The real video, frame by frame, with the chart's own objects removed: a pixel the model says
    something of the chart covers is replaced by the same pixel in the nearest frames before and after
    in which nothing covers it (within LOOK frames ahead), interpolated in time. Every other pixel is
    the real one."""

    def __init__(self, cap, M, margin):
        self.cap, self.M, self.margin = cap, M, margin
        H, W = M.ry1 - M.ry0, M.rx1 - M.rx0
        n = 2 * LOOK
        self.ring = np.zeros((n, H, W, 3), np.uint8)
        self.ringm = np.zeros((n, H, W), bool)
        self.ringt = np.zeros(n)
        self.meta = collections.deque()
        self.nxt = {}
        self.n_read, self.eof = 0, False
        self.last_val = np.zeros((H, W, 3), np.uint8)
        self.last_t = np.zeros((H, W))
        self.have = np.zeros((H, W), bool)
        self.masked_px = 0

    def _fill(self):
        M = self.M
        while not self.eof and len(self.meta) < 2 * LOOK:
            pos = self.cap.get(cv2.CAP_PROP_POS_MSEC)
            ok, f = self.cap.read()
            if not ok or f is None:
                self.eof = True
                break
            i = self.n_read
            self.n_read += 1
            s = i % (2 * LOOK)
            self.ring[s] = f[M.ry0:M.ry1, M.rx0:M.rx1]
            self.ringm[s] = M.real_mask(i, self.margin)
            self.ringt[s] = M.frame_t(i)
            self.meta.append((pos, i, f, s))

    def _sweep(self):
        """Each pixel's next clear frame, for the first LOOK buffered frames: one backward pass over
        the buffer (LOOK to 2*LOOK frames ahead of each of them)."""
        cur = np.full(self.ringm.shape[1] * self.ringm.shape[2], -1, np.int16)
        keep = len(self.meta) if self.eof else LOOK
        entries = list(self.meta)
        for k in range(len(entries) - 1, -1, -1):
            s = entries[k][3]
            if k < keep:
                self.nxt[s] = cur.copy()
            cur = np.where(self.ringm[s].ravel(), cur, np.int16(s))

    def peek_pos(self):
        if not self.meta:
            self._fill()
        return self.meta[0][0] if self.meta else None

    def head_index(self):
        if not self.meta:
            self._fill()
        return self.meta[0][1] if self.meta else None

    def next(self, want_clean=True):
        if not self.meta or self.meta[0][3] not in self.nxt:
            self._fill()
            if not self.meta:
                return None
            self.nxt.clear()
            self._sweep()
        pos, i, f, s = self.meta.popleft()
        nxt = self.nxt.pop(s)
        roi, m, t = self.ring[s].copy(), self.ringm[s], self.ringt[s]
        un = ~m
        np.copyto(self.last_val, roi, where=un[..., None])
        np.copyto(self.last_t, t, where=un)
        self.have |= un
        if not want_clean:
            return pos, i, f, roi, None
        clean = roi.copy()
        fi = np.flatnonzero(m)
        if len(fi):
            n = len(fi)
            self.masked_px += n
            nslots = self.ring.shape[0]
            val = roi.reshape(-1, 3)[fi].astype(np.float32)
            hl = self.have.ravel()[fi]
            lv = self.last_val.reshape(-1, 3)[fi].astype(np.float32)
            lt = self.last_t.ravel()[fi]
            # the next frame in which each masked pixel is clear (the block sweep's answer)
            nsl = nxt.take(fi).astype(np.intp)
            has = nsl >= 0
            nsl = np.where(has, nsl, 0)
            nv = self.ring.reshape(nslots, -1, 3)[nsl, fi].astype(np.float32)
            nt = self.ringt[nsl]
            both = hl & has
            w = np.clip((t - lt) / np.maximum(nt - lt, 1e-6), 0.0, 1.0)[:, None]
            interp = lv + w * (nv - lv)
            val = np.where(both[:, None], interp, np.where(hl[:, None], lv, np.where(has[:, None], nv, val)))
            clean.reshape(-1, 3)[fi] = np.clip(np.rint(val), 0, 255).astype(np.uint8)
        return pos, i, f, roi, clean


# ---------------------------------------------------------------- the appearance, harvested from the video

def solve_affine(C, B, g0, sigma=8.0):
    """Per pixel, C = P + g * B over the instances (g shared by the channels), least squares with a
    ridge toward g0 weighted as `sigma` grey levels of background spread per instance."""
    C = np.asarray(C, dtype=np.float32)
    B = np.asarray(B, dtype=np.float32)
    n = C.shape[0]
    Cm, Bm = C.mean(axis=0), B.mean(axis=0)
    dB = B - Bm
    cov = ((C - Cm) * dB).sum(axis=(0, -1))
    var = (dB * dB).sum(axis=(0, -1))
    lam = n * 3 * sigma ** 2
    g = np.clip((cov + lam * g0) / (var + lam), 0.0, 1.0)
    P = Cm - g[..., None] * Bm
    return P.astype(np.float32), g.astype(np.float32)


class Reservoir:
    """At most `cap` instances per key, a uniform sample of every instance offered (seeded)."""

    def __init__(self, seed=7):
        self.rng = np.random.default_rng(seed)
        self.items = collections.defaultdict(list)
        self.seen = collections.Counter()

    def add(self, key, cap, item):
        self.seen[key] += 1
        lst = self.items[key]
        if len(lst) < cap:
            lst.append(item)
        else:
            j = int(self.rng.integers(0, self.seen[key]))
            if j < cap:
                lst[j] = item


def paste(canvas, r, c, P, g):
    """canvas[r:, c:] = P + g * canvas over the overlap (rows and columns clipped)."""
    H, W = canvas.shape[:2]
    h, w = P.shape[:2]
    r, c = int(round(r)), int(round(c))
    r0, r1, c0, c1 = max(0, r), min(H, r + h), max(0, c), min(W, c + w)
    if r1 <= r0 or c1 <= c0:
        return
    pp = P[r0 - r:r1 - r, c0 - c:c1 - c]
    gg = g[r0 - r:r1 - r, c0 - c:c1 - c]
    canvas[r0:r1, c0:c1] = pp + gg[..., None] * canvas[r0:r1, c0:c1]


class Look:
    """What the chart's objects look like on this video: each column's note (per band of the field and
    quarter beat), tail end and hold body (scrolling and held), and the receptor's response to a hit,
    a held hold and a release - a mean response per frame of the window plus real instances of it
    (tracks), one of which each rendered event takes its deviation from."""

    def __init__(self, M):
        self.M = M
        self.note, self.tail, self.body, self.ev, self.tracks = {}, {}, {}, {}, {}
        self.note_res = {}
        self.ones_note = np.ones((M.th, M.tw), np.float32)
        self.counts = {}
        self.fallbacks = collections.Counter()

    @staticmethod
    def band(a):
        return 0 if a < NOTE_BANDS[0] else (1 if a < NOTE_BANDS[1] else 2)

    def phase(self, i):
        return int(np.floor((self.M.Bs[i] % 1.0) * PHASES)) % PHASES

    def note_model(self, c, a, i):
        b, p = self.band(a), self.phase(i)
        other = c + 5 if c < 5 else c - 5
        for cc in (c, other):
            for key in ((cc, b, p), (cc, b, None), (cc, None, None)):
                s = self.note.get(key)
                if s is not None:
                    return key, s
        return None, None

    def draw(self, canvas, i, r_off=0, c_off=0):
        """Hold bodies, tail ends, then notes, onto a canvas whose [0, 0] is ROI (r_off, c_off)."""
        M = self.M
        notes, holds = M.objects(i)
        H = canvas.shape[0]
        for c, ah, at, held in holds:
            prof = self.body.get((c, held))
            if prof is None:
                continue
            P, g = prof
            top = M.roi_row(min(ah, at) + M.th / 2.0) - r_off
            bot = M.roi_row(max(ah, at) + M.th / 2.0) - r_off
            r0, r1 = max(0, int(round(top))), min(H, int(round(bot)))
            if r1 > r0:
                n = r1 - r0
                paste(canvas, r0, M.x0[c] - M.rx0 - c_off, np.broadcast_to(P, (n,) + P.shape), np.broadcast_to(g, (n,) + g.shape))
        for c, ah, at, held in holds:
            t = self.tail.get(c)
            if t is not None:
                paste(canvas, M.roi_row(at - M.th / 2.0) - r_off, M.x0[c] - M.rx0 - c_off, *t)
        for c, a, ident in sorted(notes, key=lambda x: -x[1]):
            key, s = self.note_model(c, a, i)
            if s is None:
                continue
            r, cc = M.roi_row(a) - r_off, M.x0[c] - M.rx0 - c_off
            paste(canvas, r, cc, *s)
            res = self.note_res.get(key)
            if res is not None and len(res) and ident >= 0:
                R_ = res[(ident * 7919 + self.band(a) * 131) % len(res)]
                paste(canvas, r, cc, R_.astype(np.float32), self.ones_note)

    def event_model(self, kind, k, c):
        p = c % 5
        chain = [(kind, p), (kind, -1)] + ([("tap", p), ("tap", -1)] if kind == "head" else [])
        for key in chain:
            m = self.ev.get(key + (0 if kind == "held" else k,))
            if m is not None:
                return key, m
        return None, None

    def receptors(self, canvas, i, r_off=0, c_off=0):
        """Every response under way in each column, oldest first: the mean response at its frame of
        the window, plus the deviation one real instance of it showed there."""
        M = self.M
        for c in range(M.ncols):
            for kind, k, f, h in M.active(i, c):
                key, m = self.event_model(kind, k, c)
                if m is None:
                    self.fallbacks["none:" + kind] += 1
                    continue
                P, g = m
                r, cc = M.y0 - M.ry0 - r_off, M.xs[c] - M.rw - M.rx0 - c_off
                paste(canvas, r, cc, P, g)
                tr = self.tracks.get(key)
                if tr:
                    res = tr[(f * 7919 + c * 104729) % len(tr)]
                    kk = k - (EV_TAIL[0] if kind == "tail" else EV_TAP[0]) if kind != "held" else (k % len(res))
                    if 0 <= kk < len(res) and res[kk] is not None:
                        paste(canvas, r, cc, res[kk].astype(np.float32), np.ones(res[kk].shape[:2], np.float32))


def harvest(M, margin, path, log=None):
    """One decode: every instance of every object the model can place cleanly, cut from the real
    frame and from the background with the chart taken out, then the appearance solved per pixel."""
    res = Reservoir()
    cap = _REAL_CAP[0](path)
    pipe = Pipe(cap, M, margin)
    last = int(min(len(M.ts), max([0] + [int(x) for x in M.h_rel] + [int(x) for x in M.n_hit]) + EV_TAP[1] + 8))
    th, tw = M.th, M.tw
    tap_idx = np.nonzero(M.n_judged & ~M.n_isHead)[0]
    r0, r1 = M.y0 - M.ry0, M.s0 - M.ry0
    # response tracks: an event whose whole window is clear of other events in its column
    starts = collections.defaultdict(list)
    for c, v in M.events.items():
        for f, kind, h in v:
            lo, hi = EV_TAIL if kind == "tail" else EV_TAP
            if M.quiet(c, f, TRACK_OWN, TRACK_NEXT[1], TRACK_NEXT[0]):
                starts[f + lo].append((c, f, kind, lo, hi))
    open_tracks = []
    t0 = time.time()
    while True:
        hi_ = pipe.head_index()
        if hi_ is None or hi_ >= last:
            break
        sampled = hi_ % 3 == 0
        want = sampled or bool(open_tracks) or hi_ in starts
        got = pipe.next(want_clean=want)
        pos, i, f_, roi, clean = got
        if not want:
            continue
        t = M.tstar[i]
        A = M.A(M.n_D, i)
        notes, holds = M.objects(i)
        bycol = collections.defaultdict(list)
        for c, a, _k in notes:
            bycol[c].append((a, a + th))
        for c, ah, at, held in holds:
            bycol[c].append((min(ah, at) + th / 2.0, max(ah, at) + 1.5 * th))
        ph = int(np.floor((M.Bs[i] % 1.0) * PHASES)) % PHASES
        # notes: judged taps, clear of everything else in their column, cut where the real pass found them
        at_ = A[tap_idx]
        sel = tap_idx[(t < M.n_t[tap_idx]) & (at_ >= 4) & (at_ <= M.strip_h - th - 4)] if sampled else tap_idx[:0]
        for k in sel:
            a = A[k]
            c = int(M.n_col[k])
            if sum(1 for lo, hi in bycol[c] if hi > a - 8 and lo < a + th + 8) > 1:
                continue
            pk = M.peaks[i, c] if i < len(M.peaks) else np.array([np.nan])
            d = np.abs(pk - a)
            if not np.any(d <= 5):
                continue
            row = int(pk[int(np.nanargmin(d))])
            r = M.roi_row(row)
            cx = M.x0[c] - M.rx0
            res.add(("note", c, Look.band(a), ph), CAP_NOTE, (roi[r:r + th, cx:cx + tw].copy(), clean[r:r + th, cx:cx + tw].copy()))
        # tail ends and hold bodies of judged holds
        for c, ah, at, held in holds:
            cx = M.x0[c] - M.rx0
            if sampled:
                tr = at - th / 2.0
                if tr >= 0 and tr + 2 * th <= M.strip_h and min(ah, at) + th + 8 < tr and \
                        sum(1 for lo, hi in bycol[c] if hi > tr - 8 and lo < tr + 2 * th + 8) <= 1:
                    r = int(round(M.roi_row(tr)))
                    res.add(("tail", c), CAP_BODY, (roi[r:r + 2 * th, cx:cx + tw].copy(), clean[r:r + 2 * th, cx:cx + tw].copy()))
                lo_ = max(min(ah, at) + th + 4, 0.0)
                hi_ = min(max(ah, at) - th / 2.0 - 4, M.strip_h - 1.0)
                if hi_ - lo_ >= BODY_SLAB and sum(1 for lo, hi in bycol[c] if hi > lo_ and lo < hi_) <= 1:
                    r = int(round(M.roi_row((lo_ + hi_) / 2.0 - BODY_SLAB / 2.0)))
                    res.add(("body", c, held), CAP_BODY,
                            (roi[r:r + BODY_SLAB, cx:cx + tw].copy(), clean[r:r + BODY_SLAB, cx:cx + tw].copy()))
        # the receptor: response tracks, and the steady state of a held hold
        for c, f, kind, lo, hi in starts.get(i, ()):
            cx = M.xs[c] - M.rw - M.rx0
            if 0 <= cx and cx + 2 * M.rw <= roi.shape[1]:
                open_tracks.append(dict(c=c, f=f, kind=kind, end=f + hi, cx=cx, frames=[]))
        still = []
        for tr_ in open_tracks:
            cx = tr_["cx"]
            tr_["frames"].append((roi[r0:r1, cx:cx + 2 * M.rw].copy(), clean[r0:r1, cx:cx + 2 * M.rw].copy(), i))
            if i >= tr_["end"]:
                res.add(("track", tr_["kind"], tr_["c"] % 5), CAP_TRACK, (tr_["c"], tr_["f"], tr_["frames"]))
            else:
                still.append(tr_)
        open_tracks = still
        if sampled:
            for c in range(M.ncols):
                act = M.active(i, c)
                if len(act) == 1 and act[0][0] == "held" and M.quiet(c, i, 0, ISO_HELD, ISO_HELD):
                    cx = M.xs[c] - M.rw - M.rx0
                    if 0 <= cx and cx + 2 * M.rw <= roi.shape[1]:
                        res.add(("held", c % 5), CAP_BODY, (roi[r0:r1, cx:cx + 2 * M.rw].copy(), clean[r0:r1, cx:cx + 2 * M.rw].copy(), i, c))
        if log and i % 1800 == 0:
            log("  harvest frame %d/%d (%.0fs)" % (i, last, time.time() - t0))
    cap.release()
    return solve_look(M, res, log), res.seen, pipe.masked_px / max(1, pipe.n_read)


ISO_HELD = 6          # frames: a held-hold sample has no event in a neighbouring column this close


def residuals(pairs, P, g):
    """What each real instance showed beyond the model (an occluding word, the note's own frame of
    animation, the codec), as int8: a drawn note takes one of these, so it varies as real notes do."""
    C = np.stack([x[0] for x in pairs]).astype(np.float32)
    B = np.stack([x[1] for x in pairs]).astype(np.float32)
    return np.clip(np.rint(C - (P + g[..., None] * B)), -128, 127).astype(np.int8)


def solve_look(M, res, log=None):
    L = Look(M)
    items = res.items
    counts = {}
    for c in range(M.ncols):
        allc = []
        for b in range(3):
            band = []
            for p in range(PHASES):
                got = items.get(("note", c, b, p)) or []
                counts["note%d.%d.%d" % (c, b, p)] = len(got)
                band += got
                if len(got) >= MIN_NOTE:
                    L.note[(c, b, p)] = solve_affine([x[0] for x in got], [x[1] for x in got], 0.5)
                    L.note_res[(c, b, p)] = residuals(got, *L.note[(c, b, p)])
            if len(band) >= MIN_NOTE:
                L.note[(c, b, None)] = solve_affine([x[0] for x in band], [x[1] for x in band], 0.5)
                L.note_res[(c, b, None)] = residuals(band, *L.note[(c, b, None)])
            allc += band
        if len(allc) >= MIN_NOTE:
            L.note[(c, None, None)] = solve_affine([x[0] for x in allc], [x[1] for x in allc], 0.5)
        else:
            L.fallbacks["note%d" % c] += 1
        other = c + 5 if c < 5 else c - 5
        got = items.get(("tail", c)) or items.get(("tail", other)) or []
        counts["tail%d" % c] = len(items.get(("tail", c)) or [])
        if len(got) >= MIN_NOTE:
            L.tail[c] = solve_affine([x[0] for x in got], [x[1] for x in got], 0.5)
        for held in (False, True):
            got = items.get(("body", c, held)) or items.get(("body", other, held)) or items.get(("body", c, not held)) or []
            counts["body%d%s" % (c, "h" if held else "s")] = len(items.get(("body", c, held)) or [])
            if len(got) >= 8:
                P, g = solve_affine([x[0] for x in got], [x[1] for x in got], 0.5)
                L.body[(c, held)] = (P.mean(axis=0), g.mean(axis=0))
    # the receptor's response over what the renderer draws there (the background, notes, bodies)
    r_off = M.y0 - M.ry0

    def with_objects(C_, B_, i, c):
        canvas = B_.astype(np.float32)
        L.draw(canvas, i, r_off, M.xs[c] - M.rw - M.rx0)
        return C_, np.clip(np.rint(canvas), 0, 255).astype(np.uint8)
    by_kind = collections.defaultdict(list)
    for key, lst in items.items():
        if key[0] == "track":
            by_kind[key[1]] += [(key[2], x) for x in lst]
            counts["tracks:%s:%d" % key[1:]] = len(lst)
    for kind, tracks in by_kind.items():
        lo, hi = EV_TAIL if kind == "tail" else EV_TAP
        prepared = [(p, c, f, [with_objects(C_, B_, i, c) for C_, B_, i in frames]) for p, (c, f, frames) in tracks]
        groups = {p: [t for t in prepared if t[0] == p] for p in range(5)}
        short = any(len(groups[p]) < MIN_TRACKS for p in range(5) if any(M.n_col[k] % 5 == p for k in range(len(M.n_col))))
        groups[-1] = prepared
        for p, grp in groups.items():
            if len(grp) < (MIN_TRACKS if p >= 0 else 1):
                continue
            n = min(len(t[3]) for t in grp)
            keep_resid = p >= 0 or short
            resid = [[None] * n for _ in grp] if keep_resid else None
            for kk in range(n):
                Cs = np.stack([t[3][kk][0] for t in grp]).astype(np.float32)
                Bs = np.stack([t[3][kk][1] for t in grp]).astype(np.float32)
                P, g = solve_affine(Cs, Bs, 1.0)
                L.ev[(kind, p, lo + kk)] = (P, g)
                if keep_resid:
                    R_ = np.clip(Cs - (P + g[..., None] * Bs), -128, 127).astype(np.int8)
                    for j in range(len(grp)):
                        resid[j][kk] = R_[j]
            if keep_resid:
                L.tracks[(kind, p)] = resid
        del prepared, groups
    held = collections.defaultdict(list)
    for key, lst in items.items():
        if key[0] == "held":
            pairs = [with_objects(C_, B_, i, c) for C_, B_, i, c in lst]
            held[key[1]] += pairs
            held[-1] += pairs
            counts["held:%d" % key[1]] = len(lst)
    for p, pairs in held.items():
        if len(pairs) >= MIN_NOTE:
            L.ev[("held", p, 0)] = solve_affine([x[0] for x in pairs], [x[1] for x in pairs], 1.0)
    L.counts = counts
    return L


class RenderCap:
    """cv2.VideoCapture for note_extract.sprite_frames: the real capture's timestamps and properties,
    and its frames rendered - the chart's own objects taken out, the synthetic chart drawn in."""

    def __init__(self, real_cap, M, look, margin):
        self._cap, self.M, self.look, self.margin = real_cap, M, look, margin
        self.pipe = None
        self.n_out = 0

    def _p(self):
        if self.pipe is None:
            self.pipe = Pipe(self._cap, self.M, self.margin)
        return self.pipe

    def get(self, prop):
        if prop == cv2.CAP_PROP_POS_MSEC:
            p = self._p().peek_pos()
            return p if p is not None else self._cap.get(prop)
        return self._cap.get(prop)

    def set(self, prop, val):
        if self.pipe is not None:
            raise RuntimeError("the render cannot seek once it has started")
        return self._cap.set(prop, val)

    def read(self, *args):
        got = self._p().next()
        if got is None:
            return False, None
        pos, i, f, roi, clean = got
        M = self.M
        canvas = clean.astype(np.float32)
        self.look.draw(canvas, i)
        self.look.receptors(canvas, i)
        out = f.copy()
        out[M.ry0:M.ry1, M.rx0:M.rx1] = np.clip(np.rint(canvas), 0, 255).astype(np.uint8)
        self.n_out += 1
        return True, out

    def isOpened(self):
        return self._cap.isOpened()

    def release(self):
        self._cap.release()

    def __getattr__(self, name):
        return getattr(self._cap, name)


# ---------------------------------------------------------------- through the extractor, and graded

_REAL_SF = NX.sprite_frames


def read_through(row, sf):
    """note_extract._read - the production path, decode to notes - with its decode replaced by `sf`
    and its one shared-cache write (the receptor scan it shares with the repair tools) stubbed out."""
    saved = (NX.sprite_frames, R.save_scan, NX.CACHE)
    NX.sprite_frames, NX.CACHE = sf, False
    R.save_scan = lambda *a, **k: None
    try:
        return NX._read(row["vid"], row["band"], int(row["ncols"]), row["side"], float(row["dur"]), True)
    finally:
        NX.sprite_frames, R.save_scan, NX.CACHE = saved


def truth_of(row):
    """The pinned block through the pinned converter: the judged notes by column, the holds, the
    drawn fakes."""
    ssc = os.path.join(ROOT, "simfiles", *row["ssc_rel"].split("/"))
    text = open(ssc, encoding="utf-8", newline="").read()
    if G.block_sha_text(text, row["tag"]) != row["block_sha"] or G.header_sha_text(text) != row["header_sha"]:
        raise RuntimeError("%s: the file is not the block the bench pinned" % row["chart"])
    blk = X.load_block(ssc, row["tag"])
    if not blk or blk.get("error"):
        raise RuntimeError("%s: %s" % (row["chart"], (blk or {}).get("error") or "block not found"))
    fn, holds = X.file_events(blk["rows"], blk["ncols"])
    return ssc, blk, fn, holds


def compact(notes):
    return [[n["col"], n["t"], n.get("hold_end"), n.get("frames"), n.get("rail_len"), n.get("rail_occ")] for n in notes]


def as_notes(rows):
    return [dict(col=r[0], t=r[1], hold_end=r[2], frames=r[3]) for r in rows]


BINS = ("tailcap", "seen_twice", "timing", "other")


def classify(notes, fn, holds, a, b, extra, matched):
    """What each extra is (bucket #5's dev taxonomy, work/bench-1-scratch/dev_extras.py): a hold's tail
    cap (within 80 ms of a release), inside a hold body, the same column 45-120 ms from a file note
    that was matched anyway (seen twice) or was not (timing: > 45 ms), another column (lane
    confusion), or nothing in the file near."""
    tails, bodies = collections.defaultdict(list), collections.defaultdict(list)
    for h in holds:
        tails[h["col"]].append(h["tail"])
        bodies[h["col"]].append((h["head"], h["tail"]))
    for c in tails:
        tails[c].sort()
    alln = sorted((x[0], c) for c, v in fn.items() for x in v)
    allt = [x[0] for x in alln]
    out = collections.Counter()
    for i in extra:
        n = notes[i]
        u, c = a + b * n["t"], n["col"]
        tl = tails.get(c, [])
        j = bisect.bisect_left(tl, u - 0.08)
        if j < len(tl) and abs(tl[j] - u) <= 0.08:
            out["tailcap"] += 1
            continue
        if any(h0 + 0.03 < u < h1 - 0.03 for h0, h1 in bodies.get(c, [])):
            out["other:body"] += 1
            continue
        col = [x[0] for x in fn.get(c, [])]
        j = bisect.bisect_left(col, u - 0.12)
        if j < len(col) and abs(col[j] - u) <= 0.12:
            k = j if (j + 1 >= len(col) or abs(col[j] - u) <= abs(col[j + 1] - u)) else j + 1
            out["seen_twice" if (c, col[k]) in matched else "timing"] += 1
            continue
        j = bisect.bisect_left(allt, u - TOL)
        if any(abs(allt[q] - u) <= TOL for q in range(j, min(j + 12, len(allt)))):
            out["other:lane"] += 1
            continue
        out["other:nothing"] += 1
    return dict(out)


def grade(notes, fn, holds, fakes, ncols, align=None):
    """F1 at 45 ms under the extraction's own alignment (or `align`), fakes set aside as the bench does."""
    if align is None:
        a, b, n_fit, _ = X.align(notes, fn, ncols)
    else:
        a, b = align
        n_fit = None
    pairs, extra, missing, errs = X.match(notes, fn, ncols, a, b)
    fake = sum(1 for i in extra if any(abs(x - (a + b * notes[i]["t"])) <= TOL for x in fakes.get(notes[i]["col"], [])))
    nf = sum(len(v) for v in fn.values())
    tp = len(pairs)
    den = len(notes) - fake + nf
    matched = {(c, x[0]) for _, c, x in pairs}
    cls = classify(notes, fn, holds, a, b, [i for i in extra if not any(
        abs(x - (a + b * notes[i]["t"])) <= TOL for x in fakes.get(notes[i]["col"], []))], matched)
    return dict(f1=2.0 * tp / den if den else 0.0, tp=tp, ext=len(notes), fake=fake, file=nf,
                recall=tp / nf if nf else 0.0, precision=tp / (len(notes) - fake) if len(notes) > fake else 0.0,
                align=[a, b], n_fit=n_fit, err_med_ms=1000.0 * float(np.median(errs)) if errs else None,
                classes=cls)


# r1's stamp leaves out _bvd, which Timing reads (verification round 1). _bvd is unchanged since r1
# was registered; adding it here would re-stamp r1 and orphan its records, so the next revision adds it
# (the r2 candidate's patch_stamp_bvd.py).
def renderer_stamp():
    """The renderer as it stands: every function and class that decides what a render holds, and the
    constants they read. A record is keyed by it, so a changed renderer never reads an old render."""
    consts = dict(LOOK=LOOK, MARGIN=MARGIN, REAL_REACH=REAL_REACH, EV_TAP=EV_TAP, EV_TAIL=EV_TAIL, TRACK_OWN=TRACK_OWN, TRACK_NEXT=TRACK_NEXT,
                  CAP_TRACK=CAP_TRACK, MIN_TRACKS=MIN_TRACKS, CAP_NOTE=CAP_NOTE, MIN_NOTE=MIN_NOTE, NOTE_BANDS=NOTE_BANDS,
                  PHASES=PHASES, BODY_SLAB=BODY_SLAB, CAP_BODY=CAP_BODY, ISO_HELD=ISO_HELD)
    return code_stamp(Timing, chart_objects, pass_peaks, Model, Pipe, solve_affine, Reservoir, paste, Look, harvest,
                      residuals, solve_look, RenderCap, read_through, render_chart) + ":" + digest(consts, 8)


def scorer_stamp():
    return code_stamp(classify, grade, truth_of, X.align, X.match, X.file_events)


def record_dir(rev, stamp, chart):
    return os.path.join(SANDBOX, "%s.%s" % (rev, stamp.replace(":", "-")), chart_id(chart))


def render_chart(row, rev, stamp, log=print):
    """One chart: the real path checked against the bench, the model fitted, the look harvested, the
    render read back through the extractor, and both graded."""
    out = record_dir(rev, stamp, row["chart"])
    os.makedirs(out, exist_ok=True)
    A.forbid_writes([out])
    rec = dict(chart=row["chart"], rev=rev, stamp=stamp, scorer=scorer_stamp(), status="FAIL", vid=row["vid"])
    t0 = time.time()
    try:
        why = G.footage_corrupt_reason(row["vid"], row["band"])
        if why:
            raise RuntimeError("footage corrupt: %s" % why)
        ssc, blk, fn, holds = truth_of(row)
        ck = os.path.join(ROOT, *row["pass_file"].split("/"))
        if sha256_file(ck) != row["pass_sha"]:
            raise RuntimeError("the pinned pass changed since the bench froze it")
        got = A.load_pickle(ck)
        base = baseline_record(row["chart"])
        if not base or base.get("status") != "OK":
            raise RuntimeError("no bench baseline record")
        fakes = {int(c): v for c, v in (blk.get("fakes") or {}).items()}
        # the real side: main's _read over the real pass must give the bench record's notes exactly
        real_notes, real_meta = read_through(row, lambda *a, **k: got)
        rec["real_same_as_bench"] = compact(real_notes) == base["notes"]
        rec["real"] = grade(as_notes(base["notes"]), fn, holds, fakes, int(row["ncols"]), align=base["align_own"][:2])
        rec["real"]["floor"] = real_meta["floor"]
        rec["real"]["onsets"] = sum(len(v) for v in real_meta["flashes"].values())
        log("  real F1 %.4f (bench record %s)" % (rec["real"]["f1"], "reproduced" if rec["real_same_as_bench"] else "NOT reproduced"))
        M = Model(row, blk, ssc, got, base["align_own"][:2])
        rec["calib"] = M.calib
        margin = MARGIN + int(math.ceil(M.calib.get("clocked_res_p95") or 2.0))
        rec["margin"] = margin
        log("  calibrated: %.0f px/s, clock %.4f, within 3 px %.3f (p95 %.2f px)" % (
            M.calib["px_per_s"], M.calib["astar"], M.calib["clocked_within3"], M.calib["clocked_res_p95"] or -1))
        path = os.path.join(ROOT, "videos", row["vid"] + ".mp4")
        look, seen, masked = harvest(M, margin, path, log)
        rec["look"] = dict(counts=look.counts, fallbacks=dict(look.fallbacks), masked_px_per_frame=masked,
                           notes=sorted(str(k) for k in look.note), tails=sorted(look.tail),
                           bodies=sorted("%d%s" % (c, "h" if h else "s") for c, h in look.body), events=len(look.ev),
                           tracks={"%s:%d" % k: len(v) for k, v in look.tracks.items()})
        log("  harvested: notes %d/%d columns, tails %d, bodies %d, receptor models %d (%.0fs)" % (
            len(look.note), M.ncols, len(look.tail), len(look.body), len(look.ev), time.time() - t0))
        holder = {}
        target = os.path.normcase(os.path.abspath(path))

        def render_sf(vid, band, ncols, t_end, tmpl, floor=0.30, t0_=0.0, **kw):
            real_ctor = _REAL_CAP[0]

            def ctor(p, *a, **k):
                cap = real_ctor(p, *a, **k)
                if os.path.normcase(os.path.abspath(p)) == target:
                    holder["cap"] = RenderCap(cap, M, look, margin)
                    return holder["cap"]
                return cap
            cv2.VideoCapture = ctor
            try:
                res = _REAL_SF(vid, band, ncols, t_end, tmpl, floor, t0_, **kw)
            finally:
                cv2.VideoCapture = real_ctor
            holder["pass"] = res
            return res
        notes, meta = read_through(row, render_sf)
        rp = holder["pass"]
        rec["frames"] = [len(rp[0]), len(got[0])]
        rec["ts_equal"] = len(rp[0]) == len(got[0]) and bool(np.allclose(rp[0], got[0], atol=1e-9))
        rec["look"]["fallbacks"] = dict(look.fallbacks)
        A.write_pickle(os.path.join(out, "render-pass.pkl"), rp)
        rec["render"] = grade(notes, fn, holds, fakes, int(row["ncols"]))
        rec["render"].update(floor=meta["floor"], colour=meta["colour"], holds=meta["holds"],
                             onsets=sum(len(v) for v in meta["flashes"].values()))
        rec["render_notes"] = compact(notes)
        # how the matcher saw the drawn notes, against how it saw the real ones on the same frames
        rows_r, qs_r = pass_peaks(rp[1], with_q=True)
        rows_0, qs_0 = pass_peaks(got[1], with_q=True)
        diag = {}
        for name, rows_, qs_ in (("real", rows_0, qs_0), ("render", rows_r, qs_r)) if len(rows_r) == len(rows_0) else ():
            M.peaks = rows_
            ii, nn, AA = M._pairs(M.astar, M.ppb, M.K, margin=4)
            d, _ = M._nearest(ii, nn, AA)
            cand = rows_[ii, M.n_col[nn], :]
            k = np.argmin(np.where(np.isnan(cand), np.inf, np.abs(cand - AA[:, None])), axis=1)
            q = qs_[ii, M.n_col[nn], k]
            hit = d <= 3
            diag[name] = dict(frame_recall=float(hit.mean()) if len(d) else 0.0,
                              q_median=float(np.nanmedian(q[hit])) if hit.any() else None,
                              peaks_per_frame=float(np.sum(~np.isnan(rows_)) / max(1, len(rows_))))
        rec["diag"] = diag
        if not rec["ts_equal"]:
            raise RuntimeError("the render's frames are not the real pass's (%d against %d)" % tuple(rec["frames"]))
        rec["status"] = "OK"
        log("  render F1 %.4f  frames %s  frame recall real %.3f render %.3f (%.0fs)" % (
            rec["render"]["f1"], rec["frames"], diag["real"]["frame_recall"], diag["render"]["frame_recall"], time.time() - t0))
    except Exception as ex:
        import traceback
        rec["why"] = "%s: %s" % (type(ex).__name__, str(ex)[:300])
        rec["trace"] = traceback.format_exc()[-2000:]
        log("  FAILED: " + rec["why"])
    rec["seconds"] = round(time.time() - t0, 1)
    write_gz_json(os.path.join(out, "record.json.gz"), rec)
    return rec


def load_record(rev, stamp, chart):
    return read_gz_json(os.path.join(record_dir(rev, stamp, chart), "record.json.gz"))


# ---------------------------------------------------------------- the plan, frozen before any render is graded

PLAN_VERSION = "v2"
# v2 keeps v1's salt: the charts are drawn in v1's order. Its split is not v1's coin flip: the pins
# (below) take 232 of the 304 population charts and leave 41 components, too few to halve and still
# draw four per quintile, so every unpinned component is holdout and dev is the pinned side, which
# holds v1's 20 dev charts (all named in docs/STATUS.md by now) and everything development touched.
SALT = "sandbox-v1-2026-09-28"
PER_QUINTILE = 4
CANARY_FILE = "sources/benchmark/canary-v1.json"
CANARY_SHA = "557f02807f233f3571210de8183843d39617a7fe5322a30b9860c23207a0a500"
# bucket #5's own scan (bench.named_in_docs): where a chart counts as named in the docs or the code
DOC_GLOBS = ("docs", "README.md", "CLAUDE.md", "tools", "work/loop-buckets-2026-09-26.txt")
# Charts outside the dev set that sandbox development read before plan v2 was frozen, from an audit of
# every script under work/sandbox-1-scratch and every debug record under work/sandbox. Every debug
# render and every script that read a chart's footage after the v1 freeze asserted a dev chart, but
# one: t_smoke.py (00:17) took its chart from the command line and kept no record of which (the only
# chart its folder names then is Bee S10, dev). Four scripts before the freeze read every tune chart
# alike and no footage (cells.py, gimmicks.py: note characters and gimmick tags; t_timing.py: the timing
# model against the converter's row times; realf1.py: the bench records' real F1, which the plan itself
# records). Before the freeze, t_calib.py and t_calib2.py read these three charts' footage passes:
TOUCHED = {
    "%X (Percent X) D13": "t_calib.py, 2026-09-28 00:06, before the v1 freeze: the position model's calibration",
    "%X (Percent X) S20": "t_calib.py, 2026-09-28 00:06, before the v1 freeze: the position model's calibration",
    "1949 D22": "t_calib.py / t_calib2.py, 2026-09-28 00:06-00:07, before the v1 freeze: its dropped frame "
                "motivated the per-frame clock r1 keeps",
}
V2_REASON = ("plan v1's split ignored bucket #5's named and sentinel flags (8 of its 20 holdout charts are named in "
             "docs or code, or sentinels, which the cross-cutting rules keep tune-only), and development before its "
             "freeze read charts whose components landed in its holdout (%X (Percent X) S18 shares e4dc2feb23f27900 "
             "with D13 and S20; 1949 D22's component hashed to holdout). Found by bucket #7's verification round 1 "
             "while no holdout record had been read.")


def plan_path(version=PLAN_VERSION):
    return os.path.join(PLAN_DIR, "plan-%s.json" % version)


def load_plan(version=PLAN_VERSION):
    p = A.load_json(plan_path(version))
    if p is None:
        die("no sandbox plan %s: run `render_sim.py plan` first" % version)
    body = dict(p)
    body.pop("sha256", None)
    if digest(body) != p.get("sha256"):
        die("sources/sandbox/plan-%s.json does not hash to the sha256 it records: edited after the freeze" % version)
    return p


def u_of(*parts):
    return int(hashlib.sha256("\0".join((SALT,) + parts).encode("utf-8")).hexdigest()[:8], 16) / 2.0 ** 32


def family_of(chart):
    """bench.family_of, verbatim: the title without its chart token, its SHORT CUT / FULL SONG / REMIX and
    PIU Edit markers, folded to ASCII, cut to its first two words."""
    title = chart.rsplit(" ", 1)[0]
    t = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"-\s*(short cut|full song|remix)\s*-", " ", t)
    t = re.sub(r"\(\s*piu edit\s*\)", " ", t)
    toks = re.findall(r"[a-z0-9]+", t)
    return " ".join(toks[:2]) if toks else title


def named_in_docs(names):
    """bench.named_in_docs over THIS tree: every chart name that appears in the docs, the code or the loop
    plan (whole-name matches)."""
    text = []
    for g in DOC_GLOBS:
        p = os.path.join(ROOT, g)
        if os.path.isfile(p):
            text.append(open(p, encoding="utf-8", errors="replace").read())
        elif os.path.isdir(p):
            for base, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in ("__pycache__", "atlas-combo", "atlas-combo-p2")]
                for f in files:
                    if f.endswith((".md", ".py", ".txt")) and not f.startswith("bench"):
                        text.append(open(os.path.join(base, f), encoding="utf-8", errors="replace").read())
    blob = "\n".join(text)
    out = set()
    for n in names:
        for form in {n, n.replace("\\:", ":")}:
            if form in blob and re.search(r"(?<![\w])" + re.escape(form) + r"(?![\w])", blob):
                out.add(n)
    return out


def bench_canaries():
    """Bucket #5's frozen canary list (bench_file), checked against the sha256 it was frozen at."""
    c = bench_file(CANARY_FILE, "canary list")
    body = dict(c)
    body.pop("sha256", None)
    if digest(body) != c.get("sha256") or c.get("sha256") != CANARY_SHA:
        die("bucket #5's canary list does not hash to %s" % CANARY_SHA[:16])
    return c["charts"]


def pinned_components(m):
    """Plan v2's pins: component -> {chart: [why, ...]} for every component that goes to dev whatever its
    hash says (any stratum's chart pins its component, as bucket #5's own split rule does)."""
    rows = m["charts"]
    named_now = named_in_docs(sorted({r["chart"] for r in rows}))
    can = bench_canaries()
    c_fam, c_vid, c_ssc = {family_of(c["chart"]) for c in can}, {c["vid"] for c in can}, {c["ssc_rel"] for c in can}
    pins = {}
    for r in rows:
        why = []
        if r.get("named"):
            why.append("named in docs/code (bucket #5's flag)")
        if r["chart"] in named_now:
            why.append("named in docs/code at the v2 freeze")
        if r.get("sentinel"):
            why.append("bucket #5 sentinel (%s)" % ", ".join(r["sentinel"]))
        if r.get("family") in c_fam or r.get("vid") in c_vid or r.get("ssc_rel") in c_ssc:
            why.append("shares a title family, video or song file with a bucket #5 canary")
        if r["chart"] in TOUCHED:
            why.append("read by sandbox development: " + TOUCHED[r["chart"]])
        if why and r.get("component"):
            pins.setdefault(r["component"], {})[r["chart"]] = why
    return pins


def written_records(chart):
    """The record folders any sandbox render (any revision, debug ones included) made for a chart:
    existence only, nothing is opened."""
    if not os.path.isdir(SANDBOX):
        return []
    return sorted(d for d in os.listdir(SANDBOX) if os.path.isdir(os.path.join(SANDBOX, d, chart_id(chart))))


def cmd_plan(args):
    version = args.version or PLAN_VERSION
    if version not in ("v1", "v2"):
        die("plan versions: v1, v2")
    if os.path.exists(plan_path(version)) and not args.dry_run:
        die("plan %s is frozen already; a new plan is a new version" % version)
    if version != "v1" and not args.dry_run and any(r["kind"] == "look" for r in read_runs()):
        die("a held-out look has been taken: a new split now would be chosen knowing its result")
    m = bench_manifest()
    rows = [r for r in m["charts"] if r["stratum"] == "truth" and r["split"] == "tune"]
    pending = set(m.get("identity_pending") or [])
    pop, excluded = [], {}
    for r in sorted(rows, key=lambda r: r["chart"]):
        why = []
        if r["chart"] in pending:
            why.append("identity pending (bucket #2)")
        if G.footage_corrupt_reason(r["vid"], r["band"]):
            why.append("footage corrupt")
        ck = os.path.join(ROOT, *r["pass_file"].split("/"))
        if not os.path.exists(ck) or sha256_file(ck) != r["pass_sha"]:
            why.append("pinned pass missing or changed")
        if not os.path.exists(os.path.join(ROOT, "videos", r["vid"] + ".mp4")):
            why.append("video missing")
        if not os.path.exists(R.field_path(r["vid"], r["band"], int(r["ncols"]), r["side"])):
            why.append("no cached field fit")
        base = baseline_record(r["chart"])
        if not base or base.get("status") != "OK":
            why.append("no bench baseline record")
        if why:
            excluded[r["chart"]] = why
            continue
        ssc, blk, fn, holds = truth_of(r)
        fakes = {int(c): v for c, v in (blk.get("fakes") or {}).items()}
        g = grade(as_notes(base["notes"]), fn, holds, fakes, int(r["ncols"]), align=base["align_own"][:2])
        pop.append(dict(chart=r["chart"], component=r["component"], vid=r["vid"], real_f1=round(g["f1"], 6), file=g["file"]))
    edges = [float(x) for x in np.percentile([p["real_f1"] for p in pop], [20, 40, 60, 80])]
    pins = pinned_components(m) if version != "v1" else {}
    for p in pop:
        p["quintile"] = int(np.searchsorted(edges, p["real_f1"], side="right"))
        if version == "v1":
            p["set"] = "holdout" if u_of("component", p["component"]) < 0.5 else "dev"
        else:
            p["set"] = "dev" if p["component"] in pins else "holdout"

    def draw(s):
        out, used = [], set()
        for qn in range(5):
            cand = sorted((p for p in pop if p["set"] == s and p["quintile"] == qn), key=lambda p: u_of("chart", p["chart"]))
            n = 0
            for p in cand:
                if p["component"] in used:
                    continue
                out.append(dict(chart=p["chart"], real_f1=p["real_f1"], quintile=qn, component=p["component"], vid=p["vid"]))
                used.add(p["component"])
                n += 1
                if n == PER_QUINTILE:
                    break
        return out
    chosen = {"holdout": draw("holdout")}
    split_rule = ("by bucket #5's component (title family + video + song file): u = sha256(salt NUL 'component' NUL id)[:8]/2^32; "
                  "u < 0.5 holdout, else dev. Selection: per quintile of real F1 over the population, the first %d charts "
                  "of each set in sha256(salt NUL 'chart' NUL name) order, at most one chart per component in a set" % PER_QUINTILE)
    plan = dict(version=version, salt=SALT, created=time.strftime("%Y-%m-%d %H:%M"),
                bench=dict(manifest_sha=BENCH_SHA, ref=BENCH_REF, baseline_key=BASELINE_KEY, split="tune"))
    if version == "v1":
        chosen["dev"] = draw("dev")
    else:
        v1 = load_plan("v1")
        if [round(e, 9) for e in v1["quintile_edges"]] != [round(e, 9) for e in edges] or v1["population"] != len(pop):
            die("the population moved since plan v1 (edges or size): v2 cannot keep v1's dev set")
        if len(pins) == 0:
            die("no component is pinned: the named/sentinel scan found nothing")
        where = {p["chart"]: p for p in pop}
        for d in v1["dev"]:
            if where.get(d["chart"], {}).get("set") != "dev":
                die("v1 dev chart %s is not dev under v2" % d["chart"])
        chosen["dev"] = [dict(d) for d in v1["dev"]]
        seen = {p["chart"]: written_records(p["chart"]) for p in chosen["holdout"]}
        seen = {c: w for c, w in seen.items() if w}
        if seen and not args.dry_run:
            die("holdout charts of v2 have sandbox records already (%s): the holdout must be frozen before any is written"
                % "; ".join("%s: %s" % (c, ", ".join(w)) for c, w in sorted(seen.items())))
        held = {p["chart"] for p in chosen["holdout"]}
        plan["supersedes"] = dict(version="v1", sha256=v1["sha256"], why=V2_REASON)
        split_rule = ("by bucket #5's component (title family + video + song file): a component is dev when any chart of it "
                      "(any stratum) is named in the docs or the code (bucket #5's flag, or the same scan over this tree at "
                      "the freeze), is a bucket #5 sentinel, shares a title family, video or song file with a bucket #5 "
                      "canary, or was read by sandbox development (render_sim.TOUCHED); every other component is holdout "
                      "(no coin flip: the pins leave too few components to halve). Dev: v1's 20 dev charts, unchanged "
                      "(every one is pinned, and r1 rendered or queued them before v2). Holdout: "
                      + split_rule.split("Selection: ", 1)[1].replace("of each set", "of the holdout set")
                      + " (v1's salt, so v1's order)")
        plan["pins"] = {c: w for c, w in sorted(pins.items()) if any(p["component"] == c for p in pop)}
        # each moved chart with the charts of its component that pinned it, and why (or why it was not drawn)
        plan["v1_holdout_moved"] = {p["chart"]: pins.get(p["component"]) or {"-": ["not drawn under v2 (order or component)"]}
                                    for p in v1["holdout"] if p["chart"] not in held}
        plan["v1_holdout_kept"] = sorted(p["chart"] for p in v1["holdout"] if p["chart"] in held)
        plan["v1_holdout_records_at_freeze"] = {p["chart"]: written_records(p["chart"]) for p in v1["holdout"]
                                                if written_records(p["chart"])}
    plan.update(population_rule="bucket #5 manifest v1, stratum truth, split tune; out: identity pending, corrupt footage, "
                                "a pinned pass missing or changed, no video, no cached field fit, no baseline record",
                split_rule=split_rule,
                real_f1_rule="F1 at 45 ms of the bench baseline record (key %s) under its own alignment, fakes set aside" % BASELINE_KEY,
                quintile_edges=edges, population=len(pop), excluded=excluded,
                sets={s: sum(1 for p in pop if p["set"] == s) for s in ("dev", "holdout")},
                dev=chosen["dev"], holdout=chosen["holdout"],
                gate=dict(set="holdout", spearman_min=0.7, statistic="Spearman rank correlation of per-chart render F1 against real F1",
                          mix=dict(classes=["tailcap", "seen_twice", "timing"], basis="share of all extras, pooled over the set",
                                   tol_abs=0.10),
                          failure_scores_zero=True, revisions_max=3, looks_max=3,
                          looks_rule="one held-out look per registered revision, logged in sources/sandbox/runs.jsonl"),
                synthetic_rule="synthetic numbers are reported in their own column and never enter a ship, a certification or a credit")
    if version != "v1":
        plan["gate"].update(real_side="a holdout record counts only if its real side reproduced the bench record "
                                      "(real_same_as_bench); otherwise the look refuses, or scores it zero when told to",
                            holdout_output="the look and the holdout report print aggregates only, never a chart")
    plan["sha256"] = digest(plan)
    print("plan %s: population %d (dev %d, holdout %d), excluded %d; quintile edges %s" % (
        version, len(pop), plan["sets"]["dev"], plan["sets"]["holdout"], len(excluded), [round(e, 4) for e in edges]))
    if version != "v1":
        print("pinned to dev: %d components holding %d population charts; v1 holdout moved %d, kept %d" % (
            len(plan["pins"]), sum(1 for p in pop if p["component"] in pins), len(plan["v1_holdout_moved"]),
            len(plan["v1_holdout_kept"])))
    for s in ("dev", "holdout"):
        print("%s: %d charts" % (s, len(chosen[s])))
        for p in chosen[s]:
            print("   q%d  %.4f  %s" % (p["quintile"], p["real_f1"], p["chart"]))
    if args.dry_run:
        return 0
    os.makedirs(PLAN_DIR, exist_ok=True)
    A.write_json(plan_path(version), plan, indent=1, ensure_ascii=False)
    row = dict(kind="freeze", plan=version, plan_sha=plan["sha256"], bench=BENCH_SHA)
    if version != "v1":
        row.update(supersedes="v1", why=V2_REASON, holdout_records_read=0,
                   v1_holdout_moved=sorted(plan["v1_holdout_moved"]),
                   v1_holdout_records_at_freeze=sorted(plan["v1_holdout_records_at_freeze"]))
    append_run(row)
    return 0


# ---------------------------------------------------------------- the hash-chained ledger

def read_runs():
    if not os.path.exists(RUNS):
        return []
    return [json.loads(l) for l in open(RUNS, encoding="utf-8") if l.strip()]


def append_run(row):
    runs = read_runs()
    row = dict(row, at=time.strftime("%Y-%m-%d %H:%M:%S"), prev=runs[-1]["sha"] if runs else None)
    row["sha"] = digest(row)
    text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in runs + [row])
    os.makedirs(PLAN_DIR, exist_ok=True)
    A.write_text(RUNS, text, encoding="utf-8", newline="\n")
    return row


def cmd_chain(args):
    runs, prev = read_runs(), None
    for k, r in enumerate(runs):
        body = dict(r)
        sha = body.pop("sha")
        if body.get("prev") != prev or digest(body) != sha:
            die("sources/sandbox/runs.jsonl breaks at row %d" % (k + 1))
        prev = sha
    print("%d rows, chain holds%s" % (len(runs), ", head " + prev[:16] if prev else ""))
    return 0


def registered(rev):
    return [r for r in read_runs() if r["kind"] == "register" and r["rev"] == rev]


def candidate_stamp(path):
    """The renderer stamp a candidate module would register with: the module is imported (with this tree's
    tools on the path) and asked."""
    import importlib.util
    name = "render_sim_candidate_" + hashlib.sha1(os.path.abspath(path).encode("utf-8")).hexdigest()[:8]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod            # inspect finds a class's source through its module
    spec.loader.exec_module(mod)
    return mod.renderer_stamp()


def read_path():
    """The extractor path renders read back through, which the real side's baseline must match: BASELINE_KEY's
    bench records were made by the original extractor, note_extract._read without bucket #5's post_decode."""
    if hasattr(NX, "post_decode"):
        die("this tree's note_extract has bucket #5's post_decode (main since 94b24bc): its real side would not "
            "reproduce baseline %s, made by the original extractor, so every record would be REAL_DRIFT. Render "
            "from a tree without it, or re-key the baseline to bench records made on the post_decode path first" % BASELINE_KEY)
    return "note_extract._read, pre-merge (no post_decode)"


def looks_taken(runs=None):
    return sum(1 for r in (runs if runs is not None else read_runs()) if r["kind"] == "look")


def next_rev(rev):
    m = re.fullmatch(r"r(\d+)", rev)
    return "r%d" % (int(m.group(1)) + 1) if m else None


def cmd_candidate(args):
    """Pin a candidate revision in the ledger before a held-out look, so that what is registered after the
    look can be checked against what was chosen before it."""
    if registered(args.rev):
        die("%s is registered already: a candidate is recorded before its registration" % args.rev)
    files = {f.replace(os.sep, "/"): sha256_file(f) for f in args.files}
    row = dict(kind="candidate", rev=args.rev, files=files, note=args.note or "",
               looks_before=sum(1 for r in read_runs() if r["kind"] == "look"))
    if args.stamp_module:
        row["stamp_module"] = args.stamp_module.replace(os.sep, "/")
        row["stamp_module_sha"] = sha256_file(args.stamp_module)
        row["stamp"] = candidate_stamp(args.stamp_module)
    row = append_run(row)
    print("candidate %s recorded (%d files%s)" % (args.rev, len(files), ", stamp " + row["stamp"] if row.get("stamp") else ""))
    return 0


def cmd_register(args):
    load_plan()
    if registered(args.rev):
        die("%s is registered already (stamp %s); a changed renderer is a new revision" % (args.rev, registered(args.rev)[-1]["stamp"]))
    revs = sorted({r["rev"] for r in read_runs() if r["kind"] == "register"})
    if len(revs) >= load_plan()["gate"]["revisions_max"]:
        die("the plan allows %d renderer revisions and %d are registered" % (load_plan()["gate"]["revisions_max"], len(revs)))
    stamp = renderer_stamp()
    row = dict(kind="register", rev=args.rev, stamp=stamp, scorer=scorer_stamp(), note=args.note or "",
               read_path=read_path(), baseline_key=BASELINE_KEY)
    cand = [r for r in read_runs() if r["kind"] == "candidate" and r["rev"] == args.rev and r.get("stamp")]
    if cand:
        row.update(candidate=cand[-1]["sha"], as_candidate=cand[-1]["stamp"] == stamp)
        if not row["as_candidate"] and not args.note:
            die("the renderer stamps %s, not the candidate's %s (recorded %s): register it with a --note saying what "
                "changed and on which dev evidence" % (stamp, cand[-1]["stamp"], cand[-1]["at"]))
    # how many held-out looks the design was fixed after: the pinned candidate's count when it registers as
    # the candidate, else every look taken so far (a design changed after a look is informed by it)
    row["designed_after_looks"] = cand[-1].get("looks_before", 0) if cand and row["as_candidate"] else looks_taken()
    row = append_run(row)
    print("registered %s at %s%s" % (args.rev, row["stamp"], "" if not cand else
                                     " (as the candidate)" if row["as_candidate"] else " (NOT as the candidate)"))
    return 0


def stamp_of(rev):
    reg = registered(rev)
    if not reg:
        die("%s is not registered: `render_sim.py register --rev %s` first" % (rev, rev))
    if reg[-1]["stamp"] != renderer_stamp():
        die("the renderer no longer stamps %s as registered for %s (now %s)" % (reg[-1]["stamp"], rev, renderer_stamp()))
    return reg[-1]["stamp"]


def cmd_render(args):
    load_plan()
    stamp = stamp_of(args.rev)
    read_path()
    m = bench_manifest()
    row = next((r for r in m["charts"] if r["chart"] == args.chart), None)
    plan = load_plan()
    if row is not None and args.chart in (plan.get("v1_holdout_moved") or {}):
        # a job queued under plan v1 for a holdout chart that v2 moved to dev: nothing to render
        print("VERDICT: WITHDRAWN (plan %s moved it out of the holdout)" % plan["version"])
        return 0
    if row is None or args.chart not in {p["chart"] for p in plan["dev"] + plan["holdout"]}:
        die("%s is not a chart of the sandbox plan" % args.chart)
    held = args.chart in {p["chart"] for p in plan["holdout"]}
    quiet = (lambda s: None) if held else print
    print("render %s (%s, %s)" % (args.chart, args.rev, "holdout" if held else "dev"))
    rec = render_chart(row, args.rev, stamp, log=quiet)
    if rec["status"] != "OK":
        print("VERDICT: RENDER_FAILED")
        return 1
    print("VERDICT: RENDERED")
    return 0


def cmd_jobs(args):
    plan = load_plan()
    stamp_of(args.rev)
    lines = []
    for p in plan[args.set]:
        lines.append(json.dumps(dict(id="%s-%s" % (args.set, chart_id(p["chart"])),
                                     cmd=["{py}", "{tools}/render_sim.py", "render", "--rev", args.rev, "--chart", p["chart"]],
                                     timeout=args.timeout, meta=dict(chart=p["chart"], set=args.set)), ensure_ascii=False))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    A.write_text(args.out, "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("%d jobs -> %s" % (len(lines), args.out))
    return 0


def spearman(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)

    def rank(v):
        order = np.argsort(v, kind="mergesort")
        r = np.empty(len(v))
        r[order] = np.arange(len(v))
        for val in np.unique(v):                      # ties share their mean rank
            idx = np.nonzero(v == val)[0]
            if len(idx) > 1:
                r[idx] = r[idx].mean()
        return r
    rx, ry = rank(x), rank(y)
    if rx.std() == 0 or ry.std() == 0:
        return 0.0
    return float(np.corrcoef(rx, ry)[0, 1])


def record_status(rec, scorer):
    """A record's standing at evaluation: OK only if it rendered, its real side reproduced the bench record
    (a shared cache another loop rewrote would otherwise mix old and new real reads), and it was graded by
    the scorer its revision registered."""
    if rec is None:
        return "MISSING"
    if rec.get("status") != "OK":
        return rec.get("status", "FAIL")
    if rec.get("real_same_as_bench") is not True:
        return "REAL_DRIFT"
    if rec.get("scorer") != scorer:
        return "SCORER_CHANGED"
    return "OK"


def evaluate(rev, stamp, charts):
    """Per chart real and render F1 (a failed, missing, drifted or re-scored render scores zero), the
    Spearman, the mix."""
    scorer = registered(rev)[-1]["scorer"]
    per, mix_r, mix_s = [], collections.Counter(), collections.Counter()
    for p in charts:
        rec = load_record(rev, stamp, p["chart"])
        status = record_status(rec, scorer)
        ok = status == "OK"
        rf = rec["render"]["f1"] if ok else 0.0
        per.append(dict(chart=p["chart"], real_f1=p["real_f1"], render_f1=rf, status=status,
                        real_classes=(rec or {}).get("real", {}).get("classes"), render_classes=rec["render"]["classes"] if ok else None,
                        diag=(rec or {}).get("diag"), calib=(rec or {}).get("calib"), same=(rec or {}).get("real_same_as_bench")))
        if ok:
            for k, v in rec["real"]["classes"].items():
                mix_r[k.split(":")[0]] += v
            for k, v in rec["render"]["classes"].items():
                mix_s[k.split(":")[0]] += v
    rho = spearman([x["real_f1"] for x in per], [x["render_f1"] for x in per])
    tr, ts_ = sum(mix_r.values()), sum(mix_s.values())
    shares = {b: dict(real=mix_r[b] / tr if tr else 0.0, render=mix_s[b] / ts_ if ts_ else 0.0) for b in BINS}
    return per, rho, shares, dict(real=dict(mix_r), render=dict(mix_s))


def verdict(plan, rho, shares, per):
    g = plan["gate"]
    fails = []
    if rho < g["spearman_min"]:
        fails.append("Spearman %.3f < %.2f" % (rho, g["spearman_min"]))
    for c in g["mix"]["classes"]:
        d = abs(shares[c]["render"] - shares[c]["real"])
        if d > g["mix"]["tol_abs"]:
            fails.append("%s share %.3f vs real %.3f (|d| %.3f > %.2f)" % (c, shares[c]["render"], shares[c]["real"], d, g["mix"]["tol_abs"]))
    return ("PASS" if not fails else "FAIL"), fails


def print_eval(per, rho, shares, counts, per_chart=True):
    """per_chart=False (every holdout print): aggregates only - no chart, and no per-chart line whose real
    F1 would name it through the plan."""
    if per_chart:
        for x in sorted(per, key=lambda x: x["real_f1"]):
            d = x.get("diag") or {}
            print("  %-44s real %.4f  render %.4f  %s%s" % (x["chart"][:44], x["real_f1"], x["render_f1"], x["status"],
                  "  frame-recall %.3f/%.3f q %.3f/%.3f" % (d["real"]["frame_recall"], d["render"]["frame_recall"],
                                                          d["real"]["q_median"] or 0, d["render"]["q_median"] or 0) if d else ""))
    else:
        print("  records: %s" % ", ".join("%s %d" % kv for kv in sorted(collections.Counter(x["status"] for x in per).items())))
    print("  Spearman %.3f over %d charts" % (rho, len(per)))
    for b in BINS:
        print("  %-11s real %.3f  render %.3f" % (b, shares[b]["real"], shares[b]["render"]))
    print("  extras real %s / render %s" % (sum(counts["real"].values()), sum(counts["render"].values())))


def cmd_report(args):
    plan = load_plan()
    stamp = stamp_of(args.rev)
    held = args.set == "holdout"
    if held and not any(r["kind"] == "look" and r["rev"] == args.rev for r in read_runs()):
        die("the holdout set is reported only after its look (`render_sim.py look --rev %s`)" % args.rev)
    per, rho, shares, counts = evaluate(args.rev, stamp, plan[args.set])
    print("%s %s (stamp %s): %d charts, %d counted" % (args.rev, args.set, stamp, len(per), sum(1 for x in per if x["status"] == "OK")))
    print_eval(per, rho, shares, counts, per_chart=not held)
    if args.json:
        out = dict(rev=args.rev, stamp=stamp, set=args.set, spearman=rho, shares=shares, counts=counts,
                   statuses=dict(collections.Counter(x["status"] for x in per)))
        if not held:
            out["per"] = per
        A.write_json(args.json, out, indent=1)
    return 0


def cmd_look(args):
    plan = load_plan()
    stamp = stamp_of(args.rev)
    runs = read_runs()
    if any(r["kind"] == "look" and r["rev"] == args.rev for r in runs):
        die("%s has had its held-out look" % args.rev)
    if sum(1 for r in runs if r["kind"] == "look") >= plan["gate"]["looks_max"]:
        die("the plan allows %d held-out looks" % plan["gate"]["looks_max"])
    missing = [p["chart"] for p in plan["holdout"] if load_record(args.rev, stamp, p["chart"]) is None]
    if missing:
        die("%d holdout charts have no record under %s yet (a failed render is a record and scores zero; a missing one is not run)" % (len(missing), args.rev))
    scorer = registered(args.rev)[-1]["scorer"]
    st = {p["chart"]: record_status(load_record(args.rev, stamp, p["chart"]), scorer) for p in plan["holdout"]}
    rescored = sorted(c for c, s in st.items() if s == "SCORER_CHANGED")
    if rescored:
        die("%d holdout records were graded by another scorer than %s registered (%s): re-render them" % (
            len(rescored), args.rev, ", ".join(rescored)))
    drift = sorted(c for c, s in st.items() if s == "REAL_DRIFT")
    if drift and not args.drift_scores_zero:
        die("%d holdout records' real side did not reproduce the bench record - a shared cache changed under them (%s): "
            "re-render them, or take the look with --drift-scores-zero to score them zero" % (len(drift), ", ".join(drift)))
    # The next revision's design is fixed before this look, or it is logged as informed by it: one holdout
    # serves every revision, so a design chosen after a look is chosen knowing that look's aggregates.
    looks = looks_taken(runs)
    revs = sorted({r["rev"] for r in runs if r["kind"] == "register"})
    final = len(revs) >= plan["gate"]["revisions_max"] or looks + 1 >= plan["gate"]["looks_max"]
    nxt = next_rev(args.rev)
    if final or nxt is None:
        next_design = "none (the last look the plan allows)" if final else "none (%s names no next revision)" % args.rev
    elif registered(nxt):
        next_design = "%s registered before this look" % nxt
    else:
        pin = [r for r in runs if r["kind"] == "candidate" and r["rev"] == nxt and r.get("stamp") and r.get("looks_before", 0) == looks]
        if pin:
            next_design = "%s candidate %s pinned before this look" % (nxt, pin[-1]["sha"][:16])
        elif args.next_adaptive:
            next_design = "ADAPTIVE: %s is designed after this look and its own look is informed by it" % nxt
        else:
            die("%s's design is not fixed: pin its candidate first (`render_sim.py candidate --rev %s --files ... --stamp-module M`), "
                "or take the look with --next-adaptive to log that %s will be designed knowing it" % (nxt, nxt, nxt))
    designed = registered(args.rev)[-1].get("designed_after_looks", 0)
    per, rho, shares, counts = evaluate(args.rev, stamp, plan["holdout"])
    v, fails = verdict(plan, rho, shares, per)
    append_run(dict(kind="look", rev=args.rev, stamp=stamp, set="holdout", plan=plan["version"], n=len(per), spearman=round(rho, 4),
                    shares={b: {k: round(x, 4) for k, x in s.items()} for b, s in shares.items()},
                    failed=sum(1 for x in per if x["status"] != "OK"), drift_scored_zero=len(drift), verdict=v, fails=fails,
                    designed_after_looks=designed, next_design=next_design))
    print("%s holdout look (plan %s): %s" % (args.rev, plan["version"], v))
    print("  %s was designed after %d held-out look(s)%s; next revision: %s" % (
        args.rev, designed, "" if not designed else " - this look is adaptively informed", next_design))
    print_eval(per, rho, shares, counts, per_chart=False)
    for f in fails:
        print("  FAIL: " + f)
    return 0


def main():
    ap = argparse.ArgumentParser(description="the synthetic render sandbox (loop bucket #7)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--version", choices=("v1", "v2"))
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("candidate")
    p.add_argument("--rev", required=True)
    p.add_argument("--files", nargs="+", required=True)
    p.add_argument("--stamp-module")
    p.add_argument("--note")
    p = sub.add_parser("register")
    p.add_argument("--rev", required=True)
    p.add_argument("--note")
    p = sub.add_parser("render")
    p.add_argument("--rev", required=True)
    p.add_argument("--chart", required=True)
    p = sub.add_parser("jobs")
    p.add_argument("--rev", required=True)
    p.add_argument("--set", choices=("dev", "holdout"), required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--timeout", type=int, default=7200)
    p = sub.add_parser("report")
    p.add_argument("--rev", required=True)
    p.add_argument("--set", choices=("dev", "holdout"), default="dev")
    p.add_argument("--json")
    p = sub.add_parser("look")
    p.add_argument("--rev", required=True)
    p.add_argument("--drift-scores-zero", action="store_true")
    p.add_argument("--next-adaptive", action="store_true")
    sub.add_parser("chain")
    args = ap.parse_args()
    return dict(plan=cmd_plan, candidate=cmd_candidate, register=cmd_register, render=cmd_render, jobs=cmd_jobs,
                report=cmd_report, look=cmd_look, chain=cmd_chain)[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
