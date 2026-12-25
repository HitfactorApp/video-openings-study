"""Write the published aggregates (chart data) from data/report.json, data/between_channel.json,
data/top_performers.json, data/channel_variance.json, and data/features_A.jsonl. Run from the study folder: python code/aggregates.py. Writes aggregates/*.csv.
No video ID, channel ID, or title leaves the data folder; every row is a count, a share, or an estimate."""
from __future__ import annotations

import csv
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import frozen as F  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "aggregates")
PUBLISHED = ("H1", "H2a", "H5a")
LABELS = {
    "H1": "Opening matches the title (per 1 SD)", "H2a": "Opening says a title key word",
    "H2b": "Opening repeats over half the title", "H3": "Greeting in the first 25 words",
    "H4": "First-hand proof in the first 60 s", "H5a": "Solo creator says \"we\" a lot",
    "H5b": "Company voice", "H6": "\"You\" in the first 30 s (per 1 SD)", "H7a": "Speech starts after 3 s",
    "H7b": "Speech starts after 5 s", "H7c-slow": "Pace under 135 words a minute",
    "H7c-fast": "Pace over 195 words a minute",
}


def load_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise F.DataFileError(f"{path}: {e}") from e


def r1(x) -> float | str:
    return "" if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 1)


def write(name: str, header: list[str], rows: list[list]) -> None:
    try:
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
    except OSError as e:
        raise F.DataFileError(f"{name}: {e}") from e


def main() -> None:
    T = load_json(F.data_path("report.json"))["tables"]
    heads = {r["hypothesis"]: r for r in T["headline"] if r["hypothesis"] in LABELS}
    b = {r["hypothesis"]: r for r in T["cohort_b"] if r["hypothesis"] in LABELS}

    write("headline.csv", ["test", "trait", "pct", "ci95_lo", "ci95_hi", "q", "mde_pct", "verdict", "published",
                           "labels", "cohort_b_pct", "cohort_b_ci95_lo", "cohort_b_ci95_hi"],
          [[h, LABELS[h], r1(r["pct"]), r1(r["ci95_pct"][0]), r1(r["ci95_pct"][1]), round(r["q"], 3),
            r1(r["mde_pct"]), r["verdict"], r["published"], "; ".join(r["labels"]),
            r1(b[h]["pct"]), r1(b[h]["ci95_pct"][0]), r1(b[h]["ci95_pct"][1])] for h, r in heads.items()])

    rows = []
    for r in T["required_checks"] + T["reported_checks"]:
        if r.get("hypothesis") in PUBLISHED and r.get("pct") is not None and r.get("ci95_pct"):
            rows.append([r["hypothesis"], r["check"], r.get("result", ""), r1(r["pct"]), r1(r["ci95_pct"][0]),
                         r1(r["ci95_pct"][1])])
    write("robustness_published.csv", ["test", "check", "result", "pct", "ci95_lo", "ci95_hi"], rows)

    write("h1_curve.csv", ["decile", "n", "cos_z_lo", "cos_z_hi", "mean_residual_ln_views", "pct_vs_mean"],
          [[r["bin"], r["n"], round(r["x_lo"], 2), round(r["x_hi"], 2), round(r["mean_resid"], 4),
            r1(100 * (math.exp(r["mean_resid"]) - 1))]
           for r in T["curves"] if r["hypothesis"] == "H1" and r["bin"] != "nonlinearity"])

    write("combined_score.csv", ["metric", "value"],
          [[r["metric"], round(r["value"], 4)] for r in T["h8"] if "value" in r])

    bc = load_json(F.data_path("between_channel.json"))["rows"]
    write("between_channel.csv", ["test", "model", "pct", "ci95_lo", "ci95_hi", "videos", "channels"],
          [[r["hypothesis"], k, r1(r[k]["pct"]), r1(r[k]["ci95_pct"][0]), r1(r[k]["ci95_pct"][1]), r[k]["n"],
            r[k]["g"]] for r in bc for k in ("simple", "adjusted", "within")])

    tp = load_json(F.data_path("top_performers.json"))
    names = {**LABELS, "wpm": "Words a minute"}
    write("top_channels.csv", ["trait", "sample", "videos", "channels", "top10", "bottom50", "adjusted_gap", "ci95_lo",
                               "ci95_hi", *(f"decile_{i}" for i in range(1, 11))],
          [[names[r["id"]], r["sample"], r["videos"], r["channels"], round(r["groups"]["top10"]["mean"], 3),
            round(r["groups"]["bottom50"]["mean"], 3), *(round(v, 3) for v in r["top10_minus_bottom50_adj"]),
            *(round(v, 3) for v in r["deciles"])] for r in tp["snapshot"] if r["id"] in names])
    write("top_channels_later_views.csv", ["trait", "sample", "channels", "adjusted_for", "pct_per_sd", "ci95_lo", "ci95_hi"],
          [[names[r["id"]], r["sample"], r["channels"], label, *(r1(v) for v in r[k])]
           for r in tp["growth"] if r["id"] in names
           for k, label in (("base_pct", "views before 2026"), ("topic_country_pct", "+ topic and country"),
                            ("plus_early_vpd_pct", "+ views January to April"))])

    var = []
    for r in load_json(F.data_path("channel_variance.json"))["het"]:
        if r["h"] not in ("H1", "H2a"):
            continue
        m, sd = math.log(1 + r["avg_pct"] / 100), r["time_sd"]
        lo, hi = (r1(100 * (math.exp(m + z * sd) - 1)) for z in (-1.2816, 1.2816))
        var.append([LABELS[r["h"]], "holdout" if r["sample"] == "check" else "non-holdout", r["channels"],
                    r1(r["avg_pct"]), round(sd, 3), round(r["time_lo"], 3), round(r["time_hi"], 3), lo, hi,
                    round(0.5 * (1 + math.erf(m / sd / 2**0.5)), 2)])
    write("channel_variance.csv", ["trait", "sample", "channels", "avg_pct", "lasting_sd_log", "sd_lo", "sd_hi",
                                   "middle80_lo_pct", "middle80_hi_pct", "share_of_channels_with_a_gain"], var)

    keys = ["greeting", "earned_proof", "org_voice", "plural_we_rate", "you_your", "meta_opener", "concrete_number"]
    n = anchor = parrot = 0
    hits = dict.fromkeys(keys, 0)
    solo = late3 = late5 = slow = fast = 0
    for r in F.read_jsonl(F.data_path("features_A.jsonl")):
        if r.get("paid_label"):
            continue
        n += 1
        o = r.get("title_overlap_15s") or 0
        anchor += o > 0
        parrot += o > 0.5
        for k in keys:
            hits[k] += bool(r.get(k))
        if r.get("stratum") == "solo":
            solo += 1
            late3 += r.get("speech_start") in ("late_3_5", "late_5")
            late5 += r.get("speech_start") == "late_5"
            slow += r.get("pace") == "slow"
            fast += r.get("pace") == "fast"
    base = [["title key word in the first 15 s", "all", anchor / n], ["over half the title in the first 15 s", "all",
                                                                       parrot / n]]
    base += [[k, "all", v / n] for k, v in hits.items()]
    base += [["speech starts after 3 s", "solo", late3 / solo], ["speech starts after 5 s", "solo", late5 / solo],
             ["pace under 135 wpm", "solo", slow / solo], ["pace over 195 wpm", "solo", fast / solo]]
    write("base_rates.csv", ["trait", "videos", "share"], [[t, s, round(v, 3)] for t, s, v in base])
    print(f"wrote aggregates for {n} eligible cohort A videos ({solo} solo)")


if __name__ == "__main__":
    main()
