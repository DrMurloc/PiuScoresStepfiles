# The blind half of the official-footage benchmark (tools/official_bench.py is the grader): read a
# chart off an Andamiro autoplay upload with nothing but the video, its decode caches and the tools.
#
# THE ANSWER KEY CANNOT LEAK IN. Before anything else is imported, this process installs an audit
# hook (sys.addaudithook) that ABORTS it - os._exit, which no `except` can swallow - on any file
# read outside a short list: the tools, the Python installation, piu-annotate's converter PACKAGE
# (never its artifacts, where the chartstructs live), this video's own file and caches
# (videos/<vid>.*, work/spritepass/<vid>.*, work/receptor/<vid>.*, work/combo/<vid>.* - never
# work/combo/<vid>.anchors.json, which curve builders derive from a file) and its own output folder.
# So simfiles/, sources/ (the certification ledgers, the maps, the catalog), work/corpus-video-map.json,
# work/official-bench/truth/ and every chartstruct are unreachable, and so is everything else. A
# directory listing, a glob, a subprocess, a socket and a write outside the allowed places abort it
# the same way. The grader can therefore pass it only what a new song's upload would carry: the video
# id, the band, the column count, the counter font (from the upload's title) and the title and level.
#
#   decode <vid> --out DIR [--band C] [--cols 10] [--side 1p] [--atlas atlas-combo|atlas-combo-p2]
#       the one decode: the counter scan (if the band has none) and the sprite pass, through the
#       production code into its own keyed caches; writes DIR/decode.json and DIR/extract.json
#   author <vid> --out DIR --stage baseline|v1 --title T --level N [--band C] [--cols 10] [--side 1p] [--atlas ...]
#       no decoding at all (a frame read refuses the chart); DIR/author.json says what happened,
#       DIR/authored.ssc is the chart
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
ABORT = 86          # exit code of a guard abort
_REAL = os.path.realpath
_NC = os.path.normcase


def _canon(p):
    try:
        return _NC(_REAL(os.path.abspath(os.fsdecode(p))))
    except Exception:
        return None


def _abort(what):
    try:
        os.write(2, ("official_author: GUARD ABORT: %s\n" % what).encode("utf-8", "replace"))
    finally:
        os._exit(ABORT)


def install_guard(vid, out_dir, decode=False):
    """The pre-import audit hook. Reads are allowed under `read_roots` and for this video's files by
    name; writes under `write_roots` (and this video's caches, when decoding) only."""
    import site
    out_dir = _canon(out_dir)
    work = _canon(os.path.join(ROOT, "work"))
    videos = _canon(os.path.join(ROOT, "videos"))
    ann = os.environ.get("PSF_PIU_ANNOTATE", r"C:\Users\jonec\repos\piu-annotate")
    py_roots = {sys.prefix, sys.base_prefix, sys.exec_prefix, os.path.dirname(sys.executable)}
    try:
        py_roots |= set(site.getsitepackages())
    except Exception:
        pass
    read_roots = [_canon(TOOLS), _canon(os.path.join(ann, "piu_annotate")), out_dir] + \
                 [_canon(p) for p in py_roots if p] + [_canon(p) for p in sys.path if p and os.path.isdir(p)
                                                       and not _canon(p).startswith(_canon(ROOT)) and
                                                       not _canon(p).startswith(_canon(ann))]
    read_roots = [r for r in read_roots if r]
    vid_dirs = [_canon(os.path.join(work, d)) for d in ("spritepass", "receptor", "combo")]
    # the import system lists every sys.path folder it searches, so piu-annotate's own root (on the path
    # for `import piu_annotate`) may be LISTED - its files, artifacts/ among them, are still unreadable
    list_ok = set(vid_dirs) | {videos, _canon(TOOLS), _canon(ann)}
    write_roots = [out_dir]
    devnull = _NC(os.devnull)
    vid_nc = _NC(vid)

    def vid_file(p):
        d, b = os.path.split(p)
        return (d in vid_dirs or d == videos) and b.startswith(vid_nc + ".") and not b.endswith(".anchors.json")

    def under(p, roots):
        return any(p == r or p.startswith(r + os.sep) for r in roots)

    def readable(p):
        return p == devnull or under(p, read_roots) or vid_file(p)

    def writable(p):
        if p == devnull or under(p, write_roots):
            return True
        if decode:
            d, b = os.path.split(p)
            # a cache written atomically goes through a temp sibling (.<name>.<pid>.tmp) or a .partial
            name = b.lstrip(".")
            return d in vid_dirs and name.startswith(vid_nc + ".") and not b.endswith(".anchors.json")
        return False

    write_flags = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC

    def hook(event, args):
        if event == "open":
            path, mode, flags = args
            if isinstance(path, int) or path is None:
                return
            p = _canon(path)
            if p is None:
                _abort("open of an unresolvable path %r" % (path,))
            writing = (isinstance(mode, str) and any(c in mode for c in "wxa+")) or \
                      (mode is None and isinstance(flags, int) and bool(flags & write_flags))
            if writing and not writable(p):
                _abort("write outside the allowed places: %s" % p)
            if not writing and not readable(p):
                _abort("read outside the allowed places: %s" % p)
        elif event in ("os.listdir", "os.scandir"):
            path = args[0] if args else "."
            if isinstance(path, int):
                return
            p = _canon(path if path is not None else ".")
            if not (p in list_ok or under(p, read_roots)):
                _abort("%s of %s" % (event, p))
        elif event == "glob.glob":
            p = _canon(os.path.dirname(os.fsdecode(args[0])) or ".")
            if not (p in list_ok or under(p, read_roots)):
                _abort("glob in %s" % p)
        elif event in ("os.remove", "os.rename", "os.replace", "os.rmdir", "os.mkdir", "os.truncate", "os.link",
                       "os.symlink", "shutil.rmtree", "shutil.move", "shutil.copyfile", "shutil.copytree"):
            for a in args[:2]:
                if isinstance(a, (str, bytes, os.PathLike)):
                    p = _canon(a)
                    if event == "os.mkdir" and p is not None and (under(p, write_roots) or (decode and p in vid_dirs)):
                        continue
                    if p is None or not writable(p):
                        _abort("%s of %s" % (event, a))
        elif event in ("subprocess.Popen", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile",
                       "_winapi.CreateProcess", "os.fork", "os.forkpty"):
            _abort("%s: a child process would escape this hook" % event)
        elif event in ("socket.connect", "socket.getaddrinfo", "socket.bind", "urllib.Request"):
            _abort("%s: no network" % event)
    sys.addaudithook(hook)


def _args(argv):
    mode, vid = argv[0], argv[1]
    opt = {}
    i = 2
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            opt[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            i += 1
    return mode, vid, opt


if __name__ == "__main__":
    _MODE, _VID, _OPT = _args(sys.argv[1:])
    os.makedirs(_OPT["out"], exist_ok=True)
    install_guard(_VID, _OPT["out"], decode=(_MODE == "decode"))

import hashlib  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
import contextlib  # noqa: E402

sys.path.insert(0, TOOLS)
import atomicio as A  # noqa: E402

FINAL_MIN_READS = 8      # confident reads on the final plateau before the counter's final is believed
FINAL_CONF = 0.7         # combo_check.curve's confidence floor


class DecodeRefused(Exception):
    pass


# The code a stage runs, by file: what `official_bench.py register` hashes before the stage is graded,
# and what every author.json records, so a grade can refuse outputs of code nobody registered.
BASE_FILES = ("official_author.py", "author_new.py", "note_extract.py", "quantize.py", "author_notes.py", "receptors.py",
              "sprites.py", "combo_check.py", "combo_reader.py", "tick_verify.py", "cachekey.py", "atomicio.py",
              "edit_notes.py", "corpus_map.py")
STAGE_FILES = {"baseline": BASE_FILES, "v1": BASE_FILES + ("official_stages.py", "price_ticks.py")}


def stage_code(stage):
    """(hash, {file: sha256}) of the files `stage` runs - LF-normalised, so a checkout's line endings do
    not move it."""
    if stage not in STAGE_FILES:
        raise SystemExit("unknown stage %r (known: %s)" % (stage, ", ".join(sorted(STAGE_FILES))))
    files = {}
    for f in STAGE_FILES[stage]:
        p = os.path.join(TOOLS, f)
        files[f] = hashlib.sha256(open(p, "rb").read().replace(b"\r\n", b"\n")).hexdigest() if os.path.exists(p) else None
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:16], files


def no_decode():
    """For the rest of this process a frame read raises DecodeRefused: opening a video for its frame
    count is fine, reading a frame is a decode, and a replay never decodes."""
    import cv2
    real = cv2.VideoCapture

    class NoFrames:
        def __init__(self, *a, **k):
            self._c = real(*a, **k)

        def __getattr__(self, name):
            if name in ("read", "grab", "retrieve"):
                def refuse(*a, **k):
                    raise DecodeRefused("a frame read in a no-decode replay")
                return refuse
            return getattr(self._c, name)
    cv2.VideoCapture = NoFrames


def atlas_dir(name):
    return os.path.join(TOOLS, name)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pass_file(vid, band, ncols, side, dur):
    """The sprite pass note_extract._read reads or writes for these arguments (its first lines, which
    only compute the key: every fit they touch is cached by then)."""
    import cv2
    import numpy as np
    import note_extract as NX
    import receptors as R
    anc, th, tw = NX.anchor_set(vid, band, ncols, side)
    sharp = float(np.mean([a.std() for a in anc if a is not None]))
    scale = min(1.0, sharp / NX.REFERENCE)
    floors = [round(f * scale, 3) for f in NX.FLOORS]
    cap = cv2.VideoCapture(os.path.join(ROOT, "videos", vid + ".mp4"))
    fy0, fy1, fxs = R.field(cap, vid, band, ncols, side)
    frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    params = NX._pass_params(vid, band, side, ncols, dur, scale, floors[0], fy0, fy1, fxs, th, tw,
                             R.field_key(vid, band, ncols, side), frame_h)
    return NX.pass_path(params), dict(sharp=sharp, floors=floors, xs=[int(x) for x in fxs], y0=int(fy0), y1=int(fy1),
                                      field_key=R.field_key(vid, band, ncols, side))


def video_dur(vid):
    import cv2
    cap = cv2.VideoCapture(os.path.join(ROOT, "videos", vid + ".mp4"))
    dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 60)
    cap.release()
    return float(dur)


def final_counter(vid, band, atlas):
    """The counter's final value, blind: the confident reads' longest non-decreasing run (combo_check's
    curve) and its last value, believed only when FINAL_MIN_READS reads of the run sit on it. None
    (abstain) otherwise - there is no catalog to check it against on a new song."""
    import combo_reader as CR
    rows = CR.load_scan(vid, band, atlas_dir(atlas))
    if rows is None:
        return None, dict(why="no usable counter scan")
    import numpy as np
    pts = [(t, v) for t, v, c in rows if v is not None and c >= FINAL_CONF]
    if not pts:
        return None, dict(why="no confident read")
    # combo_check.curve reads a path; the same longest non-decreasing run over the rows in hand
    import bisect
    tails, tidx, prev = [], [], [-1] * len(pts)
    for i, (t, v) in enumerate(pts):
        j = bisect.bisect_right(tails, v)
        if j == len(tails):
            tails.append(v)
            tidx.append(i)
        else:
            tails[j] = v
            tidx[j] = i
        prev[i] = tidx[j - 1] if j > 0 else -1
    seq, k = [], tidx[-1]
    while k >= 0:
        seq.append(pts[k])
        k = prev[k]
    seq.reverse()
    V = np.array([v for _, v in seq])
    final = int(V[-1])
    on = int((V == final).sum())
    info = dict(final=final, plateau_reads=on, curve_reads=len(seq), confident=len(pts),
                last_t=float(seq[-1][0]), reached_t=float(seq[int(np.argmax(V))][0]))
    if on < FINAL_MIN_READS:
        return None, dict(info, why="only %d reads on the final plateau (%d needed)" % (on, FINAL_MIN_READS))
    return final, info


def namespace(atlas):
    """The decode namespace: a hash of every code stamp and atlas a decode depends on (the sprite pass's
    code, the field fit's, the counter scan's reading code and the atlas's digest). A replay whose
    namespace moved is not a replay - it needs a budgeted re-decode."""
    import note_extract as NX
    import receptors as R
    import combo_reader as CR
    from cachekey import code_stamp
    parts = dict(pass_code=NX._pass_code(), field_code=code_stamp(R._fit_field, R._mirror_axis),
                 scan_code=CR._scan_params("x", "C", atlas_dir(atlas), 0.0, 1e9)["code"], atlas=atlas,
                 atlas_sha=CR.atlas_digest(atlas_dir(atlas)))
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:16], parts


def cmd_decode(vid, o):
    import note_extract as NX
    import combo_reader as CR
    band, ncols, side, atlas = o.get("band", "C"), int(o.get("cols", "10")), o.get("side", "1p"), o.get("atlas", "atlas-combo")
    rec = dict(vid=vid, band=band, ncols=ncols, side=side, atlas=atlas, started=time.strftime("%Y-%m-%dT%H:%M:%S"))
    rec["ns"], rec["ns_parts"] = namespace(atlas)
    t0 = time.time()
    dur = float(o["dur"]) if o.get("dur") else video_dur(vid)
    rec["dur"] = dur
    sp = CR.scan_path(vid, band, atlas_dir(atlas))
    if CR.load_scan(vid, band, atlas_dir(atlas)) is None:
        with contextlib.redirect_stdout(io.StringIO()):
            CR.scan(vid, band, 0.0, 1e9, atlas_dir(atlas))
        rec["scan_made"] = True
    rec["scan_s"] = round(time.time() - t0, 1)
    NX.CACHE = True
    t1 = time.time()
    notes, meta = NX.extract_video(vid, ncols, side, band, dur=dur, quiet=True)
    rec["pass_s"] = round(time.time() - t1, 1)
    pf, fit = pass_file(vid, band, ncols, side, dur)
    if not os.path.exists(pf):
        raise SystemExit("the pass note_extract should have written is not at %s" % pf)
    rec.update(pass_file=os.path.relpath(pf, ROOT).replace(os.sep, "/"), pass_sha256=sha256_file(pf), fit=fit,
               scan_file=os.path.relpath(sp, ROOT).replace(os.sep, "/"), scan_sha256=sha256_file(sp),
               notes=len(notes), floor=meta["floor"], holds=meta["holds"], seconds=round(time.time() - t0, 1))
    A.write_json(os.path.join(o["out"], "extract.json"), dict(notes=notes, meta={k: v for k, v in meta.items() if k != "flashes"}), indent=0)
    A.write_json(os.path.join(o["out"], "decode.json"), rec, indent=1)
    print("VERDICT: DECODED %d notes at floor %s in %.0fs" % (len(notes), meta["floor"], rec["seconds"]))
    return 0


def cmd_author(vid, o):
    out = o["out"]
    band, ncols, side, atlas = o.get("band", "C"), int(o.get("cols", "10")), o.get("side", "1p"), o.get("atlas", "atlas-combo")
    stage = o["stage"]
    rec = dict(vid=vid, stage=stage, band=band, ncols=ncols, side=side, atlas=atlas, title=o.get("title"), level=o.get("level"),
               started=time.strftime("%Y-%m-%dT%H:%M:%S"))
    no_decode()
    rec["ns"], rec["ns_parts"] = namespace(atlas)
    rec["code_hash"], rec["code_files"] = stage_code(stage)
    t0 = time.time()
    final, finfo = final_counter(vid, band, atlas)
    rec["counter"] = finfo
    dest = os.path.join(out, "authored.ssc")
    if final is None:
        rec.update(outcome="ABSTAIN", why="no counter final: " + finfo.get("why", ""))
        A.write_json(os.path.join(out, "author.json"), rec, indent=1)
        print("VERDICT: ABSTAIN")
        return 0
    rec["target"] = final
    log = io.StringIO()
    try:
        with contextlib.redirect_stdout(log):
            if stage == "baseline":
                import author_new
                sys.argv = ["author_new.py", vid, "--title", o.get("title", vid), "--level", str(o.get("level", 1)),
                            "--cols", str(ncols), "--band", band, "--side", side, "--combo",
                            __import__("combo_reader").scan_path(vid, band, atlas_dir(atlas)), "--out", dest, "--cache"]
                author_new.main()
                rec["provenance"] = dict(ticks="author_new's single #TICKCOUNTS (4); no tick pricing, no tuner, no closure")
            else:
                import official_stages
                rec["provenance"] = official_stages.run(stage, vid, dict(o, band=band, cols=ncols, side=side, atlas=atlas),
                                                        dest, final)
        rec["outcome"] = "AUTHORED" if os.path.exists(dest) else "FAIL"
        if rec["outcome"] == "FAIL":
            rec["why"] = "no file written"
    except DecodeRefused as ex:
        rec.update(outcome="FAIL", why="NOT_DECODED: %s" % ex)
    except SystemExit as ex:
        rec.update(outcome="REFUSED", why=str(ex.code if ex.code is not None else "")[:300])
    except Exception as ex:
        import traceback
        rec.update(outcome="FAIL", why="%s: %s" % (type(ex).__name__, str(ex)[:300]), trace=traceback.format_exc()[-2000:])
    rec["seconds"] = round(time.time() - t0, 1)
    try:     # which pass the stage read (cached fits only: no frame is read here)
        pf, _ = pass_file(vid, band, ncols, side, video_dur(vid))
        rec["pass_file"] = os.path.relpath(pf, ROOT).replace(os.sep, "/")
        rec["pass_sha256"] = sha256_file(pf) if os.path.exists(pf) else None
    except Exception as ex:
        rec["pass_file"] = "unknown: %s" % str(ex)[:120]
    A.write_text(os.path.join(out, "author.log"), log.getvalue(), encoding="utf-8")
    if os.path.exists(dest):
        rec["authored_sha256"] = sha256_file(dest)
    A.write_json(os.path.join(out, "author.json"), rec, indent=1)
    print("VERDICT: %s" % rec["outcome"])
    return 0


if __name__ == "__main__":
    if _MODE == "decode":
        sys.exit(cmd_decode(_VID, _OPT))
    if _MODE == "author":
        sys.exit(cmd_author(_VID, _OPT))
    print("usage: official_author.py decode|author <vid> --out DIR ...", file=sys.stderr)
    sys.exit(2)
