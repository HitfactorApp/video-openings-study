# How Should You Start a YouTube Tech Video?

**Hitfactor Labs, Study 009. December 24, 2026. Version 1.0.**

We analyzed the openings of 1.4 million YouTube tech videos from Hitfactor's corpus of about 87,000 tech channels. We tested 12 common pieces of advice about how to open a video. Each test compares videos **from the same channel**, because a large channel gets more views however it opens.

**Short answer:** openings that match the title get about **7–8% more views** than other videos from the same creator. Other advice we tested (skip the greeting, start talking at once, keep a certain pace) shows no clear link to views.

## Key findings

1. **Openings that match the title get more views.** For the same creator, videos one standard deviation closer to their title in the first 15 seconds get **7.4% more views** (95% CI 5.5% to 9.3%). The 10% of videos that match best get about **14% more views** than the 10% that match least.
2. **Videos that say a title key word in the first 15 seconds get 8.1% more views** (95% CI 5.1% to 11.2%). Most creators already do this: 79% of videos say at least one.
3. **Repeating most of the title shows no harm, but we cannot say it helps more.** Videos that say over half the title's words in the first 15 seconds show +4.6% (95% CI 0.9% to 8.4%). This result did not pass our checks.
4. **Solo creators who say "we" a lot get 7.1% fewer views** (95% CI −9.9% to −4.2%). This did not repeat in new uploads, so treat it as a weaker hint.
5. **Greetings show no clear cost overall.** Videos with a greeting get **0.4% fewer views** (95% CI −4.2% to +3.5%). Among videos with 500 or more views, the gap is −6.1% (−11.3% to −0.6%), so a cost is not ruled out. At least 35% of tech videos open with a greeting.
6. **A late start and a fast or slow pace show no clear link to views.** Videos where speech starts after 3 seconds show −5.6%, but the range includes zero. Our tests of early proof and company voice are inconclusive, because our rules miss most real cases of both.
7. **The opening explains very little of a video's views.** From two videos by the same creator, a score from nine opening traits picks the one with more views **52% of the time**, about as well as a coin flip.
8. **Simple comparisons across channels mislead.** Across all channels, solo videos with heavy "we" seem to get **31% fewer views**. Inside one channel the gap is **7%**. Most of the raw gap comes from which creators use "we", not from the word.

## How we did it

1. **We collected the videos.** We used every English tech video from 2026 that runs 3 to 20 minutes and has a transcript: **492,991 videos on 34,896 channels**. We also used **739,386 older videos** (2022–2025) as a check across years, and **27,175 videos uploaded on 6–12 December 2026** as a second test on new uploads.
2. **We measured each opening from its transcript and title.** Rules written in code found greetings, "we", "you", proof, and company voice. A text model (BGE-large) scored how closely the first 15 seconds match the title. Caption timing gave the speech start and the pace. No view count was used to build any measure.
3. **We compared videos inside each channel.** The model predicts each video's views from its opening traits, its length, its title length, its age, and its publish month, and compares each video only with other videos from the same channel. Uncertainty ranges allow for the fact that videos from one channel are alike.
4. **We locked the plan before we read the views of these videos.** The predictions came from a small pilot on about 3,500 other videos, whose views we had seen. We left those videos out of every test. The plan, the predictions, and every pass and fail rule were saved in a private git repository. They became public after the results. Eleven review rounds checked the plan before we read the views.
5. **We kept a holdout.** We set aside 20% of the channels before any analysis. **Every effect in the key findings comes from that holdout** (93,316 videos on 5,442 channels), except the share of videos with each trait, which uses all 2026 videos. The other 80% gives the same direction and a similar size.
6. **We tested again on new uploads.** For the 27,175 December uploads, we measured views on day 7 beyond what the views at hour 2 predicted.

A result counts as confirmed only when it clears a 5% effect, passes the multiple-test correction across all 12 tests, and survives 10 locked checks. The full plan and the aggregate tables are in this repository.

## Finding 1: Openings that match the title get more views

> **Chart 1.** Views against how closely the first 15 seconds match the title, in 10 equal groups, for the same channel (`aggregates/h1_curve.csv`). Bars start at zero; the y-axis is the percent above or below the channel's typical video.

| How closely the opening matches the title | Views compared with the channel's typical video |
|---|---|
| Lowest 10% | −5.4% |
| Middle (groups 4–6) | −1% to −3% |
| Highest 10% | +7.6% |

The gain holds in each of the 4 channel-size groups and under every locked check. It is smaller on the largest channels (+5.5%) and on videos with 500 or more views (+4.6%). On new uploads it is smaller too: +2.7% more views by day 7 (95% CI 0.2% to 5.2%), on a different measure.

Per typical change for one creator, the gain is **+5.8%** (one within-channel step, which is smaller than one step across all videos).

**A different explanation is possible.** A video with a clear, specific topic can have both a matching opening and more viewers. When we control for the title's topic, the gain drops from 7.4% to 5.7%, but it stays.

**Key takeaway: make the first 15 seconds match the title.**

## Finding 2: Videos that say a title key word early get more views

> **Chart 2.** Effect with 95% CI for the three title-match tests (`aggregates/headline.csv`, H1, H2a, H2b), with the share of videos that do each (`aggregates/base_rates.csv`).

| What the opening does in the first 15 seconds | Share of videos | Views, same channel |
|---|---|---|
| Says at least one title key word | 79% | **+8.1%** (5.1% to 11.2%) |
| Says over half of the title's words (on top of the above) | 23% | +4.6% (0.9% to 8.4%), not confirmed |

The key-word gain comes mostly from solo creators (+9.5%). It is weaker on the largest channels (+3.6%, range includes zero).

**Key takeaway: use the title's own words early. Repeating the full title adds no clear extra gain.**

## Finding 3: Solo creators who say "we" a lot get fewer views

> **Chart 3.** "We" in the opening: the simple cross-channel gap, the adjusted gap, and the same-channel gap (`aggregates/between_channel.csv`, H5a).

| Comparison | Views |
|---|---|
| All channels, no controls | −31.4% |
| All channels, with controls | −23.8% |
| **Same channel** | **−7.1%** (−9.9% to −4.2%) |

We flag a solo video as heavy "we" when its first 30 seconds have 3 or more "we" words and "we" makes up over 4% of the words. 15% of solo videos meet this rule. The gap held in every check, in each channel-size group, and in older videos (−6.5%, 2022–2025). In the December uploads it did not show (+1.4%, range −4.8% to +8.0%).

**Key takeaway: a solo creator should say "I" and "you", not "we".** This is a weaker hint than Findings 1 and 2.

## Finding 4: Greetings, pace, and start time show no clear link to views

> **Chart 4.** Effect with 95% CI for each of the 12 tests, against the ±5% line (`aggregates/headline.csv`).

| Advice | Share of videos | Views, same channel | Result |
|---|---|---|---|
| Skip the greeting | at least 35% greet | −0.4% (−4.2% to +3.5%) | No clear link |
| Show first-hand proof in the first 60 seconds | 6% detected | +3.1% (−0.8% to +7.2%) | Inconclusive: weak measure |
| Avoid a company voice ("our team at …") | 2% of solo videos detected | +2.8% (−5.9% to +12.4%) | Inconclusive: weak measure |
| Start talking in the first 3 seconds | 14% start later | −5.6% (−11.2% to +0.3%) | No link found |
| Start talking in the first 5 seconds | 9% start later | −4.3% (−11.0% to +2.9%) | No link found |
| Do not talk slowly (under 135 words a minute) | 32% | −1.3% (−4.4% to +1.9%) | No link found |
| Do not talk fast (over 195 words a minute) | 8% | −0.6% (−4.9% to +4.0%) | No link found |
| Say "you" (more "you" per word) | 69% say it | +3.6% (+2.3% to +5.0%) | No harm; a gain near 5% is not ruled out |

"No link found" means the range includes zero. "Weak measure" means our rule finds only about 1 in 5 of the real cases, so the "without" group holds many videos that have the trait. That hides a real effect. For the less common traits the range is wide, so a small effect is still possible. A late speech start points down in the main test, in older videos (−4.4%), and in long videos, but not in the new uploads, and the gap is not clear in the main test. It is also measured from captions, so a visual cold open counts as a late start.

**Key takeaway: we find no clear overall penalty for a greeting or for a certain pace. This study cannot judge early proof or company voice.**

## Finding 5: The opening explains very little of a video's views

> **Chart 5.** Pairwise accuracy: the share of same-channel video pairs where the opening traits pick the video with more views (52%, against 50% for a coin flip).

We combined nine opening traits into one score: title match, greeting, early proof, company voice, "you", start time, pace, using a number, and announcing the video. Together they explain **0.4%** of the differences in views between one creator's videos. The title match alone picks the better of two videos 53% of the time. Almost all of the difference comes from things these measures do not capture.

**Key takeaway: expect a small average gain. The opening traits do not predict which of two videos gets more views.**

## How the top 10% of channels open their videos (exploratory)

We added this comparison after we saw the results. It has no verdict. A same-channel test cannot see a habit that a channel uses in every video, so this part compares channels. The top 10% and the bottom half are ranked by the usual views per day of 10,915 channels.

| In the opening | Top 10% | Bottom half | Gap after topic, country, length, and format |
|---|---|---|---|
| Average pace, words a minute | 167 | 143 | +15 (14 to 17) |
| Talks fast (over 195) | 20% | 6% | +9 points (8 to 11) |
| Talks slowly (under 135) | 16% | 39% | −15 points (−16 to −13) |
| Greeting | 21% | 44% | −11 points (−14 to −9) |
| Speech starts after 3 s | 8% | 21% | −8 points (−10 to −6) |
| Says "we" a lot | 8% | 20% | −4 points (−5 to −3) |
| Early proof | 13% | 6% | +1 point (0 to 2) |

At the same starting views per day, topic, and country, channels that talk fast more often have 8.3% more views per day later (4.4 to 12.3) per 1 SD of the habit rate. Channels that talk slowly more often have 8.5% fewer (5.6 to 11.4). The other links are weaker, and they fade after a control for early-2026 views per day.

These are links between channels. Editing, audio, budget, and experience are not measured, so they do not show that the habits cause views.

## How much the title-match gain varies between channels (exploratory)

We added this estimate after we saw the results. It has no verdict. We split each channel's videos into an earlier and a later half and estimated the channel's own gain in each half. The part that both halves share is the lasting difference between channels.

| Sample | Average gain | Spread between channels (log SD, 95% CI) | Middle 80% of channels | Channels with a gain |
|---|---|---|---|---|
| Non-holdout 80% | +7.3% | 0.129 (0.115 to 0.142) | −9% to +27% | 71% |
| Holdout 20% | +7.4% | 0.116 (0.072 to 0.148) | −7% to +25% | 73% |

The share of channels with a gain assumes a bell-shaped spread. Most single channels have too few videos to measure on their own, so this describes the group and cannot say which channels gain.

## What we got wrong

Before we saw the views of these videos, we predicted that:

- **a greeting costs views.** Not supported (−0.4%).
- **early first-hand proof adds views.** Not supported (+3.1%, range includes zero), with a weak measure.
- **a company voice costs views.** Not supported, with a weak measure.
- **a late or slow start costs views.** Not supported in the main test.
- **"you" has no effect.** Not shown: videos with more "you" get slightly more views (+3.6%), and we cannot rule out a gain near 5%.
- **heavy "we" costs views.** Confirmed in the main test, but it did not repeat in new uploads.

## Limits

- **This is an observational study.** It cannot show that an opening causes views.
- **Only videos with a transcript are in the data.** Weak videos are less likely to have one. On videos with 500 or more views, the title-match gains are smaller (+4.6% and +4.0%). The report labels both title findings "sensitive to transcript selection".
- **The gains are smaller on large channels.** On the top 25% of channels by subscribers, the title-match gain is +5.5% and the key-word gain is +3.6% (range includes zero).
- **The new-upload test measures a different thing:** day-7 views beyond the hour-2 views. It covers one week, on channels with 1 or 2 videos each, so its ranges are about twice as wide.
- **Titles can change.** A creator can rename a weak video. At least 0.6% of the videos with a stored title history changed title.
- **The trait rules are not perfect.** We labeled 150 openings per rule where the rule found nothing. The trait was there in up to 10% of them for greetings, 22% for first-hand proof, and 13% for company voice. Proof and company voice are rare, so this means the rules find about 84% of greetings, but only about 22% of proof and 16% of company voice. The hand labels were made by an AI model (Claude Opus 5.5), not by people.
- **Views are lifetime views at one reading** (median reading 6.5 days old), for videos 1 to 12 months old.

## What this means for your team

1. **Use a key word from the title in the first 15 seconds.** This habit has the clearest link to views in the study.
2. **Fix the title match before you worry about the greeting or the pace.** We find no clear overall cost or gain for those two.
3. **If you are a solo creator, talk as one person.** Say "I" and "you". This is a weaker hint.
4. **Expect a small gain.** The traits we measured explain 0.4% of the difference in views between one creator's videos.

## Credits and disclosures

- **Data:** Hitfactor's corpus of YouTube tech channels and the public view counts that Hitfactor reads. Transcripts are YouTube captions. Aggregate tables are in `aggregates/`. No video-level data is published. The report, the plan, the tables, and the statistics code are public at https://github.com/HitfactorApp/video-openings-study (DOI [10.5281/zenodo.25620862](https://doi.org/10.5281/zenodo.25620862)).
- **Review:** the plan had 11 review rounds before the views were read. A separate review then checked the results against the locked plan, and we fixed what it found.
- **Conflict of interest:** Hitfactor makes YouTube videos and writes video openings for tech companies.
- **Changes after the plan was locked** are listed in the pre-registration under Transparent Changes. None changed a verdict.
- **Suggested citation:** Hitfactor Labs (2026). *How should you start a YouTube tech video? Openings and views for 1.4 million videos* (Study 009). hitfactorapp.com/labs/2026-video-openings/
