"""Exploratory (24 Dec 2026, after the Study 009 verdicts). Not part of the locked study; no verdict.

1. het: does the within-channel effect of each trait differ between channels? Split each channel's videos into two
   halves, estimate the channel's slope in each half. Noise is independent between halves, so the covariance of the two
   slopes over channels is the variance of the true slopes. Random halves (20 draws) and early/late halves.
2. mod: does the effect change with the channel's usual views per day (VPD)? VPD comes from the channel's videos that
   are NOT in cohort A, so it shares no video with the outcome.
3. prev: how often do high-VPD and low-VPD channels use each trait?

Run on the non-holdout 80% (explore) and the holdout 20% (check) separately. Writes data/channel_variance.json once.

Version: cv-1
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict

import numpy as np

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
os.chdir(S)
import analyze as D  # noqa: E402
import frozen as F  # noqa: E402
import model as M  # noqa: E402

OUT = os.path.join(S, "data", "channel_variance.json")
rng = np.random.default_rng(9)
pct = lambda b: 100 * (np.exp(b) - 1)  # noqa: E731


def csum(codes, v, n):
    return np.bincount(codes, weights=v, minlength=n)


def slopes(x, y, code, n):
    """Per-group OLS slope with the group mean removed. Returns slope, Sxx, HC1-type SE, count."""
    k = np.maximum(csum(code, np.ones_like(x), n), 1)
    xd = x - (csum(code, x, n) / k)[code]
    yd = y - (csum(code, y, n) / k)[code]
    sxx = csum(code, xd * xd, n)
    b = np.divide(csum(code, xd * yd, n), sxx, out=np.full(n, np.nan), where=sxx > 1e-9)
    e = yd - np.nan_to_num(b)[code] * xd
    adj = k / np.maximum(k - 2, 1)
    se = np.sqrt(np.divide(adj * csum(code, (xd * e) ** 2, n), sxx**2, out=np.full(n, np.nan), where=sxx > 1e-9))
    return b, sxx, se, k


def halves_stat(x, y, code, n, halves):
    A = np.zeros(n); B = np.zeros(n); C = np.zeros(n)
    for h in halves:
        b1, s1, _, _ = slopes(x[h], y[h], code[h], n)
        b2, s2, _, _ = slopes(x[~h], y[~h], code[~h], n)
        ok = np.isfinite(b1) & np.isfinite(b2)
        w = np.where(ok, np.divide(s1 * s2, s1 + s2, out=np.zeros(n), where=(s1 + s2) > 0), 0)
        b1 = np.nan_to_num(b1); b2 = np.nan_to_num(b2)
        A += w * b1 * b2; B += w; C += w * (b1 + b2) / 2
    keep = B > 0
    A, B, C = A[keep], B[keep], C[keep]
    f = lambda i: A[i].sum() / B[i].sum() - (C[i].sum() / B[i].sum()) ** 2  # noqa: E731
    v = f(np.arange(A.size))
    bs = np.array([f(rng.integers(0, A.size, A.size)) for _ in range(400)])
    return {"var": v, "lo": np.quantile(bs, .025), "hi": np.quantile(bs, .975), "mean": C.sum() / B.sum(),
            "channels": int(A.size)}


sd = lambda v: float(np.sqrt(v)) if v > 0 else 0.0  # noqa: E731


def main():
    consts = D.ts_constants()
    rmeta = {p: D.check_readings_meta(p) for p in consts["group"]}
    pass_s = min(D.parse_ts(m["pass_started_at"]) for m in rmeta.values())
    A = D.load_data("A")
    D.attach_views(A, D.readings_by_id(F.read_jsonl(F.data_path("readings_views_A.jsonl"))))
    D.eligibility(A, pass_s, False)
    scale, _ = D.standardization(A)
    D.apply_scale(A, scale)

    ids = A.ids()
    vp = defaultdict(dict)
    for r in F.read_jsonl(F.data_path("readings_baseline_A.jsonl")):
        if r["video_id"] in ids:
            continue
        v, t, p = D.parse_num(r.get("latest_views")), D.parse_ts(r.get("latest_views_at")), D.parse_ts(r["published_at"])
        age = (t - p) / 86400
        if np.isfinite(v) and np.isfinite(age) and 30 <= age <= 730:
            vp[r["channel_id"]][r["video_id"]] = v / age
    vpd = {c: float(np.median(list(d.values()))) for c, d in vp.items() if len(d) >= 5}
    A["lv"] = np.array([np.log(vpd[c] + 0.01) if c in vpd else np.nan for c in A["ch"]])
    print("channels with an outside VPD (5+ other videos aged 30-730 days):", len(vpd),
          "of", np.unique(A["ch"][A["base"]]).size, flush=True)

    ctx = D.Ctx([])
    res = {"het": [], "mod": [], "prev": []}
    for sname, smask in (("explore", ~A["holdout_b"]), ("check", A["holdout_b"])):
        base = A["base"] & smask
        chv = {c: v for c, v in zip(A["ch"][base], A["lv"][base]) if np.isfinite(v)}
        cuts = np.quantile(list(chv.values()), [.25, .5, .75])
        print(f"\n## {sname}: VPD quartile cuts", np.round(np.exp(cuts), 2), "channels", len(chv), flush=True)
        for h in D.HYPS:
            mask = base & D.strat(A, h.stratum)
            fo = D.run(ctx, A, f"x|{sname}|{h.model}|{h.stratum}", mask, h.model)
            if fo is None or h.col not in fo.names:
                continue
            j = fo.names.index(h.col)
            Z = M.absorb(np.column_stack([fo.y, fo.X]), fo.fes)
            oth = [i for i in range(fo.X.shape[1]) if i != j]
            yt = Z[:, 0] - Z[:, 1:][:, oth] @ fo.fit.beta[oth]
            x = Z[:, 1 + j]
            _, code = np.unique(fo.cluster, return_inverse=True)
            n = int(code.max()) + 1
            rnd = halves_stat(x, yt, code, n, [rng.random(x.size) < .5 for _ in range(20)])
            pub = A["pub"][fo.idx]
            order = np.lexsort((pub, code))
            cnt = np.bincount(code, minlength=n)
            pos = np.empty(x.size); pos[order] = np.arange(x.size) - np.repeat(np.cumsum(cnt) - cnt, cnt)
            tim = halves_stat(x, yt, code, n, [pos < cnt[code] / 2])
            perm = order[np.lexsort((rng.random(x.size), code[order]))]
            xs = np.empty_like(x); xs[order] = x[perm]
            nul = halves_stat(xs, yt, code, n, [rng.random(x.size) < .5 for _ in range(20)])
            b, sxx, se, k = slopes(x, yt, code, n)
            big = (k >= 40) & np.isfinite(b) & (se > 0)
            if h.level != "scalar":
                raw = fo.X[:, j]
                n1 = csum(code, raw, n)
                big &= (n1 >= 8) & (k - n1 >= 8)
            z = b[big] / se[big]
            bn, _, sen, _ = slopes(xs, yt, code, n)
            zn = bn[big] / sen[big]
            s = sd(rnd["var"]); m = float(fo.fit.beta[j])
            from math import erf
            share_pos = 0.5 * (1 + erf(m / s / 2**.5)) if s > 0 else float(m > 0)
            r = {"sample": sname, "h": h.id, "avg_pct": pct(m), "sd_log": s, "sd_lo": sd(rnd["lo"]), "sd_hi": sd(rnd["hi"]),
                 "null_sd": sd(nul["var"]), "null_hi": sd(nul["hi"]), "time_sd": sd(tim["var"]), "time_lo": sd(tim["lo"]),
                 "time_hi": sd(tim["hi"]), "low10": pct(m - 1.2816 * s), "high10": pct(m + 1.2816 * s),
                 "share_pos": share_pos, "channels": rnd["channels"], "big": int(big.sum()),
                 "z_pos": float(np.mean(z > 1.96)) if z.size else None, "z_neg": float(np.mean(z < -1.96)) if z.size else None,
                 "zn_pos": float(np.mean(zn > 1.96)) if z.size else None, "zn_neg": float(np.mean(zn < -1.96)) if z.size else None}
            res["het"].append(r)
            print("HET", sname, h.id, {a: (round(v, 3) if isinstance(v, float) else v) for a, v in r.items() if a not in ("sample", "h")}, flush=True)

            # moderation by outside VPD and by subscribers
            q = []
            lv = A["lv"]
            for i, (lo, hi) in enumerate(zip([-np.inf, *cuts], [*cuts, np.inf])):
                f = D.run(ctx, A, f"q{i}|{sname}|{h.model}|{h.stratum}", mask & (lv >= lo) & (lv < hi), h.model)
                if f is None or h.col not in f.names:
                    q.append(None); continue
                c = f.fit.ci(h.col, .95)
                q.append([round(float(pct(v)), 1) for v in (f.fit.beta[f.names.index(h.col)], *c)])
            tr = {}
            for nm, mv in (("vpd", lv), ("subs", np.log1p(A["subs"]))):
                val = mv[fo.idx]; ok = np.isfinite(val)
                u = np.unique(fo.cluster[ok], return_index=True)[1]
                vz = (val - val[ok][u].mean()) / val[ok][u].std()
                X2 = np.column_stack([fo.X[ok], fo.X[ok, j] * vz[ok]])
                f = M.fit(fo.y[ok], X2, fo.names + ["int"], fo.cluster[ok], [fe[ok] for fe in fo.fes])
                tr[nm] = {"per_sd_pct": float(pct(f.beta[-1])), "p": float(f.p[-1])}
            res["mod"].append({"sample": sname, "h": h.id, "quartiles": q, **tr})
            print("MOD", sname, h.id, q, {a: (round(v["per_sd_pct"], 2), round(v["p"], 4)) for a, v in tr.items()}, flush=True)

            # prevalence: one rate per channel, 5+ eligible videos
            pm = mask & np.isfinite(A[h.col]) & np.isfinite(lv)
            u, cc = np.unique(A["ch"][pm], return_inverse=True)
            nn = np.bincount(cc)
            rate = np.bincount(cc, weights=A[h.col][pm]) / nn
            lvc = np.bincount(cc, weights=lv[pm]) / nn
            sbc = np.bincount(cc, weights=np.nan_to_num(np.log1p(A["subs"][pm]))) / nn
            dur = np.bincount(cc, weights=A["ln_duration"][pm]) / nn
            g = nn >= 5
            rate, lvc, sbc, dur = rate[g], lvc[g], sbc[g], dur[g]
            dec = np.searchsorted(np.quantile(lvc, np.arange(.1, 1, .1)), lvc)
            means = [round(float(rate[dec == d].mean()), 3) for d in range(10)]
            from scipy.stats import spearmanr
            rho = np.asarray(spearmanr(rate, lvc), dtype=float)
            zc = lambda a: (a - a.mean()) / a.std()  # noqa: E731
            X = np.column_stack([np.ones(rate.size), zc(lvc), zc(sbc), zc(dur)])
            bt = np.linalg.lstsq(X, zc(rate), rcond=None)[0]
            res["prev"].append({"sample": sname, "h": h.id, "deciles": means, "rho": float(rho[0]), "p": float(rho[1]),
                                "partial_beta": float(bt[1]), "channels": int(rate.size)})
            print("PREV", sname, h.id, means, "rho", round(float(rho[0]), 3), "partial", round(float(bt[1]), 3), int(rate.size), flush=True)
    try:
        with open(OUT, "x") as fh:
            json.dump(res, fh, indent=1)
    except OSError as e:
        raise SystemExit(f"cannot write {OUT}: {e}") from e


if __name__ == "__main__":
    main()
