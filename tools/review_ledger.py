# The review ledger: what was registered, released, answered and scored in a blind review, in an
# order nobody can rewrite afterwards.
#
# A calibration is only worth something if its labels existed before anyone looked. So every step
# of a blind review is a row here, and every row carries the sha256 of the row before it: a label
# file is REGISTERED (its hash) before a single packet is RELEASED to a reader, the readers'
# ANSWERS are recorded as they came back, and a SCORE row names the answers and the key it was
# computed from. Rewrite or drop an earlier row and every later row's `prev` stops matching, which
# `verify` reports; `append` refuses to write past a broken chain. The file is only ever opened for
# appending, under a lock, one line per row.
#
# Verdicts go only here. Nothing reads a ledger row as a training label for a template, an atlas
# or a threshold (bucket #8's first guard) - the ledger is the record of what readers said, not a
# source of truth about the footage.
#
#   python -X utf8 -B tools/review_ledger.py append <kind> --batch B [--file F ...] [--data JSON]
#   python -X utf8 -B tools/review_ledger.py verify
#   python -X utf8 -B tools/review_ledger.py check        (every file the ledger names, re-hashed)
#   python -X utf8 -B tools/review_ledger.py show [--batch B]
#
# Kinds: register (a label key, a split or a rules stamp, before release or grading), release (the
# packets handed out), answers (what the readers returned), score (a scoring run's report), look (a
# held-out split looked at, review_split.look), void (a batch or packet set aside, with why), note.
# `--file` records each file's path relative to the repository, its size and its sha256 - the bytes
# on disk - and, for a text file holding CRLF line ends, `sha256_lf`: the same bytes with every CRLF
# read as LF, which is what git commits under core.autocrlf. A file the ledger names that is later
# committed therefore verifies from a checkout made with either setting (`check`). The ledger lives
# at work/review-ledger.jsonl unless PSF_REVIEW_LEDGER names another file.
import argparse
import collections
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KINDS = ("register", "release", "answers", "score", "look", "void", "note")
GENESIS = "0" * 64


def ledger_path():
    return os.environ.get("PSF_REVIEW_LEDGER") or os.path.join(ROOT, "work", "review-ledger.jsonl")


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sha_lf(p):
    """sha256 of a text file's bytes with CRLF read as LF - the blob git stores under core.autocrlf -
    or None when the file is binary (a NUL in its first 8000 bytes, git's own test) or holds no CRLF
    (then sha256 already is that blob)."""
    with open(p, "rb") as f:
        b = f.read()
    if b"\0" in b[:8000] or b"\r\n" not in b:
        return None
    return sha_bytes(b.replace(b"\r\n", b"\n"))


def file_record(f):
    r = dict(path=rel(f), sha256=sha_file(f), bytes=os.path.getsize(f))
    lf = sha_lf(f)
    if lf:
        r["sha256_lf"] = lf
    return r


def rel(p):
    """The path relative to the repository (work/ through its junction), in its own case: a video id
    is case-sensitive even where the file system is not."""
    real = os.path.realpath(p)
    for base in (os.path.realpath(os.path.join(ROOT, "work")), os.path.realpath(ROOT)):
        if os.path.normcase(real).startswith(os.path.normcase(base) + os.sep):
            head = "work/" if base.endswith(os.sep + "work") or os.path.basename(base) == "work" else ""
            return head + real[len(base) + 1:].replace(os.sep, "/")
    return p.replace(os.sep, "/")


def read_rows(path=None):
    """(rows, problems): every row and every break in the chain, in file order."""
    path = path or ledger_path()
    if not os.path.exists(path):
        return [], []
    rows, problems, prev = [], [], GENESIS
    with open(path, "rb") as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                problems.append("line %d is empty" % i)
                continue
            try:
                row = json.loads(line)
            except ValueError:
                problems.append("line %d does not parse" % i)
                prev = sha_bytes(line.rstrip(b"\r\n"))
                continue
            if row.get("prev") != prev:
                problems.append("line %d (seq %s): prev %s, expected %s" % (i, row.get("seq"), str(row.get("prev"))[:12], prev[:12]))
            body = dict(row)
            own = body.pop("sha", None)
            if own != sha_bytes(canon(body)):
                problems.append("line %d (seq %s): its own sha does not match its content" % (i, row.get("seq")))
            if row.get("seq") != len(rows) + 1:
                problems.append("line %d: seq %s, expected %d" % (i, row.get("seq"), len(rows) + 1))
            rows.append(row)
            prev = sha_bytes(line.rstrip(b"\r\n"))
    return rows, problems


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


class _Lock:
    """An exclusive lock file beside the ledger (O_EXCL); a lock whose pid is gone is taken over."""

    def __init__(self, path, timeout=60.0):
        self.p, self.timeout = path + ".lock", timeout

    def __enter__(self):
        t0 = time.time()
        while True:
            try:
                fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    pid = int(open(self.p).read().strip() or 0)
                except (OSError, ValueError):
                    pid = 0
                if pid and not _alive(pid):
                    try:
                        os.remove(self.p)
                    except OSError:
                        pass
                    continue
                if time.time() - t0 > self.timeout:
                    raise SystemExit("review ledger lock %s held by pid %s" % (self.p, pid))
                time.sleep(0.2)

    def __exit__(self, *a):
        try:
            os.remove(self.p)
        except OSError:
            pass


def _alive(pid):
    import ctypes
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid) if os.name == "nt" else None
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    if not h:
        return False
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(h)
    return code.value == 259


def append(kind, batch, files=(), data=None, path=None):
    """Append one row; refuses on an unknown kind, a missing file or a broken chain."""
    if kind not in KINDS:
        raise SystemExit("unknown kind %r (one of %s)" % (kind, ", ".join(KINDS)))
    path = path or ledger_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    recs = []
    for f in files:
        if not os.path.isfile(f):
            raise SystemExit("no such file: %s" % f)
        recs.append(file_record(f))
    with _Lock(path):
        rows, problems = read_rows(path)
        if problems:
            raise SystemExit("the review ledger's chain is broken; nothing appended:\n  " + "\n  ".join(problems))
        prev = GENESIS
        if rows:
            with open(path, "rb") as f:
                last = f.read().rstrip(b"\r\n").split(b"\n")[-1]
            prev = sha_bytes(last.rstrip(b"\r"))
        body = dict(seq=len(rows) + 1, time=time.strftime("%Y-%m-%dT%H:%M:%S%z"), kind=kind, batch=batch,
                    files=recs, data=data if data is not None else {}, prev=prev)
        body["sha"] = sha_bytes(canon(body))
        line = canon(body) + b"\n"
        with open(path, "ab") as f:
            f.write(line)
            f.flush()
            os.fsync(f.fileno())
    return body


def check(path=None):
    """Every file a row names, re-hashed: [(seq, path, state)], state one of MATCH (the bytes recorded),
    MATCH-LF (the same text, its line ends read as LF - a checkout under the other autocrlf setting),
    MATCH-ALIAS (a later note row's `aliases` names these bytes for that seq and path, as for a row
    written before sha256_lf existed), SUPERSEDED (a later row names the same path; only the latest
    must match), CHANGED or MISSING."""
    rows, _ = read_rows(path)
    alias = collections.defaultdict(set)
    for r in rows:
        for a in (r.get("data") or {}).get("aliases") or []:
            alias[(a["seq"], a["path"])].add(a["sha256"])
    last = {}
    for r in rows:
        for f in r["files"]:
            last[f["path"]] = r["seq"]
    out = []
    for r in rows:
        for f in r["files"]:
            p = os.path.join(ROOT, *f["path"].split("/"))
            if last[f["path"]] != r["seq"]:
                out.append((r["seq"], f["path"], "SUPERSEDED"))
                continue
            if not os.path.isfile(p):
                out.append((r["seq"], f["path"], "MISSING"))
                continue
            raw = sha_file(p)
            with open(p, "rb") as fh:
                b = fh.read()
            lf = sha_bytes(b.replace(b"\r\n", b"\n")) if b"\0" not in b[:8000] else raw
            crlf = sha_bytes(b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")) if b"\0" not in b[:8000] else raw
            rec = {f["sha256"], f.get("sha256_lf")} - {None}
            if raw == f["sha256"]:
                st = "MATCH"
            elif rec & {lf, crlf}:
                st = "MATCH-LF"
            elif alias.get((r["seq"], f["path"]), set()) & {raw, lf}:
                st = "MATCH-ALIAS"
            else:
                st = "CHANGED"
            out.append((r["seq"], f["path"], st))
    return out


def find(kind=None, batch=None, path=None):
    rows, _ = read_rows(path)
    return [r for r in rows if (kind is None or r["kind"] == kind) and (batch is None or r["batch"] == batch)]


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("append")
    a.add_argument("kind")
    a.add_argument("--batch", required=True)
    a.add_argument("--file", action="append", default=[])
    a.add_argument("--data")
    sub.add_parser("verify")
    sub.add_parser("check")
    s = sub.add_parser("show")
    s.add_argument("--batch")
    args = ap.parse_args()
    if args.cmd == "append":
        row = append(args.kind, args.batch, args.file, json.loads(args.data) if args.data else None)
        print("seq %d %s %s sha %s" % (row["seq"], row["kind"], row["batch"], row["sha"][:12]))
        return 0
    if args.cmd == "check":
        res = check()
        bad = [x for x in res if x[2] in ("CHANGED", "MISSING")]
        for seq, p, st in res:
            if st != "MATCH":
                print("  seq %-4d %-12s %s" % (seq, st, p))
        print("%d files named: %s" % (len(res), ", ".join("%s %d" % (k, v) for k, v in
                                                          sorted(collections.Counter(x[2] for x in res).items()))))
        return 1 if bad else 0
    rows, problems = read_rows()
    if args.cmd == "verify":
        print("%s: %d rows, %s" % (ledger_path(), len(rows), "chain intact" if not problems else "BROKEN"))
        for p in problems:
            print("  " + p)
        return 0 if not problems else 1
    for r in rows:
        if args.batch and r["batch"] != args.batch:
            continue
        print("%4d %s %-8s %-10s %s %s" % (r["seq"], r["time"], r["kind"], r["batch"],
                                           " ".join("%s@%s" % (f["path"], f["sha256"][:12]) for f in r["files"]),
                                           json.dumps(r["data"], sort_keys=True)[:200]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
