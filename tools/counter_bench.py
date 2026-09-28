# The combo-counter reader's benchmark: how well an atlas reads the counter, graded against labels the
# reader never produced.
#
# Every tick price, interior audit and official-upload count reads the combo counter, and on
# 2026-09-26 the research found the Phoenix 1 atlas cannot read a 9 (no full-combo chain holds a value
# ending in 9; one fragment glyph, d5_imag1, wins every sampled 9-as-5 frame). An atlas is fixed by
# adding and removing glyph templates, and this tool is how a revision is judged.
#
# THE LABELS come only from a count-exact file's running count F(cut), never from the reader's own
# plateaus (which hold no 9s). On a play that counted every event (maxcombo == judged: no GOOD, BAD or
# MISS) the counter at video time T shows the file's judged events up to cut = a + b * (T - lag): the
# clock (a, b) is the tick loop's, the file's own notes matched on screen (note_extract +
# extract_repair.align, taken from the census records or measured by trace_audit.measure_clock), and
# the display lag is tick_repair.measure_lag on the revision-0 reads (step timing, not digits) - all
# three frozen at `labels` and never refitted, so every revision is graded against the same numbers. A
# frame is labelled only at a QUIET instant: its cut at least QUIET from every judged event, outside
# every hold region (and HOLD_MARGIN around it), before the file's last event, and F(cut) >= 4 (the
# counter draws nothing below). A FLAGGED chart (quarantine, owner revisit, oracle conflict, demoted)
# leaves before any population is drawn: it is in neither the bench, the finals nor the split, and
# neither is a band that more than one unflagged chart claims. The BENCH is the clean plays of
# PROTECTED exact charts in sources/corpus-grade.json (an edit-derived chart's ticks may have been
# priced by this counter), minus the trace audit's OFF charts, corrupt footage and cell_reader videos.
# The FINALS are every other full combo (no BAD, no MISS: the counter never resets and rests at P+G, a
# GOOD neither breaking nor incrementing it), exact or not, one play per band: a second oracle that
# needs no clock - the value at least 5 confident reads agree on in the counter's last 3 visible
# seconds against the certified P+G.
#
# THE SPLIT is three-way (tune / validate / sealed, 2:1:1), grouped so a video and every chart of one
# song family land in one split, stratified by channel, seeded by a fixed salt; every chart named in
# docs/ or tools/ is tune-only, and so is every band a tune look has read (tune-looks.jsonl: grade,
# audit and harvest log the bands they read), so a re-drawn split never moves a play whose reads were
# seen into a held-out split. It is frozen and hashed at `freeze`, and a freeze is replaced only by
# `freeze --supersede REASON`, only while no held-out look exists: the old freeze and every grade and
# audit made on it move to work/counter-bench/superseded/<n>/, and freeze-history.jsonl (in the
# committed record) says why. Held-out looks (validate, sealed) are appended to a hash-chained ledger
# (work/counter-bench/heldout-ledger.jsonl) and capped; a revision is registered (`register`, its
# templates by content) before anything grades it.
#
# THE GLYPH CROP CACHE makes a revision gradable offline. `crop` decodes a band once and keeps, for
# every frame it keeps, exactly what combo_reader.read_frame hands the classifier - whether the COMBO
# label was found, and each digit box's normalized glyph and width - which depends on the label
# templates and the segmentation code, never on the digit templates. `score` matches every unique
# glyph against every template in the pool (the atlas's glyphs, pruned ones included, and
# candidates), and any atlas is then a subset of columns: `Reads` reproduces read_frame's value and
# confidence per frame without decoding (`verify` checks that against the manifest's scans, row for
# row, and records the crop code it checked; nothing grades until at least VERIFY_MIN scans have
# verified under the crop code in use). The bench reads every STRIDE-th frame (every frame is decoded, one in two cropped: the shared
# machine ran a whole-frame crop at 20 fps); the tick ships' bands are cropped whole for `replay`,
# and a non-bench full combo only in its last TAIL_S seconds.
#
#   python -X utf8 -B tools/counter_bench.py freeze [--date YYYY-MM-DD] [--supersede REASON]
#   python -X utf8 -B tools/counter_bench.py crop <vid> <band> [--tail S] [--stride N]
#   python -X utf8 -B tools/counter_bench.py jobs crops|backfill|official --out <jobs.jsonl> [--atlas <dir>]
#   python -X utf8 -B tools/counter_bench.py score [--workers N]
#   python -X utf8 -B tools/counter_bench.py verify [--limit N]
#   python -X utf8 -B tools/counter_bench.py labels [--decode]
#   python -X utf8 -B tools/counter_bench.py register --name N (--atlas <dir> | --from REV [--drop names] [--add shas]) [--note T]
#   python -X utf8 -B tools/counter_bench.py grade (--rev NAME | --atlas <dir>) --split tune|validate|sealed [--json OUT] [--purpose T] [--allow-pending-crops]
#   python -X utf8 -B tools/counter_bench.py gate --base <grade.json> --head <grade.json> [--throughput-drop X]
#   python -X utf8 -B tools/counter_bench.py throughput --revs rev0,revN [--vid V --band B] [--frames N]
#   python -X utf8 -B tools/counter_bench.py audit --rev NAME [--split tune]
#   python -X utf8 -B tools/counter_bench.py itemize --base REV --head REV
#   python -X utf8 -B tools/counter_bench.py harvest --rev NAME --batch B [--per-digit N] [--digits 0123456789] [--floor F]
#   python -X utf8 -B tools/counter_bench.py packets --batch B [--templates REV] [--candidates B] [--seed-source rest|p2atlas] [--x-seeds-per-packet N]
#   python -X utf8 -B tools/counter_bench.py answers --batch B --a <answers.json> --b <answers.json> [--a-transcript P --b-transcript P]
#   python -X utf8 -B tools/counter_bench.py replay --rev NAME
#   python -X utf8 -B tools/counter_bench.py manifest-baseline
#   python -X utf8 -B tools/counter_bench.py probe-font <vid> <band>
#   python -X utf8 -B tools/counter_bench.py record [--date YYYY-MM-DD]
#
# Everything it writes lives under work/counter-bench/ (the crop and score caches, the frozen freeze and
# labels, revisions, grades, the ledger), work/blind/counter-1/ and work/blind-keys/counter-1/ (packets
# and their keys); the committed record is sources/counter-bench-<date>.json. It never writes a scan, a
# certification ledger or anything under simfiles/, and asserts at the end of every grading phase that
# the three certification ledgers still hash as they did at the freeze (finals and certification never
# mix).
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bisect
import glob
import hashlib
import json
import math
import random
import re
import time
from collections import Counter, defaultdict

import cv2
import numpy as np

import atomicio as A
import combo_reader as cr
import guards as G
from cachekey import code_stamp, digest, suffixed

ROOT = cr.ROOT
BENCH = os.path.join(ROOT, "work", "counter-bench")
CROPS = os.path.join(BENCH, "crops")
SCORES = os.path.join(BENCH, "scores")
LABELS = os.path.join(BENCH, "labels")
POOL = os.path.join(BENCH, "pool")                 # every template ever scored, by content sha
LEDGER = os.path.join(BENCH, "heldout-ledger.jsonl")
TUNE_LOOKS = os.path.join(BENCH, "tune-looks.jsonl")     # every band a tune look read: tune-only at any re-draw
FREEZE_HISTORY = os.path.join(BENCH, "freeze-history.jsonl")
SUPERSEDED = os.path.join(BENCH, "superseded")
VERIFY_REC = os.path.join(BENCH, "verify.json")
VERIFY_MIN = 10        # scans verified row for row under the crop code in use before anything grades
PY = sys.executable

QUIET = 0.100          # s: a labelled frame's cut is at least this far from every judged event
HOLD_MARGIN = 0.080    # s: nor inside a hold region or this close to one
REST_GAP = 0.300       # s: a rest frame's cut is at least this long after the file's last event
FLOORS = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85]   # the consumers' confidence floors
CONSUMER_FLOORS = (0.60, 0.70)                              # tick_repair / trace_audit, and 0.7
SALT = "counter-bench-2026-09-27"
SPLIT_RATIO = (("tune", 2), ("validate", 1), ("sealed", 1))
HELDOUT_CAP = {"validate": 24, "sealed": 6}
MAX_PER_DIGIT = 8
# the Phoenix 1 atlas as it has stood since 3610e97 (2026-08-30 20:59:32 -0400): a scan older than
# this was read with an earlier atlas
ATLAS_SINCE = 1788137972.0
CERT_LEDGERS = ("sources/certification-2026-08-30.json", "sources/certification-corpus-2026-09-10.json",
                "work/certification-tail.json")


def rel(p):
    return os.path.relpath(p, ROOT).replace(os.sep, "/")


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha_obj(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def cert_hashes():
    return {p: (sha_file(os.path.join(ROOT, p)) if os.path.exists(os.path.join(ROOT, p)) else None) for p in CERT_LEDGERS}


def assert_certification(freeze):
    """Finals and certification never mix: the three certification ledgers hash as they did at the freeze."""
    now = cert_hashes()
    moved = [p for p, h in freeze["cert_ledgers"].items() if now.get(p) != h]
    if moved:
        print("REFUSED: certification ledger(s) changed since the freeze: %s" % ", ".join(moved), file=sys.stderr)
        sys.exit(2)


# ---------------------------------------------------------------- the population and the freeze

def band_of(cert, vid, side):
    e = cert.get(vid) or {}
    other = e.get("2p" if side == "1p" else "1p") or {}
    return "C" if not other.get("judged") else ("L" if side == "1p" else "R")


def num(x):
    s = str(x if x is not None else "").strip()
    return int(s) if s.isdigit() else None


def song_family(chart):
    """The song a chart belongs to, its cut variants folded in: 'Slam - SHORT CUT - S10' -> 'slam'."""
    s = re.sub(r"\s+[SD]P?\d+$", "", chart)
    s = re.sub(r"\s*-\s*(SHORT CUT|FULL SONG|REMIX)\s*-?\s*", " ", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip().lower()


def named_in_docs_or_code(names):
    """Every chart name that appears verbatim in docs/, tools/, README.md or CLAUDE.md: tune-only."""
    texts = []
    for p in glob.glob(os.path.join(ROOT, "docs", "**", "*.md"), recursive=True) + glob.glob(os.path.join(ROOT, "tools", "*.py")) + \
            [os.path.join(ROOT, "README.md"), os.path.join(ROOT, "CLAUDE.md")]:
        if os.path.exists(p) and not p.endswith("counter_bench.py"):
            texts.append(open(p, encoding="utf-8", errors="replace").read())
    blob = "\n".join(texts)
    return {n for n in names if n in blob}


def scan_manifest(cert_bands):
    """Every plain Phoenix 1 scan in work/combo, with its provenance and whether the bench may use it."""
    cell = set(os.listdir(os.path.join(ROOT, "tools", "atlas-cell")))
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, "work", "combo", "*.jsonl"))):
        parts = os.path.basename(p).split(".")
        if len(parts) != 3:
            continue            # another atlas's scan, or a keyed one
        vid, band = parts[0], parts[1]
        side = A.load_json(A.done_path(p), quiet=True)
        st, why = A.jsonl_status(p)
        mt = os.path.getmtime(p)
        prov = "ok"
        if vid in cell or (side or {}).get("tool") == "cell_reader":
            prov = "cell_reader"
        elif G.footage_corrupt_reason(vid, band):
            prov = "footage-corrupt"
        elif st != "ok":
            prov = "broken"
        elif mt < ATLAS_SINCE:
            prov = "pre-atlas"
        out.append(dict(vid=vid, band=band, path=rel(p), bytes=os.path.getsize(p), sha256=sha_file(p),
                        mtime=time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(mt)), sealed=side is not None,
                        provenance=prov, certified=sorted(cert_bands.get((vid, band), []))))
    return out


def looked_bands():
    """Every band a tune look has read (grade, audit and harvest append the bands they read to
    tune-looks.jsonl): a re-drawn split keeps each of them in tune, so a play whose reads were seen
    never lands in a held-out split."""
    return {(v, b) for row in (A.read_jsonl(TUNE_LOOKS, quiet=True) or []) for v, b in row.get("bands") or []}


def note_tune_look(kind, rev, bands, note=""):
    """Append a tune look's bands to tune-looks.jsonl (the whole file rewritten atomically)."""
    rows = A.read_jsonl(TUNE_LOOKS, quiet=True) or []
    rows.append(dict(time=time.strftime("%Y-%m-%dT%H:%M:%S"), kind=kind, rev=rev, note=note, bands=sorted([list(b) for b in set(bands)])))
    os.makedirs(BENCH, exist_ok=True)
    A.write_text(TUNE_LOOKS, "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def freeze(date):
    import corpus_map
    cert = corpus_map.certification()
    charts = corpus_map.charts()
    grade = json.load(open(os.path.join(ROOT, "sources", "corpus-grade.json"), encoding="utf-8"))
    audit = json.load(open(os.path.join(ROOT, "sources", "trace-audit-2026-09-27.json"), encoding="utf-8"))
    off = sorted(r["chart"] for r in audit["charts"] if r.get("verdict") == "OFF")
    vm = json.load(open(os.path.join(ROOT, "work", "corpus-video-map.json"), encoding="utf-8"))
    chan = {v["vid"]: v.get("channel") or "?" for v in vm}
    for v in json.load(open(os.path.join(ROOT, "sources", "video-map.json"), encoding="utf-8")):
        chan.setdefault(v["vid"], v.get("channel") or "?")
    cell = set(os.listdir(os.path.join(ROOT, "tools", "atlas-cell")))
    rows = []
    cert_bands = defaultdict(list)
    for g in grade["charts"]:
        c = charts.get(g["chart"])
        if not c:
            continue
        vid, side = g["vid"], g["side"]
        band = band_of(cert, vid, side)
        cert_bands[(vid, band)].append(g["chart"])
        s = (cert.get(vid) or {}).get(side) or {}
        P, Gr, Gd, B, M, MC, J = (num(s.get(k)) for k in ("perfect", "great", "good", "bad", "miss", "maxcombo", "judged"))
        clean = MC is not None and J is not None and MC == J
        # a full combo (no BAD, no MISS): the counter never resets, so it rests at P+G (a GOOD
        # neither breaks nor increments it) - the finals oracle; only a clean play (no GOOD either)
        # also counts every judged event, which the F(cut) labels need
        full_combo = B == 0 and M == 0 and P is not None and Gr is not None and MC == P + Gr
        why = []
        if g["flags"]:
            # quarantine, owner revisit, oracle conflict, demotion: out before any population is
            # drawn - never benchmarked, neither in the bench nor in the finals nor in the split
            why.append("flagged " + ",".join(g["flags"]))
        if not full_combo:
            why.append("not a full combo")
        if G.footage_corrupt_reason(vid, band):
            why.append("footage corrupt")
        if vid in cell:
            why.append("cell_reader video")
        rows.append(dict(chart=g["chart"], key=g["key"], ssc_rel=g["ssc_rel"], tag=g["tag"], vid=vid, side=side, band=band,
                         channel=chan.get(vid, "?"), tier=g.get("tier"), exact=g["exact"], flags=g["flags"],
                         judged=J, maxcombo=MC, pg=(P or 0) + (Gr or 0) if P is not None and Gr is not None else None,
                         clean=clean, full_combo=full_combo, why=why, family=song_family(g["chart"])))
    # one play per band: a band more than one unflagged chart claims is an attribution the bench
    # cannot settle (its certified P+G is one play, counted once or not at all)
    claims = Counter((r["vid"], r["band"]) for r in rows if not r["flags"])
    for r in rows:
        n = claims[(r["vid"], r["band"])]
        if not r["flags"] and n > 1:
            r["why"].append("band claimed by %d unflagged charts" % n)
    for r in rows:
        r["finals"] = not r["why"]
        why = r["why"]
        if r["finals"] and not r["clean"]:
            why.append("GOODs (not a clean play)")
        if not r["exact"]:
            why.append("not exact")
        elif r["tier"] != "PROTECTED":
            # an edit-derived chart the trace audit has not promoted: its ticks may have been priced
            # by this very counter, which then cannot also define its labels
            why.append("PROVISIONAL (edit-derived, not promoted)")
        if r["chart"] in off:
            why.append("trace audit OFF")
        r["bench"] = not why
    finals = [r for r in rows if r["finals"]]
    fb = Counter((r["vid"], r["band"]) for r in finals)
    assert max(fb.values(), default=1) == 1, "a band holds two finals plays"
    assert not any(r["flags"] for r in rows if r["finals"] or r["bench"]), "a flagged chart in a population"
    # groups: a video and a song family are one group, joined transitively (union-find)
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        parent[find(a)] = find(b)
    for r in finals:
        union("v:" + r["vid"], "f:" + r["family"])
    named = named_in_docs_or_code({r["chart"] for r in finals})
    looked = looked_bands()
    pinned = {r["chart"] for r in finals if r["chart"] in named or (r["vid"], r["band"]) in looked}
    groups = defaultdict(list)
    for r in finals:
        groups[find("v:" + r["vid"])].append(r)
    split = {}
    strata = defaultdict(list)
    for gk, rs in groups.items():
        if any(r["chart"] in pinned for r in rs):
            for r in rs:
                split[r["chart"]] = "tune"
            continue
        ch = Counter(r["channel"] for r in rs).most_common(1)[0][0]
        strata["NEVSISTER" if ch == "NEVSISTER" else "other"].append(gk)
    order = [name for name, k in SPLIT_RATIO for _ in range(k)]
    for st, gks in sorted(strata.items()):
        gks.sort(key=lambda gk: hashlib.sha256((SALT + "\0" + gk).encode("utf-8")).hexdigest())
        for i, gk in enumerate(gks):
            for r in groups[gk]:
                split[r["chart"]] = order[i % len(order)]
    for r in rows:
        r["split"] = split.get(r["chart"])
        r["tune_only"] = r["chart"] in pinned
        r["pin"] = ("named" if r["chart"] in named else "looked") if r["chart"] in pinned else None
    cb = {k: v for k, v in cert_bands.items()}
    manifest = scan_manifest(cb)
    out = dict(tool="counter_bench", date=date, head=git_head(), salt=SALT, quiet=QUIET, hold_margin=HOLD_MARGIN, rest_gap=REST_GAP,
               floors=FLOORS, split_ratio=SPLIT_RATIO, heldout_cap=HELDOUT_CAP, trace_audit_off=off,
               cert_ledgers=cert_hashes(), corpus_grade_sha=sha_file(os.path.join(ROOT, "sources", "corpus-grade.json")),
               looked_bands=sorted([list(b) for b in looked]), scans=manifest, charts=rows)
    out["scans_sha"] = sha_obj(manifest)
    out["split_sha"] = sha_obj(sorted((r["chart"], r["split"]) for r in rows if r["split"]))
    out["population_sha"] = sha_obj([(r["chart"], r["vid"], r["band"], r["bench"], r["finals"]) for r in rows])
    path = os.path.join(BENCH, "freeze-%s.json" % date)
    old_paths = sorted(glob.glob(os.path.join(BENCH, "freeze-*.json")))
    if old_paths:
        old = A.load_json(old_paths[-1])
        if old and old_paths[-1] == path and (old.get("split_sha"), old.get("population_sha")) == (out["split_sha"], out["population_sha"]):
            print("freeze %s already exists (same split and population); left as it is" % rel(path))
            return old
        reason = arg("--supersede")
        if not reason:
            print("REFUSED: %s exists with another split or population (or date); a freeze is replaced only by "
                  "`freeze --supersede REASON`, before any held-out look" % rel(old_paths[-1]), file=sys.stderr)
            sys.exit(2)
        if ledger_rows():
            print("REFUSED: the held-out ledger has %d rows: a population never changes after a held-out look" % len(ledger_rows()),
                  file=sys.stderr)
            sys.exit(2)
        if old is None:
            sys.exit("REFUSED: %s does not load; look at it before superseding it" % rel(old_paths[-1]))
        supersede(old_paths, old, out, reason)
    os.makedirs(BENCH, exist_ok=True)
    A.write_json(path, out, encoding="utf-8", indent=1)
    pv = Counter(s["provenance"] for s in manifest)
    print("scans %d: %s" % (len(manifest), dict(pv)))
    print("certified charts %d (flagged, out of every population: %d); full combos usable for finals %d on %d bands; "
          "bench (clean, exact, PROTECTED, unflagged) %d" % (
              len(rows), sum(1 for r in rows if r["flags"]), len(finals), len(fb), sum(r["bench"] for r in rows)))
    for sp, _ in SPLIT_RATIO:
        print("  %-8s finals %3d  bench %3d  videos %3d" % (sp, sum(1 for r in finals if r["split"] == sp),
                                                          sum(1 for r in rows if r["bench"] and r["split"] == sp),
                                                          len({r["vid"] for r in finals if r["split"] == sp})))
    print("tune-only: %d named in docs/code, %d more on a band a tune look read; split sha %s" % (
        sum(1 for r in finals if r["pin"] == "named"), sum(1 for r in finals if r["pin"] == "looked"), out["split_sha"][:16]))
    print("wrote", rel(path))
    return out


def freeze_summary(fz, path=None):
    fin = [r for r in fz["charts"] if r["finals"]]
    return dict(path=path, date=fz.get("date"), head=fz.get("head"), split_sha=fz["split_sha"], population_sha=fz["population_sha"],
                scans_sha=fz["scans_sha"], finals=len(fin), bench=sum(1 for r in fz["charts"] if r["bench"]),
                finals_by_split={sp: sum(1 for r in fin if r["split"] == sp) for sp, _ in SPLIT_RATIO})


def supersede(old_paths, old, new, reason):
    """Move the current freeze, and every grade, audit and label set made on it, to superseded/<n>/,
    and append why to freeze-history.jsonl."""
    hist = A.read_jsonl(FREEZE_HISTORY, quiet=True) or []
    n = len(hist) + 1
    dest = os.path.join(SUPERSEDED, str(n))
    if os.path.exists(dest):
        sys.exit("REFUSED: %s exists" % rel(dest))
    os.makedirs(dest)
    moved = []
    for p in old_paths:
        os.replace(p, os.path.join(dest, os.path.basename(p)))
        moved.append(rel(os.path.join(dest, os.path.basename(p))))
    for sub in ("grades", "audits", "labels"):
        src = os.path.join(BENCH, sub)
        if os.path.isdir(src) and os.listdir(src):
            os.replace(src, os.path.join(dest, sub))
            moved.append(rel(os.path.join(dest, sub)))
    li = os.path.join(BENCH, "labels-index.json")
    if os.path.exists(li):
        os.replace(li, os.path.join(dest, "labels-index.json"))
        moved.append(rel(os.path.join(dest, "labels-index.json")))
    was = {r["chart"]: r["split"] for r in old["charts"] if r.get("split")}
    now = {r["chart"]: r["split"] for r in new["charts"] if r.get("split")}
    row = dict(i=n, time=time.strftime("%Y-%m-%dT%H:%M:%S"), reason=reason,
               old=freeze_summary(old, rel(os.path.join(dest, os.path.basename(old_paths[-1])))), new=freeze_summary(new),
               split_changed=sum(1 for c in now if c in was and was[c] != now[c]), left_finals=sorted(set(was) - set(now)),
               entered_finals=sorted(set(now) - set(was)), moved=moved)
    A.write_text(FREEZE_HISTORY, "".join(json.dumps(r, sort_keys=True) + "\n" for r in hist + [row]), encoding="utf-8")
    print("superseded %s (#%d): %d charts changed split; left the finals: %s" % (
        rel(old_paths[-1]), n, row["split_changed"], ", ".join(row["left_finals"]) or "none"))


def load_freeze(date=None):
    paths = sorted(glob.glob(os.path.join(BENCH, "freeze-*.json")))
    if date:
        paths = [p for p in paths if p.endswith("freeze-%s.json" % date)]
    if not paths:
        sys.exit("no freeze under %s - run `counter_bench.py freeze` first" % rel(BENCH))
    fz = A.load_json(paths[-1])
    if fz is None:
        sys.exit("the freeze %s does not load" % rel(paths[-1]))
    return fz


def git_head():
    import subprocess
    r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip()


# ---------------------------------------------------------------- the glyph crop cache

def label_digest():
    """The COMBO label templates the crops were found with (the P1 atlas's: every digit revision
    keeps them)."""
    h = hashlib.sha256()
    for p in sorted(glob.glob(os.path.join(cr.ATLAS, "label_*.png"))):
        h.update(os.path.basename(p).encode() + b"\0" + open(p, "rb").read() + b"\0")
    return h.hexdigest()[:16]


def _glyph_features(hsv, rail_cols, lab, st, mask, box):
    """(connected components in the box, rail columns through it, how far the component it belongs
    to runs below it): what admission needs to know about a glyph beyond its pixels. A rail column
    is a column of the digit window that is saturated from top to bottom (a hold's rail scrolling
    through the counter; the digits' own colored edge never spans the window); `lab`/`st` are the
    window mask's connected components."""
    x, y, w, h = box
    sub = (mask[y:y + h, x:x + w] > 0).astype(np.uint8)
    _, _, st1, _ = cv2.connectedComponentsWithStats(sub, 8)
    ncc = int(sum(1 for s in st1[1:] if s[4] >= 3))
    rail = int(rail_cols[max(0, x - 2):x + w + 2].sum())
    ids = set(np.unique(lab[y:y + h, x:x + w]).tolist()) - {0}
    below = max((int(st[i][1] + st[i][3]) - (y + h) for i in ids), default=0)
    return ncc, rail, max(0, below)


def _crop_frame(frame, side, labels):
    """What read_frame hands the classifier for one frame: (label found, row height, [(glyph,
    box width, features)])."""
    hit = cr.find_label(frame, side, labels)
    if hit is None:
        return 0, 0, []
    cx, ly = hit
    x0 = max(0, int(cx - 185)); x1 = min(frame.shape[1], int(cx + 185))
    y0 = int(ly + 26); y1 = min(frame.shape[0], int(ly + 102))
    mask, row = cr.digit_boxes(frame, x0, x1, y0, y1, cx_local=cx - x0)
    if not row:
        return 1, 0, []
    hsv = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    rail_cols = (((hsv[:, :, 1] >= 80) & (hsv[:, :, 2] >= 100)).mean(axis=0) >= 0.9).astype(np.int32)
    _, lab, st, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), 8)
    return 1, int(row[0][3]), [(cr.norm_glyph(mask, b), int(b[2]), _glyph_features(hsv, rail_cols, lab, st, mask, b)) for b in row]


def crop_params(vid, band, tail=None, stride=1):
    """`tail`: only the last `tail` seconds of the video (a full combo's final needs nothing else).
    `stride`: every frame is decoded, one in `stride` is cropped (the bench reads every other frame:
    on a machine five other loops share, a whole-frame crop ran at 20 fps)."""
    p = dict(cache="counter glyph crops", tool="counter_bench", vid=vid, band=band, labels=label_digest(),
             glyph_h=cr.GLYPH_H, digit_w=cr.DIGIT_W, label_band=list(cr.LABEL_BAND), half={k: list(v) for k, v in cr.HALF.items()},
             code=code_stamp(cr.find_label, cr.digit_boxes, cr.norm_glyph, _crop_frame, _glyph_features, _crop_scan))
    if tail:
        p["tail"] = float(tail)
    if stride > 1:
        p["stride"] = int(stride)
        p["stride_code"] = code_stamp(_crop_scan_strided)
    return p


def crop_path(vid, band, tail=None, stride=1):
    return suffixed(os.path.join(CROPS, "%s.%s.npz" % (vid, band)), ".npz", crop_params(vid, band, tail, stride))


TAIL_S = 40.0
STRIDE = 2      # the bench's frame stride: a whole-frame crop is read at every other frame too


def crop_path_any(vid, band, stride=STRIDE):
    """The crops a reader at this stride can use: whole-video ones (every frame, or every `stride`th),
    else the tail's."""
    cands = [crop_path(vid, band)] + ([crop_path(vid, band, None, stride)] if stride > 1 else []) +         [crop_path(vid, band, TAIL_S, stride)] * (stride > 1) + [crop_path(vid, band, TAIL_S)]
    for c in cands:
        if os.path.exists(c):
            return c
    return cands[0]


def _crop_scan(cap, side, labels, t1, state):
    t = 0.0
    state["stopped"] = "range end"
    while t < t1:
        ok, frame = cap.read()
        if not ok:
            state["stopped"] = "decoder stopped"
            return
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        yield round(t, 4), _crop_frame(frame, side, labels)


def _crop_scan_strided(cap, side, labels, t1, state, stride):
    """_crop_scan at every `stride`th frame (the first included): the others are decoded (grab) and
    not retrieved, so a kept frame is the very frame a sequential read returns there."""
    t, k = 0.0, 0
    state["stopped"] = "range end"
    while t < t1:
        if k % stride:
            ok = cap.grab()
            frame = None
        else:
            ok, frame = cap.read()
        if not ok:
            state["stopped"] = "decoder stopped"
            return
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        if frame is not None:
            yield round(t, 4), _crop_frame(frame, side, labels)
        k += 1


def build_crops(vid, band, tail=None, stride=1):
    """Decode the band once, exactly as combo_reader.scan reads it (from 0, every frame, the same
    timestamps), and keep the crops."""
    out = crop_path(vid, band, tail, stride)
    if A.load_npz(out, required=("t", "u_pix"), quiet=True) is not None:
        print("%s: already built" % rel(out))
        return out
    import supervise
    _, labels = cr.load_atlas(cr.ATLAS)
    t_start = time.time()
    with supervise.decode_slot(job="counter_bench crop %s.%s" % (vid, band)):
        cap = cv2.VideoCapture(cr.video_path(vid))
        fps = cap.get(cv2.CAP_PROP_FPS)
        dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
        cap.set(cv2.CAP_PROP_POS_MSEC, 1000.0 * max(0.0, dur - tail) if tail else 0.0)
        ts, lab, rowh, gstart, gn = [], [], [], [], []
        g_uid, g_w, g_ncc, g_rail, g_below = [], [], [], [], []
        uniq, u_list = {}, []
        state = {}
        frames = _crop_scan(cap, band, labels, dur, state) if stride <= 1 else _crop_scan_strided(cap, band, labels, dur, state, stride)
        for t, (lb, rh, gl) in frames:
            ts.append(t); lab.append(lb); rowh.append(rh); gstart.append(len(g_uid)); gn.append(len(gl))
            for img, w, (ncc, rail, below) in gl:
                k = (img.shape[1], img.tobytes())
                u = uniq.get(k)
                if u is None:
                    u = uniq[k] = len(u_list)
                    u_list.append(img)
                g_uid.append(u); g_w.append(w); g_ncc.append(ncc); g_rail.append(rail); g_below.append(below)
        cap.release()
    stopped = state.get("stopped")
    if stopped == "decoder stopped" and ts and ts[-1] >= dur - 0.5:
        stopped = "end of video"
    u_w = np.array([u.shape[1] for u in u_list], np.int16)
    u_off = np.concatenate([[0], np.cumsum(u_w.astype(np.int64))]) if len(u_list) else np.zeros(1, np.int64)
    u_pix = np.concatenate(u_list, axis=1) if u_list else np.zeros((cr.GLYPH_H, 0), np.uint8)
    os.makedirs(CROPS, exist_ok=True)
    A.write_npz(out, compressed=True, t=np.array(ts, np.float64), lab=np.array(lab, np.int8), rowh=np.array(rowh, np.int16),
                gstart=np.array(gstart, np.int32), gn=np.array(gn, np.int8), g_uid=np.array(g_uid, np.int32),
                g_w=np.array(g_w, np.int16), g_ncc=np.array(g_ncc, np.int8), g_rail=np.array(g_rail, np.int32),
                g_below=np.array(g_below, np.int16), u_w=u_w, u_off=u_off, u_pix=u_pix,
                info=np.array(json.dumps(dict(video_seconds=round(dur, 4), fps=fps, stopped=stopped, frames=len(ts), stride=stride,
                                              tail=tail))))
    A.write_meta(out, **crop_params(vid, band, tail, stride), video_seconds=round(dur, 4), fps=fps, stopped=stopped, frames=len(ts),
                 glyphs=len(g_uid), unique=len(u_list), seconds=round(time.time() - t_start, 1))
    print("%s: %d frames, %d glyphs, %d unique, %s, %.0f s" % (rel(out), len(ts), len(g_uid), len(u_list), stopped, time.time() - t_start))
    return out


def load_crops(vid, band, stride=STRIDE):
    """A band's crops read at `stride`: a crop kept at a finer stride is thinned on load (frame 0,
    then every `stride`th), so a band cropped whole and one cropped at the stride give the same
    frames. None when there is no usable crop at this stride."""
    p = crop_path_any(vid, band, stride)
    z = A.load_npz(p, required=("t", "lab", "rowh", "gstart", "gn", "g_uid", "g_w", "u_w", "u_off", "u_pix"))
    if z is None:
        return None
    z["info"] = json.loads(str(z["info"])) if "info" in z else {}
    have = int(z["info"].get("stride") or 1)
    if stride % have:
        return None
    k = stride // have
    if k > 1:
        for name in ("t", "lab", "rowh", "gstart", "gn"):
            z[name] = z[name][::k]
    z["info"]["read_stride"] = stride
    z["path"] = p
    return z


def unique_glyph(z, u):
    a, b = int(z["u_off"][u]), int(z["u_off"][u + 1])
    return z["u_pix"][:, a:b]


# ---------------------------------------------------------------- jobs for the supervisor

def write_jobs(what, out, atlas=None):
    fz = load_freeze()
    jobs = []
    if what == "crops":
        # the bench bands whole, tune first (the harvest reads only tune), then validate and sealed;
        # the tick ships' bands whole (the replay reads their whole trace); every other full combo's
        # last TAIL_S seconds (its final is all the bench reads of it)
        whole, tails = {}, set()
        order = {"tune": 0, "validate": 1, "sealed": 2}
        for r in fz["charts"]:
            k = (r["vid"], r["band"])
            if r["bench"]:
                whole[k] = min(whole.get(k, 9), order[r["split"]])
            elif r["chart"] in TICK_SHIPS:
                whole[k] = min(whole.get(k, 9), 3)
        for r in fz["charts"]:
            if r["finals"] and (r["vid"], r["band"]) not in whole:
                tails.add((r["vid"], r["band"]))
        order_k = lambda k: (whole[k], hashlib.sha256(("%s.%s" % k).encode()).hexdigest())  # noqa: E731
        want = [(k, None, 1 if whole[k] == 3 else STRIDE) for k in sorted(whole, key=order_k)]
        want += [(k, TAIL_S, STRIDE) for k in sorted(tails, key=lambda k: hashlib.sha256(("%s.%s" % k).encode()).hexdigest())]
        for (vid, band), tail, stride in want:
            if cr.video_path(vid) is None:
                continue
            # a crop at a finer stride serves this one (load_crops thins it)
            if any(os.path.exists(crop_path(vid, band, tail, st)) for st in {1, stride}) or                     (tail and any(os.path.exists(crop_path(vid, band, None, st)) for st in {1, stride})):
                continue
            jobs.append(dict(id="crop-%s.%s%s" % (vid, band, ".tail" if tail else ""),
                             cmd=["{py}", "{tools}/counter_bench.py", "crop", vid, band] + (["--tail", str(tail)] if tail else []) +
                             (["--stride", str(stride)] if stride > 1 else []),
                             slot=True, timeout=3600))
    elif what in ("backfill", "official"):
        atlas = atlas or cr.ATLAS
        if what == "backfill":
            want = sorted({(r["vid"], r["band"]) for r in fz["charts"]})
            reason = {}
        else:
            want, reason = official_bands()
        cell = set(os.listdir(os.path.join(ROOT, "tools", "atlas-cell")))
        for vid, band in want:
            if vid in cell or G.footage_corrupt_reason(vid, band) or cr.video_path(vid) is None:
                continue
            a = reason.get((vid, band), {}).get("atlas") if what == "official" else atlas
            if a is None:
                continue
            adir = os.path.join(ROOT, a) if not os.path.isabs(a) else a
            if A.jsonl_ok(cr.scan_path(vid, band, adir)):
                continue
            cmd = ["{py}", "{tools}/combo_reader.py", "--scan", vid, "side=" + band]
            if os.path.abspath(adir) != os.path.abspath(cr.ATLAS):
                cmd.append("atlas=" + rel(adir))
            jobs.append(dict(id="scan-%s.%s" % (vid, band), cmd=cmd, slot=True, timeout=5400,
                             meta=dict(atlas=rel(adir), atlas_sha=cr.atlas_digest(adir))))
    else:
        sys.exit("jobs: crops, backfill or official")
    A.write_text(out, "".join(json.dumps(j) + "\n" for j in jobs), encoding="utf-8")
    print("%d jobs -> %s" % (len(jobs), out))


# the two tick ships whose re-derivation under a new atlas is checked (the owner's call if one stops)
TICK_SHIPS = ("Love is a Danger Zone S11", "YOU AND I D20")


# ---------------------------------------------------------------- official uploads: which font

P2_ATLAS = os.path.join(ROOT, "tools", "atlas-combo-p2")
PROBES = os.path.join(BENCH, "font-probes")


def probe_font(vid, band, n=24):
    """Which atlas reads this band: n frames spread over the middle 80% of the video, each read with
    both atlases; the one with more confident (>= 0.7) reads wins, recorded with its counts. A band
    neither reads is recorded as such (no atlas), never guessed."""
    out = os.path.join(PROBES, "%s.%s.json" % (vid, band))
    old = A.load_json(out, quiet=True)
    if old is not None:
        return old
    import supervise
    res = {}
    with supervise.decode_slot(job="counter_bench probe %s.%s" % (vid, band)):
        cap = cv2.VideoCapture(cr.video_path(vid))
        fps = cap.get(cv2.CAP_PROP_FPS)
        dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps if fps else 0
        frames = []
        for k in range(n):
            cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * dur * (0.1 + 0.8 * k / max(1, n - 1)))
            ok, f = cap.read()
            if ok:
                frames.append(f)
        cap.release()
    for name, adir in (("atlas-combo", cr.ATLAS), ("atlas-combo-p2", P2_ATLAS)):
        at, lb = cr.load_atlas(adir)
        reads = [cr.read_frame(f, band, at, lb) for f in frames]
        res[name] = dict(label=sum(1 for v, c in reads if c != -1.0), read=sum(1 for v, c in reads if v is not None),
                         confident=sum(1 for v, c in reads if v is not None and c >= 0.7))
    best = max(res, key=lambda k: (res[k]["confident"], res[k]["read"]))
    pick = ("tools/" + best) if res[best]["confident"] >= 3 else None
    rec = dict(vid=vid, band=band, frames=len(frames), counts=res, atlas=pick,
               atlas_sha={k: cr.atlas_digest(d) for k, d in (("atlas-combo", cr.ATLAS), ("atlas-combo-p2", P2_ATLAS))})
    os.makedirs(PROBES, exist_ok=True)
    A.write_json(out, rec, encoding="utf-8", indent=1)
    return rec


def official_bands():
    """The official uploads' bands (the video map's side field: '' -> C, Left -> L, Right -> R) and
    each one's recorded font probe (None until probed)."""
    vm = json.load(open(os.path.join(ROOT, "work", "corpus-video-map.json"), encoding="utf-8"))
    want = set()
    for v in vm:
        if "Official" not in (v.get("channel") or ""):
            continue
        for c in v.get("charts") or []:
            want.add((v["vid"], {"Left": "L", "Right": "R"}.get(c.get("side") or "", "C")))
    reason = {}
    for vid, band in want:
        p = A.load_json(os.path.join(PROBES, "%s.%s.json" % (vid, band)), quiet=True)
        if p is not None:
            reason[(vid, band)] = p
    return sorted(want), reason


OPS = {}


# ---------------------------------------------------------------- the template pool

POOL_INDEX = os.path.join(POOL, "pool.json")


def tpl_sha(img):
    return hashlib.sha256(np.ascontiguousarray(img).tobytes() + str(img.shape).encode()).hexdigest()[:16]


def load_pool():
    return A.load_json(POOL_INDEX, quiet=True) or {}


def register(img, digit, name, source):
    """Put a template in the pool (by content), returning its sha. The pool only grows."""
    pool = load_pool()
    s = tpl_sha(img)
    if s not in pool:
        os.makedirs(POOL, exist_ok=True)
        ok, buf = cv2.imencode(".png", img)
        A.write_bytes(os.path.join(POOL, s + ".png"), buf.tobytes())
        pool[s] = dict(digit=str(digit), name=name, source=source, shape=list(img.shape))
        A.write_json(POOL_INDEX, pool, encoding="utf-8", indent=1, sort_keys=True)
    return s


def pool_img(s):
    return cv2.imread(os.path.join(POOL, s + ".png"), cv2.IMREAD_GRAYSCALE)


def atlas_templates(atlas_dir):
    """[(sha, digit, name)] of an atlas directory's digit glyphs, in the order combo_reader.classify
    tries them (load_atlas: one list per digit, digits in glob order), each registered in the pool."""
    out = []
    by_digit = {}
    for p in glob.glob(os.path.join(atlas_dir, "d*.png")):
        by_digit.setdefault(os.path.basename(p)[1], []).append(p)
    for d, ps in by_digit.items():
        for p in ps:
            img = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
            name = os.path.splitext(os.path.basename(p))[0]
            out.append((register(img, d, name, rel(p)), d, name))
    return out


# ---------------------------------------------------------------- scores: every unique glyph against every pooled template

def score_path_of(crop_file):
    return os.path.join(SCORES, os.path.basename(crop_file)[:-4] + ".scores.npz")


def score_path(vid, band, stride=STRIDE):
    return score_path_of(crop_path_any(vid, band, stride))


def score_band(crop_file, shas):
    """Columns for every sha in `shas` the crop file's score file lacks; returns the missing count."""
    z = A.load_npz(crop_file, required=("u_w", "u_off", "u_pix"))
    if z is None:
        return None
    sp = score_path_of(crop_file)
    have = A.load_npz(sp, quiet=True) or {}
    want = [s for s in shas if ("t" + s) not in have]
    if not want:
        return 0
    nu = len(z["u_w"])
    glyphs = [unique_glyph(z, u) for u in range(nu)]
    new = dict(have)
    for s in want:
        tp = pool_img(s)
        col = np.empty(nu, np.float32)
        for u, g in enumerate(glyphs):
            a, b = (g, tp) if g.shape[1] >= tp.shape[1] else (tp, g)
            col[u] = cv2.matchTemplate(a, b, cv2.TM_CCOEFF_NORMED).max()
        new["t" + s] = col
    os.makedirs(SCORES, exist_ok=True)
    A.write_npz(sp, compressed=False, **new)
    return len(want)


def _score_job(args):
    crop_file, shas = args
    cv2.setNumThreads(1)
    try:
        return crop_file, score_band(crop_file, shas), None
    except Exception as ex:  # noqa: BLE001  reported per file, never swallowed
        return crop_file, None, "%s: %s" % (type(ex).__name__, ex)


def op_score():
    fz = load_freeze()
    shas = sorted(load_pool())
    if not shas:
        atlas_templates(cr.ATLAS)
        shas = sorted(load_pool())
    bands = {(r["vid"], r["band"]) for r in fz["charts"] if r["finals"] or r["chart"] in TICK_SHIPS}
    files = sorted(p for p in glob.glob(os.path.join(CROPS, "*.npz")) if tuple(os.path.basename(p).split(".")[:2]) in bands)
    workers = min(4, int(arg("--workers", "3")))
    t0 = time.time()
    done = err = cols = 0
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(workers, initializer=_below_normal) as pool:
        for f, n, e in pool.imap_unordered(_score_job, [(f, shas) for f in files]):
            if e:
                err += 1
                print("  ERROR %s: %s" % (os.path.basename(f), e))
            else:
                done += 1
                cols += n or 0
    print("scored %d bands (%d new columns, %d errors) against %d templates in %.0f s" % (done, cols, err, len(shas), time.time() - t0))
    return 1 if err else 0


def _below_normal():
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- reads under a revision (read_frame, offline)

class Reads:
    """One band's reads under a template set, reproducing combo_reader.read_frame from the crops and
    the score columns: per frame (value or None, confidence rounded as the scan writes it), and per
    glyph (digit or None, score)."""

    def __init__(self, z, S, tpls):
        self.z = z
        nu = len(z["u_w"])
        if tpls:
            M = np.stack([S["t" + s] for s, _, _ in tpls], axis=1) if nu else np.zeros((0, len(tpls)), np.float32)
            bi = np.argmax(M, axis=1) if nu else np.zeros(0, int)
            best = M[np.arange(nu), bi] if nu else np.zeros(0, np.float32)
            digs = np.array([d for _, d, _ in tpls])
            self.u_best = best.astype(np.float64)
            self.u_digit = digs[bi] if nu else np.zeros(0, "<U1")
            self.u_tpl = bi
        else:
            self.u_best = np.full(nu, -1.0)
            self.u_digit = np.full(nu, "", "<U1")
            self.u_tpl = np.full(nu, -1)
        g_score = self.u_best[z["g_uid"]]
        g_dig = self.u_digit[z["g_uid"]]
        self.g_score, self.g_dig = g_score, g_dig
        nf = len(z["t"])
        vals, confs = [None] * nf, np.empty(nf)
        lab, gs, gn, rowh, gw = z["lab"], z["gstart"], z["gn"], z["rowh"], z["g_w"]
        for i in range(nf):
            if not lab[i]:
                confs[i] = -1.0
                continue
            n = int(gn[i])
            if n == 0:
                confs[i] = 1.0
                continue
            a = int(gs[i])
            worst = 1.0
            ds = []
            for k in range(a, a + n):
                sc = float(g_score[k])
                worst = min(worst, sc)
                ds.append((g_dig[k] if sc >= 0.5 else None, int(gw[k])))
            frag_w = 0.55 * cr.DIGIT_W * (int(rowh[i]) / 42.0)
            if ds and ds[0][0] is None and ds[0][1] < frag_w:
                ds = ds[1:]
            if ds and ds[-1][0] is None and ds[-1][1] < frag_w:
                ds = ds[:-1]
            confs[i] = round(worst, 3)
            if ds and all(d is not None for d, _ in ds):
                vals[i] = int("".join(d for d, _ in ds))
        self.vals, self.confs = vals, confs

    def rows(self):
        return [[float(t), v, float(c)] for t, v, c in zip(self.z["t"], self.vals, self.confs)]


_band_cache = {}


def band_reads(vid, band, tpls, stride=STRIDE):
    key = (vid, band, stride)
    if key not in _band_cache:
        z = load_crops(vid, band, stride)
        S = A.load_npz(score_path_of(z["path"])) if z is not None else None
        if z is None or S is None:
            _band_cache[key] = None
        else:
            _band_cache[key] = (z, S)
    zs = _band_cache[key]
    if zs is None:
        return None
    z, S = zs
    missing = [s for s, _, _ in tpls if ("t" + s) not in S]
    if missing:
        raise RuntimeError("%s.%s: no score column for %s - run `counter_bench.py score`" % (vid, band, ", ".join(missing[:3])))
    return Reads(z, S, tpls)


def revision_tpls(spec):
    """A revision's templates: an atlas directory, or a revision file (JSON list of pool shas in
    classify order)."""
    if os.path.isdir(spec):
        return atlas_templates(spec)
    pool = load_pool()
    return [(s, pool[s]["digit"], pool[s]["name"]) for s in json.load(open(spec, encoding="utf-8"))["templates"]]


def tpl_set_digest(tpls):
    return hashlib.sha256("".join("%s:%s\n" % (s, d) for s, d, _ in tpls).encode()).hexdigest()[:16]


# ---------------------------------------------------------------- verify: the crops reproduce the scans

def op_verify():
    """Rev 0 from the crops against every manifest scan (provenance ok) whose band has whole-video
    crops, at the crop's own stride: every row [time, value, confidence] must be the scan's own (the
    scan thinned the same way: frame 0, then every stride-th)."""
    fz = load_freeze()
    tpls = atlas_templates(cr.ATLAS)
    lim = int(arg("--limit", "100000"))
    n = same = diff_rows = 0
    worst, checked = [], []
    for s in fz["scans"]:
        if s["provenance"] != "ok" or n >= lim:
            continue
        for stride in (1, STRIDE):
            cp = crop_path(s["vid"], s["band"], None, stride)
            if os.path.exists(cp) and os.path.exists(score_path_of(cp)):
                break
        else:
            continue
        rd = band_reads(s["vid"], s["band"], tpls, stride)
        scan = (A.read_jsonl(os.path.join(ROOT, s["path"])) or [])[::stride]
        mine = rd.rows()
        n += 1
        d = sum(1 for a, b in zip(scan, mine) if [round(a[0], 4), a[1], round(a[2], 3)] != [round(b[0], 4), b[1], round(b[2], 3)])
        d += abs(len(scan) - len(mine))
        if d == 0:
            same += 1
        else:
            diff_rows += d
            worst.append((d, s["vid"], s["band"], len(scan), len(mine)))
        checked.append(dict(vid=s["vid"], band=s["band"], stride=stride, crops=os.path.basename(cp), rows=len(scan), differ=d))
        _band_cache.clear()
    print("verified %d scans against their crops: %d identical row for row, %d rows differ" % (n, same, diff_rows))
    for w in sorted(worst, reverse=True)[:10]:
        print("  %d rows differ: %s.%s (scan %d rows, crops %d)" % w)
    A.write_json(VERIFY_REC, dict(time=time.strftime("%Y-%m-%dT%H:%M:%S"), **crop_code(), n=n, same=same, diff_rows=diff_rows,
                                  scans=checked), encoding="utf-8", indent=1, sort_keys=True)
    print("wrote %s (crop code %s)" % (rel(VERIFY_REC), crop_code()["code"]))
    return 0 if same == n else 1


def crop_code():
    """The crop code a verify checked: the segmentation and crop functions' stamp (the same one
    crop_params keys the cache by), the strided scan's, and the label templates'."""
    p = crop_params("-", "-", None, STRIDE)
    return dict(code=p["code"], stride_code=p["stride_code"], labels=p["labels"])


def require_verified():
    """Nothing is graded on crops no verify has checked: at least VERIFY_MIN manifest scans must have
    come back row for row identical under the crop code in use."""
    v = A.load_json(VERIFY_REC, quiet=True)
    cc = crop_code()
    if not v or any(v.get(k) != cc[k] for k in cc) or v.get("n", 0) < VERIFY_MIN or v.get("same") != v.get("n"):
        print("REFUSED: the crops are not verified under the crop code in use (%s): run `counter_bench.py score` and "
              "`verify` over at least %d manifest scans first (last verify: %s)" % (
                  cc["code"], VERIFY_MIN, "none" if not v else "%s of %d identical under code %s" % (v.get("same"), v.get("n", 0), v.get("code"))),
              file=sys.stderr)
        sys.exit(2)


OPS["score"] = op_score
OPS["verify"] = op_verify


# ---------------------------------------------------------------- revisions

REVS = os.path.join(BENCH, "revisions")


def rev_path(name):
    return os.path.join(REVS, name + ".json")


def save_rev(name, tpls, parent=None, note=""):
    """Register a revision (its templates by pool sha, in classify order) before it is graded; a
    registered name is never rewritten with other templates."""
    rec = dict(name=name, parent=parent, note=note, templates=[s for s, _, _ in tpls], digits=[d for _, d, _ in tpls],
               names=[n for _, _, n in tpls], digest=tpl_set_digest(tpls),
               per_digit=dict(Counter(d for _, d, _ in tpls)), registered=time.strftime("%Y-%m-%dT%H:%M:%S"))
    p = rev_path(name)
    old = A.load_json(p, quiet=True)
    if old is not None:
        if old["digest"] != rec["digest"]:
            sys.exit("revision %s is registered with other templates (%s); pick a new name" % (name, old["digest"]))
        return old
    os.makedirs(REVS, exist_ok=True)
    A.write_json(p, rec, encoding="utf-8", indent=1)
    return rec


def load_rev(name):
    r = A.load_json(rev_path(name))
    if r is None:
        sys.exit("no revision %s" % name)
    pool = load_pool()
    return r, [(s, pool[s]["digit"], pool[s]["name"]) for s in r["templates"]]


def op_register():
    """register --name N (--atlas DIR | --from REV [--drop name,...] [--add sha,...])"""
    name = arg("--name")
    if arg("--atlas"):
        tpls = atlas_templates(arg("--atlas"))
        parent = None
    else:
        parent = arg("--from")
        _, tpls = load_rev(parent)
        drop = set((arg("--drop") or "").split(",")) - {""}
        tpls = [t for t in tpls if t[2] not in drop and t[0] not in drop]
        pool = load_pool()
        for s in (arg("--add") or "").split(","):
            if s:
                tpls.append((s, pool[s]["digit"], pool[s]["name"]))
        # classify order: digits in the order load_atlas meets them (glob order of the names), each
        # digit's templates in name order
        tpls.sort(key=lambda t: (t[1], t[2].lower()))
    per = Counter(d for _, d, _ in tpls)
    over = {d: n for d, n in per.items() if n > MAX_PER_DIGIT}
    if over:
        sys.exit("REFUSED: more than %d templates for digit(s) %s" % (MAX_PER_DIGIT, over))
    rec = save_rev(name, tpls, parent, arg("--note", ""))
    print("revision %s: %d templates %s, digest %s" % (name, len(tpls), dict(sorted(per.items())), rec["digest"]))
    return 0


def write_atlas(name, out_dir):
    """Materialize a revision as an atlas directory (digit glyphs named d<digit>_<name part>, the
    labels copied from the Phoenix 1 atlas)."""
    _, tpls = load_rev(name)
    os.makedirs(out_dir, exist_ok=True)
    for p in glob.glob(os.path.join(out_dir, "d*.png")):
        os.remove(p)
    for s, d, n in tpls:
        stem = n if n.startswith("d%s_" % d) else "d%s_%s" % (d, n)
        cv2.imwrite(os.path.join(out_dir, stem + ".png"), pool_img(s))
    for p in glob.glob(os.path.join(cr.ATLAS, "label_*.png")):
        dst = os.path.join(out_dir, os.path.basename(p))
        if not os.path.exists(dst):
            with open(p, "rb") as f, open(dst, "wb") as g:
                g.write(f.read())
    back = atlas_templates(out_dir)
    if not same_reads(back, tpls):
        sys.exit("the written atlas does not read back as revision %s" % name)
    return out_dir


def same_reads(a, b):
    """Two template lists classify every glyph alike: the same (sha, digit) set, and the digits met
    in the same order. classify keeps the first strictly best score, so only a tie between templates
    of DIFFERENT digits could be settled by order, and that is settled by the digit order; a tie
    inside one digit's list names that digit at that score whichever wins. A harvested glyph's file
    stem (d9_c9_h9a_1) sorts after d9_1 where its pool name (c9_h9a_1) sorts before, so a
    materialized atlas can hold a revision's templates in another order inside one digit - which no
    read can see - and tpl_set_digest, which hashes the order, is not the test."""
    def firsts(t):
        seen = []
        for _, d, _ in t:
            if d not in seen:
                seen.append(d)
        return seen
    return sorted((s, d) for s, d, _ in a) == sorted((s, d) for s, d, _ in b) and firsts(a) == firsts(b)


# ---------------------------------------------------------------- labels: F(cut) under a frozen clock

def labels_index_path():
    return os.path.join(BENCH, "labels-index.json")


def label_file(chart):
    return os.path.join(LABELS, hashlib.sha256(chart.encode("utf-8")).hexdigest()[:16] + ".npz")


def op_labels():
    """Freeze the labels of every bench chart whose band has crops and scores: its clock, its lag
    (revision 0's reads, tick_repair.measure_lag) and, per frame, F(cut) at quiet instants plus the
    rest frames after the last event. A chart already labelled is left as it is."""
    fz = load_freeze()
    import trace_audit as TA
    import tick_repair as T
    import extract_repair as E
    decode = "--decode" in sys.argv
    _, rev0 = load_rev("rev0")
    idx = A.load_json(labels_index_path(), quiet=True) or {}
    charts = TA.charts()
    made = skipped = 0
    for r in fz["charts"]:
        if not r["bench"] or r["chart"] in idx:
            continue
        vid, band, name = r["vid"], r["band"], r["chart"]
        # whole-video crops only (every frame, or every STRIDE-th: the bench is cropped at STRIDE),
        # never a tail's: a label indexes the frames band_reads hands grade, and those are STRIDE's
        whole = next((p for p in (crop_path(vid, band), crop_path(vid, band, None, STRIDE)) if os.path.exists(p)), None)
        if whole is None or crop_path_any(vid, band) != whole or not os.path.exists(score_path_of(whole)):
            continue
        c = charts.get(name)
        why = None
        path = os.path.join(ROOT, "simfiles", *r["ssc_rel"].split("/"))
        tag = r["tag"]
        ev = TA.load_events(path, tag)
        if ev.get("error"):
            why = "file: " + ev["error"]
        al = None
        if not why:
            for cand in TA.alignment_index().get(name, []):
                if cand["fitted_on"] < TA.PARAMS["min_fit"] or (cand.get("vid"), cand.get("side")) != (vid, r["side"]):
                    continue
                ref = TA.blob_path(cand["commit"], r["ssc_rel"])
                ref_ev = TA.load_events(ref, tag) if ref else None
                if not ref_ev or ref_ev.get("error"):
                    continue
                ok, worst = TA.same_clock(ev, ref_ev, TA.PARAMS["timing_tol"])
                if ok:
                    al = dict(cand, timing_diff=round(worst, 5))
                    break
            if not al:
                blk = E.load_block(path, tag)
                m = TA.measure_clock(c, blk, decode=decode) if blk and not blk.get("error") else dict(error="the block did not load")
                if m.get("error"):
                    why = "no clock: " + m["error"]
                elif (m.get("fitted_on") or 0) < TA.PARAMS["min_fit"]:
                    why = "no clock: fitted on %d notes" % (m.get("fitted_on") or 0)
                else:
                    al = m
        if why:
            print("  %-40s no labels: %s" % (name, why[:120]))
            skipped += 1
            continue
        b = 1 + al["clock"] / 100.0
        a = -al["offset"] * b
        rd = band_reads(vid, band, rev0)
        mc = r["maxcombo"]
        raw = sorted((t, v) for t, v, cf in zip(rd.z["t"], rd.vals, rd.confs) if v is not None and cf >= 0.6 and 4 <= v <= mc)
        clock = T.Clock(a, b)
        regions = [dict(t0=x[0], t1=x[1]) for x in ev["regions"]]
        lag, n_lag = T.measure_lag([(t, v, 0) for t, v in T.chain(raw)], ev["tap_times"], regions, clock)
        clock.lag = lag
        E_ = ev["times"]
        last = E_[-1]
        holds = [(x[0] - HOLD_MARGIN, x[1] + HOLD_MARGIN) for x in ev["regions"]]
        li, lf, rest = [], [], []
        for i, t in enumerate(rd.z["t"]):
            cut = clock.cut(float(t))
            if cut >= last + REST_GAP:
                rest.append(i)
                continue
            if cut >= last:
                continue
            F = bisect.bisect_right(E_, cut)
            if F < 4:
                continue
            k = bisect.bisect_left(E_, cut - QUIET)
            if k < len(E_) and E_[k] <= cut + QUIET:
                continue
            if any(x0 <= cut <= x1 for x0, x1 in holds):
                continue
            li.append(i); lf.append(F)
        os.makedirs(LABELS, exist_ok=True)
        lp = label_file(name)
        A.write_npz(lp, compressed=True, idx=np.array(li, np.int32), F=np.array(lf, np.int32), rest=np.array(rest, np.int32))
        idx[name] = dict(vid=vid, band=band, split=r["split"], file=rel(lp), sha256=sha_file(lp), total=len(E_), judged=r["judged"],
                         a=a, b=b, lag=lag, lag_taps=n_lag, clock_source=al.get("source"), offset=al["offset"], clock_pct=al["clock"],
                         fitted_on=al.get("fitted_on"), labelled=len(li), rest=len(rest), crops=os.path.basename(whole))
        A.write_json(labels_index_path(), idx, encoding="utf-8", indent=1, sort_keys=True)
        made += 1
        print("  %-40s %-6s lag %.3f (%d taps)  labelled %5d  rest %4d  clock %s" % (name, r["split"], lag, n_lag, len(li), len(rest), (al.get("source") or "")[:40]))
    print("labels: %d charts newly labelled, %d without labels, %d in the index" % (made, skipped, len(idx)))
    assert_certification(fz)
    return 0


def load_labels():
    idx = A.load_json(labels_index_path()) or {}
    out = {}
    for name, m in idx.items():
        z = A.load_npz(os.path.join(ROOT, m["file"]), required=("idx", "F", "rest"))
        if z is None or sha_file(os.path.join(ROOT, m["file"])) != m["sha256"]:
            sys.exit("labels for %s do not match their index" % name)
        out[name] = (m, z)
    return out


# ---------------------------------------------------------------- the held-out ledger

def ledger_rows():
    return A.read_jsonl(LEDGER, quiet=True) or []


def ledger_append(entry):
    rows = ledger_rows()
    prev = rows[-1]["hash"] if rows else "0" * 64
    for i, r in enumerate(rows):       # the chain must hold before anything is appended to it
        p = rows[i - 1]["hash"] if i else "0" * 64
        body = {k: v for k, v in r.items() if k != "hash"}
        if r.get("prev") != p or r["hash"] != hashlib.sha256((p + json.dumps(body, sort_keys=True)).encode()).hexdigest():
            sys.exit("REFUSED: the held-out ledger's chain breaks at row %d" % i)
    entry = dict(entry, i=len(rows), prev=prev, time=time.strftime("%Y-%m-%dT%H:%M:%S"))
    entry["hash"] = hashlib.sha256((prev + json.dumps(entry, sort_keys=True)).encode()).hexdigest()
    os.makedirs(BENCH, exist_ok=True)
    A.write_text(LEDGER, "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows + [entry]), encoding="utf-8")
    return entry


# ---------------------------------------------------------------- grading a revision

def aligned(z, i, F):
    """Glyph k of frame i against digit k of F, decided without the digit templates: the frame's
    boxes after dropping edge boxes narrower than read_frame's fragment width, when as many remain
    as F has digits. Returns [(glyph index, true digit)] or None."""
    n = int(z["gn"][i])
    if not n:
        return None
    a = int(z["gstart"][i])
    ks = list(range(a, a + n))
    frag_w = 0.55 * cr.DIGIT_W * (int(z["rowh"][i]) / 42.0)
    if ks and z["g_w"][ks[0]] < frag_w:
        ks = ks[1:]
    if ks and z["g_w"][ks[-1]] < frag_w:
        ks = ks[:-1]
    s = str(F)
    return list(zip(ks, s)) if len(ks) == len(s) else None


def chain_len(pts):
    import tick_repair as T
    return len(T.chain(pts))


def final_of(rd, floor, window=3.0, need=5, run_min=5):
    """A band's final counter value: the value most confident reads agree on (at least `need`) in
    the last `window` seconds the counter shows digits, that end taken at the last run of at least
    `run_min` consecutive frames with digits (a stray label hit on the result screen is not the
    counter); None when no value has `need` reads there."""
    z = rd.z
    vis = np.nonzero((z["lab"] == 1) & (z["gn"] > 0))[0]
    if not len(vis):
        return None
    end, k = None, len(vis) - 1
    while k >= 0:
        j = k
        while j > 0 and vis[j - 1] == vis[j] - 1:
            j -= 1
        if k - j + 1 >= run_min:
            end = vis[k]
            break
        k = j - 1
    if end is None:
        return None
    t_end = float(z["t"][end])
    cnt = Counter(rd.vals[i] for i in vis if t_end - window <= float(z["t"][i]) <= t_end and rd.vals[i] is not None and rd.confs[i] >= floor)
    if not cnt:
        return None
    n = max(cnt.values())
    v = max(x for x, c in cnt.items() if c == n)
    return v if n >= need else None


def grade(tpls, split, floors=FLOORS):
    require_verified()
    fz = load_freeze()
    labels = load_labels()
    rows = [r for r in fz["charts"] if r["finals"] and r["split"] == split]
    per_floor = {f: Counter() for f in floors}
    conf_pairs = {f: Counter() for f in floors}
    glyph = {f: dict(true=Counter(), pred=Counter(), hit=Counter()) for f in floors}
    finals = {f: Counter() for f in floors}
    tpl_wins = {f: Counter() for f in floors}
    tpl_right = {f: Counter() for f in floors}
    charts = 0
    read_bands = []
    for r in rows:
        rd = band_reads(r["vid"], r["band"], tpls)
        _band_cache.pop((r["vid"], r["band"], STRIDE), None)      # one band at a time: 300 bands of crops do not fit twice
        if rd is None:
            # the denominator is the freeze's: a play without crops is a play with no final
            for f in floors:
                finals[f]["plays"] += 1
                finals[f]["pg_has9"] += "9" in str(r["pg"])
                finals[f]["none"] += 1
                finals[f]["no_crops"] += 1
            continue
        read_bands.append((r["vid"], r["band"]))
        z = rd.z
        # finals: every full combo in the split
        for f in floors:
            fin = final_of(rd, f)
            finals[f]["plays"] += 1
            finals[f]["pg_has9"] += "9" in str(r["pg"])
            if fin is None:
                finals[f]["none"] += 1
            elif fin == r["pg"]:
                finals[f]["right"] += 1
                finals[f]["right_pg9"] += "9" in str(r["pg"])
            else:
                finals[f]["wrong"] += 1
            # a bench chart's whole trace (a clean play: the counter never falls): confident reads off
            # the longest non-decreasing chain
            if r["bench"]:
                pts = [(float(t), v) for t, v, c in zip(z["t"], rd.vals, rd.confs) if v is not None and c >= f and v >= 4]
                per_floor[f]["trace_conf"] += len(pts)
                per_floor[f]["off_chain"] += len(pts) - chain_len(pts)
        if not r["bench"] or r["chart"] not in labels:
            continue
        m, lz = labels[r["chart"]]
        charts += 1
        for i, F in zip(lz["idx"].tolist(), lz["F"].tolist()):
            v, c = rd.vals[i], rd.confs[i]
            al = aligned(z, i, F)
            for f in floors:
                pf = per_floor[f]
                pf["labelled"] += 1
                if al is not None:
                    g = glyph[f]
                    for k, d in al:
                        sc = float(rd.g_score[k])
                        g["true"][d] += 1
                        if sc >= f and sc >= 0.5:
                            pd = str(rd.g_dig[k])
                            g["pred"][pd] += 1
                            g["hit"][pd] += pd == d
                            ti = int(rd.u_tpl[z["g_uid"][k]])
                            tpl_wins[f][ti] += 1
                            tpl_right[f][ti] += pd == d
                if v is None or c < f:
                    continue
                pf["confident"] += 1
                if v == F:
                    pf["right"] += 1
                    continue
                pf["wrong"] += 1
                if abs(v - F) == 1:
                    pf["adjacent_value"] += 1
                sv, sf = str(v), str(F)
                if len(sv) == len(sf):
                    diffs = [(a2, b2) for a2, b2 in zip(sf, sv) if a2 != b2]
                    for a2, b2 in diffs:
                        conf_pairs[f]["%s>%s" % (a2, b2)] += 1
                        if abs(int(a2) - int(b2)) == 1:
                            pf["adjacent_digit"] += 1
                    if diffs and all(a2 == "9" and b2 == "5" for a2, b2 in diffs):
                        pf["nine_as_five"] += 1
                    if diffs and all(a2 == "9" and b2 == "8" for a2, b2 in diffs):
                        pf["nine_as_eight"] += 1
                else:
                    pf["length"] += 1
    if split == "tune":
        note_tune_look("grade", None, read_bands, "digest %s" % tpl_set_digest(tpls))
    out = dict(split=split, charts=charts, templates=len(tpls), digest=tpl_set_digest(tpls), population_sha=fz["population_sha"],
               split_sha=fz["split_sha"], crop_code=crop_code()["code"], floors={})
    for f in floors:
        pf = per_floor[f]
        g = glyph[f]
        out["floors"]["%.2f" % f] = dict(
            labelled=pf["labelled"], confident=pf["confident"], right=pf["right"], wrong=pf["wrong"],
            read_rate=pf["confident"] / max(1, pf["labelled"]), wrong_rate=pf["wrong"] / max(1, pf["confident"]),
            disagree_per_label=pf["wrong"] / max(1, pf["labelled"]),
            adjacent_value=pf["adjacent_value"], adjacent_digit=pf["adjacent_digit"], nine_as_five=pf["nine_as_five"],
            nine_as_eight=pf["nine_as_eight"], length=pf["length"],
            trace_confident=pf["trace_conf"], off_chain=pf["off_chain"], off_chain_rate=pf["off_chain"] / max(1, pf["trace_conf"]),
            confusions=dict(conf_pairs[f].most_common(12)),
            recall={d: g["hit"][d] / g["true"][d] for d in sorted(g["true"])},
            precision={d: g["hit"][d] / g["pred"][d] for d in sorted(g["pred"])},
            glyph_true=dict(sorted(g["true"].items())), glyph_pred=dict(sorted(g["pred"].items())),
            finals=dict(finals[f]),
            templates={tpls[i][2]: dict(wins=tpl_wins[f][i], right=tpl_right[f][i]) for i in range(len(tpls))})
    return out


def grade_preflight(tpls, split, allow_pending=False):
    """Every refusal a grade can meet, met before a held-out look is logged: a refused grade spends no
    capped look, and leaves the ledger as it was (a non-empty ledger forbids any re-freeze). The crops
    are verified under the code in use, the freeze and the labels load, and every band of the split's
    finals that has crops has a score column for every template. A finals play whose crops are still
    to come (its video is cached and not corrupt, so the crop run will reach it) refuses a held-out
    look unless `allow_pending`: it would count as a play with no final, and the look would be spent
    on a split the crop run had not finished. Returns (plays, with crops, never croppable)."""
    require_verified()
    fz = load_freeze()
    load_labels()
    plays = have = never = 0
    pending, unscored = [], []
    for r in fz["charts"]:
        if not (r["finals"] and r["split"] == split):
            continue
        plays += 1
        cp = crop_path_any(r["vid"], r["band"])        # every candidate it returns reads at STRIDE
        if not os.path.exists(cp):
            if cr.video_path(r["vid"]) is None or G.footage_corrupt_reason(r["vid"], r["band"]):
                never += 1
            else:
                pending.append("%s.%s" % (r["vid"], r["band"]))
            continue
        have += 1
        sp = score_path_of(cp)
        try:
            with np.load(sp) as S:
                cols = set(S.files)
        except (OSError, ValueError):
            cols = set()
        lack = [s for s, _, _ in tpls if ("t" + s) not in cols]
        if lack:
            unscored.append("%s.%s (%d)" % (r["vid"], r["band"], len(lack)))
    if unscored:
        print("REFUSED: %d band(s) of %s have crops without a score column for every template (%s): run `counter_bench.py score` first"
              % (len(unscored), split, ", ".join(unscored[:5])), file=sys.stderr)
        sys.exit(2)
    if pending and split != "tune" and not allow_pending:
        print("REFUSED: %d of %d %s finals plays still wait for their crops (%s): a held-out look now would count them as plays "
              "with no final; wait for the crop run, or pass --allow-pending-crops" % (len(pending), plays, split, ", ".join(pending[:5])),
              file=sys.stderr)
        sys.exit(2)
    if pending:
        print("  note: %d of %d %s finals plays have no crops yet (counted as plays with no final)" % (len(pending), plays, split))
    return plays, have, never


def op_grade():
    spec, split, name = arg("--atlas") or arg("--rev"), arg("--split", "tune"), arg("--rev")
    if arg("--rev"):
        rec, tpls = load_rev(name)
    else:
        tpls = atlas_templates(spec)
        rec = dict(name=None, digest=tpl_set_digest(tpls))
    if split not in ("tune", "validate", "sealed"):
        sys.exit("--split tune|validate|sealed")
    if split != "tune":
        if not name:
            sys.exit("a held-out split is graded only for a registered revision (--rev)")
        looks = sum(1 for r in ledger_rows() if r.get("split") == split and r.get("kind") == "look")
        if looks >= HELDOUT_CAP[split]:
            sys.exit("REFUSED: %d looks at %s already (cap %d)" % (looks, split, HELDOUT_CAP[split]))
    # every refusal before the look is logged: a refused grade must not spend one
    grade_preflight(tpls, split, allow_pending="--allow-pending-crops" in sys.argv)
    if split != "tune":
        ledger_append(dict(kind="look", split=split, rev=name, digest=rec["digest"], purpose=arg("--purpose", "")))
    t0 = time.time()
    res = grade(tpls, split)
    res["rev"] = name
    res["seconds"] = round(time.time() - t0, 1)
    if split != "tune":
        ledger_append(dict(kind="result", split=split, rev=name, digest=rec["digest"], result_sha=sha_obj(res["floors"])))
    out = arg("--json") or os.path.join(BENCH, "grades", "%s.%s.json" % (name or rec["digest"], split))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    A.write_json(out, res, encoding="utf-8", indent=1, sort_keys=True)
    print_grade(res)
    print("wrote", rel(out))
    assert_certification(load_freeze())
    return 0


def print_grade(res):
    print("%s on %s: %d charts labelled, %d templates" % (res.get("rev"), res["split"], res["charts"], res["templates"]))
    print("  floor  labelled  read%%   wrong%%  disagree/lab  9as5  9as8  adj-v adj-d  off-chain%%   finals right/none/wrong (P+G has 9: right)")
    for f, x in sorted(res["floors"].items()):
        fi = x["finals"]
        print("  %s  %8d  %5.1f  %6.3f  %10.4f  %5d %5d %5d %5d  %8.3f     %d/%d/%d of %d (%d of %d)" % (
            f, x["labelled"], 100 * x["read_rate"], 100 * x["wrong_rate"], x["disagree_per_label"], x["nine_as_five"], x["nine_as_eight"],
            x["adjacent_value"], x["adjacent_digit"], 100 * x["off_chain_rate"], fi.get("right", 0), fi.get("none", 0), fi.get("wrong", 0),
            fi.get("plays", 0), fi.get("right_pg9", 0), fi.get("pg_has9", 0)))


OPS["register"] = op_register
OPS["labels"] = op_labels
OPS["grade"] = op_grade


# ---------------------------------------------------------------- the gate between two revisions

GATE_TOL = 1e-12


def gate(base, head):
    """A revision's gate against its parent, on one split's grades (both graded on the same split):
    off-chain confident reads and per-frame disagreement with F(cut) fall at every floor; adjacent
    confusions (value +-1, a digit +-1, 9->8 among them) do not rise at any floor; per-digit glyph
    recall and precision do not regress at any floor. Returns (ok, [failures], [notes])."""
    fails, notes = [], []
    for f, hb in sorted(head["floors"].items()):
        bb = base["floors"][f]
        if not hb["off_chain_rate"] < bb["off_chain_rate"]:
            fails.append("%s off-chain %.4f%% -> %.4f%% (must fall)" % (f, 100 * bb["off_chain_rate"], 100 * hb["off_chain_rate"]))
        if not hb["disagree_per_label"] < bb["disagree_per_label"]:
            fails.append("%s disagreement with F(cut) %.5f -> %.5f per label (must fall)" % (f, bb["disagree_per_label"], hb["disagree_per_label"]))
        for k in ("adjacent_value", "adjacent_digit", "nine_as_eight"):
            if hb[k] > bb[k]:
                fails.append("%s %s %d -> %d (must not rise)" % (f, k, bb[k], hb[k]))
        for kind in ("recall", "precision"):
            for d, v in sorted(bb[kind].items()):
                hv = hb[kind].get(d)
                if hv is None or hv < v - GATE_TOL:
                    fails.append("%s %s of %s %.4f -> %s (must not regress)" % (f, kind, d, v, "none" if hv is None else "%.4f" % hv))
        notes.append("%s wrong %.3f%% -> %.3f%%, read %.1f%% -> %.1f%%, 9-as-5 %d -> %d, finals right %d -> %d of %d" % (
            f, 100 * bb["wrong_rate"], 100 * hb["wrong_rate"], 100 * bb["read_rate"], 100 * hb["read_rate"],
            bb["nine_as_five"], hb["nine_as_five"], bb["finals"].get("right", 0), hb["finals"].get("right", 0), hb["finals"].get("plays", 0)))
    return not fails, fails, notes


def op_gate():
    """gate --base GRADE.json --head GRADE.json [--throughput-drop X]"""
    b = json.load(open(arg("--base"), encoding="utf-8"))
    h = json.load(open(arg("--head"), encoding="utf-8"))
    if b["split"] != h["split"]:
        sys.exit("the two grades are on different splits")
    ok, fails, notes = gate(b, h)
    td = arg("--throughput-drop")
    if td is not None and float(td) > 0.15:
        ok = False
        fails.append("throughput drops %.1f%% (at most 15%%)" % (100 * float(td)))
    for n in notes:
        print("  " + n)
    for x in fails:
        print("  FAIL " + x)
    print("GATE %s: %s -> %s on %s" % ("PASS" if ok else "FAIL", b.get("rev"), h.get("rev"), h["split"]))
    return 0 if ok else 1


# ---------------------------------------------------------------- throughput: read_frame with a revision's atlas

def op_throughput():
    """throughput --revs rev0,revN [--vid V --band B] [--frames N]: read_frame's own speed on the same
    decoded frames with each revision's glyphs, interleaved three times, best of three."""
    revs = arg("--revs").split(",")
    vid, band = arg("--vid", "-1XV99_DVrc"), arg("--band", "C")
    n = int(arg("--frames", "600"))
    import supervise
    with supervise.decode_slot(job="counter_bench throughput"):
        cap = cv2.VideoCapture(cr.video_path(vid))
        cap.set(cv2.CAP_PROP_POS_MSEC, 30000)
        frames = []
        while len(frames) < n:
            ok, f = cap.read()
            if not ok:
                break
            frames.append(f)
        cap.release()
    _, labels = cr.load_atlas(cr.ATLAS)
    atlases = {}
    for name in revs:
        _, tpls = load_rev(name)
        at = {}
        for s, d, _ in tpls:
            at.setdefault(d, []).append(pool_img(s))
        atlases[name] = at
    best = {name: 1e9 for name in revs}
    for _ in range(3):
        for name in revs:
            t0 = time.perf_counter()
            for f in frames:
                cr.read_frame(f, band, atlases[name], labels)
            best[name] = min(best[name], time.perf_counter() - t0)
    base = best[revs[0]]
    out = {name: dict(seconds=round(best[name], 3), fps=round(len(frames) / best[name], 1), drop=round(1 - base / best[name], 4)) for name in revs}
    for name in revs:
        print("  %-10s %d frames in %.2f s = %.1f fps, throughput drop vs %s %.1f%%" % (
            name, len(frames), best[name], len(frames) / best[name], revs[0], 100 * out[name]["drop"]))
    A.write_json(os.path.join(BENCH, "throughput-%s.json" % "_".join(revs)), dict(vid=vid, band=band, frames=len(frames), results=out),
                 encoding="utf-8", indent=1)
    return 0


# ---------------------------------------------------------------- the template audit

def glyph_rows(tpls, split, floor=0.0):
    """Every aligned labelled glyph of a split: (chart, vid, band, frame, glyph k, true digit,
    score vector over tpls). Glyph-level, the unit a template wins or loses on. Tune only (a held-out
    split is read by `grade`, through the ledger), and logged as a tune look."""
    if split != "tune":
        sys.exit("REFUSED: glyph-level reads are tune-only; a held-out split is read only by `grade --rev`, through the ledger")
    require_verified()
    fz = load_freeze()
    labels = load_labels()
    out = []
    seen = []
    for r in fz["charts"]:
        if not r["bench"] or r["split"] != split or r["chart"] not in labels:
            continue
        m, lz = labels[r["chart"]]
        key = (r["vid"], r["band"])
        seen.append(key)
        z = load_crops(*key)
        S = A.load_npz(score_path(*key))
        M = np.stack([S["t" + s] for s, _, _ in tpls], axis=1)
        for i, F in zip(lz["idx"].tolist(), lz["F"].tolist()):
            al = aligned(z, i, F)
            if al is None:
                continue
            for k, d in al:
                u = int(z["g_uid"][k])
                out.append((r["chart"], key, i, k, d, M[u], (int(z["g_ncc"][k]), int(z["g_rail"][k]), int(z["g_below"][k]))))
    note_tune_look("glyph_rows", None, seen, "templates %s" % tpl_set_digest(tpls))
    return out


def op_audit():
    """audit --rev NAME [--split tune]: per template, on aligned labelled glyphs: its wins at 0.6 and
    0.7 and their precision (which true digits it takes), its single-component shape, and what its
    removal would do (the runner-up among the rest takes its wins: right, wrong, or abstain)."""
    name = arg("--rev")
    split = arg("--split", "tune")
    rec, tpls = load_rev(name)
    rows = glyph_rows(tpls, split)
    digs = [d for _, d, _ in tpls]
    res = {}
    for f in (0.6, 0.7):
        wins = Counter(); right = Counter(); takes = defaultdict(Counter)
        rem = defaultdict(Counter)
        for chart, key, i, k, d, sv, feat in rows:
            order = np.argsort(-sv, kind="stable")
            t1 = int(order[0])
            if sv[t1] < max(f, 0.5):
                continue
            wins[t1] += 1
            right[t1] += digs[t1] == d
            takes[t1][d] += 1
            t2 = int(order[1]) if len(order) > 1 else None
            if t2 is None or sv[t2] < max(f, 0.5):
                rem[t1]["abstain"] += 1
            else:
                was, now = digs[t1] == d, digs[t2] == d
                rem[t1]["right->right" if was and now else "right->wrong" if was else "wrong->right" if now else "wrong->wrong"] += 1
        res["%.2f" % f] = {tpls[t][2]: dict(digit=digs[t], wins=wins[t], precision=(right[t] / wins[t]) if wins[t] else None,
                                            takes=dict(takes[t].most_common(4)), if_removed=dict(rem[t])) for t in range(len(tpls))}
    shapes = {}
    for s, d, n in tpls:
        img = pool_img(s)
        nb, _, st, _ = cv2.connectedComponentsWithStats((img > 127).astype(np.uint8), 8)
        shapes[n] = dict(shape=list(img.shape), components=int(sum(1 for x in st[1:] if x[4] >= 3)))
    out = dict(rev=name, split=split, glyphs=len(rows), floors=res, shapes=shapes)
    p = os.path.join(BENCH, "audits", "%s.%s.json" % (name, split))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    A.write_json(p, out, encoding="utf-8", indent=1, sort_keys=True)
    print("%s on %s: %d aligned labelled glyphs" % (name, split, len(rows)))
    print("  %-10s %s %6s %7s %8s %6s  %-26s %s" % ("template", "d", "wins", "prec.7", "wins.6", "prec.6", "takes (true digit) @0.7", "if removed @0.7"))
    for s, d, n in tpls:
        a7, a6 = res["0.70"][n], res["0.60"][n]
        print("  %-10s %s %6d %7s %8d %6s  %-26s %s  cc=%d %s" % (
            n, d, a7["wins"], "%.4f" % a7["precision"] if a7["precision"] is not None else "-", a6["wins"],
            "%.4f" % a6["precision"] if a6["precision"] is not None else "-", a7["takes"], a7["if_removed"],
            shapes[n]["components"], shapes[n]["shape"]))
    print("wrote", rel(p))
    return 0


def _eleven_short(v, F):
    """The read is F with one 1 of a "11" dropped (the counter shows both 1s; the reader keeps one)."""
    sv, sF = str(v), str(F)
    return len(sv) == len(sF) - 1 and any(sF[k] == "1" and "11" in sF[max(0, k - 1):k + 2] and sF[:k] + sF[k + 1:] == sv
                                          for k in range(len(sF)))


def op_itemize():
    """itemize --base REV --head REV: the frames behind a gate's counts, tune only (a held-out split is
    read only by `grade`). Per floor, every labelled frame the head reads wrong that the base did not
    (or read wrong otherwise), in classes: `adjacent` (one off F(cut), with the distance in song
    seconds from its cut to the judged event that separates the read from the label), `eleven` (F
    holds "11" and the read drops one of those 1s), `length` (any other digit-count mismatch) and
    `digit` (same length, another digit); and per floor the aligned glyphs whose digit the head gets
    wrong where the base got it right, by (true digit, head digit, template). Report-only: it
    changes no count the gate reads."""
    base, head = arg("--base"), arg("--head")
    if arg("--split", "tune") != "tune":
        sys.exit("REFUSED: itemize reads frames, and a held-out split is read only by `grade --rev`, through the ledger")
    import trace_audit as TA
    import tick_repair as T
    _, tb = load_rev(base)
    _, th = load_rev(head)
    fz = load_freeze()
    labels = load_labels()
    seen = []
    new = {f: defaultdict(list) for f in FLOORS}
    fixed = {f: Counter() for f in FLOORS}
    glyph_lost = {f: Counter() for f in FLOORS}
    glyph_won = {f: Counter() for f in FLOORS}
    for r in fz["charts"]:
        if not r["bench"] or r["split"] != "tune" or r["chart"] not in labels:
            continue
        m, lz = labels[r["chart"]]
        seen.append((r["vid"], r["band"]))
        ev = TA.load_events(os.path.join(ROOT, "simfiles", *r["ssc_rel"].split("/")), r["tag"])
        E = ev["times"]
        clock = T.Clock(m["a"], m["b"])
        clock.lag = m["lag"]
        rb = band_reads(r["vid"], r["band"], tb)
        rh = band_reads(r["vid"], r["band"], th)
        _band_cache.pop((r["vid"], r["band"], STRIDE), None)
        z = rb.z
        for i, F in zip(lz["idx"].tolist(), lz["F"].tolist()):
            vb, cb, vh, ch = rb.vals[i], rb.confs[i], rh.vals[i], rh.confs[i]
            al = aligned(z, i, F)
            for f in FLOORS:
                wb = vb is not None and cb >= f and vb != F
                wh = vh is not None and ch >= f and vh != F
                if wb and not wh:
                    fixed[f]["fixed"] += 1
                if wh and not (wb and vb == vh):
                    was = "wrong" if wb else "right" if (vb == F and cb >= f) else "abstain"
                    fixed[f]["newly wrong" if was != "wrong" else "wrong both, another value"] += 1
                    if abs(vh - F) == 1:
                        cut = clock.cut(float(z["t"][i]))
                        dist = (E[F] - cut) if vh == F + 1 else (cut - E[F - 1])
                        kind = "adjacent"
                    else:
                        dist = None
                        kind = "eleven" if _eleven_short(vh, F) else "length" if len(str(vh)) != len(str(F)) else "digit"
                    new[f][kind].append(dict(chart=r["chart"], t=round(float(z["t"][i]), 3), F=F, head=vh, head_conf=round(float(ch), 3),
                                             base=vb, base_conf=round(float(cb), 3), was=was,
                                             sign=("+1" if vh > F else "-1") if kind == "adjacent" else None,
                                             event_s=None if dist is None else round(dist, 3)))
                if al is None:
                    continue
                for k, d in al:
                    sb, sh = float(rb.g_score[k]), float(rh.g_score[k])
                    okb = sb >= max(f, 0.5) and str(rb.g_dig[k]) == d
                    okh = sh >= max(f, 0.5) and str(rh.g_dig[k]) == d
                    name = th[int(rh.u_tpl[z["g_uid"][k]])][2]
                    if okb and not okh:
                        glyph_lost[f][(d, str(rh.g_dig[k]) if sh >= max(f, 0.5) else "-", name)] += 1
                    elif okh and not okb:
                        glyph_won[f][d] += 1
    note_tune_look("itemize", head, seen, "base %s" % base)
    out = dict(base=base, head=head, split="tune", floors={})
    print("itemize %s -> %s on tune: labelled frames the head reads wrong where the base read them right, abstained, or read "
          "another wrong value; by the head's error, (newly wrong / wrong both, another value)" % (base, head))
    for f in FLOORS:
        cls = {k: "%d/%d" % (sum(x["was"] != "wrong" for x in v), sum(x["was"] == "wrong" for x in v)) for k, v in sorted(new[f].items())}
        adj = new[f].get("adjacent", [])
        near = Counter("<=%.2f s" % next(x for x in (0.10, 0.15, 0.25, 0.40, 9.99) if a["event_s"] <= x) for a in adj)
        out["floors"]["%.2f" % f] = dict(head_wrong=cls, counts=dict(fixed[f]), adjacent_event_s=dict(sorted(near.items())),
                                         frames={k: v for k, v in sorted(new[f].items())},
                                         glyphs_lost=[dict(true=d, head=h, template=n, glyphs=c) for (d, h, n), c in glyph_lost[f].most_common()],
                                         glyphs_won=dict(sorted(glyph_won[f].items())))
        print("  %.2f  %-62s newly wrong %4d, fixed %5d   adjacent's event: %s   glyphs lost %s" % (
            f, cls, fixed[f]["newly wrong"], fixed[f]["fixed"], dict(sorted(near.items())),
            dict(Counter({"%s>%s (%s)" % k: c for k, c in glyph_lost[f].items()}).most_common(4))))
    p = os.path.join(BENCH, "audits", "itemize-%s-%s.tune.json" % (base, head))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    A.write_json(p, out, encoding="utf-8", indent=1, sort_keys=True)
    print("wrote", rel(p))
    return 0


OPS["gate"] = op_gate
OPS["throughput"] = op_throughput
OPS["audit"] = op_audit
OPS["itemize"] = op_itemize


# ---------------------------------------------------------------- harvest: candidate glyphs from the tune split's labels

CANDS = os.path.join(BENCH, "candidates")


def op_harvest():
    """harvest --rev NAME --batch B [--per-digit N] [--digits 0123456789] [--floor 0.6]
    Candidate templates for each digit, from TUNE glyphs only, labelled by F(cut) (never by the
    reader): a glyph is eligible when it is one connected component with no rail pixels around it
    and nothing fused below it. Up to 12 eligible glyphs per video per digit, the ones the revision
    reads wrong or not at all first, are scored against a sample of every tune glyph; a candidate's
    tune gain is the glyphs it would take from a wrong or absent read to its own right digit, less
    the right reads it would turn wrong. Candidates are picked greedily by gain (tune precision of
    what they take >= 0.99), each pick updating the reads the next is judged against, up to
    --per-digit per digit and the 8-per-digit cap with the revision's own. Each goes into the pool
    with its provenance (video, band, frame time, F(cut), digit position, chart, split) and into
    work/counter-bench/candidates/<batch>.json; admission is a later revision's, after the blind
    read and the held-out precision."""
    name, batch = arg("--rev"), arg("--batch")
    per = int(arg("--per-digit", "3"))
    digits = arg("--digits", "0123456789")
    floor = float(arg("--floor", "0.6"))
    rec, tpls = load_rev(name)
    rows = glyph_rows(tpls, "tune")
    rng = random.Random(SALT + batch)
    digs = np.array([d for _, d, _ in tpls])
    sv_all = np.stack([r[5] for r in rows]) if rows else np.zeros((0, len(tpls)))
    best = sv_all.max(axis=1)
    pred = digs[sv_all.argmax(axis=1)]
    true = np.array([r[4] for r in rows])
    ok_now = (best >= max(floor, 0.5)) & (pred == true)
    # the sample every candidate is judged on: all wrong/absent reads plus as many right ones
    idx_bad = np.nonzero(~ok_now)[0].tolist()
    idx_ok = np.nonzero(ok_now)[0].tolist()
    rng.shuffle(idx_ok)
    sample = sorted(idx_bad[:20000] + idx_ok[:max(20000, 2 * min(len(idx_bad), 20000))])
    print("tune: %d aligned labelled glyphs, %d read wrong or not at all by %s at %.2f; judging candidates on %d" % (
        len(rows), len(idx_bad), name, floor, len(sample)))
    crops_cache = {}

    def glyph_img(r):
        key = r[1]
        if key not in crops_cache:
            crops_cache[key] = load_crops(*key)
        z = crops_cache[key]
        return unique_glyph(z, int(z["g_uid"][r[3]]))
    s_imgs = [glyph_img(rows[i]) for i in sample]
    s_true = true[sample]
    s_best = best[sample].copy()
    s_pred = pred[sample].copy()
    per_digit_now = Counter(digs.tolist())
    picked = []
    for d in digits:
        room = MAX_PER_DIGIT - per_digit_now.get(d, 0)
        if room <= 0:
            continue
        elig = [i for i, r in enumerate(rows) if r[4] == d and r[6][0] == 1 and r[6][1] == 0 and r[6][2] == 0]
        by_vid = defaultdict(list)
        for i in elig:
            by_vid[rows[i][1]].append(i)
        pool_i = []
        for key, ii in sorted(by_vid.items()):
            rng.shuffle(ii)
            ii.sort(key=lambda i: bool(ok_now[i]))          # the reads this revision gets wrong first
            pool_i += ii[:12]
        rng.shuffle(pool_i)
        pool_i = pool_i[:400]
        if not pool_i:
            continue
        cand_imgs = [glyph_img(rows[i]) for i in pool_i]
        # every candidate against the sample
        S = np.empty((len(pool_i), len(sample)), np.float32)
        for a, cimg in enumerate(cand_imgs):
            for b, g in enumerate(s_imgs):
                x, y = (g, cimg) if g.shape[1] >= cimg.shape[1] else (cimg, g)
                S[a, b] = cv2.matchTemplate(x, y, cv2.TM_CCOEFF_NORMED).max()
        for _ in range(min(per, room)):
            takes = (S > s_best[None, :]) & (S >= max(floor, 0.5))
            good = takes & (s_true[None, :] == d)
            gain = (good & (s_pred[None, :] != d)).sum(axis=1) - (takes & (s_true[None, :] != d) & (s_pred[None, :] == s_true[None, :])).sum(axis=1)
            prec = good.sum(axis=1) / np.maximum(1, takes.sum(axis=1))
            gain = np.where(prec >= 0.99, gain, -1)
            a = int(np.argmax(gain))
            if gain[a] < 20:
                break
            i = pool_i[a]
            r = rows[i]
            z = crops_cache[r[1]]
            t = float(z["t"][r[2]])
            img = cand_imgs[a]
            cname = "c%s_%s_%d" % (d, batch, len(picked) + 1)
            prov = dict(vid=r[1][0], band=r[1][1], frame=int(r[2]), t=round(t, 4), chart=r[0], split="tune",
                        glyph=int(r[3] - int(z["gstart"][r[2]])), digit=d, label="F(cut)", features=dict(zip(("components", "rail_px", "below_px"), r[6])),
                        tune_gain=int(gain[a]), tune_precision=round(float(prec[a]), 4), tune_takes=int(takes[a].sum()))
            s = register(img, d, cname, "harvest %s: %s" % (batch, json.dumps(prov, sort_keys=True)))
            picked.append(dict(prov, sha=s, name=cname))
            s_best = np.where(takes[a], S[a], s_best)
            s_pred = np.where(takes[a], d, s_pred)
            print("  %s from %s.%s t=%.2f (%s): tune gain %d, precision %.4f over %d glyphs" % (
                cname, r[1][0], r[1][1], t, r[0], gain[a], prec[a], takes[a].sum()))
    os.makedirs(CANDS, exist_ok=True)
    A.write_json(os.path.join(CANDS, batch + ".json"), dict(batch=batch, rev=name, floor=floor, candidates=picked),
                 encoding="utf-8", indent=1)
    print("%d candidates -> %s (pooled; `score` adds their columns)" % (len(picked), rel(os.path.join(CANDS, batch + ".json"))))
    return 0


# ---------------------------------------------------------------- blind packets

BLIND = os.path.join(ROOT, "work", "blind", "counter-1")
BLIND_KEYS = os.path.join(ROOT, "work", "blind-keys", "counter-1")
ASK = ("What does this image show? It is a white-on-black crop meant to hold ONE digit. "
       "Answer the digit if it shows exactly one complete digit and nothing else.")
FMT = "one character: a digit 0-9, or X if the image shows part of a digit, more than one digit, or anything besides one digit"


def _tile(img, scale=5):
    """A glyph as a reader sees it: scaled up with a dark border, no name, no value."""
    big = cv2.resize(img, (img.shape[1] * scale, img.shape[0] * scale), interpolation=cv2.INTER_NEAREST)
    return cv2.copyMakeBorder(big, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=24)


def seed_glyphs(n, rng, exclude_vids=(), per_chart=3):
    """Known-answer glyphs: the counter at rest after a bench chart's last event shows its judged
    total (a clean play's maxcombo, from the certified result screen), so each glyph of a rest frame
    whose boxes align with the total is that digit of it - an answer that comes from neither the
    reader nor the file's interior. Clean shapes only (one component, no rail, nothing fused), at
    most `per_chart` from one chart, each from its own frame and digit position."""
    labels = load_labels()
    out = []
    names = sorted(labels)
    rng.shuffle(names)
    for chart in names:
        m, lz = labels[chart]
        if m["vid"] in exclude_vids or not len(lz["rest"]) or m.get("split") != "tune":
            continue            # tune charts only: nothing held out is shown to anyone
        z = load_crops(m["vid"], m["band"])
        total = m["judged"]
        rest = lz["rest"].tolist()
        rng.shuffle(rest)
        got, used_pos = 0, set()
        for i in rest[:60]:
            al = aligned(z, i, total)
            if not al:
                continue
            free = [(pos, k, d) for pos, (k, d) in enumerate(al) if pos not in used_pos and
                    (int(z["g_ncc"][k]), int(z["g_rail"][k]), int(z["g_below"][k])) == (1, 0, 0)]
            if not free:
                continue
            pos, k, d = rng.choice(free)
            used_pos.add(pos)
            out.append(dict(img=unique_glyph(z, int(z["g_uid"][k])), digit=d, vid=m["vid"], band=m["band"], frame=int(i), chart=chart))
            got += 1
            if got >= per_chart or len(out) >= n:
                break
        if len(out) >= n:
            break
    return out


def p2_atlas_seeds(n, rng):
    """Known-answer glyphs that need no crops: tools/atlas-combo-p2's digits, each harvested from a
    frame whose value was read by eye (combo_reader --bootstrap) - a real counter glyph in the same
    normalized form, another font. Single connected component only, digits spread evenly."""
    by_digit = defaultdict(list)
    for p in sorted(glob.glob(os.path.join(P2_ATLAS, "d*.png"))):
        img = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
        _, _, st, _ = cv2.connectedComponentsWithStats((img > 127).astype(np.uint8), 8)
        if sum(1 for x in st[1:] if x[4] >= 3) == 1:
            by_digit[os.path.basename(p)[1]].append((p, img))
    out = []
    digits = sorted(by_digit)
    rng.shuffle(digits)
    k = 0
    while len(out) < n and any(by_digit.values()):
        d = digits[k % len(digits)]
        k += 1
        if not by_digit[d]:
            continue
        p, img = by_digit[d].pop(rng.randrange(len(by_digit[d])))
        out.append(dict(img=img, digit=d, vid="atlas-combo-p2", band="-", frame=0, chart=rel(p)))
    return out


def x_seeds(pool, n):
    """Known-X items made from known-digit seeds, so a reader who calls a fragment a digit is caught
    as surely as one who calls a digit X: two whole digits side by side (the answer format makes more
    than one digit X), and the left half of a 3 or an 8 (part of a digit: stubs or an E, no digit's
    shape - a right half of an 8 would read as a 3, a left half of a 0 as a bracket or a 1, of a 5 or
    6 as a squarish 6). Alternates the two kinds."""
    pool, out = list(pool), []
    while len(out) < n:
        j = next((i for i, s in enumerate(pool) if s["digit"] in "38"), None)
        if len(pool) >= 2 and (len(out) % 2 == 0 or j is None):
            a, b = pool.pop(), pool.pop()
            gap = np.zeros((a["img"].shape[0], 6), a["img"].dtype)
            out.append(dict(img=np.hstack([a["img"], gap, b["img"]]), digit="X", vid=a["vid"], band=a["band"], frame=a["frame"],
                            chart="pair %s|%s" % (a["chart"], b["chart"]), made="two digits %s%s" % (a["digit"], b["digit"])))
        elif j is not None:
            s = pool.pop(j)
            out.append(dict(img=s["img"][:, :s["img"].shape[1] // 2].copy(), digit="X", vid=s["vid"], band=s["band"], frame=s["frame"],
                            chart="half %s" % s["chart"], made="left half of a %s" % s["digit"]))
        else:
            break
    return out


def op_packets():
    """packets --batch NAME [--templates REV] [--candidates BATCH] [--seeds-per-packet 8] [--x-seeds-per-packet 2]
    [--per-packet 32] [--seed-source rest|p2atlas]
    Blind packets: each item is one glyph image (opaque file name) and the same question; seeded
    known-answer items are mixed in - digits (rest frames of tune bench charts by default) and, of
    those, --x-seeds-per-packet known-X items made from further digit seeds (x_seeds) - and the key
    (which item is which template or candidate, and each seed's answer) goes to
    work/blind-keys/counter-1/<batch>.json, never into a packet."""
    batch = arg("--batch")
    rng = random.Random(SALT + "packets" + batch)
    items = []
    if arg("--templates"):
        _, tpls = load_rev(arg("--templates"))
        for s, d, n in tpls:
            items.append(dict(kind="template", sha=s, name=n, img=pool_img(s)))
    if arg("--candidates"):
        cb = json.load(open(os.path.join(CANDS, arg("--candidates") + ".json"), encoding="utf-8"))
        for c in cb["candidates"]:
            items.append(dict(kind="candidate", sha=c["sha"], name=c["name"], img=pool_img(c["sha"])))
    per = int(arg("--per-packet", "32"))
    nseed = int(arg("--seeds-per-packet", "8"))
    nx = int(arg("--x-seeds-per-packet", "2"))
    if not 0 <= nx < nseed:
        sys.exit("--x-seeds-per-packet must leave at least one digit seed per packet")
    npk = max(1, math.ceil(len(items) / per))
    if npk > 20:
        sys.exit("REFUSED: %d packets (at most 20 per hop)" % npk)
    if per + nseed > 40:
        sys.exit("REFUSED: %d items per packet (at most 40)" % (per + nseed))
    want = (nseed - nx) * npk + 6 * nx * npk      # X seeds are made from further digit seeds (a half needs a 3 or an 8)
    raw = p2_atlas_seeds(want, rng) if arg("--seed-source") == "p2atlas" else seed_glyphs(want + 4, rng)
    digit_seeds, rest = raw[:(nseed - nx) * npk], raw[(nseed - nx) * npk:]
    xs = x_seeds(rest, nx * npk)
    if len(digit_seeds) < (nseed - nx) * npk or len(xs) < nx * npk:
        sys.exit("only %d digit seeds and %d X seeds found for %d packets" % (len(digit_seeds), len(xs), npk))
    seeds = []
    for p in range(npk):     # each packet gets its digit seeds and its X seeds
        seeds += digit_seeds[p * (nseed - nx):(p + 1) * (nseed - nx)] + xs[p * nx:(p + 1) * nx]
    rng.shuffle(items)
    key = dict(batch=batch, created=time.strftime("%Y-%m-%dT%H:%M:%S"), packets={})
    root = os.path.join(BLIND, batch)
    if os.path.exists(root):
        sys.exit("REFUSED: %s exists; a batch is written once" % rel(root))
    for p in range(npk):
        chunk = items[p * per:(p + 1) * per]
        sd = seeds[p * nseed:(p + 1) * nseed]
        mixed = [("real", x) for x in chunk] + [("seed", x) for x in sd]
        rng.shuffle(mixed)
        pid = hashlib.sha256((batch + str(p) + SALT).encode()).hexdigest()[:10]
        pdir = os.path.join(root, pid)
        os.makedirs(pdir)
        q = dict(id=pid, instructions=(
            "Each item is one small image cut from a video frame, scaled up. For each, look at the image and answer in the "
            "exact format given. Judge only what you can see in the image; do not guess what it is supposed to be. "
            "Reply with a JSON object mapping each item id to its answer."), items=[])
        kp = {}
        for kind, x in mixed:
            iid = hashlib.sha256((pid + (x.get("sha") or "%s%s%d%s" % (x["vid"], x["band"], x["frame"], x["chart"])) + kind +
                                  hashlib.sha256(x["img"].tobytes()).hexdigest()).encode()).hexdigest()[:8]
            if iid in kp:
                sys.exit("REFUSED: two items of packet %s share the id %s" % (pid, iid))
            fn = iid + ".png"
            cv2.imwrite(os.path.join(pdir, fn), _tile(x["img"]))
            q["items"].append(dict(item=iid, images=[fn], ask=ASK, answer_format=FMT))
            kp[iid] = dict(kind=kind, answer=x["digit"], vid=x["vid"], band=x["band"], frame=x["frame"], chart=x["chart"],
                           made=x.get("made")) if kind == "seed" else dict(kind=x["kind"], sha=x["sha"], name=x["name"])
        A.write_json(os.path.join(pdir, "question.json"), q, encoding="utf-8", indent=1)
        key["packets"][pid] = kp
    os.makedirs(BLIND_KEYS, exist_ok=True)
    A.write_json(os.path.join(BLIND_KEYS, batch + ".json"), key, encoding="utf-8", indent=1)
    print("%d packets under %s (%d items, %d seeds); key %s" % (npk, rel(root), len(items), nseed * npk, rel(os.path.join(BLIND_KEYS, batch + ".json"))))
    for pid in key["packets"]:
        print("  packet %s: %s" % (pid, rel(os.path.join(root, pid))))
    return 0


def op_answers():
    """answers --batch NAME --a answers_a.json --b answers_b.json: score two readers against the seeds
    (a reader who misses a seed has that packet voided), then each real item: both readers giving the
    same digit is that reading; disagreement, X, or a voided packet is `unsure`. The transcript audit
    goes to <batch>.audit.json beside the readings: each answer file's and transcript's sha256 (pass
    --a-transcript/--b-transcript), each reader's digit and X seeds right, and whether the two answer
    files are byte-identical (total agreement in one format, or a copy: the transcripts decide)."""
    batch = arg("--batch")
    key = json.load(open(os.path.join(BLIND_KEYS, batch + ".json"), encoding="utf-8"))
    readers = [json.load(open(arg(k), encoding="utf-8")) for k in ("--a", "--b")]
    audit = dict(batch=batch, time=time.strftime("%Y-%m-%dT%H:%M:%S"), readers={})
    for k in ("a", "b"):
        p, tp = arg("--" + k), arg("--%s-transcript" % k)
        audit["readers"][k] = dict(answers=os.path.abspath(p), answers_sha256=sha_file(p), answers_bytes=os.path.getsize(p),
                                   transcript=os.path.abspath(tp) if tp else None, transcript_sha256=sha_file(tp) if tp else None,
                                   seeds=Counter(), x_seeds=Counter())
    audit["answers_identical"] = audit["readers"]["a"]["answers_sha256"] == audit["readers"]["b"]["answers_sha256"]
    out = {}
    for pid, kp in key["packets"].items():
        votes = []
        for k, rd in zip(("a", "b"), readers):
            ans = rd.get(pid) or {}
            void = False
            for i, v in kp.items():
                if v["kind"] != "seed":
                    continue
                ok = str(ans.get(i, "")).strip().upper() == v["answer"]
                void |= not ok
                audit["readers"][k]["x_seeds" if v["answer"] == "X" else "seeds"]["right" if ok else "missed"] += 1
            votes.append(None if void else ans)
        for iid, v in kp.items():
            if v["kind"] == "seed":
                continue
            a = [None if vv is None else str(vv.get(iid, "")).strip().upper() for vv in votes]
            reading = a[0] if a[0] is not None and a[0] == a[1] and a[0] != "X" else ("X" if a[0] == a[1] == "X" else "unsure")
            out[v["name"]] = dict(kind=v["kind"], sha=v["sha"], readers=a, reading=reading, packet=pid,
                                  voided=[vv is None for vv in votes])
    A.write_json(os.path.join(BLIND_KEYS, batch + ".readings.json"), out, encoding="utf-8", indent=1, sort_keys=True)
    for k in audit["readers"]:
        for c in ("seeds", "x_seeds"):
            audit["readers"][k][c] = dict(audit["readers"][k][c])
    A.write_json(os.path.join(BLIND_KEYS, batch + ".audit.json"), audit, encoding="utf-8", indent=1, sort_keys=True)
    for n, r in sorted(out.items()):
        print("  %-22s %-9s readers %s -> %s" % (n, r["kind"], r["readers"], r["reading"]))
    for k, a in sorted(audit["readers"].items()):
        print("  reader %s: digit seeds %s, X seeds %s, transcript %s" % (k, a["seeds"], a["x_seeds"], a["transcript"] or "NOT GIVEN"))
    if audit["answers_identical"]:
        print("  NOTE: the two answer files are byte-identical - total agreement, or a copy; the transcripts decide")
    return 0


# ---------------------------------------------------------------- the tick ships, re-derived under a revision

TICK_SHIP_COMMITS = (("Love is a Danger Zone S11", "8ee5b6b"), ("YOU AND I D20", "85c1edd"))


def op_replay():
    """replay --rev NAME: tick_repair's own survey of each tick ship's pre-ship file (the file at the
    ship commit's parent), with the counter reads replaced by this revision's (from the crops), inside
    a write guard that allows only work/counter-bench/: the candidate goes to
    work/counter-bench/replay/<rev>/, never to work/tick-loop or a tick-loop-report, and git status
    under simfiles/ must be empty before and after. RE-DERIVES when the survey ships the same block
    the ship commit wrote."""
    import subprocess
    name = arg("--rev")
    _, tpls = load_rev(name)

    def simfiles_status():
        r = subprocess.run(["git", "status", "--porcelain", "--", "simfiles"], cwd=ROOT, capture_output=True, text=True)
        return r.stdout.strip()
    st0 = simfiles_status()
    if st0:
        sys.exit("REFUSED: simfiles/ is not clean before the replay:\n" + st0)
    import tick_repair as T
    import note_extract
    import extract_repair as E
    out_dir = os.path.join(BENCH, "replay", name)
    os.makedirs(os.path.join(out_dir, "pre"), exist_ok=True)
    T.OUT = os.path.join(out_dir, "tick-loop")

    def reads_from_rev(vid, band, mc, scan_ok):
        # every frame, as tick_repair reads a scan: the ships' bands are cropped whole for this (a
        # stride-2 read is not the trace the ship was priced on, and rev0 would not replay it)
        rd = band_reads(vid, band, tpls, stride=1)
        if rd is None:
            return None
        return sorted((float(t), int(v)) for t, v, c in zip(rd.z["t"], rd.vals, rd.confs) if v is not None and c >= T.CONF and 4 <= v <= mc)
    T.reads_for = reads_from_rev
    note_extract.CACHE = True
    charts = E.charts()
    res = []
    # from here on this process writes nothing outside work/counter-bench/ (an audit hook, and
    # irreversible: atomicio.forbid_writes is not a context manager, and a `with` around it raised
    # before anything was surveyed)
    A.forbid_writes(allow=[BENCH])
    for chart, commit in TICK_SHIP_COMMITS:
        c = charts[chart]
        tag = E.block_tag(c["key"])
        pre = subprocess.run(["git", "show", "%s^:simfiles/%s" % (commit, c["ssc_rel"])], cwd=ROOT, capture_output=True).stdout
        ship = subprocess.run(["git", "show", "%s:simfiles/%s" % (commit, c["ssc_rel"])], cwd=ROOT, capture_output=True).stdout
        pre_path = os.path.join(out_dir, "pre", c["key"] + ".ssc")
        A.write_bytes(pre_path, pre)
        job = dict(c, base=pre_path, dist=None, census=None)
        r = T.survey_chart(job, scan_ok=False)
        same = None
        if r.get("verdict") == "SHIP":
            cand = open(os.path.join(ROOT, r["candidate"]), "rb").read()
            same = G.block_sha_text(cand, tag) == G.block_sha_text(ship, tag)
        row = dict(chart=chart, commit=commit, verdict=r.get("verdict"), reason=r.get("reason"), same_block=same,
                   rederives=bool(same), reads=r.get("reads"), edits=r.get("edits"))
        res.append(row)
        print("  %-28s %s: %s%s - %s" % (chart, commit, r.get("verdict"), "" if same is None else (" (the shipped block)" if same else " (ANOTHER block)"),
                                         (r.get("reason") or "")[:140]))
    st1 = simfiles_status()
    if st1:
        sys.exit("ALARM: simfiles/ changed during the replay:\n" + st1)
    A.write_json(os.path.join(out_dir, "replay.json"), dict(rev=name, results=res), encoding="utf-8", indent=1)
    return 0 if all(r["rederives"] for r in res) else 1


OPS["harvest"] = op_harvest
OPS["packets"] = op_packets
OPS["answers"] = op_answers
OPS["replay"] = op_replay


# ---------------------------------------------------------------- revision 0 on the frozen scan manifest

class ScanReads:
    """A manifest scan's rows in the shape final_of() reads (rev 0 only: a scan is one atlas's)."""

    def __init__(self, rows):
        self.z = dict(t=np.array([r[0] for r in rows], np.float64),
                      lab=np.array([0 if r[2] == -1.0 else 1 for r in rows], np.int8),
                      gn=np.array([0 if (r[1] is None and r[2] in (-1.0, 1.0)) else 1 for r in rows], np.int8))
        self.vals = [r[1] for r in rows]
        self.confs = [r[2] for r in rows]


def op_manifest_baseline():
    """Revision 0 as the frozen scan manifest records it (provenance ok only, every band of the
    certified population it holds): the confident-read rate, reads above the play's maxcombo and
    below 4 (the counter draws neither), and on full combos the share of confident reads off the
    longest non-decreasing chain and the finals against P+G, split by whether P+G holds a 9."""
    fz = load_freeze()
    by_band = defaultdict(list)
    for r in fz["charts"]:
        if not r["flags"]:          # a flagged chart is never benchmarked (its band only through another chart)
            by_band[(r["vid"], r["band"])].append(r)
    out = {}
    for f in (0.6, 0.7):
        c = Counter()
        for s in fz["scans"]:
            if s["provenance"] != "ok":
                continue
            rs = by_band.get((s["vid"], s["band"]))
            if not rs:
                continue
            rows = A.read_jsonl(os.path.join(ROOT, s["path"]), quiet=True)
            if rows is None:
                c["unreadable"] += 1
                continue
            r = next((x for x in rs if x["finals"]), rs[0])
            c["scans"] += 1
            c["frames"] += len(rows)
            conf = [(t, v) for t, v, cf in rows if v is not None and cf >= f]
            c["confident"] += len(conf)
            if r["maxcombo"] is not None:
                c["above_maxcombo"] += sum(1 for _, v in conf if v > r["maxcombo"])
            c["below_4"] += sum(1 for _, v in conf if v < 4)
            if r["finals"]:
                c["fc_scans"] += 1
                pts = [(t, v) for t, v in conf if v >= 4]
                c["fc_confident"] += len(pts)
                c["fc_off_chain"] += len(pts) - chain_len(pts)
                fin = final_of(ScanReads(rows), f)
                has9 = "9" in str(r["pg"])
                c["fc_pg9" if has9 else "fc_pgno9"] += 1
                if fin == r["pg"]:
                    c["fc_right_pg9" if has9 else "fc_right_pgno9"] += 1
                elif fin is None:
                    c["fc_none"] += 1
        out["%.2f" % f] = dict(c)
        print("floor %.2f: %d scans, %d frames, confident %.1f%%; above maxcombo %d, below 4 %d; full combos %d: off-chain %.2f%% of %d confident; "
              "finals == P+G %d of %d without a 9 in P+G, %d of %d with one (%d no final)" % (
                  f, c["scans"], c["frames"], 100 * c["confident"] / max(1, c["frames"]), c["above_maxcombo"], c["below_4"], c["fc_scans"],
                  100 * c["fc_off_chain"] / max(1, c["fc_confident"]), c["fc_confident"], c["fc_right_pgno9"], c["fc_pgno9"],
                  c["fc_right_pg9"], c["fc_pg9"], c["fc_none"]))
    os.makedirs(os.path.join(BENCH, "grades"), exist_ok=True)
    A.write_json(os.path.join(BENCH, "grades", "rev0.manifest.json"),
                 dict(rev="rev0", scans_sha=fz["scans_sha"], population_sha=fz["population_sha"], split_sha=fz["split_sha"], floors=out),
                 encoding="utf-8", indent=1, sort_keys=True)
    assert_certification(fz)
    return 0


OPS["manifest-baseline"] = op_manifest_baseline


# ---------------------------------------------------------------- the committed record

def op_record():
    """record [--date D]: sources/counter-bench-<date>.json - the freeze's hashes, the scan manifest
    (sha and provenance of each scan), the split of every full combo, every registered revision with
    each grade it has, the manifest baseline, the held-out ledger's head and the packets issued (their
    keys' sha256, never the keys). Rewritten whole each time; git keeps the history."""
    fz = load_freeze()
    date = arg("--date", fz["date"])
    revs = {}
    for p in sorted(glob.glob(os.path.join(REVS, "*.json"))):
        r = A.load_json(p)
        grades = {}
        for g in sorted(glob.glob(os.path.join(BENCH, "grades", "%s.*.json" % r["name"]))):
            grades[os.path.basename(g)[len(r["name"]) + 1:-5]] = A.load_json(g)
        revs[r["name"]] = dict(r, grades=grades)
    packets = {}
    for k in sorted(glob.glob(os.path.join(BLIND_KEYS, "*.json"))):
        if k.endswith((".readings.json", ".audit.json")):
            continue
        kj = A.load_json(k)
        packets[kj["batch"]] = dict(packets=sorted(kj["packets"]), key_sha256=sha_file(k), created=kj.get("created"),
                                    items={pid: dict(Counter(v["kind"] for v in kp.values())) for pid, kp in kj["packets"].items()})
        ap = A.load_json(k[:-5] + ".audit.json", quiet=True)
        if ap:                      # the transcript audit: hashes and seed scores, never the answers
            packets[kj["batch"]]["audit"] = dict(answers_identical=ap["answers_identical"], readers={
                r: dict(answers_sha256=x["answers_sha256"], transcript_sha256=x["transcript_sha256"], seeds=x["seeds"], x_seeds=x["x_seeds"])
                for r, x in ap["readers"].items()})
        rp = k[:-5] + ".readings.json"
        if os.path.exists(rp):      # the readers' verdicts on the real items (the seeds' answers stay in the key)
            packets[kj["batch"]]["readings"] = {n: dict(sha=v["sha"], readers=v["readers"], reading=v["reading"], voided=v["voided"])
                                                for n, v in sorted(A.load_json(rp).items())}
    rows = ledger_rows()
    out = dict(tool="counter_bench", date=date, freeze=dict(
        head=fz["head"], salt=fz["salt"], quiet=fz["quiet"], hold_margin=fz["hold_margin"], rest_gap=fz["rest_gap"], floors=fz["floors"],
        split_ratio=fz["split_ratio"], heldout_cap=fz["heldout_cap"], stride=STRIDE, tail_s=TAIL_S, scans_sha=fz["scans_sha"],
        split_sha=fz["split_sha"], population_sha=fz["population_sha"], corpus_grade_sha=fz["corpus_grade_sha"], cert_ledgers=fz["cert_ledgers"],
        trace_audit_off=fz["trace_audit_off"]),
        scans=[[s["vid"], s["band"], s["sha256"], s["provenance"]] for s in fz["scans"]],
        population=[dict(chart=r["chart"], vid=r["vid"], band=r["band"], split=r["split"], bench=r["bench"], clean=r["clean"], pg=r["pg"],
                         tune_only=r["tune_only"], pin=r.get("pin")) for r in fz["charts"] if r["finals"]],
        excluded_flagged=[dict(chart=r["chart"], vid=r["vid"], band=r["band"], flags=r["flags"], full_combo=r.get("full_combo"))
                          for r in fz["charts"] if r["flags"]],
        freeze_history=A.read_jsonl(FREEZE_HISTORY, quiet=True) or [],
        tune_looks=[dict(time=x["time"], kind=x["kind"], rev=x.get("rev"), note=x.get("note"), bands=len(x["bands"]))
                    for x in (A.read_jsonl(TUNE_LOOKS, quiet=True) or [])],
        looked_bands=fz.get("looked_bands"), verify=A.load_json(VERIFY_REC, quiet=True),
        counts=dict(scans=dict(Counter(s["provenance"] for s in fz["scans"])),
                    finals={sp: sum(1 for r in fz["charts"] if r["finals"] and r["split"] == sp) for sp, _ in SPLIT_RATIO},
                    bench={sp: sum(1 for r in fz["charts"] if r["bench"] and r["split"] == sp) for sp, _ in SPLIT_RATIO}),
        manifest_baseline=A.load_json(os.path.join(BENCH, "grades", "rev0.manifest.json"), quiet=True),
        labels=A.load_json(labels_index_path(), quiet=True), revisions=revs,
        heldout_ledger=dict(rows=len(rows), head=rows[-1]["hash"] if rows else None), packets=packets)
    p = os.path.join(ROOT, "sources", "counter-bench-%s.json" % date)
    A.write_json(p, out, encoding="utf-8", indent=1, sort_keys=True)
    print("wrote", rel(p), "(%d KB)" % (os.path.getsize(p) // 1024))
    assert_certification(fz)
    return 0


OPS["record"] = op_record


# ---------------------------------------------------------------- main

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(open(__file__, encoding="utf-8").read().split("\nimport os")[0])
        return 0
    op = sys.argv[1]
    if op == "freeze":
        freeze(arg("--date", time.strftime("%Y-%m-%d")))
    elif op == "crop":
        vid, band = sys.argv[2], sys.argv[3]
        if G.footage_corrupt_reason(vid, band):
            print("VERDICT: FOOTAGE_CORRUPT")
            return 0
        build_crops(vid, band, float(arg("--tail")) if arg("--tail") else None, int(arg("--stride", "1")))
    elif op == "jobs":
        write_jobs(sys.argv[2], arg("--out"), arg("--atlas"))
    elif op == "probe-font":
        print(json.dumps(probe_font(sys.argv[2], sys.argv[3]), indent=1))
    elif op in OPS:
        return OPS[op]()
    else:
        print("unknown op %r" % op, file=sys.stderr)
        return 2
    return 0



if __name__ == "__main__":
    sys.exit(main())
