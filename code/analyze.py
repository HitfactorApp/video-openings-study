"""Study 009 analysis driver (driver version d-1). Python: labs/.venv. Run from the study folder.

  python code/analyze.py synthetic  the synthetic run: the real feature and embedding files of A, A2, A_long, and C
                                    with random readings, and a synthetic cohort B (20,000 random cohort A feature
                                    rows with random channel IDs, publish dates in 6-12 December 2026, and random
                                    Hour-2 and Day-7 readings). Writes data/driver_synthetic_report.json and
                                    data/driver_synthetic.meta.json (driver SHA-256, rows per report table, cohorts).
  python code/analyze.py step2      step 2 on the non-holdout 80% of cohort A: the rank-rule removals, the VIF rule,
                                    the row counts, the residual SD and planning MDE, the within-channel shares.
                                    It prints no trait coefficient, standard error, or p-value. Writes data/step2.json.
  python code/analyze.py report     steps 3 and 4: the holdout headline, the checks, A2, rel_d7, H8, the curves,
                                    cohort C, and cohort B when its files exist. Writes data/report_interim.json
                                    (no cohort B files yet; a verdict that needs cohort B is "pending cohort B") or
                                    data/report.json. Each file is written once.

preregistration.md ("Analysis driver") locks the role of this file: it joins the extraction files and the readings,
builds each design matrix from the formulas of the preregistration, and calls only the frozen functions of
code/model.py, code/outcomes.py, and code/verdict.py. The rules come from those files. The few locked values that no
frozen file holds are in PREREG below, each with its preregistration section. The constants of the TypeScript files
(the coverage rule, the expansion gate, the pass times, the exclusion manifests) come from those files through Bun.

The readings files hold text numbers (bigint and numeric as JSON strings) and ISO timestamps; parse_num and parse_ts
read them, and the synthetic run writes the same types.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, cast

import numpy as np

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CODE_DIR)

import frozen as F  # noqa: E402
import model as M  # noqa: E402
import outcomes as O  # noqa: E402
import verdict as V  # noqa: E402
from embed import EMBED_VERSION  # noqa: E402
from features import FEATURE_VERSION  # noqa: E402
from patterns import FORMAT_VERSION, is_holdout_channel  # noqa: E402
from patterns import VERSION as PATTERNS_VERSION  # noqa: E402

DRIVER_VERSION = "d-1"

# Code versions that the preregistration (Frozen code) locks, and the accepted data-file versions (Data-file versions).
CODE_VERSIONS = {
    "model": (M.MODEL_VERSION, "m-9"), "verdict": (V.VERDICT_VERSION, "v-5"), "outcomes": (O.OUTCOME_VERSION, "o-5"),
    "features": (FEATURE_VERSION, "f-2"), "patterns": (PATTERNS_VERSION, "v4"), "format": (FORMAT_VERSION, "f3"),
    "embed": (EMBED_VERSION, "e-2"), "frozen": (F.FROZEN_VERSION, "fz-1"),
}
ACCEPT_COHORT = {"c-3", "c-4"}
ACCEPT_SLICES = {"x-1", "x-2", "x-3"}
ACCEPT_READINGS = {"r-4", "r-5", "r-6"}
ACCEPT_FEATURES = {"A": ("rf-2", "f-2"), "A2": ("rf-2", "f-2"), "A_long": ("rf-2", "f-2"), "B": ("rf-2", "f-2"),
                   "C": ("rf-1", "f-1")}
ACCEPT_EMBED = ("re-1", "e-2")
ACCEPT_GATES = {"gs-2"}

# Locked values of preregistration.md that no frozen file holds.
PREREG = {
    "pooled_reliability": {"H6": 0.913, "H2b": 1.0},  # Equivalence tests, Attenuation (inputs locked in R11)
    "under_views": 20,  # Primary analysis, Headline number: the share of the headline sample under 20 views
    "tier_hold_min": 3,  # Reported checks: the direction holds in at least 3 of 4 tiers or quartiles
    "read_age_lines": {"A": 10_000, "A2": 500},  # Reported checks, Reading age
    "read_recent_days": 7,  # Reported checks, Reading age: the share read in the 7 days before VIEWS_PASS
    "curve_bins": 10,  # H1 and H6 curves: deciles
    "curve_ns_df": 3,  # H1 and H6 curves: ns_basis(x, df = 3)
}

CONTROLS = ["ln_duration", "has_punctuation", "title_word_count", "multi_live"]
MAIN_TRAITS = ["greeting", "earned_proof", "org_voice", "you_rate_z", "ss_late_3_5", "ss_late_5", "ss_unmeasured",
               "pace_slow", "pace_fast", "pace_unmeasured", "meta_opener", "concrete_number"]
# A trait term is one block for the VIF rule (a trait with its levels).
TRAIT_TERMS = {
    "greeting": ["greeting"], "earned_proof": ["earned_proof"], "org_voice": ["org_voice"], "you_rate": ["you_rate_z"],
    "speech_start": ["ss_late_3_5", "ss_late_5", "ss_unmeasured"], "pace": ["pace_slow", "pace_fast", "pace_unmeasured"],
    "meta_opener": ["meta_opener"], "concrete_number": ["concrete_number"],
}


def _swap(base: list[str], old: list[str], new: list[str]) -> list[str]:
    i = base.index(old[0])
    return [c for c in base[:i] if c not in old] + new + [c for c in base[i:] if c not in old]


# Model formulas (Primary analysis): (trait columns in order, extra controls after the age spline).
MODELS: dict[str, tuple[list[str], list[str]]] = {
    "main": (MAIN_TRAITS, []),
    "h5a": (_swap(MAIN_TRAITS, ["org_voice"], ["plural_we_rate"]), []),
    "h7a": (_swap(MAIN_TRAITS, ["ss_late_3_5", "ss_late_5"], ["ss_late_3"]), []),
    "h1": (MAIN_TRAITS + ["cos_z"], ["ln_words_15s"]),
    "h2": (MAIN_TRAITS + ["title_anchor", "title_parrot"], ["ln_words_15s"]),
    "h6flag": (_swap(MAIN_TRAITS, ["you_rate_z"], ["you_your"]), []),  # reported check: the 1-token flag
    "h8": (MAIN_TRAITS + ["cos_z"], []),  # H8 trait set: the main-model traits plus cos_title_h15
}


@dataclass(frozen=True)
class Hyp:
    id: str
    model: str
    col: str
    kind: str  # directional | equivalence
    sign: int  # predicted sign; 0 for equivalence
    stratum: str  # solo | pooled
    level: str  # binary | scalar | level
    ref: str = ""  # reference level column for a multi-level trait
    alone: tuple[str, ...] = ()  # the trait term for "each trait alone"


HYPS = [
    Hyp("H1", "h1", "cos_z", "directional", 1, "pooled", "scalar", alone=("cos_z",)),
    Hyp("H2a", "h2", "title_anchor", "directional", 1, "pooled", "binary", alone=("title_anchor",)),
    Hyp("H2b", "h2", "title_parrot", "equivalence", 0, "pooled", "binary", alone=("title_anchor", "title_parrot")),
    Hyp("H3", "main", "greeting", "directional", -1, "solo", "binary", alone=("greeting",)),
    Hyp("H4", "main", "earned_proof", "directional", 1, "pooled", "binary", alone=("earned_proof",)),
    Hyp("H5a", "h5a", "plural_we_rate", "directional", -1, "solo", "binary", alone=("plural_we_rate",)),
    Hyp("H5b", "main", "org_voice", "directional", -1, "solo", "binary", alone=("org_voice",)),
    Hyp("H6", "main", "you_rate_z", "equivalence", 0, "pooled", "scalar", alone=("you_rate_z",)),
    Hyp("H7a", "h7a", "ss_late_3", "directional", -1, "solo", "level", "ss_on_time", ("ss_late_3", "ss_unmeasured")),
    Hyp("H7b", "main", "ss_late_5", "directional", -1, "solo", "level", "ss_on_time", tuple(TRAIT_TERMS["speech_start"])),
    Hyp("H7c-slow", "main", "pace_slow", "directional", -1, "solo", "level", "pace_mid", tuple(TRAIT_TERMS["pace"])),
    Hyp("H7c-fast", "main", "pace_fast", "directional", -1, "solo", "level", "pace_mid", tuple(TRAIT_TERMS["pace"])),
]
TITLE_ONLY_REPORTED = ("H5a", "H7a", "H7b", "H7c-slow", "H7c-fast")  # reported title-only stratum (R-title: H3, H5b)
PASSING_DIRECTIONAL = ("Confirmed and replicated", "Confirmed", "Confirmed, not replicated")


# ---------------------------------------------------------------- input


class InputError(RuntimeError):
    """An input file is missing, has a wrong version, or breaks a locked rule."""


def parse_num(v: Any) -> float:
    if v is None:
        return float("nan")
    return float(v)  # bigint and numeric arrive as JSON strings


def parse_ts(v: Any) -> float:
    if v is None:
        return float("nan")
    return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise F.DataFileError(f"{path}: {e}") from e


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except OSError as e:
        raise F.DataFileError(f"{path}: {e}") from e
    return h.hexdigest()


def ts_constants() -> dict:
    """The locked constants of the TypeScript files and the exclusion IDs (guards.ts exclusionIds checks the
    manifest hashes and counts)."""
    script = (
        "const c=await import('./cohorts.ts');const r=await import('./readings.ts');const g=await import('./guards.ts');"
        "const s=await g.exclusionIds();process.stdout.write(JSON.stringify({coverage_min:c.COVERAGE_MIN,"
        "expansion:c.EXPANSION_CONFIG,views_pass:r.VIEWS_PASS,b_pull:r.B_PULL,group:r.VIEWS_PASS_GROUP,"
        "exclusion:[...s]}))"
    )
    r = subprocess.run(["bun", "-e", script], cwd=CODE_DIR, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        raise InputError(f"bun constants failed: {r.stderr}")
    try:
        return json.loads(r.stdout)
    except ValueError as e:
        raise InputError(f"bun constants: {e}") from e


def check_code_versions() -> None:
    bad = {k: v for k, v in CODE_VERSIONS.items() if v[0] != v[1]}
    if bad:
        raise InputError(f"code versions differ from the preregistration: {bad}")


def check_feature_meta(name: str) -> dict:
    meta = F.read_meta(F.data_path(f"features_{name}.jsonl"))
    want = ACCEPT_FEATURES[name]
    if (meta.get("runner_version"), meta.get("feature_version")) != want:
        raise InputError(f"features_{name}: version {meta.get('runner_version')}/{meta.get('feature_version')}")
    if meta.get("cohort_meta", {}).get("cohort_version") not in ACCEPT_COHORT:
        raise InputError(f"features_{name}: cohort version")
    if meta.get("slices_meta", {}).get("extract_version") not in ACCEPT_SLICES:
        raise InputError(f"features_{name}: slice version")
    return meta


def check_embed_meta(name: str, feature_meta: dict) -> dict:
    meta = F.read_meta(F.data_path(f"embed_{name}.jsonl"))
    if (meta.get("runner_version"), meta.get("embed_version")) != ACCEPT_EMBED:
        raise InputError(f"embed_{name}: version")
    if meta.get("features_meta") != feature_meta.get("file_sha256"):
        raise InputError(f"embed_{name}: made from a different feature file")
    return meta


def check_vectors_meta(feature_meta: dict) -> None:
    meta = F.read_meta(F.data_path("title_vectors_A.npy"))
    if (meta.get("runner_version"), meta.get("embed_version")) != ACCEPT_EMBED:
        raise InputError("title_vectors_A.npy: version")
    if meta.get("features_meta") != feature_meta.get("file_sha256"):
        raise InputError("title_vectors_A.npy: made from a different feature file")


def check_readings_meta(name: str) -> dict:
    meta = F.read_meta(F.data_path(f"readings_{name}.jsonl"))
    if meta.get("readings_version") not in ACCEPT_READINGS:
        raise InputError(f"readings_{name}: version {meta.get('readings_version')}")
    return meta


def check_gates() -> tuple[dict, dict]:
    g1b = read_json(F.data_path("gate_1b.json"))
    g1c = read_json(F.data_path("gate_1c.json"))
    for g, step in ((g1b, "1b"), (g1c, "1c")):
        if g.get("gate_version") not in ACCEPT_GATES or g.get("step") != step or g.get("complete") is not True:
            raise InputError(f"gate_{step}.json is not a complete gs-2 result")
    return g1b, g1c


def readings_by_id(rows) -> dict[str, dict]:
    return {str(r["video_id"]): r for r in rows}


# ---------------------------------------------------------------- cohort data

BOOL_FIELDS = ("paid_label", "date_approx", "holdout", "greeting", "earned_proof", "org_voice", "plural_we_rate",
               "you_your", "meta_opener", "concrete_number", "has_punctuation")
NUM_FIELDS = ("duration_seconds", "you_rate", "title_overlap_15s", "words_15s", "title_word_count", "title_anchor",
              "title_parrot")
STR_FIELDS = ("video_id", "channel_id", "speech_start", "pace", "stratum", "stratum_title_only", "format_version")


class Data:
    """One cohort: a column array per field, one row per feature row."""

    def __init__(self, name: str, rows, cos: dict[str, float]) -> None:
        self.name = name
        cols: dict[str, list] = defaultdict(list)
        for r in rows:
            for k in BOOL_FIELDS:
                cols[k].append(1.0 if r.get(k) else 0.0)
            for k in NUM_FIELDS:
                v = r.get(k)
                cols[k].append(float("nan") if v is None else float(v))
            for k in STR_FIELDS:
                v = r.get(k)
                cols[k].append("" if v is None else str(v))
            cols["pub"].append(parse_ts(r["published_at"]))
            cols["created"].append(parse_ts(r.get("video_created_at")))
        self.c: dict[str, np.ndarray] = {}
        for k, v in cols.items():
            self.c[k] = np.array(v) if k in STR_FIELDS else np.asarray(v, dtype=np.float64)
        self.n = len(self.c["video_id"])
        self.c["ch"] = self.c["channel_id"]
        self.c["cos"] = np.array([cos.get(v, float("nan")) for v in self.c["video_id"]], dtype=np.float64)
        ss = self.c["speech_start"]
        pace = self.c["pace"]
        for lvl in ("on_time", "late_3_5", "late_5", "unmeasured"):
            self.c[f"ss_{lvl}"] = (ss == lvl).astype(np.float64)
        self.c["ss_late_3"] = ((ss == "late_3_5") | (ss == "late_5")).astype(np.float64)
        for lvl in ("mid", "slow", "fast", "unmeasured"):
            self.c[f"pace_{lvl}"] = (pace == lvl).astype(np.float64)
        self.c["multi_live"] = (self.c["stratum"] == "multi_live").astype(np.float64)
        self.c["solo"] = self.c["stratum"] == "solo"
        self.c["title_solo"] = self.c["stratum_title_only"] == "solo"
        self.c["classified"] = self.c["format_version"] != ""
        self.c["ln_duration"] = np.log(self.c["duration_seconds"])
        self.c["ln_words_15s"] = np.log1p(self.c["words_15s"])
        pub_i = self.c["pub"].astype("int64")
        self.c["month"] = M.utc_month(pub_i)
        self.c["day"] = M.utc_day(pub_i)
        self.c["trend"] = M.trend_days(self.c["pub"])
        self.c["date_week"] = M.date_approx_week(self.c["created"] - self.c["pub"])
        self.c["holdout_b"] = self.c["holdout"] > 0
        self.c["paid"] = self.c["paid_label"] > 0

    def __getitem__(self, k: str) -> np.ndarray:
        return self.c[k]

    def __setitem__(self, k: str, v: np.ndarray) -> None:
        self.c[k] = v

    def ids(self) -> set[str]:
        return set(self.c["video_id"].tolist())


def load_data(name: str, rows=None, cos_rows=None) -> Data:
    rows = rows if rows is not None else F.read_jsonl(F.data_path(f"features_{name}.jsonl"))
    cos_rows = cos_rows if cos_rows is not None else F.read_jsonl(F.data_path(f"embed_{name}.jsonl"))
    cos = {str(r["video_id"]): parse_num(r.get("cos_title_h15")) for r in cos_rows}
    return Data(name, rows, cos)


def attach_views(D: Data, views: dict[str, dict]) -> None:
    lv, at, subs = [], [], []
    for v in D["video_id"]:
        r = views.get(v)
        lv.append(parse_num(r.get("latest_views")) if r else float("nan"))
        at.append(parse_ts(r.get("latest_views_at")) if r else float("nan"))
        subs.append(parse_num(r.get("total_subscribers")) if r else float("nan"))
    D["views"] = np.asarray(lv)
    D["views_at"] = np.asarray(at)
    D["subs"] = np.asarray(subs)
    y = np.full(D.n, np.nan)
    ok = np.isfinite(D["views"])
    y[ok] = [O.ln1p_views(x) for x in D["views"][ok]]
    D["y"] = y
    age_ok = np.isfinite(D["views_at"]) & (D["views_at"] > D["pub"])
    age = np.where(age_ok, (D["views_at"] - D["pub"]) / 86_400.0, np.nan)
    D["ln_age"] = np.log(age)


def eligibility(D: Data, pass_s: float, floor: bool) -> list[dict]:
    """The sample rules of cohorts A, A2, and A_long. Sets base (paid dropped), base_paid (R-paid), and the counts."""
    funnel = [{"cohort": D.name, "step": "feature rows", "rows": D.n}]
    keep = np.ones(D.n, dtype=bool)

    def step(label: str, rule: np.ndarray) -> None:
        nonlocal keep
        funnel.append({"cohort": D.name, "step": label, "dropped": int(np.sum(keep & ~rule))})
        keep = keep & rule

    paid = D["paid"]
    step("NULL latest_views or no reading row", np.isfinite(D["views"]))
    step("NULL latest_views_at, or latest_views_at at or before published_at", np.isfinite(D["ln_age"]))
    D["age_at_pass"] = (pass_s - D["pub"]) / 86_400.0
    step(f"under MIN_AGE_DAYS ({O.MIN_AGE_DAYS}) at the pass start", D["age_at_pass"] >= O.MIN_AGE_DAYS)
    if floor:
        step(f"under A2_VIEW_FLOOR ({O.A2_VIEW_FLOOR})", D["views"] >= O.A2_VIEW_FLOOR)
    D["base_paid"] = keep.copy()
    funnel.append({"cohort": D.name, "step": "paid label (kept only in R-paid)", "dropped": int(np.sum(keep & paid))})
    D["base"] = keep & ~paid
    b = D["base"]
    funnel.append({"cohort": D.name, "step": "eligible", "rows": int(b.sum()),
                   "holdout": int(np.sum(b & D["holdout_b"])), "non_holdout": int(np.sum(b & ~D["holdout_b"])),
                   "solo": int(np.sum(b & D["solo"])), "multi_live": int(np.sum(b & ~D["solo"])),
                   "channels": int(np.unique(D["ch"][b]).size)})
    return funnel


def apply_scale(D: Data, scale: dict) -> None:
    """Standardize you_rate and cos_title_h15 with the cohort A values (M.standardize on the joined array)."""
    for raw, z in (("you_rate", "you_rate_z"), ("cos", "cos_z")):
        a, ref = scale[raw]
        x = np.concatenate([a, D[raw]])
        m = np.concatenate([ref, np.zeros(D.n, dtype=bool)])
        D[z] = M.standardize(x, m)[a.size:]


# ---------------------------------------------------------------- fits


@dataclass
class FitOut:
    key: str
    fit: M.Fit
    idx: np.ndarray
    names: list[str]
    X: np.ndarray
    y: np.ndarray
    fes: list[np.ndarray]
    cluster: np.ndarray
    trend: tuple[np.ndarray, np.ndarray] | None
    dropped: list[str]
    untestable: list[str]


class Ctx:
    def __init__(self, vif_drops: list[str]) -> None:
        self.vif_drops = list(vif_drops)
        self.month = M.MONTH_TERM not in vif_drops
        self.drop_controls = set(vif_drops) - {M.MONTH_TERM, M.SPLINE_TERM}
        self.cache: dict[str, FitOut | None] = {}
        self.log: list[dict] = []
        self.pcs: list[str] = []


def strat(D: Data, s: str) -> np.ndarray:
    if s == "pooled":
        return np.ones(D.n, dtype=bool)
    if s == "solo":
        return D["solo"]
    if s == "multi_live":
        return ~D["solo"]
    if s == "title_solo":
        return D["title_solo"]
    raise ValueError(s)


def design(ctx: Ctx, D: Data, idx: np.ndarray, traits: list[str], extra: list[str], spline: bool, vif: bool,
           pcs: bool, inter: str | None, ns_col: str | None) -> tuple[np.ndarray, list[str], set[str]]:
    """Columns in the frozen order: trait columns, the controls of the formula, the age spline, the H1/H2 extra
    control, the R-topic components. inter adds trait x multi_live after the traits; ns_col replaces that scalar
    trait with ns_basis(x, df = 3) (the curve check)."""
    cols: list[np.ndarray] = []
    names: list[str] = []
    tset: set[str] = set()
    for t in traits:
        if t == ns_col:
            B = M.ns_basis(D[t][idx], PREREG["curve_ns_df"])
            for j in range(B.shape[1]):
                cols.append(B[:, j])
                names.append(f"{t}_ns{j + 1}")
                tset.add(names[-1])
            continue
        cols.append(D[t][idx])
        names.append(t)
        tset.add(t)
    if inter:
        cols.append(D[inter][idx] * D["multi_live"][idx])
        names.append(f"{inter}:multi_live")
        tset.add(names[-1])
    drop = ctx.drop_controls if vif else set()
    for c in CONTROLS:
        if c not in drop:
            cols.append(D[c][idx])
            names.append(c)
    if spline:
        S = M.ns_basis(D["ln_age"][idx])
        for j in range(S.shape[1]):
            cols.append(S[:, j])
            names.append(f"age_ns{j + 1}")
    for c in extra:
        if c not in drop:
            cols.append(D[c][idx])
            names.append(c)
    if pcs:
        for c in ctx.pcs:
            cols.append(D[c][idx])
            names.append(c)
    return np.column_stack(cols).astype(np.float64), names, tset


def sample(ctx: Ctx, D: Data, mask: np.ndarray, model: str | tuple[list[str], list[str]], *, y: str = "y",
           spline: bool = True, min_videos: int = M.MIN_VIDEOS_PER_CHANNEL, pcs: bool = False,
           inter: str | None = None) -> tuple[np.ndarray, np.ndarray]:
    """The estimation sample of one fit: the model's complete rows in mask, then prepare(). Returns (complete rows,
    sample indexes). Reads the outcome only for its presence."""
    traits, extra = MODELS[model] if isinstance(model, str) else model
    need = mask & np.isfinite(D[y])
    for c in list(traits) + CONTROLS + list(extra) + ([inter] if inter else []):
        need &= np.isfinite(D[c])
    if spline:
        need &= np.isfinite(D["ln_age"])
    if pcs:
        for c in ctx.pcs:
            need &= np.isfinite(D[c])
    return need, np.flatnonzero(M.prepare(D["ch"], need, min_videos))


def run(ctx: Ctx, D: Data, key: str, mask: np.ndarray, model: str | tuple[list[str], list[str]], *, y: str = "y",
        spline: bool = True, fe: str = "month", vif: bool = True, min_videos: int = M.MIN_VIDEOS_PER_CHANNEL,
        trend: bool = False, pcs: bool = False, inter: str | None = None, ns_col: str | None = None) -> FitOut | None:
    """One fit: the model's complete rows in mask, prepare(), the design, prune_design(), fit(). Cached by key."""
    full = f"{D.name}|{key}"
    if full in ctx.cache:
        return ctx.cache[full]
    traits, extra = MODELS[model] if isinstance(model, str) else model
    need, idx = sample(ctx, D, mask, model, y=y, spline=spline, min_videos=min_videos, pcs=pcs, inter=inter)
    entry = {"cohort": D.name, "fit": key, "complete_rows": int(need.sum()), "n": int(idx.size), "channels": 0,
             "dropped_controls": [], "untestable": [], "status": "no rows"}
    out = None
    g = int(np.unique(D["ch"][idx]).size) if idx.size else 0
    entry["channels"] = g
    if g >= 2:
        X, names, tset = design(ctx, D, idx, list(traits), list(extra), spline, vif, pcs, inter, ns_col)
        cl = D["ch"][idx]
        fes = [cl]
        if fe == "month" and ctx.month:
            fes.append(D["month"][idx])
        elif fe == "day":
            fes.append(D["day"][idx])
        tr = (cl, D["trend"][idx]) if trend else None
        Xp, names_p, dropped, untestable = M.prune_design(X, names, fes, tset, tr)
        entry.update(dropped_controls=dropped, untestable=untestable)
        if Xp.shape[1] and idx.size > Xp.shape[1]:
            yv = D[y][idx]
            f = M.fit(yv, Xp, names_p, cl, fes, tr)
            out = FitOut(full, f, idx, names_p, Xp, yv, fes, cl, tr, dropped, untestable)
            entry["status"] = "fitted"
        else:
            entry["status"] = "no columns"
    ctx.log.append(entry)
    ctx.cache[full] = out
    return out


def info_count(D: Data, idx: np.ndarray, col: str, level: str, ref: str) -> int:
    cl = D["ch"][idx]
    if level == "scalar":
        return M.informative_channels_scalar(cl, D[col][idx])
    if level == "binary":
        return M.informative_channels(cl, D[col][idx] == 1)
    return M.informative_channels(cl, D[col][idx] == 1, D[ref][idx] == 1)


def info_share(D: Data, idx: np.ndarray, col: str, level: str, ref: str) -> float:
    """Share of the sample's videos on informative channels (reported next to each test)."""
    cl = D["ch"][idx]
    x = D[col][idx]
    if level == "scalar":
        lo: dict = {}
        hi: dict = {}
        for c, v in zip(cl, x):
            if np.isfinite(v):
                lo[c] = min(lo.get(c, v), v)
                hi[c] = max(hi.get(c, v), v)
        chans = {c for c in lo if hi[c] > lo[c]}
    else:
        a = x == 1
        b = (x == 0) if level == "binary" else (D[ref][idx] == 1)
        chans = set(np.unique(cl[a]).tolist()) & set(np.unique(cl[b]).tolist())
    return float(np.mean(np.isin(cl, np.array(sorted(chans), dtype=cl.dtype)))) if idx.size else float("nan")


NAN2 = (float("nan"), float("nan"))


def estimate(fo: FitOut | None, D: Data, col: str, level: str, ref: str = "", inter: bool = False) -> dict:
    """The estimate of one column. testable: the column survived the rank rule and the informative-channel count is
    at least MIN_INFORMATIVE_CHANNELS (interaction_informative for a trait x multi_live column)."""
    e = {"testable": False, "reason": "", "beta": float("nan"), "se": float("nan"), "p": float("nan"),
         "tost_p": float("nan"), "ci95": NAN2, "ci90": NAN2, "informative": 0, "n": 0, "g": 0,
         "mde": float("nan"), "fit": fo.key if fo else None}
    if fo is None:
        e["reason"] = "no rows"
        return e
    e.update(n=fo.fit.n, g=fo.fit.g)
    name = f"{col}:multi_live" if inter else col
    if inter:
        cl = D["ch"][fo.idx]
        mlv = D["multi_live"][fo.idx] > 0
        if level == "scalar":
            # interaction_informative takes the string 'scalar' as ref for a scalar trait (its docstring)
            e["informative"] = M.interaction_informative(cl, D[col][fo.idx], mlv, cast(Any, "scalar"))
        else:
            r = None if level == "binary" else (D[ref][fo.idx] == 1)
            e["informative"] = M.interaction_informative(cl, D[col][fo.idx] == 1, mlv, r)
    else:
        e["informative"] = info_count(D, fo.idx, col, level, ref)
    if name not in fo.names:
        e["reason"] = "removed by the rank rule"
        return e
    i = fo.names.index(name)
    beta, se = float(fo.fit.beta[i]), float(fo.fit.se[i])
    e.update(beta=beta, se=se, p=float(fo.fit.p[i]), ci95=fo.fit.ci(name, 0.95), ci90=fo.fit.ci(name, 0.90),
             tost_p=M.tost_p(beta, se, fo.fit.g - 1), mde=M.mde_pct(se))
    if e["informative"] < M.MIN_INFORMATIVE_CHANNELS:
        e["reason"] = f"{e['informative']} informative channels"
        return e
    e["testable"] = True
    return e


def check_result(h: Hyp, head: dict, est: dict) -> str:
    if not est["testable"]:
        return "not_testable"
    if h.kind == "directional":
        return V.directional_check(est["beta"], h.sign, head["ci95"], est["ci95"])
    return V.equivalence_check(est["beta"], est["ci90"], est["ci95"])


def pct_row(e: dict) -> dict:
    """Report fields of an estimate: percent and CI in percent."""
    return {"beta": e["beta"], "pct": V.pct(e["beta"]) if np.isfinite(e["beta"]) else float("nan"),
            "ci95_pct": [V.pct(x) if np.isfinite(x) else float("nan") for x in e["ci95"]],
            "ci90_pct": [V.pct(x) if np.isfinite(x) else float("nan") for x in e["ci90"]],
            "p": e["p"], "tost_p": e["tost_p"], "se": e["se"], "mde_pct": e["mde"], "informative": e["informative"],
            "n": e["n"], "channels": e["g"], "testable": e["testable"], "reason": e["reason"]}


def in_channels(D: Data, chans: set) -> np.ndarray:
    return np.fromiter((c in chans for c in D["ch"].tolist()), dtype=bool, count=D.n)


def classified_share(D: Data, idx: np.ndarray) -> float:
    """Share of the channels of a sample whose format label has a classifier version (format_version not NULL)."""
    if not idx.size:
        return float("nan")
    per = dict(zip(D["ch"][idx].tolist(), D["classified"][idx].tolist()))
    return float(np.mean(list(per.values())))


# ---------------------------------------------------------------- step 2


def vif_rule(ctx: Ctx, A: Data) -> tuple[list[str], list[dict]]:
    """The step 2 VIF rule on the pooled main model of the non-holdout 80%: GVIF^(1/(2 df)) per term after channel
    demeaning, vif_next_drop until None. Returns the dropped terms and the values of each round."""
    traits = MAIN_TRAITS
    mask = A["base"] & ~A["holdout_b"]
    need = mask & np.isfinite(A["y"]) & np.isfinite(A["ln_age"])
    for c in traits + CONTROLS:
        need &= np.isfinite(A[c])
    idx = np.flatnonzero(M.prepare(A["ch"], need))
    cl = A["ch"][idx]
    months = A["month"][idx]
    month_levels = sorted(set(months.tolist()))[1:]
    drops: list[str] = []
    rounds: list[dict] = []
    while True:
        cols: list[np.ndarray] = []
        names: list[str] = []
        term_of: dict[str, str] = {}
        for term, tcols in TRAIT_TERMS.items():
            for t in tcols:
                cols.append(A[t][idx])
                names.append(t)
                term_of[t] = term
        for c in CONTROLS:
            if c not in drops:
                cols.append(A[c][idx])
                names.append(c)
                term_of[c] = c
        if M.MONTH_TERM not in drops:
            for mlev in month_levels:
                cols.append((months == mlev).astype(np.float64))
                names.append(f"month_{mlev}")
                term_of[names[-1]] = M.MONTH_TERM
        S = M.ns_basis(A["ln_age"][idx])
        for j in range(S.shape[1]):
            cols.append(S[:, j])
            names.append(f"age_ns{j + 1}")
            term_of[names[-1]] = M.SPLINE_TERM
        X = np.column_stack(cols)
        tset = {t for ts in TRAIT_TERMS.values() for t in ts}
        Xp, kept, dropped, untestable = M.prune_design(X, names, [cl], tset)
        terms: dict[str, list[int]] = defaultdict(list)
        for i, nm in enumerate(kept):
            terms[term_of[nm]].append(i)
        values = M.gvif(Xp, dict(terms), [cl])
        nxt = M.vif_next_drop(values, set(TRAIT_TERMS))
        rounds.append({"values": values, "rank_rule_removed": dropped + untestable, "drop": nxt, "n": int(idx.size)})
        if nxt is None:
            return drops, rounds
        drops.append(nxt)


def fit_key(h_model: str, stratum: str, sample: str) -> str:
    return f"{h_model}|{stratum}|{sample}"


def standardization(A: Data) -> tuple[dict, dict]:
    """The scaling rows: non-holdout cohort A, pooled, the main-model estimation sample (paid excluded, after
    prepare). Returns the scale inputs for apply_scale and the pooled and within-channel SD of each scalar."""
    need = A["base"] & ~A["holdout_b"] & np.isfinite(A["y"]) & np.isfinite(A["ln_age"])
    ref = M.prepare(A["ch"], need)
    scale = {"you_rate": (A["you_rate"].copy(), ref), "cos": (A["cos"].copy(), ref)}
    sds = {}
    for raw, z in (("you_rate", "you_rate_z"), ("cos", "cos_z")):
        ok = ref & np.isfinite(A[raw])
        x = A[raw][ok]
        zx = M.standardize(A[raw], ref)[ok]
        within = M.absorb(zx, [A["ch"][ok]])[:, 0]
        sds[z] = {"mean": float(np.mean(x)), "pooled_sd": float(np.std(x, ddof=1)),
                  "within_sd_raw": float(np.std(within, ddof=1) * np.std(x, ddof=1)),
                  "within_sd_z": float(np.std(within, ddof=1)), "rows": int(ok.sum())}
    return scale, sds


def step2(ctx: Ctx, A: Data, A2: Data, vif_rounds: list[dict]) -> dict:
    """Step 2 output. No trait coefficient, standard error, or p-value. It fits no holdout model: the holdout and
    A2 row counts come from sample() (the complete rows and prepare(), no fit)."""
    out: dict = {"vif_drops": ctx.vif_drops, "vif_rounds": vif_rounds, "models": [], "within_share": {}}
    nh = A["base"] & ~A["holdout_b"]
    ho = A["base"] & A["holdout_b"]
    a2h = A2["base"] & A2["holdout_b"]
    seen = set()
    for h in HYPS:
        k = (h.model, h.stratum)
        fo = run(ctx, A, fit_key(h.model, h.stratum, "80"), nh & strat(A, h.stratum), h.model)
        _, hidx = sample(ctx, A, ho & strat(A, h.stratum), h.model)
        _, a2idx = sample(ctx, A2, a2h & strat(A2, h.stratum), h.model)
        row = {"hypothesis": h.id, "model": h.model, "stratum": h.stratum,
               "n_80": fo.fit.n if fo else 0, "channels_80": fo.fit.g if fo else 0,
               "removed_80": (fo.dropped + fo.untestable) if fo else [],
               "trait_not_testable_80": h.col in (fo.untestable if fo else []),
               "n_holdout": int(hidx.size), "channels_holdout": int(np.unique(A["ch"][hidx]).size),
               "n_a2_holdout": int(a2idx.size),
               "resid_sd_80": fo.fit.resid_sd if fo else float("nan")}
        if fo and h.level != "scalar":
            rate = float(np.mean(A[h.col][fo.idx]))
            row["rate_80"] = rate
            row["planning_mde_pct"] = (M.mde_planning_pct(fo.fit.resid_sd, row["n_holdout"], rate)
                                       if 0 < rate < 1 and row["n_holdout"] else float("nan"))
        out["models"].append(row)
        if k not in seen and fo is not None:
            seen.add(k)
            for c in MODELS[h.model][0]:
                out["within_share"][f"{h.model}:{h.stratum}:{c}"] = M.within_share(A[c][fo.idx], fo.cluster)
    out["fits"] = list(ctx.log)
    return out


# ---------------------------------------------------------------- report pieces


def r_three(ctx: Ctx, h: Hyp, fo: FitOut | None, head: dict, cache: dict) -> tuple[str, list[dict]]:
    if fo is None or not head["testable"] or h.col not in fo.names:
        return "not_testable", []
    j = fo.names.index(h.col)
    if fo.key not in cache:
        cache[fo.key] = M.fit(M.winsorize(fo.y), fo.X, fo.names, fo.cluster, fo.fes)
    w = cache[fo.key]
    hb, hlo, hhi = M.huber_ci(fo.y, fo.X, fo.fes, fo.cluster, j, 0.95)
    rows = [{"estimator": "OLS", "beta": head["beta"], "ci95": head["ci95"], "ci90": head["ci90"]},
            {"estimator": "Huber", "beta": hb, "ci95": (hlo, hhi)},
            {"estimator": "winsorized", "beta": float(w.beta[j]), "ci95": w.ci(h.col, 0.95), "ci90": w.ci(h.col, 0.90)}]
    if h.kind == "directional":
        res = V.r_three_directional([(r["beta"], r["ci95"]) for r in rows], h.sign, head["ci95"])
    else:
        _, l90, u90 = M.huber_ci(fo.y, fo.X, fo.fes, fo.cluster, j, 0.90)
        rows[1]["ci90"] = (l90, u90)
        res = V.r_three_equivalence([(r["beta"], r["ci90"], r["ci95"]) for r in rows])
    return res, rows


def fit_pcs(ctx: Ctx, A: Data) -> dict:
    """R-topic: PCA of the title vectors on the non-holdout pooled main-model estimation sample; scores for the
    holdout rows (the R-topic fits are holdout fits)."""
    ids_rows = list(F.read_jsonl(F.data_path("title_vectors_A.ids.jsonl")))
    pos = {str(r["video_id"]): i for i, r in enumerate(ids_rows)}
    try:
        tv = np.load(F.data_path("title_vectors_A.npy"), mmap_mode="r")
    except (OSError, ValueError) as e:
        raise F.DataFileError(f"title_vectors_A.npy: {e}") from e
    if tv.shape[0] != len(ids_rows):
        raise InputError("title_vectors_A.npy and its ID file differ in length")
    fo = run(ctx, A, fit_key("main", "pooled", "80"), A["base"] & ~A["holdout_b"], "main")
    if fo is None:
        raise InputError("R-topic: the pooled main model of the non-holdout 80% has no rows")
    train = sorted(pos[v] for v in A["video_id"][fo.idx])
    mu, comps = M.fit_pca(tv[train])
    hold = np.flatnonzero(A["base_paid"] & A["holdout_b"])
    rows = np.array([pos[v] for v in A["video_id"][hold]], dtype=np.int64)
    scores = M.apply_pca(np.asarray(tv[rows], dtype=np.float64), mu, comps)
    ctx.pcs = [f"pc{k + 1}" for k in range(comps.shape[0])]
    for k, name in enumerate(ctx.pcs):
        col = np.full(A.n, np.nan)
        col[hold] = scores[:, k]
        A[name] = col
    return {"train_rows": len(train), "components": int(comps.shape[0]),
            "holdout_rows_no_vector": int(np.sum(~np.all(np.isfinite(scores), axis=1)))}


def rel_d7_column(A: Data, d7: dict[str, dict], baseline_rows) -> dict:
    by_ch: dict[str, list[dict]] = defaultdict(list)
    for r in baseline_rows:
        by_ch[str(r["channel_id"])].append({"video_id": str(r["video_id"]), "published_at": parse_ts(r["published_at"]),
                                            "latest_views": parse_num(r["latest_views"]),
                                            "latest_views_at": parse_ts(r["latest_views_at"])})
    rel = np.full(A.n, np.nan)
    age_h = O.D7_SNAPSHOT_DAYS * O.DAY_HOURS
    have = 0
    for i in np.flatnonzero(A["base_paid"]):
        r = d7.get(A["video_id"][i])
        if r is None or r.get("d7_views") is None:
            continue
        have += 1
        vp = O.baseline_vpds(A["video_id"][i], A["pub"][i], by_ch.get(A["ch"][i], []))
        rel[i] = O.rel_d7(parse_num(r["d7_views"]), age_h, vp)
    A["rel_d7"] = rel
    return {"d7_reading": have, "rel_d7": int(np.isfinite(rel).sum())}


def curves(ctx: Ctx, D: Data, h: Hyp, fo: FitOut | None) -> list[dict]:
    if fo is None or h.col not in fo.names:
        return [{"hypothesis": h.id, "status": "not testable"}]
    j = fo.names.index(h.col)
    other = [i for i in range(len(fo.names)) if i != j]
    yt = M.absorb(fo.y, fo.fes)[:, 0]
    Xo = M.absorb(fo.X[:, other], fo.fes)
    r = yt - Xo @ np.linalg.lstsq(Xo, yt, rcond=None)[0]
    x = D[h.col][fo.idx]
    cuts = np.quantile(x, np.linspace(0, 1, PREREG["curve_bins"] + 1))
    b = np.searchsorted(cuts[1:-1], x, side="right")
    rows = []
    for k in range(PREREG["curve_bins"]):
        m = b == k
        if m.any():
            rows.append({"hypothesis": h.id, "bin": k + 1, "n": int(m.sum()), "x_lo": float(x[m].min()),
                         "x_hi": float(x[m].max()), "mean_resid": float(r[m].mean())})
    ns = run(ctx, D, fit_key(h.model, h.stratum, "holdout-ns"), np.isin(np.arange(D.n), fo.idx), h.model, ns_col=h.col)
    extra = [n for n in (ns.names if ns else []) if n.startswith(f"{h.col}_ns") and n != f"{h.col}_ns1"]
    p = ns.fit.wald_p(extra) if ns and extra else float("nan")
    rows.append({"hypothesis": h.id, "bin": "nonlinearity", "wald_p": p, "extra_columns": extra})
    return rows


def h8(ctx: Ctx, A: Data) -> list[dict]:
    traits = MODELS["h8"][0]
    f80 = run(ctx, A, fit_key("h8", "pooled", "80"), A["base"] & ~A["holdout_b"], "h8")
    fh = run(ctx, A, fit_key("h8", "pooled", "holdout"), A["base"] & A["holdout_b"], "h8")
    if fh is None or f80 is None:
        return [{"metric": "h8", "status": "no rows"}]
    ti = [i for i, n in enumerate(fh.names) if n in traits]
    ci = [i for i, n in enumerate(fh.names) if n not in traits]
    Xt, Xc = fh.X[:, ti], fh.X[:, ci]
    w = M.within_r2(fh.y, Xt, Xc, fh.fes)
    yt = M.absorb(fh.y, fh.fes)[:, 0]
    C = M.absorb(Xc, fh.fes)
    resid = yt - C @ np.linalg.lstsq(C, yt, rcond=None)[0]
    b80 = dict(zip(f80.fit.names, f80.fit.beta.tolist()))
    score = np.zeros(fh.idx.size)
    used = []
    for i in ti:
        nm = fh.names[i]
        if nm in b80:
            score += fh.X[:, i] * b80[nm]
            used.append(nm)
    return [{"metric": "within_r2", "value": w, "n": fh.fit.n, "channels": fh.fit.g},
            {"metric": "pairwise_accuracy_joint", "value": M.pairwise_accuracy(resid, score, fh.cluster),
             "score_columns": used},
            {"metric": "pairwise_accuracy_cos_title_h15", "value": M.pairwise_accuracy(resid, A["cos_z"][fh.idx], fh.cluster)}]


def reading_age(D: Data, pass_s: float, line: int) -> list[dict]:
    """Every row with a reading (before the age, floor, and paid drops), so A2 shows both sides of its floor."""
    b = np.isfinite(D["views"]) & np.isfinite(D["views_at"])
    lag = (pass_s - D["views_at"]) / 86_400.0
    rows = []
    for label, m in ((f"under {line} views", b & (D["views"] < line)), (f"{line} views or more", b & (D["views"] >= line))):
        x = lag[m]
        q = np.quantile(x, [0.1, 0.25, 0.5, 0.75, 0.9]).tolist() if x.size else []
        rows.append({"cohort": D.name, "group": label, "n": int(x.size), "days_before_pass_q10_q25_q50_q75_q90": q,
                     "share_read_in_last_days": float(np.mean(x <= PREREG["read_recent_days"])) if x.size else float("nan")})
    return rows


def cohort_c(C: Data, retention: dict[str, dict]) -> list[dict]:
    ret = np.array([parse_num(retention[v]["organic_retention_30s"]) if v in retention else np.nan
                    for v in C["video_id"]])
    ok = np.isfinite(ret) & ~C["paid"]
    rows = [{"trait": "all", "n": int(ok.sum()), "median": float(np.median(ret[ok])) if ok.any() else float("nan")}]
    for t in ("greeting", "earned_proof", "org_voice", "plural_we_rate", "you_your", "meta_opener", "concrete_number",
              "title_anchor", "title_parrot", "ss_late_3", "ss_late_5", "pace_slow", "pace_fast"):
        w = ok & (C[t] == 1)
        wo = ok & (C[t] == 0)
        rows.append({"trait": t, "n_with": int(w.sum()), "n_without": int(wo.sum()),
                     "median_with": float(np.median(ret[w])) if w.any() else float("nan"),
                     "median_without": float(np.median(ret[wo])) if wo.any() else float("nan")})
    return rows


def b_outcome(B: Data, readings: dict[str, dict], presence: dict[str, dict]) -> dict:
    """res_h2_d7 once, on every cohort B row with both readings (paid rows included), before any stratum or drop."""
    h2v, first, d7v, d7a = (np.full(B.n, np.nan) for _ in range(4))
    for i, v in enumerate(B["video_id"]):
        r = readings.get(v)
        if r:
            h2v[i], first[i] = parse_num(r.get("h2_views")), parse_num(r.get("first_age_h"))
            d7v[i], d7a[i] = parse_num(r.get("d7_views")), parse_num(r.get("d7_age_h"))
    both = np.isfinite(h2v) & np.isfinite(first) & np.isfinite(d7v) & np.isfinite(d7a)
    res = np.full(B.n, np.nan)
    idx = np.flatnonzero(both)
    res[idx] = O.res_h2_d7(h2v[idx], first[idx], d7v[idx], d7a[idx], B["ch"][idx].tolist())
    B["y"] = res
    B["has_h2"] = np.array([bool(presence.get(v, {}).get("has_h2")) for v in B["video_id"]])
    return {"rows": B.n, "has_h2": int(B["has_h2"].sum()), "both_readings": int(both.sum()),
            "paid": int(B["paid"].sum())}


# ---------------------------------------------------------------- report


def report(ctx: Ctx, A: Data, A2: Data, AL: Data, C: Data, B: Data | None, inputs: dict) -> dict:
    T: dict[str, list[dict]] = {k: [] for k in ("funnel", "headline", "required_checks", "reported_checks", "format",
                                                "cohort_b", "a2_vs_a", "rel_d7", "h8", "gates", "curves", "cohort_c")}
    T["funnel"] += inputs["funnel"]
    T["funnel"].append({"step": "VIF rule drops (step 2)", "terms": ctx.vif_drops})
    ho = A["base"] & A["holdout_b"]
    nh = A["base"] & ~A["holdout_b"]
    heads: dict[str, dict] = {}
    head_fit: dict[str, FitOut | None] = {}
    for h in HYPS:
        fo = run(ctx, A, fit_key(h.model, h.stratum, "holdout"), ho & strat(A, h.stratum), h.model)
        head_fit[h.id] = fo
        heads[h.id] = estimate(fo, A, h.col, h.level, h.ref)

    # Headline BH family (testable tests only; H2b and H6 enter with the TOST p-value).
    fam = [h for h in HYPS if heads[h.id]["testable"]]
    qs = M.bh([heads[h.id]["tost_p"] if h.kind == "equivalence" else heads[h.id]["p"] for h in fam]) if fam else []
    for h, q in zip(fam, qs):
        heads[h.id]["q"] = q
    for h in HYPS:
        heads[h.id].setdefault("q", float("nan"))

    # Cohort B: smd_within on the locked rows, fits, replication family.
    bres: dict[str, dict] = {}
    if B is not None:
        T["cohort_b"].append({"hypothesis": "outcome", **inputs["b_counts"]})
        bmask = ~B["paid"]
        for h in HYPS:
            rows = bmask & strat(B, h.stratum)
            smd = M.smd_within(B[h.col][rows], B["has_h2"][rows], B["ch"][rows])
            fo = run(ctx, B, fit_key(h.model, h.stratum, "B"), rows, h.model, spline=False, fe="day", vif=False)
            fh = run(ctx, B, fit_key(h.model, h.stratum, "B-holdout"), rows & B["holdout_b"], h.model, spline=False,
                     fe="day", vif=False)
            e = estimate(fo, B, h.col, h.level, h.ref)
            bres[h.id] = {"est": e, "smd": smd, "risk": bool(abs(smd) > M.SMD_LIMIT),
                          "holdout": estimate(fh, B, h.col, h.level, h.ref)}
        famb = [h for h in HYPS if bres[h.id]["est"]["testable"]]
        qb = M.bh([bres[h.id]["est"]["tost_p" if h.kind == "equivalence" else "p"] for h in famb]) if famb else []
        for h, q in zip(famb, qb):
            bres[h.id]["q"] = q
        for h in HYPS:
            r = bres[h.id]
            r.setdefault("q", float("nan"))
            T["cohort_b"].append({"hypothesis": h.id, **pct_row(r["est"]), "q": r["q"], "smd_within": r["smd"],
                                  "selection_risk": r["risk"], "holdout_only": pct_row(r["holdout"])})

    # Required checks.
    huber_cache: dict = {}
    checks: dict[str, dict[str, str]] = {}
    for h in HYPS:
        head, fo = heads[h.id], head_fit[h.id]
        hm = ho & strat(A, h.stratum)
        res: dict[str, str] = {}
        variants: list[tuple[str, FitOut | None]] = []
        variants.append(("R-paid", run(ctx, A, fit_key(h.model, h.stratum, "R-paid"),
                                       A["base_paid"] & A["holdout_b"] & strat(A, h.stratum), h.model)))
        large = M.large_channels(fo.cluster, A["subs"][fo.idx]) if fo else set()
        variants.append(("R-large", run(ctx, A, fit_key(h.model, h.stratum, "R-large"), hm & in_channels(A, large),
                                        h.model)))
        variants.append(("R-floor", run(ctx, A, fit_key(h.model, h.stratum, "R-floor"),
                                        hm & (A["views"] >= O.A2_VIEW_FLOOR), h.model)))
        variants.append(("R-cover", run(ctx, A, fit_key(h.model, h.stratum, "R-cover"),
                                        hm & in_channels(A, inputs["covered"]), h.model)))
        variants.append(("R-trend", run(ctx, A, fit_key(h.model, h.stratum, "R-trend"), hm, h.model,
                                        min_videos=M.MIN_VIDEOS_TREND, trend=True)))
        top = M.top_channels(fo.cluster) if fo else set()
        variants.append(("R-top", run(ctx, A, fit_key(h.model, h.stratum, "R-top"), hm & ~in_channels(A, top),
                                      h.model)))
        variants.append(("R-topic", run(ctx, A, fit_key(h.model, h.stratum, "R-topic"), hm, h.model, pcs=True)))
        variants.append(("R-date", run(ctx, A, fit_key(h.model, h.stratum, "R-date"),
                                       hm & ~(A["date_approx"] > 0) & ~A["date_week"], h.model)))
        if h.id in V.TITLE_CHECK_IDS:
            variants.append(("R-title", run(ctx, A, fit_key(h.model, "title_solo", "holdout"),
                                            ho & strat(A, "title_solo"), h.model)))
        for name, f in variants:
            e = estimate(f, A, h.col, h.level, h.ref)
            res[name] = check_result(h, head, e)
            row = {"hypothesis": h.id, "check": name, "result": res[name], **pct_row(e)}
            if name == "R-large":
                row["large_channels"] = len(large)
                row["share_classified_channels"] = classified_share(A, f.idx) if f else float("nan")
            if name == "R-topic":
                row["holdout_rows_no_title_vector"] = inputs["pca"]["holdout_rows_no_vector"]
            T["required_checks"].append(row)
        r3, r3rows = r_three(ctx, h, fo, head, huber_cache)
        res["R-three"] = r3
        for r in r3rows:
            T["required_checks"].append({"hypothesis": h.id, "check": f"R-three {r['estimator']}", "beta": r["beta"],
                                         "pct": V.pct(r["beta"]), "ci95_pct": [V.pct(x) for x in r["ci95"]],
                                         "ci90_pct": [V.pct(x) for x in r.get("ci90", NAN2)]})
        T["required_checks"].append({"hypothesis": h.id, "check": "R-three", "result": r3})
        checks[h.id] = res

    # Verdicts.
    final: dict[str, V.Result] = {}
    verdicts: dict[str, str] = {}
    g1c_passed = bool(inputs["gate_1c"]["passed"])
    for h in HYPS:
        head = heads[h.id]
        inf = head["informative"] if head["testable"] else 0
        if B is not None:
            br = bres[h.id]
            e = br["est"]
            b = V.CohortB(testable=e["testable"], selection_risk=br["risk"], beta=e["beta"], ci95=e["ci95"], q=br["q"])
        else:
            b = V.CohortB(testable=False)
        if h.kind == "directional":
            vd = V.directional(inf, head["beta"], head["q"], h.sign, b)
        else:
            vd = V.equivalence(inf, head["beta"], head["ci95"], head["q"], b)
        verdicts[h.id] = vd
        final[h.id] = V.finalize(h.id, h.kind, vd, checks[h.id], head["mde"],
                                 g1c_passed if h.id in V.DOSE_GATE_IDS else None)
        # Interim report only (no cohort B file yet): a passing headline waits for cohort B. finalize ran on the
        # table verdict, so the check and power labels stay.
        if B is None and vd in ("Confirmed, not replicated", "Null confirmed, not replicated"):
            final[h.id].verdict = "pending cohort B"
            final[h.id].published = False

    # Format strata and interactions.
    inter: dict[str, dict] = {}
    for h in HYPS:
        fi = run(ctx, A, fit_key(h.model, "pooled", f"holdout-x-{h.col}"), ho, h.model, inter=h.col)
        inter[h.id] = estimate(fi, A, h.col, h.level, h.ref, inter=True)
    famf = [h for h in HYPS if h.stratum == "solo" and inter[h.id]["testable"]]
    qf = M.bh([inter[h.id]["p"] for h in famf]) if famf else []
    for h, q in zip(famf, qf):
        inter[h.id]["q"] = q
    for h in HYPS:
        ests = {}
        for s in ("pooled", "solo", "multi_live"):
            f = run(ctx, A, fit_key(h.model, s, "holdout"), ho & strat(A, s), h.model)
            ests[s] = estimate(f, A, h.col, h.level, h.ref)
        it = inter[h.id]
        q = it.get("q", float("nan"))
        labels = V.format_labels(q, verdicts[h.id], ests["pooled"]["beta"], ests["pooled"]["p"], h.sign,
                                 h.stratum == "solo")
        final[h.id].labels += labels
        T["format"].append({"hypothesis": h.id, "headline_stratum": h.stratum,
                            "pooled": pct_row(ests["pooled"]), "solo": pct_row(ests["solo"]),
                            "multi_live": pct_row(ests["multi_live"]), "interaction": pct_row(it),
                            "interaction_q": q, "in_format_family": h.stratum == "solo", "labels": labels})

    # Headline table.
    sds = inputs["sds"]
    for h in HYPS:
        head = heads[h.id]
        r = final[h.id]
        fo = head_fit[h.id]
        row = {"hypothesis": h.id, "kind": h.kind, "model": h.model, "stratum": h.stratum, **pct_row(head),
               "q": head["q"], "verdict": r.verdict, "labels": r.labels, "published": r.published,
               "failed_checks": r.failed_checks, "checks": checks[h.id],
               "share_on_informative": info_share(A, fo.idx, h.col, h.level, h.ref) if fo else float("nan")}
        if h.level == "scalar" and np.isfinite(head["beta"]):
            wz = sds[h.col]["within_sd_z"]
            row["pct_per_within_sd"] = V.pct(head["beta"] * wz)
        if h.id in ("H1", "H2a", "H2b"):
            rt = [x for x in T["required_checks"] if x["hypothesis"] == h.id and x["check"] == "R-topic"]
            row["r_topic_pct"] = rt[0]["pct"] if rt else float("nan")
        f80 = run(ctx, A, fit_key(h.model, h.stratum, "80"), nh & strat(A, h.stratum), h.model)
        e80 = estimate(f80, A, h.col, h.level, h.ref)
        row["non_holdout_80"] = pct_row(e80)
        if head["testable"] and e80["testable"]:
            opp = math.copysign(1, e80["beta"]) != math.copysign(1, head["beta"])
            no_overlap = e80["ci95"][1] < head["ci95"][0] or head["ci95"][1] < e80["ci95"][0]
            row["non_holdout_disagrees"] = bool(opp or no_overlap)
        T["headline"].append(row)
    slow, fast = final["H7c-slow"], final["H7c-fast"]
    sides = [s for s, r in (("slow", slow), ("fast", fast))
             if not (r.published and r.verdict in PASSING_DIRECTIONAL)]
    T["headline"].append({"hypothesis": "H7c inverted U", "shown": not sides, "sides_not_passed": sides})
    fo = head_fit["H4"]
    if fo:
        T["funnel"].append({"step": "headline pooled sample under 20 views", "share":
                            float(np.mean(A["views"][fo.idx] < PREREG["under_views"]))})

    # Reported checks.
    exp_ch = {c for c, g in inputs["gate_config"].items() if g == inputs["expansion"]}
    for h in HYPS:
        fo = head_fit[h.id]
        head = heads[h.id]
        hm = ho & strat(A, h.stratum)
        rep: list[tuple[str, FitOut | None, str]] = [
            ("R-expansion", run(ctx, A, fit_key(h.model, h.stratum, "R-expansion"), hm & ~in_channels(A, exp_ch),
                                h.model), h.col),
            (f"MIN_AGE_DAYS {O.MIN_AGE_DAYS_ALT}", run(ctx, A, fit_key(h.model, h.stratum, "age90"),
                                                       hm & (A["age_at_pass"] >= O.MIN_AGE_DAYS_ALT), h.model), h.col),
            ("trait alone", run(ctx, A, fit_key(f"alone-{h.id}", h.stratum, "holdout"), hm,
                                (list(h.alone), MODELS[h.model][1])), h.col),
            ("R-long", run(ctx, AL, fit_key(h.model, h.stratum, "R-long"),
                           AL["base"] & AL["holdout_b"] & strat(AL, h.stratum) & M.long_mask(AL["duration_seconds"]),
                           h.model), h.col),
        ]
        if h.id in TITLE_ONLY_REPORTED:
            rep.append(("title-only stratum", run(ctx, A, fit_key(h.model, "title_solo", "holdout"),
                                                  ho & strat(A, "title_solo"), h.model), h.col))
        if h.stratum == "solo":
            rep.append(("label classified", run(ctx, A, fit_key(h.model, h.stratum, "classified"),
                                                hm & A["classified"], h.model), h.col))
            rep.append(("label default", run(ctx, A, fit_key(h.model, h.stratum, "default"),
                                             hm & ~A["classified"], h.model), h.col))
        if h.id == "H6":
            rep.append(("H6 you_your flag", run(ctx, A, fit_key("h6flag", "pooled", "holdout"), hm, "h6flag"),
                        "you_your"))
        for name, f, col in rep:
            lvl = "binary" if col == "you_your" else h.level
            e = estimate(f, A, col, lvl, h.ref)
            T["reported_checks"].append({"hypothesis": h.id, "check": name, "result": check_result(h, head, e)
                                         if col == h.col else "", **pct_row(e)})
        for tier_name, value in (("channel tier", "rows"), ("audience size", "subs")):
            if fo is None:
                continue
            if value == "rows":
                ids, cnt = np.unique(fo.cluster, return_counts=True)
                per = dict(zip(ids.tolist(), cnt.tolist()))
                vals = np.array([per[c] for c in fo.cluster], dtype=np.float64)
            else:
                vals = A["subs"][fo.idx]
            tiers = M.quartile_tiers(fo.cluster, vals)
            holds = 0
            for t in (1, 2, 3, 4):
                chans = {c for c, k in tiers.items() if k == t}
                f = run(ctx, A, fit_key(h.model, h.stratum, f"{tier_name}-{t}"), hm & in_channels(A, chans), h.model)
                e = estimate(f, A, h.col, h.level, h.ref)
                holds += int(e["testable"] and V.sign_holds(e["beta"], h.sign))
                T["reported_checks"].append({"hypothesis": h.id, "check": f"{tier_name} {t}", **pct_row(e)})
            no_value = int(np.unique(fo.cluster).size - len(tiers))
            # An equivalence test has no predicted direction; its tier rows give the estimates only.
            directional_h = h.kind == "directional"
            T["reported_checks"].append({"hypothesis": h.id, "check": f"{tier_name} summary",
                                         "holds_in": holds if directional_h else None,
                                         "holds_in_3_of_4": holds >= PREREG["tier_hold_min"] if directional_h else None,
                                         "channels_no_value": no_value})
    fo = head_fit["H4"]
    if fo:
        gates = [inputs["gate_config"].get(c, "") for c in np.unique(fo.cluster).tolist()]
        for gname in sorted(set(gates)):
            T["reported_checks"].append({"check": "headline channels by gate config", "gate_config": gname,
                                         "share": gates.count(gname) / len(gates)})
        T["reported_checks"].append({"check": "headline channels by label version",
                                     "classified": classified_share(A, fo.idx)})
    T["reported_checks"] += reading_age(A, inputs["pass_s"], PREREG["read_age_lines"]["A"])
    T["reported_checks"] += reading_age(A2, inputs["pass_s"], PREREG["read_age_lines"]["A2"])

    # A2 against A (floor fork).
    a2m = A2["base"] & A2["holdout_b"]
    for h in HYPS:
        f = run(ctx, A2, fit_key(h.model, h.stratum, "holdout"), a2m & strat(A2, h.stratum), h.model)
        e = estimate(f, A2, h.col, h.level, h.ref)
        fl = estimate(ctx.cache.get(f"A|{fit_key(h.model, h.stratum, 'R-floor')}"), A, h.col, h.level, h.ref)
        cmp = V.a2_against_a(e["beta"], e["ci95"], fl["beta"], fl["ci95"]) if e["testable"] and fl["testable"] \
            else "not testable"
        T["a2_vs_a"].append({"hypothesis": h.id, "a2": pct_row(e), "a_floor": pct_row(fl), "result": cmp})

    # rel_d7 (secondary outcome): the same model without the age spline, holdout and all channels.
    T["rel_d7"].append({"hypothesis": "counts", **inputs["rel_counts"]})
    for h in HYPS:
        row: dict[str, Any] = {"hypothesis": h.id}
        for label, m in (("holdout", ho), ("all", A["base"])):
            f = run(ctx, A, fit_key(h.model, h.stratum, f"rel_d7-{label}"), m & strat(A, h.stratum), h.model,
                    y="rel_d7", spline=False)
            row[label] = pct_row(estimate(f, A, h.col, h.level, h.ref))
        T["rel_d7"].append(row)

    T["h8"] = h8(ctx, A)

    g1b, g1c = inputs["gate_1b"], inputs["gate_1c"]
    for det, d in g1b["detectors"].items():
        T["gates"].append({"step": "1b", "detector": det, "n": d["n"], "miss": d["miss"], "rate": d["rate"],
                           "wilson95": d["wilson95"], "unclear_asr": d.get("unclear_asr")})
    T["gates"].append({"step": "1c", "n": g1c["n"], "slope": g1c["slope"], "ci90": g1c["ci90"], "passed": g1c["passed"]})
    for hid, rel in PREREG["pooled_reliability"].items():
        h = next(x for x in HYPS if x.id == hid)
        f80 = run(ctx, A, fit_key(h.model, h.stratum, "80"), nh & strat(A, h.stratum), h.model)
        share = M.within_share(A[h.col][f80.idx], f80.cluster) if f80 else float("nan")
        wr = M.within_reliability(rel, share)
        T["gates"].append({"step": "attenuation", "hypothesis": hid, "pooled_reliability": rel, "within_share": share,
                           "within_reliability": wr,
                           "min_true_effect_pct": V.PRACTICAL_PCT / wr if wr > 0 else float("inf")})

    for h in HYPS:
        if h.id in ("H1", "H6"):
            T["curves"] += curves(ctx, A, h, head_fit[h.id])
    T["cohort_c"] = cohort_c(C, inputs["retention"])
    T["funnel"] += [{"step": "fit", **e} for e in ctx.log]
    T["funnel"].append({"step": "standardization", **{k: v for k, v in sds.items()}})
    T["funnel"].append({"step": "R-topic PCA", **inputs["pca"]})
    return T


# ---------------------------------------------------------------- synthetic inputs


def synth_views(D: Data, rng: np.random.Generator, pass_s: float) -> dict[str, dict]:
    n = D.n
    views = np.floor(rng.lognormal(5.5, 2.0, n))
    at = D["pub"] + rng.uniform(0.2, 1.0, n) * (pass_s - D["pub"])
    subs_ch = {c: (None if rng.random() < 0.01 else str(int(rng.lognormal(9, 2))))
               for c in np.unique(D["ch"]).tolist()}
    null_v = rng.random(n) < 0.005
    null_at = rng.random(n) < 0.002
    out = {}
    for i, v in enumerate(D["video_id"].tolist()):
        out[v] = {"video_id": v, "latest_views": None if null_v[i] else str(int(views[i])),
                  "latest_views_at": None if null_at[i] else iso(float(at[i])),
                  "total_subscribers": subs_ch[D["ch"][i]]}
    return out


def synth_rel(A: Data, views: dict[str, dict], rng: np.random.Generator) -> tuple[dict, list[dict]]:
    d7 = {}
    base = []
    for i, v in enumerate(A["video_id"].tolist()):
        r = views[v]
        if rng.random() < 0.6:
            d7[v] = {"video_id": v, "d7_views": str(int(rng.lognormal(4, 2)))}
        if r["latest_views"] is not None and r["latest_views_at"] is not None and int(r["latest_views"]) > 0:
            base.append({"video_id": v, "channel_id": A["ch"][i], "published_at": iso(float(A["pub"][i])),
                         "latest_views": r["latest_views"], "latest_views_at": r["latest_views_at"]})
    return d7, base


def synth_b(rng: np.random.Generator, n_rows: int = 20_000, n_channels: int = 4_000) -> tuple[list, list, dict, dict]:
    """Synthetic cohort B: a random sample of cohort A feature rows with random channel IDs, publish dates in 6-12
    December 2026, the holdout rule on the new channel IDs, and random Hour-2 and Day-7 readings."""
    total = F.read_meta(F.data_path("features_A.jsonl"))["rows"]
    pick = set(rng.choice(total, size=n_rows, replace=False).tolist())
    cos_a = {}
    rows = []
    for k, r in enumerate(F.read_jsonl(F.data_path("features_A.jsonl"))):
        if k in pick:
            rows.append(dict(r))
    for r in F.read_jsonl(F.data_path("embed_A.jsonl")):
        cos_a[str(r["video_id"])] = r.get("cos_title_h15")
    lo = datetime(2026, 12, 6, tzinfo=timezone.utc).timestamp()
    feats, cos_rows, readings, presence = [], [], {}, {}
    for k, r in enumerate(rows):
        vid = f"video_synthB{k:05d}"
        ch = f"channel_synthB{int(rng.integers(n_channels)):04d}"
        pub = lo + float(rng.uniform(0, 7 * 86_400))
        cos_rows.append({"video_id": vid, "cos_title_h15": cos_a.get(r["video_id"])})
        r.update(video_id=vid, channel_id=ch, published_at=iso(pub), video_created_at=iso(pub),
                 holdout=is_holdout_channel(ch))
        feats.append(r)
        has = bool(rng.random() < 0.85)
        presence[vid] = {"video_id": vid, "has_h2": has}
        first = float(rng.uniform(0.2, 6.0)) if has else None
        h2 = int(rng.lognormal(3, 1.5)) if has else None
        d7_ok = rng.random() < 0.95
        readings[vid] = {"video_id": vid, "h2_views": None if h2 is None else str(h2),
                         "h2_age_h": None if first is None else str(max(0.0, first - 0.3)),
                         "first_age_h": None if first is None else str(first),
                         "d7_views": str(int((h2 or 1) * rng.lognormal(1.5, 0.8))) if d7_ok else None,
                         "d7_age_h": str(float(rng.uniform(156, 204))) if d7_ok else None}
    return feats, cos_rows, readings, presence


# ---------------------------------------------------------------- main


def clean(o: Any) -> Any:
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return f if math.isfinite(f) else None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def write_plain(name: str, body: dict) -> None:
    path = F.data_path(name)
    try:
        with open(f"{path}.partial", "w", encoding="utf-8") as f:
            json.dump(body, f, indent=1)
            f.write("\n")
        os.replace(f"{path}.partial", path)
    except OSError as e:
        raise F.DataFileError(f"{name}: write failed: {e}") from e


def check_holdout(D: Data) -> None:
    """The holdout flag of every row equals the locked channel rule (is_holdout_channel)."""
    flag = dict(zip(D["ch"].tolist(), D["holdout_b"].tolist()))
    if len(set(zip(D["ch"].tolist(), D["holdout_b"].tolist()))) != len(flag):
        raise InputError(f"cohort {D.name}: one channel has rows on both sides of the holdout")
    bad = sum(1 for c, f in flag.items() if bool(f) != is_holdout_channel(c))
    if bad:
        raise InputError(f"cohort {D.name}: {bad} channels have a holdout flag that differs from the locked rule")


def load_all(synthetic: bool, need_b: bool) -> tuple[dict, Data, Data, Data, Data, Data | None, dict]:
    """Load and check every input. synthetic: random readings and a synthetic cohort B."""
    check_code_versions()
    consts = ts_constants()
    excl = set(consts["exclusion"])
    rng = np.random.default_rng(9)
    metas = {c: check_feature_meta(c) for c in ("A", "A2", "A_long", "C")}
    for c in ("A", "A2", "A_long", "C"):
        check_embed_meta(c, metas[c])
    g1b, g1c = check_gates()
    log = {"started": time.time()}
    A, A2, AL, C = (load_data(c) for c in ("A", "A2", "A_long", "C"))
    print(f"loaded features {time.time() - log['started']:.0f}s", flush=True)
    B = None
    b_in: tuple[dict, dict] | None = None
    if synthetic:
        pass_s = parse_ts(consts["views_pass"])
        va, va2, val = (synth_views(D, rng, pass_s) for D in (A, A2, AL))
        d7, base_rows = synth_rel(A, va, rng)
        retention = {v: {"video_id": v, "organic_retention_30s": str(float(rng.uniform(0.3, 0.9))),
                         "fetched_at": consts["views_pass"]} for v in C["video_id"].tolist()}
        bf, bc, br, bp = synth_b(rng)
        B = load_data("B", bf, bc)
        b_in = (br, bp)
    else:
        rmeta = {p: check_readings_meta(p) for p in consts["group"]}
        pass_s = min(parse_ts(m["pass_started_at"]) for m in rmeta.values())
        rd = {p: F.read_jsonl(F.data_path(f"readings_{p}.jsonl")) for p in consts["group"]}
        va, va2, val = (readings_by_id(rd[p]) for p in ("views_A", "views_A2", "views_A_long"))
        d7 = readings_by_id(rd["d7_A"])
        base_rows = list(rd["baseline_A"])
        retention = readings_by_id(rd["retention_C"])
        b_files = ["features_B.jsonl", "embed_B.jsonl", "readings_b_readings.jsonl", "readings_h2_presence_B.jsonl"]
        if all(os.path.exists(F.data_path(f)) for f in b_files):
            mb = check_feature_meta("B")
            check_embed_meta("B", mb)
            check_readings_meta("b_readings")
            check_readings_meta("h2_presence_B")
            B = load_data("B")
            b_in = (readings_by_id(F.read_jsonl(F.data_path("readings_b_readings.jsonl"))),
                    readings_by_id(F.read_jsonl(F.data_path("readings_h2_presence_B.jsonl"))))
        elif need_b:
            raise InputError("cohort B files are missing")
    for D in (A, A2, AL, C) + ((B,) if B is not None else ()):
        ov = len(D.ids() & excl)
        if ov:
            raise InputError(f"cohort {D.name}: {ov} IDs in the pilot or audit2 manifests")
        check_holdout(D)
    attach_views(A, va)
    attach_views(A2, va2)
    attach_views(AL, val)
    funnel = []
    for D, name, floor in ((A, "A", False), (A2, "A2", True), (AL, "A_long", False)):
        fm = metas[name]
        funnel.append({"cohort": name, "step": "feature meta", "counts": fm.get("counts"),
                       "cohort_rows": fm.get("cohort_meta", {}).get("rows"),
                       "manifest_dropped": fm.get("cohort_meta", {}).get("manifest_dropped"),
                       "format_from_pull": fm.get("cohort_meta", {}).get("format_from_pull")})
        funnel += eligibility(D, pass_s, floor)
    scale, sds = standardization(A)
    for D in (A, A2, AL) + ((B,) if B is not None else ()):
        apply_scale(D, scale)
    covered = set()
    for r in F.read_jsonl(F.data_path("cohort_coverage.jsonl")):
        if parse_num(r["k"]) >= consts["coverage_min"] * parse_num(r["n"]):
            covered.add(str(r["channel_id"]))
    gate_config = {str(r["channel_id"]): str(r["gate_config"]) for r in F.read_jsonl(F.data_path("cohort_gates.jsonl"))}
    rel_counts = rel_d7_column(A, d7, base_rows)
    inputs = {"funnel": funnel, "pass_s": pass_s, "pass_start": iso(pass_s), "sds": sds, "covered": covered,
              "gate_config": gate_config, "expansion": consts["expansion"], "rel_counts": rel_counts,
              "retention": retention, "gate_1b": g1b, "gate_1c": g1c, "synthetic": synthetic}
    if B is not None and b_in is not None:
        inputs["b_counts"] = b_outcome(B, *b_in)
    print(f"inputs ready {time.time() - log['started']:.0f}s", flush=True)
    return consts, A, A2, AL, C, B, inputs


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("synthetic", "step2", "report"):
        raise SystemExit("usage: analyze.py synthetic | step2 | report")
    head = F.frozen_head()
    t0 = time.time()
    synthetic = mode == "synthetic"
    _, A, A2, AL, C, B, inputs = load_all(synthetic, need_b=False)
    vif_drops, vif_rounds = vif_rule(Ctx([]), A)
    print(f"VIF rule drops: {vif_drops}", flush=True)
    if mode == "step2":
        ctx = Ctx(vif_drops)
        out = step2(ctx, A, A2, vif_rounds)
        out["driver_version"] = DRIVER_VERSION
        F.write_once("step2.json", clean(out), {"driver_version": DRIVER_VERSION})
        for m in out["models"]:
            print(json.dumps(clean(m)))
        return
    if not synthetic:
        s2 = read_json(F.data_path("step2.json"))
        if s2.get("vif_drops") != vif_drops:
            raise InputError(f"the VIF drops differ from step 2: {s2.get('vif_drops')} against {vif_drops}")
    ctx = Ctx(vif_drops)
    if synthetic:
        s2 = step2(Ctx(vif_drops), A, A2, vif_rounds)
        write_plain("driver_synthetic_step2.json", clean(s2))
    inputs["pca"] = fit_pcs(ctx, A)
    print(f"PCA done {time.time() - t0:.0f}s", flush=True)
    T = report(ctx, A, A2, AL, C, B, inputs)
    body = {"driver_version": DRIVER_VERSION, "git_head": head, "synthetic": synthetic,
            "pass_start": inputs["pass_start"], "vif_drops": vif_drops, "tables": T}
    counts = {k: len(v) for k, v in T.items()}
    print(json.dumps(counts), f"{time.time() - t0:.0f}s", flush=True)
    if synthetic:
        write_plain("driver_synthetic_report.json", clean(body))
        meta = {"driver_version": DRIVER_VERSION, "driver_sha256": sha256_file(os.path.join(CODE_DIR, "analyze.py")),
                "git_head": head, "tables": counts, "synthetic_cohorts": ["A", "A2", "A_long", "B", "C"],
                "seconds": round(time.time() - t0), "written_at": datetime.now(timezone.utc).isoformat()}
        write_plain("driver_synthetic.meta.json", meta)
        return
    name = "report.json" if B is not None else "report_interim.json"
    F.write_once(name, clean(body), {"driver_version": DRIVER_VERSION, "tables": counts})


if __name__ == "__main__":
    main()
