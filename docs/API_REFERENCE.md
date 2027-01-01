# Python API and data contracts

Install from the source checkout with `python -m pip install .`. The runtime API uses only Python 3.11+ standard-library modules. Distribution: `gas-facility-robot-sim`; import: `gas_facility_robot_sim`; command: `gas-facility-sim`.

## Access the public archive

```python
from gas_facility_robot_sim import archive_root, load_trials, facility_catalog

records = load_trials()                 # the full bundled 780-pair archive
custom = load_trials("my-pairs.json")    # user-supplied v6-format list
facilities = facility_catalog()         # five definitions and source/scene paths
```

Default resolution uses a source checkout or the installed wheel's `_bundle`. `root=` selects an explicit public project root containing `release-manifest.json` and `data/results/paired-results-enriched.json`. `load_trials(path=...)` reads the specified list without requiring the bundled archive. Input files are never rewritten.

`facility_catalog()` returns a list of `{id, definition, sources, scene_path, collision_path}`. The scene is an existing procedural GLB; the collision model is XML. `sources` contains twelve prescribed releases per facility. Coordinates and lengths are m; rate is g/h. Definitions record facility-specific test assumptions, not certified plant designs.

## Analyze supplied records

```python
from gas_facility_robot_sim import summarize_trials

go2 = [r for r in records if r["robot"] == "go2"]
summary = summarize_trials(go2)
```

Each input record has `facility`, `robot`, `scenario`, `wind`, `seed`, `source_id`, `fixed` and `adaptive`. A unique key is `(facility, robot, scenario, wind, seed)`. Supported facility IDs are exported as `FACILITIES`; robots are `go2`/`g1`; v6 seeds are 17, 43 and 89. `source_id=None` denotes non-leak. Both modes carry sensor records at `sensors.fused`, including `detected`, `alarm_s`, and `location_error_m`. The adaptive record carries `status` and `verified_resurvey_and_source_approach_3d`; fixed carries `fused_error_at_adaptive_end_m`.

| Output | Contract |
|---|---|
| `paired_comparisons`, `positive_pairs`, `negative_pairs` | Counts of supplied unique pairs; never multiply rows by sensor channels |
| `majority_detection_conditions` | Only facility/robot/scenario/wind groups containing all three expected noise seeds |
| `incomplete_noise_groups` | Partial groups; excluded from the majority denominator |
| `majority_fused_detected` | At least two detections within each eligible three-seed group |
| `common_detected_trial_count` | Leak pairs with finite estimates available in both modes; missing estimates are not 0 m |
| `trial_weighted_endpoint_means_m` | Mean 3D localization error over those common pairs; each mode's own end time |
| `trial_weighted_fixed_at_adaptive_end_mean_m` | Fixed-patrol estimate at the adaptive method's last measurement time |
| `by_facility_robot` | Same error definitions, separated by facility and robot |
| `procedure_confirmed` | Adaptive `approach_station_confirmed` count over leak pairs |
| `verified_3d_approaches` | Completed procedure plus the stored true-source 1.5 m proximity criterion |

Duplicate keys, unsupported facility/robot/seed values, and negative/nonfinite/non-numeric position errors raise `ValueError`. The API analyzes the supplied records; it does not claim to validate independently supplied physical labels or create missing sensor data. An empty input returns zero counts and `None` for undefined means. No episode count is inferred from a subset; the separate 1,560-row index belongs to the complete published archive.

## Verify and render

```python
from gas_facility_robot_sim import verify_archive, write_report

check = verify_archive()   # {ok, checked_files, errors}
path = write_report("work/overview.html")
```

`verify_archive()` checks declared SHA-256 values and rejects escaping/symlink paths. It is an integrity check, not a signed authenticity proof, scientific validation or rights grant. The source-only `scripts/verify_release.py` additionally checks the complete experiment matrix and release boundaries.

`write_report()` embeds fifteen saved renders and the Unitree BSD notice in one HTML file. It refuses to overwrite an existing output or write into reviewed `data/`. It performs no simulation, training, browser launch or remote request. The rendered information is archived data, not a live robot state. Source-capture identifiers remain scenario 01 / SE / seed17.

## CLI

```bash
gas-facility-sim --version
gas-facility-sim info
gas-facility-sim facilities
gas-facility-sim summarize
gas-facility-sim summarize --input my-pairs.json
gas-facility-sim verify
gas-facility-sim report --output work/overview.html
```

Use `--project /path/to/public/archive` before the subcommand to choose another archive. Exit codes: 0 success, 1 failed hash verification, 2 invalid arguments/input or filesystem error. `python -m gas_facility_robot_sim` exposes the same commands. Neither entry point starts physical research code automatically.
