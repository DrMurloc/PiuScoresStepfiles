# The side pass of the official-footage benchmark (loop bucket #6): the REGIONS where a count-exact
# official file disagrees with its own video's combo counter by 2 or more. Review candidates only -
# nothing here edits a file, grades a chart or feeds the blind author.
#
# Why it exists. The benchmark's answer key is the repo's count-exact file, and "count-exact" is one
# number: the converter's taps + ticks equal to the catalog count. A file can hit that number through
# compensating errors (a tick too many in one hold and one too few in another; a tap the game never
# judged and one the file lacks). An Andamiro upload is AUTOPLAY - every event is judged, nothing
# resets the counter - so its counter is a running count of the chart's judged events, and at any
# quiet instant its read minus the file's own running count F(t) is the file's cumulative error up to
# there. A level that holds at 2 or more is a stretch the answer key itself may have wrong: a region
# to review before a blind author is marked down for disagreeing with it.
#
# HOW, all of it trace_audit's (imported, never changed): F(t) from trace_audit.load_events (the
# converter's own lattice enumeration, checked against its taps + ticks); the counter reads from the
# scan the benchmark's decode recorded (decode.json's scan_file, re-hashed: a moved scan is skipped);
# the video clock from the decode's cached sprite pass (note_extract.extract_video under no_decode, so
# no frame is ever read) aligned to the file's own notes by extract_repair.align - the tick loop's
# clock; the display lag, the misread drops, the quiet-read rule, the level fit and the STRONG test
# from trace_audit.trace, with the play a full combo (autoplay: judged = maxcombo = the file's count).
# The candidate regions are trace_audit's strong levels whose |level| >= --min-level (default 2);
# the |level| 1 ones and the timing-sensitive (unsettled) stretches are listed beside them, apart.
#
# It reads the answer key and the videos together, so it is grader-side (the blind author never runs
# it) and it runs on the TUNE split only: on a held-out chart it would show file-derived stats the
# held-out rules keep out of development until the sealed look. `--split` refuses anything else.
#
#   python -X utf8 -B tools/official_interior.py run [--split tune] [--min-level 2] [--ids ID,...] [--out F]
#   python -X utf8 -B tools/official_interior.py show [--in F]
import argparse
import datetime
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atomicio as A  # noqa: E402

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
OUT_DIR = os.path.join(ROOT, "work", "official-bench", "interior")
MIN_LEVEL = 2


def _sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def audit(row, min_level=MIN_LEVEL):
    """One chart: its counter against its pinned file, whole. Returns a record; `skipped` says why a
    chart could not be read (no decode yet, a moved scan, no clock)."""
    import official_bench as B
    import official_author as OA
    import trace_audit as TA
    import extract_repair as E
    import note_extract as NX
    P = TA.PARAMS
    rec = dict(id=row["id"], chart=row["chart"], vid=row["vid"], split=row["split"], mix=row["mix"], implied=row["implied"],
               classes=row["classes"], ssc_rel=row["ssc_rel"], blob=row["blob"], tag=row["tag"])
    dj = A.load_json(os.path.join(B.decode_dir(row["vid"]), "decode.json"))
    if not dj:
        return dict(rec, skipped="no decode.json yet")
    scan = os.path.join(ROOT, *dj["scan_file"].split("/")) if dj.get("scan_file") else None
    if not scan or not os.path.exists(scan) or _sha256(scan) != dj.get("scan_sha256"):
        return dict(rec, skipped="the counter scan the decode recorded is missing or moved")
    truth = B.truth_file(row)
    ev = TA.load_events(truth, row["tag"])
    if ev.get("error"):
        return dict(rec, skipped="file: " + ev["error"])
    if ev["implied"] != row["implied"]:
        return dict(rec, skipped="the file derives %d, not the manifest's %d" % (ev["implied"], row["implied"]))
    rows = A.read_jsonl(scan) or []
    mc = row["implied"]
    raw = sorted((float(t), int(v)) for t, v, c in rows if v is not None and c >= P["conf"] and 4 <= v <= mc)
    fin, finfo = OA.final_counter(row["vid"], row["band"], B.atlas_for(row))
    rec["counter_final"], rec["counter_final_info"] = fin, finfo
    blk = E.load_block(truth, row["tag"])
    fnotes, _ = E.file_events(blk["rows"], blk["ncols"])
    NX.CACHE = True
    try:
        notes, meta = NX.extract_video(row["vid"], row["ncols"], "1p", row["band"], dur=dj.get("dur"), quiet=True)
    except OA.DecodeRefused:
        return dict(rec, skipped="the decode's caches do not hold the sprite pass (no frame is read here)")
    a, b, n_fit, seed = E.align(notes, fnotes, blk["ncols"])
    rec["clock"] = dict(offset=round(-a / b if b else -a, 4), clock=round(100 * (b - 1), 4), fitted_on=n_fit, notes=len(notes),
                        floor=meta.get("floor"))
    if n_fit < P["min_fit"]:
        return dict(rec, skipped="the clock fitted only %d notes (%d needed)" % (n_fit, P["min_fit"]))
    play = dict(band=row["band"], judged=mc, maxcombo=mc, clean=True, good=0, bad=0, miss=0)
    tr = TA.trace(ev, raw, a, b, play, [], P)
    w = TA.judge_whole(tr, ev["rowt"], play, P)
    fmt = lambda s: dict(level=s["level"], first=round(s["first"], 3), last=round(s["last"], 3), n=s["n"])  # noqa: E731
    off = [fmt(s) for s in tr["strong"] if s["level"] != 0]
    rec.update(lag=tr["lag"], lag_taps=tr["lag_taps"], reads=tr["reads"], on_chain=tr["on_chain"], misreads_dropped=tr["misreads_dropped"],
               strong=len(tr["strong"]), evidence=len(tr["evidence"]), verdict=w["verdict"], reason=w["reason"],
               covered=w["covered"], blind_rows=w["blind_rows"], share_within_k=w["share_within_k"],
               candidates=[s for s in off if abs(s["level"]) >= min_level],
               minor=[s for s in off if abs(s["level"]) < min_level],
               unsettled=tr["unsettled"])
    return rec


def cmd_run(args):
    import official_bench as B
    import official_author as OA
    if args.split != "tune":
        B.die("the side pass reads the answer key against the video: it runs on tune only until the sealed look "
              "(a held-out chart's file-derived stats stay out of development)")
    OA.no_decode()
    m = B.load_manifest()
    rows = [r for r in m["charts"] if r["stratum"] == "truth" and r["split"] == args.split and r.get("cached")]
    if args.ids:
        want = set(args.ids.split(","))
        rows = [r for r in rows if r["id"] in want]
    out = []
    t0 = time.time()
    for i, r in enumerate(rows):
        try:
            rec = audit(r, args.min_level)
        except Exception as ex:     # one chart's failure is a row, not the pass's end
            rec = dict(id=r["id"], chart=r["chart"], vid=r["vid"], skipped="error: %s: %s" % (type(ex).__name__, str(ex)[:200]))
        out.append(rec)
        if rec.get("skipped"):
            continue
        print("%-44s %-9s lag %s strong %3d  cand %s%s" % (
            rec["chart"][:44], rec["verdict"], rec["lag"], rec["strong"],
            " ".join("%+d@%.1f-%.1fs(%d)" % (c["level"], c["first"], c["last"], c["n"]) for c in rec["candidates"]) or "-",
            "  minor %d" % len(rec["minor"]) if rec["minor"] else ""), flush=True)
    import official_bench as B2
    summ = dict(split=args.split, manifest_sha256=m["sha256"], min_level=args.min_level, charts=len(out),
                audited=sum(1 for r in out if not r.get("skipped")),
                skipped={}, verdicts={}, with_candidates=sum(1 for r in out if r.get("candidates")),
                candidate_regions=sum(len(r.get("candidates") or []) for r in out),
                with_minor=sum(1 for r in out if r.get("minor")),
                counter_final_equal=sum(1 for r in out if r.get("counter_final") == r.get("implied")),
                counter_final_read=sum(1 for r in out if r.get("counter_final") is not None),
                code=B2.digest({f: _sha256(os.path.join(TOOLS, f)) for f in ("official_interior.py", "trace_audit.py")}, 16),
                seconds=round(time.time() - t0, 1), made=datetime.datetime.now().isoformat(timespec="seconds"))
    for r in out:
        if r.get("skipped"):
            k = r["skipped"].split(":")[0]
            summ["skipped"][k] = summ["skipped"].get(k, 0) + 1
        else:
            summ["verdicts"][r["verdict"]] = summ["verdicts"].get(r["verdict"], 0) + 1
    dest = args.out or os.path.join(OUT_DIR, "interior-%s-%s.json" % (args.split, datetime.date.today().isoformat()))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    A.write_json(dest, dict(summary=summ, charts=out), indent=1, ensure_ascii=False)
    print("%d charts, %d audited (%s), skipped %s; %d with a region at |level| >= %d (%d regions), %d with a |level| 1 only; "
          "counter final equal to the file %d of %d read" % (
              summ["charts"], summ["audited"], summ["verdicts"], summ["skipped"], summ["with_candidates"], args.min_level,
              summ["candidate_regions"], summ["with_minor"], summ["counter_final_equal"], summ["counter_final_read"]))
    print("-> %s" % os.path.relpath(dest, ROOT))
    return 0


def cmd_show(args):
    d = A.load_json(args.inp)
    if not d:
        print("no such file: %s" % args.inp)
        return 2
    print(json.dumps(d["summary"], indent=1))
    for r in d["charts"]:
        if r.get("candidates"):
            print("%-44s %s" % (r["chart"][:44], "; ".join("%+d from %.2fs to %.2fs (%d reads)" % (c["level"], c["first"], c["last"], c["n"])
                                                           for c in r["candidates"])))
    return 0


def main():
    p = argparse.ArgumentParser(prog="official_interior.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--split", default="tune")
    r.add_argument("--min-level", type=int, default=MIN_LEVEL)
    r.add_argument("--ids")
    r.add_argument("--out")
    s = sub.add_parser("show")
    s.add_argument("--in", dest="inp", required=True)
    args = p.parse_args()
    return cmd_run(args) if args.cmd == "run" else cmd_show(args)


if __name__ == "__main__":
    sys.exit(main())
