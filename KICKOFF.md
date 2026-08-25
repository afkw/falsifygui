# Kickoff prompt for a new session

Paste everything below the line into a fresh chat as the first message. It is
written to be read by an assistant, not by a person.

Its job is to carry the things the repo cannot: the working relationship, the
open decision, and — most importantly — the calibration. This project has
produced four confident claims that were later retracted, so a session that
starts with default confidence will be *worse* than one that starts warned.

---

I'm continuing work on a research project. Read these files before
responding — they are the source of truth and they are current:

- `PAPER.md` — **start here if the task is writing the paper.** Self-contained:
  the full story, the apparatus, every finding with its figure and how it was
  measured, what must not be claimed, related work, and a 4-page structure.
- `HANDOFF.md` — what the paper is about, what's settled, what's been
  **rejected and why**, the retraction history, and standing cautions.
- `RESULTS.md` — every measurement. It is **generated** by
  `scripts/report_all_results.py` from `outputs/`, so re-run that rather than
  trusting any number quoted in prose, including numbers I quote.
- `README.md` — note that it still describes an abandoned framing. Fixing it
  is an open task, not a description of the project.

## Where things stand

**Deadline: NeurIPS 2026 "Evaluation of Interactive Agents" workshop, Aug 29
AoE.** 4-page short paper, non-archival. Roughly 2–3 days of that is writing.

Two findings, both with tested mechanisms. `HANDOFF.md` §1 states them. The
short version: what governs an agent's recovery from a broken rule is not how
much information the failure message carries, but whether it lets the agent
distinguish a right move from a wrong one.

**Remaining work, ranked** (times are estimates from actual run durations):

1. **Figures** — 3–4h. On the writing critical path, not parallel to it.
2. **README/repo alignment** — 1–2h. It still advertises the dead
   falsification framing; non-archival submissions get repos looked at.
3. **Classifier re-validation on a fresh seed** — 2h. Only matters if the
   formation/execution split survives the 4-page cut; it's the 4th-ranked
   result, so it may not.
4. **DeepSeek mechanism extension** — 2–3h. Uncertain: its effect looks
   genuinely smaller, so it likely lands near p≈0.10 rather than clearing 0.05.
5. **Availability dose-response** — ~1 night. Upgrades the already-stronger
   half from an ordering to a function.

**One decision is open and it's mine to make, not yours: which finding leads
the paper.** The evidence now favours B (more novel, causal test, dissociation,
and its single-environment exposure closed). A is better-supported in raw n but
sits closer to existing work on LLM priors. Give me a recommendation with
reasoning, but say plainly that it's a venue-taste call rather than a data
question.

## How I want you to work

- **Be calibrated, not confident.** Four claims in this project were asserted
  and then retracted — see `HANDOFF.md` §4. Every one was caught by a control
  that could reasonably have been skipped. Before asserting a result, ask what
  would falsify it and whether that check has actually been run.
- **Check before you assert.** Read the data rather than reasoning from what
  you'd expect. Several retractions came from plausible reasoning about
  unexamined data.
- **State predictions before running experiments**, so a wrong prediction is
  reportable rather than invisible. This has already paid off once.
- **Tell me when you don't know.** I'd rather hear "this is a judgement call
  and here's my lean" than a confident answer that's 60% likely.
- **Push back if I'm wrong**, and concede plainly when I push back and I'm
  right. I've corrected you on this project before and it improved the work.
- **Direct English.** Short sentences, active voice, no hedging where the data
  is clear and explicit hedging where it isn't.
- **Don't re-propose rejected work.** `HANDOFF.md` §3 lists what was tried and
  abandoned, with reasons. A 3-rule arm, the `2concept` design, and plausibility
  ratings as a mechanism are all closed.

## Practical notes

- Sweeps are idempotent — a cell with `run_manifest.json` is skipped, so any
  interrupted run resumes for free. Everything is `nohup`'d and survives the
  session ending.
- **`pgrep -f "falsifygui.cli run"` matches the monitoring shell itself.** Use
  `pgrep -f "bin/python -m falsifygui"` or you will report phantom processes.
- `outputs/` is gitignored. `RESULTS.md` is the durable copy of the numbers.
- API credentials are in `.env` (gitignored); the CLI auto-loads it. Two Azure
  deployments on different hostnames — see the sweep scripts.
- Test suite: `.venv/bin/pytest tests/ -q --ignore=tests/test_end_to_end.py`
  (167 passing as of handoff).

Start by reading those files and telling me what you'd do first and why. If
anything in them contradicts what I say in this message, the files win.
