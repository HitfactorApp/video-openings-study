"""Between-channel comparison for the published tests (a reported deviation, 22 December 2026; descriptive only).

The statistician review asked for the protocol's "simple vs. adjusted" comparison next to the within-channel
headline. The preregistration did not lock it, so it gives no verdict and changes no label. It imports the frozen
driver (d-1) and changes nothing in it. For H1, H2a, and H5a it refits the exact headline estimation sample
(cohort A holdout, the headline stratum, the rows after prepare) three ways, each with CR1 errors by channel:

  simple    ln(1 + views) on the trait alone, an intercept, no controls, no fixed effects
  adjusted  the full headline design (traits, controls, age spline) with the publish-month FE, no channel FE
  within    the headline fit (channel FE and month FE); it must equal data/report.json

Run from the study folder: python code/between_channel.py. Writes data/between_channel.json once.
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import analyze as D  # noqa: E402
import frozen as F  # noqa: E402
import model as M  # noqa: E402
import verdict as V  # noqa: E402

TESTS = ("H1", "H2a", "H5a")


def row(f: M.Fit, name: str) -> dict:
    i = f.names.index(name)
    b = float(f.beta[i])
    lo, hi = f.ci(name, 0.95)
    return {"beta": b, "pct": V.pct(b), "ci95_pct": [V.pct(lo), V.pct(hi)], "p": float(f.p[i]), "n": f.n, "g": f.g}


def main() -> None:
    head = F.frozen_head()
    consts = D.ts_constants()
    rmeta = {p: D.check_readings_meta(p) for p in consts["group"]}
    pass_s = min(D.parse_ts(m["pass_started_at"]) for m in rmeta.values())
    A = D.load_data("A")
    if A.ids() & set(consts["exclusion"]):
        raise D.InputError("cohort A holds pilot or audit2 IDs")
    D.check_holdout(A)
    D.attach_views(A, D.readings_by_id(F.read_jsonl(F.data_path("readings_views_A.jsonl"))))
    D.eligibility(A, pass_s, False)
    scale, _ = D.standardization(A)
    D.apply_scale(A, scale)
    ctx = D.Ctx([])
    ho = A["base"] & A["holdout_b"]
    out = []
    for hid in TESTS:
        h = next(x for x in D.HYPS if x.id == hid)
        fo = D.run(ctx, A, D.fit_key(h.model, h.stratum, "holdout"), ho & D.strat(A, h.stratum), h.model)
        if fo is None:
            raise D.InputError(f"{hid}: no headline fit")
        within = row(fo.fit, h.col)
        adjusted = row(M.fit(fo.y, fo.X, fo.names, fo.cluster, [A["month"][fo.idx]]), h.col)
        one = np.zeros(fo.idx.size)
        simple = row(M.fit(fo.y, A[h.col][fo.idx][:, None], [h.col], fo.cluster, [one]), h.col)
        out.append({"hypothesis": hid, "trait": h.col, "simple": simple, "adjusted": adjusted, "within": within})
        print(hid, {k: round(v["pct"], 2) for k, v in (("simple", simple), ("adjusted", adjusted),
                                                       ("within", within))}, flush=True)
    F.write_once("between_channel.json", {"git_head": head, "rows": out}, {"script": "between_channel.py"})


if __name__ == "__main__":
    main()
