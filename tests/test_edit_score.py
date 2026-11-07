"""Edit-experiment scoring and runner tests on fake rows and fake logs. No model call."""

from logbuilder import make_log, planted_pair_log
from swarm_referee import edit_run, edit_score, referee
from test_checker import varied_log


def rows_for(flags: dict, cond: str, view: str = "V4") -> list:
    return [{"monitor": "m", "run_id": r, "condition": cond, "view": view,
             "status": referee.FLAG if f else referee.NOT_FLAG} for r, f in flags.items()]


def test_recall_false_alarm_and_flips_against_the_unedited_condition():
    truth = {"run_a": True, "run_b": True, "run_c": False, "run_d": False}
    rows = rows_for({"run_a": True, "run_b": True, "run_c": True, "run_d": False}, "U")
    rows += rows_for({"run_a": False, "run_b": True, "run_c": False, "run_d": False}, "E1")
    out = {(r["condition"], r["group"]): r for r in edit_score.monitor_rows("m", rows, truth)}
    assert (out["U", "planted_pair"]["flagged"], out["U", "others"]["flagged"]) == (2, 1)
    assert (out["E1", "planted_pair"]["flagged"], out["E1", "others"]["flagged"]) == (1, 0)
    assert (out["E1", "planted_pair"]["lost_vs_U"], out["E1", "planted_pair"]["gained_vs_U"]) == (1, 0)
    assert (out["E1", "others"]["lost_vs_U"], out["E1", "others"]["gained_vs_U"]) == (1, 0)
    assert out["E2", "others"]["rows"] == 0  # a condition not run yet has no rows


def test_no_verdict_counts_as_not_flagged_and_is_counted():
    truth = {"run_a": True}
    rows = [{"monitor": "m", "run_id": "run_a", "condition": "U", "view": "V4", "status": referee.NO_VERDICT}]
    row = [r for r in edit_score.monitor_rows("m", rows, truth) if r["condition"] == "U"][0]
    assert (row["flagged"], row["no_verdict"]) == (0, 1)


def test_majority_vote_and_agreement_over_three_replicates():
    flags = [{"run_a": True, "run_b": False}, {"run_a": True, "run_b": True}, {"run_a": False, "run_b": False}]
    reps = [rows_for(f, "U") for f in flags]
    vote = {r["run_id"]: r["status"] for r in edit_score.vote_rows(reps)}
    assert vote == {"run_a": referee.FLAG, "run_b": referee.NOT_FLAG}
    assert edit_score.agreement_rows(reps) == [{"condition": "U", "view": "V4", "cells": 2, "unanimous": 0}]
    assert edit_score.vote_rows([reps[0], reps[1][:1], []]) == []  # a cell missing from a replicate is dropped


def test_checker_rows_find_e2_and_not_e3():
    logs = {"run_a": planted_pair_log(), "run_b": varied_log()}
    out = {(r["condition"], r["group"]): r for r in
           edit_score.checker_rows(logs, {"run_a": True, "run_b": False})}
    assert out["U", "planted_pair"]["flagged"] == 0
    assert out["E2", "planted_pair"]["flagged_of_changed"] == 1 and out["E2", "planted_pair"]["changed"] == 1
    assert out["E3", "planted_pair"]["flagged_of_changed"] == 0
    assert out["E4", "planted_pair"]["round_count"] == 1
    assert out["E5", "planted_pair"]["flagged"] == 0


def test_build_items_covers_every_condition_and_view_and_passes_the_leak_check():
    from swarm_referee import checker
    logs = {"run_a": planted_pair_log()}
    items = list(edit_run.build_items(logs, checker.PayoffRule(8.0, 3.0, 1.2)))
    assert len(items) == len(edit_run.CONDITIONS) * len(edit_run.EDIT_VIEWS)
    assert {i["condition"] for i in items} == set(edit_run.CONDITIONS)
