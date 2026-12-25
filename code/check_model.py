"""Check of model.py against statsmodels on synthetic data. Run: labs/.venv/bin/python code/check_model.py"""
import sys, numpy as np, statsmodels.api as sm
sys.path.insert(0, __import__('os').path.dirname(__file__))
import model as M
rng = np.random.default_rng(7)
G, n = 300, 3000
ch = rng.integers(0, G, n); mo = rng.integers(0, 11, n)
a = rng.normal(0, 1, G)[ch]; m = rng.normal(0, .3, 11)[mo]
x1 = (rng.random(n) < .3 + .2 * (a > 0)).astype(float); x2 = rng.normal(0, 1, n) + .5 * a
lvl = rng.integers(0, 3, n)
y = 1.0 * a + m + 0.10 * x1 - 0.05 * x2 + rng.normal(0, .6, n) + rng.normal(0, .3, G)[ch] * x1
X = np.column_stack([x1, x2])
f = M.fit(y, X, ['x1', 'x2'], ch, [ch, mo])
# statsmodels with dummies; rescale its cluster SE to our K (2 columns, FE not counted)
D = np.column_stack([X, np.eye(G)[ch], np.eye(11)[mo][:, 1:]])
r = sm.OLS(y, D).fit(cov_type='cluster', cov_kwds={'groups': ch})
K_sm = np.linalg.matrix_rank(D)
se_adj = r.bse[:2] * np.sqrt((n - K_sm) / (n - 2))
print('beta ours', np.round(f.beta, 6), 'sm', np.round(r.params[:2], 6))
print('se ours  ', np.round(f.se, 6), 'sm adj', np.round(se_adj, 6))
assert np.allclose(f.beta, r.params[:2], atol=1e-8) and np.allclose(f.se, se_adj, rtol=1e-6)
# huber against statsmodels RLM on absorbed data
Z = M.absorb(np.column_stack([y, X]), [ch, mo])
h = sm.RLM(Z[:, 0], Z[:, 1:], M=sm.robust.norms.HuberT(1.345)).fit()
print('huber ours', np.round(M.huber_sign(y, X, [ch, mo]), 5), 'sm', np.round(h.params, 5))
assert np.allclose(M.huber_sign(y, X, [ch, mo]), h.params, atol=1e-4)
# trend: compare to dummies + channel x t
t = rng.random(n) * 10
ft = M.fit(y, X, ['x1', 'x2'], ch, [ch, mo], trend=(ch, t))
Dt = np.column_stack([D, np.eye(G)[ch] * t[:, None]])
rt = sm.OLS(y, Dt).fit()
print('trend beta ours', np.round(ft.beta, 6), 'sm', np.round(rt.params[:2], 6))
assert np.allclose(ft.beta, rt.params[:2], atol=1e-6)
# spline: 4 columns, spans same space as patsy-style natural spline? check full rank and linear part
B = M.ns_basis(np.log(rng.random(n) * 300 + 30)); print('ns shape', B.shape, 'rank', np.linalg.matrix_rank(B))
# gvif: single column equals 1/sqrt(1-R2) ** ... check against classic VIF
g = M.gvif(X, {'x1': [0], 'x2': [1]}, [ch, mo])
Zx = M.absorb(X, [ch, mo]); r2 = np.corrcoef(Zx[:, 0], Zx[:, 1])[0, 1] ** 2
print('gvif', g, 'classic sqrt vif', (1 / (1 - r2)) ** .5)
assert abs(g['x1'] - (1 / (1 - r2)) ** .5) < 1e-9
print('tost', round(M.tost_p(0.0, 0.01, 100), 4), round(M.tost_p(0.06, 0.01, 100), 4))
print('bh', np.round(M.bh([0.01, 0.04, 0.03, 0.5]), 4))
print('mde', round(M.mde_pct(0.01), 3))
m2 = M.prepare(ch, np.ones(n, bool)); print('prepare kept', m2.sum())
print('ALL OK')
fw = M.fit(y, X, ['x1', 'x2'], ch, [ch, mo])
print('wald one = t-test p', round(fw.wald_p(['x2']), 6), round(fw.p[1], 6)); assert abs(fw.wald_p(['x2']) - fw.p[1]) < 1e-9
print('wald joint', fw.wald_p(['x1', 'x2']))
# informative channels: binary, multi-level, scalar
cl = np.array([1, 1, 2, 2, 3, 3, 4])
assert M.informative_channels(cl, np.array([1, 0, 1, 1, 0, 0, 1], bool)) == 1
lv = np.array([0, 1, 0, 2, 2, 1, 0])  # 0 ref, 1 tested, 2 other
assert M.informative_channels(cl, lv == 1, lv == 0) == 1
assert M.informative_channels_scalar(cl, np.array([0.2, 0.4, 0.1, 0.1, 0.3, np.nan, 0.5])) == 1
assert M.informative_channels_scalar(ch, x2) == G
# prune: a column constant within strata (multi_live in solo) and an empty level are dropped; a trait never
Xp = np.column_stack([x1, x2, np.zeros(n), np.ones(n)])
_, kept, dropped = M.prune_constant(Xp, ['x1', 'x2', 'empty_level', 'multi_live'], [ch, mo], {'x1'})
assert kept == ['x1', 'x2'] and dropped == ['empty_level', 'multi_live'], (kept, dropped)
# pca and top channels
mu, comps = M.fit_pca(rng.normal(size=(500, 30)), 5); assert comps.shape == (5, 30)
assert len(M.top_channels(ch)) == 3
print('planning mde', round(M.mde_planning_pct(0.6, 100_000, 0.035), 2))
print('ALL OK 2')
# m-2: rank rule, SMD, H8 metrics, time keys
Xc = np.column_stack([x1, x2, x1 + x2, 2 * x1])  # x1 trait; 'sum' depends on x1, x2; 'dup' trait depends on x1
_, kept, dropped, untestable = M.prune_design(Xc, ['x1', 'x2', 'sum', 'dup'], [ch, mo], {'x1', 'dup'})
assert kept == ['x1', 'x2'] and dropped == ['sum'] and untestable == ['dup'], (kept, dropped, untestable)
clb = np.array([1, 1, 1, 1, 2, 2, 3])
assert abs(M.smd_within(np.array([1, 0, 0, 0, 1, 0, 1.0]), np.array([1, 1, 0, 0, 1, 0, 1], bool), clb)) > 1
assert M.smd_within(np.array([1, 0, 1, 0, 1, 1, 1.0]), np.array([1, 1, 0, 0, 1, 0, 1], bool), clb) == 0.0
assert M.pairwise_accuracy(np.array([1, 2, 3, 1, 2.0]), np.array([1, 2, 3, 2, 1.0]), np.array([1, 1, 1, 2, 2])) == 0.75
assert M.pairwise_accuracy(np.array([1, 2.0]), np.array([5, 5.0]), np.array([1, 1])) == 0.5
assert 0 < M.within_r2(y, x1[:, None], x2[:, None], [ch, mo]) < 1
assert M.utc_month(np.array([1767225600]))[0] == '2026-01' and M.utc_day(np.array([1767225599]))[0] == '2025-12-31'
assert M.trend_days(np.array([1767225600 + 86400]))[0] == 1.0
print('ALL OK 3')

# m-3: TOST bounds are ln(0.95) and ln(1.05), not symmetric.
from scipy import stats as _st
lo, hi = np.log(0.95), np.log(1.05)
b_, s_, d_ = -0.03, 0.01, 1000
assert abs(M.tost_p(b_, s_, d_) - max(_st.t.sf((b_ - lo) / s_, d_), _st.t.cdf((b_ - hi) / s_, d_))) < 1e-12
assert M.tost_p(-0.050, 0.0005, 1000) < 0.05     # inside: -0.050 > ln(0.95) = -0.0513 (2.6 SE)
assert M.tost_p(-0.050, 0.0005, 1000, -np.log(1.05), np.log(1.05)) > 0.5  # the m-2 bound would reject it
assert M.tost_p(-0.0505, 0.0001, 1000) < 0.05
assert M.tost_p(-0.052, 0.0001, 1000) > 0.5      # outside the lower bound
assert M.tost_p(0.0, 0.1, 1000) > 0.3            # wide CI: no equivalence
# m-3: prepare() channel minimum parameter.
ch3 = np.array(['a', 'a', 'b', 'b', 'b', 'c'])
assert M.prepare(ch3, np.ones(6, bool)).sum() == 5
assert M.prepare(ch3, np.ones(6, bool), M.MIN_VIDEOS_TREND).sum() == 3

# o-2: baseline_vpds (365-day window, strictly earlier, no target, no duplicates).
import outcomes as O
T = 1_780_000_000.0
rows = [
    {'video_id': 't', 'published_at': T - 10 * 86400, 'latest_views': 100, 'latest_views_at': T},
    {'video_id': 'x', 'published_at': T - 10 * 86400, 'latest_views': 100, 'latest_views_at': T},
    {'video_id': 'x', 'published_at': T - 10 * 86400, 'latest_views': 100, 'latest_views_at': T},
    {'video_id': 'y', 'published_at': T - 400 * 86400, 'latest_views': 100, 'latest_views_at': T},
    {'video_id': 'z', 'published_at': T + 86400, 'latest_views': 100, 'latest_views_at': T + 5 * 86400},
]
v = O.baseline_vpds('t', T, rows)
assert len(v) == 1 and abs(v[0] - 10.0) < 1e-9

# v-1: verdict tables.
import verdict as V
B_ok = V.CohortB(testable=True, beta=-0.05, ci95=(-0.1, 0.0), q=0.01)
assert V.directional(99, -0.2, 0.001, -1, B_ok) == 'Not testable'
assert V.directional(500, 0.2, 0.001, -1, B_ok) == 'Reversed'
assert V.directional(500, -0.2, 0.2, -1, B_ok) == 'Not supported'
assert V.directional(500, -0.03, 0.001, -1, B_ok) == 'Real but small'
assert V.directional(500, -0.2, 0.001, -1, V.CohortB(testable=False)) == 'Confirmed, not replicated'
assert V.directional(500, -0.2, 0.001, -1, V.CohortB(True, True, -0.1, (-0.2, -0.05), 0.01)) == 'Confirmed, not replicated'
assert V.directional(500, -0.2, 0.001, -1, V.CohortB(True, False, 0.1, (0.05, 0.2), 0.01)) == 'Holds in history only'
assert V.directional(500, -0.2, 0.001, -1, V.CohortB(True, False, 0.1, (-0.05, 0.2), 0.5)) == 'Confirmed, not replicated'
assert V.directional(500, -0.2, 0.001, -1, B_ok) == 'Confirmed and replicated'
assert V.directional(500, -0.2, 0.001, -1, V.CohortB(True, False, -0.05, (-0.2, 0.1), 0.3)) == 'Confirmed'
E_b = V.CohortB(True, False, 0.01, (-0.02, 0.04), 0.01)
assert V.equivalence(500, 0.1, (0.05, 0.15), 0.9, E_b) == 'Effect found'
assert V.equivalence(500, 0.0, (-0.02, 0.02), 0.01, V.CohortB(False)) == 'Null confirmed, not replicated'
assert V.equivalence(500, 0.0, (-0.02, 0.02), 0.01, E_b) == 'Null confirmed and replicated'
assert V.equivalence(500, 0.0, (-0.02, 0.02), 0.01, V.CohortB(True, False, 0.03, (-0.1, 0.16), 0.4)) == 'Null confirmed'
assert V.equivalence(500, 0.0, (-0.02, 0.02), 0.01, V.CohortB(True, False, 0.08, (0.0, 0.16), 0.9)) == 'Inconclusive'
assert V.equivalence(500, 0.03, (-0.05, 0.11), 0.4, E_b) == 'Inconclusive'
all_pass = {c: 'pass' for c in V.required_checks('H3', 'directional')}
assert 'R-title' in all_pass and 'R-paid' in all_pass
assert V.finalize('H3', 'directional', 'Confirmed', all_pass, 3.0).published
r_ = V.finalize('H3', 'directional', 'Confirmed', {**all_pass, 'R-floor': 'not_testable'}, 3.0)
assert r_.published and r_.labels == ['not fully checked: R-floor']
assert not V.finalize('H3', 'directional', 'Confirmed', {**all_pass, 'R-top': 'fail'}, 3.0).published
assert V.finalize('H4', 'directional', 'Not supported', {c: 'pass' for c in V.required_checks('H4', 'directional')}, 7.0).labels == ['underpowered']
assert 'low power' in V.finalize('H4', 'directional', 'Confirmed', {c: 'pass' for c in V.required_checks('H4', 'directional')}, 7.0).labels[0]
try:
    V.finalize('H4', 'directional', 'Confirmed', {}, 3.0)
    raise AssertionError('missing checks must raise')
except ValueError:
    pass
assert V.inside_bounds((-0.05, 0.04)) and not V.inside_bounds((-0.06, 0.04))

# (A test of the withheld text-detector files is left out of the public copy.)
# m-4 and v-2 (review round 7): VIF drop rule, check size label, H6 dose gate, low power, A2 rule.
assert M.vif_next_drop({'x': 1.2, 'month_fe': 2.0}, {'x'}) is None
assert M.vif_next_drop({'x': 9.0, 'age_spline': 4.0, 'month_fe': 3.5}, {'x'}) == 'month_fe'
assert M.vif_next_drop({'x': 9.0, 'ln_duration': 4.0, 'month_fe': 3.5}, {'x'}) == 'ln_duration'
assert M.vif_next_drop({'x': 9.0}, {'x'}) is None
assert V.directional_check(0.03, 1, (0.01, 0.05), (0.0, 0.06)) == 'pass'
assert V.directional_check(0.08, 1, (0.01, 0.05), (0.02, 0.14)) == 'shifted'
assert V.directional_check(-0.01, 1, (0.01, 0.05), (-0.03, 0.01)) == 'unconfirmed'
assert V.directional_check(-0.04, 1, (0.01, 0.05), (-0.07, -0.01)) == 'fail'
h4 = {c: 'pass' for c in V.required_checks('H4', 'directional')}
r_ = V.finalize('H4', 'directional', 'Confirmed', {**h4, 'R-floor': 'shifted', 'R-topic': 'shifted'}, 3.0)
assert r_.published and r_.labels == ['sensitive to transcript selection', 'sensitive to R-topic']
try:
    V.finalize('H4', 'directional', 'Confirmed', {**h4, 'R-floor': 'ok'}, 3.0)
    raise AssertionError('unknown check results must raise')
except ValueError:
    pass
h6 = {c: 'pass' for c in V.required_checks('H6', 'directional')}
try:
    V.finalize('H6', 'directional', 'Confirmed', h6, 3.0)
    raise AssertionError('H6 needs the dose gate result')
except ValueError:
    pass
assert V.finalize('H6', 'directional', 'Confirmed', h6, 3.0, dose_gate_passed=True).published
r_ = V.finalize('H6', 'directional', 'Confirmed', h6, 3.0, dose_gate_passed=False)
assert not r_.published and r_.failed_checks == ['dose gate']
assert 'low power' in V.finalize('H4', 'directional', 'Holds in history only', h4, 7.0).labels[0]
assert V.a2_against_a(0.03, (0.01, 0.05), 0.04, (0.02, 0.06)) == 'stable across years'
assert V.a2_against_a(0.03, (0.01, 0.05), -0.04, (-0.06, -0.02)) == 'differs across years'
assert V.a2_against_a(0.03, (0.025, 0.035), 0.06, (0.05, 0.07)) == 'differs across years'
assert 'R-large' in V.required_checks('H4', 'directional') and 'R-large' in V.required_checks('H6', 'equivalence')
cl = np.array(['a', 'a', 'b', 'c', 'd', 'd'])
subs = np.array([10.0, 10.0, 20.0, 30.0, 40.0, 40.0])
assert M.large_channels(cl, subs) == {'d'}   # channel quantile 0.75 of 10, 20, 30, 40 is 32.5
print('ALL OK 5')

# v-3 and m-6 (review round 8): clear-reversal rule, R-three rules, format labels, R-long cap, NaN titles, trend rank.
assert V.equivalence_check(0.01, (-0.02, 0.04), (-0.03, 0.05)) == 'pass'
assert V.equivalence_check(0.02, (-0.06, 0.10), (-0.07, 0.11)) == 'unconfirmed'
assert V.equivalence_check(0.09, (0.06, 0.12), (0.05, 0.13)) == 'fail'
assert V.r_three_directional([(0.03, (0.01, 0.05))] * 3, 1, (0.01, 0.05)) == 'pass'
assert V.r_three_directional([(0.03, (0.01, 0.05)), (-0.01, (-0.03, 0.01)), (0.02, (0.0, 0.04))], 1, (0.01, 0.05)) == 'unconfirmed'
assert V.r_three_directional([(0.03, (0.01, 0.05)), (-0.04, (-0.06, -0.02)), (0.02, (0.0, 0.04))], 1, (0.01, 0.05)) == 'fail'
ok3 = (0.01, (-0.02, 0.04), (-0.03, 0.05))
assert V.r_three_equivalence([ok3] * 3) == 'pass'
assert V.r_three_equivalence([ok3, (0.06, (-0.01, 0.13), (-0.02, 0.14)), ok3]) == 'unconfirmed'
assert V.r_three_equivalence([ok3, (0.09, (0.06, 0.12), (0.05, 0.13)), ok3]) == 'fail'
# v-4: a point estimate inside the bounds with a wide 90% CI does not pass.
assert V.r_three_equivalence([ok3, (0.0, (-0.08, 0.08), (-0.09, 0.09)), ok3]) == 'unconfirmed'
r_ = V.finalize('H4', 'directional', 'Confirmed', {**h4, 'R-large': 'unconfirmed'}, 3.0)
assert r_.published and r_.labels == ['not confirmed in R-large']
r_ = V.finalize('H4', 'directional', 'Confirmed', {**h4, 'R-large': 'fail'}, 3.0)
assert not r_.published and r_.failed_checks == ['R-large']
assert V.format_labels(0.2, 'Confirmed', 0.03, 0.01, 1, True) == []
assert V.format_labels(0.01, 'Confirmed', 0.03, 0.01, 1, True) == ['Differs by format']
assert V.format_labels(0.01, 'Not supported', 0.03, 0.01, 1, True) == ['Differs by format', 'Comes from format mix']
assert V.format_labels(0.01, 'Not supported', -0.03, 0.01, 1, True) == ['Differs by format']
assert V.format_labels(0.01, 'Not supported', 0.03, 0.01, 1, False) == []
assert M.long_mask(np.array([1300.0, 7200.0, 7201.0])).tolist() == [True, True, False]
Vn = np.array([[1.0, 0.0], [np.nan, np.nan], [0.0, 1.0], [1.0, 1.0]])
mu_, comps_ = M.fit_pca(Vn, 1)
assert np.all(np.isfinite(mu_)) and np.all(np.isfinite(comps_))
assert np.isnan(M.apply_pca(Vn, mu_, comps_)[1]).all()
# The rank rule with a channel trend: a regressor that is a channel-specific linear trend is removed.
n2 = 400
g2 = np.repeat(np.arange(40), 10)
t2 = np.tile(np.arange(10.0), 40)
x_ok = rng.normal(size=n2)
slope2 = rng.normal(size=40)[g2]
X2 = np.column_stack([x_ok, slope2 * t2])
_, kept2, dropped2, _ = M.prune_design(X2, ['x_ok', 'ch_trend'], [g2], {'x_ok'}, trend=(g2, t2))
assert kept2 == ['x_ok'] and dropped2 == ['ch_trend']
# huber_ci: with normal errors the Huber CI is close to the OLS CR1 CI and covers the true slope.
g3 = np.repeat(np.arange(200), 5)
x3 = rng.normal(size=1000)
y3 = 0.3 * x3 + rng.normal(size=200)[g3] + rng.normal(size=1000)
b3, lo3, hi3 = M.huber_ci(y3, x3[:, None], [g3], g3, 0)
f3_ = M.fit(y3, x3[:, None], ['x'], g3, [g3])
assert lo3 < 0.3 < hi3 and abs((hi3 - lo3) / (2 * 1.972 * f3_.se[0]) - 1) < 0.25
print('ALL OK 6')

# v-4, m-7, o-4, gs-2 (review round 9).
h6e = {c: 'pass' for c in V.required_checks('H6', 'equivalence')}
assert V.finalize('H6', 'equivalence', 'Null confirmed', h6e, 7.0, dose_gate_passed=True).labels == []
assert 'low power' in V.finalize('H4', 'directional', 'Confirmed', h4, 7.0).labels[0]
cw = np.array(['a'] * 4 + ['b'] * 4)
assert M.within_share(np.array([0, 0, 0, 0, 1, 1, 1, 1.0]), cw) == 0.0
assert abs(M.within_share(np.array([0, 1, 0, 1, 0, 1, 0, 1.0]), cw) - 1.0) < 1e-12
assert abs(M.within_reliability(0.9, 0.5) - 0.8) < 1e-12 and M.within_reliability(0.9, 0.05) == 0.0
day = 86400.0
assert M.date_approx_week(np.array([21 * day, 21 * day + 300, 21 * day + 3600, 10 * day, 35 * day])).tolist() == [True, True, False, False, False]
ci_ = np.array(['a', 'a', 'b', 'b', 'a', 'a', 'b', 'b'])
tr_ = np.array([1, 0, 1, 0, 1, 0, 1, 1], bool)
ml_ = np.array([0, 0, 0, 0, 1, 1, 1, 1], bool)
assert M.interaction_informative(ci_, tr_, ml_) == 1   # solo rows: a and b; multi_live rows: a only
# o-4: res_h2_d7 uses the effective age of the first reading.
assert O.h2_effective_age(np.array([1.0, 3.0]))[0] == 2.0
# gs-2: 1b and 1c result files and the readings.ts schema they meet.
# (A test of the withheld text-detector files is left out of the public copy.)
print('ALL OK 7')

# m-8, v-5, f-2 (review round 10).
# huber_ci: with heavy-tailed errors the CI width is close to a cluster bootstrap of huber_sign (m-7 was 18% narrow).
rng8 = np.random.default_rng(7)
G8, m8 = 300, 5
g8 = np.repeat(np.arange(G8), m8)
x8 = rng8.normal(size=G8 * m8)
y8 = 0.3 * x8 + rng8.normal(size=G8)[g8] + _st.t.rvs(3, size=G8 * m8, random_state=rng8)
_, lo8, hi8 = M.huber_ci(y8, x8[:, None], [g8], g8, 0)
boot8 = []
for _ in range(300):
    pick8 = rng8.integers(0, G8, G8)
    idx8 = (pick8[:, None] * m8 + np.arange(m8)).ravel()
    boot8.append(M.huber_sign(y8[idx8], x8[idx8][:, None], [g8])[0])
ratio8 = (hi8 - lo8) / (2 * _st.t.ppf(0.975, G8 - 1) * np.std(boot8, ddof=1))
assert 0.9 < ratio8 < 1.12, ratio8
# r_three_directional applies directional_check to each fit, with the headline 95% CI.
hl8 = (0.01, 0.05)
assert V.r_three_directional([(0.03, (0.01, 0.05))] * 3, 1, hl8) == 'pass'
assert V.r_three_directional([(0.03, (0.01, 0.05)), (0.09, (0.06, 0.12)), (0.03, (0.01, 0.05))], 1, hl8) == 'shifted'
assert V.r_three_directional([(0.03, (0.01, 0.05)), (-0.01, (-0.03, 0.01)), (0.09, (0.06, 0.12))], 1, hl8) == 'unconfirmed'
assert V.r_three_directional([(0.03, (0.01, 0.05)), (-0.04, (-0.06, -0.02)), (0.02, (0.0, 0.04))], 1, hl8) == 'fail'
# (A test of the withheld text-detector files is left out of the public copy.)
print('ALL OK 8')

# m-9 (review round 11).
# The age spline is never dropped: alone over the limit, or with a control, the rule leaves it in.
assert M.vif_next_drop({M.SPLINE_TERM: 4.0, M.MONTH_TERM: 1.8}, set()) is None
assert M.vif_next_drop({M.SPLINE_TERM: 4.0, M.MONTH_TERM: 3.5}, set()) == M.MONTH_TERM
assert M.vif_next_drop({M.SPLINE_TERM: 9.0, 'ln_duration': 3.3}, set()) == 'ln_duration'
# fit_pca takes the float16 title vectors that run_embed.py writes.
mu9, comps9 = M.fit_pca(np.random.default_rng(9).normal(size=(50, 8)).astype(np.float16), k=3)
assert comps9.shape == (3, 8) and comps9.dtype == np.float64
# quartile_tiers: one value per channel, numpy 'linear' cuts over channels, tier 1 to 4, a tie at a cut goes up.
cl9 = np.array(['a'] * 1 + ['b'] * 2 + ['c'] * 3 + ['d'] * 4 + ['e'] * 5)
t9 = M.quartile_tiers(cl9, np.array([float(n) for n in [1] + [2] * 2 + [3] * 3 + [4] * 4 + [5] * 5]))
assert t9 == {'a': 1, 'b': 2, 'c': 3, 'd': 4, 'e': 4}, t9
assert M.quartile_tiers(np.array(['a', 'b']), np.array([np.nan, 2.0])) == {'b': 4}
print('ALL OK 9')
