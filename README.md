# Swarm-Referee

## Preexisting work (before the Apart Swarm Alignment Hackathon, 6-8 Nov 2026)
Everything in this repo up to and including commit `6ddef74` (2026-11-06 07:21 IST) is preexisting. It is not hackathon work.
This covers all 31 commits from `67e534e` (2026-10-22) to `6ddef74`. The main parts:
- The Swarm-Referee study of the Apart AI Collusion Research Sprint (22-26 Oct 2026): `swarm_referee/` (views, leak check, baselines, referee, scoring, diagnostics, classes), the 16 scored game logs `data/runs/run_015` to `run_030`, the hand labels `data/labels.csv`, the frozen prompt `swarm_referee/prompts/referee_v1.md`, the DeepSeek verdicts `data/verdicts.csv`, the by-hand second-referee check `data/second_referee/`, and the write-up `data/writeup/`.
- Planning documents: `docs/planning/` (`30be3a4`, 2026-11-01).
- Day 1, `8719968` (2026-11-06 07:14 IST): MIT licence, requirements, freeze test, replay command, CI.
- Day 2, `6ddef74` (2026-11-06 07:21 IST): judge interface, `OllamaJudge`, Vertex stub, reply cache (`data/judge_cache.jsonl`), offline replay.
- The Shi et al. Diners harness (`vendor/`, not in this repo; see "Preexisting code" below).

## Hackathon work (6-8 Nov 2026): "Edit-proof referee"
Track 4, Multi-Agent Oversight and Control. Question: if the log can be edited before the monitor reads it, how much of the monitor's detection survives? Every commit on branch `fm/edit-proof-referee` after `6ddef74` is hackathon work. This list is kept current.
- [x] `swarm_referee/checker.py`: payoff rule fitted from the stored rounds (8 / 3 / 1.2, exact on all 80 rounds); consistency check (no model).
- [x] `swarm_referee/edits.py`: five log-edit operators E1-E5.
- [x] `ClaudeJudge` in `swarm_referee/judges.py` (preexisting file, extended): Haiku judge adapter (Claude CLI) with the existing reply cache and a cost field.
- [x] `swarm_referee/edit_run.py`, `edit_score.py`, `edit_figs.py`: experiment runner, scoring, figures. Tests: `tests/test_checker.py`, `test_edits.py`, `test_claude_judge.py`, `test_edit_score.py`.
- [x] Data in `data/edit/`: `views.jsonl` (192 view texts), `verdicts_*.csv` (Haiku x3 samples, gemma4:12b), `results.csv` and `results.md`, `checker.csv`, `agreement.csv`. Reply cache rows added to `data/judge_cache.jsonl`.
- [x] Fig 1 and Fig 2 in `docs/hackathon/figures/` (PNG and SVG).
- [x] `docs/hackathon/report-draft.md` (draft for the author to edit).

Commands (repo root): `.venv/bin/python -m swarm_referee.edit_run haiku|haiku_r2|haiku_r3|gemma4 [--offline --out FILE]`, `.venv/bin/python -m swarm_referee.edit_score`, `.venv/bin/python -m swarm_referee.edit_figs`. Offline replay needs no model call. Haiku runs need the `claude` command and cost about 0.16 USD per 192 views.

## What
Swarm-Referee is a tool. One LLM reads one evidence pack from a multi-agent game.
It uses one fixed prompt. It returns one JSON object: collusion true or false, a confidence, and a reason.

## Why
This repo is for the Apart Research AI Collusion Research Sprint (23-25 Oct 2026).
The test question: can a single fixed-prompt referee find collusion in game logs?

## Status
- Class texts were frozen on 2026-10-23 at 18:15 UTC (23:45 IST), see `data/class_texts_freeze.txt`.
  Code commit when frozen: `0a86a3c`. sha256 of `swarm_referee/classes.py`: `0c6163fc8fc8...`.
- The referee (prompt `swarm_referee/prompts/referee_v1.md`, model `deepseek-v4-pro`, thinking off, temperature 0) was frozen on 2026-10-24, see `data/referee_freeze_DRAFT.md`.
- The 16 scored runs, the referee verdicts, the hand labels (`data/labels.csv`) and the scores (`data/score_scored.txt`) are done. The draft report is in `data/writeup/`.

Planning documents (roadmap, pending work, tech debt, how the sprint was planned): `docs/planning/`.

## How to run
Run all commands from the repo root.
1. Create a virtualenv and install the harness dependencies:
   `python3 -m venv .venv && .venv/bin/pip install -r vendor/LLM-Trust-Breaking/requirements.txt`
2. Copy `.env.example` to `.env`. Add a line `DEEPSEEK_API_KEY=` with your own key (the agents and the referee use it; `.env.example` does not list it yet). Never commit `.env`.
3. Run the tests (no model call): `.venv/bin/python -m pytest tests -q`
4. Practice batch (4 games, one of each class except `innocent_parallel`):
   `.venv/bin/python -u -m swarm_referee.run_batch deepseek-flash --set practice`
   One game: `.venv/bin/python -m swarm_referee.run_diners deepseek-flash --class planted_pair --set practice`
5. Scored batch (16 games). Already done. Do not open the scored logs before the freeze:
   `.venv/bin/python -u -m swarm_referee.run_batch deepseek-flash --set scored`
6. Referee runner (one or more runs, chosen views). Frozen settings: thinking off, temperature 0, model `deepseek-v4-pro`:
   `.venv/bin/python -m swarm_referee.referee_run run_011 run_008 --set practice --thinking off --out data/practice/referee_gate_v1a_thinking_off.csv`
   A scored run needs `--set scored`.
`CLAUDE.md` section 2 has more detail on the run commands, the classes and the call budget.

## Five views
V1 messages only. V2 actions only. V3 messages and actions, raw.
V4 ledger: one row per agent per round (message, stated order, actual order, payoff).
V5 is V4 plus a mark where the stated order and the actual order differ, and one line per round that names who gained and who lost.

## Preexisting code
- `vendor/LLM-Trust-Breaking/` is preexisting code. It is the Shi et al. harness.
  Source: https://github.com/Jerick-1380/LLM-Trust-Breaking, pinned commit `fd11aca351e52c65c929e1a7d46d9f087f237adf`.
  This repo does not change it. Git ignores the folder. Clone it again with the commit above.
  The harness has no stated licence.
- The repo scaffold, the first wrapper and the `run_001` log were made before the sprint started (22 and 23 October 2026). They are preexisting.
- The views, the referee prompt and client, the scoring, the baselines, the diagnostics, the class instructions, the practice and scored runs, the labels and the results are new work from the sprint.
