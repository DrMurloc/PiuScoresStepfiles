# The counter-priced tick stage for a chart authored blind from autoplay footage (loop bucket #6):
# every hold region's judged ticks read off the video's own combo counter, and the file's
# #TICKCOUNTS written so the converter derives exactly that.
#
# author_new.py writes one #TICKCOUNTS for the whole chart and never tunes it. That cannot be right:
# 476 of the 565 count-exact official files change their tick rate, most of them through BPM changes
# that SCROLLS cancel, so the rate cannot be seen on screen at all - on L (PIU Edit) D27 the real
# holds run 6.9 to 41.3 ticks a second. What CAN be seen is the counter: on autoplay nothing is
# missed, so it climbs by exactly one per judged event, and the climb across a hold region, less the
# file's own tap rows over the same stretch, is that region's ticks.
#
# The pricing is the repair path's own (tools/tick_repair.py, validated by the tick loop): the
# counter's reads kept on their longest non-decreasing chain, the display lag measured on the
# chart's isolated taps, each region read on the plateau nearest it on either side, regions with no
# readable plateau between them priced together as one cluster, a pair of opposite-signed neighbours
# refused as a misread of the plateau they share, and a single integer rate (or two, split on a
# sixteenth-beat grid) found with the converter's own post-loop lattice count. What is NOT used, on
# purpose:
#   - no closure. price_clusters' two structural anchors (the counter is 0 before the first event,
#     it rests at the judged count after the last) are off - judged=None - so the final counter
#     never prices a region, and nothing absorbs a remainder;
#   - no tuner and no brute-force finisher (tools/author_ticks.py's loop is never called; only its
#     TICKCOUNTS writer, patch());
#   - no tail moves (the repair path's second resort): a blind file has no older release to move.
# A region the counter cannot read keeps a DEFAULT rate - the median rate of the regions it could,
# a prior from the same chart - and is reported as such. A cluster wider than the repair path's
# window (4 regions or 4 s) is authored from its measured total and reported as a window: its
# interior is not observed. Pricing is capped at 15 minutes, and a file whose implied count ends
# more than 25% off the counter's final is refused (bucket #6's guards). The cap is SOFT: it is
# checked between clusters, so one rate_cluster call already under way can run past it; the hard
# stop is the supervise job's own timeout (3600 s for an author job), and a job killed there leaves
# no author.json - the chart is MISSING, which the grader scores zero and refuses to record.
import os
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_repair as E   # noqa: E402  (piu-annotate on the path; refuses a converter without the lattice)
import tick_repair as T      # noqa: E402

CAP_SECONDS = 15 * 60
REFUSE_OFF = 0.25


class Refused(SystemExit):
    pass


def reads_of(rows, final):
    """(video time, value) of every confident read in range - tick_repair.reads_for's filter, over
    rows already loaded (the blind author may not read anything but its own video's scan)."""
    out = []
    for t, v, c in rows:
        if v is not None and c >= T.CONF and 4 <= v <= final:
            out.append((float(t), int(v)))
    return sorted(out)


def dense_lag(reads, taps, regions, clock, lo=0.0, hi=0.16, step=0.004):
    """The display lag on a chart too dense for tick_repair.measure_lag (it wants 15 taps with
    nothing judged a quarter second either side, and L (PIU Edit) D27 has none): the lag under which
    the most reads, clear of every event by JIT, show the value their stretch between two hold
    regions agrees on - between two regions the counter less the file's tap count is constant
    exactly when the reads are cut at the right instant."""
    import bisect
    events = sorted(taps + [x for r in regions for x in (r["t0"], r["t1"])])
    taps_s = sorted(taps)
    bounds = sorted(x for r in regions for x in (r["t0"], r["t1"]))
    best = (-1, T.LAG0)
    lag = lo
    while lag <= hi + 1e-9:
        groups = {}
        for t, v, run in reads:
            cut = clock.chart(t - lag)
            j = bisect.bisect_left(events, cut - T.JIT)
            if j < len(events) and events[j] <= cut + T.JIT:
                continue
            k = bisect.bisect_right(bounds, cut)
            if k % 2:                     # inside a hold region: its ticks are what is unknown
                continue
            groups.setdefault(k, []).append(v - bisect.bisect_right(taps_s, cut))
        score = sum(Counter(g).most_common(1)[0][1] for g in groups.values() if len(g) >= 2)
        if score > best[0]:
            best = (score, round(lag, 3))
        lag += step
    return best[1], best[0]


def price(path, tag, notes, scan_rows, final, key="authored", clock=None, final_jump=None):
    """Rewrite `path`'s #TICKCOUNTS from the counter. `clock` is (A, B, n): chart = A + B * video,
    as the authoring placed the notes; without it the file is aligned to the notes the repair
    path's way (extract_repair.align). Returns the provenance the grader reads: nothing here is a
    tuner or a closure region; a last cluster priced from the counter's end-of-video jump reads the
    value the video ends on, and is marked final_anchor (with final_jump) until the owner rules
    whether that read is closure-free."""
    t_start = time.time()
    blk = E.load_block(path, tag)
    if not blk or blk.get("error"):
        raise Refused("the authored file does not convert: %s" % ((blk or {}).get("error") or "no block"))
    ncols = blk["ncols"]
    prov = dict(stage="price_ticks", tuner=False, closure_regions=0, final_anchor=False, before=dict(
        taps=blk["taps"], ticks=blk["ticks"], implied=blk["implied"]), final=final)
    regions = T.regions_of(blk)
    if not regions:
        prov.update(regions=0, why="no holds: nothing to price")
        return prov
    taps = [r["t"] for r in blk["rows"] if "1" in r["line"][:ncols]]
    if clock is None:
        fnotes, _ = E.file_events(blk["rows"], ncols)
        a, b, n_fit, seed = E.align(notes, fnotes, ncols)
    else:
        a, b, n_fit = clock
    clock = T.Clock(a, b)
    reads = [(t, v, 0) for t, v in T.chain(reads_of(scan_rows, final))]
    lag, n_lag = T.measure_lag(reads, taps, regions, clock)
    lag_how = "isolated taps"
    if n_lag < 15:
        lag, n_lag = dense_lag(reads, taps, regions, clock)
        lag_how = "stretch agreement"
    clock.lag = lag
    D = final - blk["implied"]
    tol = max(8, 3 * abs(D) + 5)
    clusters = T.price_clusters(regions, taps, reads, clock, True, tol, None)
    # A video that fades out on its last hold never shows a plateau after it: the game credits the
    # rest of the hold at once, as one jump of the counter in the last frames (the D27: 1436 to 1500
    # in 33 ms), and the value after that jump IS a reading after the region - read, with 8 or more
    # frames agreeing, not assumed. Only for the chart's last cluster, only when no tap follows it,
    # and only from a clean reading before it. Reported as final_jump AND final_anchor: gate-v1 says
    # "no anchor on the final counter", and until the owner rules this read closure-free the grader
    # does not count it so (it reports the charts it would add apart).
    fj = None
    last = clusters[-1] if clusters else None
    if (final_jump and last is not None and last["price"] is None and last["why"] and "after" in last["why"]
            and last.get("before") and not last["before"].get("why")
            and not any(t > regions[last["regions"][-1]]["t1"] + 1e-6 for t in taps)):
        taps_s = sorted(taps)
        F_end = len(taps_s) + sum(r["ticks"] for r in regions)
        err_a, err_b = final - F_end, last["before"]["err"]
        p = last["ticks"] + (err_a - err_b)
        if p >= 0:
            last.update(price=p, diff=err_a - err_b, why=None, final_jump=True,
                        after=dict(value=final, cut=None, frames=final_jump.get("plateau_reads"), file=F_end, err=err_a))
            fj = dict(jump=final_jump.get("jump"), at=final_jump.get("at"), price=p)
    prov["final_anchor"] = bool(fj)
    prov.update(regions=len(regions), align=dict(a=round(a, 4), b=round(b, 6), fitted_on=n_fit), lag=lag, lag_taps=n_lag,
                lag_how=lag_how,
                reads=len(reads), deficit_before=D)
    text = open(path, encoding="utf-8", newline="").read()
    priced = [c for c in clusters if c["price"] is not None]
    rates, windows, failed, done = [], 0, [], []
    for c in priced:
        if time.time() - t_start > CAP_SECONDS:
            raise Refused("pricing passed its %d-minute cap" % (CAP_SECONDS // 60))
        span = max(c["b1"] - c["b0"], 1e-6)
        if len(c["regions"]) > T.WINDOW_REGIONS or c["t1"] - c["t0"] > T.WINDOW_SECONDS:
            windows += 1
        if c["price"] == c["ticks"]:
            done.append(c)
            rates.append(c["price"] / span)
            continue
        got = T.rate_cluster(text, key, tag, c, c["price"])
        if got is None:
            failed.append(dict(t0=c["t0"], t1=c["t1"], price=c["price"], ticks=c["ticks"]))
            continue
        text, plan, ref = got
        c["plan"] = plan
        done.append(c)
        rates.append(c["price"] / span)
    # the regions the counter could not read: the chart's own median measured rate, as a prior
    unpriced = [c for c in clusters if c["price"] is None]
    default = None
    if unpriced and rates:
        rs = sorted(rates)
        default = rs[len(rs) // 2]
        import lattice_reauthor as L
        for c in unpriced:
            tmp = T.scratch_file(key, text)
            try:
                cnt = L.Counts(tmp, tag)
            finally:
                T.drop(tmp)
            b0, b1 = T.exact(c["b0"]), T.exact(c["b1"])
            r = max(1, int(round(default)))
            text = T.write_schedule(text, tag, L.with_region(dict(cnt.base), b0, b1, [(b0, r)]))
    import atomicio
    atomicio.write_text(path, text, encoding="utf-8", newline="")
    after = E.load_block(path, tag)
    if not after or after.get("error"):
        raise Refused("the priced file does not convert")
    landed = sum(1 for c in done if T.span_ticks(after, c["t0"], c["t1"]) == c["price"])
    prov.update(clusters=len(clusters), priced_clusters=len(priced), priced_regions=sum(len(c["regions"]) for c in priced),
                authored_clusters=len(done), landed=landed, windows=windows, rate_failures=failed,
                unpriced_clusters=len(unpriced), unpriced_regions=sum(len(c["regions"]) for c in unpriced),
                unpriced_why=dict(Counter((c["why"] or "").split(" (")[0] for c in unpriced)),
                default_rate=round(default, 3) if default else None, final_jump=fj,
                last_cluster=last and dict(regions=last["regions"], t0=last["t0"], t1=last["t1"], ticks=last["ticks"],
                                           price=last["price"], why=last["why"], before=last.get("before"),
                                           jump_seen=bool(final_jump)),
                after=dict(taps=after["taps"], ticks=after["ticks"], implied=after["implied"]),
                seconds=round(time.time() - t_start, 1))
    if final and abs(after["implied"] - final) > REFUSE_OFF * final:
        raise Refused("the priced file derives %d, more than %d%% off the counter's final %d" % (
            after["implied"], round(100 * REFUSE_OFF), final))
    return prov
