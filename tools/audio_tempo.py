"""The song audio as a tempo sensor: a veto or cross-check on author_new's visual tempo (loop bucket #13).

author_new fits ONE BPM from the same note sprites it is authoring, and nothing independent
checks it. The upload's own audio is a sensor the visual path never sees. This tool estimates a
base BPM and a beat phase from audio, and grades that estimate against the base #BPMS of the
count-exact official files. It is only ever a veto or a cross-check: never a source of timing,
and never training data for the visual tempo.

    census   [--vids FILE] [--ffmpeg] [--json OUT]      which cached videos carry an audio track
    freeze   [--manifest REV:PATH|FILE] [--calib N]     the frozen song-family split (sources/audio-tempo/)
    oracle   [--side calib] [--json OUT]                the file side: base BPM and its share, per upload
    estimate <media|vid> [--from S] [--to S] [--json OUT]   audio -> base BPM (octave-folded) and beat phase
    drill    [--dir DIR]                                synthetic plumbing drill, AAC round trip included

census, freeze and oracle run on the piu-annotate venv (oracle reads blocks through the pinned
converter). estimate and drill need an audio decoder, which the pinned venv does not have: they
run on the separate audio venv (numpy, scipy and imageio-ffmpeg, whose wheel carries ffmpeg):

    C:\\Users\\jonec\\repos\\audio-venv\\Scripts\\python.exe -X utf8 -B tools/audio_tempo.py estimate ...

The octave. A file's BPM octave is a notation choice (a 240 BPM file and a 120 BPM file can hold
the same song), and author_new searches 100-200 BPM first. So an estimate is reported folded into
[100, 200) and compared at the file's own octave: the folded estimate times the power of two that
folds the file's base BPM. Any other ratio (3/2, 4/3) is a miss.
"""
import hashlib
import json
import os
import struct
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

VIDEOS = os.path.join(ROOT, "videos")
SPLIT_DIR = os.path.join(ROOT, "sources", "audio-tempo")
SPLIT_V1 = os.path.join(SPLIT_DIR, "split-v1.json")
DEFAULT_MANIFEST = "loops/official-1:sources/official-bench/manifest-v2.json"
SALT = "audio-tempo-v1-2026-09-28"
FOLD_LO, FOLD_HI = 100.0, 200.0

# The gate, as the loop plan states it (bucket #13): on held-out songs, the estimate within 0.1 BPM
# of the file's base BPM and the first beat within 10 ms, on at least 95% of them, before it may
# veto anything. Stated here so a grade reads it from one place.
GATE_BPM = 0.1
GATE_PHASE_S = 0.010
GATE_SHARE = 0.95


# ------------------------------------------------------------------------------------------ census

def _mp4_tracks(f, size):
    """Handler types ('vide', 'soun', ...) and sample-entry codecs of every track in an MP4 or a
    fragmented MP4 (a DASH stream declares its tracks in moov like any other)."""
    out = []

    def walk(end, path):
        while f.tell() + 8 <= end:
            pos = f.tell()
            head = f.read(8)
            n, typ = struct.unpack(">I4s", head)
            hdr = 8
            if n == 1:
                n = struct.unpack(">Q", f.read(8))[0]
                hdr = 16
            elif n == 0:
                n = end - pos
            if n < hdr:
                return
            typ = typ.decode("latin-1")
            if typ in ("moov", "trak", "mdia", "minf", "stbl"):
                if typ == "trak":
                    out.append({})
                f.seek(pos + hdr)
                walk(pos + n, path + "/" + typ)
            elif typ == "hdlr" and out:
                out[-1]["handler"] = f.read(24)[8:12].decode("latin-1")
            elif typ == "stsd" and out:
                out[-1]["codec"] = f.read(16)[12:16].decode("latin-1")
            f.seek(pos + n)

    walk(size, "")
    return out


def _ts_streams(f):
    """Elementary stream types of an MPEG-TS file, from its first PAT and PMT."""
    data = f.read(188 * 4000)
    pmt, streams = None, None
    for i in range(0, len(data) - 187, 188):
        pk = data[i:i + 188]
        if pk[0] != 0x47:
            return None
        pid = ((pk[1] & 0x1F) << 8) | pk[2]
        if not pk[1] & 0x40:
            continue
        off = 4 + (1 + pk[4] if (pk[3] >> 4) & 2 else 0)
        s = pk[off + 1 + pk[off]:]
        n = ((s[1] & 0xF) << 8) | s[2]
        if pid == 0 and pmt is None:
            prog = s[8:3 + n - 4]
            for j in range(0, len(prog) - 3, 4):
                if (prog[j] << 8) | prog[j + 1]:
                    pmt = ((prog[j + 2] & 0x1F) << 8) | prog[j + 3]
        elif pmt is not None and pid == pmt:
            k = 12 + (((s[10] & 0xF) << 8) | s[11])
            streams = []
            while k < 3 + n - 4:
                streams.append(s[k])
                k += 5 + (((s[k + 3] & 0xF) << 8) | s[k + 4])
            return streams
    return streams


TS_AUDIO = {0x03: "mp1", 0x04: "mp2", 0x0F: "aac", 0x11: "aac-latm", 0x81: "ac3", 0x87: "eac3"}
TS_VIDEO = {0x01: "mpeg1", 0x02: "mpeg2", 0x1B: "h264", 0x24: "hevc"}


def probe(path):
    """(container, [kinds]) read from the container itself, no decoder: kinds are 'video:<codec>'
    and 'audio:<codec>'. A container that does not parse says so instead of guessing."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(12)
        f.seek(0)
        if len(head) >= 8 and head[4:8] == b"ftyp":
            tracks = _mp4_tracks(f, size)
            if not tracks:
                return "mp4", ["no-moov"]
            kinds = []
            for t in tracks:
                h = t.get("handler", "?")
                kinds.append({"vide": "video", "soun": "audio"}.get(h, h) + ":" + t.get("codec", "?"))
            return "mp4", kinds
        if head[:1] == b"\x47":
            f.seek(188)
            if f.read(1) == b"\x47":
                f.seek(0)
                st = _ts_streams(f)
                if st is None:
                    return "ts", ["no-pmt"]
                return "ts", [("audio:" + TS_AUDIO[s]) if s in TS_AUDIO else
                              ("video:" + TS_VIDEO[s]) if s in TS_VIDEO else "other:0x%02x" % s for s in st]
    return "unknown", []


def ffmpeg_exe():
    """The audio venv's ffmpeg (imageio-ffmpeg's wheel carries one); None on a venv without it."""
    try:
        import imageio_ffmpeg
    except ImportError:
        return None
    return imageio_ffmpeg.get_ffmpeg_exe()


def ffmpeg_streams(path, exe):
    """ffmpeg's own reading of the streams ('Stream #0:0...: Video: h264 ...'), kinds as probe's."""
    r = subprocess.run([exe, "-hide_banner", "-nostdin", "-i", path], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    kinds = []
    for line in r.stderr.splitlines():
        line = line.strip()
        if line.startswith("Stream #"):
            rest = line.split(": ", 2)
            if len(rest) >= 3:
                kinds.append(rest[1].strip().lower() + ":" + rest[2].split()[0].rstrip(","))
    return kinds


def cmd_census(a):
    names = sorted(n for n in os.listdir(VIDEOS) if not n.startswith("."))
    if a.vids:
        want = {v.strip() for v in open(a.vids, encoding="utf-8") if v.strip()}
        names = [n for n in names if n.split(".")[0] in want]
        missing = sorted(want - {n.split(".")[0] for n in names})
    else:
        missing = []
    exe = ffmpeg_exe() if a.ffmpeg else None
    if a.ffmpeg and not exe:
        sys.exit("--ffmpeg needs the audio venv (imageio-ffmpeg); see the header")
    rows, tally, disagree = [], {}, []
    for n in names:
        cont, kinds = probe(os.path.join(VIDEOS, n))
        has_audio = any(k.startswith("audio") for k in kinds)
        key = "%s %s" % (cont, "+".join(sorted({k.split(":")[0] if k.split(":")[0] in ("video", "audio") else k for k in kinds})) or "-")
        tally[key] = tally.get(key, 0) + 1
        row = dict(file=n, container=cont, kinds=kinds, audio=has_audio)
        if exe:
            fk = ffmpeg_streams(os.path.join(VIDEOS, n), exe)
            row["ffmpeg"] = fk
            if any(k.startswith("audio") for k in fk) != has_audio:
                disagree.append(n)
        rows.append(row)
    with_audio = [r["file"] for r in rows if r["audio"]]
    print("%d files%s" % (len(rows), (" (%d asked for are not cached)" % len(missing)) if missing else ""))
    for k in sorted(tally, key=lambda k: -tally[k]):
        print("  %5d  %s" % (tally[k], k))
    print("with an audio track: %d" % len(with_audio))
    if exe:
        print("ffmpeg agrees on every file: %s%s" % ("yes" if not disagree else "NO", ("" if not disagree else " " + ", ".join(disagree[:10]))))
    if a.json:
        import atomicio
        atomicio.write_json(a.json, dict(files=len(rows), tally=tally, with_audio=with_audio, missing=missing,
                                         ffmpeg=bool(exe), ffmpeg_disagrees=disagree, rows=rows), indent=1)
        print("wrote", a.json)
    return 0


# ------------------------------------------------------------------------------------------ freeze

def _read_manifest(spec):
    if os.path.exists(spec):
        data = open(spec, "rb").read()
    else:
        r = subprocess.run(["git", "-C", ROOT, "show", spec], capture_output=True)
        if r.returncode:
            sys.exit("cannot read the bench manifest %s: %s" % (spec, r.stderr.decode("utf-8", "replace").strip()))
        data = r.stdout
    return data, json.loads(data)


def _u(key):
    return int(hashlib.sha256((SALT + "\0" + key).encode("utf-8")).hexdigest()[:16], 16) / float(1 << 64)


def cmd_freeze(a):
    """The split, before any audio exists. Only bucket #6's TUNE charts are read: its validate and
    sealed charts stay unexposed, so a veto calibrated here can later sit inside #6's author."""
    if os.path.exists(SPLIT_V1) and not a.dry_run:
        sys.exit("%s exists and is never rewritten; a new freeze is a new version" % os.path.relpath(SPLIT_V1, ROOT))
    data, man = _read_manifest(a.manifest)
    tune = [c for c in man["charts"] if c.get("in_565") and c.get("split") == "tune"]
    # the unit is the song family: every chart of a family (and so every upload of it, and every
    # song file joined to it) lands on one side
    uploads = {}
    for c in tune:
        up = uploads.setdefault(c["vid"], dict(vid=c["vid"], charts=[], families=set()))
        up["charts"].append(dict(id=c["id"], chart=c["chart"], blob=c["blob"], tag=c["tag"], ssc_rel=c["ssc_rel"],
                                 band=c["band"], mix=c["mix"], block_sha=c["block_sha"]))
        up["families"].add(c["family"])
    # join families that share an upload (union-find), so no video straddles the split
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for up in uploads.values():
        fs = sorted(up["families"])
        for f in fs[1:]:
            parent[find(f)] = find(fs[0])
        find(fs[0])
    groups = {}
    for up in uploads.values():
        g = find(sorted(up["families"])[0])
        groups.setdefault(g, []).append(up)
    order = sorted(groups, key=lambda g: (_u(g), g))
    calib = set(order[:a.calib])
    songs = []
    for g in order:
        ups = sorted(groups[g], key=lambda up: (_u(g + "\0" + up["vid"]), up["vid"]))
        songs.append(dict(family=g, side="calib" if g in calib else "heldout", u=round(_u(g), 6),
                          primary=ups[0]["vid"],
                          uploads=[dict(vid=up["vid"], charts=up["charts"]) for up in ups]))
    out = dict(
        version="v1", salt=SALT, frozen_from=dict(spec=a.manifest, sha256=hashlib.sha256(data).hexdigest(),
                                                  bench_sha256=man.get("sha256"), bench_split_sha=man.get("split_sha"),
                                                  bench_version=man.get("version")),
        population="bucket #6's tune split (in_565, split == tune): %d charts on %d uploads, %d song families"
                   % (len(tune), len(uploads), len(groups)),
        rule="song families joined through shared uploads; u = sha256(salt NUL family); the %d lowest u are calib, "
             "the rest heldout; each family's primary upload is its lowest sha256(salt NUL family NUL vid)" % a.calib,
        gate=dict(bpm=GATE_BPM, phase_s=GATE_PHASE_S, share=GATE_SHARE, octave="folded into [%g, %g), compared at the "
                  "file's octave" % (FOLD_LO, FOLD_HI), unit="one primary upload per held-out family; a failure, an "
                  "abstain or a missing audio track scores zero; the denominator is fixed here"),
        counts=dict(families=len(groups), calib=sum(1 for s in songs if s["side"] == "calib"),
                    heldout=sum(1 for s in songs if s["side"] == "heldout"),
                    uploads_calib=sum(len(s["uploads"]) for s in songs if s["side"] == "calib"),
                    uploads_heldout=sum(len(s["uploads"]) for s in songs if s["side"] == "heldout")),
        songs=songs)
    body = json.dumps(out, sort_keys=True, ensure_ascii=False)
    out["sha256"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    print(out["population"])
    print("calib %(calib)d families (%(uploads_calib)d uploads), heldout %(heldout)d families (%(uploads_heldout)d uploads)"
          % out["counts"])
    print("split sha256", out["sha256"])
    if a.dry_run:
        return 0
    import atomicio
    os.makedirs(SPLIT_DIR, exist_ok=True)
    atomicio.write_json(SPLIT_V1, out, indent=1, ensure_ascii=False, sort_keys=True)
    print("wrote", os.path.relpath(SPLIT_V1, ROOT))
    return 0


def load_split():
    import atomicio
    s = atomicio.load_json(SPLIT_V1)
    if s is None:
        sys.exit("no frozen split: run freeze")
    sha = s.pop("sha256")
    if hashlib.sha256(json.dumps(s, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest() != sha:
        sys.exit("the frozen split does not match its own sha256")
    s["sha256"] = sha
    return s


# ------------------------------------------------------------------------------------------ oracle

def _pairs(text):
    out = []
    for part in (text or "").replace("\n", "").split(","):
        bits = part.strip().split("=")
        if len(bits) >= 2 and bits[0].strip():
            try:
                out.append((float(bits[0]), float(bits[1])))
            except ValueError:
                pass
    return sorted(out)


def file_tempo(text, tag, rows):
    """The file side of the comparison, from one block's own timing (SSC split timing: a block's
    tags win over the header's): seconds spent at each BPM between the first and the last note row,
    warps and negative BPMs taking none, stops and delays kept apart. The base BPM is the value that
    holds the most seconds; its share is of every second in the span."""
    import guards as G
    header, blocks = G.split_blocks(text)
    idx = G.block_index(text, tag)
    kv = dict(G._kv(header))
    kv.update(G._kv(blocks[idx]) if idx is not None else {})
    bpms = _pairs(kv.get("BPMS"))
    warps = [(b, n) for b, n in _pairs(kv.get("WARPS")) if n > 0]
    stops = [(b, s) for b, s in _pairs(kv.get("STOPS")) + _pairs(kv.get("DELAYS")) if s != 0]
    notes = [r for r in rows if any(ch in "12" for ch in r["line"])]
    b0, b1 = notes[0]["b"], notes[-1]["b"]
    t_span = notes[-1]["t"] - notes[0]["t"]

    def warped(a, b):
        return sum(max(0.0, min(b, w + n) - max(a, w)) for w, n in warps)
    secs = {}
    for i, (s, v) in enumerate(bpms):
        e = bpms[i + 1][0] if i + 1 < len(bpms) else float("inf")
        a, b = max(s, b0), min(e, b1)
        if b <= a or v <= 0:
            continue
        beats = (b - a) - warped(a, b)
        if beats > 0:
            secs[round(v, 3)] = secs.get(round(v, 3), 0.0) + beats * 60.0 / v
    stop_s = sum(x for b, x in stops if b0 <= b <= b1)
    total = sum(secs.values()) + stop_s
    base = max(secs, key=secs.get) if secs else 0.0
    return dict(base_bpm=base, base_share=round(secs.get(base, 0.0) / total, 4) if total else 0.0,
                bpm_values=len(secs), offset=float((kv.get("OFFSET") or "0").strip() or 0),
                stops=len([1 for b, x in stops if b0 <= b <= b1]), warps=len([1 for w, n in warps if b0 <= w <= b1]),
                span_s=round(t_span, 3), model_s=round(total, 3), model_off_s=round(total - t_span, 3),
                folded=fold(base) if base else 0.0)


def octave_err(est, file_bpm):
    """The estimate's distance from the file's base BPM at the file's own octave: the smallest
    |est * 2^k - file| over whole k. (Folding both into [100, 200) and subtracting breaks at the
    fold's edge: a 100.0 BPM file and a 199.98 estimate are one tempo.)"""
    best = float("inf")
    for k in range(-4, 5):
        best = min(best, abs(est * 2.0 ** k - file_bpm))
    return best


def fold(bpm):
    while bpm >= FOLD_HI:
        bpm /= 2.0
    while bpm < FOLD_LO:
        bpm *= 2.0
    return bpm


def cmd_oracle(a):
    """File-side values for one side of the split. Only calib is printed per upload; the held-out
    side is computed at grade time, never shown while the estimator is being tuned."""
    import extract_repair as E
    import tempfile
    s = load_split()
    side = [x for x in s["songs"] if x["side"] == a.side]
    out = []
    for song in side:
        for up in song["uploads"]:
            for c in up["charts"]:
                data = subprocess.run(["git", "-C", ROOT, "cat-file", "-p", c["blob"]], capture_output=True).stdout
                with tempfile.TemporaryDirectory() as td:
                    p = os.path.join(td, os.path.basename(c["ssc_rel"]))
                    open(p, "wb").write(data)
                    blk = E.load_block(p, c["tag"])
                if not blk or "error" in blk:
                    out.append(dict(vid=up["vid"], id=c["id"], chart=c["chart"], error=(blk or {}).get("error", "no block")))
                    continue
                ft = file_tempo(data.decode("utf-8", "replace"), c["tag"], blk["rows"])
                out.append(dict(vid=up["vid"], id=c["id"], chart=c["chart"], family=song["family"],
                                primary=up["vid"] == song["primary"], **ft))
    if a.side == "calib":
        for r in out:
            if "error" in r:
                print("%-12s %-40s ERROR %s" % (r["vid"], r["chart"][:40], r["error"]))
            else:
                print("%-12s %-40s base %8.3f  share %.3f  values %2d  stops %2d  warps %2d  offset %+.3f  model-span %+.3f%s"
                      % (r["vid"], r["chart"][:40], r["base_bpm"], r["base_share"], r["bpm_values"], r["stops"], r["warps"],
                         r["offset"], r["model_off_s"], "  *" if r["primary"] else ""))
    ok = [r for r in out if "error" not in r]
    print("%s: %d charts, %d with an error; base share >= 0.95 on %d, >= 0.80 on %d; single BPM value on %d"
          % (a.side, len(out), len(out) - len(ok), sum(r["base_share"] >= 0.95 for r in ok),
             sum(r["base_share"] >= 0.80 for r in ok), sum(r["bpm_values"] == 1 for r in ok)))
    if a.json:
        import atomicio
        atomicio.write_json(a.json, dict(split_sha256=s["sha256"], side=a.side, rows=out), indent=1, ensure_ascii=False)
        print("wrote", a.json)
    return 0


# ------------------------------------------------------------------------------------------ estimate

SR = 22050
HOP = 64            # 2.9 ms at 22,050 Hz
NFFT = 1024


class NoAudio(Exception):
    pass


def decode(path, sr=SR, start=None, end=None):
    """Mono float32 samples with sample 0 at the container's time 0 (aresample first_pts=0 pads a
    late-starting stream with silence), optionally cut to [start, end) seconds of that timeline."""
    import numpy as np
    exe = ffmpeg_exe()
    if not exe:
        raise RuntimeError("no decoder: run this on the audio venv (see the header)")
    cmd = [exe, "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(sr),
           "-af", "aresample=first_pts=0", "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:
        msg = r.stderr.decode("utf-8", "replace").strip()
        if "matches no streams" in msg or "does not contain any stream" in msg:
            raise NoAudio(os.path.basename(path) + ": no audio stream")
        raise RuntimeError("ffmpeg failed on %s: %s" % (path, msg[-300:]))
    x = np.frombuffer(r.stdout, dtype="<f4").astype(np.float32)
    if start is not None or end is not None:
        a = int(round((start or 0.0) * sr))
        b = len(x) if end is None else int(round(end * sr))
        x = x[a:b]
    return x


def onset_envelope(x, sr=SR, hop=HOP, nfft=NFFT):
    """Log-magnitude spectral flux, half-wave rectified and summed over bins, then its slow trend
    taken out. Frame k is centred on sample k*hop, so its time is k*hop/sr."""
    import numpy as np
    pad = nfft // 2
    xp = np.concatenate([np.zeros(pad, np.float32), x, np.zeros(pad, np.float32)])
    nfr = 1 + (len(xp) - nfft) // hop
    win = np.hanning(nfft).astype(np.float32)
    env = np.zeros(nfr, np.float32)
    prev = None
    chunk = 4096
    for s in range(0, nfr, chunk):
        idx = np.arange(s, min(nfr, s + chunk))
        fr = np.lib.stride_tricks.as_strided(xp[idx[0] * hop:], shape=(len(idx), nfft),
                                             strides=(xp.strides[0] * hop, xp.strides[0]))
        mag = np.log1p(1000.0 * np.abs(np.fft.rfft(fr * win, axis=1))).astype(np.float32)
        d = np.diff(np.vstack([mag[:1] if prev is None else prev[None, :], mag]), axis=0)
        env[idx] = np.maximum(d, 0.0).sum(axis=1)
        prev = mag[-1]
    env[0] = 0.0
    w = max(1, int(round(0.5 * sr / hop)))
    trend = np.convolve(env, np.ones(w, np.float32) / w, mode="same")
    return np.maximum(env - trend, 0.0)


def _coef(env, t, f):
    """sum env * exp(-2 pi i f t), for each frequency in f."""
    import numpy as np
    f = np.atleast_1d(np.asarray(f, float))
    out = np.empty(len(f), complex)
    for i in range(0, len(f), 64):
        out[i:i + 64] = np.exp(-2j * np.pi * np.outer(f[i:i + 64], t)) @ env
    return out


def tempo_phase(env, sr=SR, hop=HOP, lo=60.0, hi=300.0):
    """(folded bpm, candidates, phase t0, confidence, quarters) from an onset envelope.

    The beat is the onset envelope's strongest periodicity: its Fourier magnitude at f = bpm/60,
    with the second and fourth harmonics added so a hi-hat's eighths back their beat rather than
    compete with it. Coarse on a zero-padded FFT, then refined by direct evaluation. The phase is
    where the folded envelope is densest, from its first four circular harmonics at that period."""
    import numpy as np
    dt = hop / float(sr)
    t = np.arange(len(env)) * dt
    e = env - env.mean()
    npad = 1 << int(np.ceil(np.log2(max(len(e), int(1200.0 / dt)))))
    spec = np.abs(np.fft.rfft(e, npad))
    freqs = np.fft.rfftfreq(npad, dt)
    bpm = freqs * 60.0

    def mag_at(b):
        return np.interp(b / 60.0, freqs, spec)
    grid = np.arange(lo, hi, 0.01)
    score = mag_at(grid) + 0.5 * mag_at(2 * grid) + 0.25 * mag_at(4 * grid)
    order = np.argsort(-score)
    cands = []
    for i in order:
        b = float(grid[i])
        if all(abs(b - c) > 1.0 for c, _ in cands):
            cands.append((b, float(score[i])))
        if len(cands) == 6:
            break
    # folded, the candidates merge: an octave pair is one tempo
    folded = {}
    for b, sc in cands:
        k = round(fold(b), 1)
        hit = next((x for x in folded if abs(x - k) <= 0.3), None)
        folded[hit if hit is not None else k] = folded.get(hit if hit is not None else k, 0.0) + sc
    fb0 = max(folded, key=folded.get)
    # refine at the folded tempo: maximise the harmonic magnitude by direct evaluation
    fine = np.arange(fb0 - 0.3, fb0 + 0.3, 0.002)
    fm = (np.abs(_coef(e, t, fine / 60.0)) + 0.5 * np.abs(_coef(e, t, 2 * fine / 60.0))
          + 0.25 * np.abs(_coef(e, t, 4 * fine / 60.0)))
    j = int(np.argmax(fm))
    if 0 < j < len(fine) - 1:
        y0, y1, y2 = fm[j - 1], fm[j], fm[j + 1]
        den = y0 - 2 * y1 + y2
        fb = float(fine[j] + (0.5 * (y0 - y2) / den * 0.002 if den else 0.0))
    else:
        fb = float(fine[j])
    period = 60.0 / fb

    def phase(sel):
        if not sel.any():
            return float("nan")
        ph = np.linspace(0, period, 2000, endpoint=False)
        dens = np.zeros_like(ph)
        for h in (1, 2, 3, 4):
            c = _coef(e[sel], t[sel], [h / period])[0]
            dens += (1.0 / h) * np.real(c * np.exp(2j * np.pi * h * ph / period))
        return float(ph[int(np.argmax(dens))])
    t0 = phase(np.ones(len(e), bool))
    q = []
    for k in range(4):
        sel = (t >= t[-1] * k / 4) & (t < t[-1] * (k + 1) / 4)
        p = phase(sel)
        d = (p - t0 + period / 2) % period - period / 2
        q.append(round(d, 4))
    base = np.median(score)
    conf = float(max(folded.values()) / (sum(folded.values()) or 1.0))
    return dict(bpm=round(fb, 4), period=round(period, 6), t0=round(t0, 4), confidence=round(conf, 3),
                peak_over_median=round(float(score[order[0]] / base), 2) if base > 0 else 0.0,
                candidates=[(round(b, 2), round(s, 1)) for b, s in cands], quarter_phase_drift=q)


def estimate(path, start=None, end=None):
    x = decode(path, start=start, end=end)
    env = onset_envelope(x)
    r = tempo_phase(env)
    r["t0"] = round(r["t0"] + (start or 0.0), 4)       # back on the media's own timeline
    r["seconds"] = round(len(x) / SR, 2)
    return r


AUDIO_DIR = os.path.join(ROOT, "work", "audio")


def media_path(media):
    """A path as given, or a video id: its fetched audio under work/audio/ first (the cached
    uploads in videos/ are video-only), then its cached video."""
    if os.path.exists(media):
        return media
    for d in (AUDIO_DIR, VIDEOS):
        if os.path.isdir(d):
            for n in sorted(os.listdir(d)):
                if n.rsplit(".", 1)[0] == media:
                    return os.path.join(d, n)
    sys.exit("no such file or cached id: %s" % media)


def cmd_estimate(a):
    if not ffmpeg_exe():
        sys.exit("estimate needs an audio decoder: run it on the audio venv (see the header)")
    try:
        r = estimate(media_path(a.media), a.start, a.end)
    except NoAudio as ex:
        print("NO_AUDIO", ex)
        print("VERDICT: NO_AUDIO")
        return 3
    print(json.dumps(r))
    if a.json:
        import atomicio
        atomicio.write_json(a.json, dict(media=a.media, start=a.start, end=a.end, **r), indent=1)
    return 0


# ------------------------------------------------------------------------------------------ drill

def _synth(bpm, t0, seconds, sr, seed):
    """A drum-and-bass loop on a known grid: kick on every beat (skipped now and then), snare on
    two and four, hats on the eighths (off-beats louder than on-beats), a bass on the beat with a
    syncopated push every other bar, and noise. What a song is not: it has no fills, no tempo
    change and no intro, so a pass here says the plumbing works, never that songs will."""
    import numpy as np
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    x = np.zeros(n, np.float64)
    P = 60.0 / bpm

    def hit(at, dur, fn, amp):
        a = int(round(at * sr))
        if a < 0 or a >= n:
            return
        m = min(n - a, int(dur * sr))
        tt = np.arange(m) / sr
        x[a:a + m] += amp * fn(tt)
    k = 0
    while t0 + k * P < seconds:
        tb = t0 + k * P
        if rng.random() > 0.1:
            hit(tb, 0.25, lambda tt: np.sin(2 * np.pi * (50 + 80 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 12), 0.9)
        if k % 2 == 1:
            hit(tb, 0.18, lambda tt: rng.standard_normal(len(tt)) * np.exp(-tt * 20), 0.5)
        for h, amp in ((0.0, 0.12), (0.5, 0.2)):
            hit(tb + h * P, 0.05, lambda tt: rng.standard_normal(len(tt)) * np.exp(-tt * 80), amp)
        f0 = 55.0 * 2 ** (rng.integers(0, 7) / 12.0)
        hit(tb, P * 0.9, lambda tt: np.sin(2 * np.pi * f0 * tt) * np.exp(-tt * 3), 0.3)
        if k % 8 == 6:
            hit(tb + 0.75 * P, P * 0.5, lambda tt: np.sin(2 * np.pi * f0 * 1.5 * tt) * np.exp(-tt * 6), 0.35)
        k += 1
    x += 0.02 * rng.standard_normal(n)
    return (x / np.max(np.abs(x)) * 0.8).astype(np.float32)


def cmd_drill(a):
    import numpy as np
    import tempfile
    exe = ffmpeg_exe()
    if not exe:
        sys.exit("drill needs the audio venv (imageio-ffmpeg)")
    cases = [(128.0, 0.137), (150.0, 1.003), (172.5, 0.4), (95.0, 0.25), (200.25, 0.61), (240.0, 0.05), (137.8, 2.2)]
    out, ok = [], 0
    with tempfile.TemporaryDirectory(dir=a.dir) as td:
        for i, (bpm, t0) in enumerate(cases):
            sr = 44100
            x = _synth(bpm, t0, 95.0, sr, seed=1000 + i)
            wav = os.path.join(td, "c%d.f32" % i)
            x.tofile(wav)
            m4a = os.path.join(td, "c%d.m4a" % i)
            r = subprocess.run([exe, "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", wav,
                                "-c:a", "aac", "-b:a", "128k", m4a], capture_output=True)
            if r.returncode:
                sys.exit("encode failed: " + r.stderr.decode("utf-8", "replace")[-300:])
            est = estimate(m4a)
            P = 60.0 / bpm
            b_err = octave_err(est["bpm"], bpm)
            # the phase at the file's period (an octave-folded grid shares every file beat)
            ph_err = ((est["t0"] - t0 + P / 2) % P) - P / 2
            out.append(dict(bpm=bpm, t0=t0, est_bpm=est["bpm"], bpm_err=round(b_err, 4),
                            phase_err_ms=round(ph_err * 1000, 2), est=est))
        # A flux peak leads the attack it answers by a fixed amount of the window's geometry, and a
        # real upload adds its own A/V and render latency: the calibration fits ONE constant on the
        # calib songs for all of that. So the drill scores what that constant cannot absorb: each
        # case's phase error about the drill's own median.
        const = sorted(r["phase_err_ms"] for r in out)[len(out) // 2]
        for r in out:
            r["about_constant_ms"] = round(r["phase_err_ms"] - const, 2)
            r["passed"] = r["bpm_err"] <= GATE_BPM and abs(r["about_constant_ms"]) <= GATE_PHASE_S * 1000
            ok += r["passed"]
            print("synthetic %7.2f bpm, first beat %.3f s: estimate %8.3f folded (err %.4f at the file's octave), "
                  "phase err %+6.2f ms, %+5.2f about the constant  %s"
                  % (r["bpm"], r["t0"], r["est_bpm"], r["bpm_err"], r["phase_err_ms"], r["about_constant_ms"],
                     "PASS" if r["passed"] else "FAIL"))
        print("the method's own phase constant on this drill: %+.2f ms" % const)
        # the other half of the plumbing: a real cached upload, which carries no audio track
        vids = sorted(n for n in os.listdir(VIDEOS) if n.endswith(".mp4"))
        if vids:
            try:
                decode(os.path.join(VIDEOS, vids[0]), end=1.0)
                print("real upload %s: decoded audio (unexpected: the census says none carry any)" % vids[0])
            except NoAudio as ex:
                print("real upload: NO_AUDIO (%s)" % ex)
    print("synthetic drill: %d of %d within %.1f BPM and %d ms (plumbing only; synthetic numbers never grade the gate)"
          % (ok, len(cases), GATE_BPM, GATE_PHASE_S * 1000))
    if a.json:
        import atomicio
        atomicio.write_json(a.json, dict(cases=out, passed=ok, constant_ms=const), indent=1)
    return 0 if ok == len(cases) else 1


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("census")
    c.add_argument("--vids")
    c.add_argument("--ffmpeg", action="store_true")
    c.add_argument("--json")
    f = sub.add_parser("freeze")
    f.add_argument("--manifest", default=DEFAULT_MANIFEST)
    f.add_argument("--calib", type=int, default=20)
    f.add_argument("--dry-run", action="store_true")
    o = sub.add_parser("oracle")
    o.add_argument("--side", default="calib", choices=["calib"])
    o.add_argument("--json")
    e = sub.add_parser("estimate")
    e.add_argument("media")
    e.add_argument("--from", dest="start", type=float)
    e.add_argument("--to", dest="end", type=float)
    e.add_argument("--json")
    d = sub.add_parser("drill")
    d.add_argument("--dir")
    d.add_argument("--json")
    a = p.parse_args(argv)
    return dict(census=cmd_census, freeze=cmd_freeze, oracle=cmd_oracle, estimate=cmd_estimate, drill=cmd_drill)[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
