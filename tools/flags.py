# Where to look: the seconds of an extraction a reviewer should be shown, from the footage alone.
#
# The count gate cannot choose columns (248 of 581 rule-passing edits on exact files leave the
# count where it was), so a candidate the extractor proposes has to be looked at - and a whole
# chart is too much to look at. A flag names a window of video time, the columns in it and why,
# and nothing else: which way the candidate is wrong is the reviewer's job, and what the file
# says is nobody's job here.
#
# THIS TOOL NEVER READS A STEPFILE. Its inputs are a video's cached sprite pass (the extraction,
# its receptor flashes and lane rails), the video's cached counter scan, and the lane fit - all of
# them things the footage said. It takes no file argument at all: the subject is named by its video,
# band, side, width and duration. That is what lets a flag's recall be measured against the files
# honestly: a rule that could see the file could point at its differences, and would look perfect
# on exactly the charts where it will be used least. `ratchet` proves it on every run: the flags
# are computed twice, once normally and once from a shadow checkout where simfiles/ does not exist
# (and any open under a real simfiles/ is refused), and the two outputs must be identical, byte for
# byte. Both runs are read-only (atomicio.forbid_writes): a cache that is missing is a refusal,
# never a decode - flags are computed from what has already been read.
#
# The classes (the first eight are bucket #8 of the 2026-09-26 loop plan; short-streak is revision 2's):
#   combo-stretch    the counter moved by a different amount than the extraction has rows between
#                    two quiet reads (combo_check's judge, on every quiet stretch; a stretch a lane
#                    rail crosses is flagged only when the rows EXCEED the counter, since its ticks
#                    belong to the chart)
#   off-grid         a row that sits on neither the 12th- nor the 16th-of-a-beat lattice of the tempo
#                    its own neighbourhood aligns best on
#   short-rail       a hold whose rail ran under 0.10 s or read thin (lane occupancy under 0.55)
#   jack             two notes in one column under 150 ms apart, or a short hold whose end lands on
#                    a flash of its own column (a second tap swallowed into the rail)
#   triplet-snap     a row on a triplet position of the local lattice, alone among 16th-lattice rows
#   judgement-lane   the middle lanes the judgement text covers: a flash there with no note while
#                    another column has one (a lost jump partner), a note there on a short streak, a
#                    hole in a regular stream, and in a regular stream a thin row (fewer notes than its
#                    neighbours: a lost note) or a thick one (more: an added one)
#   adjacent-lane    a note on a short streak (ADJ_FRAMES) whose own receptor did not flash but a
#                    neighbour's did, unexplained; two notes in adjacent lanes at one instant where one
#                    is a short streak
#   mirror           an 8-second stretch where a column holds almost nothing and its mirror column
#                    is busy (a lane fit off by a lane looks exactly like that)
#   short-streak     a note outside the judgement lanes that the sprite tracker followed for
#                    STREAK_FRAMES frames or fewer (inside them it is judgement-lane's short streak):
#                    the extractor-confidence baseline's own signal, taken note by note rather than
#                    averaged over a second
#
# Every flag carries a score in [0, 1]: since revision 1 (2026-09-28) its sub-kind's rate of
# extraction errors per second of window, fitted on tune charts (RATE), over RATE_SCALE. `select`
# takes flags by score until a share of the chart's note span is covered, which is how recall "at
# 10% budget" is measured. Two baselines ride along for the comparison the bucket requires:
# density-only (the busiest seconds) and extractor-confidence (the seconds whose streaks were
# shortest).
#
#   python -X utf8 -B tools/flags.py run --spec <vid>:<band>:<side>:<cols>:<dur>[:<atlas>] [--out f.json]
#   python -X utf8 -B tools/flags.py ratchet --spec ... [--spec ...]
#
# <atlas> is `p2` for the Phoenix 2 counter font (tools/atlas-combo-p2), else the default atlas.
# Output is deterministic JSON: no clock, no paths outside the repository, floats to the ms.
import os
import sys

# The ratchet's second run hides every real simfiles/ from this process before anything else is
# imported, so no import-time read can slip past it.
_BLOCK = [p for p in os.environ.get("PSF_FLAGS_BLOCK", "").split(os.pathsep) if p]
if _BLOCK:
    _blocked = [os.path.normcase(os.path.realpath(p)) for p in _BLOCK]

    def _hide(event, args):
        if event in ("open", "os.listdir", "os.scandir", "os.walk", "glob.glob"):
            p = args[0] if args else None
            if isinstance(p, (str, bytes, os.PathLike)):
                q = os.path.normcase(os.path.realpath(os.fsdecode(p)))
                if any(q == b or q.startswith(b + os.sep) for b in _blocked):
                    raise FileNotFoundError("flags ratchet: simfiles/ is absent in this run (%s)" % q)
    sys.addaudithook(_hide)

import argparse    # noqa: E402
import ast         # noqa: E402
import bisect      # noqa: E402
import builtins    # noqa: E402
import hashlib     # noqa: E402
import inspect     # noqa: E402
import json        # noqa: E402
import subprocess  # noqa: E402
import tempfile    # noqa: E402
import textwrap    # noqa: E402
import types       # noqa: E402

import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atomicio          # noqa: E402
import combo_reader      # noqa: E402
import note_extract as NE  # noqa: E402
import receptors as R    # noqa: E402
from cachekey import canon, code_stamp  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLASSES = ("combo-stretch", "off-grid", "short-rail", "jack", "triplet-snap", "judgement-lane",
           "adjacent-lane", "mirror", "short-streak")
ROW = 0.025          # arrows nearer than this are one row (combo_check.ROW, author_new.ROW)
CONF = 0.7           # counter reads below this confidence are not used (combo_check.curve)
STILL = 0.15         # two reads of one value at least this far apart make a quiet instant
JACK = 0.150         # s: two notes in one column nearer than this are a jack
SHORT_RAIL = 0.10    # s: a rail shorter than this is a short rail
THIN_OCC = 0.55      # lane occupancy under this reads thin (extract_repair.RAIL_OCC)
FLASH_TOL = 0.08     # s: a flash this near a note is that note's flash
MID = {5: (2,), 10: (4, 5), 6: (2, 3)}   # the lanes the judgement text covers
RAIL_OCC = 0.40      # lane occupancy a hold rail needs (receptors.rails' occ_th)
RAIL_MIN = 0.065     # s: the shortest stretch that counts as a rail (receptors.rails' min_len)
ADJ_FRAMES = 12      # revision 1: a neighbour-flashed note is flagged only on a streak this short or shorter
STREAK_FRAMES = 6    # revision 2: a note outside the judgement lanes on a streak this short or shorter
JACK_BINS = (0.020, 0.040, 0.070, 0.110)   # s: the jack gaps a flag's sub-kind is binned by
JACK_SHORT = 0.7     # revision 2: a jack's sub-kind also says whether its shorter streak ran under this share
                     # of the chart's median streak
# The scores. A flag's score is the rate at which a window of its sub-kind held extraction errors on
# TUNE charts: errors inside the window (+-0.05 s) per second of window, shrunk toward the base rate
# (0.611/s) by 5 s of prior, over split v1's 160-chart salted tune sample (10,471 errors). `select` takes
# windows by score until the budget is spent, so ranking by errors per second is what a budget rewards.
# Revision 1 (2026-09-28, work/flags-1-scratch/rev1/fit_r1.py) replaced revision 0's hand scores, whose
# two most numerous kinds ranked first while holding errors at about the base rate. Revision 2
# (2026-09-28, work/flags-1-scratch/rev2/fit_r2.py with R2=streak1,jack2) adds short-streak and the jack
# split and refits on the same charts; revision 1's other 16 sub-kinds refit to within 0.0005.
RATE = {
    "adjacent-lane/short streak beside": 9.236, "jack/gap<70 long": 7.958, "jack/gap<40 long": 7.076,
    "jack/gap<70 short": 6.447, "short-streak": 6.087, "jack/gap<20 long": 5.065, "jack/gap<110 short": 4.682,
    "jack/gap<40 short": 4.578, "jack/gap<110 long": 3.920, "off-grid": 3.676,
    "adjacent-lane/neighbour flashed fr<=6": 2.886, "judgement-lane/short streak": 2.855,
    "jack/gap<20 short": 2.518, "jack/gap<150 short": 2.109, "judgement-lane/hole in a stream": 1.965,
    "short-rail/len<100": 1.914, "short-rail/len<50": 1.887, "jack/gap<150 long": 1.603,
    "short-rail/thin": 1.3845, "triplet-snap": 1.337, "mirror": 0.868, "judgement-lane/thick row": 0.828,
    "judgement-lane/flash in a row": 0.746, "adjacent-lane/neighbour flashed fr<=12": 0.726,
    "jack/swallowed": 0.561, "judgement-lane/thin row": 0.526, "combo-stretch": 0.292,
}
RATE_SCALE = 10.0    # score = rate / RATE_SCALE, capped at 1


class NotCached(RuntimeError):
    pass


def spec_parse(s):
    p = s.strip().split(":")           # a spec read from a CRLF file would keep its CR otherwise
    if len(p) not in (5, 6):
        raise SystemExit("--spec is <vid>:<band>:<side>:<cols>:<dur>[:<atlas>], got %r" % s)
    vid, band, side, cols, dur = p[:5]
    return dict(vid=vid, band=band, side=side, cols=int(cols), dur=round(float(dur), 1),
                atlas=(p[5] if len(p) == 6 else "default"))


def spec_str(sp):
    return "%s:%s:%s:%d:%.1f%s" % (sp["vid"], sp["band"], sp["side"], sp["cols"], sp["dur"],
                                  "" if sp["atlas"] == "default" else ":" + sp["atlas"])


def atlas_dir(name):
    return os.path.join(ROOT, "tools", "atlas-combo" if name == "default" else "atlas-combo-" + name)


# ---------------------------------------------------------------- inputs (cached, footage only)

def extraction(sp):
    """The note_extract extraction of the cached sprite pass, its flashes and its lane scan.
    A pass that is not cached is a refusal: this tool never decodes. (The pass is found by
    note_extract's own key, which stamps sprite_frames' code - so the decoder is left alone and
    the refusal happens at the load, where a missing pass would otherwise send it to decode.)"""
    got = {}
    load = atomicio.load_pickle

    def keep(path, quiet=False):
        obj = load(path, quiet=quiet)
        if "spritepass" in str(path).replace("\\", "/"):
            if obj is None:
                raise NotCached("no cached sprite pass for %s (%s)" % (spec_str(sp), os.path.basename(str(path))))
            got["pass"] = (path, obj)
        return obj
    saved = (NE.CACHE, atomicio.load_pickle, R.save_scan, R.geometry)
    NE.CACHE = True
    atomicio.load_pickle = keep
    R.save_scan = lambda *a, **k: None          # sharing the scan is the extractor's business, not ours
    R.geometry = lambda *a, **k: (None, None, None)
    try:
        notes, meta = NE._read(sp["vid"], sp["band"], sp["cols"], sp["side"], float(sp["dur"]), True)
    finally:
        NE.CACHE, atomicio.load_pickle, R.save_scan, R.geometry = saved
    if "pass" not in got:
        raise NotCached("no sprite pass was loaded for %s" % spec_str(sp))
    path, obj = got["pass"]
    return notes, meta, obj[5], os.path.basename(path)


def counter(sp):
    """(rows, file name) of the video band's counter scan with the named atlas, or (None, None)."""
    p = combo_reader.scan_path(sp["vid"], sp["band"], atlas_dir(sp["atlas"]))
    rows = combo_reader.load_scan(sp["vid"], sp["band"], atlas_dir(sp["atlas"])) if os.path.exists(p) else None
    return (rows, os.path.basename(p)) if rows else (None, None)


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- shared shapes

def rows_of(notes):
    """Rows: notes within ROW of each other in time, as (t, [notes])."""
    out = []
    for n in sorted(notes, key=lambda n: (n["t"], n["col"])):
        if out and n["t"] - out[-1][1][-1]["t"] <= ROW:
            out[-1][1].append(n)
        else:
            out.append([n["t"], [n]])
    return [(float(np.mean([m["t"] for m in ns])), ns) for _, ns in out]


def by_col(notes, ncols):
    cols = {c: [] for c in range(ncols)}
    for n in notes:
        cols.setdefault(n["col"], []).append(n)
    for c in cols:
        cols[c].sort(key=lambda n: n["t"])
    return cols


def near(ts, t, tol):
    j = bisect.bisect_left(ts, t - tol)
    return j < len(ts) and abs(ts[j] - t) <= tol


def mirror_of(c, ncols):
    return ncols - 1 - c


def flag(cls, t0, t1, cols, sub="", **detail):
    """One flag, scored by its sub-kind's tune-fitted rate (RATE): a sub-kind with no rate is a bug,
    never a default score."""
    kind = cls + ("/" + sub if sub else "")
    if kind not in RATE:
        raise KeyError("flags: %s has no fitted rate in RATE" % kind)
    if sub:
        detail["sub"] = sub
    return dict(cls=cls, t0=round(float(t0), 3), t1=round(float(t1), 3), cols=sorted(set(int(c) for c in cols)),
                score=round(float(min(1.0, RATE[kind] / RATE_SCALE)), 3), detail=detail)


# ---------------------------------------------------------------- the rules

def counter_stretches(scan_rows):
    """Quiet stretches of the counter within each unbroken run of it. A play can break its combo
    (autoplay never does), so the reads are split where the value falls and stays fallen, and each
    run is cleaned to its longest never-decreasing sequence of confident reads (combo_check.curve)."""
    pts = [(float(t), int(v)) for t, v, c in scan_rows if v is not None and c is not None and c >= CONF]
    runs, cur = [], []
    for i, (t, v) in enumerate(pts):
        if cur and v < cur[-1][1] - 5 and all(w < cur[-1][1] - 5 for _, w in pts[i + 1:i + 3]):
            runs.append(cur)
            cur = []
        cur.append((t, v))
    if cur:
        runs.append(cur)
    out = []
    for run in runs:
        tails, tidx, prev = [], [], [-1] * len(run)
        for i, (t, v) in enumerate(run):
            j = bisect.bisect_right(tails, v)
            if j == len(tails):
                tails.append(v)
                tidx.append(i)
            else:
                tails[j] = v
                tidx[j] = i
            prev[i] = tidx[j - 1] if j > 0 else -1
        seq, k = [], tidx[-1] if tidx else -1
        while k >= 0:
            seq.append(run[k])
            k = prev[k]
        seq.reverse()
        qs, i = [], 0
        while i < len(seq):
            j = i
            while j + 1 < len(seq) and seq[j + 1][1] == seq[i][1]:
                j += 1
            if seq[j][0] - seq[i][0] >= STILL:
                qs.append(((seq[i][0] + seq[j][0]) / 2.0, seq[i][1]))
            i = j + 1
        out += list(zip(qs, qs[1:]))
    return out


def rule_combo_stretch(rows, rails, scan_rows):
    if not scan_rows:
        return []
    starts = [t for t, _ in rows]
    spans = [s for c in rails.values() for s in c]
    out = []
    for (a, va), (b, vb) in counter_stretches(scan_rows):
        moved = vb - va
        n = bisect.bisect_right(starts, b) - bisect.bisect_right(starts, a)
        held = sum(1 for h0, h1 in spans if h0 < b and h1 > a)
        if (not held and n != moved) or (held and n > moved):
            cols = [m["col"] for t, ns in rows if a < t <= b for m in ns]
            out.append(flag("combo-stretch", a, b, cols, moved=int(moved), rows=int(n), held=int(held)))
    return out


def local_lattices(row_ts, half=4.0, hop=2.0):
    """Per 2 s hop, the tempo whose 12th-of-a-beat lattice the rows within +-4 s align on best
    (90-210 bpm), its phase, and how well it aligns; None where nothing aligns."""
    ts = np.asarray(row_ts, dtype=float)
    if len(ts) < 16:
        return []
    bpms = np.arange(90.0, 210.0, 0.02)
    out = []
    c = float(ts[0])
    while c <= ts[-1] + 1e-9:
        w = ts[(ts >= c - half) & (ts <= c + half)]
        if len(w) >= 16:
            ph = np.exp(2j * np.pi * np.outer(bpms * 12.0 / 60.0, w))
            al = np.abs(ph.mean(axis=1))
            k = int(np.argmax(al))
            bpm = float(bpms[k])
            fine = np.arange(bpm - 0.02, bpm + 0.02, 0.001)
            alf = np.abs(np.exp(2j * np.pi * np.outer(fine * 12.0 / 60.0, w)).mean(axis=1))
            bpm = float(fine[int(np.argmax(alf))])
            step = 60.0 / bpm / 12.0
            z = np.exp(2j * np.pi * w / step).mean()
            out.append(dict(c=c, bpm=bpm, align=float(np.abs(z)), t0=float(np.angle(z) / (2 * np.pi) * step), step=step))
        c += hop
    return out


def lattice_at(lats, t):
    best = None
    for L in lats:
        if abs(L["c"] - t) <= 2.0 and L["align"] >= 0.45 and (best is None or L["align"] > best["align"]):
            best = L
    return best


def rule_off_grid(rows, lats):
    out = []
    for t, ns in rows:
        L = lattice_at(lats, t)
        if L is None:
            continue
        s12 = L["step"]
        r12 = (t - L["t0"]) / s12
        e12 = abs(r12 - round(r12)) * s12
        s16 = s12 * 12.0 / 16.0
        r16 = (t - L["t0"]) / s16
        e16 = abs(r16 - round(r16)) * s16
        e = min(e12, e16)
        if e > max(0.010, 0.30 * s12):
            out.append(flag("off-grid", t - 0.15, t + 0.15, [m["col"] for m in ns],
                            err_ms=round(1000 * e, 1), bpm=round(L["bpm"], 2)))
    return out


def rule_triplet_snap(rows, lats):
    out = []
    pos = []
    for t, ns in rows:
        L = lattice_at(lats, t)
        if L is None:
            pos.append(None)
            continue
        r = (t - L["t0"]) / L["step"]
        k = int(round(r))
        pos.append((k % 12, abs(r - k), L))
    for i, (t, ns) in enumerate(rows):
        p = pos[i]
        if p is None or p[0] % 3 == 0 or p[1] > 0.25:
            continue
        beat = 12 * p[2]["step"]
        nb = [pos[j] for j in range(len(rows)) if j != i and abs(rows[j][0] - t) <= 2 * beat and pos[j] is not None]
        if len(nb) >= 6 and sum(1 for q in nb if q[0] % 3 == 0) >= 0.9 * len(nb):
            out.append(flag("triplet-snap", t - 0.15, t + 0.15, [m["col"] for m in ns],
                            twelfth=int(p[0]), neighbours=len(nb)))
    return out


def rule_short_rail(notes):
    out = []
    for n in notes:
        if not n.get("hold_end"):
            continue
        L = n["hold_end"] - n["t"]
        occ = n.get("rail_occ", 1.0)
        if L < SHORT_RAIL or occ < THIN_OCC:
            sub = "len<50" if L < 0.05 else "len<100" if L < SHORT_RAIL else "thin"
            out.append(flag("short-rail", n["t"] - 0.1, n["hold_end"] + 0.1, [n["col"]], sub,
                            length_ms=round(1000 * L, 1), occ=round(occ, 2)))
    return out


def rule_jack(cols, flashes, med):
    out = []
    for c, ns in cols.items():
        for a, b in zip(ns, ns[1:]):
            dt = b["t"] - a["t"]
            if 0.0 < dt < JACK:
                top = next((x for x in JACK_BINS if dt < x), JACK)
                # revision 2: the sub-kind also says whether the pair's shorter streak ran under JACK_SHORT of
                # the chart's median. On tune it cuts both ways, and RATE carries it: a pair closer than any
                # real jack held more errors with both streaks long (one arrow seen twice), a pair at a real
                # jack's spacing more with a short one (a doubtful second detection)
                short = min(a["frames"], b["frames"]) < JACK_SHORT * med
                out.append(flag("jack", a["t"] - 0.1, b["t"] + 0.1, [c], "gap<%d %s" % (round(1000 * top), "short" if short else "long"),
                                gap_ms=round(1000 * dt, 1)))
        fl = flashes.get(c, [])
        for n in ns:
            if n.get("hold_end") and 0.065 <= n["hold_end"] - n["t"] <= 0.16 and near(fl, n["hold_end"], 0.06):
                out.append(flag("jack", n["t"] - 0.1, n["hold_end"] + 0.1, [c], "swallowed",
                                swallowed=True, length_ms=round(1000 * (n["hold_end"] - n["t"]), 1)))
    return out


def rule_judgement_lane(notes, cols, rows, flashes, ncols, lats):
    out = []
    mid = MID.get(ncols, ())
    all_ts = sorted(n["t"] for n in notes)
    for c in mid:
        ts = [n["t"] for n in cols.get(c, [])]
        for f in flashes.get(c, []):
            # a flash with no note of its own at an instant another column has one: a jump partner the
            # extraction lost. Revision 0 flagged every lone flash; on tune, 5-7% of those with no row
            # there held an error, and a lone flash overall held errors below the base rate
            if not near(ts, f, 0.07) and near(all_ts, f, 0.05):
                out.append(flag("judgement-lane", f - 0.15, f + 0.15, [c], "flash in a row", why="flash without a note"))
        for n in cols.get(c, []):
            if n["frames"] <= 6:
                out.append(flag("judgement-lane", n["t"] - 0.15, n["t"] + 0.15, [c], "short streak", why="short streak",
                                frames=n["frames"]))
    # a hole in a regular stream: four rows at one spacing, a gap of two, four more at the spacing
    st = [t for t, _ in rows]
    for i in range(4, len(st) - 4):
        g = st[i] - st[i - 1]
        before = np.diff(st[i - 4:i])
        after = np.diff(st[i:i + 5])
        s = float(np.median(np.concatenate([before, after])))
        if s <= 0.04 or s > 0.25:
            continue
        if np.all(np.abs(before - s) <= 0.012) and np.all(np.abs(after - s) <= 0.012) and abs(g - 2 * s) <= 0.015:
            hole = st[i - 1] + s
            out.append(flag("judgement-lane", hole - 0.15, hole + 0.15, list(mid), "hole in a stream", why="hole in a stream",
                            spacing_ms=round(1000 * s, 1)))
    # a thin row: in a regular stream whose rows carry at least k >= 2 notes (one neighbour of the eight
    # may itself be thin, or hold a duplicate), a row with fewer - a note the judgement text or anything
    # else hid from the extraction, as the D27's column-5 tap at 99.3 s, which a hole in the stream
    # cannot see because the row is there. And its mirror, a thick row: more notes than all but one
    # neighbour (an extra the extraction added)
    cnt = [len({m["col"] for m in ns}) for _, ns in rows]
    for i in range(4, len(rows) - 4):
        d = np.diff(st[i - 4:i + 5])
        s = float(np.median(d))
        if s <= 0.04 or s > 0.25 or not np.all(np.abs(d - s) <= 0.012):
            continue
        nb = sorted(cnt[i - 4:i] + cnt[i + 1:i + 5])
        if nb[1] >= 2 and cnt[i] < nb[1]:
            have = {m["col"] for m in rows[i][1]}
            lanes = [c for c in mid if c not in have] or [c for c in range(ncols) if c not in have]
            out.append(flag("judgement-lane", st[i] - 0.15, st[i] + 0.15, lanes, "thin row", why="thin row",
                            notes=cnt[i], neighbours=int(nb[1])))
        elif cnt[i] > nb[-2]:
            out.append(flag("judgement-lane", st[i] - 0.15, st[i] + 0.15, [m["col"] for m in rows[i][1]], "thick row",
                            why="thick row", notes=cnt[i], neighbours=int(nb[-2])))
    return out


def rule_adjacent_lane(notes, cols, flashes, ncols):
    out = []
    if not any(flashes.get(c) for c in range(ncols)):
        return out
    cts = {c: [n["t"] for n in cols.get(c, [])] for c in range(ncols)}
    for n in notes:
        c = n["col"]
        # revision 1: only a short streak (on tune, a neighbour-flashed note on a streak over 12 frames
        # held errors at 0.12 precision, about the base rate; 6 frames or fewer, 0.44-0.68)
        if n["frames"] > ADJ_FRAMES or near(flashes.get(c, []), n["t"], FLASH_TOL):
            continue
        for d in (c - 1, c + 1):
            if 0 <= d < ncols and near(flashes.get(d, []), n["t"], FLASH_TOL) and not near(cts[d], n["t"], FLASH_TOL):
                out.append(flag("adjacent-lane", n["t"] - 0.15, n["t"] + 0.15, [c, d],
                                "neighbour flashed fr<=%d" % (6 if n["frames"] <= 6 else ADJ_FRAMES), why="neighbour flashed"))
                break
    srt = sorted(notes, key=lambda n: (n["t"], n["col"]))
    for i, a in enumerate(srt):
        for b in srt[i + 1:i + 6]:
            if b["t"] - a["t"] > 0.02:
                break
            if abs(b["col"] - a["col"]) == 1 and min(a["frames"], b["frames"]) <= 4:
                out.append(flag("adjacent-lane", a["t"] - 0.15, b["t"] + 0.15, [a["col"], b["col"]], "short streak beside",
                                why="short streak beside"))
    return out


def rule_short_streak(notes, ncols):
    """Revision 2: a note outside the judgement lanes the tracker followed for STREAK_FRAMES frames or
    fewer. On tune its window held extraction errors at ten times the base rate (6.1/s) - the note itself
    added, or a note beside it lost - and nothing else in revision 1 looked outside the judgement lanes
    for it (the adjacent-lane kinds need a neighbour's flash or a neighbour at the same instant)."""
    mid = MID.get(ncols, ())
    return [flag("short-streak", n["t"] - 0.15, n["t"] + 0.15, [n["col"]], frames=int(n["frames"]))
            for n in notes if n["col"] not in mid and n["frames"] <= STREAK_FRAMES]


def rule_mirror(notes, ncols, span):
    out = []
    t = span[0]
    while t + 8.0 <= span[1] + 4.0:
        cnt = [0] * ncols
        for n in notes:
            if t <= n["t"] < t + 8.0:
                cnt[n["col"]] += 1
        for c in range(ncols):
            m = mirror_of(c, ncols)
            if c >= m:
                continue
            hi, lo = max(cnt[c], cnt[m]), min(cnt[c], cnt[m])
            if hi >= 8 and lo <= 0.2 * hi:
                out.append(flag("mirror", t, t + 8.0, [c, m], counts=[cnt[c], cnt[m]]))
        t += 4.0
    return out




# ---------------------------------------------------------------- baselines and budget

def baselines(notes, rows, span):
    """Per 1 s bin of the note span: its row count (density) and how short its streaks ran
    (1 - frames/20, averaged: the extractor's own confidence, inverted)."""
    a, b = span
    nb = int(np.ceil(b - a))
    dens, conf = [], []
    for k in range(nb):
        lo, hi = a + k, a + k + 1
        dens.append(dict(t0=round(lo, 3), t1=round(hi, 3), score=sum(1 for t, _ in rows if lo <= t < hi)))
        fr = [1.0 - min(n["frames"], 20) / 20.0 for n in notes if lo <= n["t"] < hi]
        conf.append(dict(t0=round(lo, 3), t1=round(hi, 3), score=round(float(np.mean(fr)) if fr else 0.0, 4)))
    return dict(density=dens, confidence=conf)


def select(windows, span, budget):
    """Windows by descending score (ties: earlier first) until their union covers `budget` of the
    span. Returns the chosen windows; the last one is clipped so the union never exceeds it."""
    cap = budget * (span[1] - span[0])
    chosen, covered = [], []
    for w in sorted(windows, key=lambda w: (-w["score"], w["t0"], w.get("cls", ""))):
        a, b = max(w["t0"], span[0]), min(w["t1"], span[1])
        if b <= a:
            continue
        add = _new_length(covered, a, b)
        if add <= 0:
            chosen.append(w)
            continue
        room = cap - _union(covered)
        if room <= 1e-9:
            break
        if add > room:
            b = _clip_to(covered, a, b, room)
        covered.append((a, b))
        chosen.append(dict(w, t0=round(a, 3), t1=round(b, 3)))
    return chosen


def _union(iv):
    tot, end = 0.0, -1e18
    for a, b in sorted(iv):
        if b <= end:
            continue
        tot += b - max(a, end)
        end = b
    return tot


def _new_length(iv, a, b):
    return _union(iv + [(a, b)]) - _union(iv)


def _clip_to(iv, a, b, room):
    lo, hi = a, b
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if _new_length(iv, a, mid) > room:
            hi = mid
        else:
            lo = mid
    return lo


# ---------------------------------------------------------------- run

def compute(sp):
    notes, meta, scan, pass_name = extraction(sp)
    ncols = sp["cols"]
    flashes = {int(c): sorted(float(t) for t in v) for c, v in meta["flashes"].items()}
    rails = R.rails(scan, RAIL_OCC, RAIL_MIN)
    scan_rows, scan_name = counter(sp)
    rows = rows_of(notes)
    cols = by_col(notes, ncols)
    span = (round(rows[0][0] - 0.5, 3), round(rows[-1][0] + 0.5, 3)) if rows else (0.0, 0.0)
    lats = local_lattices([t for t, _ in rows])
    fl = []
    fl += rule_combo_stretch(rows, rails, scan_rows)
    fl += rule_off_grid(rows, lats)
    fl += rule_short_rail(notes)
    med = float(np.median([n["frames"] for n in notes])) if notes else 0.0
    fl += rule_jack(cols, flashes, med)
    fl += rule_triplet_snap(rows, lats)
    fl += rule_judgement_lane(notes, cols, rows, flashes, ncols, lats)
    fl += rule_adjacent_lane(notes, cols, flashes, ncols)
    fl += rule_mirror(notes, ncols, span)
    fl += rule_short_streak(notes, ncols)
    fl.sort(key=lambda f: (f["t0"], CLASSES.index(f["cls"]), f["cols"], f["t1"]))
    for i, f in enumerate(fl):
        f["id"] = "%s-%04d" % (f["cls"], i)
    by = {c: sum(1 for f in fl if f["cls"] == c) for c in CLASSES}
    return dict(tool="flags", rules=rules_stamp(), rules_params=rules_params(), subject=spec_str(sp),
                inputs=dict(sprite_pass=pass_name, counter_scan=scan_name,
                            digest=inputs_digest(notes, flashes, rails, scan_rows)),
                span=list(span), notes=len(notes), rows=len(rows), floor=meta["floor"],
                counts=by, flags=fl, baselines=baselines(notes, rows, span))


def dumps(obj):
    return json.dumps(obj, indent=0, sort_keys=True, ensure_ascii=False) + "\n"


def refusal(sp, why):
    """What --out holds for a subject the flags refused: no flags, and the reason. A recall scores
    such a chart's errors as missed (by the flags and by both baselines alike), so a chart the flags
    cannot see stays in the denominator instead of quietly leaving it."""
    return dict(tool="flags", rules=rules_stamp(), rules_params=rules_params(), subject=spec_str(sp),
                refused=why, counts={c: 0 for c in CLASSES}, flags=[])


def cmd_run(args):
    sp = spec_parse(args.spec)
    allow = [args.out] if args.out else []
    atomicio.forbid_writes(allow)
    why = None
    try:
        out = compute(sp)
    except NotCached as ex:
        why = str(ex)
        print("REFUSED: %s" % ex, file=sys.stderr)
    except PermissionError as ex:
        why = "a cache this needs is missing or stale and would have to be rebuilt"
        print("REFUSED: %s (%s); flags never builds caches" % (why, ex), file=sys.stderr)
    if why is not None:
        if args.out:
            atomicio.write_text(args.out, dumps(refusal(sp, why)), encoding="utf-8", newline="\n")
            print("%s: refused; the refusal is recorded in %s (a recall scores its errors as missed)"
                  % (spec_str(sp), args.out), file=sys.stderr)
        return 2
    text = dumps(out)
    if args.out:
        atomicio.write_text(args.out, text, encoding="utf-8", newline="\n")
        print("%s: %d flags (%s)" % (out["subject"], len(out["flags"]),
                                     ", ".join("%s %d" % (k, v) for k, v in out["counts"].items() if v)))
    else:
        sys.stdout.buffer.write(text.encode("utf-8"))
    return 0


# ---------------------------------------------------------------- the rules stamp
#
# What a held-out look grades is the flags a rule revision draws AND the windows `select` keeps of
# them at a budget, so the stamp covers everything between the cached inputs and that selection:
# the syntax trees of every function on the way (STAMPED) and the VALUE of every module-level name
# they read. A syntax tree holds a threshold's name, not its value - JACK 0.150 and JACK 0.090
# stamped alike until 2026-09-28 - so the values are found by walking the trees, not by a list
# someone has to keep: a constant a rule starts reading is in the stamp the moment it is read, and a
# function of this repository's tools a stamped function calls must be stamped itself, be one of
# the input loaders (LOADERS) or one of the labels (LABELS), or the stamp refuses to exist. What the
# loaders hand the rules is named by the `inputs` digest of a result instead.

STAMPED = (compute, spec_str, rows_of, by_col, near, mirror_of, flag, counter_stretches, rule_combo_stretch,
           local_lattices, lattice_at, rule_off_grid, rule_triplet_snap, rule_short_rail, rule_jack,
           rule_judgement_lane, rule_adjacent_lane, rule_mirror, rule_short_streak, baselines, select, _union, _new_length, _clip_to,
           R.rails)
LOADERS = (extraction, counter)
TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))


def _source(obj):
    if isinstance(obj, type):
        return getattr(sys.modules.get(obj.__module__), "__file__", None)
    return getattr(obj, "__file__", None) or getattr(getattr(obj, "__code__", None), "co_filename", None)


def _plain(v, name):
    """A constant as plain JSON, deterministically: a set sorted (a set of strings iterates in a
    per-process order), an array by the hash of its bytes (its repr is truncated), and any other type
    a refusal rather than a repr that might not say what the value is."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, np.generic):
        return v.item()
    if isinstance(v, np.ndarray):
        return dict(ndarray=hashlib.sha256(np.ascontiguousarray(v).tobytes()).hexdigest(), shape=list(v.shape),
                    dtype=str(v.dtype))
    if isinstance(v, (list, tuple)):
        return [_plain(x, name) for x in v]
    if isinstance(v, (set, frozenset)):
        return sorted((_plain(x, name) for x in v), key=lambda x: json.dumps(x, sort_keys=True))
    if isinstance(v, dict):
        return {str(k): _plain(x, name) for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))}
    raise RuntimeError("flags rules stamp: %s is a %s, which the stamp cannot spell out" % (name, type(v).__name__))


def _ours(obj):
    """A function or module whose source lives in this repository's tools/."""
    f = _source(obj)
    return bool(f) and os.path.normcase(os.path.dirname(os.path.abspath(f))) == os.path.normcase(TOOLS_DIR)


def _label(obj):
    """The module a function or module comes from, by its FILE: run as a script this module is named
    __main__, and a stamp that read __name__ would differ between `flags.py run` and an import."""
    return os.path.splitext(os.path.basename(_source(obj)))[0]


def _names(fn):
    """Every name `fn`'s syntax tree mentions, the ones it binds itself (arguments and assignments,
    in it or in anything nested in it), and the (name, attribute) pairs it reads off a name.
    Scopes are flattened on purpose: a local that shadows a module constant only puts the constant's
    value in the stamp as well, which can move the stamp but never lets a value escape it."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
    names, local, attrs = set(), set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
            if not isinstance(node.ctx, ast.Load):
                local.add(node.id)
        elif isinstance(node, ast.arg):
            local.add(node.arg)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            attrs.add((node.value.id, node.attr))
    return names, local, attrs


def rules_params():
    """The value of every module-level constant a stamped function reads, by `module.name` (a
    constant of another tools/ module read as `R.NAME` too). Refuses (RuntimeError) when a stamped
    function reaches a function of tools/ that is neither stamped, a loader nor a label: that code
    would decide the flags outside the stamp."""
    fns = {id(f) for f in STAMPED}
    loaders = {id(f) for f in LOADERS + LABELS}
    out = {}

    def value(owner, name, v):
        if isinstance(v, types.ModuleType):
            return
        if callable(v):
            if _ours(v) and id(v) not in fns and id(v) not in loaders:
                raise RuntimeError("flags rules stamp: %s reads %s, a function or class of tools/ outside STAMPED, "
                                   "LOADERS and LABELS" % (owner, name))
            return
        out[name] = _plain(v, name)

    for fn in STAMPED:
        g = fn.__globals__
        names, local, attrs = _names(fn)
        mod = _label(fn)
        for n in sorted(names):
            if n in g:
                value(fn.__name__, "%s.%s" % (mod, n), g[n])
            elif n not in local and not hasattr(builtins, n):
                raise RuntimeError("flags rules stamp: %s reads %s, which is neither a module global nor a "
                                   "builtin" % (fn.__name__, n))
        for m, a in sorted(attrs):
            mv = g.get(m)
            if isinstance(mv, types.ModuleType) and _ours(mv) and hasattr(mv, a):
                value(fn.__name__, "%s.%s" % (_label(mv), a), getattr(mv, a))
    return dict(sorted(out.items()))


_STAMP = []


def rules_stamp():
    """16 hex digits over the stamped functions' syntax trees and the constants they read."""
    if not _STAMP:
        h = hashlib.sha256()
        h.update(("flags-rules/2\0%s\0" % code_stamp(*STAMPED)).encode("utf-8"))
        h.update(canon(rules_params()).encode("utf-8"))
        _STAMP.append(h.hexdigest()[:16])
    return _STAMP[0]


def inputs_digest(notes, flashes, rails, scan_rows):
    """sha256 (16 hex) of what the rules were handed: the extraction's notes, the receptor flashes,
    the lane rails and the counter reads - so a result names what it read, not only which cache file."""
    return hashlib.sha256(canon(dict(notes=notes, flashes=flashes, rails=rails, scan=scan_rows or [])).encode("utf-8")
                          ).hexdigest()[:16]


LABELS = (rules_stamp, rules_params, inputs_digest)   # what names a result; none of it decides a flag


# ---------------------------------------------------------------- the ratchet

def _junction(link, target):
    r = subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.isdir(link):
        raise SystemExit("junction %s -> %s failed: %s%s" % (link, target, r.stdout, r.stderr))


def _unjunction(link):
    if os.path.lexists(link):
        if not os.path.isjunction(link):
            raise SystemExit("%s is not a junction: refusing to remove it" % link)
        os.rmdir(link)           # the link itself, never what it points at


def shadow_root():
    """A temporary checkout with tools/, sources/, work/ and videos/ reached through junctions and
    NO simfiles/. Outside work/, so nothing that walks work/ can loop through it."""
    d = tempfile.mkdtemp(prefix="psf-flags-ratchet-")
    for sub in ("tools", "sources", "work", "videos"):
        _junction(os.path.join(d, sub), os.path.realpath(os.path.join(ROOT, sub)))
    return d


def drop_shadow(d):
    for sub in ("tools", "sources", "work", "videos"):
        _unjunction(os.path.join(d, sub))
    os.rmdir(d)


def _child(root, spec, block):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUTF8"] = "1"
    if block:
        env["PSF_FLAGS_BLOCK"] = os.pathsep.join(block)
    r = subprocess.run([sys.executable, "-X", "utf8", "-B", os.path.join(root, "tools", "flags.py"), "run",
                        "--spec", spec], capture_output=True, env=env, cwd=root)
    return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace")


def real_simfiles():
    """Every simfiles/ this run could reach: the worktree's and the main checkout's."""
    out = [os.path.join(ROOT, "simfiles")]
    try:
        r = subprocess.run(["git", "-C", ROOT, "worktree", "list", "--porcelain"], capture_output=True, text=True)
        for line in r.stdout.splitlines():
            if line.startswith("worktree "):
                out.append(os.path.join(line.split(" ", 1)[1], "simfiles"))
    except OSError:
        pass
    return sorted(set(os.path.normpath(p) for p in out))


def cmd_ratchet(args):
    """For each subject: the flags from this checkout, and the flags from a shadow checkout where
    simfiles/ is absent and every real simfiles/ is refused. Identical bytes, or exit 1. The rules
    stamp the runs write must also be the one an IMPORT of this module computes (what recall and the
    ledger check against): a stamp that depended on how the module was loaded would refuse every file."""
    fails = 0
    import flags as imported          # this file again, under its module name rather than __main__
    want = imported.rules_stamp()
    sh = shadow_root()
    if os.path.exists(os.path.join(sh, "simfiles")):
        drop_shadow(sh)
        raise SystemExit("the shadow checkout has a simfiles/: refusing")
    try:
        for s in args.spec:
            a = _child(ROOT, s, None)
            b = _child(sh, s, real_simfiles())
            same = a[0] == 0 and b[0] == 0 and a[1] == b[1]
            got = json.loads(a[1]).get("rules") if a[0] == 0 else None
            if same and got != want:
                same = False
                print("  the runs wrote rules %s; an import of flags computes %s" % (got, want))
            print("%-7s %s  normal exit %d (%d bytes, sha %s)  simfiles-absent exit %d (%d bytes, sha %s)  rules %s"
                  % ("SAME" if same else "DIFFER", s, a[0], len(a[1]), hashlib.sha256(a[1]).hexdigest()[:12],
                     b[0], len(b[1]), hashlib.sha256(b[1]).hexdigest()[:12], got))
            if not same:
                fails += 1
                for tag, r in (("normal", a), ("absent", b)):
                    if r[2].strip():
                        print("  %s stderr: %s" % (tag, r[2].strip()[-600:]))
    finally:
        drop_shadow(sh)
    print("VERDICT: %s" % ("PASS" if not fails else "FAIL (%d of %d differ)" % (fails, len(args.spec))))
    return 0 if not fails else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--spec", required=True)
    r.add_argument("--out")
    k = sub.add_parser("ratchet")
    k.add_argument("--spec", action="append", required=True)
    a = ap.parse_args()
    return cmd_run(a) if a.cmd == "run" else cmd_ratchet(a)


if __name__ == "__main__":
    sys.exit(main())
