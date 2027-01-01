# v6 protocol and metric definitions

[한국어](METHODS.ko.md) · Exact settings: `data/results/protocol.json`.

| Parameter | Fixed setting |
|---|---|
| Facilities / robots | Five procedural facilities × Go2/G1 |
| Release / wind | Twelve prescribed leaks per facility, methane 30 g/h, two ambient wind vectors; one non-leak condition per facility/wind |
| Time | 60 s gas prewarm, at most 240 s mission |
| Repetitions | Sensor-noise seeds 17, 43, 89 |
| Point sensor | 1 s response time, 0.05 ppm noise standard deviation, 0.55 ppm threshold for two consecutive frames |
| TDLAS | First static reflective surface within 30 m, eight rays/s, 0.3 ppm·m noise, 5 ppm·m threshold |
| Resurvey | Three stations, 3 s dwell each |
| Approach | Ground observation-vantage arrival and 5 s confirmation; planned horizontal standoff 1 m |
| Proximity criterion | Completed procedure and final sensor–true-source 3D distance ≤1.5 m |
| Inverse estimate | 977 candidates per facility; shared nonnegative-amplitude Gaussian template; 0.10 m inverse ray quadrature |

## Counts and paired execution

- Leak environments: `5 × 12 × 2 = 120`.
- Non-leak environments: `5 × 1 × 2 = 10`.
- Total environments: `130`.
- Comparisons: `130 × 2 robots × 3 noise seeds = 780 pairs`.
- Leak pairs: `120 × 2 × 3 = 720`; non-leak pairs: `10 × 2 × 3 = 60`.
- Method-record index: `780 × 2 methods = 1,560 rows`.

The two methods share physical patrol until first alarm. The recorded implementation used ten shared physical prefixes and 672 actual post-alarm branches. Therefore 1,560 records do not mean 1,560 independently restarted physical experiments or worlds. The three seeds change sensor noise, not independent turbulent weather realizations.

Fixed patrol continues its original route and measures at the final patrol location until the common 240 s cap. Adaptive response selects three reachable measurement stations after alarm, revises its estimate, approaches an estimated observation position and confirms for 5 s. It can finish earlier or fail. New v6 policy training was not performed.

## Detection and approach

**Majority detection** requires a positive alarm in at least two of the three noise repetitions at the same facility/robot/leak/wind. The fused detection denominator is 240 = 120 leak environments × two robots. It is different from 720 individual leak repetitions. API subsets with incomplete noise groups are not assigned a majority result.

**Observation-vantage confirmation** means the robot completed resurvey and reached its planned viewing/measurement position. That position can be far from the actual source, especially at an upper vent. The **true-source 3D proximity** criterion is separately evaluated after procedure completion. Neither is a certified field-safety distance.

## Localization error and time matching

Position error is the 3D Euclidean distance in m between estimated and prescribed leak-source coordinates. It is not path-tracking error or concentration error. Missing estimates are not zeros and are excluded from common-estimate means with the included count retained.

**Endpoint comparison** uses each method's final estimate, possibly at different times. **Matched-measurement-time comparison** uses the fixed-patrol estimate accumulated until the adaptive method's last measurement. Noise/pose histories can differ after the alarm. This does not imply that the model learned between trials.

Candidate ranks update within a trial as measurements accumulate. ONNX locomotion weights remain fixed. True release coordinates are used by forward gas generation and offline evaluation, not provided to station selection/navigation. However, the known candidate catalogue includes the true source; this gives an advantage over unconstrained discovery of an unknown defect.

## Evidence limits

This is a comparison within hypothetical software scenarios, without real robot/gas/sensor calibration validation. The wind approximation does not resolve turbulence, buoyancy, recirculation or heat exchange. Vaporizer/supply releases are gaseous methane, not LNG liquid spill, evaporation or cryogenic dense-gas physics. Reflection variability, weather effects, sensor self-occlusion, SLAM uncertainty and payload consequences are not comprehensively modeled. Ground results do not qualify stair or ladder access.
