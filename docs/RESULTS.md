# Archived results and interpretation

[한국어](RESULTS.ko.md). Publication/interface changes did not run a new physical experiment or train a policy.

## Aggregate results

The archive contains 780 pairs: 720 leak and 60 non-leak pairs. Majority fused detection is **224/240 in both methods**. Because pre-alarm patrol is shared, this is not evidence that post-alarm resurvey improves initial detection.

Adaptive response completed three resurvey stations, vantage arrival and confirmation in **632/720 trials (87.8%)**. Completed procedure plus final actual-source 3D proximity within 1.5 m occurred in **441/720 (61.3%)**. Remaining leak-trial statuses are fall 9, stall 13, budget complete 17, no-alarm budget complete 48, body collision 1. Non-leak alarms were 0/60 per method, not a measured long-term field false-alarm rate.

## Fused localization error by facility and robot

Means in m, using paired trials with estimates in both methods. Missing detections are not assigned zero error. The two endpoint columns can have different measurement durations.

| Facility | Robot | Fixed endpoint | Adaptive endpoint | Fixed at adaptive end time |
|---|---|---:|---:|---:|
| Pipeline | Go2 | 0.325 | 0.506 | 0.129 |
| Pipeline | G1 | 0.267 | 0.460 | 0.085 |
| Regulation/metering | Go2 | 0.847 | 0.280 | 0.629 |
| Regulation/metering | G1 | 0.440 | 0.239 | 0.336 |
| Tank storage | Go2 | 1.851 | 0.813 | 1.255 |
| Tank storage | G1 | 1.493 | 0.710 | 0.897 |
| Compression | Go2 | 1.431 | 0.618 | 1.008 |
| Compression | G1 | 1.035 | 0.383 | 0.430 |
| Vaporizer/supply | Go2 | 0.387 | 0.170 | 0.135 |
| Vaporizer/supply | G1 | 0.240 | 0.172 | 0.073 |

Across the **672 common-estimate pairs**, equal trial weighting gives endpoint mean error **0.792 → 0.422 m**. The fixed mean matched to adaptive end time is **0.471 m**, so the equal-time comparison is **0.471 → 0.422 m**. Accounting for duration reduces the apparent improvement.

Giving each of the ten facility/robot averages equal weight instead produces approximately **0.832 → 0.435 m**. This is a different averaging convention. The public API explicitly reports trial-weighted means and common trial counts.

Pipeline errors increase for both robots despite completed observation-vantage procedures. Vaporizer/supply endpoints improve, while fixed patrol at the matched time is more accurate. Therefore the study does not establish that resurvey always improves localization. Information-value station selection, sensor height, candidate bias and stopping criteria remain priorities.

![Pipeline route comparison](charts/gas_pipeline_routes.png)

## Learning-data boundary

The 1,560-row episode index catalogues paired-method records. Some paths refer to raw files retained outside this public release. It does not distribute all underlying observations/actions or represent 1,560 independent environments.

Complete 50 Hz controller observations/actions, all eight adaptive raw beam channels and synchronized RGB/depth streams were not retained. This is not a fully qualified RLDS/ROS bag or ready-to-train low-level policy dataset. Shared physics prefixes and facility/source/method/noise variants must be grouped to avoid train/test leakage.

## Next evidence

Improve pipeline localization under the unchanged benchmark first, then examine independent source candidates, wind/pose/sensor variability and physically calibrated references. Real hardware and hazardous-area deployment need separate staged site-safety and field validation.
