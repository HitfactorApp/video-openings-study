# Methodology: Study 009

This file is a short account of how the study was done. The plan in [preregistration.md](./preregistration.md) governs
every rule. Where this file and the plan differ, the plan is correct.

## Study type

An observational study with a plan that was locked before the views of the study videos were read. A pilot on 3,481 other
videos gave the predictions. Its views had been seen, so those videos are left out of every test. Nothing was randomized, so no result
here proves cause. The plan became public after the results; see [README.md](./README.md).

## Data

| Sample | Videos | Channels |
|---|---|---|
| Main: English tech videos from 2026, 3 to 20 minutes, with a transcript | 492,991 | 34,896 |
| Older videos, 2022 to 2025 | 739,386 | 41,174 |
| Longer videos from 2026 | 116,104 | |
| New uploads, December 6 to 12, 2026 | 27,175 | |

Views are lifetime views at one reading. The new uploads use day-7 views beyond what the hour-2 views predict.

## Openings

Each opening is the first 15, 30, or 60 seconds of the YouTube captions. Rules written in code flag the traits. A text
model (BGE-large-en-v1.5) scores how close the first 15 seconds are to the title. Caption times give the speech start and
the pace. No view count was used to build a measure.

An AI model (Claude Opus 5.5) made the hand labels that check the rules. Precision counts are in
[aggregates/precision_audit.csv](./aggregates/precision_audit.csv). The report gives the share of real cases that the rules miss.

## Model

The outcome is ln(1 + views). Each video is compared only with other videos of the same channel (channel fixed effects).
The model controls for length, title length, video age, and publish month. Standard errors are clustered by channel.

## Holdout and pass rules

- 20% of the channels were set aside before any analysis. Every headline effect comes from them: 93,316 videos on 5,442
  channels.
- A result is confirmed only when it clears a 5% effect, passes the Benjamini-Hochberg correction over the 12 tests, and
  fails none of its locked checks.
- The new uploads are a separate second test with their own correction.

## Added after the results

These parts have no verdict. The change log in the plan records each one.

- `code/between_channel.py` compares channels with each other, to show how that differs from the same-channel result.
- `code/top_performers.py` compares the top 10% of channels with the bottom half. Channels are ranked by videos outside
  the main sample.
- `code/channel_variance.py` estimates how much the title-match gain varies between channels.
