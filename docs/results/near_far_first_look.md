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
