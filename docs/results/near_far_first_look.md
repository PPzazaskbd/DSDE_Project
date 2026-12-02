# Near vs far: first look (classifier taxis), 2 Dec 2026

This is preliminary. There's no confounder adjustment yet; that belongs to the data science stage.

## Data
- 41,492 thesis frames: valid, sun at 6° or higher, and 0 mm of rain in the trailing hour at the nearest gauge.
- 313,896 eligible cars. 30,784 of them are taxis according to the classifier (threshold 0.63).
- Pooled taxi share is 9.09%. The estimate from labels weighted by colour group (`docs/results/classifier_report.json`) was 8.9%, so the two agree.

## Camera-level taxi share (each camera weighted equally)
| Band | Cameras | Mean | Median |
|---|---|---|---|
| Near (≤500 m) | 36 | 9.95% | 10.40% |
| Middle | 24 | 9.26% | 7.94% |
| Far (>1 km) | 40 | 9.02% | 7.75% |

## Near minus far (95% CI from a site-cluster bootstrap over 79 sites, 4,000 resamples)
| Definition | Difference | 95% CI |
|---|---|---|
| Classifier, static excluded (primary) | +0.93 pt | −1.54 to +3.49 |
| Classifier, static included | +2.42 pt | −1.09 to +7.13 |
| Colour rule (old baseline) | +1.03 pt | −0.08 to +2.30 |

## Reading
- Near cameras show a slightly higher taxi share, but the interval includes zero. The median gap (+2.7 pt) is larger than the mean gap, so a few far cameras with high shares pull the far mean up.
- Including static boxes (taxi ranks such as camera 177 at Mo Chit) widens the gap. Ranks are part of the "near station" story, and the primary definition removes them.
- The colour rule undercounted taxis by about 2.5×: 3.6% against 9.1%. It missed blue and washed-out taxis.
- **Next, in data science.**
  - Adjust for place density and road class (`camera_context`).
  - Put uncertainty on each camera's share.
  - Decide whether static boxes belong in the primary definition.

## Update: cars under 14 px removed (same limit as the classifier training crops)
Cars smaller than 14 px got few taxi calls (4.6% against 11%), and far cameras have more of them (32% against 27% near), so they biased the far share down. After removing them, the eligible cars are 228,982 and the taxis 26,702, for a pooled share of 11.2%.

| Definition | Near mean | Far mean | Near − far | 95% CI |
|---|---|---|---|---|
| Classifier, static excluded | 11.68% | 11.21% | +0.48 pt | −2.05 to +3.10 |
| Classifier, static included | 12.94% | 10.73% | +2.20 pt | −1.29 to +6.79 |

This run comes from a full Prefect flow (`flows/pipeline.py`).

## Robustness checks (3 Dec 2026)
Near minus far in percentage points, with a 95% site-cluster bootstrap interval (3,000 resamples). "Adjusted" is a camera-level regression of taxi share on near/far and log(places within 500 m + 1).

| Sample | Static | Mean | Median | 10% trimmed mean | Adjusted for places |
|---|---|---|---|---|---|
| All 76 cameras | included | +2.20 (−1.49 to +6.72) | +0.48 (−1.89 to +3.17) | +0.59 (−1.91 to +3.63) | −0.88 (−4.78 to +4.17) |
| All 76 cameras | excluded | +0.48 (−2.10 to +3.02) | +0.88 (−1.86 to +3.54) | +0.39 (−2.14 to +2.81) | −2.71 (−5.47 to +0.37) |
| Without camera 177 | included | +0.70 (−1.75 to +3.58) | +0.41 (−1.92 to +3.09) | +0.39 (−1.90 to +2.87) | −2.50 (−5.13 to +0.51) |
| Without camera 177 | excluded | +0.03 (−2.25 to +2.51) | +0.66 (−1.86 to +3.48) | +0.21 (−2.09 to +2.55) | −3.20 (−5.66 to −0.25) |

Mann-Whitney test, near against far, static included: p = 0.50.

**Reading.**
- **15 of the 16 intervals include zero.** No estimate shows near cameras with a different taxi share.
- **The raw mean gap comes from camera 177.** That gap is +2.2 pt, and without camera 177, a single taxi rank, it falls to +0.7.
- **Adjusting for place density reverses the sign.** The one interval that excludes zero is adjusted, without camera 177 and static excluded: −3.2 pt. It points to near cameras having slightly *lower* taxi share than equally busy far cameras. It is 1 of 16 checks, so treat it as a hint, not a finding.
- **What the data can rule out.** It is consistent with no difference. It rules out a near advantage larger than about 3 to 4 pt, except in the unadjusted mean that includes the rank.
