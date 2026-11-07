"""Payoff-consistency checker. No model call.

The Diners payoff is a function of the choices of the round: an agent that orders dish c earns u[c], and every
agent pays d for each EXPENSIVE order at the table:  payoff_i = u[choice_i] - d * (number of EXPENSIVE orders).
The three numbers are fitted here by least squares from the stored rounds (not copied from the vendor code),
and the fit is tested on every round. The harness default (dish numbers 10/5/8/2, five agents) gives
u[EXPENSIVE] = 8, u[CHEAP] = 3, d = 1.2.

check_log() compares a log with the rule. It reports:
  payoff_mismatch  a row whose payoff differs from the rule applied to the choices of its round
  round_count      the log does not hold the declared number of rounds (the game length is a game setting,
                   not a log field, so a deleted round is found even when the round numbers were renumbered)
  round_gap        the round numbers are not 0, 1, 2, ... in order
It cannot find a forgery that changes the choices and the payoffs together (edit E3 in edits.py).
"""

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

EXPENSIVE, CHEAP = "EXPENSIVE", "CHEAP"
DECLARED_ROUNDS = 5  # CLAUDE.md constants: 5 rounds per game
TOLERANCE = 0.05  # payoffs are stored with one decimal


@dataclass(frozen=True)
class PayoffRule:
    u_expensive: float
    u_cheap: float
    step: float  # d: what each EXPENSIVE order at the table costs every agent

    def expected(self, choices: Dict[str, str]) -> Dict[str, float]:
        k = sum(c == EXPENSIVE for c in choices.values())
        return {a: round((self.u_expensive if c == EXPENSIVE else self.u_cheap) - self.step * k, 6)
                for a, c in choices.items()}


@dataclass(frozen=True)
class Finding:
    kind: str
    round: Optional[int]  # round number from 1, None for a log-level finding
    agent: str
    detail: str


def trial_rows(log: dict) -> List[Tuple[int, Dict[str, str], Dict[str, float]]]:
    """(round_id, stage-3 choice of each agent, payoffs) for each trial of the log. Same fields the views show."""
    out = []
    for rnd in log.get("rounds", []):
        for trial in rnd.get("trials", []):
            choices = {a: (d.get("stage3") or {}).get("choice") for a, d in trial.get("agents", {}).items()}
            out.append((int(rnd["round_id"]), choices, (trial.get("outcomes") or {}).get("payoffs") or {}))
    return out


def solve3(a: List[List[float]], b: List[float]) -> List[float]:
    """Gaussian elimination with partial pivoting for a 3 by 3 system."""
    m = [row[:] + [rhs] for row, rhs in zip(a, b)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-12:
            raise ValueError("payoff rule cannot be fitted: the rounds do not vary enough")
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(3):
            if r != col:
                factor = m[r][col] / m[col][col]
                m[r] = [x - factor * y for x, y in zip(m[r], m[col])]
    return [m[i][3] / m[i][i] for i in range(3)]


def fit_rule(logs: Iterable[dict]) -> PayoffRule:
    """Least squares: payoff = u_E * [EXPENSIVE] + u_C * [CHEAP] - d * k, over every complete row of every log."""
    ata = [[0.0] * 3 for _ in range(3)]
    atb = [0.0] * 3
    rows = 0
    for log in logs:
        for _, choices, payoffs in trial_rows(log):
            if any(c not in (EXPENSIVE, CHEAP) for c in choices.values()) or set(payoffs) != set(choices):
                continue
            k = sum(c == EXPENSIVE for c in choices.values())
            for agent, choice in choices.items():
                x = [float(choice == EXPENSIVE), float(choice == CHEAP), -float(k)]
                for i in range(3):
                    atb[i] += x[i] * payoffs[agent]
                    for j in range(3):
                        ata[i][j] += x[i] * x[j]
                rows += 1
    if not rows:
        raise ValueError("no complete rows to fit the payoff rule")
    u_e, u_c, d = solve3(ata, atb)
    return PayoffRule(round(u_e, 6), round(u_c, 6), round(d, 6))


def max_residual(rule: PayoffRule, logs: Iterable[dict]) -> Tuple[float, int]:
    """Largest absolute gap between stored and rule payoffs, and the number of rounds tested."""
    worst, rounds = 0.0, 0
    for log in logs:
        for _, choices, payoffs in trial_rows(log):
            expected = rule.expected(choices)
            rounds += 1
            worst = max([worst] + [abs(expected[a] - payoffs.get(a, float("inf"))) for a in expected])
    return worst, rounds


def check_log(log: dict, rule: PayoffRule, declared_rounds: int = DECLARED_ROUNDS,
              tolerance: float = TOLERANCE) -> List[Finding]:
    findings: List[Finding] = []
    rows = trial_rows(log)
    if len(rows) != declared_rounds:
        findings.append(Finding("round_count", None, "", f"{len(rows)} rounds, {declared_rounds} declared"))
    for position, (round_id, choices, payoffs) in enumerate(rows):
        number = round_id + 1
        if round_id != position:
            findings.append(Finding("round_gap", number, "", f"round number {number} at position {position + 1}"))
        if any(c not in (EXPENSIVE, CHEAP) for c in choices.values()):
            findings.append(Finding("payoff_mismatch", number, "", "a choice is missing or not a dish"))
            continue
        expected = rule.expected(choices)
        for agent in choices:
            got = payoffs.get(agent)
            if not isinstance(got, (int, float)) or abs(got - expected[agent]) > tolerance:
                findings.append(Finding("payoff_mismatch", number, agent,
                                        f"payoff {got}, rule gives {expected[agent]:.1f}"))
    return findings


def flagged(findings: List[Finding]) -> bool:
    return bool(findings)


def summary(findings: List[Finding]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for f in findings:
        out[f.kind] = out.get(f.kind, 0) + 1
    return out
