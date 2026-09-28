# The official-footage blind authoring benchmark (loop bucket #6, work/loop-buckets-2026-09-26.txt):
# author a chart from an Andamiro autoplay upload ALONE, then grade it against the count-exact file
# the repo already holds. The owner's main use case - Andamiro post an autoplay video of a chart the
# day it ships - graded on the 565 charts whose file we already know is right, so the answer key
# never goes stale.
#
# THIS FILE IS THE GRADER. It reads the answer key (the pinned stepfile blobs, the catalog counts,
# the chart and video maps) and never authors anything. The authoring runs in a separate process,
# tools/official_author.py, under an audit hook that aborts on any read outside the video, its
# decode caches, the tools and its own output folder - so nothing the grader knows can reach it.
#
# THE MANIFEST (sources/official-bench/manifest-<v>.json) is frozen before any baseline and never
# rewritten. Per chart: the upload (video, title, mix, how many charts it carries, band), the chart
# (name, chartId, level, columns), its truth PINNED BY GIT BLOB - the .ssc blob at the freeze's HEAD,
# copied content-addressed to work/official-bench/truth/<blob>.ssc and re-hashed on every read (the
# stale p2-082626 chartstructs are never read) - the catalog count of the upload's own mix and what
# the pinned converter derives from the blob, the features the hard classes are defined on, the
# classes themselves, and its split. A chart is in the benchmark when its file derives the catalog
# count exactly (the "565"); the rest of the official slots are listed as excluded with the reason.
#
# THE SPLIT is three-way by component: charts joined by title family (the same rule as
# tools/bench.py's family_of), by video and by song file, so no song is on two sides. A component
# holding a pinned chart is tune: the L (PIU Edit) D27 dev anchor, the songs the 2026-09-26 research
# ran the extractor on, bucket #5's official canaries, and every chart named in the docs, the code
# or the loop plan (cross-cutting rule: canaries and every chart named in docs or code are
# tune-only). The rest go by u = sha256(salt NUL component id): tune < 1/3 <= validate < 2/3 <= sealed.
#
# THE HARD CLASSES are computed from the pinned files and the videos alone, at the freeze, before any
# baseline exists, with fixed definitions and thresholds recorded in the manifest - so no chart is
# ever put in a class after it failed.
#
# THE LEDGER (sources/official-bench/runs.jsonl) is hash-chained: the freeze, every stage registered
# by code hash before it is graded (the hash of the stage's whole tools/ import closure - see
# official_author.stage_files), a registration retired when its hash is found not to pin the code, every
# held-out look (capped), every held-out exposure that was not a look (a held-out chart's name or file
# stats seen during development), every content of supervise's start-up harness the grader accepts,
# and every recorded baseline or result. A look, a baseline and a result each carry the GRADER's hash
# too (grader_code: the scoring code's import closure and the converter pin), so two results scored by
# different graders are never compared - the older run is re-graded instead.
#
#   python -X utf8 -B tools/official_bench.py freeze [--version v1] [--dry-run]
#   python -X utf8 -B tools/official_bench.py jobs --run R --kind decode|author [--stage S] [--split tune] [--phase 1]
#   python -X utf8 -B tools/official_bench.py register --stage S [--note T]
#   python -X utf8 -B tools/official_bench.py retire --stage S --code-hash H --reason T
#   python -X utf8 -B tools/official_bench.py harness
#   python -X utf8 -B tools/official_bench.py exposure --class C --fields F --after-row N --note T
#           [--unchanged-since REV --functions tools/x.py:f,g]
#   python -X utf8 -B tools/official_bench.py grade --run R --stage S --split tune [--record]
#   python -X utf8 -B tools/official_bench.py grade --run R --stage S --split validate|sealed --look [--record]
#   python -X utf8 -B tools/official_bench.py compare --base R --cand R
#   python -X utf8 -B tools/official_bench.py chain | show
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atomicio as A  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
SRC_DIR = os.path.join(ROOT, "sources", "official-bench")
LEDGER = os.path.join(SRC_DIR, "runs.jsonl")
WORK = os.path.join(ROOT, "work", "official-bench")
TRUTH_DIR = os.path.join(WORK, "truth")
WALK = os.path.expanduser(os.path.join("~", ".piu-score-tracker", "video-backfill", "walks", "official.tsv"))
SALT = "official-bench-v1-2026-09-27"
BENCH = "official-bench"

# The dev anchor: The Resistance's L (PIU Edit) D27, the one chart author_new was built on. It is not
# in work/corpus-video-map.json (downloaded a day after the map was made) and has no catalog count
# (a v1.01 song); its file converts to 1500, which is the video's own final counter. So it rides
# along as a tune-only anchor, outside the 565 denominators.
ANCHOR = dict(chart="L (PIU Edit) D27", vid="st6xLWHcnGA", ssc_rel="17 - PHOENIX 2/19245 - L (PIU Edit)/L (PIU Edit).ssc",
              mix="P2", upload_title="(not in the channel walk) L (PIU Edit) D27", ref_src="the video's final counter "
              "(1500, read with atlas-combo-p2, 2026-09-26 research) - no catalog count exists for a v1.01 song")
# The songs whose official uploads the 2026-09-26 research ran the extractor on (its offscore.py: BLAZOR
# D18, QUATTUORUX D24, OVERNIGHT FLOWER D26, Do the Dance S17, Punishment Restaurant S8 - the five
# Phoenix 2 songs - and Dead End D28 and INFiNiTE ENERZY -Overdoze- S23 by the same probe). The plan says
# "the 5 dev-touched songs"; the seven cover either reading of that.
DEV_TOUCHED = ("BLAZOR", "QUATTUORUX", "OVERNIGHT FLOWER", "Do the Dance", "Punishment Restaurant", "Dead End",
               "INFiNiTE ENERZY -Overdoze-")
# What "named in the docs or the code" is read from: the same set tools/bench.py scans, plus the plan's
# full record (its research surveys name the official charts whose counters and extractions were looked at)
DOC_GLOBS = ("docs", "README.md", "CLAUDE.md", "tools", "work/loop-buckets-2026-09-26.txt",
             "work/loop-buckets-2026-09-26.full.json")
DOC_SKIP = ("official_bench.py", "official_author.py", "price_ticks.py")
CANARIES = os.path.join(ROOT, "work", "bench", "canary", "chosen.json")     # bucket #5's official canaries

# hard-class thresholds that are not quantiles
VIS_SPEED_TOL = 0.02     # visible scroll (BPM x SCROLL) varying more than this across the note rows
TICK_OFF = 0.20          # a hold region whose tick rate is this far off the chart's median rate
TICK_SHARE = 0.20        # ... carrying this share of the chart's hold ticks makes it tick-heterogeneous
SHORT_HOLD = 0.25        # s
JACK_GAP = 0.20          # s: a note this soon after the previous one in its column is a jack
NPS_WINDOW = 2.0         # s
QUANTILE = 0.75          # the dense / jack / short-hold classes: the top quarter of the benchmark


def die(msg, code=2):
    print("official_bench: " + msg, file=sys.stderr)
    sys.exit(code)


def digest(obj, n=None):
    h = hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    return h[:n] if n else h


def git(*args, binary=False):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), r.stderr.decode("utf-8", "replace").strip()))
    return r.stdout if binary else r.stdout.decode("utf-8").strip()


def manifest_path(version):
    return os.path.join(SRC_DIR, "manifest-%s.json" % version)


def load_manifest(version=None):
    vs = sorted(f[len("manifest-"):-5] for f in os.listdir(SRC_DIR) if f.startswith("manifest-") and f.endswith(".json")) \
        if os.path.isdir(SRC_DIR) else []
    if not vs:
        die("no frozen manifest: run `official_bench.py freeze` first")
    v = version or vs[-1]
    m = A.load_json(manifest_path(v))
    if m is None:
        die("manifest-%s.json does not load" % v)
    body = {k: x for k, x in m.items() if k != "sha256"}
    if digest(body) != m["sha256"]:
        die("manifest-%s.json does not hash to its own sha256 - it was edited after the freeze" % v)
    return m


# ---------------------------------------------------------------- the hash-chained ledger

def ledger_rows():
    if not os.path.exists(LEDGER):
        return []
    rows = []
    with open(LEDGER, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            if line.strip():
                rows.append(json.loads(line))
    return rows


def append_ledger(row):
    rows = ledger_rows()
    prev = rows[-1]["hash"] if rows else "0" * 64
    body = dict(row, n=len(rows) + 1, at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), prev=prev)
    body["hash"] = digest(body)
    os.makedirs(SRC_DIR, exist_ok=True)
    text = "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows + [body])
    A.write_text(LEDGER, text, encoding="utf-8")
    return body


def verify_chain():
    prev = "0" * 64
    for i, r in enumerate(ledger_rows(), 1):
        h = r.get("hash")
        body = {k: v for k, v in r.items() if k != "hash"}
        if r.get("prev") != prev or digest(body) != h or r.get("n") != i:
            return False, "row %d breaks the chain" % i
        prev = h
    return True, "%d rows, head %s" % (len(ledger_rows()), prev[:12])


# ---------------------------------------------------------------- truth, pinned by blob

def truth_path(blob):
    return os.path.join(TRUTH_DIR, blob + ".ssc")


def pin_blob(rev, ssc_rel):
    """(blob sha, path of its content-addressed copy) for simfiles/<ssc_rel> at `rev`."""
    blob = git("rev-parse", "%s:simfiles/%s" % (rev, ssc_rel))
    p = truth_path(blob)
    if not (os.path.exists(p) and blob_of_file(p) == blob):
        data = git("cat-file", "blob", blob, binary=True)
        os.makedirs(TRUTH_DIR, exist_ok=True)
        A.write_bytes(p, data)
    return blob, p


def blob_of_file(p):
    data = open(p, "rb").read()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def truth_file(row):
    """The chart's pinned truth, re-hashed: refuses a copy that is not the blob the manifest pinned."""
    p = truth_path(row["blob"])
    if not os.path.exists(p) or blob_of_file(p) != row["blob"]:
        data = git("cat-file", "blob", row["blob"], binary=True)
        A.write_bytes(p, data)
        if blob_of_file(p) != row["blob"]:
            die("truth for %s does not hash to its pinned blob %s" % (row["chart"], row["blob"]))
    return p


# ---------------------------------------------------------------- the file's structure, for the classes

def _pairs(val, n=2):
    out = []
    for part in val.replace("\n", "").replace("\r", "").split(","):
        f = [x.strip() for x in part.split("=")]
        if len(f) >= n and f[0]:
            try:
                out.append(tuple(float(x) for x in f[:n]))
            except ValueError:
                pass
    return out


def _step_at(entries, beat, default):
    v = default
    for b, x in entries:
        if b <= beat + 1e-9:
            v = x
        else:
            break
    return v


def _alignment(t, grid):
    """author_new.alignment over a whole grid of tempi at once (the same number, vectorised)."""
    t = np.asarray(t, dtype=float)
    out = np.empty(len(grid))
    for i in range(0, len(grid), 256):
        g = np.asarray(grid[i:i + 256], dtype=float)
        out[i:i + 256] = np.abs(np.exp(2j * np.pi * np.outer(g * 12.0 / 60.0, t)).mean(axis=1))
    return out


def _tempo(t, lo=100.0, hi=200.0):
    """author_new.tempo, vectorised: (bpm, alignment, best alignment elsewhere)."""
    grid = np.arange(lo, hi, 0.01)
    scores = _alignment(t, grid)
    b0 = float(grid[int(np.argmax(scores))])
    fine = np.arange(b0 - 0.02, b0 + 0.02, 0.0005)
    fs = _alignment(t, fine)
    b1 = float(fine[int(np.argmax(fs))])
    rest = scores[np.abs(grid - b0) > 0.5]
    return b1, float(_alignment(t, [b1])[0]), float(rest.max()) if len(rest) else 0.0


def tempo_admission(t):
    """author_new.main's own single-tempo rule on these row times: a tempo that aligns the rows to a
    twelfth-of-a-beat lattice at 0.5 or better (100-200 bpm, else 60-300), and two halves that agree
    within 0.1 bpm. (admitted, bpm, alignment, halves)."""
    t = np.asarray(sorted(t), dtype=float)
    if len(t) < 8:
        return False, 0.0, 0.0, (0.0, 0.0)
    bpm, al, other = _tempo(t)
    if al < 0.5:
        bpm, al, other = _tempo(t, 60.0, 300.0)
    half = float(np.median(t))
    b_a = _tempo(t[t < half], bpm - 0.2, bpm + 0.2)[0]
    b_b = _tempo(t[t >= half], bpm - 0.2, bpm + 0.2)[0]
    return (al >= 0.5 and abs(b_a - b_b) <= 0.1), round(bpm, 4), round(al, 4), (round(b_a, 4), round(b_b, 4))


def structure(path, tag):
    """What the hard classes are defined on, from the pinned file through the pinned converter."""
    import guards as G
    import extract_repair as E
    blk = E.load_block(path, tag)
    if blk is None or "error" in blk:
        return dict(error=(blk or {}).get("error", "block not found"))
    data = open(path, "rb").read()
    header, blocks = G.split_blocks(data)
    idx = G.block_index(data, tag)
    kv = dict(G._kv(header))
    kv.update(G._kv(blocks[idx]) if idx is not None else {})      # a block's own timing wins (SSC split timing)
    tags = {k: kv.get(k, "") for k in ("BPMS", "TICKCOUNTS", "SCROLLS", "SPEEDS", "WARPS", "FAKES", "STOPS", "DELAYS")}
    bpms = sorted(_pairs(tags["BPMS"]))
    ticks = sorted(_pairs(tags["TICKCOUNTS"]))
    scrolls = sorted(_pairs(tags["SCROLLS"]))
    speeds = [p for p in _pairs(tags["SPEEDS"], 2)]
    warps = [p for p in _pairs(tags["WARPS"]) if p[1] > 0]
    fakes = [p for p in _pairs(tags["FAKES"]) if p[1] > 0]
    stops = [p for p in _pairs(tags["STOPS"]) if p[1] != 0] + [p for p in _pairs(tags["DELAYS"]) if p[1] != 0]
    rows, ncols = blk["rows"], blk["ncols"]
    notes, holds = E.file_events(rows, ncols)
    arrows = sorted((t, c) for c, v in notes.items() for (t, b, ch) in v)
    row_times = sorted({round(r["t"], 4) for r in rows if any(ch in "12" for ch in r["line"][:ncols])})
    # the visible scroll: BPM x SCROLL at every note row (SPEEDS are ramps a chart eases through, left out)
    vis = []
    for r in rows:
        if any(ch in "12" for ch in r["line"][:ncols]):
            vis.append(_step_at(bpms, r["b"], bpms[0][1] if bpms else 0.0) * _step_at(scrolls, r["b"], 1.0))
    vis = [v for v in vis if v > 0]
    vis_var = (max(vis) / min(vis) - 1.0) if vis else 0.0
    admitted, t_bpm, t_al, t_halves = tempo_admission(row_times)
    # hold regions: tick rate spread
    regs = [(a, b, k) for a, b, k in blk["regions"] if b - a >= 1.0]
    rates = sorted(k / (b - a) for a, b, k in regs)
    med = rates[len(rates) // 2] if rates else 0.0
    off_ticks = sum(k for a, b, k in regs if med and abs(k / (b - a) - med) > TICK_OFF * med)
    all_ticks = sum(k for a, b, k in blk["regions"])
    # jacks, short holds, density
    jacks = 0
    for c, v in notes.items():
        ts = [t for t, b, ch in v]
        jacks += sum(1 for x, y in zip(ts, ts[1:]) if y - x <= JACK_GAP)
    lens = [h["tail"] - h["head"] for h in holds]
    peak = 0
    j = 0
    at = [t for t, c in arrows]
    for i in range(len(at)):
        while at[i] - at[j] > NPS_WINDOW:
            j += 1
        peak = max(peak, i - j + 1)
    return dict(taps=blk["taps"], ticks=blk["ticks"], implied=blk["implied"], ncols=ncols, width=blk["width"],
                arrows=len(arrows), rows=len(row_times), holds=len(holds), regions=len(blk["regions"]),
                span=round(at[-1] - at[0], 3) if at else 0.0,
                bpm_values=len({round(v, 3) for b, v in bpms}), tick_values=len({round(v, 3) for b, v in ticks}),
                scroll_values=len({round(v, 3) for b, v in scrolls} | ({1.0} if not scrolls or scrolls[0][0] > 0 else set())),
                speeds=sum(1 for p in speeds if abs(p[1] - 1.0) > 1e-6), warps=len(warps), fakes=len(fakes), stops=len(stops),
                visible_speed_var=round(vis_var, 4), tempo_admitted=admitted, tempo_bpm=t_bpm, tempo_alignment=t_al,
                tempo_halves=list(t_halves), tick_off_share=round(off_ticks / all_ticks, 4) if all_ticks else 0.0,
                jack_share=round(jacks / len(arrows), 4) if arrows else 0.0,
                short_hold_share=round(sum(1 for x in lens if x < SHORT_HOLD) / len(lens), 4) if lens else 0.0,
                peak_nps=round(peak / NPS_WINDOW, 2))


def video_info(vid):
    import cv2
    import combo_reader
    p = combo_reader.video_path(vid)
    if not p:
        return None
    cap = cv2.VideoCapture(p)
    fcc = int(cap.get(cv2.CAP_PROP_FOURCC))
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    out = dict(file=os.path.basename(p), codec="".join(chr((fcc >> 8 * i) & 255) for i in range(4)).strip("\x00"),
               w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)), fps=round(fps, 3),
               frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
    out["dur"] = round(out["frames"] / fps, 4) if fps else 0.0
    cap.release()
    return out


# ---------------------------------------------------------------- split helpers

def family_of(chart):
    """tools/bench.py's rule, verbatim: the song title without its chart token, its SHORT CUT / FULL
    SONG / REMIX and PIU Edit markers, folded to ASCII, cut to its first two words."""
    title = chart.rsplit(" ", 1)[0]
    t = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"-\s*(short cut|full song|remix)\s*-", " ", t)
    t = re.sub(r"\(\s*piu edit\s*\)", " ", t)
    toks = re.findall(r"[a-z0-9]+", t)
    return " ".join(toks[:2]) if toks else title


def named_in_docs(names):
    """Chart names that appear, whole, in the docs, the code or the loop plan."""
    text = []
    for g in DOC_GLOBS:
        p = os.path.join(ROOT, g)
        if os.path.isfile(p):
            text.append(open(p, encoding="utf-8", errors="replace").read())
        elif os.path.isdir(p):
            for base, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in ("__pycache__",) and not d.startswith("atlas")]
                for f in files:
                    if f.endswith((".md", ".py", ".txt", ".json")) and f not in DOC_SKIP:
                        text.append(open(os.path.join(base, f), encoding="utf-8", errors="replace").read())
    blob = "\n".join(text).replace("\\\"", "\"")
    out = []
    for n in names:
        if n in blob and re.search(r"(?<![\w])" + re.escape(n) + r"(?![\w])", blob):
            out.append(n)
    return sorted(set(out))


def song_of(chart):
    return chart.rsplit(" ", 1)[0]


# ---------------------------------------------------------------- freeze

def converter_pin():
    import supervise as S
    fz = S.frozen_converter_pin(S.converter_dir())
    if not fz.get("ok"):
        die("the converter is not the frozen pin: %s" % fz.get("why"))
    return json.load(open(os.path.join(ROOT, "sources", "oracle-manifest.json"), encoding="utf-8"))["converter"]["pin"]


def walk_titles():
    out = {}
    if os.path.exists(WALK):
        for line in open(WALK, encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 3:
                out[p[0]] = p[2]
    return out


def mix_of(title):
    return "P2" if "PHOENIX 2" in title else ("P1" if "PHOENIX" in title else ("?" if not title else "older"))


IMPORT_REV = "a23cee5"     # simfiles/ as the public mirror had it, before any repair of ours


def since_import(data, ssc_rel, tag):
    """How the pinned block differs from the import's: 'untouched', 'timing' (the note rows are the
    import's; a tag - TICKCOUNTS, BPMS, ... - or the song header changed) or 'notes' (a note row
    changed: an extraction- or footage-derived edit, so its notes are not independent truth for an
    extractor), or 'new' (no such file or block at the import)."""
    import guards as G
    try:
        old = git("show", "%s:simfiles/%s" % (IMPORT_REV, ssc_rel), binary=True)
    except RuntimeError:
        return "new"
    i_new, i_old = G.block_index(data, tag), G.block_index(old, tag)
    if i_old is None:
        return "new"
    h_new, b_new = G.split_blocks(data)
    h_old, b_old = G.split_blocks(old)
    if b_new[i_new] == b_old[i_old] and h_new == h_old:
        return "untouched"

    def notes(b):
        return "".join((G._kv(b).get("NOTES") or "").split())
    return "timing" if notes(b_new[i_new]) == notes(b_old[i_old]) else "notes"


def _branch_file(ref, path):
    try:
        data = git("show", "%s:%s" % (ref, path), binary=True)
    except RuntimeError:
        return None, None
    return json.loads(data.decode("utf-8")), hashlib.sha256(data).hexdigest()


def cmd_freeze(args):
    import corpus_map
    import guards as G
    import tick_verify
    version = args.version
    dest = manifest_path(version)
    if os.path.exists(dest) and not args.dry_run:
        die("%s exists: a frozen manifest is never rewritten - freeze a new version" % os.path.relpath(dest, ROOT))
    if any(r.get("kind") in ("baseline", "look") for r in ledger_rows()):
        die("the ledger already holds a baseline or a look: a freeze after results is not a freeze")
    pin = converter_pin()
    oracle = json.load(open(os.path.join(ROOT, "sources", "oracle-manifest.json"), encoding="utf-8"))["oracle_hash"]
    head = git("rev-parse", "HEAD")
    cm = A.load_json(os.path.join(ROOT, "work", "corpus-video-map.json"))
    if cm is None:
        die("work/corpus-video-map.json does not load")
    smap = corpus_map.chart_map()
    tail = {r["chartId"]: r for r in json.load(open(os.path.join(ROOT, "sources", "tail-2026-09-08.json"), encoding="utf-8"))["charts"]}
    walk = walk_titles()
    quarantine = {c["chart"] for c in json.load(open(os.path.join(ROOT, "sources", "quarantine.json"), encoding="utf-8"))["charts"]}
    conflict = {c["chart"] for c in json.load(open(os.path.join(ROOT, "sources", "oracle-conflict.json"), encoding="utf-8"))["charts"]}
    rdiff = {c["chart"]: c for c in json.load(open(os.path.join(ROOT, "sources", "resistance-diff-2026-09-21.json"), encoding="utf-8"))["charts"]}
    ov, ov_sha = _branch_file("loops/identity-1", "sources/identity-overlay-2026-09-27.json")
    oc, oc_sha = _branch_file("loops/identity-1", "sources/oracle-conflict-2026-09-27.json")
    ident_prop = defaultdict(list)
    for r in (ov or {}).get("rows", []):
        ident_prop[r.get("chart")].append("identity-1 overlay (proposed): %s" % r.get("kind", "row"))
    for c in (oc or {}).get("charts", []):
        ident_prop[c.get("chart")].append("identity-1 ORACLE_CONFLICT (proposed)")
    rows, seen_video = [], {}
    import combo_reader
    for e in cm:
        if "Official" not in (e.get("channel") or ""):
            continue
        vid = e["vid"]
        cached = combo_reader.video_path(vid) is not None
        title = walk.get(vid, "")
        for c in e.get("charts") or []:
            name = c["chart"]
            r = dict(chart=name, chartId=c.get("chartId"), vid=vid, upload_title=title, mix=mix_of(title),
                     n_charts=len(e["charts"]), map_side=c.get("side") or "", cached=cached, anchor=False)
            r["ncols"] = 10 if name.split()[-1][:1] == "D" else 5
            m = re.match(r"^[SD]P?(\d+)$", name.split()[-1])
            r["level"] = int(m.group(1)) if m else None
            r["band"] = "C" if r["n_charts"] == 1 else {"Left": "L", "Right": "R"}.get(r["map_side"], "?")
            t = tail.get(c.get("chartId")) or {}
            r["pack"] = t.get("pack")
            r["ref"] = t.get("p2nc") if r["mix"] == "P2" else t.get("p1nc")
            r["ref_src"] = ("catalog p2nc" if r["mix"] == "P2" else "catalog p1nc") + " (sources/tail-2026-09-08.json)"
            o = smap.get(name)
            if o:
                r.update(ssc_rel=o["ssc_rel"], key=o["key"], tag=tick_verify.block_of(o["key"]))
            rows.append(r)
    # the dev anchor
    a = dict(ANCHOR, chartId=None, n_charts=1, map_side="", cached=True, anchor=True, ncols=10, level=27, band="C",
             pack="PHOENIX 2 (v1.01)", ref=None, key=None, tag="D27_ARCADE")
    rows.append(a)
    # pin every mapped file by blob and derive its count under the pinned converter
    for r in rows:
        why = []
        if not r.get("ssc_rel"):
            why.append("no stepfile mapped")
        else:
            try:
                r["blob"], p = pin_blob(head, r["ssc_rel"])
                data = open(p, "rb").read()
                r["block_sha"] = G.block_sha_text(data, r["tag"])
                r["header_sha"] = G.header_sha_text(data)
                s = structure(p, r["tag"])
                if "error" in s:
                    why.append("truth: " + s["error"])
                r["truth"] = s
                r["since_import"] = since_import(data, r["ssc_rel"], r["tag"])
            except Exception as ex:           # a map that names a block the file lacks
                why.append("truth: %s" % str(ex)[:120])
        if r["anchor"] and "truth" in r:
            r["ref"] = r["truth"].get("implied")
        r["implied"] = (r.get("truth") or {}).get("implied")
        r["exact"] = r["implied"] is not None and r["ref"] is not None and r["implied"] == r["ref"]
        if not r["cached"]:
            why.append("video not cached")
        elif G.footage_corrupt_reason(r["vid"], r["band"]):
            why.append("footage-corrupt")
        if not r["exact"]:
            why.append("not count-exact (file %s, %s %s)" % (r["implied"], r["ref_src"].split(" (")[0], r["ref"]))
        if r["chart"] in quarantine:
            why.append("quarantine")
        if r["chart"] in conflict:
            why.append("ORACLE_CONFLICT")
        if G.is_owner_revisit(r["chart"]):
            why.append("owner-revisit")
        r["excluded_why"] = why
        r["stratum"] = ("anchor" if r["anchor"] else "truth") if not why else "excluded"
        r["in_565"] = (not r["anchor"]) and r["cached"] and r["exact"]
        flags = list(ident_prop.get(r["chart"], []))
        d = rdiff.get(r["chart"])
        if d and d.get("kind") in ("notes", "notes+timing", "timing"):
            flags.append("The Resistance's file differs (%s, %s; verdict %s)" % (d["kind"], d.get("events_changed"), d.get("verdict")))
        r["flags"] = flags
        r["phase"] = 1 if (r["ncols"] == 10 and r["band"] == "C") else 2
        r["id"] = "ob-" + hashlib.sha256(("%s\0%s" % (r["vid"], r["chart"])).encode()).hexdigest()[:10]
    # video facts, once per video
    vinfo = {}
    for r in rows:
        if r["cached"] and r["vid"] not in vinfo:
            vinfo[r["vid"]] = video_info(r["vid"])
        r["video"] = vinfo.get(r["vid"])
    # ---- the hard classes, from the files and videos alone, before any baseline
    bench = [r for r in rows if r["stratum"] in ("truth", "anchor")]

    def q(key):
        vals = sorted(r["truth"][key] for r in bench if r.get("truth") and key in r["truth"])
        return vals[int(QUANTILE * (len(vals) - 1))] if vals else 0.0
    thr = dict(peak_nps=q("peak_nps"), jack_share=q("jack_share"), short_hold_share=q("short_hold_share"))
    classes = dict(
        tempo_refused="author_new's own single-tempo rule, run on the file's note-row times, refuses it (alignment under 0.5 "
                      "or halves more than 0.1 bpm apart): the single-BPM limit's class",
        visible_speed_change="BPM x SCROLL at the note rows varies more than %.0f%% (a real tempo ramp or a scroll gimmick)" % (
            100 * VIS_SPEED_TOL),
        gimmick="any WARP, FAKE, STOP/DELAY or non-unit SPEED",
        tick_heterogeneous="more than %.0f%% of the hold ticks sit on regions of 1 s+ whose rate is %.0f%%+ off the chart's median rate" % (
            100 * TICK_SHARE, 100 * TICK_OFF),
        dense="peak arrows per %.0f s >= the benchmark's top-quarter cut (%.2f/s)" % (NPS_WINDOW, thr["peak_nps"]),
        jack_dense="share of arrows <= %.2f s after the previous one in their column >= the top-quarter cut (%.4f)" % (JACK_GAP, thr["jack_share"]),
        short_hold_dense="share of holds under %.2f s >= the top-quarter cut (%.4f), with 10+ holds" % (SHORT_HOLD, thr["short_hold_share"]),
        level_24plus="meter 24 or higher",
        av1="the upload is AV1 (slower decode, softer detail)",
        p2_upload="a PHOENIX 2 upload (the P2 counter font; gated on its own)",
        split_screen="two charts on one video (phase 2: needs bucket #4's side ledger)",
        truth_contested="The Resistance's file differs from ours in notes or timing, or bucket #2 proposes an identity change",
        repo_edited_notes="a note row of the pinned block differs from the import a23cee5 (an extraction- or footage-derived "
                          "edit: its notes are not independent truth for an extractor - reported apart, as bench.py does)",
        repo_edited_timing="the pinned block's note rows are the import's but a tag or the song header changed (a tick "
                           "repair priced from a player's counter: the notes stay independent truth)")

    def classes_of(r):
        s, out = r.get("truth") or {}, []
        if not s or "error" in s:
            return out
        if not s["tempo_admitted"]:
            out.append("tempo_refused")
        if s["visible_speed_var"] > VIS_SPEED_TOL:
            out.append("visible_speed_change")
        if s["warps"] or s["fakes"] or s["stops"] or s["speeds"]:
            out.append("gimmick")
        if s["tick_off_share"] > TICK_SHARE:
            out.append("tick_heterogeneous")
        if s["peak_nps"] >= thr["peak_nps"]:
            out.append("dense")
        if s["jack_share"] >= thr["jack_share"]:
            out.append("jack_dense")
        if s["holds"] >= 10 and s["short_hold_share"] >= thr["short_hold_share"]:
            out.append("short_hold_dense")
        if (r.get("level") or 0) >= 24:
            out.append("level_24plus")
        if (r.get("video") or {}).get("codec", "").lower().startswith("av01"):
            out.append("av1")
        if r["mix"] == "P2":
            out.append("p2_upload")
        if r["n_charts"] >= 2:
            out.append("split_screen")
        if r["flags"]:
            out.append("truth_contested")
        if r.get("since_import") == "notes":
            out.append("repo_edited_notes")
        elif r.get("since_import") == "timing":
            out.append("repo_edited_timing")
        return out
    for r in rows:
        r["classes"] = classes_of(r)
    # ---- the split
    names = [r["chart"] for r in rows]
    named = set(named_in_docs(sorted(set(names))))
    canary, canary_sha = [], None
    if os.path.exists(CANARIES):
        raw = open(CANARIES, "rb").read()
        canary_sha = hashlib.sha256(raw).hexdigest()
        canary = [c["chart"] for c in json.loads(raw.decode("utf-8")).get("chosen", [])]
    for r in rows:
        pins = []
        if r["anchor"]:
            pins.append("dev anchor")
        if song_of(r["chart"]) in DEV_TOUCHED:
            pins.append("dev-touched song")
        if r["chart"] in canary:
            pins.append("bucket #5 official canary")
        if r["chart"] in named:
            pins.append("named in docs/code/plan")
        r["pins"] = pins
    parent = {r["id"]: r["id"] for r in rows}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for key in ("family", "vid", "ssc_rel"):
        first = {}
        for r in rows:
            k = family_of(r["chart"]) if key == "family" else r.get(key)
            if k is None:
                continue
            if k in first:
                parent[find(r["id"])] = find(first[k])
            else:
                first[k] = r["id"]
    comp = defaultdict(list)
    for r in rows:
        r["family"] = family_of(r["chart"])
        comp[find(r["id"])].append(r)
    for members in comp.values():
        cid = digest(sorted({m["family"] for m in members}), 16)
        pinned = sorted({m["chart"] for m in members if m["pins"]})
        u = int(hashlib.sha256(("%s\0%s" % (SALT, cid)).encode()).hexdigest()[:12], 16) / float(16 ** 12)
        split = "tune" if pinned or u < 1 / 3.0 else ("validate" if u < 2 / 3.0 else "sealed")
        for m in members:
            m["component"], m["split"], m["u"] = cid, split, round(u, 6)
            m["split_pinned"] = ("tune-only: " + ", ".join(pinned[:3]) + (" ..." if len(pinned) > 3 else "")) if pinned else None
    # ---- summary
    in565 = [r for r in rows if r["in_565"]]
    scope = [r for r in rows if r["stratum"] in ("truth", "anchor")]
    counts = dict(
        official_slots=sum(1 for r in rows if not r["anchor"]),
        official_videos=len({r["vid"] for r in rows if not r["anchor"]}),
        cached_slots=sum(1 for r in rows if r["cached"] and not r["anchor"]),
        exact_on_cached=len(in565), videos_565=len({r["vid"] for r in in565}), songs_565=len({song_of(r["chart"]) for r in in565}),
        truth=sum(1 for r in rows if r["stratum"] == "truth"), excluded=sum(1 for r in rows if r["stratum"] == "excluded"),
        doubles_565=sum(1 for r in in565 if r["ncols"] == 10),
        phase1_truth=sum(1 for r in scope if r["phase"] == 1 and not r["anchor"]),
        by_mix=dict(Counter(r["mix"] for r in in565)), by_pack=dict(Counter(r["pack"] for r in in565)),
        multi_bpm=sum(1 for r in in565 if r["truth"]["bpm_values"] > 1),
        tick_changes=sum(1 for r in in565 if r["truth"]["tick_values"] > 1),
        splits={s: dict(all=sum(1 for r in scope if r["split"] == s and not r["anchor"]),
                        phase1=sum(1 for r in scope if r["split"] == s and r["phase"] == 1 and not r["anchor"]),
                        songs=len({song_of(r["chart"]) for r in scope if r["split"] == s}))
                for s in ("tune", "validate", "sealed")},
        pinned=dict(Counter(p for r in scope for p in r["pins"])),
        classes={k: dict(all=sum(1 for r in scope if k in r["classes"] and not r["anchor"]),
                         phase1=sum(1 for r in scope if k in r["classes"] and r["phase"] == 1 and not r["anchor"]))
                 for k in classes},
        excluded_why=dict(Counter(w.split(" (")[0] for r in rows for w in r["excluded_why"])))
    body = dict(bench=BENCH, version=version, frozen=time.strftime("%Y-%m-%d %H:%M"), head=head, converter_pin=pin,
                oracle_hash=oracle, salt=SALT, truth_rule="the .ssc blob at the freeze's HEAD, pinned by git blob sha; "
                "a chart is in the benchmark when that blob's block derives, under the pinned converter, the catalog count "
                "of the upload's own mix (p2nc for a PHOENIX 2 upload, else p1nc)",
                split_rule="components joined by title family (family_of), video and song file; a component holding a "
                           "pinned chart is tune; the rest by u = sha256(salt NUL component id): tune < 1/3 <= validate < 2/3 <= sealed",
                pins=dict(anchor=ANCHOR["chart"], dev_touched=list(DEV_TOUCHED), canaries=dict(file="work/bench/canary/chosen.json",
                                                                                                  sha256=canary_sha, charts=canary),
                          named_globs=list(DOC_GLOBS), named=sorted(n for n in named if n in {r["chart"] for r in scope})),
                identity_proposals=dict(overlay_sha256=ov_sha, conflict_sha256=oc_sha, ref="loops/identity-1"),
                phase1="doubles (10 columns) on a single-chart upload, band C - until bucket #4's side ledger exists",
                classes=dict(definitions=classes, thresholds=dict(thr, VIS_SPEED_TOL=VIS_SPEED_TOL, TICK_OFF=TICK_OFF,
                                                                  TICK_SHARE=TICK_SHARE, SHORT_HOLD=SHORT_HOLD,
                                                                  JACK_GAP=JACK_GAP, NPS_WINDOW=NPS_WINDOW, QUANTILE=QUANTILE)),
                counts=counts, charts=sorted(rows, key=lambda r: (r["chart"], r["vid"])))
    body["split_sha"] = digest(sorted((r["id"], r["split"]) for r in rows))
    body["classes_sha"] = digest(sorted((r["id"], r["classes"]) for r in rows))
    manifest = dict(body, sha256=digest(body))
    print(json.dumps(counts, indent=1, ensure_ascii=False))
    print("manifest sha256 %s, split %s, classes %s" % (manifest["sha256"][:16], body["split_sha"][:16], body["classes_sha"][:16]))
    if args.dry_run:
        return 0
    os.makedirs(SRC_DIR, exist_ok=True)
    A.write_json(dest, manifest, indent=1, sort_keys=True, ensure_ascii=False)
    append_ledger(dict(kind="freeze", version=version, manifest_sha256=manifest["sha256"], split_sha=body["split_sha"],
                       classes_sha=body["classes_sha"], salt=SALT, head=head, converter_pin=pin, oracle_hash=oracle,
                       note="manifest, split and hard classes frozen and hashed before any baseline"))
    print("wrote %s and a freeze row in %s" % (os.path.relpath(dest, ROOT), os.path.relpath(LEDGER, ROOT)))
    return 0


# ---------------------------------------------------------------- jobs for tools/supervise.py

def atlas_for(row):
    """The counter font, from the upload's own title: Phoenix 2 redrew the digits."""
    return "atlas-combo-p2" if row["mix"] == "P2" else "atlas-combo"


def scope_rows(m, split=None, phase=1, anchor=True):
    out = []
    for r in m["charts"]:
        if r["stratum"] not in ("truth", "anchor"):
            continue
        if r["anchor"] and not anchor:
            continue
        if phase and r["phase"] != phase:
            continue
        if split and r["split"] not in split.split(","):
            continue
        out.append(r)
    return out


def blind_args(r):
    """Everything the blind author is told about a chart: what the upload itself says."""
    return ["--band", r["band"], "--cols", str(r["ncols"]), "--side", "1p", "--atlas", atlas_for(r),
            "--title", song_of(r["chart"]), "--level", str(r["level"])]


def decode_dir(vid):
    return os.path.join(WORK, "decode", vid)


def run_dir(run):
    return os.path.join(WORK, "runs", run)


def cmd_jobs(args):
    m = load_manifest()
    rows = scope_rows(m, args.split, args.phase)
    rows.sort(key=lambda r: (not r["anchor"], hashlib.sha256(("%s\0order\0%s" % (SALT, r["id"])).encode()).hexdigest()))
    jobs, seen = [], set()
    for r in rows:
        if args.kind == "decode":
            if r["vid"] in seen:
                continue
            seen.add(r["vid"])
            cmd = ["{py}", "{tools}/official_author.py", "decode", r["vid"], "--out", decode_dir(r["vid"])] + blind_args(r)[:8]
            jobs.append(dict(id="dec-" + r["vid"], cmd=cmd, slot=True, timeout=args.timeout,
                             meta=dict(chart=r["chart"], vid=r["vid"], split=r["split"], codec=(r.get("video") or {}).get("codec"),
                                       dur=(r.get("video") or {}).get("dur"))))
        else:
            # the wrapper waits for the video's decode (exit 75: supervise defers it and tries again),
            # then runs the blind author in its own guarded process
            cmd = ["{py}", "{tools}/official_bench.py", "author-one", "--run", args.run, "--id", r["id"], "--stage", args.stage]
            if args.decode_run:
                # the run whose ledger says a video's decode finished without a decode.json (the chart is
                # then authored anyway and fails); author-one's default is the tune decode run
                cmd += ["--decode-run", args.decode_run]
            jobs.append(dict(id=r["id"], cmd=cmd, slot=False, timeout=args.timeout, retry_exit=[75], retry_after=1800,
                             retry_limit=400, meta=dict(vid=r["vid"], split=r["split"])))
    if args.kind == "author" and args.with_grade:
        jobs.append(dict(id="grade-" + args.split, cmd=["{py}", "{tools}/official_bench.py", "grade", "--run", args.run, "--stage",
                                                        args.stage, "--split", args.split, "--wait"],
                         slot=False, timeout=args.timeout, retry_exit=[75], retry_after=1800, retry_limit=400))
    dest = os.path.join(run_dir(args.run), "jobs.jsonl")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    A.write_text(dest, "".join(json.dumps(j, ensure_ascii=False) + "\n" for j in jobs), encoding="utf-8")
    print("%d %s jobs -> %s" % (len(jobs), args.kind, os.path.relpath(dest, ROOT)))
    return 0


# ---------------------------------------------------------------- the gate, frozen before the baseline

TOL = 0.045           # s: an authored arrow this close to a file arrow in its column is that arrow
TOLS = (0.030, 0.045, 0.060)
TAIL_TOL = 0.060      # s: a release this close to the file's is the same release (extract_repair.TAIL_TOL)
WINDOW_PAD = 0.10     # s: the window a hold region's events are counted over, beyond its ends
EXIT_NS = 87          # official_author.EXIT_NS: the decode namespace moved
GATE = dict(
    version="v1",
    headline=["closure_free_exact: the authored file derives the truth count with no tuner hold, no region priced "
              "by closure and no anchor on the final counter (the stage's own provenance says so)",
              "note F1 kind-aware at 45 ms (a tap written as a hold head, or the reverse, is a miss AND an extra), with "
              "the tap/hold-head confusion matrix; kind-blind F1 beside it",
              "hold-tail F1: a hold whose head matched and whose release is within 60 ms",
              "per-hold-tick exact rate over the union of file and authored hold regions (regions joined by overlap; a "
              "unit is exact when it is one file region and one authored region with equal ticks)",
              "absorbed regions: units whose ticks differ while their ticks plus tap rows over the unit agree - a tick "
              "count that absorbed a tap error; must not rise"],
    zero_rule="a failure, refusal, abstain or missing output scores zero: no authored notes, every file arrow a miss, "
              "every file region an inexact unit, not count-exact",
    chart_pass=dict(closure_free_exact=True, kind_aware_f1=0.98, hold_tail_f1=0.90, hold_tick_exact=0.90),
    accept_tune="a candidate is accepted on tune when chart passes or closure-free exact charts rise, kind-aware F1 "
                "falls by no more than 0.1 pt, absorbed regions do not rise, and real file arrows lost (matched before, "
                "missed after) are at most max(3, 0.02%) in all and 1 per chart",
    validate="the held-out look: rejected when the songs that got worse outnumber the songs that got better by 2 or "
             "more, or a one-sided sign test over songs says worse at p < 0.05; Phoenix 2 uploads gated on their own",
    canaries="an extractor change also keeps the 15 published charts within 0.1 pt of F1 (bench.py's canary)",
    caps=dict(validate_looks=20, sealed_looks=1, iterations=30, hours=72, rejections_in_a_row=5),
    stop="30 iterations or 72 h, 5 rejections in a row, or 80% of held-out charts passing",
    tolerances=dict(TOL=TOL, TOLS=list(TOLS), TAIL_TOL=TAIL_TOL, WINDOW_PAD=WINDOW_PAD))


def gate_path(version="v1"):
    return os.path.join(SRC_DIR, "gate-%s.json" % version)


def cmd_gate(args):
    dest = gate_path(GATE["version"])
    if os.path.exists(dest):
        g = A.load_json(dest)
        same = digest(g) == digest(GATE)
        print("%s exists (%s the code's GATE)" % (os.path.relpath(dest, ROOT), "equal to" if same else "DIFFERENT from"))
        return 0 if same else 2
    if any(r.get("kind") in ("baseline", "look") for r in ledger_rows()):
        die("the ledger already holds a baseline or a look: a gate written after results is not pre-registered")
    A.write_json(dest, GATE, indent=1, sort_keys=True)
    append_ledger(dict(kind="gate", version=GATE["version"], gate_sha256=digest(GATE), note="frozen before any baseline"))
    print("wrote %s" % os.path.relpath(dest, ROOT))
    return 0


def retired(stage, code_hash, rows=None):
    return any(r.get("kind") == "retire" and r.get("stage") == stage and r.get("code_hash") == code_hash
               for r in (ledger_rows() if rows is None else rows))


def cmd_register(args):
    import official_author as OA
    h, files = OA.stage_code(args.stage)
    rows = ledger_rows()
    if retired(args.stage, h, rows):
        die("stage %s code %s was retired: a retired hash is never registered again" % (args.stage, h))
    for r in rows:
        if r.get("kind") == "register" and r.get("stage") == args.stage and r.get("code_hash") == h:
            print("stage %s already registered at code %s (ledger row %d)" % (args.stage, h, r["n"]))
            return 0
    row = append_ledger(dict(kind="register", stage=args.stage, code_hash=h, files=files, hashed="import closure",
                             note=args.note or "registered by code hash before it is graded"))
    print("registered stage %s code %s over %d files (ledger row %d)" % (args.stage, h, len(files), row["n"]))
    return 0


def registered(stage, code_hash):
    rows = ledger_rows()
    return any(r.get("kind") == "register" and r.get("stage") == stage and r.get("code_hash") == code_hash
               for r in rows) and not retired(stage, code_hash, rows)


def cmd_retire(args):
    """A registration whose hash does not pin the code it names: no grade of its outputs is recorded."""
    rows = ledger_rows()
    if not any(r.get("kind") == "register" and r.get("stage") == args.stage and r.get("code_hash") == args.code_hash
               for r in rows):
        die("stage %s has no registration at code %s" % (args.stage, args.code_hash))
    if retired(args.stage, args.code_hash, rows):
        print("stage %s code %s is already retired" % (args.stage, args.code_hash))
        return 0
    row = append_ledger(dict(kind="retire", stage=args.stage, code_hash=args.code_hash, reason=args.reason))
    print("retired stage %s code %s (ledger row %d)" % (args.stage, args.code_hash, row["n"]))
    return 0


def _fn_hashes(text, names):
    import ast
    tree = ast.parse(text)
    out = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names:
            out[n.name] = digest(ast.get_source_segment(text, n).replace("\r\n", "\n"), 16)
    return out


def cmd_exposure(args):
    """A held-out exposure that was not a look - a held-out chart's name or file-derived stats seen
    during development - written into the chain so a later held-out result is read with it. The
    charts are resolved here from the manifest (the class's validate and sealed members) and only
    their count is printed. With --unchanged-since, the named functions are compared (by source)
    between that revision, HEAD and the working tree, and the row says so; it refuses if any moved."""
    m = load_manifest()
    if args.cls not in m["classes"]["definitions"]:
        die("no hard class %r" % args.cls)
    charts = [dict(id=r["id"], split=r["split"]) for r in m["charts"] if args.cls in r["classes"]
              and r["split"] in ("validate", "sealed")]
    row = dict(kind="exposure", cls=args.cls, fields=[f for f in args.fields.split(",") if f], charts=charts,
               by_split=dict(Counter(c["split"] for c in charts)), after_row=args.after_row, note=args.note)
    if args.unchanged_since:
        path, names = args.functions.split(":", 1)
        names = [x for x in names.split(",") if x]
        then = _fn_hashes(git("show", "%s:%s" % (args.unchanged_since, path)), names)
        head = _fn_hashes(git("show", "HEAD:%s" % path), names)
        tree = _fn_hashes(open(os.path.join(ROOT, path), encoding="utf-8").read(), names)
        if not (then == head == tree) or len(then) != len(names):
            die("the named functions moved since %s (or are missing): %s / %s / %s" % (args.unchanged_since, then, head, tree))
        row["unchanged"] = dict(since=git("rev-parse", args.unchanged_since), head=git("rev-parse", "HEAD"), path=path,
                                functions=then)
    row = append_ledger(row)
    print("exposure row %d: class %s, %d held-out charts %s" % (row["n"], args.cls, len(charts), row["by_split"]))
    return 0


# ---------------------------------------------------------------- grading one chart

def _events(blk):
    import extract_repair as E
    notes, holds = E.file_events(blk["rows"], blk["ncols"])
    arrows = [(c, t, ch) for c, v in notes.items() for (t, b, ch) in v]
    taprows = sorted({round(r["t"], 5) for r in blk["rows"] if "1" in r["line"][:blk["ncols"]]})
    return arrows, holds, taprows


def _shift(truth, auth):
    """s with authored chart time + s = file chart time: the mode of same-column differences (10 ms
    bins, within 120 s), then to the millisecond by the most arrows within TOL and the least median error."""
    by = defaultdict(list)
    for c, t, ch in truth:
        by[c].append(t)
    diffs = []
    for c, t, ch in auth:
        f = np.asarray(by.get(c, []))
        if len(f):
            d = f - t
            diffs.append(d[np.abs(d) < 120.0])
    if not diffs:
        return 0.0
    d = np.concatenate(diffs)
    if not len(d):
        return 0.0
    hist = Counter(np.round(d / 0.01).astype(int).tolist())
    best = None
    for b, _ in hist.most_common(3):
        for k in range(-15, 16):
            s = b * 0.01 + k * 0.001
            n, med = _hits(truth, auth, s)
            if best is None or (n, -med) > (best[0], -best[1]):
                best = (n, med, s)
    return best[2]


def _hits(truth, auth, s):
    m = _match(truth, auth, s, TOL)
    errs = [abs(e) for _, _, e in m]
    return len(m), (float(np.median(errs)) if errs else 9.9)


def _match(truth, auth, s, tol):
    """Greedy nearest pairs per column: [(truth index, authored index, error)]."""
    pairs = []
    by_t, by_a = defaultdict(list), defaultdict(list)
    for i, (c, t, ch) in enumerate(truth):
        by_t[c].append((t, i))
    for j, (c, t, ch) in enumerate(auth):
        by_a[c].append((t + s, j))
    for c in by_t:
        ft = sorted(by_t[c])
        fts = np.array([x for x, _ in ft])
        for ta, j in by_a.get(c, []):
            lo, hi = np.searchsorted(fts, ta - tol), np.searchsorted(fts, ta + tol, side="right")
            for k in range(lo, hi):
                pairs.append((abs(fts[k] - ta), ft[k][1], j, fts[k] - ta))
    pairs.sort()
    ut, ua, out = set(), set(), []
    for e, i, j, sgn in pairs:
        if i in ut or j in ua:
            continue
        ut.add(i)
        ua.add(j)
        out.append((i, j, sgn))
    return out


def _units(treg, areg, s):
    """Hold regions joined by overlap into units: [(truth regions, authored regions)]."""
    items = [("t", i, a, b) for i, (a, b, k) in enumerate(treg)] + [("a", j, a + s, b + s) for j, (a, b, k) in enumerate(areg)]
    items.sort(key=lambda x: (x[2], x[3]))
    units, cur, end = [], None, None
    for it in items:
        if cur is not None and it[2] < end - 1e-6:
            cur.append(it)
            end = max(end, it[3])
        else:
            if cur:
                units.append(cur)
            cur, end = [it], it[3]
    if cur:
        units.append(cur)
    return [([i for kind, i, a, b in u if kind == "t"], [j for kind, j, a, b in u if kind == "a"]) for u in units]


# the line author_new.main and official_stages.author_lifted print when the counter's end-of-video jump
# lengthened the last live hold (both stages' hashed code prints it verbatim; author.json's baseline
# provenance does not say it, so the grader reads the stage's own log, which official_author writes
# beside author.json from the same process)
HOLD_JUMP = re.compile(r"the counter jumps \+\d+ at [\d.]+s, the video's end: column \d+'s last hold lengthened")


def _log_says_hold_jump(out_dir):
    p = os.path.join(out_dir, "author.log") if out_dir else None
    if not p or not os.path.exists(p):
        return False
    return bool(HOLD_JUMP.search(open(p, encoding="utf-8", errors="replace").read()))


def grade_chart(row, out_dir):
    """Every metric for one chart; a chart with no usable authored file scores zero."""
    import extract_repair as E
    truth = E.load_block(truth_file(row), row["tag"])
    tarrows, tholds, ttaprows = _events(truth)
    treg = truth["regions"]
    aj = A.load_json(os.path.join(out_dir, "author.json")) if out_dir else None
    rec = dict(id=row["id"], chart=row["chart"], vid=row["vid"], split=row["split"], mix=row["mix"], classes=row["classes"],
               song=song_of(row["chart"]), truth_implied=truth["implied"], truth_arrows=len(tarrows), truth_holds=len(tholds),
               truth_regions=len(treg))
    rec["outcome"] = (aj or {}).get("outcome", "MISSING")
    rec["why"] = (aj or {}).get("why")
    rec["counter_final"] = ((aj or {}).get("counter") or {}).get("final")
    rec["code_hash"] = (aj or {}).get("code_hash")
    rec["closure_ok"] = inside_closure(aj) if aj else None
    rec["ns"] = (aj or {}).get("ns")
    blk = None
    ap = os.path.join(out_dir, "authored.ssc") if out_dir else None
    if rec["outcome"] == "AUTHORED" and ap and os.path.exists(ap):
        if (aj or {}).get("authored_sha256") and _sha256(ap) != aj["authored_sha256"]:
            rec.update(outcome="FAIL", why="authored.ssc is not the file author.json recorded")
        else:
            tag = "%s%d_ARCADE" % ("D" if row["ncols"] == 10 else "S", row["level"])
            blk = E.load_block(ap, tag)
            if blk is None or "error" in blk:
                rec.update(outcome="FAIL", why="the authored file does not convert: %s" % ((blk or {}).get("error") or "no block"))
                blk = None
    if blk is None:
        aarrows, aholds, ataprows, areg, s = [], [], [], [], 0.0
        rec.update(implied=None, count_exact=False, closure_free=False, closure_free_exact=False)
    else:
        aarrows, aholds, ataprows = _events(blk)
        areg = blk["regions"]
        s = _shift(tarrows, aarrows)
        rec["implied"] = blk["implied"]
        rec["authored_taps"], rec["authored_ticks"] = blk["taps"], blk["ticks"]
        rec["count_exact"] = blk["implied"] == truth["implied"]
        prov = (aj or {}).get("provenance") or {}
        # gate-v1: "no anchor on the final counter". The counter's end-of-video jump (the D27: 1436 to
        # 1500 in 33 ms, a fade-out crediting the rest of the last hold at once) is the value the video
        # ends on, and both stages use it: the note authoring (author_new, and official_stages'
        # author_lifted, verbatim) lengthens the last hold still running at it by jump / ticks beats -
        # final_jump_hold, which the baseline's provenance never says, so it is read off the stage's own
        # log line - and price_ticks may price the last cluster from it - final_jump_price (it also
        # marks that final_anchor). Until the owner rules the jump a read, either use makes the chart
        # NOT closure-free; the summary counts apart the charts they would add if he does
        rec["final_jump_price"] = bool(prov.get("final_jump"))
        rec["final_jump_hold"] = bool((prov.get("author") or {}).get("final_jump")) or _log_says_hold_jump(out_dir)
        rec["final_jump"] = rec["final_jump_price"] or rec["final_jump_hold"]
        other = bool(prov.get("tuner") or prov.get("closure_regions") or
                     (prov.get("final_anchor") and not rec["final_jump_price"]))
        rec["closure_free"] = not (other or rec["final_jump"])
        rec["closure_free_exact"] = rec["count_exact"] and rec["closure_free"]
        rec["exact_if_final_jump_read"] = rec["count_exact"] and not other
        rec["priced_regions"] = prov.get("priced_regions")
        rec["unpriced_regions"] = prov.get("unpriced_regions")
        rec["windows"] = prov.get("windows")
    rec["shift"] = round(s, 4)
    rec["authored_arrows"] = len(aarrows)
    rec["authored_holds"] = len(aholds)
    # arrows
    for tol in TOLS:
        m = _match(tarrows, aarrows, s, tol)
        rec["match_%d" % round(tol * 1000)] = len(m)
        if tol == TOL:
            conf = Counter()
            for i, j, e in m:
                conf[("tap" if tarrows[i][2] == "1" else "head") + "->" + ("tap" if aarrows[j][2] == "1" else "head")] += 1
            mt, ma = {i for i, j, e in m}, {j for i, j, e in m}
            for i, x in enumerate(tarrows):
                if i not in mt:
                    conf[("tap" if x[2] == "1" else "head") + "->miss"] += 1
            for j, x in enumerate(aarrows):
                if j not in ma:
                    conf["extra->" + ("tap" if x[2] == "1" else "head")] += 1
            rec["confusion"] = dict(conf)
            rec["kind_match"] = conf["tap->tap"] + conf["head->head"]
            rec["matched_truth"] = sorted(mt)
            errs = sorted(abs(e) for i, j, e in m)
            rec["timing_median_ms"] = round(1000 * errs[len(errs) // 2], 2) if errs else None
            rec["timing_p90_ms"] = round(1000 * errs[int(0.9 * (len(errs) - 1))], 2) if errs else None
    # holds: head matched and release within TAIL_TOL
    hm = 0
    if aholds:
        th = [(h["col"], h["head"], "2") for h in tholds]
        ah = [(h["col"], h["head"], "2") for h in aholds]
        for i, j, e in _match(th, ah, s, TOL):
            if abs(tholds[i]["tail"] - (aholds[j]["tail"] + s)) <= TAIL_TOL:
                hm += 1
    rec["hold_tail_match"] = hm
    # hold regions: units over the union
    units = _units(treg, areg, s)
    exact = absorbed = 0
    for ti, aj_ in units:
        if len(ti) == 1 and len(aj_) == 1:
            tk, ak = treg[ti[0]][2], areg[aj_[0]][2]
            if tk == ak:
                exact += 1
            else:
                lo = min(treg[ti[0]][0], areg[aj_[0]][0] + s) - WINDOW_PAD
                hi = max(treg[ti[0]][1], areg[aj_[0]][1] + s) + WINDOW_PAD
                trows = sum(1 for t in ttaprows if lo <= t <= hi)
                arows = sum(1 for t in ataprows if lo <= t + s <= hi)
                if tk + trows == ak + arows:
                    absorbed += 1
    rec["units"], rec["units_exact"], rec["absorbed"] = len(units), exact, absorbed
    rec.update(_chart_scores(rec))
    return rec


def _f1(p, r):
    return 2 * p * r / (p + r) if p + r else 0.0


def _chart_scores(rec):
    na, nt = rec["authored_arrows"], rec["truth_arrows"]
    kp = rec["kind_match"] / na if na else 0.0
    kr = rec["kind_match"] / nt if nt else 0.0
    bp = rec["match_45"] / na if na else 0.0
    br = rec["match_45"] / nt if nt else 0.0
    hp = rec["hold_tail_match"] / rec["authored_holds"] if rec["authored_holds"] else 0.0
    hr = rec["hold_tail_match"] / rec["truth_holds"] if rec["truth_holds"] else (1.0 if not rec["authored_holds"] else 0.0)
    ht = rec["units_exact"] / rec["units"] if rec["units"] else 1.0
    out = dict(kind_f1=round(_f1(kp, kr), 5), blind_f1=round(_f1(bp, br), 5), hold_tail_f1=round(_f1(hp, hr), 5),
               hold_tick_exact=round(ht, 5))
    cp = GATE["chart_pass"]
    out["chart_pass"] = bool(rec.get("closure_free_exact") and out["kind_f1"] >= cp["kind_aware_f1"] and
                             out["hold_tail_f1"] >= cp["hold_tail_f1"] and out["hold_tick_exact"] >= cp["hold_tick_exact"])
    return out


def _sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def summarize(recs):
    """The headline over a fixed denominator (every chart in `recs`, whatever its outcome)."""
    n = len(recs)
    s = dict(charts=n, outcomes=dict(Counter(r["outcome"] for r in recs)))
    s["closure_free_exact"] = sum(1 for r in recs if r.get("closure_free_exact"))
    s["exact_if_final_jump_read"] = sum(1 for r in recs if r.get("exact_if_final_jump_read"))
    s["final_jump"] = sum(1 for r in recs if r.get("final_jump"))
    s["final_jump_price"] = sum(1 for r in recs if r.get("final_jump_price"))
    s["final_jump_hold"] = sum(1 for r in recs if r.get("final_jump_hold"))
    s["count_exact_any"] = sum(1 for r in recs if r.get("count_exact"))
    s["regions_priced"] = sum(r.get("priced_regions") or 0 for r in recs)
    s["regions_unpriced"] = sum(r.get("unpriced_regions") or 0 for r in recs)
    s["chart_pass"] = sum(1 for r in recs if r["chart_pass"])
    ta, aa = sum(r["truth_arrows"] for r in recs), sum(r["authored_arrows"] for r in recs)
    km = sum(r["kind_match"] for r in recs)
    s["kind_f1"] = round(100 * _f1(km / aa if aa else 0.0, km / ta if ta else 0.0), 3)
    for tol in TOLS:
        k = "match_%d" % round(tol * 1000)
        m = sum(r[k] for r in recs)
        s["blind_f1_%d" % round(tol * 1000)] = round(100 * _f1(m / aa if aa else 0.0, m / ta if ta else 0.0), 3)
    s["recall_45"] = round(100 * sum(r["match_45"] for r in recs) / ta, 3) if ta else 0.0
    s["precision_45"] = round(100 * sum(r["match_45"] for r in recs) / aa, 3) if aa else 0.0
    conf = Counter()
    for r in recs:
        conf.update(r["confusion"])
    s["confusion"] = dict(sorted(conf.items()))
    th, ah = sum(r["truth_holds"] for r in recs), sum(r["authored_holds"] for r in recs)
    hm = sum(r["hold_tail_match"] for r in recs)
    s["hold_tail_f1"] = round(100 * _f1(hm / ah if ah else 0.0, hm / th if th else 0.0), 3)
    u, ue = sum(r["units"] for r in recs), sum(r["units_exact"] for r in recs)
    s["hold_tick_exact"] = round(100 * ue / u, 3) if u else 0.0
    s["units"], s["units_exact"] = u, ue
    s["absorbed"] = sum(r["absorbed"] for r in recs)
    s["median_chart_kind_f1"] = round(float(np.median([r["kind_f1"] for r in recs])), 5) if recs else 0.0
    s["count_error"] = dict(Counter(("abstain/fail" if r.get("implied") is None else
                                     "exact" if r["implied"] == r["truth_implied"] else
                                     "under" if r["implied"] < r["truth_implied"] else "over") for r in recs))
    s["counter_final_right"] = sum(1 for r in recs if r.get("counter_final") == r["truth_implied"])
    s["counter_final_read"] = sum(1 for r in recs if r.get("counter_final") is not None)
    return s


# The one tools/ file a chart's process may load outside its stage's closure: supervise's start-up
# harness, tools/childsite/sitecustomize.py, which the interpreter runs in every supervised job (the
# supervisor puts childsite first on PYTHONPATH) before official_author installs its guard, to cap
# OpenCV's threads. It is the rails' own owner-only code and no stage's logic; author.json's
# closure_ok is strict and counts it outside, so the grader re-derives the verdict from the
# recorded modules. EXACTLY this file, not the childsite/ folder: a module placed beside it would
# import from there first, and the closure walk (tools/<name>.py only) would never hash it. And only
# at a content the ledger registered (`harness`, which takes main's blob) or main's blob now - the
# harness is owner-only, so main's is the only content it may have. Still held to one content per
# run like every file.
HARNESS = "childsite/sitecustomize.py"
_HARNESS_OK = None


def main_harness_sha():
    """sha256, LF-normalised as runtime_code records a module, of main's tools/childsite/sitecustomize.py."""
    try:
        data = git("show", "main:tools/" + HARNESS, binary=True)
    except RuntimeError:
        return None
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def harness_ok():
    """The harness contents the grader accepts: every one registered in the ledger, and main's now."""
    global _HARNESS_OK
    if _HARNESS_OK is None:
        ok = {r.get("sha256") for r in ledger_rows() if r.get("kind") == "harness" and r.get("file") == HARNESS}
        now = main_harness_sha()
        _HARNESS_OK = {h for h in ok | {now} if h}
    return _HARNESS_OK


def _harness_state(mods):
    """None when the process did not load the harness; True when it loaded an accepted content."""
    for f, h in mods.items():
        if f.replace("\\", "/").lower() == HARNESS:
            return h in harness_ok()
    return None


def inside_closure(aj):
    """True when every tools/ module the chart's process loaded is in its hashed closure (or is the
    supervisor's harness at an accepted content) and none changed on disk after the hash was taken;
    False without a record."""
    mods = (aj or {}).get("tools_modules")
    if mods is None or not aj.get("guarded"):
        return False
    files = {k.lower() for k in (aj.get("code_files") or {})}
    outside = [f for f in mods if f.lower() not in files
               and not (f.replace("\\", "/").lower() == HARNESS and _harness_state(mods))]
    return not outside and not aj.get("closure_moved")


def cmd_harness(args):
    """Register main's current tools/childsite/sitecustomize.py content as an accepted harness, so a run
    authored under it stays gradable after main's harness moves on."""
    sha = main_harness_sha()
    if not sha:
        die("main has no tools/%s" % HARNESS)
    rows = ledger_rows()
    for r in rows:
        if r.get("kind") == "harness" and r.get("file") == HARNESS and r.get("sha256") == sha:
            print("harness %s already registered (ledger row %d)" % (sha[:16], r["n"]))
            return 0
    row = append_ledger(dict(kind="harness", file=HARNESS, sha256=sha, main=git("rev-parse", "main"),
                             note="supervise's start-up harness at main's content: the one tools/ file a supervised "
                                  "author may load outside its stage's closure"))
    print("registered harness %s (main %s, ledger row %d)" % (sha[:16], row["main"][:12], row["n"]))
    return 0


# ---------------------------------------------------------------- the grader's own code

GRADER_ENTRY = "official_bench.py"
_GRADER = None


def grader_code():
    """(hash, {file: sha256}, converter pin) of what scores a run: this file's whole tools/ import
    closure - grade_chart, _shift, _match, _units, the closure-free rule, the integrity rules, and
    extract_repair.load_block with everything it imports - walked the way official_author.stage_files
    walks a stage's (an import anywhere in a file, or __import__ / import_module of a constant),
    LF-normalised; and the converter pin every conversion runs on, checked against the frozen pin
    (converter_pin dies otherwise). It over-covers on purpose (the walk reaches official_author through
    `register`): a moved hash costs a re-grade, which is cheap, while a missed one lets two graders'
    results be compared as one."""
    global _GRADER
    if _GRADER is None:
        import official_author as OA
        seen, todo = set(), [GRADER_ENTRY]
        while todo:
            f = todo.pop()
            if f in seen:
                continue
            seen.add(f)
            for mod in OA._imports(os.path.join(TOOLS, f)):
                if os.path.isfile(os.path.join(TOOLS, mod + ".py")):
                    todo.append(mod + ".py")
        files = {f: OA._lf_sha(os.path.join(TOOLS, f)) for f in sorted(seen)}
        pin = converter_pin()
        _GRADER = (digest(dict(files=files, converter=pin), 16), files, pin)
    return _GRADER


def job_ends(run):
    """{job id: (outcome, exit code)} of each job's last FINISHED row in supervise's ledger for `run`
    (exit, timeout or launch-error; a deferral is not an end). A chart's author job id is its id."""
    led = os.path.join(ROOT, "work", "runs", run, "ledger.jsonl") if run else None
    out = {}
    if led and os.path.exists(led):
        for line in open(led, encoding="utf-8"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("outcome") in ("exit", "timeout", "launch-error"):
                out[r.get("job")] = (r["outcome"], r.get("exit_code"))
    return out


def run_integrity(rows, rd, stage, run=None):
    """What would keep a run's grade from being ONE result of ONE registered code on ONE decode: a
    chart with no author.json (MISSING), a replay refused under a moved decode namespace (NS_MOVED),
    an output made for another stage, outputs of more than one code hash or of a hash not registered
    for the stage (or retired), an output whose process loaded tools/ code outside its hashed closure
    or changed under it - or that carries no record of it (an author.json from before the closure fix,
    2026-09-28) - and any file loaded with two contents across the run's charts (a tools/ module, a
    tools/ data file such as an atlas glyph, a converter module). A MISSING chart refuses whatever
    became of its job - not started or deferred, ended at the supervisor's timeout, or exited without
    writing one (a guard abort, exit 86, writes none) - and the refusal says which, from `run`'s
    supervise ledger."""
    p = dict(missing=[], ns_moved=[], stage_mismatch=[], closure=[], harness=[], hashes=Counter())
    seen = defaultdict(set)
    for r in rows:
        aj = A.load_json(os.path.join(rd, r["id"], "author.json"))
        if aj is None:
            p["missing"].append(r["id"])
            continue
        if aj.get("outcome") == "NS_MOVED":
            p["ns_moved"].append(r["id"])
        if aj.get("stage") != stage:
            p["stage_mismatch"].append(r["id"])
        p["hashes"][aj.get("code_hash")] += 1
        if not inside_closure(aj):
            p["closure"].append(r["id"])
        if _harness_state(aj.get("tools_modules") or {}) is False:
            p["harness"].append(r["id"])
        for group in ("tools_modules", "tools_data", "converter"):
            for f, h in (aj.get(group) or {}).items():
                seen["%s:%s" % (group, f)].add(h)
    p["conflicts"] = {k: sorted(v, key=str) for k, v in sorted(seen.items()) if len(v) > 1}
    p["unregistered"] = sorted(str(h) for h in p["hashes"] if not (h and registered(stage, h)))
    p["hashes"] = dict(p["hashes"])
    refusals = []
    if p["missing"]:
        ends = job_ends(run)
        how = Counter("ended at the supervisor's timeout" if ends.get(i, ("",))[0] == "timeout" else
                      "exited without one" if i in ends else "not finished" for i in p["missing"])
        p["missing_how"] = dict(how)
        refusals.append("%d charts have no author.json (MISSING: %s)" % (
            len(p["missing"]), ", ".join("%d %s" % (n, k) for k, n in sorted(how.items()))))
    if p["ns_moved"]:
        refusals.append("%d charts were refused under a moved decode namespace (NS_MOVED): re-decode first" % len(p["ns_moved"]))
    if p["stage_mismatch"]:
        refusals.append("%d outputs were made for another stage" % len(p["stage_mismatch"]))
    if len(p["hashes"]) > 1:
        refusals.append("outputs of %d code hashes %s: one record is one code" % (len(p["hashes"]), p["hashes"]))
    if p["unregistered"]:
        refusals.append("code %s is not registered for stage %s (or was retired)" % (p["unregistered"], stage))
    if p["closure"]:
        refusals.append("%d outputs ran code outside their hashed closure, or carry no record of it%s" % (
            len(p["closure"]), " (%d of them loaded supervise's harness at a content neither the ledger registered nor "
                                "main's)" % len(p["harness"]) if p["harness"] else ""))
    if p["conflicts"]:
        refusals.append("%d files were loaded with two contents across the run: %s" % (
            len(p["conflicts"]), ", ".join(list(p["conflicts"])[:5])))
    p["refusals"] = refusals
    return p


def score_run(m, rows, anchor, rd, run, stage, split, phase, integ):
    """Every chart of `rows` graded from the run's folder, and the summary a grade file carries:
    (summary, chart records, registered code hashes, unregistered ones, the anchor's record).
    `grade` writes what this returns; `compare` calls it again on both runs and refuses a grade file
    that is not what its run grades to now."""
    ghash, gfiles, gpin = grader_code()
    recs = []
    hashes = Counter()
    for r in rows:
        d = os.path.join(rd, r["id"])
        rec = grade_chart(r, d if os.path.isdir(d) else None)
        hashes[rec.get("code_hash")] += 1
        recs.append(rec)
    known = {h for h in hashes if h and registered(stage, h)}
    unregistered = {h: c for h, c in hashes.items() if h and h not in known}
    arec = None
    if anchor:
        d = os.path.join(rd, anchor[0]["id"])
        arec = grade_chart(anchor[0], d if os.path.isdir(d) else None)
    summ = dict(run=run, stage=stage, split=split, phase=phase, manifest_sha256=m["sha256"],
                gate_sha256=digest(GATE), grader_hash=ghash, grader_files=gfiles, converter_pin=gpin,
                code_hashes=dict(hashes), unregistered=unregistered,
                integrity=dict(refusals=integ["refusals"], missing=len(integ["missing"]), missing_how=integ.get("missing_how"),
                               ns_moved=len(integ["ns_moved"]), closure_not_ok=len(integ["closure"]),
                               harness_not_ok=len(integ["harness"]), conflicts=integ["conflicts"], hashes=integ["hashes"]),
                all=summarize(recs),
                p1=summarize([r for r in recs if r["mix"] != "P2"]), p2=summarize([r for r in recs if r["mix"] == "P2"]),
                classes={k: summarize([r for r in recs if k in r["classes"]]) for k in m["classes"]["definitions"]
                         if any(k in r["classes"] for r in recs)},
                anchor=arec and {k: v for k, v in arec.items() if k != "matched_truth"})
    return summ, recs, known, unregistered, arec


def cmd_grade(args):
    m = load_manifest()
    rows = scope_rows(m, args.split, args.phase, anchor=False)
    held = args.split != "tune"
    if held:
        looks = [r for r in ledger_rows() if r.get("kind") == "look" and r.get("split") == args.split]
        cap = GATE["caps"]["validate_looks" if args.split == "validate" else "sealed_looks"]
        if len(looks) >= cap:
            die("the %s split has had its %d looks" % (args.split, cap))
        if not args.look:
            die("a held-out grade is a look: pass --look (it is logged, capped at %d)" % cap)
    rd = run_dir(args.run)
    if args.wait:
        # pending: no author.json yet and its job has not ended (a job that ended without one never
        # will write one - the grade then runs and names it MISSING)
        ends = job_ends(args.run)
        pending = [r["id"] for r in rows if not os.path.exists(os.path.join(rd, r["id"], "author.json")) and r["id"] not in ends]
        if pending:
            print("VERDICT: WAITING for %d of %d charts" % (len(pending), len(rows)))
            return 75
    anchor = [r for r in m["charts"] if r["anchor"]][:1] if not held else []
    integ = run_integrity(rows + anchor, rd, args.stage, args.run)
    ghash, gfiles, gpin = grader_code()
    if held and integ["refusals"]:
        # A look is taken on ONE result of ONE registered code, or not at all: the same rules --record
        # applies, checked BEFORE anything is graded or written, so a refused look costs no look (sealed
        # allows one), leaves no ledger row and shows no held-out number. MISSING refuses too - a chart
        # still running, killed at the timeout or ended without a record (a guard abort writes none)
        # needs a human, not a silent zero on the one sealed look.
        die("no look taken - nothing graded, no ledger row written: " + "; ".join(integ["refusals"]))
    summ, recs, known, unregistered, arec = score_run(m, rows, anchor, rd, args.run, args.stage, args.split, args.phase, integ)
    if held:
        append_ledger(dict(kind="look", split=args.split, run=args.run, stage=args.stage, code_hashes=sorted(known),
                           grader_hash=ghash, summary_sha256=digest(summ)))
    dest = os.path.join(rd, "grade-%s.json" % args.split)
    A.write_json(dest, dict(summary=summ, charts=recs), indent=1, ensure_ascii=False)
    a = summ["all"]
    print("%s %s %s: %d charts %s (grader %s)" % (args.run, args.stage, args.split, a["charts"], a["outcomes"], ghash))
    print("  closure-free exact %d (%d more if the end-of-video jump is ruled a read; %d charts use it: %d price the last "
          "region from it, %d lengthen the last hold by it), count-exact (any) %d, chart pass %d; regions priced %d, "
          "unpriced %d" % (
              a["closure_free_exact"], a["exact_if_final_jump_read"] - a["closure_free_exact"], a["final_jump"],
              a["final_jump_price"], a["final_jump_hold"], a["count_exact_any"], a["chart_pass"], a["regions_priced"],
              a["regions_unpriced"]))
    print("  kind-aware F1 %.3f, kind-blind F1 %.3f (R %.3f P %.3f) @45ms; @30 %.3f @60 %.3f; median chart kind F1 %.4f" % (
        a["kind_f1"], a["blind_f1_45"], a["recall_45"], a["precision_45"], a["blind_f1_30"], a["blind_f1_60"], a["median_chart_kind_f1"]))
    print("  hold-tail F1 %.3f; per-hold-tick exact %.3f (%d of %d units); absorbed regions %d" % (
        a["hold_tail_f1"], a["hold_tick_exact"], a["units_exact"], a["units"], a["absorbed"]))
    print("  confusion %s" % a["confusion"])
    print("  counts %s; counter final read %d, equal to the file %d" % (a["count_error"], a["counter_final_read"], a["counter_final_right"]))
    if arec:
        print("  anchor %s: %s implied %s vs %s, kind F1 %.4f, blind F1 %.4f, hold ticks %d/%d exact, absorbed %d" % (
            arec["chart"], arec["outcome"], arec.get("implied"), arec["truth_implied"], arec["kind_f1"], arec["blind_f1"],
            arec["units_exact"], arec["units"], arec["absorbed"]))
    print("  record: %s" % ("; ".join(integ["refusals"]) if integ["refusals"] else "ready (one registered code, every chart authored "
                                                                                 "inside its closure, nothing loaded twice)"))
    if args.record:
        if unregistered:
            die("not recorded: outputs made by unregistered code %s" % unregistered)
        if integ["refusals"]:
            die("not recorded: " + "; ".join(integ["refusals"]))
        kind = "baseline" if args.stage == "baseline" else "result"
        row = append_ledger(dict(kind=kind, split=args.split, run=args.run, stage=args.stage, code_hashes=sorted(known),
                                 grader_hash=ghash, summary_sha256=digest(summ),
                                 headline={k: a[k] for k in ("charts", "closure_free_exact", "exact_if_final_jump_read",
                                                             "chart_pass", "kind_f1", "blind_f1_45", "hold_tail_f1",
                                                             "hold_tick_exact", "absorbed")}))
        print("recorded as ledger row %d" % row["n"])
        other = [r for r in ledger_rows() if r.get("kind") in ("baseline", "result") and r.get("split") == args.split
                 and r["n"] != row["n"] and r.get("grader_hash") != ghash]
        if other:
            print("  note: %d earlier recorded rows on %s were scored by another grader (%s): `compare` refuses them until "
                  "they are re-graded" % (len(other), args.split, ", ".join("row %d %s" % (r["n"], r.get("grader_hash") or "none")
                                                                           for r in other)))
    print("-> %s" % os.path.relpath(dest, ROOT))
    return 0


def cmd_compare(args):
    """gate-v1's accept_tune, a candidate run against the incumbent, from their grade-tune.json. Both
    must have been scored by THIS grader - the grader_hash each summary carries equal to each other's
    and to the code running now (the scoring code's closure and the converter pin) - on the same
    manifest and gate, over the same charts, and each must be one integral result (no record refusal).
    Otherwise it refuses and names the run to re-grade: a comparison never crosses graders.

    The grade files are not taken on trust (verification round 3, 2026-09-28): each run's record rules
    are re-run on its folder as it stands, and each run is re-graded in memory; a grade file whose
    summary is not what its run grades to now - an author.json replaced after the grade (a supervise
    relaunch under the same run id), or a file edited by hand in the shared work/ tree - is refused
    as stale, and the verdict is computed from the re-grade, never from the file."""
    if args.split != "tune":
        die("accept_tune is the tune rule: a held-out result is read as a look, not compared here")
    ghash = grader_code()[0]
    m = load_manifest()
    anchor = [r for r in m["charts"] if r["anchor"]][:1]
    g = {}
    for side, run in (("incumbent", args.base), ("candidate", args.cand)):
        d = A.load_json(os.path.join(run_dir(run), "grade-%s.json" % args.split))
        if d is None:
            die("the %s %s has no grade-%s.json: grade it first" % (side, run, args.split))
        s = d["summary"]
        if not s.get("grader_hash"):
            die("the %s %s was graded before grades carried the grader's hash: re-grade it" % (side, run))
        if s["grader_hash"] != ghash:
            die("the %s %s was scored by grader %s and this code is grader %s: re-grade it - a comparison never crosses "
                "graders" % (side, run, s["grader_hash"], ghash))
        if s["integrity"]["refusals"]:
            die("the %s %s is not one integral result: %s" % (side, run, "; ".join(s["integrity"]["refusals"])))
        rows = scope_rows(m, args.split, s["phase"], anchor=False)
        rd = run_dir(run)
        integ = run_integrity(rows + anchor, rd, s["stage"], run)
        if integ["refusals"]:
            die("the %s %s is not one integral result as its folder stands now: %s" % (side, run, "; ".join(integ["refusals"])))
        summ, recs, _, _, _ = score_run(m, rows, anchor, rd, run, s["stage"], args.split, s["phase"], integ)
        if digest(summ) != digest(s) or digest(recs) != digest(d.get("charts")):
            die("the %s %s's grade-%s.json is stale: it is not what the run grades to now (summary %s, re-graded %s; "
                "charts %s, re-graded %s) - re-grade it" % (side, run, args.split, digest(s, 12), digest(summ, 12),
                                                            digest(d.get("charts"), 12), digest(recs, 12)))
        g[side] = dict(summary=summ, charts=recs)
    b, c = g["incumbent"], g["candidate"]
    for k in ("manifest_sha256", "gate_sha256", "split", "phase"):
        if b["summary"][k] != c["summary"][k]:
            die("the two grades differ in %s (%s / %s)" % (k, b["summary"][k], c["summary"][k]))
    bc, cc = {r["id"]: r for r in b["charts"]}, {r["id"]: r for r in c["charts"]}
    if set(bc) != set(cc):
        die("the two grades are over different charts")
    sb, sc = b["summary"]["all"], c["summary"]["all"]
    lost = {i: len(set(bc[i].get("matched_truth") or []) - set(cc[i].get("matched_truth") or [])) for i in bc}
    lost = {i: n for i, n in lost.items() if n}
    total_truth = sum(r["truth_arrows"] for r in b["charts"])
    cap_all = max(3, 0.0002 * total_truth)
    rules = [
        ("chart passes or closure-free exact charts rise", sc["chart_pass"] > sb["chart_pass"] or
         sc["closure_free_exact"] > sb["closure_free_exact"],
         "chart pass %d -> %d, closure-free exact %d -> %d" % (sb["chart_pass"], sc["chart_pass"], sb["closure_free_exact"],
                                                               sc["closure_free_exact"])),
        ("kind-aware F1 falls by no more than 0.1 pt", sc["kind_f1"] >= sb["kind_f1"] - 0.1,
         "%.3f -> %.3f" % (sb["kind_f1"], sc["kind_f1"])),
        ("absorbed regions do not rise", sc["absorbed"] <= sb["absorbed"], "%d -> %d" % (sb["absorbed"], sc["absorbed"])),
        ("real file arrows lost at most max(3, 0.02%%) in all (%.1f of %d)" % (cap_all, total_truth),
         sum(lost.values()) <= cap_all, "%d lost over %d charts" % (sum(lost.values()), len(lost))),
        ("and at most 1 per chart", all(n <= 1 for n in lost.values()),
         "worst %d" % max(lost.values()) if lost else "none lost")]
    ok = all(r[1] for r in rules)
    print("accept_tune, grader %s: %s (candidate %s) against %s (incumbent %s)" % (
        ghash, args.cand, c["summary"]["stage"], args.base, b["summary"]["stage"]))
    for name, passed, detail in rules:
        print("  %s %s: %s" % ("ok  " if passed else "FAIL", name, detail))
    print("VERDICT: %s" % ("ACCEPTED" if ok else "REJECTED"))
    return 0 if ok else 1


def decode_finished(run, vid):
    """True when `run`'s ledger holds a finished row for this video's decode, whatever its verdict."""
    led = os.path.join(ROOT, "work", "runs", run, "ledger.jsonl")
    if not os.path.exists(led):
        return False
    for line in open(led, encoding="utf-8"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("job") == "dec-" + vid and r.get("outcome") in ("exit", "timeout", "launch-error"):
            return True
    return False


def cmd_author_one(args):
    """One chart's blind authoring, once its video is decoded (exit 75 until then, which supervise
    defers). A video whose decode finished without a record is authored anyway - it fails, and the
    failure scores zero."""
    m = load_manifest()
    row = next((r for r in m["charts"] if r["id"] == args.id), None)
    if row is None:
        die("no chart %s in the manifest" % args.id)
    dec = os.path.join(decode_dir(row["vid"]), "decode.json")
    if not os.path.exists(dec) and not decode_finished(args.decode_run, row["vid"]):
        print("VERDICT: WAITING for the decode of %s" % row["vid"])
        return 75
    out = os.path.join(run_dir(args.run), row["id"])
    cmd = [sys.executable, "-X", "utf8", "-B", os.path.join(TOOLS, "official_author.py"), "author", row["vid"], "--out", out,
           "--stage", args.stage] + blind_args(row)
    # the namespace the decode was made under: the author compares its own and refuses (NS_MOVED, exit 87)
    # rather than read keyed caches that would all miss and score a silent zero
    dj = A.load_json(dec) if os.path.exists(dec) else None
    if dj and dj.get("ns"):
        cmd += ["--ns", dj["ns"]]
    # bucket #6's third guard, beside the author's own audit hook: simfiles/ is clean before and after
    before = git("status", "--porcelain", "--", "simfiles")
    if before:
        print("VERDICT: REFUSED simfiles/ is not clean before authoring:\n" + before[:2000])
        return 2
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode == EXIT_NS:
        stop = os.path.join(ROOT, "work", "runs", args.run, "STOP")
        os.makedirs(os.path.dirname(stop), exist_ok=True)
        A.write_text(stop, "official_bench author-one: the decode namespace moved since %s was decoded (%s): the run needs a "
                           "budgeted re-decode under the new namespace, not a score - see its author.json\n" % (row["vid"], row["chart"]),
                     encoding="utf-8")
        print("VERDICT: HALT decode namespace moved - the run is stopped (%s)" % os.path.relpath(stop, ROOT))
        return EXIT_NS
    after = git("status", "--porcelain", "--", "simfiles")
    if after:
        stop = os.path.join(ROOT, "work", "runs", args.run, "STOP")
        os.makedirs(os.path.dirname(stop), exist_ok=True)
        A.write_text(stop, "official_bench author-one: simfiles/ changed while %s was authored:\n%s\n" % (row["chart"], after[:4000]),
                     encoding="utf-8")
        print("VERDICT: ABORT simfiles/ changed during authoring - the run is stopped (%s)" % os.path.relpath(stop, ROOT))
        return 3
    return r.returncode


def main():
    p = argparse.ArgumentParser(prog="official_bench.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    ao = sub.add_parser("author-one")
    ao.add_argument("--run", required=True)
    ao.add_argument("--id", required=True)
    ao.add_argument("--stage", required=True)
    ao.add_argument("--decode-run", default="official-1-dec-tune")
    sub.add_parser("gate")
    rg = sub.add_parser("register")
    rg.add_argument("--stage", required=True)
    rg.add_argument("--note")
    rt = sub.add_parser("retire")
    rt.add_argument("--stage", required=True)
    rt.add_argument("--code-hash", required=True)
    rt.add_argument("--reason", required=True)
    sub.add_parser("harness")
    cp = sub.add_parser("compare")
    cp.add_argument("--base", required=True, help="the incumbent run (the recorded baseline, or the last accepted)")
    cp.add_argument("--cand", required=True, help="the candidate run")
    cp.add_argument("--split", default="tune")
    ex = sub.add_parser("exposure")
    ex.add_argument("--class", dest="cls", required=True)
    ex.add_argument("--fields", required=True)
    ex.add_argument("--after-row", type=int, required=True)
    ex.add_argument("--note", required=True)
    ex.add_argument("--unchanged-since")
    ex.add_argument("--functions")
    gr = sub.add_parser("grade")
    gr.add_argument("--run", required=True)
    gr.add_argument("--stage", required=True)
    gr.add_argument("--split", default="tune")
    gr.add_argument("--phase", type=int, default=1)
    gr.add_argument("--look", action="store_true")
    gr.add_argument("--record", action="store_true")
    gr.add_argument("--wait", action="store_true", help="exit 75 while any chart of the split has no author.json yet")
    f = sub.add_parser("freeze")
    f.add_argument("--version", default="v1")
    f.add_argument("--dry-run", action="store_true")
    sub.add_parser("chain")
    j = sub.add_parser("jobs")
    j.add_argument("--run", required=True)
    j.add_argument("--kind", choices=("decode", "author"), required=True)
    j.add_argument("--stage", default="baseline")
    j.add_argument("--split", default="tune")
    j.add_argument("--phase", type=int, default=1)
    j.add_argument("--timeout", type=int, default=10800)
    j.add_argument("--with-grade", action="store_true")
    j.add_argument("--decode-run", help="author jobs: the decode run of this split's videos (default: author-one's, the tune decode)")
    args = p.parse_args()
    if args.cmd == "author-one":
        return cmd_author_one(args)
    if args.cmd == "jobs":
        return cmd_jobs(args)
    if args.cmd == "gate":
        return cmd_gate(args)
    if args.cmd == "register":
        return cmd_register(args)
    if args.cmd == "retire":
        return cmd_retire(args)
    if args.cmd == "harness":
        return cmd_harness(args)
    if args.cmd == "compare":
        return cmd_compare(args)
    if args.cmd == "exposure":
        return cmd_exposure(args)
    if args.cmd == "grade":
        return cmd_grade(args)
    if args.cmd == "freeze":
        return cmd_freeze(args)
    if args.cmd == "chain":
        ok, why = verify_chain()
        print(("OK " if ok else "BROKEN ") + why)
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
