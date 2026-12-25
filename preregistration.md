# Pre-registration — What Works in the First 30 Seconds of YouTube Tech Videos

> **Public copy.** This is the locked plan with internal details cut (file paths, database names, some fetch rules, small private counts, the names of the review tools). Some cuts show the mark `[internal detail removed]`. No hypothesis, model, threshold, or verdict rule was changed. The plan became public after the results; [README.md](./README.md) says what that means.

> Phase 2 deliverable. This file is committed to git before any confirmatory query or model run. That commit is in a private repository, so its date cannot be checked from outside.
> Deviations go in the Transparent Changes section at the end, with the date and the reason.

**Status:** PRE-REGISTERED (committed 13 December 2026; revised 14 December 2026 after review rounds 1 to 11 and frozen after round 11, before any confirmatory query)
**Design spec:** design-spec.md (not published)
**Detector audit:** precision audit and codebook (not published; the counts are in `aggregates/precision_audit.csv`)

## Prior exposure

- **We have seen these relationships before.** The 12 December 2026 pilot (3,333 videos published 17 November to 5 December 2026) produced the effects behind all eight hypotheses. The brief (section 5) states the hypotheses and the pilot effects; this file tests the brief's hypotheses. The outcome differs from the brief: the brief names `rel_d7` and `rel_30d`, but dated Day-7 and Day-30 readings almost never exist before October 2026 (0 of 400 sampled videos per month for January to April). So the headline uses lifetime views at the pass within creator, `rel_d7` is secondary, and `rel_30d` is dropped (see Estimands). The study owner was offered a veto of this change on 13 December 2026, before this file was written, and kept it. The pilot is exploratory and never enters a confirmatory model.
- **Priors:** greeting and corporate "we" go with fewer views; first-hand proof and title alignment go with more views; "you" is flat; late speech starts hurt. The pilot found that the greeting effect is much weaker within creator than across the corpus, so we expect within-creator effects to be smaller than the pilot's corpus-level numbers.
- **What we saw before this commit, other than the pilot:**
  - Opening text (no outcomes) for 9,332 videos in the precision audit: the pilot slice (3,333 videos) and the audit2 slice (5,999 videos from July to December 2025). The audit read the 7,561 on non-holdout channels (2,762 pilot, 4,799 audit2).
  - Counts: how many videos are eligible per month, whether an Hour-2, Day-7, or Day-30 reading exists, and how many videos sit above or below a fixed 500-view line (for the transcript-coverage check). We saw no view distribution and no relationship between a trait and an outcome outside the pilot. The precision audit also gave trait rates with and without the pilot's 1,000-view filter (for example greeting 19.2% against 45.4%; `audit/precision-audit.md`, "Population differences"). These are rates, not outcomes.
- **Cohort C.** Other tests of hook scores against 30-second retention on connected-channel videos ran on 13 December 2026, outside this study, so cohort C is not unseen data. It is descriptive only and enters no verdict.
- **What the pilot touched in the holdout channels.** 571 pilot videos are on holdout channels; the ID exclusion removes them. The pilot baseline (`priorMed`) also read the current view counts of earlier videos on those channels. Those counts entered no trait fit. So the headline uses no trait–outcome pair that anyone has seen, but the holdout channels are not untouched data.
- This pre-registration fixes the analysis to stop specification search. It does not claim that the analyst is blind. The protection is the locked channel holdout. The fresh upload cohort checks the direction; it demotes a result only on a clear opposite sign (see Decision rule).

## Feature provenance and leakage audit

| Predictor | Built from | Outcome in the score for the same video? | Selected by views fit? | Predictive claim allowed? |
|---|---|---|---|---|
| greeting, earned_proof, org_voice, plural_we_rate, you_your, you_rate, meta_opener, concrete_number | the stored transcript text, frozen regexes v4 (`code/patterns.py`) via `code/features.py` | no | no. The audit tuned them on hand labels of text only. The hypotheses come from the pilot's view fit; the headline tests them on trait–outcome pairs that no one has seen. | yes |
| cos_title_h15 | BGE-large-en-v1.5 embeddings of the title and the first 15 s (`norm_nopunct`) | no | no (same note) | yes |
| title anchor, title parroting | title and first 15 s words, the pilot's stopword list (`code/features.py`) | no | no (same note) | yes |
| speech start, words per minute | caption timing of the stored transcript (`code/slices.ts`, slicer s2) | no | no (same note) | yes |
| format stratum | the stored channel format label from the frozen snapshot (see Format label snapshot), title, first 60 s, frozen rule f3 | channel level only: the corpus gate packet shows the channel's median and top view counts, and the format classifier prompt shows recent titles with their view counts. The label is per channel, so the channel FE absorbs a channel-level difference; it does not see the video's own outcome against the channel's other videos | no | yes (stratifier) |

The features are global: one relationship across all channels. The holdout is therefore by whole channel.

## Frozen code

All definitions that this file locks are in git, in the study `code/` folder. Phase 3 imports them and copies nothing from the pilot folder.

| File | Version | Holds |
|---|---|---|
| `code/slices.ts` | s2 | segment parser, transcript windows, word caps (60, 110, 140, 200, 1,500), `detClean`, `normNopunct`, speech start, uncapped 0–30 s word count |
| `code/patterns.py` | `VERSION` v4, `FORMAT_VERSION` f3 | detectors, format rule, holdout rule |
| `code/features.py` | f-2 | stopwords, title overlap, the 0–15 s word count (`words_15s`, f-2), speech-start and pace levels, `you_rate`, title-only stratum |
| `code/outcomes.py` | o-5 | `ln(1 + views)`, `res_h2_d7` (it takes the first-reading age `first_age_h` and applies `h2_effective_age` itself), the Hour-2 value age (`h2_effective_age`), `rel_d7`, the `rel_d7` baseline (`baseline_vpds`), `MIN_AGE_DAYS`, `MIN_AGE_DAYS_ALT` (o-5: both count from publish to the start of the views pass), `A2_VIEW_FLOOR` |
| `code/embed.py` | e-2 | H1 model, pinned revision, title and opening inputs, `cos_title_h15`, `title_vectors` (R-topic) |
| `code/feasibility_counts.ts` | `ELIGIBLE` (exported) | the eligibility filter |
| `code/cohorts.ts` | `COHORT_VERSION` c-4 | the cohort queries for A, A2, A_long (R-long), B, and C, the R-cover channel coverage, the format label snapshot, and the gate snapshot (`GATES`, for R-expansion): IDs and feature inputs only, the transcript-row rule, the exclusions, `paid_label`, `date_approx`, the manifest exclusion. It writes nothing before the transcript cutoff, refuses uncommitted code before a write, and writes each file once |
| `code/extract.ts` | `EXTRACT_VERSION` x-3 | the transcript extraction (x-3 reads its files line by line; the rows are the same as x-2): one download per file, the content SHA-256, the caption-language rule, the slicer with no DB hook text, the five text variants, the timing fields, and the failure rule (see Eligibility). It reads no view value and writes each file once |
| `code/readings.ts` | `READINGS_VERSION` r-6 | the only queries that read views or retention: `VIEWS_PASS` (views, subscribers, Day-7 snapshot, `rel_d7` baseline, cohort C retention), `B_PULL` (Hour-2 and Day-7 readings), and the Hour-2 presence check. Each dated pass refuses to run before its date; the Hour-2 presence check reads no view value and has no date. The six `VIEWS_PASS` reads run only together (`views_pass`), one after another in one process, and the pass is all or nothing: it writes no outcome file until all six reads succeed, so a failed attempt shows no value and may run again. Every attempt goes to `data/views_pass_attempts.jsonl`. A pass that starts after `VIEWS_PASS_LATEST` (19 December 2026, 12:00 PM PST) records `late`, and the report logs it as a deviation. The pass refuses to run without the step 1b and 1c result files (`GATE_FILES`), or when their content fails `gateFileOk` (written by `gate_sample.py` gs-2, complete, every 1b detector labeled, a 1c slope interval and pass flag), without the feature and embedding files (`INPUT_FILES`, each with its `.meta.json`), and without the driver gate (see Analysis driver; `driverMetaOk`, r-6). Each output is written once. One output row per video. `code/check_readings.ts` tests the gates with no database |
| `code/guards.ts` | `GUARDS_VERSION` g-2 (g-2 hashes each file in chunks; the hash is the same) | the start-up guards of every write: the manifest hashes and ID counts, a refusal when `code/` or this file has uncommitted changes, and a `.meta.json` next to each output (versions, git commit, run time, row counts, file SHA-256) |
| `code/model.py` | `MODEL_VERSION` m-9 | the estimator: the channel-tier and audience-size quartiles (`quartile_tiers`, m-9), the within-channel share of a trait and its reliability after the channel FE (`within_share`, `within_reliability`; the attenuation note), the week form of an estimated date (`date_approx_week`, R-date), the interaction count (`interaction_informative`), the step 2 VIF drop rule (`vif_next_drop`), the R-large channels (`large_channels`), the R-long cap (`long_mask`, `LONG_MAX_SEC`), the R-three Huber interval (`huber_ci`; m-8 puts ψ′ in the bread of the sandwich), fixed-effect absorption, CR1 errors, natural spline, Huber, winsorizing, GVIF, Wald, TOST (bounds ln(0.95) and ln(1.05)), BH, MDE, informative channels, the sample rule (`prepare`, with `MIN_VIDEOS_TREND` for R-trend), the rank rule (`prune_design`, with the R-trend channel trend), PCA (rows with no title vector left out), R-top channels, the cohort B selection measure (`smd_within`), the H8 metrics (`within_r2`, `pairwise_accuracy`), the time keys (`utc_month`, `utc_day`, `trend_days`), standardization |
| `code/verdict.py` | `VERDICT_VERSION` v-5 | the two ordered decision tables, the required checks of each hypothesis, the check rules (`directional_check`, `equivalence_check`, `r_three_directional`, `r_three_equivalence`), the H6 dose-gate block, the A2 rule (`a2_against_a`), the publication rule, and the labels (sensitive to transcript selection, sensitive to a check, not confirmed in a check, underpowered, low power, not fully checked, format labels) |
| `code/gate_sample.py` | `GATE_VERSION` gs-2 | the step 1b and 1c samples (hash order, no random state), the packets (`packet_1b`, `packet_1c`; opening text only), the label checks and the result files (`result_1b`, `result_1c`: `data/gate_1b.json` and `data/gate_1c.json`), the Wilson interval, and the dose-gate slope test |
| `code/frozen.py` | `FROZEN_VERSION` fz-1 | the Python write guards (the same refusal and `.meta.json` as `guards.ts`; each output written once) |
| `code/run_features.py` | rf-2 | the feature runner: `build_features` over a cohort file and its slice file, with the holdout flag and the cohort fields the models need (no view value). It drops and counts failed, non-English, and untimed slices (rf-2 adds the untimed drop). Output `data/features_<cohort>.jsonl` |
| `code/run_embed.py` | re-1 | the embedding runner: `cos_title_h15` for each feature row, and the cohort A title vectors for R-topic. Outputs `data/embed_<cohort>.jsonl`, `data/title_vectors_A.npy` |

**Check of the estimator** (`code/check_model.py`, synthetic data, `labs/.venv`): the coefficients and CR1 standard errors equal statsmodels OLS with channel and month dummies (with the same K); the channel-trend fit equals the dummy fit; Huber equals statsmodels RLM to 0.0001; a one-column GVIF equals the classic √VIF; a one-term Wald test equals the t-test; the informative-channel counts, the rank rule, the selection measure, the H8 metrics, and the time keys give the expected result on small cases; TOST uses the asymmetric bounds; `baseline_vpds` keeps the 365 days before the target only; every row of both decision tables and each label gives the expected verdict; the VIF drop rule, the check rules (pass, shifted, unconfirmed, fail; R-three included), the H6 dose-gate block, the A2 rule, the format labels, the R-large channel cut, the R-long cap, the rank rule with a channel trend, and PCA with an empty title give the expected result; the Huber CI covers the true slope and is close to the OLS CI with normal errors; with heavy-tailed errors (t, 3 df) the Huber CI width is within 0.9 to 1.12 of a cluster bootstrap of the Huber estimate (m-7 gave 0.82); R-three directional gives pass, shifted, unconfirmed, and fail against the headline CI; `words_15s` counts the words of `h15_nop`; the samplers return the same rows in any input order; the Wilson interval for 10 of 100 is 5.5–17.4%; R-three equivalence passes only when each 90% CI is inside the bounds; a null verdict gets no low-power label; the within-channel share, the reliability after the channel FE, the week-form date flag, and the interaction count give the expected result on small cases; the 1b and 1c result files refuse a missing label; the VIF rule never drops the age spline; PCA takes float16 vectors; `quartile_tiers` gives the expected tiers on a small case.

**Check of the cohort queries** (13 December 2026, counts only, no view value):

| Cohort | Before exclusions | Paid label | Deleted | Not public | After exclusions | `date_approx` |
|---|---|---|---|---|---|---|
| A | 493,606 | 2,261 | 1,818 | 491 | 489,052 | 115,710 |
| A2 | 914,382 | 1,419 | 544 | 779 | (Phase 3 reports) | 250,804 |
| B | 28,215 | 32 | 365 | 0 | (at `B_PULL`) | 0 |
| C | [internal detail removed] | | | | | |

From c-3 (R6), the paid rows stay in each cohort file with `paid_label` true, and the models drop them (see Eligibility). On 14 December cohort A had 495,252 rows after the deleted and not-public exclusions, 2,244 with the paid label. R-long (A rules, over 20 minutes): 112,600. R-cover: 39,991 channels, 28,489 with 90% or more coverage (the coverage file written on 14 December: 40,773 channels, 28,726 with 90% or more coverage). For cohort B, `Video.published_at` equals the schedule publish time in all 28,215 rows. The counts before the cutoffs move a little each day.

**Cohort files** (written once on 14 December 2026, after the cutoffs; each has a `.meta.json` with its commit and file hash): A 495,235 rows (17 manifest IDs dropped), A_long 116,454 (8 dropped), A2 912,013 (4,442 dropped), C [internal detail removed], the format snapshot 86,752 channels, the gate snapshot 86,795 channels. Every format label comes from the snapshot.

Phase 3 loads each transcript with the pilot loader and passes the JSON to `parseTranscriptSegments` in `code/slices.ts`. Phase 3 asserts each version constant at start-up.

**Data-file versions.** The driver asserts that each code version constant equals this table, and that each data file's `.meta.json` carries an accepted version. Accepted cohort files: c-3 or c-4 (c-4 changed no cohort query; it added the gate snapshot and the write guards). Accepted slice files: x-1, x-2, or x-3 (x-2 adds only the failed rows; cohorts A and C ran on x-1 with 0 failures, so their rows are the same under x-2; x-3 changed only how the files are read, and A2 ran on x-2 and was finished by x-3). Readings files: r-4, r-5, or r-6 (r-5 and r-6 changed only the gates before a pass). Feature files: rf-2 with f-2 for cohorts A, A2, A_long, and B; cohort C ran on rf-1 with f-1 before round 10 and is descriptive only (no model uses `words_15s` or the untimed drop for it; its meta counts 0 failed and 0 non-English rows); embedding files: re-1 with e-2; gate files: gs-2.

**Environment.** The estimator, the outcomes, the verdicts, and the driver run on `labs/.venv/bin/python` (Python 3.11.14, numpy 2.4.6, scipy 1.17.1, scikit-learn 1.9.0). The step 1b and 1c packets and result files run on `labs/.venv`. The features (`run_features.py`) run on a second environment (Python 3.12.12) and the embeddings (`run_embed.py`) on a third environment (Python 3.11.14, torch 2.8.0, transformers 4.57.6). The TypeScript files run on Bun 1.4.5. `code/env/` holds the full pinned package list of each environment (`uv pip freeze`, 14 December 2026).

**Analysis driver.** The Phase 3 driver joins the extraction files and the readings, builds each design matrix from the formulas in this file, and calls only the frozen functions above. It holds no constant, threshold, or rule of its own. It is `code/analyze.py`. It is committed, and its commit is logged in Transparent Changes, before `VIEWS_PASS`. A synthetic-data run of the driver must give every table of the report and write `data/driver_synthetic.meta.json` with the SHA-256 of the driver, the row count of each report table (`tables`, keys in `REPORT_TABLES`), and the cohorts with synthetic inputs (`synthetic_cohorts`). **Synthetic inputs:** the real feature and embedding files of A, A2, A_long, and C with random outcomes in place of the readings, and for cohort B (no features before `B_PULL`) a synthetic feature file made from a random 20,000-row sample of the cohort A features, given random channel IDs, publish dates in 6–12 December 2026, and random Hour-2 and Day-7 readings. `readings.ts` (r-6) refuses every dated pass when the code is uncommitted, when `code/analyze.py` is missing, when the synthetic-run hash does not match the driver, when a report table has 0 rows, or when a cohort had no synthetic input (`driverMetaOk`). Each table key maps to one item of the list below: `funnel` (1), `headline` (2), `required_checks` (3), `reported_checks` (4), `format` (5), `cohort_b` (6), `a2_vs_a` (7), `rel_d7` (8), `h8` (9), `gates` (10), `curves` (11), `cohort_c` (12).

- **Report tables** (the synthetic run must give each one): (1) the funnel and the exclusion counts; (2) the headline table, one row per hypothesis with the estimate, CI, q, MDE, informative channels, verdict, and labels; (3) the required checks, one row per hypothesis and check with the estimate, CI, and result; (4) the reported checks; (5) the format strata and interactions; (6) cohort B with the selection measure; (7) A2 against A; (8) `rel_d7`; (9) H8; (10) the 1b miss rates and the 1c dose gate; (11) the H1 and H6 curves; (12) cohort C.
- **After `VIEWS_PASS` the driver is frozen.** A driver change after the pass (for example a bug fix) is a deviation. Transparent Changes logs it with the date, the reason, and the diff, and the report gives the result of both driver versions for every table that the change moves.

**Check of s2 against the pilot code:**

- 400 random stored transcripts: all five text windows and the audit flags are identical in 400 of 400. The speech start moved in 2 of 400. 13 of 400 have more than 110 words in the first 30 s (the pilot pace was wrong for these).
- 1,000 more stored transcripts (2022–2026, long-form): the frozen parser output is identical to the pilot parser in 1,000 of 1,000, and the 0–15 s, 0–30 s, and 0–60 s windows in 1,000 of 1,000. 0 of 1,000 had no caption timing.

**ID exclusion manifests.** The ID lists stay in `data/` (git-ignored). Their SHA-256 hashes (one ID per line, sorted, newline after each) are locked here. Phase 3 checks the hashes before it uses the lists.

| Manifest | IDs | SHA-256 |
|---|---|---|
| `data/pilot_ids.txt` (pilot cohorts A and B) | 3,481 | `df489ea52d4b1fc022e9240549baa151172c5218a50d757e5ad9b5645b2aa55b` |
| `data/audit2_ids.txt` (all audit2 rows, holdout included) | 5,999 | `62dce19cdf382c19797bd2b9cbd9bce149327b981d7bf468685c021b3fbab2f8` |

## Cohorts

| Cohort | Videos | Window | Role |
|---|---|---|---|
| A. Historical 2026 | 495,235 | published 1 Jan – 16 Nov 2026 | main test; the headline comes from its holdout channels |
| A2. Historical 2022–2025 | under 1.0 million (Phase 3 reports the count) | published 1 Jan 2022 – 31 Dec 2025 | second check, 500 or more views only (see Sample conditioning); holdout channels, the same strata as the headline |
| B. Fresh uploads | about 20,000 | published 6–12 Dec 2026 (UTC) | replication on uploads that no one has analyzed |
| C. Connected retention | [internal detail removed] | any, excluding the pilot | descriptive only |

**Eligibility for every cohort:**

- the `ELIGIBLE` filter in `code/feasibility_counts.ts` (accepted tech channel, not excluded, English or unknown, long-form over 180 s, a stored transcript);
- duration 1,200 s or less (`MAX_DURATION_SEC`);
- a transcript row created before the cohort's cutoff: `TRANSCRIPT_CUTOFF` for A, A2, and C; `B_TRANSCRIPT_CUTOFF` for B;
- **one transcript row per video:** a video can have more than one row (387 videos on 13 December). Use the row with a stored file (`s3_key` not NULL) and the earliest `created_at` before the cutoff, then the smallest `id` (`code/cohorts.ts`). The code asserts that video IDs are unique;
- **transcript content:** a later fetch can overwrite the stored file under the same key. Phase 3 downloads each file once, records the SHA-256 of `JSON.stringify` of the parsed object in the extraction file, and computes every feature from that content;
- **a readable transcript file** (`code/extract.ts` x-2 and x-3): a file that is missing, empty, or not JSON is retried 3 times per run. A file that fails in 3 separate runs gets a row marked failed, leaves every model, and is counted. The slicer gets no DB hook text, so a transcript with no timed segments uses its own full text;
- caption timing (`has_timestamps` in `code/slices.ts`, a field of each slice row). `code/run_features.py` (rf-2) drops untimed transcripts and counts them in the feature meta, so they leave every model. The slice files hold 0 untimed rows in C, A, and A_long, and 14 in A2 (count of the flag, 14 December 2026);
- English captions: `isEnglishCaption` in `code/slices.ts`. A transcript whose stored caption language is present and does not start with "en" is dropped and counted. In a sample of 500 cohort A transcripts, 467 were English and 33 had no language field. The rule dropped 0 rows in C, A, A_long, and A2, because the fetcher stores English caption tracks only (`chooseEnglishTrack`); it stays as a guard. The language of the speech itself is not checked: an English auto-translated or wrong-language track stays in, and the report states this as a limit;
- a non-NULL `Video.latest_views` (A, A2). A NULL value is dropped and counted;
- **not deleted or private** (`NOT_DELETED` in `code/cohorts.ts`): `deleted_at` is NULL and `privacy_status` is 'public' at the cohort pull. A deleted video has no current reading. These columns hold no view value.
- **not labeled paid** (`paid_label` in `code/cohorts.ts`, `traffic_type` = 'AD'): every model drops these rows, except the required check R-paid, which keeps them. Paid views are not the outcome this study measures, and company launch videos (org voice, "we") get more paid promotion. The label itself depends on views: the traffic classifier needs a like signal and reads high-view recent videos first, and the rule compares likes and comments with views. So dropping these rows removes high-view videos, which can push H5a and H5b toward the predicted sign; R-paid tests this. The classifier has not labeled 40% of cohort A (198,759), so some paid videos stay in. The transcript fetcher also skips a video with the AD label, or with high views and a very low like or comment rate [internal detail removed]. This removes some high-view videos with no transcript. A count of them needs view, like, and comment values outside `readings.ts`, so the study does not count them. The report states this rule as a limit: the sample has fewer very-high-view videos with a low like rate than the corpus.

**Cohort queries:** `code/cohorts.ts` holds the exact SQL for every cohort. Cohort B: the rows of the early-upload schedule with `published_at` from 6 December 2026 00:00 UTC to 13 December 2026 00:00 UTC, joined to `Video`. Every time after publish (`H2_WINDOW`, `D7_WINDOW`, age) counts from `Video.published_at`.

**Time keys** (`code/model.py`): the publish-month FE is the UTC calendar month of `Video.published_at`; the cohort B publish-day FE is its UTC date; the R-trend time is days from 1 January 2026 00:00 UTC. Each key enters `absorb()` as one categorical fixed effect.

**Estimated publish dates.** Videos listed more than 30 days after publish can get a date from YouTube's relative age, stored as the listing time minus n × 30 days ("5 months ago") or n × 365 days ("2 years ago"). The true date can be up to 30 days earlier, or up to a year for the year form. `date_approx` in `code/cohorts.ts` flags both forms: 115,710 of 489,052 cohort A videos (24%) and 250,804 of 914,382 cohort A2 videos before exclusions (27%). The week form ("3 weeks ago", n × 7 days, up to 7 days early) is flagged at analysis time by `date_approx_week` in `code/model.py` (a listing 7 to 30 days after the stored date, within 10 minutes of a whole number of weeks), from `video_created_at` − `published_at` in the cohort file. They stay in the headline and in A2. The required check R-date refits without the rows that either flag marks, because the date sets the age spline and the month FE.

**Scope of the claim:** long-form tech videos of 3 to 20 minutes. Videos over 20 minutes enter only the reported check R-long. Each estimate comes from the channels where the trait varies (the informative channels); a channel that always or never uses a trait adds nothing to it. The headline table gives, for each test, the share of headline videos on informative channels.

**Sampling frame.** The corpus finds channels through YouTube recommendation links next to known tech videos, and a gate model accepts or rejects each channel from its metadata, view statistics, and some transcript openings. The frame is the accepted channels. It favors channels that YouTube recommends, so the claim covers tech channels that the recommender surfaces, not all tech channels. The gate reads openings at the channel level; the channel FE absorbs that choice.

**Exclusions for every cohort, checked by video ID in code:** every ID in the two manifests above. The analysis code asserts that the overlap is zero.

## Locked constants

| Constant | Value | Applies to |
|---|---|---|
| `MAX_DURATION_SEC` | 1,200 s. Until 11 December 2026 the transcript fetcher skipped videos over 20 minutes (`MAX_TRANSCRIPT_SECONDS`); see Sample conditioning | all, except R-long |
| `TRANSCRIPT_CUTOFF` | `Transcript.created_at` before 14 December 2026, 12:00 AM PST (08:00 UTC). The fetcher adds transcripts every day; the cutoff fixes the set. | A, A2, C |
| `B_TRANSCRIPT_CUTOFF` | `Transcript.created_at` before `B_PULL` (21 December 2026, 12:00 PM PST). The fetcher retries missing captions after 6 h and 24 h, so 12 December uploads have time to get one. | B |
| `VIEWS_PASS` | one pass on Thursday 17 December 2026, after 12:00 PM PST. It reads `Video.latest_views` and `latest_views_at` for A and A2, and cohort C retention. Features are extracted before it. | A, A2, C |
| `MIN_AGE_DAYS` | 30 days between publish and the start of the views pass (o-5). A video under it is dropped and counted. The age uses the pass time, not `latest_views_at`, because the weekly reader re-reads a video older than 35 days only at 10,000 or more views (see the reading-age check), so a drop by reading age would remove only low-view videos. Uploads to 16 November 2026 are all over 30 days at the pass, so this rule drops no cohort A row. | A, A2 |
| `MIN_VIDEOS_PER_CHANNEL` | 2 videos of the channel in each estimation sample (model and stratum) after all drops | A, A2, B |
| `MIN_INFORMATIVE_CHANNELS` | 100 informative channels in the estimation sample (`code/model.py`). Binary trait (`informative_channels`): a video with and a video without the trait. Multi-level trait (late start over 5 s, pace): a video at the tested level and a video at the reference level. Scalar (`informative_channels_scalar`, H1 and H6): two videos with different non-missing values. A trait × multi_live interaction (format family): the smaller of the two counts, one in the solo rows and one in the multi_live rows (`interaction_informative`). Below 100 the verdict is "Not testable", and the test leaves its BH family (the family shrinks). The report gives this count for every test. | all tests |
| Standardization | `you_rate` and `cos_title_h15` use the mean and SD on the non-holdout cohort A channels, pooled stratum, on the rows of the main-model estimation sample after every `prepare` drop, paid rows excluded (`standardize` in `code/model.py`). The same values scale every cohort, stratum, and fork. This SD is pooled across channels. The report also gives the within-channel SD (the SD after the channel means are removed), so a reader sees how far one creator's videos move. | H1, H6 |
| `age_days` | (`latest_views_at` − `published_at`) / 86,400. A row with a NULL `latest_views_at`, or a `latest_views_at` at or before `published_at`, is dropped and counted. The age spline is `ns_basis(ln(age_days))` in `code/model.py`: 4 columns, knots at the 0, 25, 50, 75, and 100th percentiles of the estimation sample. | A, A2 |
| `A2_VIEW_FLOOR` | 500 views at the reading | A2, and the floor fork in A |
| View floors | none, other than `A2_VIEW_FLOOR` and the floor fork. A reading of 0 views is kept. In `rel_d7` only, the ratio is clamped at 0.01 and the baseline median at 1 view per day (`code/outcomes.py`). | all |
| `H2_WINDOW` | presence: the video's first view reading (any source) is at or before publish + 6 h. Value: the latest reading at or before T = max(publish + 2 h, first reading time) (`code/readings.ts` r-6; see Sample conditioning). Its age is max(2 h, first reading age) (`h2_effective_age` in `code/outcomes.py`), because the feed poll stores a reading only when views change | B |
| `D7_WINDOW` | the the view-reading table row 156–204 h after publish closest to 168 h; ties to the earlier one | B |
| Day-7 reading for A | the `VideoSnapshot` row with `snapshot_date` = the UTC publish date + 7 days; the age is set to 168 h (`code/outcomes.py`) | secondary A |
| `B_PULL` | Monday 21 December 2026, after 12:00 PM PST (the last Day-7 window closes at 3:59 AM PST that day) | B |
| Greeting window | first 25 words of `h60_nop` | H3 |
| Meta-opener window | the first 220 characters of `h60_nop` (`code/patterns.py`) | control |
| Concrete-number window | `h15_det`: the first 15 s with case and punctuation kept | control |
| Pace word floor | the pace counts at least 1 word: max(1, `words_0_30s`) / (span / 60) (`hook_wpm` in `code/features.py`) | H7c |
| Segment length | a caption segment with no duration counts as 2.0 s (`code/slices.ts`) | all timing |
| Proof and org voice window | `h60_nop` | H4, H5b |
| Plural "we" rule | 3 or more we-tokens AND more than 4% of `h30_nop` words | H5a |
| You measure | `you_rate`: you-tokens (`YOU_TOKEN` in `code/patterns.py` v4: the pilot list plus "you'd" and "yourselves") per word of `h30_nop`; 0 when the first 30 s has no words. The 1-token flag is a robustness check. | H6 |
| Title anchor | `title_overlap_15s` > 0 | H2a |
| Title parroting | `title_overlap_15s` > 0.5 | H2b |
| Missing title overlap | a title with no content word (3+ letters, not a stopword) has no overlap; the video leaves the H2 model only | H2 |
| Speech start | start of the first caption segment with a spoken word (a segment that holds only a tag such as `[Music]` is skipped) | H7a, H7b |
| Late start | H7a: one indicator, speech start over 3 s (the brief's "> 3 s"), in the H7a model. H7b: the main model's three-level term (over 3 s up to 5 s, over 5 s, and unmeasured; 3 s or less is the reference); H7b tests the over-5 s level | H7a, H7b |
| Pace | uncapped spoken words in segments that start before 30 s, over the span from the first spoken start to the end of the last segment that starts before 30 s (span over 3 s, at most 60 s) | H7c |
| Pace bins | under 135, 135–195 (reference), over 195 words per minute | H7c |
| H1 embedding | `BAAI/bge-large-en-v1.5`, Hugging Face revision `d4aa6901d3a41ba39fb536a557fa166f842b0e09`, CLS pooling, L2-normalized, at most 128 tokens (`code/embed.py`). Inputs: the whitespace-collapsed title (the pilot input) and `h15_nop`. | H1 |
| Detector version | v4; format rule f3; holdout salt `labs-009-holdout` | all |

A video with no measurable pace or speech start goes into an "unmeasured" level of that variable. It is not dropped. A video with no H1 cosine is dropped from the H1 model only.

**Timing limitation.** Speech start and pace come from caption timing, not audio. No hand audit covers them. A late speech start can be a visual cold open (a demo or b-roll with no speech), not a slow start; the pilot flagged this confound. H7a and H7b measure the time to the first spoken word only. The report states this next to every H7 result.

**Format label snapshot.** `channel_format` is a live label: the format classifier refreshes it on a 90-day cycle, and its v2 run relabeled 11,873 of about 86,700 accepted channels from 9 to 14 December 2026 (count-only query, 14 December). Most of the rest (74,804) hold the gate's default label `hands_on` with no classifier version, so for them rule f3 decides the stratum from the title and opening cues. The classifier runs on the highest-view channels first, so the classified channels are the large ones and the default ones are smaller. The solo stratum therefore uses a different rule by channel size, and R-large runs mostly on classified channels. The report gives every solo-stratum headline estimate also by label version (classified against default), and the share of R-large channels that are classified. These change no verdict. So one snapshot (`cohorts.ts formats --write`) is written once, before the cohort A file, and never overwritten. Every cohort, cohort B included, takes the label from it; a channel missing from it keeps its label at the pull, and the report counts these. The Phase 1 format audit (f3, solo NPV 92%) used labels from before the v2 run, so the report also gives the share of headline channels by label version.

**Title limitation.** H1 and H2 read the current title. A creator can change a title after weak early views, which puts the outcome into the predictor. In cohort A, 227 of the 34,982 videos with a stored title history (`VideoSnapshot.title_hash`, more than one value) changed their title (0.6%; count-only query `r4_checks`). That history covers only 7% of cohort A, and the corpus view reader copies the stored title and writes no title hash, so 0.6% is a lower bound. Every cohort uses the current title. The report states the rate and its coverage next to the H1 and H2 results.

## Hypotheses (directional)

| ID | Prediction | Test |
|---|---|---|
| H1 | Higher title–opening cosine goes with more views within creator | slope per 1 SD of `cos_title_h15` > 0 |
| H2a | A title keyword in the first 15 s goes with more views | anchor > 0 |
| H2b | Parroting more than half of the title adds no lift over an anchor | equivalence within ±5% |
| H3 | A generic greeting in the first 25 words goes with fewer views | greeting < 0 |
| H4 | Earned first-hand proof in the first 60 s goes with more views | earned_proof > 0 |
| H5a | Heavy plural "we" framing (the brief's rule) goes with fewer views | plural_we_rate < 0 |
| H5b | An explicit organizational voice goes with fewer views | org_voice < 0 |
| H6 | "You/your" in the first 30 s has no net effect | equivalence within ±5% per 1 SD of `you_rate` |
| H7a | Speech that starts after 3 s goes with fewer views | late over 3 s < 0 (H7a model) |
| H7b | Speech that starts after 5 s goes with fewer views | late over 5 s < 0 |
| H7c-slow | Pace under 135 words per minute goes with fewer views | slow < 0 against the reference bin |
| H7c-fast | Pace over 195 words per minute goes with fewer views | fast < 0 against the reference bin |
| H8 | Text-only scores rank a creator's videos poorly even when single traits replicate | descriptive, no test |

H7c-slow and H7c-fast get one verdict each. The brief's inverted U holds only if both are published with a passing directional verdict ("Confirmed and replicated", "Confirmed", or "Confirmed, not replicated", and no failed required check; `finalize` in `code/verdict.py`). In every other case the report says that the study does not show the inverted U, and it names the side that did not pass.

**Title style and H1, H2a, H2b.** These three traits measure how the opening matches the title. Title style (the packaging) moves clicks and views, and it also changes how an opening can match the title. The only title controls are the word count and the punctuation flag, so H1, H2a, and H2b can show a packaging effect as an opening effect. R-topic (the title-vector PCA) adds the title topic and blocks only on a clear reversal. The report states this limit next to each of the three verdicts, and gives the R-topic estimate in the headline table next to the headline estimate.

## Primary analysis

- **Unit:** video. **Clustering:** cluster-robust standard errors by channel (CR1, with the small-sample factor G/(G−1) · (N−1)/(N−K), K = the columns not absorbed by the fixed effects). With thousands of channels, CR2 gives almost the same result at a much higher cost. 95% confidence intervals.
- **Outcome (A and A2):** `ln(1 + views)` at the stored current reading (`Video.latest_views`). We read the views and the reading time in one pass and record the pass time.
- **Model (A and A2):**

  `ln(1 + views) ~ trait set + ln(duration) + has_punctuation + title_word_count + multi_live + publish-month FE + ns(ln(age_days), df = 4) + channel FE`

  - **Trait set:** greeting, earned_proof, org_voice, you_rate, late start (2 levels plus unmeasured), pace bin (2 levels plus unmeasured), meta_opener, concrete_number.
  - **H5a model:** the same model with plural_we_rate in place of org_voice.
  - **H7a model:** the same model with the late-start term replaced by one indicator, speech start over 3 s (plus the unmeasured level).
  - **Rank rule** (`prune_design` in `code/model.py`), before every fit (headline, stratum, holdout, fork, R-trend, cohort B): (1) a non-trait column with no variation after the fixed effects are absorbed is removed; (2) walking the columns in a fixed order (trait columns first, then the controls in the order of the formula above), a column that is a linear combination of the kept columns is removed. A removed control is logged; it is not a model change. A removed trait column is "Not testable" in that fit only. Examples: `multi_live` inside a format stratum, an empty "unmeasured" level.
  - **H1 model:** the same model plus `cos_title_h15` (standardized on the non-holdout channels) and `ln(1 + words_15s)`.
  - **H2 model:** the same model plus the anchor and parroting indicators and `ln(1 + words_15s)`. Parroting implies anchor, so the parroting coefficient is the extra effect over an anchor.
  - **`words_15s`** (`code/features.py` f-2): the word count of `h15_nop`. A longer opening window holds more words, so it can hold more title words and gets a different cosine. The control keeps the H1 and H2 traits from standing in for how much the creator says in the first 15 s. It enters only the H1 and H2 models (the R10 change; the other traits are not built from the window length).
  - `you_rate` is standardized on the non-holdout channels, so its coefficient is per 1 SD.
  - `has_punctuation`: the first 60 s of raw transcript text holds a period, question mark, or exclamation mark (`audit.had_native_punctuation`).
- **Estimator:** `fit()` in `code/model.py` (OLS after absorbing the fixed effects, CR1 by channel, t-tests with G − 1 degrees of freedom).
- **Headline number:** `100 · (exp(β) − 1)`, the percent difference in 1 + views against the same creator's other videos, with the other opening traits and the controls held equal. Each report sentence says so. For H1 and H6, the percent difference per 1 SD. At 20 or more views this is within 5% of the percent difference in views; the report gives the share of the headline sample under 20 views. About 68% of cohort A has under 500 views, so the headline describes typical tech uploads, not only popular ones (the pilot used 1,000 or more).
- **Headline sample:** the model is refit inside the cohort A holdout channels only (option (a) of the template). The headline coefficient and its CI come from that refit.
- **Format strata:** the headline for H3, H5a, H5b, H7a, H7b, H7c-slow, and H7c-fast comes from the solo stratum. The headline for H1, H2a, H2b, H4, and H6 comes from the pooled model. Each report also gives the pooled, solo, and multi_live estimates, and a trait × multi_live interaction test. For the five pooled headlines (H1, H2a, H2b, H4, H6) the interaction p-value is reported unadjusted, enters no BH family, and sets no label.
- **Interaction model:** the pooled model plus one product term, trait × multi_live, for the trait under test (for H7a, late over 3 s × multi_live in the H7a model; for H7b, late over 5 s × multi_live; for H7c-slow, slow × multi_live; for H7c-fast, fast × multi_live). The test is the two-sided p-value of the product term, CR1 by channel, in the cohort A holdout.
- **Estimands.** The cohort A headline is the trait's link with lifetime views at the pass, against the same creator's other videos. Cohort B tests the same trait on a different outcome: growth from Hour 2 to Day 7. A cohort B sign check asks whether the direction also holds in the first week of new uploads. It does not estimate the headline number. The pilot outcomes set no verdict; the pilot only chose the hypotheses.
- **Cohort B model:** outcome `res_h2_d7` (`code/outcomes.py`): ln(1 + Day-7 views) minus an out-of-fold ridge prediction from ln(1 + Hour-2 views), Hour-2 age, ln(Hour-2 age), and Day-7 age. 5 outer folds by channel; the ridge alpha comes from 4 inner folds by channel over 1, 3, 10, 30, 100, 300, 1,000. A video needs both readings. Hour-2 age is `h2_effective_age` (2 h or more), so the 0.5 h floor of ln(Hour-2 age) in `res_h2_d7` never binds. **Ridge sample:** the ridge runs once, on every cohort B row with both readings (paid rows included), before any stratum, `prepare` drop, or paid drop. Each video gets one residual, and every cohort B model (strata, R-paid) selects its rows from these residuals. The same trait set and controls (minus the age spline and month FE), publish-day FE, and channel FE. Each hypothesis uses the same stratum as its headline. All cohort B channels count, because no one has seen these uploads.
- **Secondary A outcome:** `rel_d7` (`code/outcomes.py`). Day-7 views come from the daily snapshot row with `snapshot_date` equal to the UTC publish date plus 7 days, at an age of 168 h. The schema forbids `VideoSnapshot.created_at` as a reading time, so the hour of the reading is unknown, and the true age is 144–192 h. The error does not depend on the opening. The baseline is the median `prior_vpd` of the same channel's long-form videos (over 180 s, `latest_views` over 0) published in the 365 days before (`baseline_vpds`: strictly earlier than the target, the target itself and duplicate rows removed), with 3 or more needed. The baseline needs no transcript, so the 500-view transcript rule does not select it. Same model without the age spline. Reported for the holdout and for all channels. It controls for channel growth because the baseline trails the video.
- **Cohort C:** per-trait median `organic_retention_30s` (the latest row per video with a non-NULL value) with and without the trait, and the count of videos. No test.
- **H8 (descriptive):** on cohort A holdout channels, pooled stratum, outcome `ln(1 + views)`:
  1. `within_r2`: the within-channel partial R² of the trait set (the main-model traits plus `cos_title_h15`), 1 − RSS(controls + traits) / RSS(controls), both after the fixed effects, on the same rows.
  2. `pairwise_accuracy`: the outcome is the residual after the controls and fixed effects (no traits). Over every pair of videos of the same channel with different residuals, the share that the score orders the same way; a score tie counts 0.5; pairs pool over channels. Two scores: the joint model (the main-model traits plus `cos_title_h15`, coefficients fitted on the non-holdout channels) and `cos_title_h15` alone. 0.5 is chance.
  No paid model and no LLM judge runs.

## Equivalence tests (H2b, H6)

- **Bounds:** β between ln(0.95) and ln(1.05) (`tost_p` in `code/model.py` m-9).
- **p-value:** the TOST p-value, the larger of the two one-sided p-values against the bounds. This p-value enters the BH family.
- The 90% CI is inside the bounds exactly when the TOST p-value is under 0.05.
- **Attenuation:** detector errors pull an estimate toward zero, which makes equivalence easier. The you-token precision is 91.3%, so a true effect of about 5.5% can show as 5%. The precision figures come from one labeler who counted borderline items as hits, so they are upper bounds. The audit measured misses only for org_voice; step 1b measures them for the other detectors. The channel FE keeps only the within-channel variation of a trait, and detector errors do not cancel within a channel, so the attenuation after the FE is larger than the pooled precision shows. Step 2 prints the within-channel variance share of each trait (`within_share`; no outcome), and the note gives the reliability after the FE (`within_reliability`: 1 − (1 − pooled reliability) / within share). **Pooled reliability inputs (locked):** H6 uses the you-token precision, 0.913. H2b uses 1.0, because the title overlap is computed exactly from the caption text and has no detector error; caption errors are a stated limit. The step 1b miss rates are for the five detectors of the other hypotheses and do not enter these two numbers. For H2b and H6 the report gives, next to the verdict, the smallest true effect that can show as 5% at that reliability (5% divided by the reliability). The report states this next to every H2b and H6 verdict.

## Order of work in Phase 3

1. Extract features for all cohorts (`code/cohorts.ts --write` after the transcript cutoff, `code/extract.ts`, `code/run_features.py`, then `code/run_embed.py`), then the outcomes by ID (`code/readings.ts` at `VIEWS_PASS` and `B_PULL`). Check the manifest hashes and assert zero overlap with the pilot and audit2 IDs.
   - **1b. Miss audit (text only):** for each detector (greeting, earned_proof, org_voice, meta_opener, concrete_number), hand-label 150 random non-hits from the non-holdout 80% of cohort A, with the codebook (`audit/codebook.md`, "Miss audit": `MISS` or `NONE`, a borderline item counts as `MISS`). Report the miss rate with a 95% Wilson interval (`wilson`). It changes no verdict; it sizes the attenuation note.
   - **1c. Dose gate for H6 (text only).** Hand-count the you-tokens and the words in `h30_nop` of 100 openings from the non-holdout 80% of cohort A (stratified: 50 with `you_rate` above its median, 50 at or below). True `you_rate` is the count of you-tokens that the codebook (`audit/codebook.md`, "You/your (H6)") labels TP, over the word count of `h30_nop` that the measured `you_rate` uses (`words` in `code/patterns.py`), so the gate measures the token errors only. The packet lists every `YOU_TOKEN` match of the opening, in order, with its context; the labeler labels each one TP or FP. A you-token that the codebook labels FP (for example, inside a quote or a played clip) does not count. The measured `you_rate` counts every `YOU_TOKEN`. Regress (measured − true `you_rate`) on true `you_rate` (`dose_gate`: OLS with an intercept, HC3 standard error, t-interval with n − 2 df). **Pass:** the 90% CI of the slope is inside ±0.15.
   - **Samples and labels for 1b and 1c** (`code/gate_sample.py` gs-2; `labs/.venv`): each row gets the key SHA-256 of `labs-009-gate:<step>:<stratum>:<video_id>`, and the sample is the rows with the smallest keys, so there is no random state. One labeler, as in Phase 1, applies `audit/codebook.md`: the study's lead agent, Claude Opus 5.5 (`claude-opus-5-5`). No human labels. `python code/gate_sample.py packet <features_A.jsonl> <slices_A.jsonl>` writes the packets: one file per 1b detector with the window that the detector reads (greeting: the first 25 words of `h60_nop`; meta_opener: the first 220 characters of `h60_nop`; concrete_number: `h15_det`, the first 15 s with case and punctuation kept; earned_proof and org_voice: `h60_nop`), and one 1c file in key order, so the labeler cannot see the stratum. The labeler writes one label row per item (1b: `MISS` or `NONE`; 1c: one TP or FP per token). `python code/gate_sample.py result 1b|1c ...` checks that every sampled item has exactly one valid label and writes `data/gate_1b.json` or `data/gate_1c.json` (step, labeler, `complete`, per-detector n, misses, and Wilson interval for 1b; n, slope, 90% CI, and pass flag for 1c; the labels) before `VIEWS_PASS`. `views_pass` refuses to run without both files or when their content fails `gateFileOk`. The packet shows the opening text only: no title, channel, view count, detector flag, or measured `you_rate`. **Fail:** H6 is reported, but it is not a published finding (`finalize` in `code/verdict.py` v-4 takes the gate result and adds the failed check "dose gate"). The labeler is the same as in Phase 1. Because the labeler is a model, the report states that no human checked the labels. H1 has no gate: its predictor is the BGE cosine itself, so it has no error against its own definition; caption errors are the remaining source and are stated as a limitation.
2. Fit every model on the non-holdout 80% of cohort A only. The step 2 script prints no trait coefficient, standard error, or p-value. It prints:
   - the columns that the rank rule removed in each model, and each trait that it made "Not testable";
   - the VIF of each term;
   - the row counts per cohort, stratum, and model, which must equal the extraction log after the filters;
   - the within-channel residual SD of the outcome, and from it the planning MDE for each binary trait (`mde_planning_pct`: the holdout row count in the headline stratum and the trait rate on the 80%). The planning MDE is reported only; the "underpowered" label uses the fitted SE in step 3.
   **VIF rule.** The VIF of a term is the generalized VIF, GVIF^(1/(2·df)), computed after the channel FE is removed by within-channel demeaning. A term is one block: the month FE block, the age spline block, a trait with its levels, or a single control. The limit is GVIF^(1/(2·df)) of √10 (about 3.16), which equals a VIF of 10 for a one-column term.
   - When a non-trait term is over the limit, drop the whole term with the highest value and refit. Repeat until no non-trait term is over the limit. `vif_next_drop` in `code/model.py` m-9 holds this rule and the two rules below.
   - The month FE block and the age spline both follow publish date. The age spline is never dropped, because age drives views directly (`vif_next_drop`, m-9). When it is over the limit, it stays and its value is reported, and the rule drops the other terms over the limit, highest first, so the month FE block goes when it is over the limit.
   - A trait is never dropped. A trait over the limit is reported with its value.
   - **Scope:** the rule runs once, on the pooled main model of the non-holdout 80%. A drop applies to every model (H1, H2, H5a), stratum, fork, robustness check, and cohort A2. Cohort B has no month FE or age spline, so the rule does not apply to it.
   Log each drop in Transparent Changes before step 3. No other model change is allowed after step 1.
3. Fit the models on the cohort A holdout. This gives the headline.
4. Run cohort A2, the robustness checks, and cohort B after the 21 December pull.

## Multiple comparisons

Benjamini–Hochberg FDR at q < 0.05 in three families:

1. **Headline family (12 tests):** cohort A holdout, H1, H2a, H2b, H3, H4, H5a, H5b, H6, H7a, H7b, H7c-slow, H7c-fast. H2b and H6 enter with their TOST p-values; the others with two-sided p-values.
2. **Replication family (12 tests):** the same tests in cohort B.
3. **Format family (7 tests):** the trait × multi_live interactions for H3, H5a, H5b, H7a, H7b, H7c-slow, and H7c-fast (the seven solo headlines), in the cohort A holdout.

## Decision rule for each hypothesis

Directional hypotheses (H1, H2a, H3, H4, H5a, H5b, H7a, H7b, H7c-slow, H7c-fast):

The **headline passes** when headline q < 0.05, the sign is the predicted sign, and the effect is at least as large as the practical bar.

Apply the rows in order. The first row that matches gives the verdict.

| Order | Verdict | Rule |
|---|---|---|
| 1 | Not testable | fewer than `MIN_INFORMATIVE_CHANNELS` informative channels in the headline sample |
| 2 | Reversed | headline q < 0.05 with the opposite sign |
| 3 | Not supported | headline q ≥ 0.05 |
| 4 | Real but small | headline q < 0.05, the predicted sign, the effect below the practical bar |
| 5 | Confirmed, not replicated | the headline passes, and cohort B cannot count: the trait has the "selection risk" label, or cohort B is "Not testable" for it |
| 6 | Holds in history only | the headline passes, and the cohort B estimate has the opposite sign with a 95% CI that excludes 0 |
| 7 | Confirmed, not replicated | the headline passes, and the cohort B point estimate has the opposite sign with a 95% CI that includes 0 |
| 8 | Confirmed and replicated | the headline passes, and cohort B has the same sign with replication q < 0.05 |
| 9 | Confirmed | the headline passes, and the cohort B point estimate has the same sign |

Cohort B removes Hour-2 views. If the opening also moves Hour-2 views, this pulls the cohort B estimate toward zero. So only a clear opposite sign (CI excludes 0) demotes a result to "Holds in history only".

"Confirmed, not replicated" can be published (see Validation threshold). The report states why cohort B could not count.

Equivalence hypotheses (H2b, H6):

Apply the rows in order. The first row that matches gives the verdict.

| Order | Verdict | Rule |
|---|---|---|
| 1 | Not testable | fewer than `MIN_INFORMATIVE_CHANNELS` informative channels in the headline sample |
| 2 | Effect found | headline TOST q ≥ 0.05, the 95% CI excludes 0, and the point estimate is outside ±5% |
| 3 | Null confirmed, not replicated | headline TOST q < 0.05, and cohort B cannot count ("selection risk" or cohort B "Not testable") |
| 4 | Null confirmed and replicated | headline TOST q < 0.05, and the cohort B TOST q < 0.05 (replication family) |
| 5 | Null confirmed | headline TOST q < 0.05, and the cohort B point estimate is inside ±5% |
| 6 | Inconclusive | every other result |

**Format labels** (no verdict changes):

- **"Differs by format":** the format-family interaction q < 0.05. The report gives the solo and multi_live estimates side by side.
- **"Comes from format mix":** for a solo-headline hypothesis, the solo verdict is "Not supported", the pooled estimate has the predicted sign with an unadjusted p < 0.05, and the interaction q < 0.05.

**The non-holdout 80% estimate** is a reported check. A disagreement with the holdout (opposite sign, or no CI overlap) is reported next to the verdict and changes nothing.

**Cohort B population.** Cohort B holds the channels with 2 or more eligible uploads in one week, so it leans to frequent uploaders. Cohort A holds channels with 2 or more videos in about 10 months. A difference between the cohorts can come from this.

**Cohort B power.** Cohort B has about 20,600 videos on 4,173 channels (about 5 per channel). From the pilot `res_h2_d7` (within-channel SD 0.64, 2,617 videos), the minimum detectable effect at 80% power is about 3% for a trait in 45% of videos, 4% at 20%, 6% at 7%, and 8% at 3.5%. This ignores clustering. The pilot outcome also used view floors (Hour-2 views of 50 or more, latest views of 1,000 or more; `code/outcomes.py`), and cohort B has none, so its SD is likely larger and these detectable effects are lower bounds. A cohort B sign that disagrees on a rare trait is weak evidence, so the sign rule is the only cohort B condition for "Confirmed".

## Practical-significance threshold

An effect is meaningful only if the headline is at least **5%** (binary traits: present against absent) or at least **5% per 1 SD** (H1, H6).

For H1 and H6 the SD is pooled across channels, and one creator's videos move less than that (the within-channel SD; see Standardization). A 1 SD change within one creator is rare, so the per-SD bar is easier to pass than the binary bar. The report gives each H1 and H6 estimate also per within-channel SD.

**Headline power.** Step 2 computes the within-channel residual SD on the non-holdout 80% and reports the minimum detectable effect for each trait in its headline stratum of the holdout (about 100,000 videos pooled before filters). The Phase 2 estimate used a pilot outcome that differs from the cohort A outcome, so it is not reported as the study's power. The minimum detectable effect is `mde_pct(SE)` in `code/model.py`: 100 · (exp(2.80 · SE) − 1), with SE the clustered standard error of the trait in its fitted headline model (80% power, two-sided 5%). If it is over 5%, a "Not supported" verdict is reported as "underpowered", and a passing directional verdict ("Confirmed and replicated", "Confirmed", "Confirmed, not replicated"), "Real but small", or "Holds in history only" carries the label "low power: the estimate may be too large" (a significant estimate from a low-power test tends to overstate the effect). A null verdict gets no such label: its 90% CI is inside the bounds (`LOW_POWER_VERDICTS` in `code/verdict.py` v-4). org_voice (3.5% of videos, solo stratum only) is the most likely case. Step 2 reports a planning MDE from the residual SD (see Order of work); no verdict uses it.

## Outlier handling

No video is dropped for its views. The robustness checks include a winsorized and a robust-regression version.

## Sample conditioning

**Conditioning variable:** a stored transcript. Coverage of eligible long-form tech videos (all durations):

| Year | 500+ views | Under 500 views |
|---|---|---|
| 2022 | 79% | 9% |
| 2025 | 84% | 19% |
| 2026 | 84% | 61% |

**It is outcome-correlated.** The mechanisms:

- **2022–2025:** the transcript fetcher skips videos older than 365 days with under 500 views at fetch time. A creator's weak videos from these years are mostly missing. This truncates the outcome from below.
- **2026, by fetcher status** (count-only query `transcript_gap`, 13 December 2026; 2026 cohort A window, all durations, about 326,000 videos with no transcript):

  | Status | Videos | Cause |
  |---|---|---|
  | pending | 170,000 | in the fetch queue (see Transcript queue order) |
  | held | 102,000 | over 20 minutes; the fetcher cap was 20 minutes until 11 December 2026 |
  | unavailable, no captions | 46,000 | YouTube has no captions for the video |
  | other (failed, no reason given, no corpus row) | 8,000 | fetch errors |

  The duration cap explains most of the 2026 gap, so `MAX_DURATION_SEC` limits every cohort to 20 minutes or less.
- **2026, 20 minutes or less** (`coverage_le20`): coverage is 86% at 500+ views (159,956 of 185,776) and 77% under 500 views (333,741 of 431,188). The rest is the queue backlog and videos with no captions.
- **Transcript queue order:** the fetcher runs a priority lane before the corpus lanes, and the priority lane favors videos with more views [internal detail removed]. So within a channel with a backlog, the high-view videos get a transcript first, and the missing videos lean to low views. In cohort A, 228,806 rows came through the priority lane, 244,658 through the corpus lanes, and 21,457 have no lane (count-only query, 14 December 2026). A trait that is more common in high-view videos can then look stronger or weaker; the direction depends on the trait. The coverage fork (R-cover) removes this route: on channels with 90% or more coverage, the queue order selects almost no video.

The floor fork and the coverage fork test whether the missing videos shape the result. They do not prove the direction of the bias. A floor on the outcome also pulls estimates toward zero by itself, so the floor fork can fail on the size of an effect with no selection bias. Its size test therefore only labels the result.

**Coverage by channel** (2026, 20 minutes or less, counts only, 13 December 2026; the R-cover file of 14 December has 28,726 channels at 90% or more):

| Channel coverage | Channels | Videos | With a transcript |
|---|---|---|---|
| 90% or more | 28,407 | 440,969 | 436,324 |
| 70–90% | 2,254 | 40,606 | 33,341 |
| 50–70% | 1,865 | 22,343 | 13,297 |
| under 50% | 7,451 | 113,046 | 10,735 |

Channels with 90% or more coverage hold 88% of the cohort A transcripts. On these channels a missing transcript cannot select many videos, so the coverage fork selects on the channel (absorbed by the channel FE) and never on the outcome.

**Locked forks (confirmatory robustness, with pass/fail rules):**

1. **Floor fork:** refit the cohort A headline on videos with 500 or more views.
   - **Fail (blocks publication):** the check fails (see Result of a check: the sign flips and the fork's 95% CI excludes 0). A flip within noise gives the label "not confirmed in R-floor".
   - **Label only:** the floor-fork point estimate is outside the headline 95% CI. The verdict then carries the label "sensitive to transcript selection". This label applies to the directional hypotheses only; H2b and H6 use the equivalence rule (pass, fail, or unconfirmed), which has no size label.
2. **Coverage fork:** refit the cohort A headline on channels where 90% or more of the videos that pass every other eligibility rule (all but the transcript rules) have a stored transcript. Coverage is computed per channel over cohort A, with no outcome: `COVERAGE` in `code/cohorts.ts` (n = videos that pass every rule except the transcript rules and the caption checks; k = those with a transcript row under the cohort A rule; keep k ≥ 0.9 n).
   - **Fail (blocks publication):** the check fails, by the same rule.
   - **Label only:** the point estimate is outside the headline 95% CI; the same label as above.
3. **A2 against A:** compare cohort A2 with the floor-fork cohort A estimate (`a2_against_a` in `code/verdict.py`).
   - **Pass:** the same sign and overlapping 95% CIs. The report says "stable across years".
   - **Fail:** the report says "differs across years". This fork labels the result and blocks nothing, because A2 is a different period.

**Cohort B Hour-2 conditioning.** Cohort B needs an Hour-2 reading. The readings come from the view-reading table. Three writers matter:

- The hourly feed poll stores a reading only when the view count differs from the last stored reading. So a later feed reading exists only when the views moved, and its presence depends on the outcome. The first reading of a video is always stored, because no earlier reading exists.
- A daily age reader stores one reading per video per UTC day, with no condition.
- A third reader stores a reading with no view condition. The feed poll also skips some channels that other readers cover. Both rules work per channel, so the presence rule still depends on find time only.

So presence uses the first reading only: a video has an Hour-2 reading when the corpus first read it at or before 6 h after publish. That depends on the find time, not on the views. The value is the latest reading at or before T = max(publish + 2 h, first reading time). Because the feed stores only changes, this is the view count at the last poll before T (up to 60 minutes earlier), and its age is max(2 h, first reading age) (`h2_effective_age`), not the age of the stored row. On 14 December (count-only, reading times only), 23,877 of 28,140 cohort B videos (85%, 70–94% per publish day) met the presence rule; the median age of the stored row was 1.1 h (10th to 90th percentile 0.4–2.2 h). `res_h2_d7` controls for the age of the value. The Day-7 reading needs a reading 156–204 h after publish; the daily age reading falls in that 48 h window with no condition.

Find lag depends on the channel's poll schedule and on the publish hour. The poll interval also changes within a channel: 60 minutes within 7 days of the channel's last upload, 180 minutes within 30 days, and 720 minutes after that. So an upload after a long gap is found later and can miss the 6 h presence rule. The channel FE absorbs the channel part; the publish hour and the gap can differ within a channel. We assume that a missing reading is unrelated to the opening. Phase 3 checks this with no outcome: for each trait, `smd_within` in `code/model.py` with the `h2_presence_B` input (`code/readings.ts`). It uses channels with at least one upload in each group, demeans the trait by channel, and divides the difference in means by the pooled SD of the demeaned trait. A multi-level trait gets one value per tested level; a scalar enters as is.

- **Rows (locked):** for each hypothesis, the cohort B feature rows of that hypothesis's headline stratum (solo or pooled), with the paid rows dropped, before any `prepare` drop, and with and without an Hour-2 reading. The trait enters as in that hypothesis's model: the standardized value for H1 and H6, each tested level for a multi-level trait, the indicator for a binary trait. So one trait can get a different |SMD| for two hypotheses, and each hypothesis uses its own.
- **Fail:** an absolute standardized difference (|SMD|) over 0.1 for a trait. That trait's cohort B result carries the label "selection risk", and its cohort B sign does not count toward "Confirmed". The test stays in the replication BH family (only "Not testable" leaves a family), and the report gives its q.

## Planned robustness checks (Phase 3)

**Required checks.** A finding must pass every check that applies to it: ten for H3 and H5b, nine for the others (see Validation threshold; `required_checks` in `code/verdict.py`).

**Result of a check** (`code/verdict.py` v-5; the study owner's decision, 14 December 2026). A check blocks publication only on a clear disagreement, because a check on a smaller sample can flip by noise alone.

- **Directional** (`directional_check`, each check except R-three gives one estimate): **fail** (blocks) when the sign flips and the check's own 95% CI excludes 0; **unconfirmed** (label "not confirmed in <check>", no block) when the sign flips and the CI includes 0; **shifted** (label "sensitive to transcript selection" for R-floor and R-cover, "sensitive to <check>" for the others, no block) when the sign holds and the estimate is outside the headline 95% CI; else **pass**.
- **Equivalence** (`equivalence_check`): **pass** when the 90% CI is inside the bounds; **fail** when the check shows an effect (its 95% CI excludes 0 and the effect is over 5%, the "Effect found" rule); else **unconfirmed** (the CI is too wide).
- **R-three** (`r_three_directional`, `r_three_equivalence`): the same rules over the OLS, Huber (`huber_ci`), and winsorized estimates. Each of the three gets `directional_check` against the headline 95% CI, or `equivalence_check` (for equivalence: its 90% CI inside the bounds to pass). The worst of the three results is the R-three result. Directional order: fail, unconfirmed, shifted (label "sensitive to R-three"), pass. Equivalence order: fail, unconfirmed, pass. In v-4 the directional code did not compare with the headline CI; v-5 does.

The report gives each check estimate and CI next to the headline. "The sign holds" below means this rule.

**Power of the checks.** The report gives the MDE of each check fit. For an effect at the headline MDE, a check with twice the headline standard error flips sign by noise in about 8% of fits, which is why only a clear reversal blocks.


- [ ] **R-paid:** the headline model with the paid-label rows kept. The paid label depends on views, so dropping these rows can select on the outcome. The sign holds.

- [ ] **R-large:** the headline model on the large channels only: the channels of the headline estimation sample whose `Channel.total_subscribers`, read at `VIEWS_PASS`, is at or above the 75th percentile of the channel values (`large_channels` in `code/model.py`, one value per channel). The subscriber count is a channel measure, not the video's own views. Reason: the pilot that chose the hypotheses used videos with 1,000 or more views, and 68% of the headline sample has under 500. A finding must also hold on the larger channels (the study owner, 14 December 2026). The sign holds.
- [ ] **R-floor:** the floor fork above (the check rule).
- [ ] **R-cover:** the coverage fork above (the check rule).
- [ ] **R-three:** OLS, Huber regression (c = 1.345), and the outcome winsorized at the 1st and 99th percentiles. The check rule for R-three applies (`r_three_directional`, `r_three_equivalence`). Huber runs by IRLS on the absorbed data (`huber_sign`), and its CI is `huber_ci`. The winsorizing percentiles come from the estimation sample, before the fixed effects are absorbed (`winsorize`).
- [ ] **R-topic:** the headline model plus the first 20 principal components of the title vector (`title_vectors` in `code/embed.py`). The PCA (`fit_pca` in `code/model.py`) uses one row per non-holdout cohort A video in the pooled estimation sample, centered on their mean and not scaled; `apply_pca` scores the holdout. Channel FE removes the creator's usual topic, not a change of topic or video type (review, tutorial, news) from video to video. The sign holds.
- [ ] **R-date:** the headline model without the rows that `date_approx` or `date_approx_week` marks (estimated publish dates; see Estimated publish dates). The sign holds.
- [ ] **R-title (H3 and H5b only):** the headline on the title-only format stratum (`format_stratum_title_only`). Rule f3 reads opening text, and one of its cues also matches the greeting and org-voice detectors, so the f3 solo stratum can drop trait videos by rule. The sign holds.
- [ ] **R-trend:** channel FE plus a channel-specific linear trend in publish date, on channels with 3 or more videos (`prepare` with `MIN_VIDEOS_TREND`). This removes channel growth or decline over the 10-month window. The sign holds.
- [ ] **R-top:** exclude the top 1% of channels by row count in the headline estimation sample (`top_channels` in `code/model.py`: the ceiling of 1% of the channels, ties by channel ID). The sign holds.

**Reported checks** (no veto):

- [ ] A2 against A.
- [ ] **R-expansion:** the headline model without the channels that the expansion gate accepted on 8 December 2026 (the gate snapshot `data/cohort_gates.jsonl`). In cohort A these are 590 channels and 21,182 videos (4.3%) (count-only query, 14 December 2026). Other Hitfactor evaluations exclude them. The report gives the share of headline channels by gate config.
- [ ] `MIN_AGE_DAYS` = 90.
- [ ] Channel tiers: quartiles over channels of the channel's row count in the headline estimation sample (`quartile_tiers` in `code/model.py` m-9: numpy "linear" cuts over channels, a tie at a cut goes to the higher tier). The headline model is refit in each tier. The report states whether the direction holds in at least 3 of 4.
- [ ] Audience size: quartiles (`quartile_tiers`) of `Channel.total_subscribers` read at `VIEWS_PASS` (a channel measure, not the video's own views; present for all 34,728 cohort A channels on 13 December; the cohort A file has 34,925 channels, and the report counts any channel with no value). The report states whether the direction holds in at least 3 of 4 quartiles. The top quartile is the required check R-large.
- [ ] Reading age, A and A2: the weekly reader re-reads a video older than 35 days only when it has 10,000 or more views, is in a transcript cluster, or waits for a channel check, and other readers have their own rules. So the reading time can depend on views, and the age spline uses it (the 30-day drop uses the pass time, o-5). The daily age reader does not set the stored view count [internal detail removed]. In cohort A (count-only, 14 December), 76,430 of 89,385 October uploads and 2 of 55,818 November uploads were last read more than 42 days after publish. The report gives the distribution of `VIEWS_PASS` − `latest_views_at` for cohort A by the 10,000-view line and for A2 by the 500-view line, and the share of each cohort read in the 7 days before `VIEWS_PASS`.
- [ ] Each trait alone, against the joint model.
- [ ] The non-holdout 80% estimate, against the holdout.
- [ ] Secondary `rel_d7` outcome.
- [ ] Cohort B with holdout channels only.
- **Cohort B transcript coverage (a stated limit, not a check):** cohort B holds only videos with a transcript by `B_TRANSCRIPT_CUTOFF`, and no frozen query counts the cohort B videos without one. R-floor and R-cover refit cohort A only. The report states that cohort B has no transcript-selection check.
- [ ] Title-only format stratum (`format_stratum_title_only`): rule f3 without the opening-text cues, which overlap greetings. Applies to the solo headlines H5a, H7a, H7b, and H7c (for H3 and H5b it is the required check R-title).
- [ ] H6 with the 1-token flag (`you_your`) in place of `you_rate`.
- [ ] **H1 and H6 curves** (the protocol's all-bin curve and non-linearity check): the mean outcome residual (after the full model without the scalar) by decile of `cos_title_h15` and of `you_rate`, and a Wald test of the extra columns when the linear term becomes `ns_basis(x, df = 3)`. A non-linearity p < 0.05 is reported next to the verdict.
- [ ] **R-long:** the headline model on videos of 20 to 120 minutes with a transcript (the A_long cohort file, rows kept by `long_mask`: 7,200 s or less). These were fetched under a different rule, so the check describes and never blocks.

## Validation threshold to publish a finding

A hypothesis is a published finding only if it is "Confirmed and replicated", "Confirmed", "Confirmed, not replicated", "Null confirmed and replicated", "Null confirmed", or "Null confirmed, not replicated", and it passes every required check that applies to it:

- **Directional:** no check fails (see Result of a check) under R-floor, R-cover, R-three, R-trend, R-top, R-topic, R-date, R-paid, R-large, and (H3 and H5b only) R-title.
- **Equivalence:** no check fails under R-floor, R-cover, R-three, R-trend, R-top, R-topic, R-date, R-paid, and R-large.
- **An unconfirmed or shifted check** does not block. The finding carries its label.
- **A required check that is "Not testable"** in its own fit (fewer than `MIN_INFORMATIVE_CHANNELS` informative channels, or the rank rule removed the trait) does not block publication. The finding carries the label "not fully checked: <check>", and the report gives the reason. A failed check blocks publication. `finalize` in `code/verdict.py` applies these rules.

Every other verdict is published as what it is, with the checks that failed.

## Format stratum limitation

The solo stratum is not pure. In the round-3 format audit, 46 of 50 videos classed solo were solo (NPV 92.0%, 95% CI 81.2–96.9%). About 8% of the solo stratum is multi_live. The solo headlines therefore keep some format mix. The title-only stratum check and the trait × multi_live interaction show how much the mix matters.

## Statistical stance

With hundreds of thousands of videos, p-values are near zero for almost any effect. The report leads with effect sizes, channel-clustered CIs, and the practical bar. All findings are correlational. Nothing was randomized.

## Exploratory (not confirmatory)

- Singular "I/me/my" rate, and action-backed "I built/tested" (brief H5 side claims).
- `cos_title_h30`, `cos_title_h60`, and the front-load delta.
- The hook-to-body pace ratio.
- Interactions other than the format family.
- Cohort C relationships.

The report labels all of these exploratory.

## Data release plan

- **What we release:** aggregates only (`aggregates/`): coefficients, CIs, counts, and binned medians. No video or channel IDs and no row-level data.
- [ ] Review the data release against the current YouTube API terms before the publish step.

## Transparent Changes (post-registration deviations)

**R1, 13 December 2026, before any confirmatory query or model run.** A cold review (three reviewers, lenses: assumptions, codebase, readiness) found gaps that forced analyst choices. The changes:

1. **Frozen code in git.** The locked feature and outcome definitions were outside git. They are now in `code/slices.ts`, `code/features.py`, and `code/outcomes.py`. The ID lists get locked SHA-256 hashes. Reason: the first commit froze none of them.
2. **Slicer s2.** Speech start skips segments that hold only a tag such as `[Music]`. Pace uses the uncapped word count. Reason: the pilot's 110-word cap put fast speakers in the reference bin, and a `[Music]` segment counted as speech. The text windows are unchanged (400 of 400 identical).
3. **No view floors; `ln(1 + views)`.** Reason: the pilot `res_h2_d7` had three view floors that the plan did not state, and ln(0) is undefined.
4. **Audit2 exclusion is all 5,999 IDs**, not the 4,799 non-holdout IDs. Reason: the slice file holds the holdout rows too.
5. **H7c splits into H7c-slow and H7c-fast**, with one verdict each.
6. **Equivalence tests defined** (TOST p-value in the BH family; "Effect found" and "Inconclusive" verdicts). Reason: H2b and H6 had no p-value and no verdict when the CI crossed ±5%.
7. **H6 uses `you_rate`** (the pilot measure, per 1 SD); the flag becomes a robustness check. An attenuation note goes with H2b and H6.
8. **New verdicts:** "Confirmed and replicated" (uses the replication q-values), "Real but small", "underpowered". Cohort B power is stated.
9. **Pass/fail rules for the forks and four required checks** (R-floor, R-three, R-trend, R-top). Reason: "a large move" had no number, and "any 2 of 9 checks" let the analyst choose.
10. **R-trend added.** Reason: channel FE assumes a constant channel level over 10 months (A) and 4 years (A2); channel growth together with a style change can look like a trait effect.
11. **Sample conditioning corrected.** The 365-day rule cannot cause the 2026 gap; its cause and direction are unknown.
12. **Step 2 prints no trait coefficients**, and the VIF action and the count check are defined.
13. **Power.** The Phase 2 MDE figure (SD 0.74) had no recorded source. Step 2 recomputes the MDE on the non-holdout 80%.
14. **Small fixes:** `B_PULL` is a Monday; CR1 is stated with its reason; the BGE revision is named; the `rel_d7` source table and the cohort C column are named; the Hour-2 slot rule is stated; the title-only stratum check is added; the missing-title-overlap rule is stated; `has_punctuation` matches the code (period, question mark, or exclamation mark); the prior-exposure text states what the pilot touched in the holdout channels.

**R2, 13 December 2026, before any confirmatory query or model run.** A second cold review (three new reviewers, the same lenses) found more gaps. The changes:

1. **Scope: 20 minutes or less.** A count by fetcher status showed that most of the 2026 transcript gap is videos over 20 minutes, which the fetcher skipped until 11 December 2026. Every cohort now has `MAX_DURATION_SEC`; R-long reports the longer videos. Cohort A is about 490,000 videos, not 600,000.
2. **Coverage fork (R-cover) added as a required check.** It selects channels by transcript coverage, not by views. Reason: the floor fork truncates the outcome and cannot separate selection from attenuation. The floor fork's size test now only labels the result; a sign flip still blocks.
3. **Untimed transcripts are dropped and counted.** 0 of 1,000 sampled transcripts were untimed.
4. **Frozen code extended:** the segment parser (1,000 of 1,000 identical to the pilot), the H1 embedding code with the pinned revision and the pilot title input (`code/embed.py`), the exported `ELIGIBLE` filter, the `rel_d7` baseline, and a `FORMAT_VERSION` constant.
5. **Cohort A Day-7 reading** uses `VideoSnapshot.snapshot_date`, because the schema forbids `created_at` as a reading time. The `rel_d7` baseline needs no transcript.
6. **Locked dates:** `TRANSCRIPT_CUTOFF` and `VIEWS_PASS`. Reason: the run date changed the sample.
7. **`you_rate` is 0 with no words** in the first 30 s. Reason: it is in every model, and a missing value would drop the late-start videos.
8. **VIF rule defined:** generalized VIF per term after within-channel demeaning, whole-term drops, the month FE block first, a stop rule.
9. **New verdicts and labels:** "Not testable" (`MIN_INFORMATIVE_CHANNELS`), "Confirmed, not replicated" (selection risk or no cohort B test), a definition of "the headline passes", "Differs by format", and a defined "Comes from format mix". The interaction model is stated. The format family has 7 tests (H7c-slow added).
10. **Estimands stated:** cohort A is lifetime views; cohort B checks direction on first-week growth.
11. **R-topic added** (reported): title-embedding principal components as a video-level topic control.
12. **Small fixes:** A2 uses holdout channels and the headline strata; `MIN_VIDEOS_PER_CHANNEL` applies per estimation sample; the pace span edge at 3 s matches in the slicer and the feature code; the channel-format column and the non-NULL retention row are named; a holdout and non-holdout disagreement changes nothing.

**Contested in R2:** "the holdout drops 80% of the data for no protection". The protocol requires a locked holdout for the headline (`labs/protocol/00-pipeline.md`), and step 2 makes model choices on the 80% (VIF drops). The holdout has about 100,000 videos, and step 2 reports its minimum detectable effects.

**R3, 13 December 2026, before any confirmatory query or model run.** A third cold review (three new reviewers, the same lenses). The changes:

1. **Cohort B transcript cutoff** (`B_TRANSCRIPT_CUTOFF`, at `B_PULL`) and the cohort B source table. Reason: the eligibility list and the constants table disagreed.
2. **Estimator frozen in code** (`code/model.py` m-1, checked against statsmodels in `code/check_model.py`): fixed-effect absorption, CR1 with its K, spline knots, `age_days`, Huber and winsorizing method, GVIF, Wald, TOST, BH, MDE, and standardization.
3. **One transcript row per video** (earliest before the cutoff) and a unique-ID assertion. NULL `latest_views` is dropped and counted.
4. **Caption-language rule** (`isEnglishCaption` in `code/slices.ts`).
5. **VIF rule scope:** it runs once on the non-holdout pooled main model, and a drop applies everywhere.
6. **"Not testable"** defined for multi-level traits; a not-testable test leaves its BH family.
7. **MDE formula:** 2.80 times the fitted clustered SE.
8. **Cohort B demotes only on a clear opposite sign** (95% CI excludes 0). Reason: removing Hour-2 views can pull the cohort B estimate toward zero when the opening also moves Hour-2 views. A weak opposite sign gives "Confirmed, not replicated". "Null confirmed" needs the cohort B point estimate inside ±5%; a new "Null confirmed and replicated" uses the cohort B TOST q-value.
9. **R-topic becomes a required check.** Reason: channel FE does not remove video type within a channel.
10. **H1 and H6 curves and a non-linearity test** (protocol requirement).
11. **Headline scale stated:** the percent difference in 1 + views, with the share under 20 views reported.
12. **Small fixes:** the you-token list is named as v4 (the pilot list plus two tokens); the `rel_d7` clamps are stated; a title limitation is stated; the design-spec control list matches this file.

**Contested in R3:**

- "The holdout costs 80% of the sample for no protection" (second time). The study owner decided on 13 December 2026 to keep the holdout headline, as the protocol requires.
- "Four headline tests use unaudited caption timing, and the pilot gave no result for H7a or H7c-fast." The hypotheses come from the brief, not from the pilot, so they need no pilot result. The timing limitation is stated next to every H7 result.

**R4, 13 December 2026, before any confirmatory query or model run.** A fourth cold review (three new reviewers, the same lenses). Count-only queries `r4_checks` and `cohorts.ts --count` gave the new numbers. The changes:

1. **Scalar informative channels fixed** (`informative_channels_scalar`). Reason: the m-1 scalar path counted almost no channels, so H1 and H6 would have been "Not testable". `check_model.py` now tests the counts.
2. **Structural drops** (`prune_constant`). Reason: `multi_live` is constant inside a stratum, and `fit()` stops on a constant column.
3. **Decision tables ordered,** so each case has one verdict; a new "Null confirmed, not replicated" for H2b and H6 when cohort B cannot count. The R3 edit had also split the directional table; it is whole again.
4. **R-top, R-topic, and R-three fully defined** (`top_channels`, `fit_pca`, `apply_pca`; `title_vectors` in `code/embed.py` e-2); the winsorized estimate now enters the equivalence rule.
5. **One MDE for the verdict** (the fitted SE); the step 2 planning MDE has a formula and sets nothing.
6. **Frozen cohort queries** (`code/cohorts.ts` c-1). Reason: the cited `fresh_presence` query had a different window. The transcript row must have a stored file. Phase 3 records a SHA-256 of each transcript JSON.
7. **H7a follows the brief:** speech start over 3 s against 3 s or less, in its own model. Reason: the R3 version tested a 3–5 s band (about 3% of videos) that the brief does not state. H7b is unchanged.
8. **Estimated publish dates** (`date_approx`, 23% of cohort A) and the required check R-date.
9. **R-title is required for H3 and H5b.** Reason: rule f3 reads the same opening words as these detectors.
10. **Miss audit (step 1b)** for five detectors, and the precision figures are called upper bounds.
11. **Reported checks added:** audience size by subscriber quartile, and the A2 reading age.
12. **Small fixes:** the retitle rate (0.6%) is stated; the CR1 factor text matches the code; cohort C [internal detail removed]; the prior-exposure text says that the pilot produced the effects and the brief states the hypotheses.

**Contested in R4:** "H7c-fast predicts fewer views, but the brief's fast-pace evidence is 30-second retention." The brief states an inverted-U "sweet spot" for performance, and views are this study's outcome. H7c-fast tests that claim in views. The report gives the cohort C retention medians next to it.

**R5, 13–14 December 2026, before any confirmatory query or model run.** A fifth cold review (three new reviewers, the same lenses; the study owner approved rounds 5 and 6). Count-only queries (`cohorts.ts --checks`) gave the new numbers. The changes:

1. **Paid, deleted, and private videos excluded** (`NOT_EXCLUDED`, `code/cohorts.ts` c-2). Reason: paid views are not the outcome, company launch videos get more paid promotion, and a deleted video keeps a stale reading. Cohort A loses 4,554 rows (to 489,052). The unlabeled share and the fetcher's paid-video skip are stated.
2. **Frozen outcome reads** (`code/readings.ts` r-1). Reason: no frozen SQL selected the `VIEWS_PASS` and cohort B readings. Each pass refuses to run before its date. Every time after publish counts from `Video.published_at`.
3. **Rank rule** (`prune_design`, `code/model.py` m-2). Reason: step 2 printed rank with no action, and `fit()` stops on a rank-deficient design.
4. **Cohort B selection measure defined** (`smd_within`), and the cause of missing Hour-2 readings corrected: find lag and publish hour, not the hourly scheduler.
5. **H8 metrics defined** (`within_r2`, `pairwise_accuracy`).
6. **R-cover channel coverage frozen** (`COVERAGE`), and an R-long cohort query (`A_long`).
7. **`date_approx` also flags the year form** (n × 365 days), which affects cohort A2 (27%).
8. **Time keys frozen** (`utc_month`, `utc_day`, `trend_days`).
9. **Dose gate for H6** (step 1c), as `labs/protocol/03-preregistration.md` requires for a continuous predictor.
10. **Pooled-headline interactions** are reported unadjusted and set no label.
11. **Audience size:** the top subscriber-quartile estimate is shown next to every "Not supported" verdict.
12. **Small fixes:** the retitle rate is a lower bound (7% coverage); the transcript hash input is named; cohort C is not unseen data; `cohorts.ts --write` refuses to run before the transcript cutoff; version constants moved (c-2, m-2, e-2 docstring). The R3 contest text said that the pilot gave no H7a result; the brief gives a pilot estimate for over 3 s (−24.4%). The R3 decision stands, because the R4 H7a follows the brief.

**Contested in R5:** "Pooled fixed-effect OLS weights large channels more; the protocol prefers per-channel estimates." Channel FE OLS weights each channel by its within-channel trait variance, and R-top removes the largest channels. A per-channel estimate is unstable at 2–15 videos per channel. No change.

**R6, 14 December 2026, before any confirmatory query or model run.** A sixth cold review (three new reviewers, the same lenses). Count-only queries (reading times and labels, no view value) gave the new numbers. The changes:

1. **Paid rows kept in the files; new required check R-paid.** Reason: the paid label depends on views and likes, so the R5 exclusion can select on the outcome. The models still drop these rows; R-paid keeps them, and the sign must hold.
2. **Hour-2 presence uses the first reading only** (`readings.ts` r-2). Reason: the feed poll stores a reading only when the views change, so "a reading 1–6 h after publish" depended on the outcome. Presence is now the find time (first reading within 6 h); the value is the latest reading at or before max(publish + 2 h, first reading). Coverage rose from 70% to 85% of cohort B.
3. **TOST bounds match the text** (`model.py` m-3). Reason: m-2 tested ±ln(1.05), so the lower bound was −4.76%, not −5%.
4. **Format label snapshot.** Reason: `channel_format` is a live label that its classifier refreshes, and its v2 run relabeled 11,873 channels from 9 to 14 December. One snapshot now serves every cohort. The provenance row now states that the gate and the classifier see channel-level view figures.
5. **Not-testable required check:** it does not block and gives the label "not fully checked". Reason: the plan had no rule, and org_voice in a fork is a likely case.
6. **Steps 1b and 1c frozen** (`code/gate_sample.py`): hash-order samples, the labeler and packet, Wilson, and the HC3 slope interval.
7. **Verdict rules as code** (`code/verdict.py`) and **start-up guards** (`code/guards.ts`: manifest hashes, the manifest exclusion and zero-overlap check, a refusal on uncommitted code, and a meta file with the git commit and run time for each output). The analysis driver is committed and logged before `VIEWS_PASS` and calls only frozen code.
8. **The `rel_d7` baseline:** one row per video in the readings file, and `baseline_vpds` selects the 365 days before each target.
9. **Constants in code:** `MIN_AGE_DAYS`, `MIN_AGE_DAYS_ALT`, `A2_VIEW_FLOOR` (`outcomes.py` o-2), and `MIN_VIDEOS_TREND` for R-trend.
10. **Low-power label** on a passing verdict when the fitted MDE is over 5%.
11. **Limitations stated:** a late speech start can be a visual cold open; cohort B leans to frequent uploaders; the sampling frame is the channels that the recommender surfaces and the gate accepts.
12. **Small fixes:** c-2 has no `--count` flag (counting is the default mode).

**R7, 14 December 2026, before any confirmatory query or model run.** A seventh cold review (three new reviewers, the same lenses; the study owner approved round 7 together with the start of extraction, which reads no outcome). Count-only queries (lanes and gate configs, no view value) gave the new numbers. The changes:

1. **Size label for every single-estimate directional check** (`directional_check`, `code/verdict.py` v-2). Reason: R-topic, R-trend, R-paid, and R-title passed on sign only, so a large drop under a confound control still published the headline size.
2. **Transcript queue order stated.** Reason: the plan said "discovery order", but the fetcher runs a priority lane first, and that lane favors videos with more views. R-cover removes this route, and R-cover now has the size label.
3. **R-expansion added** (reported) with a gate snapshot (`cohorts.ts gates`, c-4). Reason: 590 channels (4.3% of cohort A) came from the 8 December expansion gate, which other Hitfactor evaluations exclude.
4. **`code/extract.ts` frozen** (x-2) and listed. Reason: the running extraction held rules (no DB hook text, five variants, the caption-language drop) that the plan did not list. x-2 adds the failure rule: a file that fails in 3 runs is marked failed, leaves the models, and is counted. The x-1 and x-2 slice rows are the same, and cohort A ran on x-1.
5. **One views pass, enforced** (`readings.ts` r-3). Reason: each pass set only a start date and could be run again and overwritten. The six `VIEWS_PASS` reads now run only together, and every readings and cohort file is written once (`cohorts.ts` c-4 also checks for uncommitted code before a write).
6. **Driver gate in code.** `readings.ts` refuses a dated pass without `code/analyze.py` and a synthetic run with the same driver hash.
7. **The H6 dose gate blocks in code**, and true `you_rate` counts only the you-tokens that the codebook labels TP.
8. **Cohort B ridge sample defined** (once, on every row with both readings), and the **Hour-2 age** is the age of the value, max(2 h, first reading age) (`h2_effective_age`, `outcomes.py` o-3). Reason: the stored row is the last change, not the last check, so its age was too young for flat videos.
9. **VIF drop rule in code** (`vif_next_drop`, `model.py` m-4), the A2 rule in code (`a2_against_a`), and the standardization sample stated.
10. **Low-power label** also on "Holds in history only".
11. **New required check R-large** (`large_channels`, `model.py` m-5; `verdict.py` v-2). Reason: the hypotheses came from pilot videos with 1,000 or more views, and 68% of the headline sample has under 500. The study owner decided on 14 December 2026 that a finding must also hold on the top quarter of channels by subscribers. The headline sample stays all eligible videos.
12. **Small fixes:** the headline sentence says "with the other opening traits held equal"; cohort B detectable effects are lower bounds (the pilot SD came from an outcome with view floors); the third Hour-2 writer (the third reader) is stated; the cohort file counts (A 495,235; C [internal detail removed]) and the status date are current.

**R8, 14 December 2026, before any confirmatory query or model run.** An eighth cold review (three new reviewers, the same lenses; the study owner approved round 8). No outcome was read. The changes:

1. **Check rule: only a clear disagreement blocks** (`code/verdict.py` v-3; the study owner's decision). Reason: each check failed on a bare point-estimate sign or a 90% CI inside the bounds, so a check on a small sample (R-floor keeps about 32% of rows, R-large a quarter of the channels) could block a true finding by noise. A directional check now fails only when the sign flips and its own 95% CI excludes 0; an equivalence check fails only when it shows an effect. A disagreement within noise gives the label "not confirmed in <check>". R-three has the same rules in code, with a Huber CI (`huber_ci`, `code/model.py` m-6).
2. **The views pass is all or nothing** (`code/readings.ts` r-4). Reason: a failed read left a partial set that the write-once rule then blocked. It now writes no file until all six reads succeed, logs every attempt, and records a late start after 19 December.
3. **Steps 1b and 1c are runnable and come first.** The labeler is named (the lead agent, Claude Opus 5.5; no human labels), the codebook has a miss-audit section, and `views_pass` refuses to run without the 1b and 1c result files.
4. **Driver after the pass** is a logged deviation with both results, and the report tables are listed.
5. **Pinned environment** (`code/env/`, the interpreters named). Reason: protocol 03 requires one, and `requirements.txt` has no versions and no scikit-learn.
6. **Rules moved into code:** the R-long 120-minute cap (`long_mask`), the rank rule with the R-trend channel trend (`prune_design`), and PCA with an empty title (`fit_pca`). The SMD rule is stated as |SMD|.
7. **Format classifier order stated.** Reason: the classifier labels the highest-view channels first, so the solo rule differs by channel size. The report gives the solo estimates by label version and the classified share of R-large.
8. **Outcome change logged in Prior exposure.** Reason: the file said it tests the hypotheses "as the brief states them", but the brief's outcomes are `rel_d7` and `rel_30d`. The study owner was offered a veto on 13 December and kept the change.
9. **Data-file versions accepted** (cohort c-3 or c-4, slices x-1 or x-2), so the start-up assert has a rule.
10. **Small fixes:** the Hour-2 value is the last poll before T; the presence check has no date; the within-channel SD is reported; the audit trait rates are listed in Prior exposure; the README data access; the design-spec cohort C count; `format_labels` has a test; the version references are current.

**R9, 14 December 2026, before any confirmatory query or model run.** A ninth cold review (three new reviewers, the same lenses; the study owner approved round 9). No outcome was read. The changes:

1. **Runners for the features, the embeddings, and steps 1b and 1c** (`code/run_features.py` rf-1, `code/run_embed.py` re-1, `code/gate_sample.py` gs-2, with the Python write guards `code/frozen.py` fz-1). Reason: `build_features`, `cos_title_h15`, `title_vectors`, and the 1b and 1c samplers had no caller, and no code built the packets or wrote the gate files. The packets, the label rows, and the result files are defined, and the 1c true rate uses the word count of the measured rate.
2. **The gate files are checked by content** (`readings.ts` r-5, `gateFileOk`). Reason: an empty file unlocked the views pass.
3. **R-three equivalence uses each fit's 90% CI** (`verdict.py` v-4). Reason: the code passed on the three point estimates, and the text says "the same rules".
4. **The low-power label is for directional verdicts only** (v-4). Reason: the code also put it on the null verdicts, which the text does not list.
5. **Attenuation after the channel FE** (`within_share`, `within_reliability`, `model.py` m-7). Reason: the FE keeps only within-channel variation, so the pooled precision understates the pull toward zero, and H2b and H6 can reach "Null confirmed" too easily. The report gives the smallest true effect that can show as 5%.
6. **Reading age for cohort A** as well as A2. Reason: the weekly reader re-reads a video older than 35 days only at 10,000 or more views or in a transcript cluster, so the reading time can depend on views.
7. **Title style stated as a limit for H1, H2a, and H2b**, with the R-topic estimate next to each headline. Reason: title style moves views and changes how an opening can match the title, and the only title controls are the word count and the punctuation flag.
8. **The paid-skip rule corrected.** An ORGANIC label does not end the fetcher's skip; only a Hitfactor-produced video is exempt. The promised count of skipped videos is dropped, because it needs view, like, and comment values outside `readings.ts`; the report states the rule as a limit.
9. **Week-form dates** (`date_approx_week`, m-7; 122 cohort A rows) leave R-date too, and the **interaction count** for the 100-channel rule is defined (`interaction_informative`).
10. **Small fixes:** `res_h2_d7` takes the first-reading age and applies `h2_effective_age` itself (`outcomes.py` o-4); a "selection risk" test stays in the replication family; the scope states that estimates come from informative channels; the per-SD bar for H1 and H6 is explained, with a per-within-SD estimate; the meta-opener window, the concrete-number window, the pace word floor, and the default segment length are in Locked constants; the precision-audit count (9,332; 7,561 read), the channel count, and the coverage table date are corrected; the codebook and the design spec match the 1c packet and the format-mix rule.
11. **Extraction read fix** (`extract.ts` x-3, `guards.ts` g-2; after the review). The A2 extraction finished all 912,013 rows (0 failures), then stopped at the final step: x-2 read the 2.6 GB part file as one string, and Bun cannot hold a string that large. x-3 reads the files line by line, and g-2 hashes each file in chunks. On the finished files the new hash equals the stored hash (cohorts A and C), and the new reader counts the same rows. No slice row changed.

**Contested in R9:** "R-cover shares 88% of its rows with the headline, so make the channels with 90% or more coverage the headline sample." The study owner decided in R7 that the headline sample is all eligible videos, and the 88% overlap was in this file at that time. R-cover stays a required check, and the report gives its estimate next to the headline.

**R10, 14 December 2026, before any confirmatory query or model run.** A tenth cold review (three new reviewers, the same lenses; the study owner approved round 10). No outcome was read; count-only queries (reading times and transcript flags) gave the new numbers. The changes:

1. **0–15 s word count in the H1 and H2 models** (`words_15s`, `code/features.py` f-2; `ln(1 + words_15s)`). Reason: the title overlap and the cosine read the first 15 s, so an opening with few words matches the title less, and no control held the window length.
2. **The Huber interval uses ψ′** (`huber_ci`, `code/model.py` m-8). Reason: m-7 put the IRLS weights in the bread of the sandwich, and its CI was 18% narrower than a cluster bootstrap with heavy-tailed errors. `check_model.py` now tests the width against the bootstrap (0.9 to 1.12).
3. **Untimed transcripts are dropped in code** (`code/run_features.py` rf-2). Reason: the plan said "dropped and counted", but no frozen code did it. The slice files hold 14 untimed rows, all in A2. Cohort C ran on rf-1 before this round (0 untimed rows) and is descriptive only.
4. **R-three directional compares each fit with the headline CI** (`r_three_directional`, `code/verdict.py` v-5). Reason: the text gave each fit `directional_check`, but the code tested the sign only, so a shifted Huber or winsorized estimate got no label.
5. **The driver gate checks the synthetic run** (`code/readings.ts` r-6, `driverMetaOk`; `code/check_readings.ts`). Reason: the gate checked only a hash, so a stub driver could unlock the pass, and the synthetic inputs were not defined (cohort B has no features before `B_PULL`). The synthetic inputs are now defined, the run must report rows for each of the 12 tables and inputs for every cohort, and the pass also needs the feature and embedding files.
6. **`MIN_AGE_DAYS` counts to the pass time** (`code/outcomes.py` o-5). Reason: the weekly reader re-reads older videos only at 10,000 or more views, so a drop by reading age would remove low-view October and November uploads. With the pass time, the rule drops no cohort A row. The age reader's state is stated [internal detail removed].
7. **Small fixes:** cohort B transcript coverage is a reported check; the caption-language rule dropped 0 rows, and the speech-language limit is stated; the poll interval within a channel and the full fetcher lane order are stated; R-date names both date flags; the fork size label is for directional hypotheses only; the stale version strings and the attenuation sentence are corrected.

**Contested in R10:** "'Confirmed' and 'Confirmed, not replicated' differ only by the sign of a cohort B estimate whose CI includes 0, which is a coin flip with no true cohort B effect." Both verdicts publish, and the report gives the cohort B estimate and CI next to each one. The name only tells the reader the cohort B sign. "Cohort B power" already calls a disagreeing sign weak evidence. No change.

**R11, 14 December 2026, before any confirmatory query or model run. Final round; the plan is frozen after these changes.** Ten rounds gave no clean round, because each reviewer reports up to 10 findings and each fix adds new text. The study owner decided on 14 December 2026 on one final round with a strict bar: a finding counts only when it could change a verdict, a label, or a reported number, or leaves a choice to the analyst, and the reviewer shows the path. Three new reviewers (the same lenses); the codebase reviewer found no qualifying finding. The changes:

1. **The VIF rule never drops the age spline** (`vif_next_drop`, `code/model.py` m-9). Reason: the text said the spline stays, but the code dropped it when it was the only term over the limit, which would remove the age control from every model.
2. **Cohort B selection rows locked:** each hypothesis's headline stratum, paid rows dropped, before `prepare`. Reason: pooled and solo rows can give |SMD| on two sides of 0.1, which moves a verdict between "Confirmed, not replicated" and "Holds in history only".
3. **Inverted-U rule locked:** both H7c verdicts must be published passing directional verdicts. Reason: the text said "Confirmed" and did not cover the other passing verdicts or a failed check.
4. **Attenuation inputs locked:** 0.913 for H6, 1.0 for H2b.
5. **Tier rule in code** (`quartile_tiers`, m-9) for channel tiers and audience size.
6. **The R10 cohort B coverage check is removed** and stated as a limit. Reason: no frozen query gives its denominator.
7. **Small fixes:** a NULL or non-positive reading age is dropped and counted; `fit_pca` casts the float16 title vectors (numpy SVD rejects float16).

Not changed (below the bar, logged in the review file): the step 2 residual SD uses K degrees of freedom (planning MDE only, no verdict); "each trait alone" keeps the controls, as the joint model does; the ridge sample is the cohort B feature file rows with both readings; the driver parses the readings files' text numbers and dates (the synthetic run uses the same types).

**Driver d-1, 14 December 2026, before `VIEWS_PASS`. No outcome was read.** The analysis driver `code/analyze.py` (`DRIVER_VERSION` d-1) is committed as `56253e4c4`. Its synthetic run (random readings for A, A2, and A_long, and a synthetic cohort B, as `readings.ts` r-6 defines) finished on 14 December 2026 at 7:02 PM PST on that commit. It wrote rows for all 12 report tables, and `driverMetaOk` accepts its meta (driver SHA-256 `60d32402…`). After `VIEWS_PASS` the driver is frozen; a change is a deviation, logged here with both results. The driver's own reading of the plan, stated so that a reader can check it:

1. The step 2 output fits only the non-holdout 80%. It counts the holdout and A2 estimation rows (complete rows and `prepare`, no fit) for the planning MDE.
2. Before the cohort B files exist, `analyze.py report` writes `data/report_interim.json`. In it a headline that would be "Confirmed, not replicated" or "Null confirmed, not replicated" only because cohort B is absent shows "pending cohort B" and is not published; `finalize` runs on the table verdict, so its labels stay. `data/report.json` comes from the run with cohort B.
3. Each share by label version and the classified share of R-large count channels.
4. The "holds in 3 of 4" tier result is given for the directional hypotheses only; the equivalence tiers give the estimates.
5. The reading-age table uses every row with a reading, before the age, floor, and paid drops, so that A2 shows both sides of its 500-view line.
6. The driver stops when a row's holdout flag differs from `is_holdout_channel`, or when a cohort holds a pilot or audit2 ID.

The A2 embedding file was written on the second run. The first run computed the embeddings and then stopped at the write step, because the uncommitted driver file made `frozen_head` refuse; it wrote no file.

**Cohort B embedding run, 22 December 2026 (after `VIEWS_PASS`; a procedure deviation, no code change).** A system update had installed NVIDIA user libraries 620.85 while the loaded kernel module stayed at 620.73, so the GPU power helper failed. The frozen `run_embed.py` (re-1) ran once on cohort B at 8:23 AM PST through a wrapper outside `code/` that skipped only the two helper calls. The GPU, model, revision, and code are the same as for cohorts A and A2, so the embeddings are unchanged by this. Output: 27,175 rows, 312 with no cosine. No result table moves, so no second version is reported.

**Between-channel comparison, 22 December 2026 (after the results; an added reported analysis, no verdict).** The statistician review asked for the protocol's "simple vs. adjusted" comparison (`labs/protocol/02-statistical-standards.md`) next to the within-channel headline. This plan did not lock it. `code/between_channel.py` (commit `6acb61349`; it imports the frozen driver d-1 and changes nothing in it) refits the exact headline estimation sample of H1, H2a, and H5a two more ways, with CR1 errors by channel: the trait alone with no controls and no fixed effects, and the full headline design with the month FE and no channel FE. Its within-channel rows equal `data/report.json`. Output: `data/between_channel.json`. It changes no verdict, label, or reported number.

**Top-performer comparison, 24 December 2026 (after the results; an added exploratory analysis, no verdict).** The study owner asked what top-performing channels do in the opening, because a within-channel test cannot see a habit that a channel uses in every video. This plan did not lock the analysis. `code/top_performers.py` (tp-1, commit `bb42e7321`) imports the frozen driver d-1 and changes nothing in it. It ranks channels by the median views per day of their long-form videos outside cohort A, and compares habit rates of the top 10%, the next 40%, and the bottom 50%. It also regresses later views per day (July to 16 November 2026) on the January to April habit rate at the same views per day before 2026. The controls are title topic, country, video length, and multi-speaker format. The country of each channel was read on 24 December 2026. The script uses all channels and also reports the non-holdout and holdout channels alone. An earlier draft of the growth test had no topic or country control. With those controls, the links for greetings, "we", late starts, and early proof shrink by half or more, and the negative link for title match disappears. No verdict or label changes.

**Channel-variance estimate, 24 December 2026 (after the results; an added exploratory analysis, no verdict).** The study owner asked whether the same opening habits work on every channel. This plan did not lock the analysis. `code/channel_variance.py` (cv-1, commit `556f4df93`) imports the frozen driver d-1 and changes nothing in it. It splits each channel's videos into an earlier and a later half, estimates the channel's own slope in each half, and uses the covariance of the two halves as the lasting spread between channels. The share of channels with a gain assumes a normal spread around the average. The estimate for H1 is about 7 in 10 channels in the non-holdout channels (71%) and in the holdout channels (73%). The page uses this one number. The script also tests whether the slope changes with channel size, and those results are not published because they did not repeat in the holdout. Output: `data/channel_variance.json`. No verdict or label changes.
