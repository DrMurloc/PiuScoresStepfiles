# PiuScoresStepfiles

**The source of truth for the stepfiles behind PIU Scores chart analysis.** The annotation
pipeline reads `simfiles/`; external sources — community packs, chart videos, game patches —
are *evidence* for changing these files (or adding new charts), never truth themselves. Every
change is a commit that names its evidence, so the whole corpus has a reviewable history.

Also the custody home for the current annotated snapshot, so the live `/Admin/PiuCenter` batch
isn't a single file in someone's Downloads folder.

## Working on this repo

Start with [CLAUDE.md](CLAUDE.md) — the working rules — then:

| You want to | Read |
|---|---|
| Fix a chart | [docs/REPAIR-WORKFLOW.md](docs/REPAIR-WORKFLOW.md) |
| Understand the combo-counter evidence | [docs/EVIDENCE-RULES.md](docs/EVIDENCE-RULES.md) |
| Know what each tool does | [docs/TOOLS.md](docs/TOOLS.md) |
| Regenerate the snapshot (**owner-requested only**) | [docs/SNAPSHOT.md](docs/SNAPSHOT.md) |
| See what is fixed and what is left | [docs/STATUS.md](docs/STATUS.md) |

## Layout

| Path | What |
|---|---|
| `simfiles/` | **The canonical .ssc corpus** (677 files, pack-relative `<pack>/<song>/<file>.ssc`, covering all 4,751 matched official charts P1∪P2). Seeded unmodified from public [rayden-61/PIU-Simfiles](https://github.com/rayden-61/PIU-Simfiles) @ `cff495bd` (packs 01–17; the Phoenix 2 files are the Resistance's, published through that repo), with the Phoenix 2 v1.01, v1.02 and v1.03 songs added from the same mirror @ `bf5ed8a7`, `8fb8d5c2` and `b4b57e90`. Fixes edit in place — `git diff` is the review surface. See `simfiles/README.md`. |
| `snapshots/` | The current upload zip + its provenance note. Exactly one "current" zip; superseded ones are deleted from HEAD (history keeps them). |
| `sources/` | Evidence and worklists: the corpus manifest, the 121-chart repair census (`stepfile-video-census-*.csv`, `ssc-map.json`), footage worklist (`video-map.json`), the per-chart certification ledgers, and the corpus grade's rails — the frozen oracle (`oracle-manifest.json`), the conflict set, the quarantine and owner-revisit lists, the demotion ledger and the latest grade (`corpus-grade.json`; see docs/TOOLS.md, "The corpus grade"), the trace audit's ledger and the promotions it wrote (`trace-audit-<date>.json`, `protected-promotions.jsonl`), and the cached videos no reader can use (`footage-corrupt.json`). |
| `tools/` | Operator scripts: footage downloader, result-screen certifier, extraction tooling. Run with the `../piu-annotate/.venv` Python. |
| `videos/` | Downloaded source footage. **Gitignored** — footage is never committed. |
| `work/` | Extraction scratch (frames, intermediate JSON). Gitignored. Also the loops' shared state — slot pool, commit lock, `STOP`, run ledgers under `work/runs/` (see "Running loops unattended" in [docs/TOOLS.md](docs/TOOLS.md)). |
| `.github/` | The `Step chart release` workflow and its scripts: takes a patch's step files in and publishes a snapshot. Only the owner starts it ([docs/SNAPSHOT.md](docs/SNAPSHOT.md)). |
| `.githooks/` | `pre-push`: refuses pushes while `work/.main.lock` is held (a merge into main in progress). Enable per clone with `git config core.hooksPath .githooks`. |

## The repair loop

Evidence (certified footage per chart) → transcribe/correct the block in `simfiles/` → commit
citing the evidence → re-run the piu-annotate pipeline over `simfiles/` (P1+P2 together —
badges are corpus-relative) → `package_snapshot.py` → new zip into `snapshots/` → upload on
`/Admin/PiuCenter`. The gate for any corrected block: implied judged total (tap rows + tick
sum) reconciles with the game's `ChartMix.NoteCount` (within 1%; exact where footage certifies
exact).

## Ground rules

- Downloaded footage is never committed.
- Corpus changes always cite evidence in the commit message.
- The snapshot zip is derived analysis data in the piucenter format (the same shape
  piucenter.com has published for years), regenerated on demand by the pipeline.
