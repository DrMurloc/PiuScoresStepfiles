# The held-out split a flags loop is judged on: tune / validate / sealed, frozen and hashed before
# any baseline is recorded against it.
#
# Bucket #8's flags are tuned against known extraction errors, and a known error is only a fair test
# of a rule nobody fitted to it. So before a rule is revised, the charts it may be measured on are
# split three ways and the split is frozen: `tune` is where rules are looked at and revised,
# `validate` is looked at a capped number of times (each look a row in the review ledger), and
# `sealed` is opened once, at the stop. The split is grouped - charts joined by title family, by
# video and by song file are one group, so no song and no video is on two sides - and every chart
# anybody has already looked at is tune-only: a chart named in the docs or the code (on main or on
# any local branch, as committed), in a commit message, in the loop plan or the orchestrator's
# records at the top of work/, in a top-level work/ file's name, or in a calibration key; a chart on
# a video that carries a named chart, or whose video id is named; and every chart in a group with
# one of those. Those groups are pinned to tune; the rest are dealt tune / validate / sealed in
# equal thirds, stratum by stratum (the footage skin), in the order sha256(salt, group) gives.
#
# The population is the one flags recall is measured on: charts PROTECTED at the import, exact, their
# file untouched since (a23cee5..), outside the oracle-conflict, quarantine and owner-revisit lists,
# with an extraction from the extraction loop's first run. A chart outside it is not held out by
# anything and counts as tune wherever it is used (the D27 among them).
#
#   python -X utf8 -B tools/review_split.py freeze [--name flags-1] [--dry-run]
#   python -X utf8 -B tools/review_split.py check  [--name flags-1]    (exit 1: a held-out chart named since)
#   python -X utf8 -B tools/review_split.py show   [--name flags-1]
#   python -X utf8 -B tools/review_split.py of <chart> ... [--name flags-1]
#   python -X utf8 -B tools/review_split.py register-rules [--name flags-1] [--revision N] [--note TEXT]
#   python -X utf8 -B tools/review_split.py drop --group G [--group G ...] [--name flags-1]
#
# A held-out chart named after the freeze has been looked at. Before the split's first look a new
# version would repair that, but a re-deal also sends a third of the held-out charts to tune; after
# a look it cannot (every chart it showed is used). So a leak is VOIDED instead: `drop` writes a
# ledger `void` row naming the split and the leaked groups by id, and every held-out grade leaves
# those groups out from then on. Only a group the scan names now can be voided (a drop picked after
# a result would be a choice, not a leak), and `look` re-runs the scan and refuses while a group of
# the side it looks at is named and not voided.
#
# `freeze` writes sources/review-split-<name>-v<N>.json (the split and the scan that pinned each tune
# chart, its own sha256 inside) and registers it in the review ledger; a frozen split is never
# rewritten - a changed one is the next version, and says what it supersedes. A new version can never
# turn a chart already used into a held-out one: every chart that was tune in an earlier version
# (rules are revised on tune, so it is in-sample for good) and every chart held out (validate or
# sealed) in an earlier version that has had a look is pinned to tune in the new one, and freeze
# refuses if the deal leaves one out. So after a look, a new version holds out only charts no earlier
# version showed - in practice, charts new to the population. `check` re-runs the scan over today's
# text and names every validate or sealed chart it now finds (a leak: the chart is spent, and the next
# version must move it). `register-rules` records the flags rules' stamp (flags.rules_stamp: the
# rules' code AND the values of the constants they read) from committed code only: a held-out look
# (review_packet.py recall --look) grades only a stamp registered before it, and each split has a cap
# on looks - validate LOOK_CAP["validate"], sealed once.
import argparse
import collections
import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atomicio            # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMPORT = "a23cee5"
SPLITS = ("tune", "validate", "sealed")
LOOK_CAP = {"validate": 4, "sealed": 1}     # a baseline and three revisions (the bucket's stop); sealed at the stop
PHRASE_CHARS = 120                          # a title's level token counts within this many characters
PHRASE_STOPS = (". ", "; ", "\n\n")         # and before a sentence, clause or paragraph ends
LEVEL = re.compile(r"^(?:[SD]P?|C|CO-OP)\d+$")
D27_CHART, D27_VID = "L (PIU Edit) D27", "st6xLWHcnGA"


def split_path(name, version):
    return os.path.join(ROOT, "sources", "review-split-%s-v%d.json" % (name, version))


def versions(name):
    d = os.path.join(ROOT, "sources")
    pre, out = "review-split-%s-v" % name, []
    for f in os.listdir(d):
        if f.startswith(pre) and f.endswith(".json") and f[len(pre):-5].isdigit():
            out.append(int(f[len(pre):-5]))
    return sorted(out)


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def body_sha(obj):
    body = dict(obj)
    body.pop("sha256", None)
    return hashlib.sha256(canon(body)).hexdigest()


def load(name="flags-1", version=None):
    """The newest frozen split (or `version`), checked against the sha256 it records; None if none."""
    vs = versions(name)
    if not vs:
        return None
    v = version or vs[-1]
    obj = json.load(open(split_path(name, v), encoding="utf-8"))
    if body_sha(obj) != obj.get("sha256"):
        raise SystemExit("%s does not hash to the sha256 it records: edited after the freeze" % split_path(name, v))
    return obj


def split_of(obj, chart):
    """'tune', 'validate' or 'sealed'; a chart outside the population is tune (nothing holds it out)."""
    c = obj["charts"].get(chart)
    return c["split"] if c else "tune"


def h(*parts):
    return hashlib.sha256("\x00".join(str(p) for p in parts).encode("utf-8")).hexdigest()


def family_of(chart):
    """The title family: the title without its level token, its SHORT CUT / FULL SONG / REMIX and PIU
    Edit markers, folded to ASCII, cut to its first two words - so a song, its cuts and its sequels
    are one family. Coarse on purpose: too wide only makes the split coarser, too narrow leaks a song."""
    title = chart.rsplit(" ", 1)[0]
    t = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"-\s*(short cut|full song|remix)\s*-", " ", t)
    t = re.sub(r"\(\s*piu edit\s*\)", " ", t)
    toks = re.findall(r"[a-z0-9]+", t)
    return " ".join(toks[:2]) if toks else title.lower()


def title_level(chart):
    parts = chart.rsplit(" ", 1)
    if len(parts) == 2 and LEVEL.match(parts[1]):
        return parts[0], parts[1]
    return chart, None


def title_variants(title):
    """The spellings a title is written in: as the corpus has it, without its simfile backslash
    escapes, and without a '- FULL SONG -' / '- SHORT CUT -' / '- REMIX -' marker."""
    out = {title, title.replace("\\", "")}
    bare = re.sub(r"\s*-\s*(FULL SONG|SHORT CUT|REMIX)\s*-\s*$", "", title, flags=re.I).strip()
    out |= {bare, bare.replace("\\", "")}
    return {v for v in out if v}


# ---------------------------------------------------------------- the population

def population():
    """The untouched exact charts flags recall is measured on (see the header), with their strata."""
    import corpus_map
    g = json.load(open(os.path.join(ROOT, "sources", "corpus-grade.json"), encoding="utf-8"))
    r1 = {x["chart"]: x for x in json.load(open(os.path.join(ROOT, "sources", "extract-loop-2026-09-22.json"),
                                                 encoding="utf-8"))["charts"]}
    touched = set(subprocess.run(["git", "-C", ROOT, "log", "--format=", "--name-only", IMPORT + "..HEAD", "--", "simfiles"],
                                 capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n")) - {""}
    excl = set()
    for f in ("oracle-conflict.json", "quarantine.json", "owner-revisit.json"):
        p = os.path.join(ROOT, "sources", f)
        if os.path.exists(p):
            excl |= set(json.dumps(json.load(open(p, encoding="utf-8"))).split('"'))
    cert = corpus_map.certification()
    out = {}
    for c in g["charts"]:
        if not (c["tier"] == "PROTECTED" and c.get("protected_by") == "import" and c["exact"]):
            continue
        if "simfiles/" + c["ssc_rel"] in touched or c["chart"] in excl or c["chart"].startswith("L (PIU Edit)"):
            continue
        x = r1.get(c["chart"])
        if not x or not x.get("extraction"):
            continue
        e = cert.get(c["vid"], {}) or {}
        sd = e.get(c["side"]) or {}
        other = e.get("2p" if c["side"] == "1p" else "1p") or {}
        out[c["chart"]] = dict(vid=c["vid"], side=c["side"], ssc_rel=c["ssc_rel"], key=c["key"],
                               skin=e.get("skin") or "unknown", era=c["ssc_rel"].split("/")[0],
                               band="C" if not other.get("judged") else ("L" if c["side"] == "1p" else "R"),
                               fc=all(str(sd.get(k, "")).strip("0") == "" for k in ("miss", "bad", "good")),
                               extraction=dict(recall=x["extraction"]["recall"], precision=x["extraction"]["precision"]),
                               family=family_of(c["chart"]))
    corpus = {c["chart"]: c["vid"] for c in g["charts"] if c.get("vid")}
    return out, corpus


# ---------------------------------------------------------------- what has been looked at

def git(*args, inp=None):
    return subprocess.run(["git", "-C", ROOT] + list(args), input=inp, capture_output=True, check=True).stdout


def tracked_texts():
    """{source: text}: every docs/code file (any *.md outside simfiles/ and snapshots/, and tools/**/*.py)
    at the tip of every local branch, each distinct blob once; and every commit message on them."""
    heads = git("for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads/").decode().split("\n")
    heads = [l.split() for l in heads if l.strip()]
    blobs = collections.OrderedDict()
    for ref, sha in heads:
        for line in git("ls-tree", "-r", "--full-tree", sha).decode("utf-8", "replace").split("\n"):
            if not line.strip():
                continue
            meta, path = line.split("\t", 1)
            _, kind, bsha = meta.split()
            if kind != "blob" or path.startswith(("simfiles/", "snapshots/")):
                continue
            if path.endswith(".md") or (path.startswith("tools/") and path.endswith(".py")):
                blobs.setdefault(bsha, "%s:%s" % (ref, path))
    out = collections.OrderedDict()
    if blobs:
        raw = git("cat-file", "--batch", inp=("\n".join(blobs) + "\n").encode())
        i = 0
        for bsha, src in blobs.items():
            nl = raw.index(b"\n", i)
            size = int(raw[i:nl].split()[2])
            out[src] = raw[nl + 1:nl + 1 + size].decode("utf-8", "replace")
            i = nl + 1 + size + 1
    msgs = git("log", "--branches", "--format=%H%n%B%x00").decode("utf-8", "replace")
    out["commit messages (every local branch)"] = msgs
    return out, dict((r, s) for r, s in heads)


def _strings(o, acc):
    if isinstance(o, str):
        acc.append(o)
    elif isinstance(o, dict):
        for k, v in o.items():
            acc.append(k)
            _strings(v, acc)
    elif isinstance(o, list):
        for v in o:
            _strings(v, acc)
    return acc


def work_texts():
    """{source: text}: the loop plan and the orchestrator's records at the top of work/ (*.txt, *.md,
    *.full.json decoded to their strings), and the names of every top-level work/ file."""
    w = os.path.join(ROOT, "work")
    out, names = collections.OrderedDict(), []
    for f in sorted(os.listdir(w)):
        p = os.path.join(w, f)
        if not os.path.isfile(p):
            continue
        names.append(f)
        if f.endswith((".txt", ".md")):
            out["work/" + f] = open(p, encoding="utf-8", errors="replace").read()
        elif f.endswith(".full.json"):
            out["work/" + f] = "\n".join(_strings(json.load(open(p, encoding="utf-8")), []))
    return out, names


def key_charts(name):
    """Every chart a registered calibration key for this bucket names: tune-only."""
    d = os.path.join(ROOT, "work", "blind-keys", name)
    out = collections.defaultdict(list)
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                k = json.load(open(os.path.join(d, f), encoding="utf-8"))
                for c in k.get("charts", []):
                    out[c["chart"]].append("calibration key work/blind-keys/%s/%s" % (name, f))
                if k.get("d27"):
                    out[k["d27"]["chart"]].append("calibration key work/blind-keys/%s/%s" % (name, f))
    return out


_LOWER = {c: c + 32 for c in range(65, 91)}      # ASCII only, so a position in the lowered text is one in the text


class Text:
    """Every source as one string (sources joined by a separator no title crosses), its ASCII-lowered
    twin, and where each source starts, so a hit can say which source it came from."""
    SEP = "\n\n\x00\n\n"

    def __init__(self, texts):
        self.srcs, self.starts, parts, n = [], [], [], 0
        for src, t in texts.items():
            self.srcs.append(src)
            self.starts.append(n)
            parts.append(t)
            n += len(t) + len(self.SEP)
        self.blob = self.SEP.join(parts)
        self.low = self.blob.translate(_LOWER)

    def source(self, pos):
        import bisect
        return self.srcs[bisect.bisect_right(self.starts, pos) - 1]

    def hits(self, needle, case=True, edge=r"[\w]"):
        """Every (start, end) of `needle` with no `edge` character on either side."""
        hay, nd = (self.blob, needle) if case else (self.low, needle.translate(_LOWER))
        out, i = [], hay.find(nd)
        while i >= 0:
            j = i + len(nd)
            if not (i > 0 and re.match(edge, hay[i - 1])) and not (j < len(hay) and re.match(edge, hay[j])):
                out.append((i, j))
            i = hay.find(nd, i + 1)
        return out


def named_charts(charts, text):
    """{chart: [source: phrase]} for every chart whose title (any variant, any ASCII case) is followed in
    one phrase by its level token - 'Money S9', 'Money S9 and D12', '| Money | S9 |'."""
    out = collections.defaultdict(list)
    by_title = collections.defaultdict(list)
    for c in charts:
        t, lv = title_level(c)
        if lv:
            by_title[t].append((c, lv))
    for title, cs in by_title.items():
        for var in title_variants(title):
            if not var.strip():
                continue
            for a, b in text.hits(var, case=False):
                tail = text.blob[b:b + PHRASE_CHARS]
                cut = min([tail.find(s) for s in PHRASE_STOPS if tail.find(s) >= 0] or [len(tail)])
                phrase = tail[:cut]
                for c, lv in cs:
                    if re.search(r"(?<![\w])" + re.escape(lv) + r"(?![\w])", phrase) and len(out[c]) < 3:
                        out[c].append("%s: %s" % (text.source(a), (text.blob[a:b] + phrase)[:80].replace("\n", " ")))
    return out


def named_vids(vids, text, names):
    out = collections.defaultdict(list)
    for v in vids:
        hit = text.hits(v, edge=r"[\w-]")
        if hit:
            out[v].append(text.source(hit[0][0]))
        for f in names:
            if v in f:
                out[v].append("work/ file name %s" % f)
                break
    return out


def scan(name, pop, corpus):
    """Which population charts are tune-only, and why."""
    texts, heads = tracked_texts()
    wt, names = work_texts()
    texts.update(wt)
    text = Text(texts)
    pinned = collections.defaultdict(list)
    for c, why in key_charts(name).items():
        pinned[c] += why
    named_any = named_charts(list(corpus) + [D27_CHART], text)
    for c, why in named_any.items():
        if c in pop:
            pinned[c] += ["named: " + w for w in why]
    for c, p in pop.items():
        for f in names:
            if f.startswith(p["key"]):
                pinned[c].append("work/ file name %s" % f)
                break
    vids = set(corpus.values()) | {D27_VID}
    nv = named_vids(sorted(vids), text, names)
    by_vid = collections.defaultdict(set)
    for c, p in pop.items():
        by_vid[p["vid"]].add(c)
    for v, srcs in nv.items():
        for c in by_vid.get(v, ()):
            pinned[c].append("video %s named (%s)" % (v, srcs[0]))
    for c in named_any:
        v = corpus.get(c) or (D27_VID if c == D27_CHART else None)
        for o in by_vid.get(v, ()):
            if o != c:
                pinned[o].append("video %s carries %s, named" % (v, c))
    for c in key_charts(name):
        v = corpus.get(c) or (D27_VID if c == D27_CHART else None)
        for o in by_vid.get(v, ()):
            if o != c:
                pinned[o].append("video %s carries %s, a calibration subject" % (v, c))
    stats = dict(sources=len(texts), characters=sum(len(t) for t in texts.values()), work_file_names=len(names),
                 branches=heads, named_corpus_charts=len(named_any), named_videos=len(nv))
    return pinned, stats


# ---------------------------------------------------------------- the split

def groups_of(pop, extra):
    """Union-find over title family, video and song file: {chart: group id}. `extra` joins charts
    outside the population (the D27) so their family and video pin whatever they touch."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    nodes = dict((c, (p["family"], p["vid"], os.path.dirname(p["ssc_rel"]))) for c, p in pop.items())
    nodes.update(extra)
    for c, (fam, vid, song) in nodes.items():
        union("c:" + c, "f:" + fam)
        union("c:" + c, "v:" + vid)
        if song:
            union("c:" + c, "s:" + song)
    members = collections.defaultdict(list)
    for c in nodes:
        members[find("c:" + c)].append(c)
    gid = {}
    for root, cs in members.items():
        g = h("group", *sorted(cs))[:16]
        for c in cs:
            gid[c] = g
    return gid, {gid[cs[0]]: sorted(cs) for cs in members.values()}


def deal(pop, gid, groups, pinned, salt):
    """Pinned groups to tune; the rest in equal thirds by chart count, stratum (skin) by stratum, each
    group in sha256(salt, group) order to the split furthest below its share."""
    split = {}
    pinned_groups = {g for g, cs in groups.items() if any(c in pinned or c not in pop for c in cs)}
    for g in pinned_groups:
        split[g] = "tune"
    strata = collections.defaultdict(list)
    for g, cs in groups.items():
        if g in pinned_groups:
            continue
        skins = collections.Counter(pop[c]["skin"] for c in cs)
        strata[sorted(skins.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]].append(g)
    for st in sorted(strata):
        fill = dict.fromkeys(SPLITS, 0)
        for g in sorted(strata[st], key=lambda g: h(salt, st, g)):
            s = min(SPLITS, key=lambda s: (fill[s], SPLITS.index(s)))
            split[g] = s
            fill[s] += len(groups[g])
    return split, pinned_groups


def build(name, salt, looked=None):
    """The split: the population, the scan's pins plus `looked` ({chart: reason}, the charts earlier
    versions used - see used_before), grouped and dealt."""
    pop, corpus = population()
    pinned, stats = scan(name, pop, corpus)
    for c, why in sorted((looked or {}).items()):
        if c in pop:
            pinned.setdefault(c, []).append(why)
    extra = {D27_CHART: (family_of(D27_CHART), D27_VID, "")}
    gid, groups = groups_of(pop, extra)
    split, pinned_groups = deal(pop, gid, groups, pinned, salt)
    charts = {}
    for c, p in sorted(pop.items()):
        g = gid[c]
        why = list(pinned.get(c, []))
        if not why and g in pinned_groups:
            why = ["group with %s" % ", ".join(sorted(o for o in groups[g] if o in pinned or o not in pop)[:3])]
        charts[c] = dict(p, group=g, split=split[g], tune_only=why or None)
    counts = collections.Counter((c["split"], c["skin"]) for c in charts.values())
    by_split = collections.Counter(c["split"] for c in charts.values())
    pinned_n = sum(1 for c in charts.values() if c["tune_only"])
    return charts, dict(counts={"%s/%s" % k: v for k, v in sorted(counts.items())}, by_split=dict(by_split),
                        tune_only=pinned_n, groups=len(groups), pinned_groups=len(pinned_groups)), stats


def used_before(name, rows):
    """Every chart an earlier version has already used, with why: {chart: reason}, and
    [{version, sha256, looks}] for every earlier version. Used means tune in any earlier version (rules
    are revised on tune: in-sample for good), or held out (validate or sealed) in an earlier version
    that has had a look. A look is a ledger `look` row naming the version's sha256 - the same test
    review_split.look counts by."""
    out, seen = {}, []
    for v in versions(name):
        obj = load(name, v)
        n = collections.Counter(r["data"].get("split") for r in rows
                                if r["kind"] == "look" and (r.get("data") or {}).get("split_sha256") == obj["sha256"])
        seen.append(dict(version=v, sha256=obj["sha256"], looks=dict(n)))
        for c, p in sorted(obj["charts"].items()):
            if c in out:
                continue
            if p["split"] == "tune":
                out[c] = "tune in v%d (rules are revised on tune: in-sample in every later version)" % v
            elif sum(n.values()):
                out[c] = "held out (%s) in v%d, which has had %s" % (
                    p["split"], v, ", ".join("%d %s look(s)" % (k, s) for s, k in sorted(n.items())))
    return out, seen


def unpinned_used(charts, used):
    """The charts an earlier version used that the new split holds out (it must hold none)."""
    return sorted(c for c in used if c in charts and charts[c]["split"] != "tune")


def cmd_freeze(a):
    import review_ledger as L
    vs = versions(a.name)
    v = (vs[-1] + 1) if vs else 1
    rows, problems = L.read_rows()
    if problems:
        raise SystemExit("the review ledger's chain is broken: a split is frozen only against the looks it records")
    used, seen = used_before(a.name, rows)
    salt = "%s/review-split/v%d" % (a.name, v)
    dirty = git("status", "--porcelain", "--", "tools/review_split.py").decode().strip()
    if dirty and not a.dry_run:
        raise SystemExit("tools/review_split.py differs from HEAD: a split is frozen only by committed code")
    try:
        blob = git("rev-parse", "HEAD:tools/review_split.py").decode().strip()
    except subprocess.CalledProcessError:
        if not a.dry_run:
            raise SystemExit("tools/review_split.py is not committed: a split is frozen only by committed code")
        blob = None
    tool = dict(commit=git("rev-parse", "HEAD").decode().strip(), blob=blob)
    charts, summary, stats = build(a.name, salt, used)
    bad = unpinned_used(charts, used)
    if bad:
        # by group id, never by title: a title printed here is one a report may copy, and a title named
        # in a scanned text pins its chart - the refusal would leak the very charts it protects
        raise SystemExit("v%d would hold out %d chart(s) an earlier version already used (groups %s): refusing"
                         % (v, len(bad), ", ".join(sorted({charts[c]["group"] for c in bad})[:5])))
    obj = dict(
        what="bucket #8's held-out split for flag rules: tune (looked at, revised on), validate (looked at "
             "LOOK_CAP times, each look a review-ledger row), sealed (opened once, at the stop)",
        name=a.name, version=v, salt=salt, tool=tool, supersedes=("review-split-%s-v%d.json" % (a.name, vs[-1])) if vs else None,
        earlier_versions=seen,
        rules=dict(
            population="charts PROTECTED at the import (a23cee5), exact, their file untouched since, outside "
                       "oracle-conflict / quarantine / owner-revisit, with an extraction in "
                       "sources/extract-loop-2026-09-22.json; any other chart is tune wherever it is used",
            grouping="union of title family (review_split.family_of), video and song file; the D27 (%s, video %s) "
                     "joins as an outside member" % (D27_CHART, D27_VID),
            tune_only="a chart named (its title, any variant or case, followed within %d characters and before '. ', "
                      "'; ' or a blank line by its level token) in any *.md or tools/**/*.py at the tip of any local "
                      "branch, in any commit message on them, or in a top-level work/*.txt, *.md or *.full.json; a "
                      "top-level work/ file named with its block key; a chart in a calibration key under "
                      "work/blind-keys/%s/; a chart on a video named in that text or in a top-level work/ file name, "
                      "or on a video that carries a named chart or a calibration subject; every chart tune in an "
                      "earlier version, and every chart held out (validate or sealed) in an earlier version that "
                      "has had a look; every chart in a group with one of those, and every group holding a chart "
                      "outside the population"
                      % (PHRASE_CHARS, a.name),
            assignment="pinned groups to tune; the rest stratum by stratum (the footage skin of the group's "
                       "majority), groups in sha256(salt NUL stratum NUL group) order, each to whichever split has "
                       "the fewest charts so far (thirds)",
            looks="validate at most %d looks, sealed %d, per version (review_packet.py recall --look), each a "
                  "review-ledger 'look' row naming a flags rules stamp registered before it" % (
                      LOOK_CAP["validate"], LOOK_CAP["sealed"])),
        scan=stats, summary=summary, charts=charts)
    obj["sha256"] = body_sha(obj)
    print("population %d charts in %d groups (%d pinned); tune-only %d; by split %s" % (
        len(charts), summary["groups"], summary["pinned_groups"], summary["tune_only"], summary["by_split"]))
    for k, n in summary["counts"].items():
        print("  %-24s %d" % (k, n))
    print("scan: %d sources, %d characters, %d work/ names; %d corpus charts named, %d videos named" % (
        stats["sources"], stats["characters"], stats["work_file_names"], stats["named_corpus_charts"], stats["named_videos"]))
    print("earlier versions: %s; %d chart(s) they used, every one of them tune in v%d" % (
        ", ".join("v%d looks %s" % (x["version"], x["looks"] or "none") for x in seen) or "none", len(used), v))
    if a.dry_run:
        print("DRY RUN: nothing written, nothing registered")
        return 0
    p = split_path(a.name, v)
    atomicio.write_json(p, obj, encoding="utf-8", newline="\n", indent=1, sort_keys=True, ensure_ascii=False)
    row = L.append("register", "split-v%d" % v, [p], dict(name=a.name, what="held-out split, frozen before any "
                                                                          "held-out baseline", sha256=obj["sha256"],
                                                          by_split=summary["by_split"], tune_only=summary["tune_only"]))
    print("wrote %s (sha256 %s); review ledger seq %d" % (os.path.relpath(p, ROOT), obj["sha256"][:12], row["seq"]))
    return 0


def leaks(obj):
    """({chart: first reason}, scan stats): every validate or sealed chart of a frozen split that the scan
    now finds named - its title, its video, a chart sharing its video, or a calibration key."""
    pop = {c: dict(p) for c, p in obj["charts"].items()}
    g = json.load(open(os.path.join(ROOT, "sources", "corpus-grade.json"), encoding="utf-8"))
    corpus = {c["chart"]: c["vid"] for c in g["charts"] if c.get("vid")}
    pinned, stats = scan(obj["name"], pop, corpus)
    return {c: pinned[c][0] for c, p in obj["charts"].items() if p["split"] != "tune" and pinned.get(c)}, stats


def dropped_groups(obj, rows):
    """{group: seq} for every held-out group of this split voided for grading: a ledger `void` row
    naming the split's sha256 (review_split.py drop). A voided group is out of every held-out grade
    from that row on - its charts spent, not re-dealt."""
    out = {}
    for r in rows:
        d = r.get("data") or {}
        if r["kind"] == "void" and d.get("split_sha256") == obj["sha256"]:
            for g in d.get("drop_groups") or []:
                out.setdefault(g, r["seq"])
    return out


def cmd_check(a):
    import review_ledger as L
    obj = load(a.name)
    if not obj:
        raise SystemExit("no split frozen for %s" % a.name)
    lk, stats = leaks(obj)
    rows, _ = L.read_rows()
    dg = dropped_groups(obj, rows)
    live = sorted(c for c in lk if obj["charts"][c]["group"] not in dg)
    print("split v%d (sha256 %s): %d validate/sealed charts; scan of %d sources: %s%s" % (
        obj["version"], obj["sha256"][:12], sum(1 for p in obj["charts"].values() if p["split"] != "tune"),
        stats["sources"], "no held-out chart named" if not lk else "%d HELD-OUT CHARTS NOW NAMED" % len(lk),
        "" if not lk else " (%d in %d voided group(s); %d not voided)" % (len(lk) - len(live), len(dg), len(live))))
    for c in sorted(lk):
        g = obj["charts"][c]["group"]
        print("  %s (%s)%s: %s" % (obj["charts"][c]["split"], g, " VOIDED seq %d" % dg[g] if g in dg else "", lk[c][:160]))
    return 1 if live else 0


def cmd_drop(a):
    """Void held-out groups the scan now finds named, so no grade counts them: a ledger `void` row
    naming the split and the groups by id (never a title). Only a group that is named NOW can be
    voided - a drop chosen after a result is not a leak - and a voided group is never un-voided."""
    import review_ledger as L
    obj = load(a.name)
    if not obj:
        raise SystemExit("no split frozen for %s" % a.name)
    rows, problems = L.read_rows()
    if problems:
        raise SystemExit("the review ledger's chain is broken")
    lk, _ = leaks(obj)
    named = {obj["charts"][c]["group"] for c in lk}
    held = {p["group"] for p in obj["charts"].values() if p["split"] != "tune"}
    dg = dropped_groups(obj, rows)
    for g in a.group:
        if g not in held:
            raise SystemExit("%s is not a validate or sealed group of split v%d" % (g, obj["version"]))
        if g not in named:
            raise SystemExit("%s is not named anywhere the scan reads: only a leaked group is voided" % g)
        if g in dg:
            raise SystemExit("%s is voided already (seq %d)" % (g, dg[g]))
    members = [c for c, p in obj["charts"].items() if p["group"] in set(a.group)]
    by_split = collections.Counter(obj["charts"][c]["split"] for c in members)
    row = L.append("void", "split-v%d" % obj["version"], [split_path(obj["name"], obj["version"])],
                   dict(name=obj["name"], split_sha256=obj["sha256"], drop_groups=sorted(a.group), charts=len(members),
                        by_split=dict(by_split), why="named since the freeze (review_split.py check): out of every "
                                                     "held-out grade from here on"))
    print("voided %d group(s), %d chart(s) %s; review ledger seq %d" % (len(a.group), len(members), dict(by_split), row["seq"]))
    return 0


def cmd_show(a):
    obj = load(a.name)
    if not obj:
        raise SystemExit("no split frozen for %s" % a.name)
    print("split v%d, sha256 %s, salt %s" % (obj["version"], obj["sha256"][:12], obj["salt"]))
    for k, n in obj["summary"]["counts"].items():
        print("  %-24s %d" % (k, n))
    return 0


def cmd_of(a):
    obj = load(a.name)
    if not obj:
        raise SystemExit("no split frozen for %s" % a.name)
    for c in a.charts:
        print("%-40s %s" % (c, split_of(obj, c)))
    return 0


def registered_rules(stamp, rows):
    return any(r["kind"] == "register" and (r.get("data") or {}).get("flags_rules") == stamp for r in rows)


RULES_CODE = ("tools/flags.py", "tools/receptors.py")   # where every stamped function lives


def cmd_register_rules(a):
    """Register the flags rules' stamp before any grade of them, from committed code only, so the rules
    a look graded can be checked out again by the commit this row names."""
    import flags as F
    import review_ledger as L
    stamp = F.rules_stamp()
    rows, problems = L.read_rows()
    if problems:
        raise SystemExit("the review ledger's chain is broken")
    if registered_rules(stamp, rows):
        print("flags rules %s already registered" % stamp)
        return 0
    dirty = git("status", "--porcelain", "--", *RULES_CODE).decode().strip()
    if dirty:
        raise SystemExit("%s differ from HEAD: a rules stamp is registered only from committed code" % " / ".join(RULES_CODE))
    blobs = {f: git("rev-parse", "HEAD:" + f).decode().strip() for f in RULES_CODE}
    data = dict(name=a.name, flags_rules=stamp, rules_params=F.rules_params(),
                commit=git("rev-parse", "HEAD").decode().strip(), blobs=blobs,
                what="the flags rules (their code and the values of the constants they read), registered by "
                     "stamp before any grade")
    if a.revision is not None:
        data["revision"] = a.revision
    if a.note:
        data["note"] = a.note
    row = L.append("register", "flags-rules", [os.path.join(ROOT, f) for f in RULES_CODE], data)
    print("flags rules %s registered (review ledger seq %d)" % (stamp, row["seq"]))
    return 0


def look(obj, split, stamp, batch, purpose, files=()):
    """Log one held-out look in the review ledger, or refuse: the rules stamp must be registered before
    it, and the split's cap must not be spent. The row names the split and every file the grade reads
    (`files`: the flags files), by hash, before the number exists. Returns the row."""
    import review_ledger as L
    if split not in LOOK_CAP:
        raise SystemExit("only validate and sealed are looks")
    rows, problems = L.read_rows()
    if problems:
        raise SystemExit("the review ledger's chain is broken: no look")
    if not registered_rules(stamp, rows):
        raise SystemExit("flags rules %s are not registered (review_split.py register-rules): no look" % stamp)
    done = [r for r in rows if r["kind"] == "look" and (r.get("data") or {}).get("split_sha256") == obj["sha256"]
            and r["data"].get("split") == split]
    if len(done) >= LOOK_CAP[split]:
        raise SystemExit("the %s split of v%d has had its %d look(s)" % (split, obj["version"], LOOK_CAP[split]))
    # a chart of this side named since the freeze has been looked at: its group must be voided (drop)
    # before a look counts it. Checked here, at the look, because other loops keep writing docs
    lk, _ = leaks(obj)
    dg = dropped_groups(obj, rows)
    live = sorted({obj["charts"][c]["group"] for c in lk if obj["charts"][c]["split"] == split} - set(dg))
    if live:
        raise SystemExit("%d %s group(s) named since the freeze and not voided (%s): review_split.py drop --group "
                         "... first; no look" % (len(live), split, ", ".join(live)))
    return L.append("look", batch, [split_path(obj["name"], obj["version"])] + list(files),
                    dict(name=obj["name"], split=split, split_sha256=obj["sha256"], flags_rules=stamp,
                         n=len(done) + 1, cap=LOOK_CAP[split], purpose=purpose,
                         voided_groups=sorted(g for g in dg if any(p["group"] == g and p["split"] == split
                                                                  for p in obj["charts"].values()))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="flags-1")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--dry-run", action="store_true")
    sub.add_parser("check")
    sub.add_parser("show")
    o = sub.add_parser("of")
    o.add_argument("charts", nargs="+")
    rr = sub.add_parser("register-rules")
    rr.add_argument("--revision", type=int)
    rr.add_argument("--note")
    dp = sub.add_parser("drop")
    dp.add_argument("--group", action="append", required=True)
    for x in sub.choices.values():
        x.add_argument("--name", default=argparse.SUPPRESS)
    a = ap.parse_args()
    return dict(freeze=cmd_freeze, check=cmd_check, show=cmd_show, of=cmd_of, drop=cmd_drop,
                **{"register-rules": cmd_register_rules})[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
