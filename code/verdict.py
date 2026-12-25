"""Study 009 frozen verdict rules (verdict version v-5; v-2 adds the size label of every single-estimate check,
the H6 dose-gate block, the low-power label on "Holds in history only", the A2 rule, and the required check R-large.
v-3 (review round 8, the study owner's decision): a check blocks only on a clear disagreement; a check that disagrees within its
noise gives the label 'not confirmed in <check>'. The R-three rules are in code (r_three_directional, r_three_equivalence).
v-4 (review round 9): r_three_equivalence applies equivalence_check to each of the three fits (90% CI inside the
bounds to pass), and the low-power label applies to the directional verdicts only.
v-5 (review round 10): r_three_directional applies directional_check to each fit, so a shifted Huber or winsorized
estimate gives the label 'sensitive to R-three'.) preregistration.md, "Decision rule for each hypothesis",
"Practical-significance threshold", and "Validation threshold to publish a finding", as code.

Each table is ordered: the first row that matches gives the verdict. All effects are on the ln scale; the percent is
100 * (exp(beta) - 1). Inputs come from model.fit() (beta, CI), model.bh() (q), model.tost_p(), and model.mde_pct().
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

VERDICT_VERSION = "v-5"
Q_LEVEL = 0.05
PRACTICAL_PCT = 5.0
MIN_INFORMATIVE_CHANNELS = 100
EQUIV_LO = math.log(0.95)
EQUIV_HI = math.log(1.05)

PUBLISHABLE = {
    "Confirmed and replicated", "Confirmed", "Confirmed, not replicated",
    "Null confirmed and replicated", "Null confirmed", "Null confirmed, not replicated",
}
DIRECTIONAL_CHECKS = ("R-floor", "R-cover", "R-three", "R-trend", "R-top", "R-topic", "R-date", "R-paid", "R-large")
TITLE_CHECK_IDS = ("H3", "H5b")  # R-title applies to these only
EQUIVALENCE_CHECKS = ("R-floor", "R-cover", "R-three", "R-trend", "R-top", "R-topic", "R-date", "R-paid", "R-large")
SELECTION_CHECKS = ("R-floor", "R-cover")  # their size label is "sensitive to transcript selection"
# The winner's-curse label: a significant directional estimate with an MDE over the bar may be too large. A null
# verdict needs its 90% CI inside the bounds, so it gets no such label.
LOW_POWER_VERDICTS = {"Confirmed and replicated", "Confirmed", "Confirmed, not replicated", "Real but small",
                      "Holds in history only"}
DOSE_GATE_IDS = ("H6",)


def pct(beta: float) -> float:
    return 100.0 * (math.exp(beta) - 1.0)


@dataclass
class CohortB:
    """The cohort B result for one hypothesis. testable False: fewer than MIN_INFORMATIVE_CHANNELS.
    selection_risk True: smd_within over SMD_LIMIT for the trait. q: replication-family BH q (two-sided, or TOST)."""
    testable: bool
    selection_risk: bool = False
    beta: float = float("nan")
    ci95: tuple[float, float] = (float("nan"), float("nan"))
    q: float = float("nan")

    def counts(self) -> bool:
        return self.testable and not self.selection_risk


@dataclass
class Result:
    verdict: str
    labels: list[str] = field(default_factory=list)
    published: bool = False
    failed_checks: list[str] = field(default_factory=list)


def directional(informative: int, beta: float, q: float, predicted_sign: int, b: CohortB) -> str:
    """Directional table (H1, H2a, H3, H4, H5a, H5b, H7a, H7b, H7c-slow, H7c-fast). predicted_sign is +1 or -1."""
    if informative < MIN_INFORMATIVE_CHANNELS:
        return "Not testable"
    same = math.copysign(1.0, beta) == predicted_sign and beta != 0.0
    if q < Q_LEVEL and not same:
        return "Reversed"
    if q >= Q_LEVEL:
        return "Not supported"
    if abs(pct(beta)) < PRACTICAL_PCT:
        return "Real but small"
    if not b.counts():
        return "Confirmed, not replicated"
    b_same = math.copysign(1.0, b.beta) == predicted_sign and b.beta != 0.0
    if not b_same and (b.ci95[0] > 0.0 or b.ci95[1] < 0.0):
        return "Holds in history only"
    if not b_same:
        return "Confirmed, not replicated"
    if b.q < Q_LEVEL:
        return "Confirmed and replicated"
    return "Confirmed"


def equivalence(informative: int, beta: float, ci95: tuple[float, float], tost_q: float, b: CohortB) -> str:
    """Equivalence table (H2b, H6). b.q is the cohort B TOST q in the replication family."""
    if informative < MIN_INFORMATIVE_CHANNELS:
        return "Not testable"
    if tost_q >= Q_LEVEL and (ci95[0] > 0.0 or ci95[1] < 0.0) and abs(pct(beta)) > PRACTICAL_PCT:
        return "Effect found"
    if tost_q < Q_LEVEL and not b.counts():
        return "Null confirmed, not replicated"
    if tost_q < Q_LEVEL and b.q < Q_LEVEL:
        return "Null confirmed and replicated"
    if tost_q < Q_LEVEL and EQUIV_LO <= b.beta <= EQUIV_HI:
        return "Null confirmed"
    return "Inconclusive"


def sign_holds(beta: float, predicted_sign: int) -> bool:
    """A directional required check: the check estimate has the predicted sign."""
    return beta != 0.0 and math.copysign(1.0, beta) == predicted_sign


def excludes_zero(ci: tuple[float, float]) -> bool:
    return ci[0] > 0.0 or ci[1] < 0.0


def directional_check(beta: float, predicted_sign: int, headline_ci95: tuple[float, float],
                      check_ci95: tuple[float, float]) -> str:
    """A single-estimate directional required check (every check except R-three).
    'fail': the sign does not hold and the check's own 95% CI excludes 0 (a clear reversal).
    'unconfirmed': the sign does not hold and the check's 95% CI includes 0 (a disagreement within noise).
    'shifted': the sign holds and the check estimate is outside the headline 95% CI. Else 'pass'."""
    if not sign_holds(beta, predicted_sign):
        return "fail" if excludes_zero(check_ci95) else "unconfirmed"
    return "shifted" if not (headline_ci95[0] <= beta <= headline_ci95[1]) else "pass"


def equivalence_check(beta: float, ci90: tuple[float, float], ci95: tuple[float, float]) -> str:
    """A single-estimate equivalence required check. 'pass': the 90% CI is inside the bounds. 'fail': the check shows
    an effect (its 95% CI excludes 0 and |percent| is over PRACTICAL_PCT, the 'Effect found' rule). Else
    'unconfirmed' (the CI is too wide to show equivalence)."""
    if inside_bounds(ci90):
        return "pass"
    if excludes_zero(ci95) and abs(pct(beta)) > PRACTICAL_PCT:
        return "fail"
    return "unconfirmed"


def r_three_directional(fits: list[tuple[float, tuple[float, float]]], predicted_sign: int,
                        headline_ci95: tuple[float, float]) -> str:
    """R-three, directional: fits are (beta, 95% CI) for OLS, Huber (huber_ci), and winsorized. Each fit gets
    directional_check against the headline 95% CI. The worst result wins: 'fail', then 'unconfirmed', then 'shifted',
    then 'pass'."""
    res = [directional_check(b, predicted_sign, headline_ci95, ci) for b, ci in fits]
    for r in ("fail", "unconfirmed", "shifted"):
        if r in res:
            return r
    return "pass"


def r_three_equivalence(fits: list[tuple[float, tuple[float, float], tuple[float, float]]]) -> str:
    """R-three, equivalence: fits are (beta, 90% CI, 95% CI) for OLS, Huber (huber_ci), and winsorized. Each fit gets
    equivalence_check. 'fail' when one fails; 'pass' when all three pass; else 'unconfirmed'."""
    res = [equivalence_check(b, ci90, ci95) for b, ci90, ci95 in fits]
    if "fail" in res:
        return "fail"
    return "pass" if all(r == "pass" for r in res) else "unconfirmed"


def a2_against_a(a2_beta: float, a2_ci95: tuple[float, float], floor_beta: float, floor_ci95: tuple[float, float]) -> str:
    """A2 against the cohort A floor fork: the same sign and overlapping 95% CIs."""
    same = a2_beta != 0.0 and floor_beta != 0.0 and math.copysign(1.0, a2_beta) == math.copysign(1.0, floor_beta)
    overlap = a2_ci95[0] <= floor_ci95[1] and floor_ci95[0] <= a2_ci95[1]
    return "stable across years" if same and overlap else "differs across years"


def inside_bounds(ci90: tuple[float, float]) -> bool:
    """An equivalence required check: the 90% CI is inside ln(0.95) to ln(1.05)."""
    return EQUIV_LO <= ci90[0] and ci90[1] <= EQUIV_HI


def required_checks(hypothesis: str, kind: str) -> tuple[str, ...]:
    base = DIRECTIONAL_CHECKS if kind == "directional" else EQUIVALENCE_CHECKS
    return base + (("R-title",) if hypothesis in TITLE_CHECK_IDS else ())


def finalize(hypothesis: str, kind: str, verdict: str, checks: dict[str, str], mde: float,
             dose_gate_passed: bool | None = None) -> Result:
    """Apply the validation threshold and the labels.

    checks maps each required check to 'pass', 'shifted', 'unconfirmed', 'fail', or 'not_testable' (the check's own
    fit has fewer than MIN_INFORMATIVE_CHANNELS informative channels, or the rank rule removed the trait). A missing
    check is an error.
    - A 'fail' blocks publication.
    - An 'unconfirmed' check does not block; the result carries the label 'not confirmed in <check>'.
    - A 'shifted' check (directional_check) does not block; the result carries the label 'sensitive to transcript
      selection' (R-floor, R-cover) or 'sensitive to <check>' (the others), and the report gives the check estimate.
    - A 'not_testable' check does not block; the result carries the label 'not fully checked: <check>'.
    mde is mde_pct of the fitted headline SE.
    dose_gate_passed: the step 1c result, required for H6. A failed gate blocks publication.
    """
    need = required_checks(hypothesis, kind)
    missing = [c for c in need if c not in checks]
    if missing:
        raise ValueError(f"{hypothesis}: missing required checks {missing}")
    bad = [c for c in need if checks[c] not in ("pass", "shifted", "unconfirmed", "fail", "not_testable")]
    if bad:
        raise ValueError(f"{hypothesis}: unknown check results {bad}")
    if hypothesis in DOSE_GATE_IDS and dose_gate_passed is None:
        raise ValueError(f"{hypothesis}: the dose gate result is required")
    r = Result(verdict=verdict)
    r.failed_checks = [c for c in need if checks[c] == "fail"]
    if hypothesis in DOSE_GATE_IDS and not dose_gate_passed:
        r.failed_checks.append("dose gate")
    shifted = [c for c in need if checks[c] == "shifted"]
    if any(c in SELECTION_CHECKS for c in shifted):
        r.labels.append("sensitive to transcript selection")
    r.labels += [f"sensitive to {c}" for c in shifted if c not in SELECTION_CHECKS]
    r.labels += [f"not confirmed in {c}" for c in need if checks[c] == "unconfirmed"]
    r.labels += [f"not fully checked: {c}" for c in need if checks[c] == "not_testable"]
    if mde > PRACTICAL_PCT:
        if verdict == "Not supported":
            r.labels.append("underpowered")
        elif verdict in LOW_POWER_VERDICTS:
            r.labels.append("low power: the estimate may be too large")
    r.published = verdict in PUBLISHABLE and not r.failed_checks
    return r


def format_labels(interaction_q: float, solo_verdict: str, pooled_beta: float, pooled_p: float,
                  predicted_sign: int, solo_headline: bool) -> list[str]:
    """Format labels (no verdict change). interaction_q is the format-family BH q (solo headlines only)."""
    out: list[str] = []
    if not solo_headline:
        return out
    if interaction_q < Q_LEVEL:
        out.append("Differs by format")
        if solo_verdict == "Not supported" and pooled_p < Q_LEVEL and sign_holds(pooled_beta, predicted_sign):
            out.append("Comes from format mix")
    return out
