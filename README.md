# How should you start a YouTube tech video? (Hitfactor Labs Study 009)

We tested 12 common pieces of advice about video openings on 1.4 million YouTube tech videos. Each test compares videos
from the same channel.

- **Read the study:** [hitfactorapp.com/labs/2026-video-openings](https://hitfactorapp.com/labs/2026-video-openings/)
- **Full report:** [report.md](./report.md)

## Main results

| Opening habit | Views, same channel (95% CI) | Result |
|---|---|---|
| Says a key word from the title in the first 15 seconds | +8.1% (5.1 to 11.2) | Confirmed |
| Opening matches the title (per 1 standard deviation) | +7.4% (5.5 to 9.3) | Confirmed |
| Solo creator says "we" a lot | −7.1% (−9.9 to −4.2) | Confirmed, but it did not repeat in new uploads |
| Opens with a greeting | −0.4% (−4.2 to 3.5) | No clear link |

This is an observational study. It shows links, and it cannot show that an opening causes views.
All 12 results are in [aggregates/headline.csv](./aggregates/headline.csv).

## What is here

| Path | Contents |
|---|---|
| [report.md](./report.md) | The full report |
| [methodology.md](./methodology.md) | A short account of how the study was done |
| [preregistration.md](./preregistration.md) | The locked plan and the log of every later change, with internal details cut |
| [aggregates/](./aggregates) | The table behind every chart. No table has a row for one video or one channel |
| [code/](./code) | The statistics code: models, verdict rules, and the added comparisons |
| [ORIGINAL_SHA256.txt](./ORIGINAL_SHA256.txt) | SHA-256 values of the private originals of the plan and the code |

## The plan became public after the results

We locked the plan on December 14, 2026, and read the view counts of the study videos on December 17, 2026. The plan was in a private
repository. This repository was made on December 24, 2026, after we knew the results. So you cannot check the order of
these dates from outside, and you have to take our word for it.

Three parts were added after we saw the results: the comparison between channels, the comparison of top channels, and the
estimate of how much the gain varies. The report marks the last two as exploratory. The change log in the plan lists all three.

The predictions came from a pilot on about 3,500 other videos, whose views we had seen. Those videos are left out of every test.

## What we left out

- **Video-level data:** video and channel IDs, titles, transcripts, and view counts.
- **The rules that find each trait in a transcript,** such as the word lists for greetings, proof, and company voice.
- **Internal details in the plan,** such as file paths, database names, and some data-collection rules. No hypothesis, model,
  threshold, or verdict rule was changed.

The code does not run from start to finish without those files. It is here so that you can read the exact models and
rules. `code/check_model.py` tests the statistics on made-up data and runs on its own (Python 3.11):

```sh
pip install -r code/requirements.txt
python code/check_model.py
```

## License and citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [CITATION.cff](./CITATION.cff).

Hitfactor Labs (2026). *How should you start a YouTube tech video? Openings and views for 1.4 million videos* (Study 009). https://doi.org/10.5281/zenodo.25620862
