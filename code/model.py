"""Study 009 frozen estimator (model version m-9). Python: labs/.venv (numpy, scipy).

m-9 (review round 11): vif_next_drop never drops the age spline; fit_pca casts float16 input; quartile_tiers holds
the channel-tier and audience-size quartile rule.

m-8 (review round 10): huber_ci uses psi' in the bread of the sandwich (m-7 used the IRLS weights).

m-7 (review round 9): within_share and within_reliability (the attenuation note on within-channel variation),
date_approx_week (the week form of an estimated publish date, for R-date), interaction_informative (the 100-channel
rule for a trait x multi_live test).

m-4 (review round 7): vif_next_drop, the step 2 VIF drop rule. m-5 (R7, the study owner's decision): large_channels, the
required check R-large. m-6 (review round 8): prune_design and prune_constant take the R-trend channel trend;
fit_pca skips rows with no title vector; long_mask, the R-long 120-minute cap; huber_ci, the R-three Huber interval.

m-3 (review round 6): tost_p tests the locked bounds ln(0.95) and ln(1.05) (m-2 used +-ln(1.05)); prepare() takes
the channel minimum as a parameter (R-trend uses 3).

m-2 (review round 5) adds prune_design (rank rule), smd_within (cohort B selection check), within_r2 and
pairwise_accuracy (H8), and utc_month / utc_day / trend_days (the time keys). m-1 functions are unchanged
except informative_channels_scalar and prune_constant, which round 4 added.

Every confirmatory fit uses this file. It holds:
- absorb(): removes fixed effects (and per-channel linear trends for R-trend) by alternating projections.
- prepare(): the estimation sample rules (drops and counts, MIN_VIDEOS_PER_CHANNEL until stable).
- ns_basis(): ns(x, df=4), a natural cubic spline with knots at the 0, 25, 50, 75, 100th percentiles of x
  in the estimation sample (the patsy/R default for df=4 with no intercept).
- fit(): OLS on the absorbed data with CR1 channel-clustered standard errors:
  V = G/(G-1) * (N-1)/(N-K) * (X'X)^-1 (sum_g X_g'u_g u_g'X_g) (X'X)^-1, K = columns not absorbed.
  Channel FE is nested in the clusters, so it does not count in K (as Stata reghdfe). t-tests with G-1 df.
- huber_sign(), winsorize(): R-three. Huber IRLS (c = 1.345, MAD scale) runs on the absorbed data.
- gvif(): the step 2 VIF rule, GVIF^(1/(2 df)) per term on the absorbed regressors.
- tost_p(), bh(), mde_pct(), informative_channels(), standardize().
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats

MODEL_VERSION = "m-9"
LONG_MAX_SEC = 7200  # R-long: videos of 20 to 120 minutes; the A_long cohort file has no upper cap
LARGE_QUANTILE = 0.75  # R-large: the top quarter of channels by subscribers
VIF_LIMIT = float(np.sqrt(10.0))  # GVIF^(1/(2 df)); a VIF of 10 for a one-column term
MONTH_TERM = "month_fe"
SPLINE_TERM = "age_spline"
EQUIV_LO = float(np.log(0.95))
EQUIV_HI = float(np.log(1.05))
MIN_VIDEOS_TREND = 3  # R-trend: channels with 3 or more videos
RANK_TOL = 1e-7
SMD_LIMIT = 0.1
ABSORB_TOL = 1e-10
ABSORB_MAX_ITER = 5_000
HUBER_C = 1.345
WINSOR_Q = (0.01, 0.99)
GVIF_LIMIT = float(np.sqrt(10.0))
MDE_MULT = float(stats.norm.ppf(0.975) + stats.norm.ppf(0.80))  # 2.80: 80% power, two-sided 5%
MIN_VIDEOS_PER_CHANNEL = 2
MIN_INFORMATIVE_CHANNELS = 100


def _codes(g: np.ndarray) -> tuple[np.ndarray, int]:
    _, inv = np.unique(g, return_inverse=True)
    return inv, int(inv.max()) + 1 if inv.size else 0


def _demean_once(M: np.ndarray, codes: np.ndarray, n: int) -> np.ndarray:
    counts = np.bincount(codes, minlength=n).astype(np.float64)
    out = np.empty_like(M)
    for j in range(M.shape[1]):
        means = np.bincount(codes, weights=M[:, j], minlength=n) / counts
        out[:, j] = M[:, j] - means[codes]
    return out


def _detrend_once(M: np.ndarray, codes: np.ndarray, n: int, t: np.ndarray) -> np.ndarray:
    """Remove a per-group intercept and slope in t (least squares within each group)."""
    counts = np.bincount(codes, minlength=n).astype(np.float64)
    tm = np.bincount(codes, weights=t, minlength=n) / counts
    tc = t - tm[codes]
    stt = np.bincount(codes, weights=tc * tc, minlength=n)
    out = np.empty_like(M)
    for j in range(M.shape[1]):
        ym = np.bincount(codes, weights=M[:, j], minlength=n) / counts
        yc = M[:, j] - ym[codes]
        sty = np.bincount(codes, weights=tc * yc, minlength=n)
        slope = np.divide(sty, stt, out=np.zeros(n), where=stt > 0)
        out[:, j] = yc - slope[codes] * tc
    return out


def absorb(M: np.ndarray, fes: list[np.ndarray], trend: tuple[np.ndarray, np.ndarray] | None = None) -> np.ndarray:
    """Project out every fixed effect in fes (and, when trend=(group, t), a per-group linear trend)."""
    M = np.asarray(M, dtype=np.float64).copy()
    if M.ndim == 1:
        M = M[:, None]
    coded = [_codes(g) for g in fes]
    tcoded = (_codes(trend[0]), np.asarray(trend[1], dtype=np.float64)) if trend is not None else None
    if len(coded) == 1 and tcoded is None:
        return _demean_once(M, *coded[0])
    for _ in range(ABSORB_MAX_ITER):
        prev = M
        for codes, n in coded:
            M = _demean_once(M, codes, n)
        if tcoded is not None:
            (codes, n), t = tcoded
            M = _detrend_once(M, codes, n, t)
        if np.max(np.abs(M - prev)) < ABSORB_TOL:
            return M
    raise RuntimeError("absorb did not converge")


def ns_basis(x: np.ndarray, df: int = 4) -> np.ndarray:
    """Natural cubic spline basis without intercept: df columns, knots at evenly spaced percentiles."""
    x = np.asarray(x, dtype=np.float64)
    knots = np.percentile(x, np.linspace(0, 100, df + 1))
    k_last = knots[-1]

    def d(k: float) -> np.ndarray:
        return (np.clip(x - k, 0, None) ** 3 - np.clip(x - k_last, 0, None) ** 3) / (k_last - k)

    cols = [x]
    d_pen = d(knots[-2])
    for k in knots[:-2]:
        cols.append(d(k) - d_pen)
    return np.column_stack(cols)


def prepare(cluster: np.ndarray, keep: np.ndarray, min_videos: int = MIN_VIDEOS_PER_CHANNEL) -> np.ndarray:
    """Apply the channel minimum (MIN_VIDEOS_PER_CHANNEL, or MIN_VIDEOS_TREND for R-trend) to the rows in keep until
    stable. Returns the final mask."""
    mask = keep.copy()
    while True:
        ids, inv, cnt = np.unique(cluster[mask], return_inverse=True, return_counts=True)
        small = cnt[inv] < min_videos
        if not small.any():
            return mask
        idx = np.where(mask)[0]
        mask[idx[small]] = False


@dataclass
class Fit:
    names: list[str]
    beta: np.ndarray
    se: np.ndarray
    t: np.ndarray
    p: np.ndarray
    n: int
    g: int
    k: int
    resid_sd: float
    vcov: np.ndarray

    def wald_p(self, names: list[str]) -> float:
        """Joint Wald test that every coefficient in names is 0: F = b'V^-1 b / q with (q, G-1) df."""
        idx = [self.names.index(nm) for nm in names]
        b = self.beta[idx]
        V = self.vcov[np.ix_(idx, idx)]
        f = float(b @ np.linalg.solve(V, b)) / len(idx)
        return float(stats.f.sf(f, len(idx), self.g - 1))

    def ci(self, name: str, level: float = 0.95) -> tuple[float, float]:
        i = self.names.index(name)
        q = stats.t.ppf(0.5 + level / 2, self.g - 1)
        return float(self.beta[i] - q * self.se[i]), float(self.beta[i] + q * self.se[i])


def fit(y: np.ndarray, X: np.ndarray, names: list[str], cluster: np.ndarray, fes: list[np.ndarray],
        trend: tuple[np.ndarray, np.ndarray] | None = None) -> Fit:
    """OLS with absorbed fixed effects and CR1 standard errors clustered by `cluster` (the channel)."""
    Z = absorb(np.column_stack([y, X]), fes, trend)
    yt, Xt = Z[:, 0], Z[:, 1:]
    n, k = Xt.shape
    if np.linalg.matrix_rank(Xt) < k:
        raise ValueError("design is not full rank after absorbing fixed effects")
    xtx_inv = np.linalg.inv(Xt.T @ Xt)
    beta = xtx_inv @ (Xt.T @ yt)
    u = yt - Xt @ beta
    codes, g = _codes(cluster)
    scores = np.zeros((g, k))
    np.add.at(scores, codes, Xt * u[:, None])
    meat = scores.T @ scores
    factor = g / (g - 1) * (n - 1) / (n - k)
    V = factor * xtx_inv @ meat @ xtx_inv
    se = np.sqrt(np.diag(V))
    t = beta / se
    p = 2 * stats.t.sf(np.abs(t), g - 1)
    return Fit(names, beta, se, t, p, n, g, k, float(np.std(u, ddof=k)), V)


def winsorize(y: np.ndarray) -> np.ndarray:
    lo, hi = np.quantile(y, WINSOR_Q)
    return np.clip(y, lo, hi)


def huber_sign(y: np.ndarray, X: np.ndarray, fes: list[np.ndarray], max_iter: int = 200) -> np.ndarray:
    """Huber M-estimate (c = HUBER_C, MAD scale) by IRLS on the absorbed data. R-three reads the signs only."""
    Z = absorb(np.column_stack([y, X]), fes)
    yt, Xt = Z[:, 0], Z[:, 1:]
    beta = np.linalg.lstsq(Xt, yt, rcond=None)[0]
    for _ in range(max_iter):
        r = yt - Xt @ beta
        s = np.median(np.abs(r - np.median(r))) / 0.6745
        a = np.abs(r) / max(s, 1e-12)
        w = np.where(a <= HUBER_C, 1.0, HUBER_C / a)
        sw = np.sqrt(w)
        new = np.linalg.lstsq(Xt * sw[:, None], yt * sw, rcond=None)[0]
        if np.max(np.abs(new - beta)) < 1e-8:
            return new
        beta = new
    return beta


def huber_ci(y: np.ndarray, X: np.ndarray, fes: list[np.ndarray], cluster: np.ndarray, j: int,
             level: float = 0.95) -> tuple[float, float, float]:
    """R-three (m-8): the Huber estimate of column j and its CI. The sandwich of the M-estimator at the huber_sign
    solution, clustered by channel: bread (X'DX)^-1 with D = psi'(r / s), 1 inside the Huber cutoff and 0 outside;
    scores X * s * psi(r / s); the CR1 factor of fit(); and a t critical value with G - 1 df. m-6 used the IRLS
    weights in the bread, which made the CI too narrow (18% in check_model.py). Returns (beta_j, lo, hi)."""
    beta = huber_sign(y, X, fes)
    Z = absorb(np.column_stack([y, X]), fes)
    yt, Xt = Z[:, 0], Z[:, 1:]
    n, k = Xt.shape
    r = yt - Xt @ beta
    s = np.median(np.abs(r - np.median(r))) / 0.6745
    a = np.abs(r) / max(s, 1e-12)
    w = np.where(a <= HUBER_C, 1.0, HUBER_C / a)
    dpsi = (a <= HUBER_C).astype(float)
    bread = np.linalg.inv(Xt.T @ (Xt * dpsi[:, None]))
    codes, g = _codes(cluster)
    scores = np.zeros((g, k))
    np.add.at(scores, codes, Xt * (w * r)[:, None])
    V = g / (g - 1) * (n - 1) / (n - k) * bread @ (scores.T @ scores) @ bread
    half = float(stats.t.ppf(0.5 + level / 2, g - 1) * np.sqrt(V[j, j]))
    return float(beta[j]), float(beta[j] - half), float(beta[j] + half)


def gvif(X: np.ndarray, terms: dict[str, list[int]], fes: list[np.ndarray]) -> dict[str, float]:
    """GVIF^(1/(2 df)) for each term (a list of column indexes) on the absorbed regressors."""
    Xt = absorb(X, fes)
    R = np.corrcoef(Xt, rowvar=False)
    det_r = np.linalg.det(R)
    out: dict[str, float] = {}
    for name, cols in terms.items():
        rest = [i for i in range(X.shape[1]) if i not in cols]
        g = np.linalg.det(R[np.ix_(cols, cols)]) * np.linalg.det(R[np.ix_(rest, rest)]) / det_r
        out[name] = float(g ** (1.0 / (2 * len(cols))))
    return out


def vif_next_drop(values: dict[str, float], trait_terms: set[str]) -> str | None:
    """The step 2 VIF rule: the next term to drop, or None to stop. Call gvif(), drop the returned term from every
    model, refit, and call again until None. A trait and the age spline are never dropped (m-9; age drives views
    directly), and a value over the limit is reported. Among the other terms over VIF_LIMIT, the one with the
    highest value goes (ties by name)."""
    keep = set(trait_terms) | {SPLINE_TERM}
    over = {t: v for t, v in values.items() if t not in keep and v > VIF_LIMIT}
    if not over:
        return None
    return sorted(over, key=lambda t: (-over[t], t))[0]


def tost_p(beta: float, se: float, dof: int, lo: float = EQUIV_LO, hi: float = EQUIV_HI) -> float:
    """TOST p-value against the bounds (lo, hi): the larger of the two one-sided p-values."""
    p_lo = stats.t.sf((beta - lo) / se, dof)
    p_hi = stats.t.cdf((beta - hi) / se, dof)
    return float(max(p_lo, p_hi))


def bh(p: list[float]) -> list[float]:
    """Benjamini-Hochberg q-values, in input order. The family is the tests passed in (testable tests only)."""
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = prev
    return q.tolist()


def mde_pct(se: float) -> float:
    """Minimum detectable effect in percent at 80% power, two-sided 5%, from the fitted clustered SE.
    This sets the "underpowered" label. It is computed from the fitted headline model (step 3)."""
    return float(100 * (np.exp(MDE_MULT * se) - 1))


def mde_planning_pct(resid_sd: float, n: int, rate: float) -> float:
    """Step 2 planning MDE for a binary trait (no clustering): 100 (exp(2.80 sd / sqrt(n p (1 - p))) - 1).
    resid_sd is the within-channel residual SD on the non-holdout 80%; n the holdout rows in the stratum;
    rate the trait rate on the non-holdout 80%. Reported only; no verdict uses it."""
    return float(100 * (np.exp(MDE_MULT * resid_sd / np.sqrt(n * rate * (1 - rate))) - 1))


def informative_channels(cluster: np.ndarray, level: np.ndarray, ref: np.ndarray | None = None) -> int:
    """Channels with at least one video at the level and one at the reference.

    Binary trait: level = trait, ref = None (the reference is "not trait"). Multi-level trait: level = this level,
    ref = the reference level (rows at other levels count for neither). Scalars use informative_channels_scalar.
    """
    level = np.asarray(level, dtype=bool)
    ref = ~level if ref is None else np.asarray(ref, dtype=bool)
    a = set(np.unique(cluster[level]))
    b = set(np.unique(cluster[ref]))
    return len(a & b)


def informative_channels_scalar(cluster: np.ndarray, x: np.ndarray) -> int:
    """Channels with at least two non-NaN values of x that differ (H1, H6)."""
    x = np.asarray(x, dtype=np.float64)
    ok = ~np.isnan(x)
    codes, n = _codes(cluster[ok])
    xv = x[ok]
    lo = np.full(n, np.inf)
    hi = np.full(n, -np.inf)
    np.minimum.at(lo, codes, xv)
    np.maximum.at(hi, codes, xv)
    return int(np.sum(hi > lo))


def long_mask(duration_seconds: np.ndarray) -> np.ndarray:
    """R-long rows: the A_long cohort file holds videos over MAX_DURATION_SEC; R-long keeps those up to LONG_MAX_SEC."""
    return np.asarray(duration_seconds, dtype=np.float64) <= LONG_MAX_SEC


def within_share(x: np.ndarray, cluster: np.ndarray) -> float:
    """Share of the variance of x that is within channels: var(x - channel mean) / var(x). Reads no outcome."""
    x = np.asarray(x, dtype=np.float64)
    codes, g = _codes(cluster)
    sums = np.bincount(codes, weights=x, minlength=g)
    counts = np.bincount(codes, minlength=g)
    dm = x - (sums / counts)[codes]
    tot = float(np.var(x))
    return float(np.var(dm) / tot) if tot > 0 else float("nan")


def within_reliability(pooled_reliability: float, share: float) -> float:
    """The reliability of a trait after the channel FE: 1 - (1 - pooled) / within share, floored at 0. It assumes
    that the detector error does not depend on the channel, so all error variance stays within channels."""
    if not np.isfinite(share) or share <= 0:
        return float("nan")
    return max(0.0, 1.0 - (1.0 - pooled_reliability) / share)


def date_approx_week(age_s: np.ndarray) -> np.ndarray:
    """R-date, the week form ("3 weeks ago" = n x 7 days): created_at - published_at is 7 to 30 days
    and within 10 minutes of a whole number of days that is a multiple of 7. The cohort flag date_approx covers the
    month and year forms; R-date drops the rows that either flag marks."""
    a = np.asarray(age_s, dtype=np.float64)
    days = np.round(a / 86400.0)
    return (a >= 7 * 86400) & (a <= 30 * 86400) & (np.abs(a - days * 86400.0) <= 600) & (days % 7 == 0)


def interaction_informative(cluster: np.ndarray, level: np.ndarray, multi_live: np.ndarray,
                            ref: np.ndarray | None = None) -> int:
    """The 100-channel rule of a trait x multi_live test: the smaller of the informative channel counts in the solo
    rows and in the multi_live rows (informative_channels in each). A scalar trait uses informative_channels_scalar
    in each stratum; pass level as the scalar and ref as the string 'scalar'."""
    m = np.asarray(multi_live, dtype=bool)
    out = []
    for rows in (~m, m):
        if isinstance(ref, str):
            out.append(informative_channels_scalar(cluster[rows], np.asarray(level)[rows]))
        else:
            r = None if ref is None else np.asarray(ref, dtype=bool)[rows]
            out.append(informative_channels(cluster[rows], np.asarray(level)[rows], r))
    return min(out)


def prune_constant(X: np.ndarray, names: list[str], fes: list[np.ndarray], traits: set[str],
                   trend: tuple[np.ndarray, np.ndarray] | None = None) -> tuple[np.ndarray, list[str], list[str]]:
    """Structural drop before fit(): remove every non-trait column with no variation after the fixed effects are
    absorbed (multi_live inside a format stratum; an empty "unmeasured" level; publish-day dummies that are
    constant). A constant trait column is never dropped here: that trait has 0 informative channels and is
    "Not testable". Returns the kept matrix, the kept names, and the dropped names (logged, not a model change).
    trend: the R-trend (channel, time) pair, absorbed as in its fit."""
    Xt = absorb(X, fes, trend)
    keep = [i for i, nm in enumerate(names) if nm in traits or np.max(np.abs(Xt[:, i])) > 1e-9]
    dropped = [nm for i, nm in enumerate(names) if i not in keep]
    return X[:, keep], [names[i] for i in keep], dropped


def prune_design(X: np.ndarray, names: list[str], fes: list[np.ndarray], traits: set[str],
                 trend: tuple[np.ndarray, np.ndarray] | None = None) -> tuple[np.ndarray, list[str], list[str], list[str]]:
    """The rank rule, run before every fit (headline, stratum, holdout, fork, R-trend, cohort B).

    1. prune_constant.
    2. Walk the columns in the frozen order (trait columns first, then the controls in the order of the model
       formula). Keep a column if its absorbed values keep more than RANK_TOL of their norm after projection on
       the kept columns; otherwise it is a linear combination of them.
    A dependent control is dropped and logged. A dependent trait column is dropped, and that trait is "Not
    testable" in this fit only. Returns (X kept, names kept, dropped controls, untestable traits).
    trend: R-trend passes the same (channel, time) pair that its fit absorbs; every other fit passes None."""
    X, names, dropped = prune_constant(X, names, fes, traits, trend)
    Xt = absorb(X, fes, trend)
    order = [i for i, nm in enumerate(names) if nm in traits] + [i for i, nm in enumerate(names) if nm not in traits]
    basis: list[np.ndarray] = []
    keep: list[int] = []
    untestable: list[str] = []
    for i in order:
        v = Xt[:, i].astype(np.float64)
        norm0 = np.linalg.norm(v)
        for q in basis:
            v = v - (q @ v) * q
        if norm0 > 0 and np.linalg.norm(v) > RANK_TOL * norm0:
            basis.append(v / np.linalg.norm(v))
            keep.append(i)
        elif names[i] in traits:
            untestable.append(names[i])
        else:
            dropped.append(names[i])
    keep.sort()
    return X[:, keep], [names[i] for i in keep], dropped, untestable


def smd_within(trait: np.ndarray, has_reading: np.ndarray, cluster: np.ndarray) -> float:
    """Cohort B selection check: the standardized mean difference of a trait between uploads with and without an
    Hour-2 reading, within channel. Uses only channels with at least one upload in each group. The trait is
    demeaned by channel; SMD = (mean with - mean without) / pooled SD of the demeaned trait (the two group SDs,
    ddof 1, averaged in quadrature). Binary traits enter as 0/1; a multi-level trait gives one SMD per
    non-reference level indicator; a scalar enters as is. |SMD| over SMD_LIMIT gives "selection risk"."""
    x = np.asarray(trait, dtype=np.float64)
    h = np.asarray(has_reading, dtype=bool)
    ok = ~np.isnan(x)
    x, h, cl = x[ok], h[ok], np.asarray(cluster)[ok]
    both = set(np.unique(cl[h])) & set(np.unique(cl[~h]))
    m = np.isin(cl, list(both))
    x, h, cl = x[m], h[m], cl[m]
    if x.size == 0:
        return float("nan")
    codes, n = _codes(cl)
    xd = _demean_once(x[:, None], codes, n)[:, 0]
    sd = np.sqrt((np.var(xd[h], ddof=1) + np.var(xd[~h], ddof=1)) / 2)
    return float((xd[h].mean() - xd[~h].mean()) / sd) if sd > 0 else 0.0


def within_r2(y: np.ndarray, X_traits: np.ndarray, X_controls: np.ndarray, fes: list[np.ndarray]) -> float:
    """H8 (1): the within-channel partial R^2 of the trait set: 1 - RSS(controls + traits) / RSS(controls), both
    after absorbing the fixed effects, fitted by OLS on the same rows (the holdout, pooled stratum)."""
    yt = absorb(y[:, None], fes)[:, 0]
    C = absorb(X_controls, fes)
    F = np.column_stack([C, absorb(X_traits, fes)])
    rss_c = np.sum((yt - C @ np.linalg.lstsq(C, yt, rcond=None)[0]) ** 2)
    rss_f = np.sum((yt - F @ np.linalg.lstsq(F, yt, rcond=None)[0]) ** 2)
    return float(1 - rss_f / rss_c)


def pairwise_accuracy(y: np.ndarray, score: np.ndarray, cluster: np.ndarray) -> float:
    """H8 (2): over every pair of videos of the same channel with different y, the share where the score orders
    them the same way; a score tie counts 0.5. Pairs are pooled over channels (a channel counts by its pairs).
    y is the holdout outcome residual after the controls and fixed effects (no traits), pooled stratum; score is
    the joint trait model fitted on the non-holdout channels (traits x their coefficients), or cos_title_h15."""
    y = np.asarray(y, dtype=np.float64)
    s = np.asarray(score, dtype=np.float64)
    ok = ~(np.isnan(y) | np.isnan(s))
    y, s, cl = y[ok], s[ok], np.asarray(cluster)[ok]
    hit = 0.0
    tot = 0
    for c in np.unique(cl):
        i = np.where(cl == c)[0]
        if i.size < 2:
            continue
        dy = np.sign(y[i][:, None] - y[i][None, :])
        ds = np.sign(s[i][:, None] - s[i][None, :])
        upper = np.triu(np.ones((i.size, i.size), dtype=bool), 1) & (dy != 0)
        tot += int(upper.sum())
        hit += float(np.sum((dy == ds)[upper]) + 0.5 * np.sum((ds == 0)[upper]))
    return hit / tot if tot else float("nan")


def utc_month(published_at_epoch_s: np.ndarray) -> np.ndarray:
    """Publish-month FE key: the UTC calendar month of Video.published_at, 'YYYY-MM'."""
    return np.datetime_as_string(np.asarray(published_at_epoch_s, dtype='int64').astype('datetime64[s]'), unit='M')


def utc_day(published_at_epoch_s: np.ndarray) -> np.ndarray:
    """Cohort B publish-day FE key: the UTC calendar date of Video.published_at, 'YYYY-MM-DD'."""
    return np.datetime_as_string(np.asarray(published_at_epoch_s, dtype='int64').astype('datetime64[s]'), unit='D')


def trend_days(published_at_epoch_s: np.ndarray) -> np.ndarray:
    """R-trend time: days from 2026-01-01 00:00 UTC to Video.published_at (A2: negative values)."""
    return (np.asarray(published_at_epoch_s, dtype=np.float64) - 1_767_225_600.0) / 86_400.0


def fit_pca(V: np.ndarray, k: int = 20) -> tuple[np.ndarray, np.ndarray]:
    """R-topic: PCA of title vectors. V holds one row per non-holdout cohort A video in the pooled estimation
    sample. Centered on its mean, not scaled; components from numpy SVD. Returns (mean, components k x d).
    A row with no title vector (an empty title gives NaN) is left out of the fit; apply_pca gives it NaN, and the
    R-topic fit drops it and reports the count."""
    V = np.asarray(V, dtype=np.float64)  # run_embed.py writes float16; numpy SVD needs float32 or float64
    V = V[np.all(np.isfinite(V), axis=1)]
    mu = V.mean(axis=0)
    _, _, vt = np.linalg.svd(V - mu, full_matrices=False)
    return mu, vt[:k]


def apply_pca(V: np.ndarray, mu: np.ndarray, comps: np.ndarray) -> np.ndarray:
    return (V - mu) @ comps.T


def top_channels(cluster: np.ndarray, share: float = 0.01) -> set:
    """R-top: the ceil(share x G) channels with the most rows in this estimation sample; ties by channel ID."""
    ids, cnt = np.unique(cluster, return_counts=True)
    k = int(np.ceil(share * ids.size))
    order = sorted(range(ids.size), key=lambda i: (-cnt[i], str(ids[i])))
    return {ids[i] for i in order[:k]}


def large_channels(cluster: np.ndarray, subscribers: np.ndarray) -> set:
    """R-large: the channels of this estimation sample whose subscriber count (Channel.total_subscribers at
    VIEWS_PASS, one value per channel) is at or above the LARGE_QUANTILE of the channel values (numpy 'linear'
    quantile, one value per channel, not per video). A channel with no subscriber count is not large."""
    per: dict = {}
    for c, s in zip(cluster, subscribers):
        if s is not None and np.isfinite(s):
            per[c] = float(s)
    if not per:
        return set()
    cut = float(np.quantile(np.array(list(per.values())), LARGE_QUANTILE))
    return {c for c, s in per.items() if s >= cut}


def quartile_tiers(cluster: np.ndarray, value: np.ndarray) -> dict:
    """Channel tiers and audience-size quartiles (reported checks, m-9). value holds one channel measure per row
    (the channel's row count in the headline estimation sample, or Channel.total_subscribers at VIEWS_PASS); the
    first finite value of each channel counts. The cuts are the numpy 'linear' 25th, 50th, and 75th percentiles
    over channels, not videos. Tier = 1 + the number of cuts at or below the value, so a tie at a cut goes to the
    higher tier. A channel with no finite value gets no tier."""
    per: dict = {}
    for c, v in zip(cluster, value):
        if c not in per and v is not None and np.isfinite(v):
            per[c] = float(v)
    if not per:
        return {}
    cuts = np.quantile(np.array(list(per.values())), [0.25, 0.5, 0.75])
    return {c: 1 + int(np.sum(cuts <= v)) for c, v in per.items()}


def standardize(x: np.ndarray, ref_mask: np.ndarray) -> np.ndarray:
    """Scale x by the mean and SD of x on ref_mask (non-holdout cohort A channels, pooled stratum)."""
    m = np.nanmean(x[ref_mask])
    s = np.nanstd(x[ref_mask], ddof=1)
    return (x - m) / s
