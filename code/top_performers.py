"""Exploratory, added after the results (24 Dec 2026). No verdict, no change to any label.

What do top-performing channels do in the opening? One row per channel, solo or pooled stratum of each hypothesis.

A. snapshot: habit rate of the top 10%, the next 40%, and the bottom 50% of channels by usual views per day (VPD).
   Usual VPD = median views per day of the channel's long-form videos that are NOT in cohort A and are 30 to 730 days
   old (5+ videos), so the ranking shares no video with the habit rates. The adjusted gap controls for title topic
   (20 components), country (25 largest and "other"), video length, and multi-speaker format.
B. growth: median VPD of videos published 1 Jul to 16 Nov 2026 on the habit rate of 1 Jan to 30 Apr 2026, at the same
   VPD before 2026. Steps: base (start VPD, length, uploads); + topic, country, format; + January to April VPD.

Each step runs on all channels, and on the non-holdout and holdout channels alone. HC1 intervals.
Input data/channel_country.jsonl: the country of each channel, read on 24 Dec 2026.
Run from the study folder: python code/top_performers.py. Writes data/top_performers.json once.
"""
from __future__ import annotations

import os
import sys
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import analyze as D  # noqa: E402
import frozen as F  # noqa: E402
import model as M  # noqa: E402

VERSION = "tp-1"
DAY = 86400
JAN, MAY, JUL, END = (D.parse_ts(f"2026-{d}T00:00:00Z") for d in ("01-01", "05-01", "07-01", "11-17"))
SAMPLES = (("all", None), ("non-holdout", False), ("holdout", True))


def usual_vpd(d: dict[str, dict[str, float]], k: int) -> dict[str, float]:
    return {c: float(np.log(np.median(list(x.values())) + 0.01)) for c, x in d.items() if len(x) >= k}


def ols(cols: list[np.ndarray], y: np.ndarray) -> list[float]:
    """Coefficient of the second column with an HC1 95% interval. Constant control columns are dropped."""
    X = np.column_stack([cols[0], cols[1], *(c for c in cols[2:] if c.std() > 1e-9)]).astype(float)
    P = np.linalg.pinv(X.T @ X)
    b = P @ X.T @ y
    r = y - X @ b
    cov = P @ (X.T * r**2) @ X @ P * len(y) / (len(y) - X.shape[1])
    s = float(cov[1, 1]) ** 0.5
    return [float(b[1]), float(b[1]) - 1.96 * s, float(b[1]) + 1.96 * s]


def pct(v: list[float]) -> list[float]:
    return [float(100 * (np.exp(q) - 1)) for q in v]


def main() -> None:
    consts = D.ts_constants()
    metas = [D.check_readings_meta(p) for p in consts["group"]]
    A = D.load_data("A")
    ids = A.ids()
    if ids & set(consts["exclusion"]):
        raise D.InputError("cohort A holds pilot or audit2 videos")
    D.attach_views(A, D.readings_by_id(F.read_jsonl(F.data_path("readings_views_A.jsonl"))))
    D.eligibility(A, min(D.parse_ts(m["pass_started_at"]) for m in metas), False)
    wpm = {r["video_id"]: D.parse_num(r.get("hook_wpm")) for r in F.read_jsonl(F.data_path("features_A.jsonl"))}
    A["wpm"] = np.array([wpm[v] for v in A["video_id"]], dtype=float)

    pos = {str(r["video_id"]): i for i, r in enumerate(F.read_jsonl(F.data_path("title_vectors_A.ids.jsonl")))}
    try:
        tv = np.load(F.data_path("title_vectors_A.npy"), mmap_mode="r")
    except (OSError, ValueError) as e:
        raise F.DataFileError(f"title_vectors_A.npy: {e}") from e
    rows = np.array([pos.get(v, -1) for v in A["video_id"]])
    train = np.sort(rows[A["base"] & ~A["holdout_b"] & (rows >= 0)])
    mu, comps = M.fit_pca(np.asarray(tv[train[:: max(1, train.size // 120000)]], dtype=np.float64))
    pcs = np.full((A.n, comps.shape[0]), np.nan)
    have = np.flatnonzero(rows >= 0)
    for i in range(0, have.size, 50000):
        q = have[i : i + 50000]
        pcs[q] = M.apply_pca(np.asarray(tv[rows[q]], dtype=np.float64), mu, comps)

    country = {r["id"]: (r["country"] or "none").upper() for r in F.read_jsonl(F.data_path("channel_country.jsonl"))}
    top_c = [c for c, _ in Counter(country.get(c, "NONE") for c in np.unique(A["ch"][A["base"]])).most_common(25)]

    start: dict = defaultdict(dict)
    early: dict = defaultdict(dict)
    later: dict = defaultdict(dict)
    outside: dict = defaultdict(dict)

    def add(c: str, v: str, pub: float, views: float, at: float, in_a: bool) -> None:
        age = (at - pub) / DAY
        if not (np.isfinite(views) and np.isfinite(age) and age >= 30):
            return
        if not in_a and age <= 730:
            outside[c][v] = views / age
        d = start if pub < JAN else early if pub < MAY else later if JUL <= pub < END else None
        if d is not None:
            d[c][v] = views / age

    for r in F.read_jsonl(F.data_path("readings_baseline_A.jsonl")):
        add(r["channel_id"], r["video_id"], D.parse_ts(r["published_at"]), D.parse_num(r.get("latest_views")),
            D.parse_ts(r.get("latest_views_at")), r["video_id"] in ids)
    for c, v, p, w, t in zip(A["ch"], A["video_id"], A["pub"], A["views"], A["views_at"]):
        add(c, v, p, w, t, True)
    st, ea, la, ou = usual_vpd(start, 5), usual_vpd(early, 3), usual_vpd(later, 3), usual_vpd(outside, 5)

    def channels(mask: np.ndarray, col: str):
        m = mask & np.isfinite(A[col]) & np.isfinite(pcs[:, 0])
        u, cc = np.unique(A["ch"][m], return_inverse=True)
        n = np.bincount(cc)

        def avg(v: np.ndarray) -> np.ndarray:
            return np.bincount(cc, weights=v[m]) / n

        ctl = [avg(A["ln_duration"]), avg(A["multi_live"]), *(avg(pcs[:, k]) for k in range(pcs.shape[1])),
               *(np.array([country.get(c, "NONE") == t for c in u], dtype=float) for t in top_c)]
        return u, n, avg(A[col]), ctl

    items = [(h.id, {"cos_z": "cos", "you_rate_z": "you_rate"}.get(h.col, h.col), h.stratum) for h in D.HYPS]
    items.append(("wpm", "wpm", "solo"))
    out: dict = {"version": VERSION, "countries": top_c, "snapshot": [], "growth": []}
    for hid, col, stratum in items:
        for sn, hold in SAMPLES:
            base = A["base"] & D.strat(A, stratum)
            if hold is not None:
                base = base & (A["holdout_b"] == hold)
            u, n, rate, ctl = channels(base, col)
            k = np.array([n[i] >= 5 and c in ou for i, c in enumerate(u)])
            v, r = np.array([ou[c] for c in u[k]]), rate[k]
            q50, q90, q99 = np.quantile(v, [0.5, 0.9, 0.99])
            groups = {g: {"mean": float(r[m].mean()), "se": float(r[m].std(ddof=1) / m.sum() ** 0.5), "channels": int(m.sum())}
                      for g, m in (("bottom50", v < q50), ("next40", (v >= q50) & (v < q90)), ("top10", v >= q90), ("top1", v >= q99))}
            dec = np.searchsorted(np.quantile(v, np.arange(0.1, 1, 0.1)), v, side="right")
            one = np.ones(v.size)
            gap = ols([one, v >= q90, (v >= q50) & (v < q90), *(c[k] for c in ctl)], r)
            out["snapshot"].append({"id": hid, "sample": sn, "videos": int(n[k].sum()), "channels": int(k.sum()),
                                    "vpd_cuts": [float(np.exp(q)) for q in (q50, q90, q99)], "groups": groups,
                                    "deciles": [float(r[dec == d].mean()) for d in range(10)], "top10_minus_bottom50_adj": gap})
            u, n, rate, ctl = channels(base & (A["pub"] >= JAN) & (A["pub"] < MAY), col)
            k = np.array([n[i] >= 3 and c in st and c in ea and c in la for i, c in enumerate(u)])
            a, y, e = (np.array([d[c] for c in u[k]]) for d in (st, la, ea))
            x = (rate[k] - rate[k].mean()) / rate[k].std()
            b0 = [np.ones(a.size), x, a, a**2, ctl[0][k], np.log(n[k])]
            b1 = [*b0, *(c[k] for c in ctl[1:])]
            out["growth"].append({"id": hid, "sample": sn, "channels": int(k.sum()), "rate_sd": float(rate[k].std()),
                                  "base_pct": pct(ols(b0, y)), "topic_country_pct": pct(ols(b1, y)),
                                  "plus_early_vpd_pct": pct(ols([*b1, e], y))})
            s, g = out["snapshot"][-1], out["growth"][-1]
            print(hid, sn, s["channels"], s["videos"], [round(x["mean"], 3) for x in groups.values()],
                  "gap", [round(q, 3) for q in gap], "| grow", g["channels"],
                  *([round(q, 1) for q in g[z]] for z in ("base_pct", "topic_country_pct", "plus_early_vpd_pct")), flush=True)
            if sn == "all" and hid in ("H3", "wpm"):
                print("  deciles", [round(q, 3) for q in s["deciles"]], "cuts", [round(q, 1) for q in s["vpd_cuts"]])
    F.write_once("top_performers.json", D.clean(out), {"script_version": VERSION})


if __name__ == "__main__":
    main()
