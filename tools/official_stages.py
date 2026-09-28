# Candidate stages of the official-footage benchmark (loop bucket #6), run by tools/official_author.py
# inside its guarded, no-decode process. A stage here is a CANDIDATE: it is registered by code hash
# (official_bench.py register) before it is graded, and only an accepted one is ported into the
# production tools (author_new.py, and the tick stage in price_ticks.py).
#
# Stage "v1" = the two pieces the plan names for the pipeline, on top of the unchanged extraction:
#   1. author_new with its single-BPM limit LIFTED. author_new refuses a chart whose two halves want
#      different tempos (it writes exactly one BPM). Here such a chart is split into tempo segments
#      instead - at most four, each admitted by author_new's own rule (alignment >= 0.5, halves within
#      0.1 bpm) - and written with one #BPMS entry per segment, each boundary placed inside the gap
#      between the segments' rows where the new segment's lattice lands on a 48th of a beat (the
#      finest row a 192-row measure holds). A chart author_new admits is authored EXACTLY as
#      author_new authors it: the same functions, in the same order, to the same bytes.
#   2. price_ticks.price: every hold region's ticks from the counter, no closure, no tuner.
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atomicio          # noqa: E402
import author_new as AN  # noqa: E402
import author_notes      # noqa: E402
import combo_check       # noqa: E402
import note_extract      # noqa: E402
import quantize as Q     # noqa: E402

MAX_SEGMENTS = 4
MIN_SEG_ROWS = 32
MIN_SEG_SECONDS = 8.0
ROW48 = 1.0 / 48.0


# ---------------------------------------------------------------- the piecewise tempo (refused charts only)

def _admit(t):
    """author_new's own single-tempo rule on these row times: (admitted, bpm, alignment)."""
    if len(t) < MIN_SEG_ROWS:
        return False, 0.0, 0.0
    bpm, al, other = AN.tempo(t)
    if al < 0.5:
        bpm, al, other = AN.tempo(t, 60.0, 300.0)
    half = float(np.median(t))
    b_a = AN.tempo(t[t < half], bpm - 0.2, bpm + 0.2)[0]
    b_b = AN.tempo(t[t >= half], bpm - 0.2, bpm + 0.2)[0]
    return (al >= 0.5 and abs(b_a - b_b) <= 0.1), bpm, al


def _split(t, depth=0):
    """Row-time segments, each admitted by the single-tempo rule, by recursive best split; None if
    some stretch cannot be given one tempo within MAX_SEGMENTS pieces."""
    ok, bpm, al = _admit(t)
    if ok:
        return [(t, bpm, al)]
    if depth >= 2:
        return None
    gaps = [i for i in range(MIN_SEG_ROWS, len(t) - MIN_SEG_ROWS) if t[i] - t[i - 1] >= 0.1
            and t[i] - t[0] >= MIN_SEG_SECONDS and t[-1] - t[i] >= MIN_SEG_SECONDS]
    if not gaps:
        return None
    gaps = gaps[::max(1, len(gaps) // 40)]
    best = None
    for i in gaps:
        _, _, al_l = _admit(t[:i])
        _, _, al_r = _admit(t[i:])
        score = min(al_l, al_r)
        if best is None or score > best[0]:
            best = (score, i)
    if best is None or best[0] < 0.5:
        return None
    left, right = _split(t[:best[1]], depth + 1), _split(t[best[1]:], depth + 1)
    if left is None or right is None or len(left) + len(right) > MAX_SEGMENTS:
        return None
    return left + right


def piecewise_map(segs):
    """A continuous beat map over the segments: [(start time, start beat, bpm)], the first segment's
    beat origin on its coarsest subdivisions (author_new.beat_origin) and each later boundary inside
    the gap between the two segments' rows, where the new segment's own lattice lands on a 48th."""
    out = []
    t0s = segs[0][0]
    bpm0 = round(segs[0][1]) if abs(segs[0][1] - round(segs[0][1])) < 0.02 else segs[0][1]
    tb = AN.beat_origin(t0s, bpm0)
    beat = 60.0 / bpm0
    a = tb + math.floor((t0s[0] - tb) / beat) * beat - 4 * beat
    out.append((a, 0.0, bpm0))
    for k in range(1, len(segs)):
        prev_t, _, _ = segs[k - 1]
        t_k, bpm_k, _ = segs[k]
        bpm_k = round(bpm_k) if abs(bpm_k - round(bpm_k)) < 0.02 else bpm_k
        o_k = AN.beat_origin(t_k, bpm_k)
        s0, b0, bp0 = out[-1]
        lo, hi = prev_t[-1] + 0.02, t_k[0] - 0.02
        if hi <= lo:
            return None
        # beat at tau on the previous line, less the new segment's beats from its origin to tau:
        # B0(tau) = b0 + (tau - s0) * bp0/60 - (tau - o_k) * bpm_k/60, linear in tau
        c = b0 - s0 * bp0 / 60.0 + o_k * bpm_k / 60.0
        slope = (bp0 - bpm_k) / 60.0
        best = None
        if abs(slope) < 1e-9:
            B0 = c
            if abs(B0 / ROW48 - round(B0 / ROW48)) < 1e-6:
                best = ((lo + hi) / 2.0, B0)
        else:
            m_lo, m_hi = sorted(((c + slope * lo) / ROW48, (c + slope * hi) / ROW48))
            mid = (lo + hi) / 2.0
            for m in range(int(math.ceil(m_lo)), int(math.floor(m_hi)) + 1):
                tau = (m * ROW48 - c) / slope
                if lo <= tau <= hi and (best is None or abs(tau - mid) < abs(best[0] - mid)):
                    best = (tau, m * ROW48)
        if best is None:
            return None
        tau, B0 = best
        beat_at_tau = b0 + (tau - s0) * bp0 / 60.0
        out.append((tau, beat_at_tau, bpm_k))
    return out


def make_beat_at(pw, a):
    """chart time (seconds from beat 0 at video time a) -> beat, and the (times, beats) arrays
    quantize.fit_offset interpolates."""
    times = [0.0] + [s - a for s, _, _ in pw[1:]]
    beats = [0.0] + [b for _, b, _ in pw[1:]]
    last_t, last_b, last_bpm = times[-1], beats[-1], pw[-1][2]
    times.append(last_t + 1.0e4)
    beats.append(last_b + 1.0e4 * last_bpm / 60.0)
    T, B = np.array(times), np.array(beats)
    return (lambda ct: float(np.interp(ct, T, B))), T, B


def clock_pw(notes, pw, half=10.0):
    """author_new.clock on a piecewise lattice: each note's distance from its own segment's
    twelfth-of-a-beat lattice, the median over +-half seconds, taken out."""
    starts = [s for s, _, _ in pw]

    def seg(t):
        k = max(0, int(np.searchsorted(starts, t, side="right")) - 1)
        return pw[k]
    ts = np.array(sorted(n["t"] for n in notes))
    res = []
    for t in ts:
        s, b, bpm = seg(t)
        step = 60.0 / bpm / 12.0
        beats = b + (t - s) * bpm / 60.0       # the segment's own line, on twelfths of its beat
        res.append((beats * 12.0 - round(beats * 12.0)) * step)
    res = np.array(res)

    def at(x):
        lo, hi = np.searchsorted(ts, x - half), np.searchsorted(ts, x + half)
        return float(np.median(res[lo:hi])) if hi > lo else 0.0
    worst = 0.0
    for n in notes:
        d = at(n["t"])
        worst = max(worst, abs(d))
        n["t"] -= d
        if n.get("hold_end"):
            n["hold_end"] -= at(n["hold_end"])
    return worst


def header_pw(title, artist, pw, a, ticks, source):
    bpms = ",".join("%.6f=%.6f" % (b, bpm) for _, b, bpm in pw)
    h = AN.header(title, artist, pw[0][2], a, ticks, source)
    return h.replace("#BPMS:0.000=%.3f;" % pw[0][2], "#BPMS:%s;" % bpms)


def block_pw(ncols, desc, level, pw, a, ticks, measures):
    bpms = "\n,".join("%.6f=%.6f" % (b, bpm) for _, b, bpm in pw)
    blk = AN.block(ncols, desc, level, pw[0][2], a, ticks, measures)
    return blk.replace("#BPMS:0.000000=%.6f\n;" % pw[0][2], "#BPMS:%s\n;" % bpms)


def clip_through(kept, g):
    """A hold whose release lies past the next note in its own column cannot be written: the game has
    one arrow per column at a time, and the converter refuses the file ("Tried to place active hold
    onto ..."), which is how author_new failed SONIC BOOM D25 outright. author_notes.grid moves a
    release off the NEXT note's row but never looks past it. Such a hold releases one lattice row
    before that note - which is what the footage can support: a new arrow in the lane means the old
    one was let go - and becomes a tap when no row is left between them."""
    from fractions import Fraction
    step = Fraction(1, g)
    by_col = {}
    for n in kept:
        by_col.setdefault(n["col"], []).append(n)
    clipped = 0
    for col, ns in by_col.items():
        ns.sort(key=lambda n: n["beat"])
        for i, n in enumerate(ns):
            if n.get("beat_end") is None or i + 1 >= len(ns):
                continue
            nxt = Fraction(ns[i + 1]["beat"]).limit_denominator(192)
            end = Fraction(n["beat_end"]).limit_denominator(192)
            if end < nxt:
                continue
            head = Fraction(n["beat"]).limit_denominator(192)
            clipped += 1
            new = nxt - step
            n["beat_end"] = float(new) if new > head else None
    return clipped


# ---------------------------------------------------------------- author_new, lifted

def author_lifted(vid, title, level, ncols, side, band, combo_path, out, ticks=4, artist=""):
    """author_new.main as a function, with the single-BPM refusal replaced by the piecewise tempo.
    Returns what the tick stage needs: the extraction notes and the video-to-chart clock."""
    desc = "%s%d" % ("D" if ncols == 10 else "S", level)
    note_extract.CACHE = True
    notes, meta = note_extract.extract_video(vid, ncols, side, band)
    AN.retime(notes)
    t = AN.rows_of(notes)
    info = dict(tempo="single")
    bpm, al, other = AN.tempo(t)
    if al < 0.5:
        bpm, al, other = AN.tempo(t, 60.0, 300.0)
    half = float(np.median(t))
    b_a = AN.tempo(t[t < half], bpm - 0.2, bpm + 0.2)[0]
    b_b = AN.tempo(t[t >= half], bpm - 0.2, bpm + 0.2)[0]
    print("  tempo %.3f bpm: alignment %.3f, next best %.3f; halves %.3f / %.3f" % (bpm, al, other, b_a, b_b))
    single = not (al < 0.5 or abs(b_a - b_b) > 0.1)
    if single:
        # ---- exactly author_new.main from here on
        if abs(bpm - round(bpm)) < 0.02:
            bpm = float(round(bpm))
        beat = 60.0 / bpm
        tb = AN.beat_origin(t, bpm)
        a = tb + math.floor((t[0] - tb) / beat) * beat - 4 * beat
        drift = AN.clock(notes, a, bpm)
        times, beats = np.array([0.0, 1.0e4]), np.array([0.0, 1.0e4 * bpm / 60.0])
        a, share, rate, g_fit = Q.fit_offset(notes, times, beats, a - 0.008, a + 0.008)
        g, cover, finer = AN.lattice(notes, a, rate, bpm)
        beat_at = lambda ct: ct * bpm / 60.0  # noqa: E731
        pw = [(a, 0.0, bpm)]
    else:
        segs = _split(np.asarray(t))
        if segs is None:
            raise SystemExit("  REFUSED: no single tempo explains this chart, and no split into %d admitted "
                             "segments does either" % MAX_SEGMENTS)
        pw = piecewise_map(segs)
        if pw is None:
            raise SystemExit("  REFUSED: %d tempo segments, but no boundary puts the next segment's lattice on a "
                             "48th of a beat inside the gap between them" % len(segs))
        info.update(tempo="piecewise", segments=[dict(rows=len(s[0]), bpm=round(s[1], 4), alignment=round(s[2], 4)) for s in segs])
        print("  PIECEWISE: %s" % ", ".join("%.3f bpm from %.2fs" % (bp, s) for s, _, bp in pw))
        a = pw[0][0]
        drift = clock_pw(notes, pw)
        beat_at, times, beats = make_beat_at(pw, a)
        a2, share, rate, g_fit = Q.fit_offset(notes, times, beats, a - 0.008, a + 0.008)
        pw = [(s + (a2 - a), b, bp) for s, b, bp in pw]
        a = a2
        beat_at, times, beats = make_beat_at(pw, a)
        bs = np.array([beat_at((n["t"] - a) * (1.0 + rate)) for n in notes])
        cover = {g2: float(np.mean(Q.grid_error(bs, g2) < Q.TOL)) for g2 in Q.GRIDS}
        top = max(cover.values())
        g = next(k for k in Q.GRIDS if cover[k] >= top - 0.005)
        finer = []
    print("  video clock corrected by up to %.1fms; lattice 1/%d (notes held within TOL: %s)%s"
          % (1000 * drift, g, " ".join("1/%d %.2f" % (k, v) for k, v in cover.items()),
             "" if g == g_fit else "; fit_offset alone would have chosen 1/%d" % g_fit))
    for g2, part in finer:
        print("  REVIEW: 1/%d would put %.1f%% of notes between 1/%d lines - a finer subdivision "
              "the footage only half resolves" % (g2, 100 * part, g))
    Q.quantise(notes, beat_at, a, g, rate=rate)
    kept = Q.dedupe(Q.keep_on_grid(notes))
    if combo_path:
        T_, V_ = combo_check.curve(combo_path)
        j = len(V_) - 1
        while j > 0 and V_[j - 1] == V_[j]:
            j -= 1
        jump = int(V_[j] - V_[j - 1]) if j > 0 else 0
        if j > 0 and jump >= 2 * ticks and T_[j] - T_[j - 1] <= 0.05:
            live = [n for n in kept if n.get("beat_end") is not None and n.get("hold_end", 0) >= T_[j] - 1.0]
            if live:
                last = max(live, key=lambda n: n["beat_end"])
                last["beat_end"] += jump / float(ticks)
                info["final_jump"] = dict(jump=jump, at=float(T_[j]), col=last["col"])
                print("  the counter jumps +%d at %.2fs, the video's end: column %d's last hold lengthened "
                      "by %.1f beats" % (jump, T_[j], last["col"], jump / float(ticks)))
    clipped = clip_through(kept, g)
    if clipped:
        info["clipped_holds"] = clipped
        print("  %d hold(s) ran through a later note in their own column: each now releases the row before it" % clipped)
    heads = sum(1 for n in kept if n.get("beat_end") is not None)
    print("  beat 0 at %.3fs of video; written on 1/%d of a beat; clock %+.4f%%; %d of %d notes kept"
          % (a, g, 100 * rate, len(kept), len(notes)))
    measures = author_notes.grid(kept, ncols, g)
    source = "https://youtu.be/%s" % vid
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with atomicio.atomic_open(out, "w", encoding="utf-8", newline="\n") as f:
        if len(pw) == 1:
            f.write(AN.header(title, artist, pw[0][2], a, ticks, source) + "\n")
            f.write(AN.block(ncols, desc, level, pw[0][2], a, ticks, measures))
        else:
            f.write(header_pw(title, artist, pw, a, ticks, source) + "\n")
            f.write(block_pw(ncols, desc, level, pw, a, ticks, measures))
    print("  %d measures, %d taps + %d holds -> %s" % (len(measures), len(kept) - heads, heads, out))
    info.update(bpms=[(round(b, 6), round(bp, 6)) for _, b, bp in pw], a=a, rate=rate, lattice=g, kept=len(kept),
                extracted=len(notes), drift_ms=round(1000 * drift, 2))
    return notes, info, "%s_ARCADE" % desc


def refine_clock(notes, blk, a, rate):
    """chart = A + B * video for the authored file, seeded from the authoring's own mapping
    (chart = (video - a) * (1 + rate)) and refitted as extract_repair.align refits it: a line through
    each extracted note and the file row within 60 ms of it in its column."""
    import bisect
    import extract_repair as E
    fnotes, _ = E.file_events(blk["rows"], blk["ncols"])
    B = 1.0 + rate
    A0 = -a * B
    n_fit = 0
    for _ in range(3):
        xs, ys = [], []
        for n in notes:
            col = fnotes.get(n["col"], [])
            if not col:
                continue
            u = A0 + B * n["t"]
            ts = [x[0] for x in col]
            j = bisect.bisect_left(ts, u - 0.06)
            if j < len(ts) and abs(ts[j] - u) <= 0.06:
                xs.append(n["t"])
                ys.append(ts[j])
        n_fit = len(xs)
        if n_fit < 20:
            break
        B, A0 = np.polyfit(xs, ys, 1)
        B = float(min(1.01, max(0.99, B)))
        A0 = float(A0)
    return A0, B, n_fit


def run(stage, vid, o, dest, final):
    """Author `vid` into `dest` under `stage`; returns its provenance (official_bench reads the tuner,
    closure_regions and final_anchor keys for the closure-free headline)."""
    if stage != "v1":
        raise SystemExit("unknown stage %r" % stage)
    import combo_reader as CR
    import price_ticks as P
    atlas = os.path.join(os.path.dirname(os.path.abspath(__file__)), o["atlas"])
    combo_path = CR.scan_path(vid, o["band"], atlas)
    notes, info, tag = author_lifted(vid, o.get("title", vid), int(o.get("level", 1)), int(o["cols"]), o["side"], o["band"],
                                     combo_path, dest)
    rows = CR.load_scan(vid, o["band"], atlas)
    import extract_repair as E
    blk = E.load_block(dest, tag)
    if not blk or blk.get("error"):
        raise P.Refused("the authored file does not convert: %s" % ((blk or {}).get("error") or "no block"))
    A0, B, n_fit = refine_clock(notes, blk, info["a"], info["rate"])
    prov = P.price(dest, tag, notes, rows, final, clock=(A0, B, n_fit), final_jump=info.get("final_jump"))
    return dict(prov, author=info)
