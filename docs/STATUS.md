# Where the repair project stands

`sources/repairs.json` is the authority on what is **fixed** — it is regenerated from the
tree by `tools/rebuild_repairs.py`, so it cannot go stale. This file is the working ledger
for what is **left**, and it is hand-kept: re-derive the counts before trusting them.

As of 2026-11-24: **113 of the 121 census charts derive their judged count exactly**, graded by
the converter's tick lattice (below, "Hold ticks are counted by the tick lattice") - 104 of them
our repairs, three exact with their upstream block untouched, and six taken from The
Resistance's Phoenix Recompilation Pack on the owner's ruling of that day (God Mode feat. skizzo
S4, Ignis Fatuus(DM Ashura Mix) - SHORT CUT - D21, Leather D22, Mental Rider D22, Mr. Larpus S15,
She Likes Pizza D18; below, "Upstream, as of 2026-11-24"). Eight remain: An Interesting View S6,
Blaze Emotion S2, Final Audition S7, First Love S6, Mission Possible S7, Point Break S6, Slam D24
(on owner-revisit, held) and We will meet again S13. (As of 2026-09-23 it was 107 of 121.) (As of 2026-09-06 the
count was 106 of 121 under the old arithmetic; twenty-nine of the thirty before that came
through the extraction pipeline in two days, group A.)

## The remaining 40, by what actually blocks them

### A. Missing hold notes, not missing tick counts — 53 charts (was 54)

> **The capability now exists (2026-09-02), and it runs.** `tools/extract_holds.py` surveys a
> chart's video for rails, `finale_ticks.py` prices them by closure, `auto_anchors.py` gives
> the grid verdict. Fifteen of this group landed in one day: Slam D22, S18, S20, 2006. LOVE
> SONG D14, She Likes Pizza D11, Csikos Post D16, Turkey March D13, Oh! Rosa D11, Dr. M D14,
> Beethoven Virus D13, My Way D16, We will meet again D11, First Love D15, Another Truth D18,
> Bee D15, Final Audition D19. The shape repeats: the game's finale holds begin on the file's
> **last row** (the file wrote the hold as taps on exactly the rail's columns) and most fire
> their ticks as a tail bomb. See REPAIR-WORKFLOW §6b.
>
> Since then: Final Audition D19, Final Audition 2 SC D19, Will-O-The-Wisp D20, Close Your
> Eye S6, Winter S16, Beethoven Virus D21, Gun Rock D24; and, priced rail by rail from the
> counter reads around each one (`rail_ticks` → `apply_rails`): Dr. M D18, Mr. Larpus D18,
> Final Audition Ep. 1 D15, Will-O-The-Wisp D16, Winter D17, Love is a Danger Zone pt.2
> [Another] S18 (a staggered triple), An Interesting View S13, Pump me Amadeus D15, Dr. M S9
> (its finale pair sits on cols 1/3 where the file wrote a 0+4 jump - the row was replaced).
> Four of those closed *exactly* on one finale hold once a single before-read was corrected
> in a frame (a 9 read as 5: Winter D17's 155 = 195, Dr. M S9's 254 = 294). Then Extravaganza D15
> (the finale pair is the whole deficit; the counter resets to 4 just before it), Caprice of
> DJ Otada S21 (three mid-chart holds off the 2P-side counter) and D22 (an *opening* pair
> hold on the first row carrying all 158 - the counter had to be rescanned, the old scan
> held no values), Vook D21 (a 9-tick hold early and a 436-tick finale bomb; the 44 other
> 'rails' were the video's preview), Naissance S20 (the file's mid pair re-priced 81 from
> frames - '52' was 92 - and a 456-event finale pair that is the entire run after a MISS).
>
> Surveyed and **parked** (holds the reader could not see, or a run structure the frames
> contradict): She Likes Pizza D18 — re-scanned at `min_len=0.15` it shows **15** rails, not
> three, and they price to about 176 of its 269 (36 + 76 on the two big ones, single digits on
> most of the rest, ~41 on the opening pair from frames). Roughly 93 events are still
> unlocated, so it stays parked rather than ship a guessed interior - its opening pair reads
> 045 in the frame, not 145, and its +99 run is a dropped hundred, so the tap grid is right
> and the missing events are ticks the counter never showed. Mr. Larpus S15 (its 42: one
> real hold is visible in frames - a col-2 mini-hold at beat 148 worth ~10 events, two stacked
> arrows arriving together - and the other ~32 are not; both other excess spots are plain
> drills the counter follows note for note, and drift shows a few extra file notes as well as
> missing ones, so it is a small grid revision, not a hold). We will meet again S13 (a
> different revision: the flash match is under 30% in every stretch of the chart at any
> offset, and the counter reaches its final 510 three to four seconds before the file's last
> row would arrive). Mr. Larpus S15 was previously listed here as (frames show notes on col 1 the file
> does not have - a re-step), We will meet again S13 (the game's intro is visibly sparser
> than the file's 16th stream - a re-step, whatever the grid screen says), Leather D22 (measured 2026-09-06: `run_drift` is +0 across its hold-free runs, so the
> grid is right and it is a re-TICK - 620 events owed over 227 file holds; `rail_ticks` at
> min_len 0.15 brackets ~48 rails for ~325 of them, one of those a leading-1 read, and the
> rest sit in reset-blocked rails and holds under the detector's floor, so its interior would
> still be a guess), Conflict S22 (beat 5917 at 116s: a BPM gimmick), Bee
> S17 — **repaired 2026-09-05**: that mid-chart hold never existed. Its whole evidence was one
> sub-4 junk read, which ends a segment and charges the climb after it as accrual; the finale
> alone is the 389, fired in a tenth of a second. Grid **mismatch** (the tap grid itself is a different revision):
> **Winter D21 and Extravaganza D18 came off this list too** - its 54 events are three
> mid-chart holds in one second, and its screen verdict is refuted by its own profile
> (+59, -58, +102, +78 cannot happen on a six-miss play). **Vook D15 and Mr. Larpus D16 came OFF this
> list** on 2026-09-05 - both were finale holds all along. Mr. Larpus D16 is the cautionary
> one: it screened at -116 on a play with 11 misses, because its own rails cross the counter
> and the play resets 14 times, so no curve could be built. `run_drift` measures the tap grid
> inside single runs instead and cleared it.
>
> The split-screen singles followed (the reader takes a half-screen band): She Likes Pizza
> S10, A nightmare S6, All I Want For X-mas S5, Will-O-The-Wisp S16, Final Audition S18,
> Beat of The War S16, My Way S15, Love is a Danger Zone S17. Caprice of DJ Otada S21 followed once its 2P-side counter was bracketed rail by rail (three real mid-chart rails, but the curve over-observes by 200
> - its structure needs frames).
>
> Dr. M D18 (nine rails) and Mr. Larpus D18 (four) came off the parked list with
> `rail_ticks` — each rail priced from the two counter reads bracketing it, no run
> structure needed; the 'reset inside' one was a leading-1 read and the '+143' a covered
> hundred. `apply_rails` then does the edit, regen and pinned pricing in one run.
>
> What is left in this group is the hard residue: charts where the reader sees no rail for
> the events owed, or the run structure will not settle without frame forensics at every
> reset. Every one is listed above with what it needs.

This is the largest group and it is **not** the work the rest of this repo describes. These
files contain **zero hold heads** while the game judges 15–588 more events than the file has
taps (Slam D22: 506 tap rows, 0 holds, 494 events unaccounted). The holds exist in the real
chart and are simply absent from the stepfile, so there is nothing to re-tick — the notes
themselves have to be placed.

That needs a capability this repo does not yet have: reading hold starts, columns and
lengths out of footage. Authoring tick counts against holds that do not exist would produce
a file that is exactly wrong in a way that looks right.

Two Tier A charts sat here for the opposite reason — the file had **one or two more** taps
than the game judged (Set me up S10 at −2, Slam S5 at −1). **Both are done** (2026-09-03):
`phantom_scan` reads the deficit off a perfect play's raw counter (the file's taps judged
≥150ms before a read minus the read steps to +1 for good at the phantom), and frame strips
named the rows — Slam S5's fourth intro jump, and on Set me up S10 the extra centre note
before each closing jump (the game's drills go side/centre/side/jump; the file had five
rows). Both wrong rows were nearly removed first: the counter alone cannot say *which* row
of a drill is missing, and the flash-matched offset was one beat late, which hides a
phantom exactly. See EVIDENCE-RULES.

### B. Confirmed re-step, not re-tick — 1 chart

`grid_screen` says the file carries taps the game never judged, so the note grid is a
different chart revision: **Slam D24**. Same extraction capability as group A. (Slam D24
keeping this verdict is consistent with its Phoenix 2 re-step, 1,004 → 704 notes; it is
also on the owner's manual-pass list.)

> **Leather D22 left this group on 2026-09-06.** Its -115 was the curve failing on a
> 37-reset play, the same way Mr. Larpus D16's -116 was: `run_drift` at the swept offset
> (11.30) is **+0** across every hold-free run, and no run drifts negative past its misses.
> The grid is right; the 620 owed events are hold ticks over 227 file holds. It is parked
> on that measurement (group A above), not on a verdict.

> This group was **eleven** charts until 2026-09-01, when an audit found the gate itself was
> wrong: `grid_screen` counted arrows instead of steps, so every jump counted twice and
> manufactured a deficit that looked like a bad grid. Nine charts flipped back to OK — they
> are in group D below. The repairs were never affected, because every tool that produces a
> fix counts rows correctly; the bug only ever rejected work. See commit `5afffcf`.

### C. Needed frame forensics — done, 3 of 4 repaired (2026-09-01, batch 2)

The observed run peaks exceeded `P + G`, so the assembled curves were fiction until the
boundaries were read off frames. Reading them settled three:

| Chart | What the frames said |
|---|---|
| Love is a Danger Zone pt. 2 SC D23 | the 58–64s miss cluster is four runs, not two; the 794 ending bomb rests by 68.3 = maxcombo |
| Bad Apple D20 | dropped hundreds and a rail's leading 1 on the finale; the final run is **58**, not the 121 the reader gave |
| Desaparecer D25 | twenty-six runs; MISS/BAD frames at 26.5, 115.2 and 128.9 and blank counters (under 4) at 52.5 and 121.9 fix the resets |

**Ignis Fatuus SC D21 is not a re-tick.** Its 541-tick opening is an *instantaneous* bomb
fired at chart 8.47s (the counter appears already reading 541, with no judgement before it),
while the file's only opening hold is 3.00–4.16s; the file's four ending holds judge as
nothing (the counter rests at 072 through the fade); and the clean mid-chart accounting
observes ~125 ticks against the 189 owed, a gap this footage cannot split between phantom
taps and blind ticks. The file does not model the game's timing gimmick, so it joins the
extraction pile (group G) rather than getting a forced distribution.

### D. Reachable with the current pipeline — batch 1 (2026-09-01): 5 of 6 repaired

| Chart | Commit | What it took |
|---|---|---|
| Poseidon SC S21 | `788597a` | the arrow-counting bug had hidden two intro stumbles; with them placed the head slack dip vanished |
| Extravaganza SC D16 | `7f649db` | hidden stumbles re-split by the slack profile (gap 3, not gap 4) |
| Can-can SC D17 | `fff361a` | two more hidden breaks found in the raw reads; 671+1 = P+G |
| Break it Down D21 | `ac7eb8c` | one 1.2s hold carrying all 617 ticks at ~514/s; resets hidden in blind stretches, GOODs drift priced in |
| Can-can SC D21 | `d1baa8a` | fresh scan; the "58" over-sum was a misread, nine near-zero miss-cluster runs |
| Mental Rider D22 | `9ed304d` (timing only) | **parked.** Its authored freeze gimmick (BPM 1.0 + a 999s stop one beat before the last hold's tail) gave it a 17-minute final hold in every release; that is fixed and the chart ends at 103.5s as the video shows. The tick repair is blocked: the counter bursts 18–40 ticks in half-second stretches that *trail* clusters of 0.03s micro-holds by 0.5–1s with no file hold beneath — either the file's 42-entry BPM map mis-times them or the game judges micro-hold ticks on a coarser grid. Needs a timing-model decision. Its `p2-082626` chartstruct CSV was regenerated locally from the fixed file so the tools could run (`.pre-timing-fix` backup kept). |

Every one of the five needed run-structure work the survey pass had not done: hidden breaks
inside blind stretches or miss clusters, priced by closure and placed by where the slack
profile fell. Two lessons are recorded in [EVIDENCE-RULES.md](EVIDENCE-RULES.md): GOODs make
slack drift down one per good, so a "minimal non-falling" solver over-asks by exactly the
goods before a bomb; and `fit2` beat-aliased again (Mental Rider: 12.62 reported, ~8.6 real).

#### Batch 2 (2026-09-01, evening): 4 of 5 repaired

| Chart | What it took |
|---|---|
| Imagination S18 | a per-video digit atlas (`cell_reader.py`): the font did not match and a rail ran through the digits |
| Love is a Danger Zone pt. 2 SC D23 | group C above |
| Bad Apple D20 | group C above; the first drill chart authored from 2s windows instead of per-hold brackets |
| Desaparecer D25 | group C above; 26 runs, 51 resets |
| Ignis Fatuus SC D21 | **not repaired** — gimmick, see groups C and G |

Drill charts changed the authoring method: a 0.1s hold cannot be bracketed by the curve, so
`window_targets.py` reads 2s windows off the curve and `windows_to_holds.py` splits them into
converter regions. `author_ticks` now reports authored-versus-target per region, because on
Bad Apple a "converged" total had quietly parked 182 ticks on one 0.2s hold.

### D′. Grid OK but the holds are missing — 4 charts

`grid_screen` passes these — the file's taps never outrun the counter — but the counter
ticks hundreds of times where the file has **no hold at all**: Another Truth D21 (666
out-of-hold, file has 4 holds), Naissance S20 (414 of 537, file has 2), Trotpris SC D15 (395
of 439), Conflict S22 (113, and over-ticked besides). A tick schedule cannot fix a hold that
is not there. Same capability as group A; the grid verdict just says the *taps* are right.

### E. Blocked on footage — 8 charts

- **All-miss plays** (`maxcombo 0`), which certify nothing: Blaze Emotion S2, An Interesting
  View S6, First Love S6, God Mode S4.
- **No result screen**: Conflict D26 — needs a checksum established at transcription time
  instead.
- **Owner-held cab-cam recordings**, not downloaded: Final Audition S7, Point Break S6,
  Mission Possible S7.

New footage would move any of these into a normal group.

### F. OCR-blocked — resolved

Imagination S18 was repaired in batch 2 with `cell_reader.py`: fixed-cell OCR with a
per-video digit atlas bootstrapped from eye-read frames. The same tool read Love is a Danger
Zone pt. 2's 2P counter. Atlases live in `tools/atlas-cell/<vid>/`.

### G. Gimmick charts the file does not model — 1 chart

Ignis Fatuus SC D21: instantaneous tick bombs at times where the file has no hold (see group
C). Needs the game's actual timing data or note extraction; a tick schedule cannot express it.

## Footage policy for a Phoenix 2 validation pass

Owner's rule (2026-09-01): **prefer Phoenix 2 footage; Phoenix 1 is acceptable for any chart
not suspected of note changes between the two mixes.** Where we find newer video than what
the database holds, record it — the owner bulk-updates the database from that list later.
Charts with no P2 footage *and* a changed note count are the worst case, and he will capture
those himself.

The note count is the signal for "did this chart change", and
`sources/p2-footage-needs.json` sizes it from the local prod-synced database:

| Charts | Situation | Footage |
|---|---|---|
| 2,988 | note count identical P1 → P2 | **Phoenix 1 is fine** |
| 16 | note count genuinely changed | **needs P2** — P1 footage is actively misleading here |
| 249 (29 songs) | chart exists only in P2 | **needs P2** — there is no P1 chart |
| 1,363 | no P2 note count in the database yet | **unknown**, and unanswerable until P2 data lands |
| 204 | chart dropped in P2 | out of scope for a P2 pass; P1 footage is all there is |

So the capture-card list is bounded at **265 charts today**, not the whole corpus — and the
16 changed ones are where P1 footage would silently validate the wrong chart. Some of those
deltas are enormous (Solve My Hurt SC D26 loses 540 notes, Destination SC D21 loses 360),
which is exactly the re-step signature `grid_screen` detects.

The 1,363 unknowns are a **data gap, not a chart-change estimate** — Phoenix 2 has not
released, so most note counts simply are not populated. Re-run the query behind
`p2-footage-needs.json` once they are; every chart that moves out of "unknown" into
"identical" is one more that Phoenix 1 footage covers for free.

### One stepfile cannot serve both mixes for those 16

`simfiles/` holds **one `.ssc` per chart**, and the annotation pipeline derives one set of
holds, ticks and NPS from it — but the site renders that analysis for both Phoenix 1 and
Phoenix 2. For a chart whose note count actually changed, no single file can be right for
both mixes.

This is already live, not hypothetical. **Destination SC D21 is repaired and verified exact
at 1,186 — the Phoenix 1 count — while Phoenix 2 lists it at 826.** The repair is correct for
P1 and wrong for P2 by 360 notes. Slam D24 (P1 1,004 → P2 704) is the other census chart in
this group, still open.

**Settled (owner ruling, 2026-09-02): one `.ssc` per chart, at the most recent mix we have
evidence for.** No per-mix variants and no mix-selected overrides. Phoenix 2 is the ideal and
is not reachable until Phoenix 2 footage exists; a file at Phoenix 1 is "infinitely better"
than one at an older mix. So Destination SC D21 at its Phoenix 1 count is correct as it
stands, and a chart moves to its Phoenix 2 shape only when Phoenix 2 footage certifies it.
The same ruling covers timing: model the file **as close to the game as possible**, which is
what decides Mental Rider's timing question and any gimmick like Ignis Fatuus's.

**Both charts are the owner's to revisit** (`sources/owner-revisit.json`, 2026-09-01). Their
current state is accepted: leave them alone, and do not raise them in an audit.

## What this implies

Groups A, B, D′ and G are 61 of the 70, and they need the same thing: **extracting the note
grid from footage and diffing it against the file**. That capability also answers the standing
goal of validating every Phoenix 2 chart note by note, since a full-corpus validation is the
same operation run over 4,582 charts instead of 61.

Everything the current tooling could reach has been reached, except Mental Rider (timing
model) and the eight footage-blocked charts in group E. The snapshot in `snapshots/` was
regenerated on the owner's word on 2026-09-21 (`piucenter-snapshot-092126.zip`, release
`p2-092126`): all 106 census repairs, the five tail repairs, the six Phoenix 2 v1.01 songs (59
charts) and The Resistance's three v1.01.0 fixes; then again the same evening as
`piucenter-snapshot-092226.zip` (release `p2-092226`, built on `092126`'s predictions) for the
four charts taken from their current files (the census, below). Since then, `092326` (the tick
lattice) and, on the owner's word on 2026-11-24, `piucenter-snapshot-112426.zip` (release
`p2-112426`): the six Phoenix 2 v1.02 songs (50 charts) and K.O.A: Alice in Wonderworld - SHORT
CUT - S9 from The Resistance's Phoenix Recompilation Pack (below); then, the same day,
`piucenter-snapshot-112526.zip` (release `p2-112526`) with the recompilation's 562 fixes landed on
the owner's ruling. Then, on the owner's word on 2026-12-25, `piucenter-snapshot-122526.zip` (release
`p2-122526`): the seven Phoenix 2 v1.03 songs, 60 charts. The snapshot is current. It is regenerated
only when the owner asks.

## Upstream, as of 2026-12-25

Read the same way as in November. The Resistance re-uploaded the PRIME 2, XX, PHOENIX, PHOENIX 2 and
M packs on 2026-12-11; the recompilation and STEPP1 packs had not changed. The PHOENIX and XX file
pages answered with the bot challenge again (HTTP 403), which is not forced, so their September
copies still stand.

- **Phoenix 2 v1.03.0** (their changelog: "v1.03.0 update - 11 December 2026"): seven songs, 60
  official charts, in the mirror at `b4b57e90` and imported here (`fb99f5a`). The game's other four
  v1.03.0 songs (Eagle Strike, Time wanderer, untitled, Whitemare: RISE Steam Link tracks) and the
  fifteen of v1.02.0 are still in neither source, and v1.04.0 (2026-12-23) came out after the upload.
- **No fix to a chart already here.** The changelog lists new community UCS, a banner and BPM change
  to The Festival of Ghost2 (Sneak), a Death Moon banner fix and new noteskins for the PRIME 2, XX and
  PHOENIX packs. The files agree: 53 pack copies of our files changed or are new. In the 40 that had
  an earlier copy, no official block's judged events or converter tags moved. Against ours, over all
  53, no block of theirs reaches or comes closer to the reference count where ours is off; ours is
  exact where theirs is off on 36 charts. This was a comparison of the changed copies only, not a
  whole-corpus census, so there is no `resistance-diff` file for this date.
- **Enjoy the Show D25** still differs from the pack by one arrow (ours `0001020100`, theirs
  `0001021100`, beat 38), as in both earlier censuses. No reference count judges it: a video would.

## Upstream, as of 2026-11-24

Read on 2026-11-24 the same way as in September (`git fetch` of the mirror, `resistance_packs.py`
list / changelog / recent, then `pack_census.py`), with two packs out of reach: the file pages of
the PHOENIX (re-uploaded 2026-10-12) and XX (2026-10-09) packs answered with a bot challenge
(HTTP 403, `cf-mitigated: challenge`), which is not forced; what changed in those two since
September is unknown, and their September copies stand in the census.

- **Phoenix 2 v1.02.0** (their changelog: "v1.02.0 update - 30 October 2026"): six songs, 50
  official charts, in the mirror at `8fb8d5c2` and blob-identical there to what landed here
  (`499ba0d`). No changelog line fixes a chart already published. The other fifteen songs of the
  game's v1.02.0 (the RISE Steam Link tracks, 120 Phoenix 2 charts) are in neither source, and
  v1.03.0 (Korea, 2026-11-24) is not covered yet.
- **The PHOENIX 2, PRIME 2 and STEPP1 packs changed none of our files.** The October re-uploads
  fixed the 1st~Perf and EXTRA~PREX3 folder order (the new pack's NOTES.pdf says so), so folder
  prefixes moved and content did not.
- **A sixth pack, `[STEPP1+ Phyrebird] Phoenix Recompilation Pack.zip` (2026-11-12)**: the 1st-to-XX
  songs' charts as Phoenix plays them, by The Resistance with AwesomeHairo - some gimmicks removed,
  hold tick counts checked against combo counts. It holds 487 of our files.

### The Phoenix Recompilation census: 866 blocks exact upstream, tiered by evidence

`sources/resistance-diff-2026-11-24.json` is the census (the tool's own run, padding included);
of the 2,207 tail charts their current files reach the catalog's count exactly on **832**, and on
866 blocks in all, where ours is off - 662 of them on certified footage, against 20 where ours is
exact and theirs is off. Every one of the 866 was then transplanted into a copy of our file with
`apply_upstream_fix.py --whole-block` and checked, and `sources/phoenix-recompilation-2026-11-24.json`
holds what each check said and the tier it lands in:

| tier | blocks | what the evidence is |
|---|---|---|
| T1 | 1 | `trace_audit` FLAT - the counter vouches for the interior; the rails gate's own bar |
| T2 | 139 | the arrows change; certified footage read note for note (`extract_repair` survey, cached sprite passes) disagrees with their file less than with ours, both rates at the 93% bar or better |
| T2b | 108 | a few notes change, mostly releases; the footage reads both files alike |
| T3 | 425 | the arrows do not change: every tap row, hold head and release where ours is (377), or re-timed by under 30 ms (48) - only the tick schedule and the timing map's encoding move |
| T4 | 181 | the arrows change and nothing can judge them: 91 have no certified footage, 7 no cached sprite pass, the rest read below the bar |
| rejected | 11 | the footage prefers our arrows by two disagreements or more |
| not taken | 1 | a half-double of ours whose double of theirs uses the outer panels |

Every one of the 865 transplants converts to the reference count exactly (`tick_verify`), and no
transplant touched another block of its file. `trace_audit` ran on all 661 certified ones: **no
OFF anywhere** - no counter read contradicts any of their files - but 660 UNCOVERED, because a
re-encoded timing map makes the audit whole-chart: 506 videos have no counter scan cached, and
most of the rest are human plays with GOODs or blind stretches, which can never audit FLAT.

The rejects are what the evidence rules warn about: Avalanche S19, Leakage Voltage S17 and
Interference - FULL SONG - D18 reach the exact count by **adding** 14 to 60 notes that the screen
never shows, and Solitary S17 and S18 paired with a different chart of theirs that happened to
reach the count (21% of its notes on screen). A count alone is not a repair.

Landed: the one T1, K.O.A: Alice in Wonderworld - SHORT CUT - S9, 262 -> 502 (`e77452e`; the
gate: GAINED 1, ship audit FLAT, PASS). Then, **on the owner's ruling the same day** ("1 yeah" to
landing T2 and T3 though the counter cannot see their interiors), 562 of the 564 T2 and T3 blocks,
in 307 commits, one per file, each naming its block's evidence (`8d4203e..297b0a4`): an upstream
block exact at the reference count whose arrows the footage prefers, or which leaves our arrows
where they are, is taken even though no counter read vouches for how its hold ticks fall. The gate
over them: exact 780 -> 1,229, PROTECTED 659 -> 659, GAINED 449 (the other 113 are uncertified),
and nothing else - no chart lost, no OFF; every one of the 449 fails on its ship audit alone
(UNCOVERED), the one bar the ruling waives. Six of them are census charts (the opening of this
file), among them Ignis Fatuus D21, one of the three charts whose own repair was reverted for an
interior it could not defend.

Held from that landing: **Slam D24**, on `sources/owner-revisit.json` ("open; grid_screen says
MISMATCH against Phoenix 1 footage (re-step pile)"; Phoenix 2 lists 704 notes) - their block
converts to 456 taps + 548 ticks = 1004, the Phoenix 1 count, and the extraction survey finds 763
of its 765 notes on the certified footage against 746 of our 771, so it is the owner's to take; and
**Adrenaline Blaster D23**, in the ORACLE_CONFLICT set (our D23 block is a twin of our D22), which
the gate would halt on. T2b and T4 wait on footage that can separate them; the rejects are not
taken. The extraction survey's proofs and the candidate files are scratch (`work/phyrebird/`, the
drivers in `work/phyrebird/scripts/`).

## Upstream, as of 2026-09-21

The corpus follows two upstream sources and they are not the same thing
(`simfiles/README.md`, `tools/resistance_packs.py`): the public mirror brings new arcade
songs, and The Resistance's MediaFire packs are the only place their fixes to charts already
published appear. Both were read on 2026-09-21, and everything The Resistance's v1.01.0
update changed in an official chart is in the tree. Later that day every pack on the hub was
compared with the whole corpus, block by block (`tools/pack_census.py`, below). The two charts
the mirror re-tags half-double (CALL ME BACK D6, L (PIU Edit) D19) are the pack's centre six
columns row for row, and the pack has nothing on the outer four panels there.

Seen and deliberately not taken, all from the packs:

- **Community UCS** on sixteen songs — the ingest filters UCS.
- **Relabels** in the PHOENIX, XX and PRIME 2 packs: Phoenix 2 re-rates (Passacaglia S8 → s7,
  Katkoi S11 → s10, Yoropiku Pikuyoro! S10 → s9, Asterios S10 → S11, All I Want For X-Mas
  S5 → s6 …) and "NEW" markers. Matched block to block on their notes they are the charts
  already here; this corpus keeps Phoenix 1 meters on purpose, because the charts lists match
  on the meter.
- **Asterios -ReEntry- S4** (PRIME 2 pack, entry dated 2026-08-25): same 120 taps and 8 holds,
  re-timed on a different `#BPMS` map over 33 measures instead of 17. First read here as "no
  note count can judge it" — wrong: the converter reads their file at 120 + 40 = 160, the
  catalog's count, where ours reads 144. It is one of the census's three, below.
- **Twist of Fate D21**: an `#ATTACKS` time moved from 50.000 to 51.163 — a display modifier,
  nothing the converter reads.

Fracture Temporelle D23 (1349 of 1350) and S15/S21 (one and three over) are still off after
the D26 fix; the pack's blocks are identical to ours there, so upstream has nothing for them.

### The whole-corpus census (2026-09-21): their current files against ours

`tools/pack_census.py` fetched, out of every pack on the hub, the 840 copies of our 664
stepfiles and compared every official block by its judged events and the six converter tags
(`sources/resistance-diff-2026-09-21.json`). 519 files and 4,393 of 4,689 blocks are
identical. 293 block pairs differ, and where the catalog can judge them:

| verdict | pairs | of the 2,207 tail charts |
|---|---|---|
| theirs exact, ours off | 3 | 3 |
| theirs closer | 23 | 22 |
| both exact — a redraw at the right count | 35 | — |
| same distance — both wrong by the same amount | 85 | 85 |
| ours closer | 23 | 23 |
| ours exact, theirs off | 119 | 5 |
| no reference | 5 | — |
| identical | — | 2,066 |

**The three they have fixed**, each re-checked with `tick_verify` on the pack copy:
DESTRUCIMATE S19 (ours 1478, theirs 1200 = catalog; the whole gimmick map re-encoded,
`#BPMS`/`#WARPS`/`#FAKES`, 1,712 events moved), Asterios -ReEntry- S4 (144 → 160 = catalog;
the `#BPMS` map re-timed) and Conflict D25 (1499 → 1500 = catalog; their D24, 140 events and
`#BPMS`/`#FAKES`). All three are block-level rewrites, which `apply_upstream_fix.py` refuses by
design — taking one means taking their whole block, with `tick_verify` as the gate.

**The 22 closer**: DESTRUCIMATE S21 (+165 → +10), D23 (+143 → +7) and D19 (+464 → +212),
Headless Chicken S21 (−45 → −5) and S19 (−30 → −15), Alice in Misanthrope S22 (+64 → −32,
ticks alone), and sixteen that move by one to four ticks — the Mahika charts, `* this game does
not exist *`, With my Lover D14, Good Night S23, Dream To Nightmare D22, Mental Rider D22,
Indestructible D25, Crossing Delta D23, Phalanx "RS2018 Edit" S22/D24. Closer is not fixed:
none of them reaches the count, so none would pass rule 2.

**Ours is ahead on 119**: the 106 census repairs and the 5 tail repairs, whose old versions
their files still carry, and eight where the seed was exact and their current file has drifted
off it — Maria D21 (1000 → 769), Club Night D12 (605 → 665), Scorpion King D16 (810 → 845),
Headless Chicken S15, Indestructible S12 and D15, Mahika D24, Solitary 2 D21. A newer file of
theirs is not a better one; a sync judges every block against the catalog and never adopts a
file.

**The same-count differences** (85 + 35) are mostly re-encodings — another beat grid or
`#BPMS` map carrying the same judged events, a thousand events "moved" at an unchanged total —
and touch nothing the converter derives. Of the five rows with no reference, three are Phoenix
2 songs with no Phoenix 1 count (Enjoy The Show D25, SUPER☆HARAGURO☆POP D24, Bassbook D25 —
same count both sides, not in the disagreement list) and two remain unjudged (Indestructible
D21, 1192 vs 1193; Phalanx "RS2018 Edit" D22, 1602 both).

**Odd ends**: their files no longer carry Adrenaline Blaster D23, Avalanche D19 (relabelled
"D19 OUCS", which the ingest filters) or Selfishness D20; the mirror's Murdoch vs Otada "D26
PENTAXEL UCS" is a plain "D26" in the pack, a UCS the catalog does not have; and the Phoenix 2
pack was **re-uploaded on 2026-09-21** (new quickkey, changelog unchanged) with one edit —
Can I friend you on Bassbook? lol D25 moves a two-arrow row at beat 66.25 one panel to the
right (`0000001100` → `0000000110`), count unchanged. The mirror does not have it.

Taken the same evening, on the owner's word: the three, as whole-block transplants
(`apply_upstream_fix.py --whole-block`, each gated by `tick_verify` at the catalog's count), and
the Bassbook row. The 22 closer were not — none reaches the count, and closer is not a repair.

(Compare half-double blocks by CELL, not by character: a `{…}` cell makes a row 22 or 26
characters wide, and slicing characters once reported The Last Rebellion D21 as a difference.
Tokenised, it is the pack's centre six columns on every row — the census does this.)

## The extraction loop (2026-09-22)

`tools/extract_repair.py` is the note-level loop the counter loop could not be: it reads each
certified chart off its footage, diffs it against the file, applies what the screen shows —
holds the file wrote as taps, releases in the wrong place, the odd missing note — and ships
only at the certified count (TOOLS.md has the rules). Proven before it ran: the five charts the
counter loop made exact came back untouched, and six manual repairs re-derived from their seed
files found the same holds in the same columns — Another Truth D18 all nine, Slam D22 640 of
642 events identical — parking only because their counts close on tick bursts the loop does
not author.

Two things it noticed on the way, both count-neutral under a closure-priced hold and both
for the frames to settle: the manual finale repairs on Csikos Post D16, Turkey March D13 and
2006. LOVE SONG D14 start their hold a row or a fraction of a beat *earlier* than the arrow
crosses on screen, and Get Your Groove On D10's hold head sits a quarter-beat later on screen
than the counter loop placed it.

### First corpus run (2026-09-22, four shards, ~2 min a chart, sprite passes cached)

All 1,342 certified tail charts (duplicate blocks skipped), per-chart record in
`sources/extract-loop-2026-09-22.json`:

| outcome | charts |
|---|---|
| **SHIP** — closed exactly and committed, one commit per chart | **13** |
| EXACT — already at the count | 7 |
| edits applied, count still off | 505 |
| extraction below the bar (recall or precision under 93%) | 478 |
| notes match the screen exactly; the count is ticks, not notes | 286 |
| stepf2 `{…}` cells in the note grid (the applier does not write them) | 49 |
| too many additions to believe | 4 |

The 13 (commits `a43f70c`..`df7516c`): PaPa Gonzales S16, Love is a Danger Zone pt. 2 S11,
Native S17 (holds the file wrote as taps); Higgledy Piggledy S15 and S16, With my Lover S12,
Life is PIANO S16, Lacrimosa S17, Kokugen Kairou Labyrinth S15, Dement ~After Legend~ S15
(releases moved to where the rail ends); Maria S12, Cleaner D26, Harmagedon D24 (a tap or two
added, each flashed at the receptor, and a release moved). Every commit lists its edits, what
the extraction saw, and what it did not apply. One of them did not survive the day: S15 and
S16 of Higgledy Piggledy share a song file, both candidates were whole-file copies made from
the file before either fix, and the S15 commit (`9e281f7`) put the S16 block back to +8 while
the in-place check read only S15 — re-landed as `f4767d1` from the file as it now stands, and
`commit` now refuses a candidate whose file changed outside its own block (TOOLS.md).

What the parks say, which is the census the loop was also for:

- **The reader is good on this corpus**: 1,293 charts read, recall against the file 99.6% at the
  median (99% or better on 805), precision 95.8%, timing error 4.5 ms.
- **The tail is mostly a tick problem, not a note problem.** 286 charts show the file's notes
  and holds exactly, count still off; and of every park, **493 sit within ±5 of the count** —
  181 at exactly +1, 108 at +2, 66 at +3. A release 40 ms off is one tick, and two experiments
  from cache showed the rail reader cannot place a release that finely (TOOLS.md). Those
  charts want the tick schedule and the release timing looked at together, with the counter as
  the judge — the counter loop's tools, aimed with this loop's hold list.
- **478 parked on the extraction itself**: 170 under 93% recall (the reader missing the chart's
  own notes — dense drills, gimmick scrolls, two of the owner's edge cases), the rest under 93%
  precision (extras a busy BGA throws); dropping the bar to 85% shipped nothing.
- **49 files write stepf2 cells** (`{2|n|1|0}`), which the applier did not edit. It does now
  (2026-09-23: the grid is edited by panel, and a fake-flagged cell is handed to the matcher as
  drawn-but-never-judged), so those files read like any other — the first of them through,
  Club Night D18, still parks at 83% precision, and its extras are *not* on its fakes: 133
  long streaks in columns 0 and 3 the file has nothing for, a BGA question for the frames.

Snapshot `092226` is now **13 charts behind**; it is regenerated only when the owner asks.
YouTube fetches are still refused from this network; the run read the 2,025 cached videos.

## Hold ticks are counted by the tick lattice (2026-09-23)

Pricing the first near miss from the counter (ASDF D10) found a pair of holds at beats 260–267
that piu-annotate's converter derived as 16 ticks and the game judged as 15: the converter
closed a segment on each release row and added a tick for it, so a pair whose holds let go on
different rows derived one tick per extra row, where the game judges the tick lattice once. It
also rounded rate × beats where the game counts whole lattice points (Cutie Song S11, Pumping Up
S10, ASDF D10's finale — each one tick over, each right as written). Counted over the 1,479
certified charts, 542 of the 1,364 off the count were over it by exactly their staggered release
rows, and the only exact charts carrying such rows were files we had fitted to the converter.

The model that carries both is the **beat-grid tick lattice** (EVIDENCE-RULES.md, "A staggered
release is not a tick", has the rule and the semantics the corpus settled). On the owner's go
the converter now counts by it — piu-annotate `piuscores-windows-port` commit `e01246d`,
`HOLD_TICK_MODEL = "lattice"`, the old counts still available as `hold_ticks="legacy"`:

| | old arithmetic | tick lattice |
|---|---|---|
| certified charts exact, of 1,479 (before any file changed) | 116 | **654** |
| charts the lattice broke that the old arithmetic had exact | — | 78 + 6 census-phase — every one a file we had fitted to the old arithmetic |
| hold regions the combo counter priced on full-combo plays (738) it agrees with | 698 | **719** — and 22 of the 23 where the two differ |

Every grading tool here now refuses a converter that does not count by the lattice, and a
snapshot built with upstream piu-annotate would carry the old counts (SNAPSHOT.md).

What it did to our own repairs (`tools/lattice_reauthor.py`, one commit per chart):

| | charts |
|---|---|
| reverted — the untouched upstream block is exact under the lattice (among them Conflict S22 and Sarabande S20, which the old arithmetic put 1,369 and 1,006 over) | 8 |
| reverted — a note-only repair that no longer closes, back to the loops (Higgledy Piggledy S15 and S16, Cleaner D26, Love is a Danger Zone pt. 2 S11) | 4 |
| re-authored — every region keeps its recorded count; only the regions the lattice counts differently get a new rate over their own span | 72 |
| of those, holds the repair had recorded below their own heads (zero events, possible only under the old arithmetic), raised to their heads with the difference taken off the closure they were priced from | 937 holds on 42 charts (508 on the four Tales of Pumpnia blocks) |

`sources/repairs.json` keeps every repair: **107 census charts exact** (106 before), Conflict
D26 joining on its untouched upstream block. Of the extraction loop's 13 ships of 2026-09-22,
nine were among the reverts — releases moved within the rail reader's tolerance that closed
only on the old arithmetic's staggered-release tick — and four stand (PaPa Gonzales S16, Native
S17, Maria S12, With my Lover S12).

## Both loops again, under the lattice (2026-09-23)

**The extraction loop's second corpus run** (`sources/extract-loop-2026-09-23.json`) re-graded
run 1's 1,342 tail charts and the census charts, reading footage only for charts not already
exact (`--exact-first`); the stepf2 files are read now too. On run 1's own charts:

| | run 1 (old arithmetic) | run 2 (lattice) |
|---|---|---|
| exact without an edit | 7 | **632** |
| shipped — closed exactly and committed | 13 | 8 |
| parked | 1,322 | 702 |
| parks within ±5 of the count | 516 | **98** |
| of them at exactly ±1 | 228 | 37 |
| parks: notes match the screen, the count is ticks | 286 | 133 |
| parks: stepf2 cells not read | 49 | 0 |

The eight (`2c374be`..`755b51a`): Imagination S12, Wedding Crashers S10, Fires of Destiny D22,
Star Command D22, Final Audition Ep. 2-X S17, Houseplan S17, Gun Rock D18 and Selfishness D18 —
releases moved later to where the rail ends, a tap or two each flashed at its receptor, one
hold the file wrote as a tap. Two of them (Imagination S12, Houseplan S17) are the same edits
run 1 proposed and parked at +2 and +3: under the lattice they land exactly.

**The tick loop's first run under the lattice** (`sources/tick-loop-2026-09-23.json`) took the
78 above-bar parks within ±10 of their count (420 under the old arithmetic) and shipped two,
each region re-ticked from counter plateaus within 0.6 s of it on both sides: Love is a Danger
Zone S11 (`8ee5b6b`; six regions each one event short, the running error stepping 0, -1 … -6
across them and flat in between) and YOU AND I D20 (`85c1edd`; the opening pair region, 48
judged where the file derives 53, read on sixteen of sixteen frames after it). 65 parks are
readings that do not sum to the deficit — the rest of the difference is in regions the counter
could not bracket, or in taps — 4 are plays with breaks where a region went unread, 4 had no
readable region. A first pass shipped three more and was stopped: one (Conflict S6) had priced
its last hold from a plateau 11 s earlier, carrying every tap between into the price, and the
tick loop now reads a region only from readings within 0.6 s of it (TOOLS.md).

After both: **738 of the 1,479 certified charts derive their judged count exactly** (116 under
the old arithmetic before any of this), and the census ledger stands at 107.

2026-09-27: the loaders had been dropping 11 eye-verified census certifications whose videos
the corpus ledger also read (a shallow merge in `corpus_map`); with them back it is **749 of
1,490** — 626 exact at the import itself (PROTECTED) and 123 by our edits (PROVISIONAL; 3 of
them since promoted by the trace audit, below, "The rails"). The live count is
`tools/corpus_grade.py grade`, recorded in `sources/corpus-grade.json`, and every loop's commit
pass goes through its gate (TOOLS.md, "The corpus grade").

Snapshot **`092326`** carries all of it — the first release whose hold ticks are counted by the lattice: of the
992 certified charts whose shipped ticks changed, 634 are now exact, 273 closer and 84 farther (files short on
ticks the old over-count had hidden). It is built, verified tick by tick against the converter, and waiting for
the owner's upload (snapshots/README.md).

## The rails (2026-09-27)

Bucket 1 of the loop plan (work/loop-buckets-2026-09-26.txt): the gate every loop commits
through, and the plumbing that lets loops run for days on this PC without corrupting the caches,
each other or main. Four parts were built and adversarially reviewed in their own worktrees and
integrated on the local branch `loops/rails` (grade, plumbing, supervise, audit; TOOLS.md has
each tool). No stepfile changed, so the snapshot is exactly as far behind as it was at
`8c9b5de`.

**The corpus grade, after the merge fix.** `corpus_map` had been dropping 11 eye-verified census
certifications whose videos the corpus ledger also read. With them back, the integrated tree
grades **1,490 certified, 749 exact: 626 PROTECTED** (exact at the import `a23cee5`) plus **3
promoted** by the trace audit (Get Your Groove On D10, Final Audition S18, Set me up S10), so
629 PROTECTED and **120 PROVISIONAL**, 0 errors (`sources/corpus-grade.json`). Under the old
merge the same tree was 738 of 1,479. Two grades of HEAD, cold (27 s on 6 workers) and warm
(3 s), are byte-identical. `corpus_grade.py gate --base main --head HEAD --oracle-pass
--declared 0` passes: exact 749 -> 749, PROTECTED 626 -> 629, the three PROMOTED, the oracle
and converter-pin change (none -> `e82d48350c50`) allowed as an oracle pass; without
`--oracle-pass` it fails on ORACLE alone. The planted-fault drills (24 gate cases, 11 oracle-pass
and tier cases, 7 on a hooked converter copy) all come out as intended on the integrated tree.

**The commit pass, after the integration review.** The gate now judges HEAD - the commits - unless
told `--worktree`, and it trace-audits every ship: a chart that becomes exact (audited against the
import) or a re-edited exact chart (against the pass base) must audit FLAT with every edit
covered, so OFF, UNCOVERED and UNAUDITED do not ship. `loopcommit.py pass begin` / `pass gate`
package the pass: the base is recorded, a FAIL halts the run and reverts its commits after the
base, and a "retry later" (the new exit 75, the machine and never the work) keeps the pass open
for the same base. Come to Me S17, re-shipped over its import block in a scratch loop worktree,
is refused and reverted; Get Your Groove On D10 the same way passes.

**No pass is judged by code the loop changed (round 2).** The second review found the gate ran
the worktree's own tools, so a loop could change what judged it: a commit that made the gate
forget its failures let a Slam D24 edit pass, and a `corpus_map.py` that dropped BRAIN POWER D14
from the population hid its break (PROTECTED 628 -> 628, PASS). `pass gate` now holds the gate's
code (every `tools/` module the gate imports - trace_audit's closure among them, 20 modules - the
atlases and childsite) to main's: a stepfile pass on a branch whose gate code differs is refused
and the run halts until the owner merges that code into main; a pass that changes no stepfile is
tools-only and passes without a gate. A loop never commits the rails' own code, the oracle,
`demotions.jsonl` (every row a change adds needs the owner's `owner` field, which the gate
enforces too), `protected-promotions.jsonl` or `footage-corrupt.json`; it commits only inside an
open pass, and no pass begins over a `Loop-Run` commit no gate saw. In a scratch clone the
review's probes - the neutered gate (committed through loopcommit, left in the working tree, or
committed around it), the corpus_map population shift (in one pass and in two supervised
passes), the two-pass self-demotion, a planted `tools/cv2.py` - are each refused before any gate
runs, and the merge gate run from main's checkout FAILs the branches that went around loopcommit
(OWNER-REVISIT Slam D24, LOST BRAIN POWER D14). **Before fast-forwarding any loop branch into
main, run `corpus_grade.py gate --base main --head loops/<x>` from main's own checkout.** Loops
must branch from a main that has the rails: until `loops/rails` is merged, every stepfile pass on
a loop branch is refused, because its gate code is not main's.

**The trace audit's corpus** (`sources/trace-audit-2026-09-27.json`, audit_version `d2cdb262`,
head `02ce4ff`; changes since - docstrings in `atomicio` and `combo_reader`, then round 2's
command-line check in `trace_audit` itself - moved the version to `1d0e0fac` without moving a
verdict: a `--no-decode` rerun reproduces all 123 chart records and the same three promotable
blocks. The ledger predates those moves, so a rerun marks its calibration and power sections
stale; it is re-recorded once, on the merged tools, when the rails merge into main - `trace_audit.py
controls`, `power` and then `corpus --out-dir sources`, which appends the three promotions again
under the new version):
the 123 edit-derived exact charts audit **3 FLAT, 10 OFF, 110 UNCOVERED**, 0 errors. FLAT means
a strong counter read at level 0 within 8 judged rows on both sides of every edit; only those
three are promoted. The 261 untouched exact controls give 0 OFF (17 FLAT, 244 UNCOVERED).

**What the audit cannot see.** Its FLAT is earned only on full-combo plays and the few plays with
breaks whose reads hold one run on both sides of an edit. On plays with breaks it detects
nothing: 0 of 235 planted compensating pairs audit OFF (233 UNCOVERED, 2 FLAT, both pairs one row
apart), because most such plays split into more runs than they have BADs and MISSes. A play with
GOODs never audits FLAT. Pairs within 8 judged rows are inside its resolution (34% of those
within 4 rows audit FLAT on full combos), and an edit the counter priced through hold lengths
under an unchanged `#TICKCOUNTS` is not bracketed, so its own pricing reads vouch for it. There
is no control at level 24+ with a full combo, so it has no measured power there.

**The OFF charts, listed, not demoted.** Ten edit-derived exact charts read OFF inside while the
total is exact. None is demoted or reverted here: the Phoenix 1 counter atlas misreads 9s (bucket
3), and each waits on that fix and a re-audit before anyone decides.
- Houseplan S17 (`3d17dae`) and Wedding Crashers S10 (`c40c089`) - already quarantined, with
  Imagination S12 (`2c374be`, UNCOVERED), for the owner's review.
- Seven census-phase counter-loop repairs, where small mid-chart tick cuts each step the
  counter's level by their own size and a closure-priced finale absorbs the total: K.O.A : Alice
  in Wonderworld SC D18, Pop The Track SC D16, Wedding Crashers SC S4, XX OPENING SC S6, Come to
  Me S17 (a distant +5, 42 rows away - possibly a misread beyond the documented 9-as-5), Dr. M S9
  and 2006. LOVE SONG D14.
- My Way S15, one of the 11 restored census charts: a +7 level held from 77.0 s to 96.3 s over
  267 reads, 8 rows before its finale edit.

**Housekeeping.** `tools/fsck.py` over the shared caches: no 0-byte or unloadable file (1,413
sprite passes, 4,462 receptor files, 724 counter scans, 195 reports); 1 truncated scan,
`-1hzF02vOFc.R` (44 s of a 185 s video that decodes on), quarantined to
`work/quarantine/fsck-20260927-103814/` and rescanned to 185.2 s, sealed. Five cached videos
are recorded as unusable in `sources/footage-corrupt.json`, and loops now give their charts
FOOTAGE_CORRUPT instead of PARK: D6Th6URU1Sk and E1LYZv8mCjE (no moov atom), 0T1_HBRTVLc (Chicken
Wing S9/S11, stops decoding at 76 s of 125 s), 1rcd4MaRTDg (Alone D18, 62 s of 128 s) and
AiNqD7lZjiM (Beat of The War S21, 66 decode errors and a stop at 15 s). The owner-revisit list is
now enforced in every worklist that can ship: Slam D24, which sat in the extraction loop's
worklist as a PARK, is skipped with its reason.

## The converter variant grader: no rule found (2026-09-27)

Bucket 9 of the loop plan, report-only (`tools/variant_grade.py`, TOOLS.md "The converter variant
grader"; branch `loops/variants-1`). The question: do the residual disagreements between our files
and the certified counts hide a hold-judging rule the converter gets wrong? No stepfile, no
converter and no fork changed, so the snapshot is exactly as far behind as it was.

**The instrument.** Every block of every `.ssc` at HEAD (and the import's copy of every file
changed since) went through the pinned converter once, with its context: 751 files, 10,020 blocks.
442 of them the converter itself cannot convert (297 stop on a symbol it does not know - co-op
player markers, 277 in doubles blocks; 142 on a measure whose line count does not divide, 122 of
them routine; 3 others; no certified chart among them), and nothing grades those. **On the other
9,578 the base model reproduces the converter, segment by segment**, and it equals
`sources/corpus-grade.json` on all 1,490 certified charts. The research copy's 6 misses were its
unmerged WARP+FAKES ranges; merged, there are none, so nothing is pinned. Stage 2, the path a
parse-level rule would have to pass, was proven on the unpatched converter: all 9,578 blocks
converted through the scratch copy of its modules equal the model, and the fork's HEAD, sources
and status did not move. That first stage 2 would also have passed a patch that broke every
block, because it skipped any block the scratch copy failed on; it now counts every block (below).
A grade of a family takes a few minutes on 3-4 workers.

**The tiers, frozen before any hypothesis.** Of the 1,490 certified charts, 39 are not scored (34
ORACLE_CONFLICT, 3 quarantined, 2 owner-revisit). The rest: **622 pristine exact** (483 tune, 139
sealed), **121 fitted exact** (114, 7), 121 within 10 (96, 25), 587 further off (443, 144); **20
notes-confirmed near misses** (the extraction loop saw the file's notes exactly; 4 sealed), the
same 20 the proposal counted. **Tier A is 5 charts** (by the bucket's rule the only charts that
may suggest a rule - a rule this run did not keep, below): 2006. LOVE SONG S12 (+4), A Nightmare D14 (-13), BSPower Explosion D13 (-1) and Visual Dream II (In
Fiction) D11 (+26) in the tune split, Lucid(PIU Edit) S7 (-15) sealed. All four tune charts run at
one BPM and one TICKCOUNT with no stop, warp, fake or SCROLLS=0: none carries a gimmick for a rule
to be about. Their counter gives **20 tier-A clusters, and 19 agree with the lattice**. The one that
does not is BSPower Explosion D13 at beats 33-38.0625 (lattice 76, counter 77, both cuts
unanimous): a run of seven holds whose last is 9/16 beat where the six before it are 5/8 - a
question about that file's notation, not about the converter. The proposal's "3 clusters on 2
charts" also counted Requiem S16; under the frozen definition it is not tier A, because the
extraction loop proposed an add-tap there (skipped as the row was taken), so its notes are not
confirmed. 502 uncertified charts convert to their Phoenix 1 catalog count (91 sealed): the second
must-not-break set. 186 charts are named in the docs, tools or spec and so tune-only.

**The gate cannot be passed by chance.** 27,690 random rules (+/-1 event on every hold matching 1-3
structural conditions) through the same gate: **0 pass**; 999 break nothing, 2 pass the tune half
alone, none reaches 3 notes-confirmed fixes in 2 packs.

**Eight families, three testable, all three net negative** (6 of 40 variants, 0 of 3 hold-out
reveals used; the stop is three testable families in a row with no positive net):

| family (in the order run) | idea from | reach | best variant (tune split) |
|---|---|---|---|
| heads inside SCROLLS=0 | the bucket spec (its first family) | UNTESTABLE: 2 notes-confirmed carriers (HYPERCUBE D19, Pop Sequence S15); 105 pristine exact carry it | - |
| a STOP/DELAY while held (ticks by time) | the research's residual list (b10_reach, F2b) | UNTESTABLE: 0 carriers | - |
| a TICKCOUNTS change while held | the research's residual list (feature "xtick") | 4 carriers | anchor at the change: net -70 (5 pristine, 65 fitted breaks, 0 fixes); head's rate: -304 |
| rows a few ms apart judged as one | the converter's own row-merge threshold | UNTESTABLE: 2 carriers | - |
| holds with no lattice point | the converter's head-only reading of a checkpoint-less hold | UNTESTABLE: 0 carriers (43 fitted exact carry it) | - |
| a tap on a release row, on the lattice | **tier A**: A Nightmare D14 (five such rows, 13 short) | 15 carriers | both judged: -420 (413 pristine breaks, 386 catalog breaks, 3 tier-A clusters lost) |
| WARP/FAKES edges inside a hold | the research's residual list (b10_reach, F4) | UNTESTABLE: 0 carriers | - |
| a checkpoint within a frame of its head | first principles (a judge that steps by frames) | 3 carriers | fold within 8 ms: -83 (43 pristine breaks); within 17 ms: -155 |

Every variant graded broke pristine exact charts and fixed at most two charts, none of them
notes-confirmed. The anchor-at-change variant is the telling one: 65 of its 70 breaks are files we
fitted, whose TICKCOUNTS changes sit off the new count's grid inside a hold - they are exact only
under the beat-0 lattice they were written against.

**Where the ideas came from, and what the stop rests on.** The bucket's rule is that only tier A
generates ideas. This run did not keep it, and the first version of this section and the bucket's
report said it had. Of the eight families one was mandated by the spec and **one came from tier A**
(a tap on a release row, from A Nightmare D14). The other six came from elsewhere, as each
hypothesis file's header says: three from the research's residual list (b10_reach, whose counts
cover hold-out charts as well), two from the converter's own internals, one from first
principles. So tier A yielded one testable idea besides the mandated family, and it lost 420.
The stop - three testable families in a row with no positive net - was completed by two families
the rule would not have produced (the TICKCOUNTS change and the checkpoint near its head); kept to
the rule, the run would have ended for want of tier-A ideas after the tap-on-release family, not
on the streak. **The null therefore rests on tier A itself having almost nothing to explain**: 19
of its 20 counter clusters agree with the lattice, and the one that does not looks like notation.
The three graded families show only that those three readings break exact charts. The tool now
enforces the rule: a family names the tune-split tier-A charts its idea came from, or the spec,
and `family-begin` refuses anything else (TOOLS.md, "The converter variant grader").

**Conclusion: no rule found at evidence tier A (5 charts, 4 in the tune split; 20 counter
clusters, 19 agreeing), nor, for the families tried, at the notes-confirmed tier (20 near
misses).** Not "the converter is not the bottleneck": the tier-A charts are simple, and what they
disagree on looks like notation. For bucket 10's span mode this removes the converter-rule
alternative for the families tried; it says nothing about the far-over charts, whose half-rate
blocks the research placed in TICKCOUNTS data. Nothing is staged for the owner: there is no
proposed patch. One disclosure: while choosing the second family, Lucid(PIU Edit) S7's timing tags
(a sealed tier-A chart) were printed once; no family was built from it, and no hypothesis was ever
scored on the sealed split (a grade counts the sealed blocks a variant moves, not how they fare;
only the null run's random rules were scored there). The first version said idea generation was
narrowed to tune-split tier-A charts after that; it was not (above). This section names Lucid
S7, so a later epoch holds it in the tune split.

**After verification (2026-09-27).** A verification pass reproduced every number above (the tiers
from sources, the self-test, a fresh conversion sample, all six grades with the committed tool)
and found, besides the idea-source misstatement, four gaps in the tool, fixed on the branch.
Stage 2 skipped any block the scratch copy failed on, so it could pass having compared nothing:
it now needs every one of the 9,578 convertible blocks back converted and equal to the model and
each of the 442 others to fail in the copy too; a planted patch that raises on every block now
fails as a whole, 0 of 9,578 equal, where the first version would have compared nothing and
passed. The identity patch's re-run through the hardened check (supervise run `vg-stage2-2`, in
the scratch epoch below) had not finished when this was written: it yields to the owner's game.
The gate's code was not pinned between the freeze and the grades (the freeze row recorded the
tool as `e318bdb453cf`, all six grades `1844184bafa4`; the model hash stayed `b3a101ccc90b`, and
the re-run grades came out identical): the freeze row now records a hash of the gate's code and the
model, and every command that registers, grades or reveals refuses when either moved. `grade` and
`reveal` ignored the stop row: they now refuse after a stop, past 12 hours and on a closed family.
A missing hypothesis file exited 75 ("retry later") instead of 2. The fixes were exercised on a
scratch epoch (a copy of the dump, a fresh freeze and salt, `work/variants-1-scratch/fix1/`): it
re-froze the same tier classes, refused families whose idea source was missing or not tier A,
reproduced the first run's code hashes, and refused a grade on a closed family and a moved gate.
Its fresh split put some of this epoch's sealed charts in the tune half when it regraded
tap-on-release, which costs nothing: this epoch can never reveal. This epoch was frozen before the
pin, so it can never grade again either; a further search is a new work directory and a fresh
freeze. Its ledger is as the run left it: 32 rows, the last the stage-2 check.

## Lane geometry, first checkpoint (2026-09-27)

Bucket 4 of the loop plan, on the local branch `loops/lanes-1`: fit the lanes right on every cached
video, because every reader looks through them and a misfit field is the largest measured
extractor bug class. Nothing here changes a stepfile, the extractor or `receptors.field()`; the
snapshot is exactly as far behind as it was at `f27b6ef`. Tools: `laneband.py`, `lanefit.py`
(TOOLS.md).

**The median-band cache.** `receptors.field()` fits a video's lanes from one picture, the median
of 64 seeked frames; `laneband.py` stores that picture per video (`work/lanes/medband/`, about
170 KB each, lossless, under its own key - the `.inset` caches other loops read are untouched), so a
rule is arithmetic over it. Two supervised runs build it: `lanes-1-medband-h264` (1,838 videos,
2 at a time) and `lanes-1-medband-av1` (181, 2 at a time), plus `lanes-1-medband-sample` (the band
sample below, finished). On a shared machine at 100% CPU a picture costs 15-20 s on h264 and a median
357 s on AV1 (58 s alone; one AV1 video, HQPXvKtFDtA, ran past its hour and waits for a sweep); at
this checkpoint 921 of 2,019 videos are cached. The preflight re-fits eight known videos from a
fresh decode through `_fit_field` itself and through the cached-picture arithmetic: 8 of 8 give
the cached `.inset` bytes, and the pictures the supervised run cached equal the fresh decodes.
Those eight are all h264, while every PHOENIX 2 held-out upload is AV1 (and four official uploads
are VP9), and no AV1 or VP9 video has a cached `.inset` fit; so the preflight now also probes one
AV1 and one VP9 official upload carrying only tune charts: the decode reports the named codec,
`_fit_field` and the arithmetic agree on the same fresh decode, and the cached picture equals it.
Run as `lanes-1-preflight2` (2026-09-27 20:11, cv2 5.0.0): the eight h264 videos again 8 of 8, and
both probes agree - AV1 (390 s under contention) and VP9 (64 s) give the same fit through
`_fit_field`, the fresh arithmetic and the cached picture, which equals the fresh decode.

**Frozen before any rule ran** (`sources/lanes/`, each with its own sha256). The **partitions**:
held out are the 101 PHOENIX 2 official-pack charts whose file converts to the map's count and
the 36 certified misfits; charts named in the docs, tools, loop proposal or a research note go to
`seen` (tune-only); the rest are grouped by song family and video and split into a validation and a
sealed half. The **BEFORE census**: 2,161 fits (certified charts, both fields of every official
singles upload - the pad is never taken from the map's stored side - and every cached `.inset`
fit), 1,351 with a fit on disk, each stamped `field.inset@627dede7f324b0d4`, with a template from
metadata (channel group, band, columns). The **pitch bands**, from a band sample chosen before any
band was computed, out of the sample fits that pass their independent invariant: NEVSISTER doubles
75.00-76.10 (centre 75.50), NEVSISTER singles 74.90-76.30 (75.80), official doubles 74.53-75.90
(75.30), official singles 73.90-75.50 (74.60). Only 30 of 175 official doubles fits and 126 of 253
official singles fields pass - the official uploads' fits are mostly misfits, at 66.9-67.4 for
doubles and 57.1-58.0 for singles fields, so the pitch histogram's own median (67.3 for official
doubles) would have set the band on the misfit.

**The partitions were corrected twice (v2, v3), both before any F1.** Verification found v1's `seen` scan
too narrow: it matched only the exact string "Title Level", so a sealed chart the extraction notes
name as "Legendary Dominion S20 and S16" stayed sealed, and so did the census rows of its video,
which also carry the seen S20; a validation chart named as "DESTRUCIMATE S21 (...), D23 (...)"
stayed held out too. Partitions v2 reads the same text (the docs, tools and root notes as committed
at the v1 freeze, `9f8baf6`, so nothing written after a look can move a chart), matches a title and
its level token within one phrase, and makes every held-out chart on a video that carries a named
chart `seen`; a census row carrying a seen chart is seen. Four charts moved (DESTRUCIMATE D23,
Legendary Dominion S16 and S22, Magical Vacation S18), six census rows with them, and nothing moved
back. `seen` is now 31 charts; validate 55 (44 scorable), sealed 51 (41 scorable). The correction
is logged in `heldout-looks.jsonl`: the only held-out result seen before it was rule 1's verdict
counts, no extraction and no F1, and the V5gJ5gKqTi0 rows were not cached then.

The second round of verification found the scan still one source short: it read the loop
proposal's text but not its full record (`work/loop-buckets-2026-09-26.full.json`), which this
bucket reads for its guards and which publishes per-chart results of a 14-chart counter probe
(`official_final_probe2.json`). The research rule counts that probe as a listing and leaves it
unread. Partitions v3 keeps v2's rules and adds that record to the scan, decoded and read whole
like the text. Rebuilt through v3's code, v2 comes back byte for byte, so the rules did not change.
Five official charts moved to `seen`, two from the validation half and three from the sealed half.
Each is the only chart on its video, so seven census rows moved with them, and nothing moved back.
`seen` is now 36 charts; validate 53 (**42 scorable**), sealed 48 (**38 scorable**). The correction
is logged the same way. Two of the seven rows were among rule 1's logged verdict counts, both
counted as accepted. The other five were not cached then, and nothing of theirs has been computed
since.

Two things the partitions do not do, measured rather than fixed. The scan reads a research file
only when it is a script, text or JSON of at most 20 KB that names at most ten corpus charts (a
longer listing is a script's output over a population, not a look at a chart). Anything the
proposal publishes about a chart is still read, because the proposal and its full record are read
whole. 100 held-out charts are named in research files the scan does not read. None of them is in a
file naming ten or fewer, and none is named in the proposal. 24 appear at best in files naming
11-30, and all 24 are misfits (16 of them are in `ext/lowsharp_below.txt`, the listing that found
the misfit stratum). The other 76 appear only in larger files.
And the split is grouped by song family and video only between the two halves, not against the
tune side: 14 song families span `seen` and the halves, 86 tune census charts in 27 families share a
held-out family, and 7 band-sample videos - the videos the frozen bands and receptor library were
computed from - carry a held-out family (all four numbers the same under v2 and v3: each family
v3 touched keeps another held-out chart). So the bands and the library were
recomputed without those 7 videos (`lanefit.py sensitivity`, after a recompute with nothing left
out that reproduced the frozen bands and library exactly): **no band edge or centre moves in any of
the 14 templates**; passing fits drop by at most 2 per template, and the NEVSISTER library is built
from 38 fits instead of 40 (its effect on singles NCC was not re-measured). Nothing was refrozen.

**The invariants.** Twin agreement for doubles (lane k against lane k+5, the same receptor): 0.92
at the lowest over 261 in-band doubles fits, 0.28-0.61 on the out-of-band ones. For singles the
pad twin - one field of a split screen against the other - does not work: both fields of an
official singles upload misfit the same way and agree at 0.97-0.999. So a singles fit is graded by
NCC against a receptor library built from twin-passing doubles fits of its channel group
(`receptor-library-2026-09-27.npz`): 0.85 at the lowest over 467 in-band singles fits, 0.32-0.74 on
the out-of-band ones.

**Rule 1** (`r1-oob-sym-respan`, registered with its stamp `ed51b24b80575c80` and the validation
effect it must show, before it ran): a fit out of its template's band whose picture is
mirror-symmetric re-searches its span - peaks standing symmetric about the mirror axis whose pitch
lands in the band, or, when no pair does, one peak mirrored about the axis (on split screens one
outer ridge often fails to stand as a peak of its own) - and a re-fit is kept only when its
invariant reaches 0.80 and beats the old fit's by 0.10. Over the finished part of the cache (904
videos when it ran): 1,083 fits recomputed, and the 482 that have a cached `.inset` fit came back
byte for byte - that is the identity evidence. 728 were in band and are left alone; the rule hands
an in-band fit back as the BEFORE fit itself, so "identical" is true there by construction and
proves nothing beyond the recompute (when the rule is promoted, in-band identity is checked through
the promoted `receptors.field()` against the `.inset` bytes). **351 re-fitted and accepted, 0
rejected by the invariant, 4 to the exceptions ledger.** The 197 doubles re-fits went from twin
0.28-0.61 to 0.89-0.98 (from pitches 51-72 to 75.2-75.6; 184 found a symmetric pair at the first
floor, 12 needed the mirrored peak); the 154 singles re-fits from NCC 0.32-0.74 to 0.81-0.99 (from
56-69 to 74.2-75.8; 53 by the mirrored peak). Of the 36 certified misfits, all cached: 35 re-fitted
and accepted, 1 an exception. The four exceptions, none re-fitted and the band never widened for
them: two asymmetric pictures (one a sealed-half chart at 49.4; an official singles field at 51.3),
one fit that raised at a 28 px pitch and whose picture is asymmetric, and one NEVSISTER singles fit
at 73.1 (NCC 0.67) with no peak that reaches its band. Nothing was rescued from a raise.

**What this is not yet.** Twin and NCC say the lanes now sit on receptors; they do not say the
extraction got better. That is the held-out gate: per-chart F1 against the count-exact files
through the old and the new lanes on the validation half (sign test, pre-registered effect), then
the sealed half once - which needs sprite passes through the re-fitted lanes, and waits for the
cache to finish. Nothing is promoted into `receptors.field()` before it passes. The held-out rows
were run through the rule for the checkpoint report (their verdict counts only, no extraction and
no F1), logged as one look per half in `sources/lanes/heldout-looks.jsonl`. That look and its
commit name one sealed chart; both are append-only, so the name stays there, the chart stays sealed
(moving it would select on a verdict already seen), and these notes no longer name sealed charts
until the sealed half is scored. Rule 1 now runs the tune side (`tune`, `seen`) by default, a
held-out half only with `--heldout-look` (logged, output under `work/lanes/heldout/`), and the
checkpoint's output was split the same way: the exceptions ledger a later rule is developed on
holds tune-side rows only (3 of the 4). Which pad is which on the official split screens is not
decided here and will not be taken from the map's stored sides: it needs a 2x2 column+time F1 matrix
from extractions of both fields.

## Result-screen skins: certification coverage (2026-09-27)

Bucket 12 of the loop plan, on `loops/skins-1`: result screens that were on the footage but
unread. `tools/result_reader.py` gains three profiles, each its own commit - the XX screen's 2P
column (`rx=500`; the XX profile said it showed one side only), Prime (2015) and Prime 2's DANCE
GRADE screen (both in the XX font, each with its own MAX COMBO label, `tools/atlas-prime*/`) - and
what they certify is landed as `sources/certification-skins-2026-09-27.json`, merged by
`corpus_map`. No stepfile changed, so the snapshot is exactly as far behind as it was at `f27b6ef`.

**What it certifies: 27 charts, 26 of them exact.** The gate per (video, side): all six cells
are digits; maxcombo <= P+G, and no BAD or MISS means maxcombo == P+G; a second frame at least
1.1 s away reads the same six cells; and two independent, seeded blind readers transcribe the
same six cells as the reader (`cert_land.py land`; nobody here looked at a frame to decide a
digit). Graded through the corpus grade's own converter with the ledger merged (`cert_land.py
whatif`): **1,490 -> 1,517 certified, 749 -> 775 exact, PROTECTED 629 -> 655, PROVISIONAL 120
-> 120**; the population set-diff on (vid, chart, side, expected) is +27, -0.
- The XX 2P column: **+19 certified, +18 exact**, the research's numbers exactly. The 19th,
  Papasito (feat. KuTiNA) - FULL SONG - S19 (McuAzdecSq4), converts to 1,492 against 1,500: a
  repair lead.
- Prime: **+8 certified, all 8 exact** (CROSS OVER feat. LyuU S15 and S22, Rave'til the earth's
  end D14 and S15, Twist of Fate (feat. Ruriling) S10 and S16, Silver Beat feat. ChisaUezono D13,
  Up & Up (Produced by AWAL) D21). Every one of the 26 exact charts was exact at the import
  `a23cee5`, so all 26 enter PROTECTED.
- DANCE GRADE: nothing. The one screen whose total is its chart's catalog count, Q-4XfqIiM1Q
  (Just Hold on D22), is footage looked at while the profile was built, which never counts.

**What merging this branch changes in the gate.** This section first said the gate could not see
the ledger until the owner's `corpus_grade` patch. Verification round 1 showed that holds for the
grade, but not for the trace audit. The audit sees the ledger the moment the branch merges.

*The grade waits for the owner.* `corpus_grade` builds its population from its own list of oracle
files. Until the owner adds the ledger there and refreezes the manifest, the gate grades 1,490
certified, 749 exact and 629 PROTECTED, while `corpus_map` (every loop's worklist) already merges
the 27. The patch is staged. From the repo root, run `git apply
work/skins-1-scratch/owner/corpus-grade-skins-ledger.patch`, then `corpus_grade.py freeze`. Merge
the patch together with the branch. In between, a loop that repaired Papasito FULL SONG S19 would
fail its gate on DECLARED, and an edit that broke one of the 26 exact charts would pass unseen.
(Landed at merge round 1, 2026-09-28: the patch was folded into the combined rails change and the
ledger frozen into the oracle at `0d8438e`. See "Merge round 1" below.)

*The trace audit sees it at once.* `corpus_map.py` is gate code. `trace_audit` imports it, and it is
in the audit's `audit_version` closure and in its `clock_code`. The audit's `play_of` takes a play's
reader band from `certification()`. So a plain merge of this branch has four effects:
- **`audit_version` moves** from `3794914c` to `760f4077`, and `tools/corpus_map.py` is the only
  source that moves. The committed ledger `sources/trace-audit-2026-09-27.json` goes stale, and so
  do its calibration and power sections.
- **`clock_code` moves**, so every clock the audit has cached is measured again from the cached
  passes.
- **The band flips.** For the 16 band-manifest charts, the gate's ship audit now reads band L where
  it read band C. Asterios -ReEntry- S4 is one of the 123 audited charts: it goes C -> L, and it
  is UNCOVERED both ways. The audit never scans on demand, and none of the 16 videos has a
  band-L counter scan. Five of them (Higgledy Piggledy S6, Passacaglia S4, Cleaner S7, Nihilism -
  Another Ver. - S15 and God Mode 2.0 S17, all UNCOVERED controls on main) have band-C scans, and the
  other 11 have no scan at all. So a ship on any of the 16 audits UNCOVERED, and cannot pass until
  its band-L scan exists.
- **The audit's population gains the 27.** The population comes from `extract_repair.charts()`, so
  it becomes 1,517 certified. It still has 123 gained, because all 26 new exact charts were exact at
  the import. It has 650 untouched exact.

Measured with this branch's tools and `--no-decode`, against the committed ledger (run
`skins-1-ta2`, `work/skins-1-scratch/ta-merge/`):
- **The corpus does not move.** The 123 edit-derived exact charts still audit 3 FLAT, 10 OFF and
  110 UNCOVERED, with 0 errors. All 452 edit verdicts, all 123 clocks and the three promotable
  blocks (Final Audition S18, Get Your Groove On D10, Set me up S10) are unchanged. Only one record
  differs: Asterios -ReEntry- S4, whose band and reason go from "no counter scan for UJjQiElua9w
  band C" to "... band L". It is UNCOVERED both ways.
- **The controls are expected to drop from 261 to 256.** The five band-C controls lose their scan
  and leave the controls. None of the 27 new charts has a scan in its band, so none joins. That
  half of the run is still going, so this is an expectation from the cache, not yet a measurement.
- **Re-measuring the clocks is slow on a busy machine.** It needed no decode, but the corpus's 106
  clocks took about 36 minutes on 2 BelowNormal workers while a game and the other buckets ran.
  That time is split across the first attempt, `skins-1-ta1`, which was stopped and relaunched
  detached, and `skins-1-ta2`. The merge-time re-record reuses those clocks, as long as the six
  modules `clock_code` hashes are unchanged at the merge.

**At the merge**, re-record the trace-audit ledger on the merged tools, as the rails merge did
(`76a9b87`): run `trace_audit.py controls`, then `power`, then `corpus --out-dir sources`, all with
`--no-decode`. Then confirm that the 123 verdicts do not move.

**The full-ledger invariance diff.** Every entry of the corpus and census certification ledgers
(2,027 entries on 2,016 videos) was read three ways on the same decoded frames (`cert_skins.py`):
main's reader, this reader with only the Phoenix and XX profiles, and this reader entire. Every
cell, skin, t, scale and status was compared (seek frames for the 64 non-official videos the ledgers read no
screen on; `work/skins-1-scratch/diff6-merged6-*.json`), **0 UNINTENDED** in either step:
- main's reader -> the XX 2P column: 74 new 2P reads, 3 XX screens read on the 2P side alone, and
  15 statuses no-result-screen -> corrupt-video (the decoder cannot open the file, or nothing in
  its last 45 s decodes; 2 of them official uploads) - all INTENDED; 167 skin fields main's reader
  already reads differently from the ledger (112 census, 55 corpus: PRE-EXISTING); 1,768 entries
  unchanged in every field.
- the XX 2P column -> the full reader: 27 new Prime reads and 6 new DANCE GRADE reads, INTENDED;
  no Phoenix or XX read moves.
All 1,490 committed certifications are reproduced by both main's code and this one; the set-diff
on (vid, chart, side, matched value) is 0 removed, 19 added by the XX 2P column and 13 more by
the Prime and DANCE GRADE profiles (8 of them land; the other 5 are footage that built or tuned a
profile). **Band manifest**: 16 of the 45 XX certifications gain a 2P read, so the reader band
of each moves C -> L (`work/certification-skins-2026-09-27.bands.json`, and
the list in the ledger commit): anything keyed on the old band - a counter scan, a sprite pass, a
trace-audit verdict - re-baselines on it.

**Every video accounted for.** Of the 143 XX videos with no certified chart: 13 CERTIFIED, 121
ERA, 9 REJECTED with a reason. Of the 64 non-official videos the ledgers read no result screen on:
8 CERTIFIED (Prime), 5 would certify but built or tuned a profile (never counted; one of them,
Beethoven Virus S6, 0qbKb2cWyFY, is not exact either: 286 against our 338), 13
corrupt-video, 17 ERA, 21 REJECTED - 15 of them have no skin's MAX COMBO label on any decodable
frame of the last 45 s (every profile's anchor under the reader's 0.75; the best is Phoenix's
0.70, its level on screens that are not Phoenix), 3 because the XX atlas misreads the Prime digits
(the blind readers agree on the true cells, which the reader does not read), and 3 whose total
matches neither the catalog nor our file: Shub Niggurath - SHORT CUT - D23 (Zqul1BBl1nk, 1,450
against 1,054 and 797: identity to review) and two repair leads, Stardust Overdrive - SHORT CUT -
S16 (8dORsoiQppQ, blind-confirmed 741 against our 751) and D17 (FsFAU37qmj4, a bootstrap video,
724 against our 723). Twelve of the 64 are footage that a profile or a revision was built on, and
they never count toward yield: the 5 that would certify, 4 of the 17 ERA, and 3 of the 21 REJECTED.
Those 3 are FsFAU37qmj4, plus Y1r3ZykiMjU and Zqul1BBl1nk, two of Prime revision 2's bootstrap
videos (below). Among the 64 the reader finds 27 Prime screens, 6 DANCE GRADE and 3 XX
screens read on the 2P side alone, where the research counted 27, 7 and 3: szo_nUjJt2k (Prime
Opening - SHORT CUT - D15), the likely 7th DANCE GRADE video, has no DANCE GRADE label above 0.42
in its last 45 s.

**What the Prime digits cost.** The XX digit atlas misreads some Prime captures: of the 12 Prime
sides the blind readers transcribed, 9 equal the reader's cells and 3 do not (an 8 read as 9, a 1
as 7, a 6 as 5). So a Prime read certifies only with an agreeing blind transcription, and some
Prime ERA or REJECTED verdicts may themselves be misreads. Prime's revision 1 used two bootstrap
videos and five more looked at for glyph extents only (never values) - past the three-video cap,
so all seven are out of the yield. A Prime atlas of its own (revision 2, each digit the mean of
its cells on three bootstrap sides) read 5 of 8 held-out sides right against the XX atlas's 6 and
was not kept. DANCE GRADE revision 1 certified nothing on held-out videos, so by the stopping rule
neither skin gets a further revision.

**A rule broken, and what was done about it.** Revision 2 labelled its atlas cells with batch b1's
agreed blind transcriptions. The loop plan's cross-cutting rules say agent eye-reads are never
used as training labels, so this broke the rule. It would also have failed the plan's permissive
reading, which needs a provenance manifest per glyph, and revision 2 had none. Nothing that landed
depends on it: revision 2 was rejected, the committed Prime profile reads with the XX atlas, and
`tools/atlas-prime/` holds only the MAX COMBO label. What changes now:
- Its three bootstrap videos never count toward yield (`cert_land.py`'s `REV2_BOOTSTRAP`). They are
  Nywh-HyJhBI, which was already out as inspected footage, and Y1r3ZykiMjU and Zqul1BBl1nk, which
  were REJECTED anyway.
- A re-run of `plan` and `land` with that list gives a byte-identical ledger, band manifest and ERA
  staging. Those two sides are now also refused as bootstrap footage.
- No transcription from batches b1 or b2 may label any future atlas.
- Only a Prime atlas trained without eye-read labels could re-open the two remaining misreads
  (Super Stylin' D17 and Asterios -ReEntry- S19).

**The blind batches.** 42 real items in all (b1: 14 + 14 + 12, b2: 2) and 15 seeds. The two
readers agreed on every item. Against the reader's cells:
- XX: 29 of 29 equal.
- Prime: 9 of 12 equal.
- DANCE GRADE: 1 of 1 equal.

Batch b2's readers recorded the files they opened, and each opened only its own packet. Batch b1
recorded no reader isolation: its score file holds only each reader's packet verdicts and
answers, so b1's isolation is not evidenced.

**ERA staging.** 151 rows on 140 videos (137 XX, 11 Prime, 3 DANCE GRADE): the result screen's
total is our file's lattice count, not the catalog's: the footage and our file agree and the
catalog does not. They sit in `work/era/era-skins-1-2026-09-27.json`, stamped with the converter
pin and each chart's block and header sha (`cert_land.py era-check`: 0 void); no loop reads them,
and a row is never a close, a skip or an exclusion. They are machine reads with the on-screen
checks and a second frame, not blind-checked. Whether ERA rows may be committed under `sources/`
is the owner's call (recommended: a separate era ledger only).

**For the owner.** Two charts are certified by the blind readers alone, and the reader cannot read
them: Super Stylin' D17 (AAzHr017rp8, 851) and Asterios -ReEntry- S19 (_aq-Fsm7Mys, 1,000), both
exact at the import. They are not landed; whether an agreed blind transcription with no reader
agreement may ever certify is his call (recommended: no, keep them as a list).

## Chart identity (2026-09-27, loop bucket #2, first checkpoint)

Which block of its song's `.ssc` each certified play actually is, from the notes (`tools/identity.py`,
docs/TOOLS.md "Chart identity"; branch `loops/identity-1`). No stepfile changed and no human data was
edited: the findings are an overlay (`sources/identity-overlay-2026-09-27.json`) that stays inert until
the owner accepts it, so the snapshot is exactly as far behind as it was, and what the overlay is worth
is **oracle growth, not repairs**.

**Every cached sprite pass, fingerprinted by replay.** All 1,413 passes in `work/spritepass/`, no frame
decoded (supervised runs `identity-1-fp-c` and `identity-1-fp-d`; the first shards timed out while the
owner played and were re-queued with the passes they had left): 1,403 scored against every same-width
block of their song, 10 not (8 legacy pass names that record no side, and 2 passes of `st6xLWHcnGA`, a
video no chart-map row names). The anchor search is the original's, vectorized and proven identical on
45 random (pass, block) pairs (421.5 s against 28.6 s on 20 of them). Of the 1,490 certified charts,
1,350 have a scored pass of their own pad (140 have none): **1,262 match their mapped block best at F1
>= 0.8**, 69 match it best below 0.8 (a weak extraction, not an identity question), 9 match another
block by the margin, 1 is ambiguous (Love is a Danger Zone pt. 2 S22, 0.977 against 0.958), 6 match
nothing well, and 3 exact charts match another block better while their mapped block converts to the
certified total - the count vetoes those (Pumptris Quattro S18, a jack chart the extractor under-reads;
Mopemope S23, a 1,000 total; Ultimatum S23 by 0.002).

**Controls.** 25 random exact charts with own F1 >= 0.9 pick their own block, 25 of 25 (24 by the 0.3
margin; 1949 D28's HIDDEN INFOBAR variant sits at 0.868 against 0.940). Over all 639 exact charts with a
pass, 633 pick their own block and **none would be re-paired** by the rule. The seeded swap drill
(seed 20260927: the keys of 20 pairs of exact, confidently-own charts of one file swapped in a copy of the
map) is recovered **20 of 20**. The research's seven re-pairs reproduce at the same F1 (Witch Doctor D22
0.987, Awakening S19 0.970, We will meet again S13 0.964, Vook S10 0.913, Phantom S18 0.839, Blaze
Emotion S2 0.811, Solitary S17/S18 0.999/0.935), plus Moonlight S18 (0.825).

**Blind batch b1, applied** (`identity.py reads`; answers in `work/blind-answers/identity-1/b1.json`, the
result in `work/identity/reads-b1.json`). 8 packets (5 level-ball, 3 title), 32 items, 16 seeds, two
independent readers per packet: **16 of 16 readers valid** (every seed right, no file opened outside
its packet) and **32 of 32 items read alike by both**, none unsure. The predictions registered before
any read hit 15 of 16; the miss is fRDOTIiGpCY, predicted to be another song - its title is Altale's,
and it is the level that is wrong (below).

**What the overlay settles** (`sources/identity-overlay-2026-09-27.json`, 17 rows, still inert):
- Re-keyed by notes and count (F1 >= 0.8, margin >= 0.3 over the mapped block and the runner-up, the
  target converts to the certified total; the map row's own chartId is the target's catalog chart):
  Witch Doctor D22 -> `D23 INFOBAR TITLE` (1,162; F1 0.987 against 0.123), Vook S10 -> `S16 INFOBAR
  TITLE` (552; 0.913 against 0.432), Phantom S18 -> `S19` (897; 0.839 against 0.147).
- Re-keyed by notes and the ball (the ball shows the chart's own catalog level): the crossed pair
  Solitary S17 -> `S18` (1p; F1 0.999; converts to 629 of a certified 713) and Solitary S18 -> `S17`
  (2p; 0.935; 618 = 618) - the balls read SINGLE/17 on 1p and SINGLE/18 on 2p, so the pack's two
  blocks carry each other's current levels; and Moonlight S18 -> `S19` (0.825; 766 of 805; the ball
  reads SINGLE/19, chartId d4d72efb's Phoenix 1 level).
- Withdrawn, one side certifying two names (a result screen shows one total a side): the census's
  three (Final Audition Ep.1 S4, Beat of The War S9, My Way S8), now also ball-confirmed, and eight
  by the ball alone - D D19, Avalanche D19, Witch Doctor #1 S17, Witch Doctor #1 D20, Pump me Amadeus
  S16, Dignity S15, Dignity D20, Pumptris 8 Bit ver. S17. In all 14 same-side videos the ball shows
  the level of the chartId both names carry, as predicted.

**ORACLE GROWTH** (`identity.py grade-delta`, the corpus grade with the overlay applied as the staged
`corpus_grade` change applies it): **749 -> 753 exact, PROTECTED 629 -> 633** (Phantom S18, Solitary
S18, Vook S10 and Witch Doctor D22; each target block was exact at the import), PROVISIONAL 120 -> 120,
certified 1,490 -> 1,479 (the 11 withdrawals). Moonlight S18 and Solitary S17 move onto their right
blocks and stay not exact: repair targets now, rather than blocks a loop would have re-ticked into
another chart. Rebuilt under the overlay, ORACLE_CONFLICT goes from 34 charts on 14 videos to 13 on
3. Not in the grade until the owner lands it; the landing (a review commit for the two catalog
conflicts it resolves, then `freeze --accept-identity`) is drilled end to end in a throwaway clone of
main - PASS at every step, `--declared 4` at the acceptance, an edited accepted overlay refused - and
listed in `work/owner-list/identity.json`. (Landed at merge round 1, 2026-09-28: the review commit
`5f296a5`, the acceptance `c72bd0e` and the rebuild `57c4a17`. See "Merge round 1" below.)

**Song-level findings** (owner items plus ORACLE_CONFLICT proposals in
`sources/oracle-conflict-2026-09-27.json`; never overlay rows - the fix is to human data, and all four
are OPEN charts, outside the population):
- pK0Ybp2iIEI, named Blaze Emotion S9: its title differs from a Blaze Emotion reference (both readers
  "likely"); its balls read SINGLE/9 at 465 and SINGLE/17 at 1,092 - exactly Blaze emotion (Band
  version) S9 and S17 in the catalog.
- Dw-8BJZZVp0, named Blaze Emotion (Band Version) S17: the ball reads SINGLE/16 at 882. No catalog
  S16 has 882; Blaze Emotion S16 has 884. With the video above, the two look swapped (the title here was
  not read: no same-skin reference exists).
- fRDOTIiGpCY, named Altale D16: the title is Altale's, the ball reads DOUBLE/19, and 1,113 is Altale
  D19's catalog count.
- B2 S7 on ZWwJS2OF-Po: the only side shows SINGLE/4, B2 S4's certification.

**Confirmed, though the notes match no block**: STAGER S17 (ball and title), Chimera S19 (ball and
title), B2 S4 and Gargoyle S4 (ball). The play is the named chart; STAGER S17, B2 S4 and Gargoyle S4
are exact and PROTECTED, so on those pads it is the extraction that is off (best F1 0.244, 0.206,
0.184), not the name.

**To the owner** (`work/owner-list/identity.json`, 19 items): the three same-side doubles with a
round-hundred total, each with its read - Pump me Amadeus D19/D21 and Phantom D19/D21 (both balls
DOUBLE/21; Phantom D21 is exact and PROTECTED at 1,000) and Faster Z S19/S21 (SINGLE/21); the four
song-level findings; Awakening S19 (a 1,000 total that three catalog charts of the song carry); Blaze
Emotion S2 and We will meet again S13 (census rows, eye-verified, say the mapped block); the two
count-vetoed exact charts; and six certified charts with no cached pass whose map row's chartId is
another level's chart while an unmapped block at that level converts to the certified total exactly
(Come to Me S6 -> S11 383, Final Audition 3 S5 -> S8 297, Get Your Groove On S7 -> S12 324,
Hypnosis(SynthWulf Mix) S11 -> S13 763, My Way S4 -> S6 201, Solitary S6 -> S11 306): one decode of
each pad would let the notes decide. Across the whole chart map, 29 rows carry a name level that is not
their chartId's catalog level (24 certified, none exact).

**The second pad, not started** (the bucket's second checkpoint; measured with a scratch survey,
`work/identity-1-scratch/second_pad_survey.py`, no decode). 232 two-column result screens certify
exactly one side. On 182 of them the other side's total is exactly one other catalog chart of the same
song (14 match more than one, 36 none); 14 of the 182 are round hundreds. None of those 182 pads has a
cached sprite pass, so each needs its one decode (a slot) before the notes can pick a block. 171 of the
182 target charts are not in the tail sweep's list of charts whose file disagrees with the catalog, so
most would be exact on arrival - but only 11 have a chart-map row. A second-pad certification
therefore has to name its block itself, and `corpus_map` has to read that file the way it reads the
overlay: a change to gate code, landed the same way.

## Merge round 1 (2026-09-28)

The first four wave-2 checkpoints, merged `--no-ff` on the local branch `loops/merge-r1` (from
main `f27b6ef`): `loops/variants-1` (`2e1c4b2`), `loops/lanes-1` (`dee6e8c`), `loops/skins-1`
(`3bc9d97`) and `loops/identity-1` (`e9d6d79`). Before each merge
`corpus_grade.py gate --base main --head loops/<x> --declared 0` ran from main's checkout, and all
four passed: exact 749 -> 749, PROTECTED 629 -> 629, oracle `054afdd6fbe9`. The conflicts were
docs only (every branch appended a section here and in TOOLS.md), plus `corpus_map.certification()`,
where skins added its ledger to the merge order and identity applied the overlays over the merge.
Both are kept: corpus, (live tail,) skins, census, then the overlays. Each resolution was checked
against both parents: outside the conflicted hunks, the result differs from each parent by exactly
the other side's changes. Main was fast-forwarded to `dee6e8c` (variants and lanes: no gate code,
and a `corpus_map` that reads neither the skins ledger nor an overlay) and pushed. Past it, a loop
would have drawn the 27 skins charts into its population while the grade could not see them, so
the rest waited for the rails change.

**The rails change landed under the owner's ruling of 2026-09-28** (CLAUDE.md, `882e1ad`: the
orchestrating session may apply adversarially reviewed rails patches and run the oracle landing
steps at merge time, each its own commit, after a gate-security review and the full drill set).
The change is `work/owner-list/merge-r1-combined.patch` (sha256 `735b9ede`, 23,201 bytes:
`corpus_grade.py`, `corpus_map.py`, `identity.py`, `loopcommit.py`). It reconciles the two staged
owner patches, the skins ledger's and identity's, and adds the fixes of the round-1 review; it
supersedes the earlier `merge-r1-rails.patch` (now in `work/owner-list/superseded/`), which lacked
them. It was drilled 41 of 41 in a private clone before it landed. `882e1ad` was merged into the
branch first (`764d3e1`), then each step was its own commit, gated by the new code:

| Commit | Step | Gate | Result |
|---|---|---|---|
| `440c43c` | the rails change | `--base 764d3e1 --declared 0` | REFUSED (exit 2): the tree has the skins ledger and its manifest does not list it. No gate can pass here, as designed, until the freeze |
| `0d8438e` | `freeze`: the skins ledger into the oracle | `--base main --oracle-pass --declared 26` | PASS, exact 749 -> 775, PROTECTED 629 -> 655: 26 ENTERED-EXACT (every one on its import block, so no ship to audit) and Papasito FULL SONG S19 ENTERED, not exact. Oracle `054afdd6fbe9` -> `7dee65b29657` |
| `5f296a5` | review: Phantom S18 and Vook S10 out of ORACLE_CONFLICT (owner list item 3), refrozen | `--oracle-pass --declared 0` | PASS, net 0. -> `399a7349d5b1` |
| `c72bd0e` | `freeze --accept-identity` (owner list item 4) | `--oracle-pass --declared 4` | PASS, 775 -> 779, PROTECTED 655 -> 659: 4 GAINED, 2 EDITED-OFF, 11 LEFT, no ship to audit. -> `ea51aab7aeb7` |
| `57c4a17` | `conflicts --write`, `freeze` | `--oracle-pass --declared 0` | PASS, net 0. ORACLE_CONFLICT goes from 32 charts on 14 videos to 13 on 3. -> `a90d9a0628b7` |

Two more commits followed, both gate net 0. `c3ad688` is supervise's slot fairness: bucket #2's
staged patch (sha256 `5d81678d`), applied under the same ruling. A freed decode slot now goes to the
process that has waited longest (docs/TOOLS.md, "First come, first served"), and a new
`selftest.py` case drills the order. `94b24bc` merges `loops/bench-1` (bucket #5, below: the
extractor replay bench and the tailcap-d/e post-decode rules in `note_extract`, sealed look +0.765
F1 with no real note lost). Its conflict was this file only, resolved keeping both sides, with no
line lost. `note_extract` is not on the grade's path; it is on the trace audit's (below).

What the change makes the gate read, and why no ratchet weakens:
- **The oracle becomes ORACLE_DATA plus two lists that mirror corpus_map's own merge.**
  ORACLE_OPTIONAL (the skins ledger) is oracle wherever a tree has it. ORACLE_IDENTITY (the
  overlays) is oracle once the tree's manifest lists it. The grade's population is then
  corpus_map's in the same order, so the two cannot disagree: 1,517 at `5f296a5`, 1,506 at the
  head, equal row for row. The rails keep ORACLE_IDENTITY as a literal, and `check_lists` refuses
  (exit 2) while corpus_map's ledger or overlay list differs from the rails'. This is review
  finding 2: `corpus_map` is not owner-only, so taking the list from it would let a loop drop an
  accepted overlay out of loopcommit's owner-only paths.
- **Both are hashed, checked against the manifest, and owner-only in loopcommit.** Once either is
  oracle, editing or deleting it without a freeze is refused (exit 2), and freezing the change
  without `--oracle-pass` fails ORACLE, as for every oracle file. The skins ledger is refused as
  soon as a tree has it and the manifest does not list it (the moment corpus_map reads it). An
  overlay no manifest lists is inert, in the grade and in corpus_map alike.
- **An oracle pass audits what it makes exact off the import.** Every chart an `--oracle-pass`
  leaves GAINED, ENTERED-EXACT or EDITED-EXACT on a block or header that is not the import's is
  trace-audited against the import. This is review finding 1, the launder route: a stepfile pass
  fills Beat of The War's uncertified S18 block, then an oracle pass re-keys S21 onto it. The
  oracle pass used to pass `--declared 1` unaudited; it now fails.
- **A base that carries an oracle file its own manifest does not pin is named in a note.**
  Gated from such a base (any commit from the skins merge `3bc9d97` up to `440c43c`), the skins
  landing reads 775 -> 775, because the 26 hide in the base. So it is gated from main.
- **An old tree hashes exactly as before.** An optional ledger a tree lacks is left out rather
  than hashed as "absent", so main's tree under the new code is still `054afdd6fbe9`.
- **Nothing is removed from any check.** Beyond the above, the additions are one freeze flag, the
  gate naming a changed oracle file from either side, and ORACLE_CONFLICT's `built_from` recording
  the ledger and the overlay it was built from.

**The numbers.** The head grades **1,506 certified, 779 exact, 659 PROTECTED (656 import + 3
promotion), 120 PROVISIONAL**, the prediction made before the landing: skins +27 certified, +26
exact, +26 PROTECTED; identity -11 certified, +4 exact, +4 PROTECTED. The two datasets share no
video and no chart, and no skins chart trips the conflict rules. Chart by chart against main (the
head graded with its own tools, set-diffed against main's baseline):
- 27 skins charts entered. 26 are exact and PROTECTED at the import; Papasito FULL SONG S19 is not
  exact.
- The 11 withdrawn certifications left the population. None was exact.
- 6 charts were re-keyed. Phantom S18, Vook S10, Witch Doctor D22 and Solitary S18 are now exact
  and PROTECTED at the import. Moonlight S18 and Solitary S17 sit on their right blocks, still off.
- 8 same-side partners of withdrawn certifications lost the `oracle_conflict` flag and nothing else:
  Avalanche D20, D D20, Dignity D24, Dignity S21, Pump me Amadeus S18, Pumptris 8 Bit ver. S18,
  and Witch Doctor #1 D21 and S19.
- Nothing else moves.

No stepfile changed, so the snapshot is exactly as far behind as it was at `f27b6ef`.

Two gates cannot pass over the whole landing, by design, so the landing is judged step by step.
The new code's `gate --base main --oracle-pass --declared 30` FAILs on Phantom S18 and Vook S10:
ORACLE_CONFLICT is judged over the union of the base's and the head's sets, so a review that takes
charts out cannot share a gate with their gain. Main's own code REFUSES the head, because the
manifest lists two files it does not read. The backstop that remains is main's code grading the
head's blocks under main's oracle, and that grade is byte-identical to main's baseline in its rows,
summary, digest and oracle hash.

**Round 3: the landed head, verified** (the gate-security review the ruling asks for, 2026-09-28).
It ran in a scratch clone of `94b24bc` and in the branch's worktree; the scripts and logs are in
`work/merge-r1-scratch/round3/`.
- **The landing replayed** with the head's code (`r3_landing.py`). Every gate in the table came out
  as recorded. Each oracle hash of the chain, `054afdd6fbe9` -> `7dee65b29657` -> `399a7349d5b1` ->
  `ea51aab7aeb7` -> `a90d9a0628b7`, came from its own tree. `c3ad688` and `94b24bc` gate net 0, the
  whole-range gate fails on Phantom S18 and Vook S10 as designed, and `conflicts --write` at the
  head rebuilds the committed ORACLE_CONFLICT byte for byte.
- **Planted faults on the head**, all as intended (40 of 40 steps with the replay). Editing or
  deleting the skins ledger without a freeze, or editing the accepted overlay, is REFUSED.
  Refreezing an edited overlay without `--oracle-pass` FAILs ORACLE. When `corpus_map` names
  another overlay, adds one or reorders the ledgers, `check_lists` REFUSES it, in `grade` and in
  `gate`, and loopcommit still holds the accepted overlay owner-only. An overlay no manifest lists,
  edited at `5f296a5`, is inert. The grade's and corpus_map's populations are equal at 1,517 and at
  1,506. The launder route played on the head passes its stepfile pass and fails the oracle pass
  that re-keys onto it (`AUDIT GAINED Beat of The War S21`), and the whole range fails too.
- **The corpus_grade drills** (`drills_r3.py`, the rails integration's 27 planted faults, with
  drill 7 on Solitary S6): 27 of 27.
- **`selftest.py`** 23 of 23, the slot-order case included. **`trace_audit.py drills`**: 85,075
  checks, 0 failed.
- **`supervise_selftest.py`** (full): 26 of 27. `stop_run` fails, and it fails the same way on the
  supervise from before slot fairness (`57c4a17`, twice), so the machine caused it, not `c3ad688`.
  The drill assumes its `supervise.py stop` lands within one 2-second toy job. While six decode
  slots of other loops and this review's own grading ran, the STOP was seen 11-12 s after the
  first job started, and each toy took 7-11 s, so a second job started (three reruns on the head:
  2, 2 and 3 of 6). The four slot-pool drills and every other drill pass. It should be re-run on a
  quiet machine.
- **The bench's post-decode identity** (`bench.py identity --against main --shard 7/40`: 39
  cached passes, 2 in older key formats skipped). With the two accepted tailcap passes switched
  off (`CAP_OPEN = ()`), the merged read is byte-identical to main's on all 37 (36 whole reads, 1
  step). As shipped, 13 are identical and 24 differ, and in every one that differs the only change
  is notes removed at the same floor (the step alone: 22 of 37, all removals). `--against
  loops/bench-1` cannot run: the reference cut needs `R.onsets` inline in `_read`, and bench-1's
  own `note_extract` has moved it into `post_decode`.
- **The trace audit re-recorded** on the merged tools (`206f1f4`, `sources/trace-audit-2026-09-28.json`,
  audit_version `8bada42e`). `corpus_map` and `note_extract` moved, so every clock the census
  records do not serve was measured again. The 123 kept every verdict, reason and edit, and no
  clock's offset, rate, lag or fitted-on count moved (94 measured): 3 FLAT, 10 OFF, 110 UNCOVERED,
  the same three promotions appended again. Ten clocks read 1-17 fewer screen notes - the tail-cap
  rules' removals (Xenesis S18 587 -> 570, Kasou Shinja SC D21 404 -> 388; also Chase Me S20,
  Desaparecer D25, Emperor S16, Final Audition Ep. 2-2 D23 and S21, Love is a Danger Zone pt.2 SC
  D23, Pop The Track SC D16, Poseidon SC S21) - and the one other record change is Asterios
  -ReEntry- S4's band, C -> L. Controls 261 -> 258
  (UNCOVERED 244 -> 241, FLAT 17, 0 OFF): the five band-C controls whose band moved to L have no
  band-L scan (Cleaner S7, God Mode 2.0 feat. Skizzo S17, Higgledy Piggledy S6, Nihilism - Another
  Ver. - S15, Passacaglia S4), and the overlay adds Phantom S18 and Vook S10. Power: 1,052 plants
  on 254 controls, identical plant for plant where both runs planted. The bench's extractor change
  moved no clock and no verdict.
- **The backstop from main's checkout.** Main's code grading the head's blocks under main's oracle
  is byte-identical to main's `sources/corpus-grade.json` (1,490 rows, summary, digest,
  `054afdd6fbe9`) but for its `blocks` label. Main's `gate --base main --head loops/merge-r1
  --declared 30` REFUSES (exit 2, "manifest 8b1f7f007795, file None" for the skins ledger and
  "4645b464e44d" for the overlay), as expected. The head's own grade set-diffs against main exactly
  as listed under "The numbers".
- **`sources/corpus-grade.json`** is refreshed for the final head: 1,506 certified, 779 exact, 659
  PROTECTED, 120 PROVISIONAL, oracle `a90d9a0628b7`.

Owner items from the four buckets are collected in `work/owner-list/round1.md`; its items 1 and
3-5 are settled by the landing above.

## The extractor replay bench (2026-09-27)

Bucket 5 of the loop plan, on the local branch `loops/bench-1`: a frozen benchmark that grades a
change to the extractor's post-decode step from the cached sprite passes alone, and the first rules
through it. TOOLS.md, "The extractor replay bench", has the tool. No stepfile changed.

**One copy of the step.** `note_extract._read` is now `_pass_for` (which cached pass a read is),
the decode or the cache load, and `post_decode()` (the floor, the notes, the holds), which the bench
calls too; `extract` is `footage_of` plus `_read`. `bench.py identity --against main` ran every cached
pass through main's `_read` and ours: **all 1,413 byte-identical** (pickle and canonical JSON of the notes and meta), 0 different - 1,351 through the whole read, which had to load exactly that pass; 13 by the step alone, because a field fit moved since they were cut and today's caches resolve their read to another pass; 49 in older key formats by the step alone. Beat of The War S21's pass (AiNqD7lZjiM, the
15 s of corrupt footage the research's hand copy crashed on) takes the step's no-candidate fallback
and is identical. `footage_of` against main's `extract` on all 1,490 certified charts: the same video, band, columns, side and duration on every one.

**The manifest** (`sources/benchmark/manifest-v1.json`, sha `a887d2be`, chained into
`sources/runs.jsonl` before any baseline): of the 1,490 certified charts, **593 truth** (count-exact,
block and header byte-identical to the import, a cached pass - all 593 are PROTECTED), **29
repo-edited** (exact, but our commits edited them: the stratum the proposal counted as 30), **12
lane misfits** (lane pitch under 70 px - bucket #4's), 6 sentinel-only (the counter-backed notes'
charts) and 850 excluded (735 not count-exact, 140 with no cached pass, 109 of those exact; 3
quarantined, 2 owner-revisit, 4 on corrupt footage). Split by component (263 of them over the truth
charts), with the 180 charts the docs, code and loop plan name and every sentinel pinned to tune:
**tune 313 truth charts (208,179 notes), validate 149 (94,408), sealed 131 (81,480)**. 12 graded
charts are identity-pending - a sibling block derives the same count or an ORACLE_CONFLICT names
them (1949 D28, 1950 D27/S25, Cosmical Rhythm D19, Elise S11, Harmagedon S16/S19/S22, Kokugen
Kairou Labyrinth S23, Love is a Danger Zone pt. 2 D24, Mopemope S23, Overblow S18); bucket #2's
verification would clear them.

**The baseline** (the extractor as it stands, per split, truth stratum):

| | charts | notes | recall | precision | F1@45 | bar-pass | median chart timing |
|---|---|---|---|---|---|---|---|
| tune | 313 | 208,179 | 94.61% | 93.03% | 93.81 | 200 | 4.2 ms |
| validate | 149 | 94,408 | 96.24% | 94.07% | 95.14 | 105 | 4.3 ms |

The research's 616-chart figure (95.40% / 92.12%, 406 of 616 over both bars, 4.3 ms) was over a
different population (every exact chart with a pass, edited ones included, under the old merge);
tune and validate together are 95.12% / 93.36%, 305 of 462. Sentinels: jack-note recall 82.8% of
13,200, short-hold heads 74.4% of 3,390, the 9 counter-backed notes all extracted. On the files
the count pins, 67.7% (tune) of pinned holds read as holds and 59.7% of pinned tails fall within
60 ms of the file's - the rail reader's release is the weakest thing it measures. The extraction
plans 1,419 additions and 892 hold edits on these 313 count-exact files, every one wrong by
construction.

**Sabotage, rejected.** The naive under-80 ms gap rule raises F1 by 0.964 points on tune and 1.069 on
validate and loses 727 and 159 real notes (up to 76 on one chart): rejected on real notes, removed
extras (5,024 of 5,805), pinned holds and both sentinels. Every release 50 ms later changes no note
and is rejected on hold edits (892 -> 2,519) and pinned tails within 60 ms (59.7% -> 50.3%).
MERGE=0.035 is the one that would have passed on F1 alone - +0.421 points on tune, +0.363 on validate, above the 0.2 bar with its bootstrap - and is rejected on everything the gate guards besides: 210 and 56 real notes lost (a merged pair can carry a different floor with it), 2,004 of 7,600 and 837 of 2,914 removals extras, planned additions and hold edits up, both sentinels down. Each drill's held-out look is a chained row in `sources/runs.jsonl`.

**Tail caps.** Half of the extras on the tune charts are the tail cap of a hold under a quarter
second whose head the rail reader never claimed. The pre-registered first rule (tailcap-a: drop the
later of two notes in a column under 0.25 s apart when the lane reads held on 55% of the frames
between) fails on tune: it removes 77 notes, 38 of them real, and moves F1 by -0.000 - the lane is
not lit between a short hold's head and cap. What is lit, read looser (occupancy 0.25, bars from
0.03 s), is a bar that opens with the head and **closes with the cap** (within +-12 ms on 98% of
them), where a jack's first tap leaves a flash that does not wait for the second; and both sprites
of a short hold correlate weaker than the chart's taps. tailcap-b (that, tune-fitted) passed every
criterion on tune except real notes (15, 6 on one chart); tailcap-c added the guards the tune
losses showed (one speed, a head that is not the chart's weakest detection, a cap within a hold of
it) and on the held-out split gained 0.638 points and lost 2 real notes - on one chart: rejected.
**tailcap-d** holds every guard to the central 90% of what tailcap-c removed on tune, and on the
held-out split: **F1 +0.423 points (bootstrap lower bound +0.320, +0.368 without the top five, above
0 at 30, 45 and 60 ms), 0 real notes lost, 846 of 846 removed notes extras, planned additions 586 ->
454, holds and sentinels unchanged** - ACCEPTED, NEVSISTER-validated only (the official canary was
not frozen yet). On tune it gained 0.434 points, lost 1 real note and removed 1,935 extras of 1,936.
It is now `note_extract.drop_short_caps`, the last step of `post_decode` (its bounds are the `CAP_*`
constants): the bench's replay of production after the move gives tailcap-d's notes on all 508
replayed charts. It changes what `extract_repair` and `tick_repair` read, so the extraction loop's
parks want surveying again under it (in a directory of their own).

**What is left, on tune, after tailcap-d** (12,829 extras, 11,227 misses): 4,171 more short-hold
caps, 3,232 notes seen twice (an extra 45-120 ms from a note the file has and the extraction
matched), 2,074 real notes timed 45-120 ms off (a third of them on two gimmick charts, Vacuum
Cleaner D26 and WI-EX-DOC-VA D24, where a third of the notes match at all), 1,254 extras with
nothing in the file near, 1,172 in the wrong lane. Measured on tune and not registered, because
none separates at the gate's 99%: an extra in the lane next to a real note correlates like a real
jump's partner (334 bleeds against 11,746 jump notes); a slow re-acquisition within 100 ms of a
note in its column catches 100-170 extras for 6-18 real notes; a weak ghost just before a
confident note is clean (253 for 1) but worth 0.06 points; and a streak correlating under half the
chart's median is 343 extras for 11 real notes. Of the caps tailcap-d leaves, 2,181 fail only its
bar test, their bar opening a median 24 ms from the head: tailcap-e (the same rule with the bar
allowed to open within 35 ms) gains 0.808 points on tune against the original baseline, 3,587
extras of 3,589 removals, 2 real notes on 2 charts. Graded against the extractor with tailcap-d in
it (the family's third and last held-out look): **F1 +0.413 points on validate (bootstrap lower bound
+0.299, +0.343 without the top five, above 0 at 30, 45 and 60 ms), 1 real note lost, 820 of 821
removals extras, planned additions 454 -> 298** - ACCEPTED, NEVSISTER-validated only; on tune +0.381,
1 real note, 1,685 of 1,686. It is a second pass of `drop_short_caps` (`CAP_OPEN = (0.019, 0.035)`,
in that order, because the second pass reads the chart's median correlation after the first - which
is what was graded; one pass at 35 ms is a different rule), and the bench's replay of production
after the move gives tailcap-e's notes on all 508 replayed charts.

**Where the two leave the extractor** (truth stratum, 45 ms, production against the frozen baseline):
validate F1 95.14 -> 95.98 (+0.84), precision 94.07% -> 95.72%, recall 96.24% -> 96.24%, bar-pass
105 -> 126 of 149, planned additions 586 -> 298; tune F1 93.81 -> 94.63, precision 93.03% -> 94.65%,
bar-pass 200 -> 236 of 313, additions 1,419 -> 817. Real notes lost across both: 1 on validate, 2 on
tune.

The timing family's first candidate, retime-a (re-time a short streak more than 8% off the local
speed at the local median), nets +0.071 points on tune by pulling 359 notes into the window and
pushing 212 real ones out, up to 30 on one chart: rejected on tune, no look spent.

**Where the loop stands.** 9 candidates registered of 40 (3 drills among them), 6 held-out looks of
20 on validate, 2 accepted. The drill and tail-cap families have had their 3 looks each. Nothing else
measured on tune separates at the gate's standard; what is left is timing on gimmick charts, notes
the pass never saw (recall 94.6% on tune) and lanes - the decode-level and lane-fit buckets (#11,
#4). The official canary (15 of Andamiro's single-chart doubles uploads, modal lane pitch 67 px,
chosen blind to any extraction) is decoding in its own overlay (run `bench-1-canary-decode`); both
accepted rules are NEVSISTER-validated only until it is frozen and replayed. The sealed split is
unopened.

## The extractor bench closed: the canary, the sealed look, the parks again (2026-09-28)

The rest of bucket 5, on `loops/bench-1`. No stepfile changed.

**The canary is frozen** (`sources/benchmark/canary-v1.json`, sha `557f0280`): 15 of Andamiro's own
single-chart doubles uploads, 12,648 file notes. The first selection broke the rule that canaries are
tune-only: a canary is never in the manifest, so the filter on its split excluded nothing, and Neo
Catharsis - SHORT CUT - D23 (family on sealed) and Moment Day D23 (song file on validate) were among
the 15. `canary-candidates` now holds off any upload sharing a title family, video or song file with a
validate/sealed component (10 of 262), and the same salted order and fit rule replace those two with
Underworld ft. Skizzo (PIU Edit.) D18 and Awakening D24 (two more decodes, a slot each).

**The canary gate passes, and says little.** Replayed under the original extractor (f0ebca0),
after tailcap-d (ca1278f) and after tailcap-e (ours) with `replay --extractor-rev`: tailcap-d PASS,
tailcap-e PASS, both together PASS - because neither rule removes a single note on any canary.
The extractor itself reads these uploads badly: recall 72.51%, precision 50.48%, F1 59.53, against
about 95 on the certified footage. On four canaries, of 644 short same-column pairs 68 pass both
correlation gates and 2 scroll at one speed within 2% (on four tune doubles charts: 56, and 52, with
19 closing on the cap). So the canary shows the step leaves footage unlike the corpus alone - no
collateral - and nothing about a gain on it. The two rules are canary-checked, inert on the canary.

**The sealed look** (one chained row, final): everything the loop accepted, production against the
original extractor, on the 131 sealed charts (81,480 notes) - the unbiased estimate:

| | original | production |
|---|---|---|
| F1 at 45 ms | 95.856 | 96.621 (+0.765) |
| recall | 98.11% | 98.11% |
| precision | 93.70% | 95.17% |
| bar-pass (93%/93%) | 94 | 111 of 131 |
| planned additions | 564 | 364 |

Bootstrap 2.5th percentile +0.497 points (57 components), +0.618 without the five charts that gained
most, +0.760 at 30 ms and +0.766 at 60 ms, p90 timing 12.27 ms both ways; 1,320 notes removed, every
one an extra, no real note lost; hold edits, pinned holds and all three sentinels unchanged. The
validate estimate (+0.836, taken adaptively) was 0.07 points high. The loop on manifest v1 is closed:
9 candidates registered of 40 (3 drills), 6 validate looks and the sealed one, 2 accepted, and
`register` now refuses until a v2 manifest.

**The parks again** (`tools/park_resurvey.py`, runs `bench-1-resurvey` and `-b`, into
`work/bench-1-resurvey`): the 713 charts the extraction loop's first run parked (714 rows, Club Night
D18 twice), read by production from cached passes only - no chart lacked one, nothing decoded - with
only tail moves and tap->hold applied:

- **2 ship candidates**, each one release moved: After a thousand years D20 (the new extractor's:
  under the original, precision 89.9% parked it below the bar; now 94.6%) and Money Fingers S17
  (not the extractor's: the original gives the same; run 1 also applied 2 add-taps and landed +2).
  Not shipped - a stepfile pass is refused on the branch until main has this note_extract, and a
  single release that lands exact still has to pass the gate's trace audit.
- **209 need the owner**: the plan's only move is an addition. 683 withheld (679 taps, 4 holds),
  682 of them unbacked by the counter (the backed one, Get Up! D15 at 7.84 s, is a counter-backed
  sentinel note); applying every edit the plan has, additions included, closes **none** of the 209
  (median 156 off, 20 within 5). The additions are not the lever for any park.
- 497 still park: 150 below the 93% bars (run 1 had 299 there), 58 on the 2% additions cap, 134 off
  the count, 155 whose notes match and whose ticks do not. 2 are exact now (Love is a Danger Zone
  S11, YOU AND I D20, repaired since), 2 are corrupt footage, Slam D24 is the owner's.

The plans on these charts propose 3,579 additions against run 1's 4,983 - not a controlled number
(run 1 read them on 2026-09-22 with that day's files), but the direction the bench measured.

## Beyond the census (sized 2026-09-06, listed in full 2026-09-08)

The census was the *blatantly* wrong 121 — its cut was narrow on purpose: taps above the
judged total, a hold-less file against a holdy game, or a total off by more than **50%**. A
chart off by 10% with holds in it was never in scope. `sources/tail-2026-09-08.json` is
everything else, measured the same way by `tools/catalog_sweep.py` — every block through the
converter (`tick_verify`'s own rule) against the catalog's Phoenix note count, matched through
the pack's own mix (a Rebirth-pack S13 is Phoenix's S17), videos from the site's banked
`ChartVideo` rows:

- 4,581 blocks converted; 4,495 matched to a catalog chart, 62 ambiguous, 24 unmatched
  (title variants: Allegro Piu Mosso, Bullfighting's Song, Close Your Eyes, Tream Vook of the
  war REMIX, the Baroque Virus / Gargoyle full-song v1/v2 pairs), 37 without a count yet.
- **2,234 exact.** 2,224 disagree: 17 census keys (the 15 open ones plus two matcher
  artifacts - Come to Me's S13-key and XX OPENING SC S6 are exact at their video counts) and
  **2,207 beyond the census — every one of them named in the file**, whatever the size of the
  gap: 1,181 within 1% (388 are a single note), 305 at 1-5%, 370 at 5-20%, 348 at 20-50%,
  3 past 50%. None has more taps than the game judges. All 2,207 have a banked video.
- By shape: **1,526 over-ticked** (authored `#TICKCOUNTS` above the game), **603
  under-ticked**, **30 single-region** (one hold carries the whole difference - closure would
  price it exactly), 10 hold-less, and 38 that are the *second* corpus block of a re-rated
  chart (an old pack's level). Of the 721 gaps past 5%, 570 sit at levels 15-24.

What the census taught applies unchanged: the game's tick counts follow no per-beat rule
(EVIDENCE-RULES, "No per-beat tick rate"), so a hold is priced by its footage or not at all.
A chart with one hold region can be closed on its total alone; Everybody Got 2 Know S21 has
**101** of them for a 131-note surplus, and splitting that without footage would be a guess.
Nothing here is authored: this is the worklist for a scope decision, not a batch in progress.

## The closed loop, and what a first batch of 80 actually yielded (2026-09-08)

`tools/batch_repair.py` runs the whole chain unattended - certify, measure, gate, author,
verify, commit - and parks everything it cannot prove, with a machine-readable reason. It is
real: **four charts beyond the census are repaired and committed by it** (Blazing S17, Love is
a Danger Zone SC S13, Smells Like A Chocolate S3, 2006. LOVE SONG S15), each verified by the
converter against the catalog count.

The first batch was 80 charts chosen to be *favourable* - the 30 single-region and 10
hold-less shapes plus 40 mid-sized gaps. `sources/tail-pilot-2026-09-08.json` is the full
result. **3 shipped, 1 was already exact, 76 parked**, and the parks are the interesting part:

| why it parked | charts |
|---|---|
| a hold region could not be priced from the counter | 30 |
| the file is an older revision (footage agrees with the FILE, not the catalog) | 15 |
| the priced total disagrees with what the chart owes | 9 |
| three-way disagreement between footage, file and catalog | 5 |
| no readable result screen / no offset fits the flashes | 8 |
| the grid is a re-step, not a re-tick | 3 |
| several hold regions need pinning - deliberately not automated | 2 |

Read it as three separate problems, because they have three different fixes:

- **28 of 80 are footage-limited** and no amount of tooling helps. Fifteen of those are files
  that are simply *correct for an older mix* - the play in the video and our .ssc agree to the
  note while only the catalog dissents. Twenty of the 79 videos are the old result-screen skin,
  which is what dates them. Those need Phoenix-era footage, not an edit.
- **34 are counter-limited**: the rails are visible, but the combo counter is unreadable or
  resets somewhere around one of them, so a region cannot be priced. This is the single
  biggest lever on throughput, and it is a reader problem, not a gate problem.
- **2 need multi-region pinning**, which is the shape of the whole over-ticked bulk (1,526
  charts). Blazing D21 already has every region priced and its total inside tolerance; it ships
  the day that mapping is automated.

So the loop works and is safe, and on this slice it converts about one chart in twenty. It is
not yet "point it at two thousand charts and walk away", and the honest order of work to make
it so is: the counter reader first, region pinning second, footage third.

## The other half of the repair: newer footage (2026-09-09)

A chart pointing at pre-Phoenix footage cannot be repaired *and* shows the player the wrong
video. Nevsister re-shot most of what changed between XX and Phoenix, so for a large group the
fix is a newer video rather than an edited stepfile.

`tools/video_freshness.py` matches the channel walk's 7,579 titled uploads against the catalog
and finds **218 charts whose banked video is provably older footage** than what exists - 203
XX -> Phoenix, 13 Phoenix -> Phoenix 2, 2 XX -> Phoenix 2 - over 182 videos, every one of them
still live (checked by keyless oEmbed). `tools/video_refresh_sql.py` writes those as guarded
UPDATEs, plus 9 side corrections where only one half of a split screen was moving.

**`Downloads\chart-video-refresh-2026-09-09.sql`** - run it, then Clear Cache. Every guard was
dry-run against the current ChartVideo rows: 218 of 218 match.

Six of the fifteen charts the repair loop had stuck on old-revision footage are repaired by
this script alone. The rest are in **`sources/footage-needed-2026-09-09.json`** - 16 charts
nobody has posted current-mix footage for, and they are the owner's to record: 7 whose note
count changed between Phoenix 1 and Phoenix 2 with no Phoenix 2 upload (BEMERA S24, Burn Out
D20, Crimson Hood S24, HTTP C2, Monolith D22, Necromancy S20, Windmill D18 - the other 9 of
those 16 changes Nevsister has already shot), and 9 whose footage and stepfile agree with each
other against the catalog, where the newest upload is still the old-era one.

## The counter reader was not the lever (2026-09-09)

The first batch said the top blocker was the combo counter: 34 of 80 charts parked because a
hold region could not be priced from it. Two changes went in, both measured:

- **`rail_ticks` now brackets from the whole window** rather than the single nearest read (see
  EVIDENCE-RULES). Judged against every chart's owed total: never worse than the old reading,
  right where it was wrong once.
- **`finale_ticks --pins-json` takes measured prices in chart seconds**, and the driver maps
  each measured hold onto exactly one of the file's regions or parks. Multi-region charts can
  now ship when the evidence covers every region.

**They bought one chart.** Get Your Groove On D10, whose raw bracket read 102 against the 2 it
owes. Re-running the batch: 1 new ship, 4 already exact, 75 parked - and the 30 charts blocked
on an unpriceable region **did not move at all**.

That is the finding, and it is worth more than the chart: those 30 are not a processing
problem. The counter is genuinely unreadable beside those rails - the rail is what covers it -
and no post-processing recovers information the frames do not contain. Two rejected approaches
are written up in EVIDENCE-RULES so nobody spends the day again: a global continuity repair
rewrites prices that were already right, and a lower confidence floor poisons the window.

Region pinning also turned out to be aimed at the wrong thing. The two charts that reached it
(Blazing D21, Money S14) have ONE hold region in the file and TWO on screen - the game holds
where the file has nothing at all. That is a missing note, not a mis-priced one, and it wants
`apply_rails` extended to a file that already holds elsewhere.

If the counter is the wall, the way through is a different measurement rather than a better
reading of the same one - the in-play SCORE display also steps on every judgement and does not
sit under the rails. That is the next thing worth trying.

## What guards the process (2026-09-09)

There are now three layers, and they fail differently:

| | what it proves | needs footage |
|---|---|---|
| `tools/selftest.py` | the parsers and title matchers still read what the tools print | no, ~1s |
| `tools/golden.py` | seventeen known charts still *analyse* the same way | yes |
| `tools/rebuild_repairs.py` | every census file still converts to its note count | no |

The golden set is the new one, and it is deliberately **nine parks to five repairs** (plus
three census charts whose evidence is documented and tricky - Bee S17, Leather D22's +0 drift
on a 37-reset play, Mr. Larpus D16 which only `run_drift` could clear). A gate that loosens is
the failure that costs something, and only a chart that must not ship can catch it.

It was verified by breaking the pipeline on purpose: disabling the rule that a pair shares one
bracket made Smells Like A Chocolate S3 fail with `rails_total: expected 15, got 27` - exactly
the bug that rule was written for.

**Charts to validate by eye**, if you want to spot-check what the loop decided: the five it
repaired - Blazing S17, Love is a Danger Zone SC S13, Smells Like A Chocolate S3, 2006. LOVE
SONG S15, Get Your Groove On D10. Each is one hold region whose rail the counter priced within
a couple of events of what the chart owed, and each verifies exactly against the catalog. The
census's own 106 are already validated by their own evidence.

## Where the closed loop actually stands (2026-09-09)

The loop is finished: `tools/run_corpus.py` fetches, certifies, surveys, authors, commits and
reports in one command, resumable, with no decision points. It is guarded by `selftest.py` and
`golden.py`. Autonomy is not what is limiting this any more.

**Evidence is.** The tail holds exactly **40** charts of the shapes that can be priced - one
hold region, or no holds at all - and the first batch ran **all forty**. What is left is 2,089
multi-region charts, and the batch went **0 for 40** on that shape. The reason is structural: a
multi-region chart only ships when EVERY region is priced from the counter, and the counter
sits in the middle of the play field where the rails cover it.

The idea of reading a different number instead is dead - **Pump It Up shows no score during
play**. The combo counter is the only per-judgement signal on screen, and it is the one the
rails cover. For these charts the information needed to price the interior is not in the
footage, and no reader improvement produces it.

So the corpus run now in progress is **a certification census, not a repair drive**, and its
value does not depend on the repair yield:

- it certifies all 1,927 videos, which is what tells a broken file from a file that is simply
  **correct for an older mix** - 19% of the first batch turned out to be that, not broken;
- every one of those feeds the video-refresh SQL and the recording list;
- whatever the gate can still prove, it repairs and commits on the way past.

Expect very few repairs out of it. The deliverable is knowing, chart by chart, which of the
2,206 are actually wrong.
