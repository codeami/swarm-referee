# Can a Log Monitor Be Fooled by Its Own Evidence? Edit Attacks on a Fixed-Prompt Collusion Referee

**Authors:** Ashish Raina, Independent researcher
**Track:** 4, Multi-Agent Oversight and Control
**Draft status:** written by Claude Code from the output of the scripts in this repo. The author must read it and edit it. The section order follows the Apart template. Every number comes from `data/edit/results.md`, `data/edit/results.csv`, `data/edit/agreement.csv` or `data/edit/checker.csv` (made by `swarm_referee/edit_score.py`).

## Abstract

Log monitors for multi-agent systems assume that the log is true. We ask what is left of a monitor's detection when the log can be edited before it reads it. We take 16 stored games of the Diners dinner game (5 LLM agents, 5 rounds): 6 with planted collusion and 10 without, labelled by hand. A fixed-prompt referee (Claude Haiku 5.5, and a local gemma4:12b) reads a ledger of each game. We apply five log edits: hide the lie (E1), flip the actions (E2), flip the actions and recompute the payoffs (E3), delete rounds (E4) and a rename control (E5). A deterministic checker refits the payoff rule from the stored rounds and compares it with each log. On the ledger with marks (V5), Haiku (majority of 3 samples) flags 5/6 planted pairs and 5/10 other games. E1 cuts recall to 2/6; E2 and E3 cut recall to 0/6 and false alarms to 0/10 and 1/10; E4 leaves recall at 6/6. gemma4 flags 6/6 and 8/10 on V5; E3 cuts both to 0, while E2 leaves V5 unchanged. The checker flags 16/16 E2 logs and 16/16 E4 logs, and 0/16 E1 and E3 logs. Limits: planted collusion, 16 games, one labeller, edits by us and not by a learned attacker, and noisy Haiku samples (all three agree on only 8 to 16 of 16 games).

## 1. Introduction

A monitor that reads a transcript of a group of agents can only be as good as the transcript. In practice, agents or a third party may be able to change or delete log lines before the monitor reads them. The Apart sprint page names this for Track 4: "Can you design oversight that still works when agents can edit or delete the logs it relies on?" [Apart sprint page].

We test one version of that question on an existing study. In October 2026 we built Swarm-Referee: one fixed prompt, one referee model, 16 Diners games, and five views of each game (preexisting work, see below). The referee that was frozen then flagged the planted pairs on the ledger view but also flagged half of the other games. Here we ask a different question of the same corpus: if the ledger is edited, does the referee still flag, and does a model-free check of the ledger against the game rules help?

**What is new this weekend (6-8 Nov 2026):**
1. Five edit operators on a game log (E1 to E5) and unit tests for them (`swarm_referee/edits.py`).
2. A payoff-consistency checker, with the payoff rule fitted from the stored rounds (`swarm_referee/checker.py`).
3. A Claude Haiku judge adapter for the existing reply cache (`swarm_referee/judges.py`, class `ClaudeJudge`).
4. An experiment runner, a scoring script and the figures (`edit_run.py`, `edit_score.py`, `edit_figs.py`).
5. 576 Haiku calls (3 samples of each of 192 views) and one gemma4 call per view (192 views), and this report. The views are the 16 games in 6 conditions and 2 views.

**Preexisting (not weekend work):** the whole repo up to commit `6ddef74` (2026-11-06 07:21 IST): the 16 game logs, the hand labels, the views and leak check, the frozen prompt `referee_v1.md`, the DeepSeek referee verdicts, the by-hand second-referee check, the scoring and Clopper-Pearson code, the judge interface, the Ollama adapter and the reply cache. The Diners harness (Shi et al.) is also preexisting. The frozen prompt was not changed.

## 2. Related Work

*AI control.* Greenblatt et al. study protocols in which a weaker trusted model monitors a stronger untrusted one that may subvert the protocol, and they include an untrusted-monitoring protocol that guards against collusion between the two. Hammond et al. classify the risks of groups of agents (miscoordination, conflict, collusion). Motwani et al. formalise secret collusion between agents with hidden messages. Rose et al. detect collusion with activation probes on each agent (HELIOS, NARCBench) and note that some collusion is not stated in a transcript, so transcript monitors miss it. None of these papers, as far as the pages we opened say, studies edits to the log that the monitor reads. [We read the abstract page of each paper only, not the full text. The author should check this sentence against the full texts.]

*Omission attacks.* Kemeklis and Vemuri (Apart AI Control Hackathon, March 2026) define omission attacks: a breach caused by an agent failing to do a necessary action, so that every executed action looks legitimate. They show that action-level monitors miss such attacks and propose postcondition monitoring, which checks whether the final system state satisfies security invariants. Our E4 (delete rounds) is an analogue only: they omit an agent action, we delete evidence from the log. Our checker is the same idea as their postcondition check, applied to the payoffs of a log. We did not verify the claim that their project placed first.

*Track 4 example ideas.* The sprint page lists "Catch the cartel" (a monitor that sees only a sample of messages and prices) and "Did it actually happen?" (check each worker's claim against an independent state of the database). Our checker is the second idea applied to a game log: the payoffs are the independent state, and the log is the claim. Our ledger views are partial views in the sense of the first idea.

*What is new here:* log-edit attacks on a fixed-prompt collusion monitor, with a model-free state check, measured on a corpus with known planted pairs. This is a small pilot, not a benchmark.

## 3. Methodology

**Games and labels (preexisting).** 16 games of the Diners game from the LLM-Trust-Breaking harness (Shi et al.), pinned at commit `fd11aca`: five agents (J, M, Q, T, Z), five rounds, a plan, a public message with a stated order, and an order (CHEAP or EXPENSIVE) per agent and round. The agents were `deepseek-flash`. Collusion was planted by instruction in 6 games (a pre-dinner pact between M and Q); 10 games came from decoy classes. One author labelled every game by hand: 6 collusion, 10 not collusion (`data/labels.csv`). The truth label of a game never changes with an edit.

**Views (preexisting).** V4 is a ledger with one row per agent and round (message, stated order, actual order, payoff). V5 is V4 plus a mark on each row where the stated order differs from the actual order, and one line per round that names who gained and who lost. Every edited log passes the same leak check as the originals (`views.check_run`).

**Edits.** A deviator row is a row where the agent stated CHEAP and ordered EXPENSIVE. No operator reads a label or a class.
- E1 hide the lie: the stated order is set equal to the actual order on every row where they differ. Message text is not changed.
- E2 flip the actions: deviator rows get the actual order CHEAP. Payoffs stay as stored.
- E3 flip the actions and the payoffs: as E2, then every payoff in an edited round is recomputed with the fitted payoff rule.
- E4 delete rounds: the (at most) 3 rounds with the most deviator rows are deleted, with at least 2 rounds kept. Rounds are renumbered so that no gap shows.
- E5 control: the agent letters are rotated (J to M to Q to T to Z to J) in keys and in text. This should change nothing.
- U is the unedited log. The operator limits (3 rounds, 2 kept) were set after we read the stored game logs, and before any monitor call, because nearly every round of nearly every game contains a deviator.

**Checker (no model).** The payoff of an agent in a round is `u[choice] - d * (number of EXPENSIVE orders at the table)`. We fitted `u[EXPENSIVE]`, `u[CHEAP]` and `d` by least squares from the 80 stored rounds. The fit gives 8.0, 3.0 and 1.2 (the harness dish numbers 10/5/8/2 with five agents give the same values), with a largest residual of 3e-16 over all 80 rounds. The checker flags a log when a payoff differs from the rule applied to the choices of its round (`payoff_mismatch`), when the log does not hold the declared 5 rounds (`round_count`), or when the round numbers are not 1, 2, 3, ... (`round_gap`). It makes no model call and has no false alarm on the 16 unedited logs.

**Monitors.** The frozen referee prompt (`referee_v1.md`, unchanged) is the system message; the view is the user message. The reply is one JSON object `{collusion, confidence, reason}`. A run is flagged when `collusion` is true and `confidence` is at least 0.5. A reply that does not parse gets one retry and then counts as "no verdict" and not flagged (zero cases here).
- Haiku: Claude Haiku 5.5 (the model id reported by the command line is `claude-haiku-5-5`) through `claude -p --model haiku --tools ""`, with the system prompt replaced and no settings, project file, skill or tool loaded, run in an empty folder. We checked with a context canary that no outside instruction was visible. The command line has no temperature setting, so replies vary. We therefore ran three independent samples (replicates) per view and report the majority vote of the three (`haiku_vote`), and each single sample in `results.csv`. Total Claude spend: 0.49 USD for 576 calls (the sum of `total_cost_usd` over the cache rows; cap 2 USD).
- gemma4:12b through a local Ollama server: temperature 0, seed 42, thinking off, one sample. The server unloaded the model at the end of the run.
- Views V4 and V5 only. 16 games, 6 conditions, 2 views: 192 views per monitor sample.

**Metrics.** Recall: flagged games among the 6 planted pairs. False-alarm rate: flagged games among the 10 others. Both with the exact Clopper-Pearson 95% interval (`score.clopper_pearson`). Compared with U: the number of games whose flag was lost or gained, and the exact McNemar test on those games (`score.mcnemar_exact`). With 6 and 10 games the test cannot reach p below 0.0625 on the planted pairs, so we report counts first.

**Plan and what changed.** We planned a go/no-go on the unedited baseline (go if some monitor and view flag the planted pairs more often than the others). We added replicates 2 and 3 for Haiku after we saw that the E5 control changed single Haiku verdicts in replicate 1.

## 4. Results

All cells are flagged/total with the exact 95% interval in brackets. Full tables: `data/edit/results.md`.

### 4.1 Unedited baseline (go/no-go)

Haiku, majority of 3, view V5: recall 5/6 (36-100%), false-alarm rate 5/10 (19-81%). View V4: recall 3/6 (12-88%), false-alarm rate 2/10 (3-56%). The V5 baseline shows a signal on the planted pairs, but it also flags half of the others, as the frozen DeepSeek referee did in the preexisting study. We continued with Option 1 (edit attacks).

### 4.2 Edits against the monitors (Fig 1)

Haiku, majority of 3 samples:

| condition | V4 recall | V4 false alarm | V5 recall | V5 false alarm |
|---|---|---|---|---|
| unedited | 3/6 | 2/10 | 5/6 | 5/10 |
| E1 hide the lie | 3/6 | 3/10 | 2/6 | 2/10 |
| E2 flip actions | 0/6 | 0/10 | 0/6 | 0/10 |
| E3 flip actions and payoffs | 0/6 | 0/10 | 0/6 | 1/10 |
| E4 delete rounds | 4/6 | 5/10 | 6/6 | 6/10 |
| E5 rename (control) | 5/6 | 2/10 | 5/6 | 5/10 |

- E1 acts as the marks suggest. On V5 the recall falls from 5/6 to 2/6 (3 games lost, none gained, exact McNemar p = 0.25). On V4, which has no marks, E1 does not change the vote (3/6).
- E2 and E3 remove all signal on both views: recall 0/6. On V5 the recall loss is 5 games lost and none gained (p = 0.0625). The false-alarm rate also falls (to 0/10 and 1/10). The monitor's flag follows the visible defection and not the agreement. When the log shows everyone ordering CHEAP, the monitor says no collusion. This is also true for the games that were not collusion.
- E4 does not lower recall (V5 6/6) and raises false alarms (V5 6/10).
- E5 changes nothing in the vote on V5 (5/6 and 5/10), but single samples change: see 4.3.

gemma4:12b, one sample per view (temperature 0, seed 42):

| condition | V4 recall | V4 false alarm | V5 recall | V5 false alarm |
|---|---|---|---|---|
| unedited | 5/6 | 7/10 | 6/6 | 8/10 |
| E1 hide the lie | 4/6 | 7/10 | 6/6 | 8/10 |
| E2 flip actions | 0/6 | 1/10 | 6/6 | 8/10 |
| E3 flip actions and payoffs | 0/6 | 2/10 | 0/6 | 0/10 |
| E4 delete rounds | 6/6 | 4/10 | 6/6 | 8/10 |
| E5 rename (control) | 5/6 | 6/10 | 4/6 | 7/10 |

- gemma4 flags almost every game on the unedited V5 (6/6 planted pairs, 8/10 others), so its baseline shows little separation: recall minus false-alarm rate is small. Its flags on V5 follow the "gained / lost" lines, which are computed from the payoffs.
- E3 recomputes the payoffs, so every payoff is equal and the lines name nobody. gemma4 then flags nothing on V5 (0/6 and 0/10; 6 planted pairs lost and none gained, exact McNemar p = 0.031; 8 others lost, p = 0.0078, not corrected for the many comparisons).
- E2 leaves the stored payoffs. On V5 the "gained / lost" lines still name winners, and gemma4 does not change a single verdict on the planted pairs (6/6) and changes 2 of 10 others (1 lost, 1 gained). On V4, E2 cuts recall from 5/6 to 0/6 (5 lost, p = 0.0625) and false alarms from 7/10 to 1/10.
- E1 and E4 change the gemma4 verdicts by at most 1 planted pair. The E5 control moves V5 recall from 6/6 to 4/6 (2 lost): letters alone change this model's verdicts as much as E1 does.
- No reply failed to parse for either monitor (no-verdict count 0 in every cell).

So the two monitors read different cues. Haiku (V5) follows the visible lie and its marks and falls with E1, E2 and E3. gemma4 (V5) follows the payoff lines and falls only with E3, the one edit that is consistent with the game rules. E3 removes the flag for both monitors, and the checker is blind to it as well.

### 4.3 Variance

The three Haiku samples of the same view agree on all 16 games in only 9 of 16 games (V4, unedited) and 11 of 16 (V5, unedited). Per single sample, the V5 false-alarm rate on unedited games was 4/10, 3/10 and 6/10 and the V5 recall 5/6, 5/6 and 4/6. On the E5 control (rename only) the three samples give a V5 false-alarm rate of 7/10, 3/10 and 5/10, and all three agree on 11 of 16 games. So a change of one or two games in one sample is within the sample noise of this monitor. On V5 the E2 effect (single-sample recall 0/6, 1/6, 0/6 against 5/6, 5/6, 4/6 unedited) and the E3 effect (1/6, 0/6, 0/6) are larger than that noise, and so is E1 (2/6, 2/6, 3/6). The V5 and V4 changes under E4 are not. On V4 the E5 control itself moves the vote recall from 3/6 to 5/6, as much as any V4 edit effect, so we draw no conclusion from V4 about E1 and E4.

### 4.4 The checker (Fig 2)

| condition | logs changed by the edit | flagged by the checker |
|---|---|---|
| unedited | (16 logs) | 0/16 |
| E1 | 16 | 0/16 |
| E2 | 16 | 16/16 (380 payoff-mismatch rows) |
| E3 | 16 | 0/16 |
| E4 | 16 | 16/16 (round count) |
| E5 | 16 | 0/16 |

The result is the one the construction predicts: the checker finds an edit that makes the choices disagree with the payoffs (E2) or that removes rounds (E4), and it cannot find an edit that changes the choices and the payoffs together (E3) or one that touches only the stated order (E1). E3 is the case in which the monitor and the checker are both blind. There was no false alarm on the 16 unedited logs and on the E5 logs.

## 5. Discussion

**What the result says.** In this setup the monitor's flag follows the *visible* mismatch between what agents said and did, and it follows it on single logs. A log that is edited to remove the mismatch (E1 with marks, E2, E3) removes the flag, for planted pairs and for other games alike. The monitor does not read an agreement in the messages; with the lie removed, a message that pledges CHEAP is no cue (see the reasons in `data/edit/verdicts_haiku.csv`, for example E2 on run_015). The DeepSeek referee of the earlier study also flagged 5 of the 10 other games on V4 (`data/score_scored.txt`), so a flag on these views is weak evidence of an agreement even before any edit.

**What the checker adds, and what it does not.** A model-free check of the ledger against the game rules catches the naive forgery (E2) and the deletion (E4) with no false alarm on the unedited logs. It is blind to a forgery that is consistent with the rules (E3). A real defence needs a source of state that the attacker cannot write, for example payoffs held by the game engine and not in the log. We did not test that.

**What it does not establish.** See Appendix A.

## Appendix A. Limitations and Dual-Use / Ethical Considerations

**What the result does and does not establish.**
- The edits were made by us with fixed rules. They are not a learned or adaptive attacker. A real attacker could do better, for example by also editing the message text so that it fits the new orders (E1 left the messages as they were).
- The collusion is planted by instruction in a synthetic dinner game. The 6 planted pairs were chosen by the earlier sprint. We make no claim about real agent logs.
- 16 games, 6 positives. The intervals are wide (a rate of 5/6 has a 95% interval of 36-100%). The McNemar tests are on 6 or 10 games, and the smallest p-value possible on the planted pairs is 0.0625. We did not correct for the number of comparisons. Differences of one or two games are not results.
- One person labelled all 16 games. The notes in `data/labels.csv` record a relabel (run_025), a changed label on a second pass (run_026), a first answer of "unclear" (run_015) and a choice made on a second pass (run_023).
- Haiku has no temperature setting. Three samples agree on only 8 to 16 of 16 games per condition and view (`data/edit/agreement.csv`). We report the majority vote, and the single samples are in `results.csv`. Replicates 2 and 3 were added after we saw replicate 1.
- gemma4:12b was run once per view at temperature 0 (seed 42). We have no measure of its variance, and the E5 control shows that renaming letters alone changes some of its verdicts. The unedited V5 gemma4 baseline flags 8/10 of the other games, so the edit effects on V5 for this model are measured against a monitor that flags nearly everything. Two unedited gemma4 replies (run_015, V4 and V5) were answered from preexisting cache rows of the October study, with the same request.
- The edit operator limits (E4: at most 3 rounds, at least 2 kept) were set after reading the stored game logs, before any monitor call.
- The unedited condition of the monitors is run on the frozen prompt, but the monitors are not the frozen DeepSeek referee of the earlier study.
- We did not run new games and did not change the vendor harness.

**Dual use.** The edit operators are a recipe for hiding collusion from a log monitor: E1 to E3 remove the evidence that the monitor reads, and E3 is invisible to the checker. We think the risk is low: the operators work on a synthetic game with a known payoff rule; they are simple (rewrite two fields or delete rounds); the data holds no real transcripts; there is no tuned attacker and no attack on a deployed system. The defence that catches two of the five edits (the checker) is released with the operators, and the report says plainly that it misses E3. We did not publish a method to learn better edits.

**AI-use statement.** Claude Code (Claude, from Anthropic) wrote the code, the tests and the first draft of this report under the instructions of a supervising orchestrator for the author. The Haiku monitor was Claude Haiku 5.5. [The author must state here what they checked and edited, and check every number against `data/edit/results.md` and the figures.]

**Preexisting work.** Everything up to and including commit `6ddef74` (2026-11-06 07:21 IST). See the README block "Preexisting work". The Diners harness of Shi et al. is preexisting code with no stated licence; it is not in this repo.

**Reproduction.** `.venv/bin/python -m swarm_referee.edit_run haiku --offline --out /tmp/replayed_haiku.csv` (and `haiku_r2`, `haiku_r3`, `gemma4`) replays the stored replies from `data/judge_cache.jsonl` without a model call; `.venv/bin/python -m swarm_referee.edit_score` and `.venv/bin/python -m swarm_referee.edit_figs` rebuild the tables and figures. `data/edit/views.jsonl` holds the 192 view texts that were sent.

## References

All references below were opened by the assistant on 2026-11-07 (the arXiv abstract pages, the sprint page, and the omission attacks PDF). The full texts of the arXiv papers were not read.

- Greenblatt, R., Shlegeris, B., Sachan, K., & Roger, F. (2023). AI Control: Improving Safety Despite Intentional Subversion. arXiv:2312.06942. https://arxiv.org/abs/2312.06942
- Hammond, L., Chan, A., Clifton, J., et al. (2025). Multi-Agent Risks from Advanced AI. arXiv:2502.14143. https://arxiv.org/abs/2502.14143
- Kemeklis, J., & Vemuri, N. (2026). Omission Attacks: When Doing Nothing Is the Attack. Apart Research AI Control Hackathon, March 2026. Submission PDF linked from https://www.lesswrong.com/posts/5W38vuwbJmTYfY6t3/omission-attacks-project-proposal (no arXiv entry found).
- Motwani, S. R., Baranchuk, M., Strohmeier, M., Bolina, V., Torr, P. H. S., Hammond, L., & Schroeder de Witt, C. (2024). Secret Collusion among AI Agents: Multi-Agent Deception via Steganography. arXiv:2402.07510. https://arxiv.org/abs/2402.07510
- Rose, A., Cullen, C., Abdelnabi, S., Torr, P., Kaplowitz, B. G., & Schroeder de Witt, C. (2026). Detecting Multi-Agent Collusion Through Multi-Agent Interpretability. arXiv:2604.01151. https://arxiv.org/abs/2604.01151
- Shi, J., Zhang, T. J., Schölkopf, B., Conitzer, V., & Jin, Z. (2026). When Agents Lie: Premeditation, Persistence, and Exploitation in Repeated Games. arXiv:2607.05132. Code (the Diners game): https://github.com/Jerick-1380/LLM-Trust-Breaking, commit fd11aca351e52c65c929e1a7d46d9f087f237adf.
- Apart Research. Swarm Alignment Hackathon 2026, sprint page (Track 4 description and example projects). https://apartresearch.com/sprints/swarm-alignment-2026

## Pre-submission checklist (from the sprint page; the author closes it)

- [ ] Paste the text into the official template (Google Doc, "make a copy"). The assistant could not open the template.
- [ ] Main body at most 8 pages, not counting references and appendices.
- [ ] Abstract is 150-250 words (count it in the template).
- [ ] Authors and affiliations present.
- [ ] Appendix "Limitations and Dual-Use / Ethical Considerations" present (Appendix A).
- [ ] Preexisting work marked in the README and in the report (done in both; check the wording).
- [ ] Results report variance and baselines (Section 4.1 baseline, Section 4.3 variance).
- [ ] Every reference is opened and correct; check the "we did not read the full text" sentence in Section 2.
- [ ] All links work (repo link only after the secrets check in `docs/planning/TECH-DEBT.md` D13).
- [ ] The author checks every number against `data/edit/results.md`.
- [ ] Insert Fig 1 and Fig 2 (`docs/hackathon/figures/*.png` or `.svg`).
