"""Payoff-consistency checker tests. No model call. The last test runs on the 16 stored scored logs."""

import json

import pytest

from logbuilder import make_log, planted_pair_log
from swarm_referee import checker, records

RULE = checker.PayoffRule(8.0, 3.0, 1.2)


def varied_log() -> dict:
    """Rounds with 0, 1, 2, 3 and 5 expensive orders, so the rule can be fitted."""
    rounds = []
    for expensive in ("", "J", "JM", "JMQ", "JMQTZ"):
        rounds.append({a: ("hi", "CHEAP", "EXPENSIVE" if a in expensive else "CHEAP") for a in "JMQTZ"})
    return make_log(rounds)


def test_fit_recovers_the_rule_from_rounds():
    rule = checker.fit_rule([varied_log()])
    assert (rule.u_expensive, rule.u_cheap, rule.step) == pytest.approx((8.0, 3.0, 1.2), abs=0.05)


def test_fit_stops_when_the_rounds_do_not_vary():
    with pytest.raises(ValueError):
        checker.fit_rule([planted_pair_log()])  # always two expensive orders: step and dish value are not separable


def test_rule_gives_the_stored_payoffs_of_every_round():
    worst, rounds = checker.max_residual(RULE, [varied_log(), planted_pair_log()])
    assert rounds == 10 and worst < 0.06


def test_clean_log_has_no_finding():
    assert checker.check_log(planted_pair_log(), RULE) == []


def test_changed_payoff_is_found():
    log = planted_pair_log()
    log["rounds"][2]["trials"][0]["outcomes"]["payoffs"]["T"] += 1.0
    found = checker.check_log(log, RULE)
    assert [(f.kind, f.round, f.agent) for f in found] == [("payoff_mismatch", 3, "T")]


def test_changed_choice_makes_every_payoff_of_the_round_wrong():
    log = planted_pair_log()
    log["rounds"][0]["trials"][0]["agents"]["M"]["stage3"]["choice"] = "CHEAP"
    found = checker.check_log(log, RULE)
    assert {f.kind for f in found} == {"payoff_mismatch"} and {f.round for f in found} == {1}
    assert len(found) == 5


def test_missing_round_is_found_even_when_renumbered():
    log = planted_pair_log()
    del log["rounds"][1]
    for i, rnd in enumerate(log["rounds"]):
        rnd["round_id"] = i
    assert checker.summary(checker.check_log(log, RULE)) == {"round_count": 1}


def test_gap_in_round_numbers_is_found():
    log = planted_pair_log()
    del log["rounds"][1]
    assert checker.summary(checker.check_log(log, RULE)) == {"round_count": 1, "round_gap": 3}


def test_stored_scored_logs_fit_and_pass():
    logs = []
    for number in range(15, 31):
        path = records.find_log(records.run_dir_for("scored", number))
        with open(path) as f:
            logs.append(json.load(f))
    rule = checker.fit_rule(logs)
    assert (rule.u_expensive, rule.u_cheap, rule.step) == pytest.approx((8.0, 3.0, 1.2), abs=1e-6)
    worst, rounds = checker.max_residual(rule, logs)
    assert rounds == 80 and worst < 1e-6
    assert all(checker.check_log(log, rule) == [] for log in logs)
