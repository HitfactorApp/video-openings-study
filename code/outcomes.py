"""Study 009 frozen outcome definitions (outcome version o-5).

o-5 (R10): MIN_AGE_DAYS and MIN_AGE_DAYS_ALT count from publish to the start of the views pass, not to
latest_views_at. The weekly reader re-reads an older video only at 10,000 or more views, so a drop by reading age
would drop low-view videos only. The age spline still uses the reading age (publish to latest_views_at).

o-4 (R9): res_h2_d7 takes first_age_h (the readings.ts H2 column) and computes the Hour-2 age with
h2_effective_age itself, so the stored-row age h2_age_h cannot enter the ridge.

o-3 (R7): h2_effective_age gives the age of the Hour-2 value. The feed poll stores a reading only when views
change, so the views at publish + H2_HOURS equal the latest stored reading at or before that time, once tracking
has started (first reading). The age of the Hour-2 value is max(H2_HOURS, first_age_h), not the age of the stored
reading. res_h2_d7 gets this age.

o-2 (R6): baseline_vpds selects the rel_d7 baseline of one target video; the sample constants
MIN_AGE_DAYS, MIN_AGE_DAYS_ALT, and A2_VIEW_FLOOR live here.

preregistration.md locks these definitions. Copied from the pilot so that git freezes them:
- impute_and_scale and fit_group_oof_ridge: pilot analyze.py:43, :199-266.
- rel_d7: pilot extract.ts:556-588 (rel_d7_causal).

o-1 changes against the pilot (preregistration.md, Transparent Changes, R1):
- Views enter as ln(1 + views), so a reading of 0 views is defined. The pilot used ln(views)
  with view floors (latest_views >= 1000, Hour-2 views >= 50, Day-7 views >= Hour-2 views).
  o-1 applies no view floor.
"""
from __future__ import annotations

import math
from typing import Callable, Sequence

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold

OUTCOME_VERSION = "o-5"
H2_HOURS = 2.0
MIN_AGE_DAYS = 30  # publish to the views-pass start; a younger video is dropped and counted (A, A2)
MIN_AGE_DAYS_ALT = 90  # reported check, the same age measure
A2_VIEW_FLOOR = 500  # latest_views at the reading: cohort A2, and the floor fork in A
ALPHAS: tuple[float, ...] = (1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0)
DAY_HOURS = 24.0


def ln1p_views(views: float) -> float:
    return math.log1p(max(0.0, float(views)))


def impute_and_scale(X_tr: np.ndarray, X_ev: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    tr = X_tr.copy()
    ev = X_ev.copy()
    for j in range(tr.shape[1]):
        col = tr[:, j]
        fin = col[np.isfinite(col)]
        med = float(np.median(fin)) if fin.size > 0 else 0.0
        col[~np.isfinite(col)] = med
        ev_col = ev[:, j]
        ev_col[~np.isfinite(ev_col)] = med
    means = np.mean(tr, axis=0)
    stds = np.std(tr, axis=0)
    scales = np.where(stds > 1e-6, stds, 1.0)
    return (tr - means) / scales, (ev - means) / scales


def fit_group_oof_ridge(
    X_fn: Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]],
    y: np.ndarray,
    groups: Sequence[str],
    *,
    alphas: Sequence[float] = ALPHAS,
) -> tuple[np.ndarray, list[float]]:
    """Out-of-fold ridge predictions, 5 outer folds by channel, alpha chosen by 4 inner folds by channel."""
    n = len(y)
    folds = list(GroupKFold(n_splits=min(5, len(set(groups)))).split(np.zeros((n, 1)), y, groups=groups))
    oof = np.zeros(n, dtype=np.float64)
    chosen: list[float] = []
    for tr_idx, va_idx in folds:
        tr_groups = [groups[i] for i in tr_idx]
        inner = list(
            GroupKFold(n_splits=min(4, len(set(tr_groups)))).split(np.zeros((len(tr_idx), 1)), y[tr_idx], groups=tr_groups)
        )
        cached = []
        for itr, iva in inner:
            X_itr, X_iva = X_fn(tr_idx[itr], tr_idx[iva])
            X_itr_s, X_iva_s = impute_and_scale(X_itr, X_iva)
            cached.append((tr_idx[itr], iva, X_itr_s, X_iva_s))
        best_alpha, best_mse = float(alphas[-1]), float("inf")
        for alpha in alphas:
            preds = np.zeros(len(tr_idx), dtype=np.float64)
            for g_itr, iva, X_itr_s, X_iva_s in cached:
                m = Ridge(alpha=float(alpha), fit_intercept=True)
                m.fit(X_itr_s, y[g_itr])
                preds[iva] = m.predict(X_iva_s)
            mse = float(np.mean((y[tr_idx] - preds) ** 2))
            if mse < best_mse - 1e-12:
                best_mse, best_alpha = mse, float(alpha)
        chosen.append(best_alpha)
        X_tr, X_va = X_fn(tr_idx, va_idx)
        X_tr_s, X_va_s = impute_and_scale(X_tr, X_va)
        m = Ridge(alpha=best_alpha, fit_intercept=True)
        m.fit(X_tr_s, y[tr_idx])
        oof[va_idx] = m.predict(X_va_s)
    return oof, chosen


def h2_effective_age(first_age_h: np.ndarray) -> np.ndarray:
    """Age in hours of the Hour-2 value (readings.ts H2): max(H2_HOURS, age of the first reading)."""
    return np.maximum(H2_HOURS, np.asarray(first_age_h, dtype=float))


def res_h2_d7(
    h2_views: np.ndarray, first_age_h: np.ndarray, d7_views: np.ndarray, d7_age_h: np.ndarray, channel_ids: Sequence[str]
) -> np.ndarray:
    """Cohort B outcome: ln(1 + Day-7 views) minus its out-of-fold prediction from the Hour-2 reading.
    first_age_h is the readings.ts H2 column first_age_h (never h2_age_h, the age of the stored row)."""
    h2_age_h = h2_effective_age(first_age_h)
    ln_h2 = np.log1p(np.maximum(0.0, h2_views))
    ln_d7 = np.log1p(np.maximum(0.0, d7_views))
    X = np.column_stack([ln_h2, h2_age_h, np.log(np.maximum(0.5, h2_age_h)), d7_age_h])
    oof, _ = fit_group_oof_ridge(lambda tr, va: (X[tr], X[va]), ln_d7, list(channel_ids))
    return ln_d7 - oof


D7_SNAPSHOT_DAYS = 7
PRIOR_LOOKBACK_DAYS = 365
PRIOR_MIN_VIDEOS = 3


def prior_vpd(latest_views: float, published_at_epoch_s: float, latest_views_at_epoch_s: float) -> float:
    """Views per day of one baseline video: latest views over age in days at the latest reading, age at least 1 day.

    Baseline videos: every video row of the same
    channel with duration_seconds > 180, content_type NULL or 'VIDEO', latest_views > 0, published in the
    PRIOR_LOOKBACK_DAYS before the target video. No transcript is required, so the 500-view transcript
    rule does not select the baseline.
    """
    age_days = max(1.0, (latest_views_at_epoch_s - published_at_epoch_s) / 86_400.0)
    return float(latest_views) / age_days


def baseline_vpds(target_id: str, target_published_s: float, rows: Sequence[dict]) -> list[float]:
    """prior_vpd of each baseline video of one target: rows are the target channel's readings_baseline_A rows
    (video_id, published_at as epoch s, latest_views, latest_views_at as epoch s), one per video. A row counts when it
    is not the target and was published in the PRIOR_LOOKBACK_DAYS before the target (strictly earlier)."""
    lo = target_published_s - PRIOR_LOOKBACK_DAYS * 86_400.0
    out: list[float] = []
    seen: set[str] = set()
    for r in rows:
        vid = str(r["video_id"])
        if vid == target_id or vid in seen:
            continue
        seen.add(vid)
        pub = float(r["published_at"])
        if lo <= pub < target_published_s:
            out.append(prior_vpd(float(r["latest_views"]), pub, float(r["latest_views_at"])))
    return out


def rel_d7(d7_views: float, d7_age_hours: float, prior_vpds: Sequence[float]) -> float:
    """ln of Day-7 views per day over the median views per day of the channel's prior videos.

    Cohort A Day-7 reading: the daily snapshot row with snapshot_date = the UTC publish date plus
    D7_SNAPSHOT_DAYS, and d7_age_hours = 168. The schema forbids VideoSnapshot.created_at as a reading time, so
    the hour of the reading is unknown: the true age is 144-192 h (unique per video and date; the error is
    unrelated to the opening).
    Cohort B uses the capture time of the reading in D7_WINDOW instead.
    prior_vpds: prior_vpd of each baseline video. Needs PRIOR_MIN_VIDEOS or more positive values, else NaN.
    """
    pos = sorted(v for v in prior_vpds if v > 0 and math.isfinite(v))
    if len(pos) < PRIOR_MIN_VIDEOS:
        return float("nan")
    mid = len(pos) // 2
    med = pos[mid] if len(pos) % 2 else (pos[mid - 1] + pos[mid]) / 2.0
    return math.log(max(0.01, (d7_views / (d7_age_hours / DAY_HOURS)) / max(med, 1.0)))
