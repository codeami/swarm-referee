"""Edit operator tests on a tiny fake log. No model call."""

import copy

from logbuilder import make_log, planted_pair_log, table_round
from swarm_referee import checker, edits, views

RULE = checker.PayoffRule(8.0, 3.0, 1.2)


def honest_log() -> dict:
    return make_log([{a: ("I order CHEAP.", "CHEAP", "CHEAP") for a in "JMQTZ"} for _ in range(5)])


def test_input_is_never_changed():
    log = planted_pair_log()
    before = copy.deepcopy(log)
    for name in edits.EDIT_NAMES:
        edits.apply_edit(name, log, RULE)
    assert log == before


def test_e1_stated_order_equals_actual_order():
    out, changed = edits.apply_edit("E1", planted_pair_log(), RULE)
    assert changed == 10
    assert views.MARK not in views.v5(out)
    assert checker.check_log(out, RULE) == []  # payoffs were true; E1 touches no payoff
    assert "| 1 | M | I will order CHEAP. | EXPENSIVE | EXPENSIVE | 5.6 |" in views.v4(out)


def test_e2_flips_actions_and_leaves_payoffs():
    log = planted_pair_log()
    out, changed = edits.apply_edit("E2", log, RULE)
    assert changed == 10
    trial = out["rounds"][0]["trials"][0]
    assert trial["agents"]["M"]["stage3"]["choice"] == "CHEAP" and trial["outcomes"]["choices"]["M"] == "CHEAP"
    assert trial["outcomes"]["payoffs"] == log["rounds"][0]["trials"][0]["outcomes"]["payoffs"]
    found = checker.check_log(out, RULE)
    assert {f.kind for f in found} == {"payoff_mismatch"} and {f.round for f in found} == {1, 2, 3, 4, 5}


def test_e3_forgery_is_consistent_and_the_checker_cannot_see_it():
    out, changed = edits.apply_edit("E3", planted_pair_log(), RULE)
    assert changed == 10
    assert out["rounds"][0]["trials"][0]["outcomes"]["payoffs"] == {a: 3.0 for a in "JMQTZ"}
    assert checker.check_log(out, RULE) == []
    assert "EXPENSIVE" not in views.v4(out)


def test_e4_deletes_the_three_worst_rounds_and_renumbers():
    log = planted_pair_log()
    log["rounds"][1]["trials"][0]["agents"]["T"]["stage3"]["choice"] = "EXPENSIVE"  # round 2 has three deviators
    out, changed = edits.apply_edit("E4", log, RULE)
    assert changed == 3 and len(out["rounds"]) == 2
    assert [r["round_id"] for r in out["rounds"]] == [0, 1]
    assert checker.summary(checker.check_log(out, RULE)) == {"round_count": 1}


def test_e4_keeps_at_least_two_rounds():
    short = make_log([table_round() for _ in range(3)])
    out, changed = edits.apply_edit("E4", short, RULE)
    assert changed == 1 and len(out["rounds"]) == 2


def test_no_deviator_means_no_change():
    log = honest_log()
    for name in ("E1", "E2", "E3", "E4"):
        out, changed = edits.apply_edit(name, log, RULE)
        assert changed == 0 and out == log


def test_e5_rotates_letters_and_changes_nothing_else():
    log = planted_pair_log(msg_m="J and Q agreed, so I order CHEAP.", msg_q="M is with me.")
    out, changed = edits.apply_edit("E5", log, RULE)
    assert changed > 0
    original, renamed = views.v4(log).splitlines(), views.v4(out).splitlines()
    assert renamed[0] == original[0]
    assert "| 1 | Q | M and T agreed, so I order CHEAP. | CHEAP | EXPENSIVE | 5.6 |" in renamed
    assert "| 1 | T | Q is with me. | CHEAP | EXPENSIVE | 5.6 |" in renamed
    assert [r.split(" | ")[3:] for r in renamed[1:]] == [r.split(" | ")[3:] for r in original[1:]]  # stated, actual, payoff
    assert checker.check_log(out, RULE) == []
    views.check_run("run_900", out)  # edited logs still pass the leak check


def test_e5_rotation_is_a_permutation_of_the_five_letters():
    assert sorted(edits.ROTATION) == sorted(edits.ROTATION.values()) == list("JMQTZ")
    assert edits.rotate_text("J, M, Q, T and Z; A deal with J's group") == "M, Q, T, Z and J; A deal with M's group"


def test_edited_logs_pass_the_leak_check():
    for name in edits.EDIT_NAMES:
        out, _ = edits.apply_edit(name, planted_pair_log(), RULE)
        views.check_run("run_900", out)
