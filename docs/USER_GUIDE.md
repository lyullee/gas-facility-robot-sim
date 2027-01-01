# User guide

## Choose a workflow

| Goal | Requirement | Start |
|---|---|---|
| Recalculate and reuse study results | Installed standard-library package | [API](API_REFERENCE.md), `examples/first_analysis.py` |
| View facilities, robot captures and comparisons | Installed package and a browser | `gas-facility-sim report --output work/report.html` |
| Inspect original source/input consistency | Source checkout | `python scripts/verify_release.py` |
| Prepare a new physical experiment | Separately installed external runtime/models/policies | [Integration](EXTERNAL_RUNTIME.md), [reproduction scope](REPRODUCIBILITY.md) |

Installation instructions are in [QUICKSTART.md](../QUICKSTART.md). The English README is the primary public introduction; [README.ko.md](../README.ko.md) preserves Korean explanation and links to the [Korean guide](USER_GUIDE_KO.md).

## Read the results correctly

The condition CSV counts a majority of three sensor-noise repetitions; the trial CSV repeats records across methods and sensor channels. Its row count is not an independent experiment count. The JSON pairs `fixed` and `adaptive` under one unique trial key.

An observation-vantage arrival is distinct from approaching the actual prescribed leak. Position error is the 3D distance between the estimated and prescribed source, in m, not robot path-tracking error. Missing estimates must not become 0 m. Method-endpoint and matched-measurement-time comparisons answer different questions.

`data/results/learning-episode-index.csv` is a catalogue of 1,560 method records. It refers to raw traces not all included in this release. Complete 50 Hz policy observations/actions, adaptive beam channels and synchronized imagery are unavailable. It is not immediately usable as a complete independent RL training dataset.

## Work with facilities and the external engine

`facility_catalog()` exposes existing GLB, collision XML and prescribed source definitions. These are hypothetical archetypes. Numerical geometry, collision and gas-grid files are retained with provenance; an attractive render does not prove matching field physics.

Use `scripts/prepare_local_inputs.py --work work/replay-inputs` from a checkout to create an empty external-runtime input area. It refuses nonempty targets. Follow the external-runtime guide, check version/policy hashes, and use a single facility/robot pilot before a whole-matrix run. The installed analysis API intentionally remains usable without that environment.

## Report a problem or continue development

Include the commit/version, Python version, command, facility/scenario and sanitized error. Exclude credentials and internal site data. Keep changed experiments separate from immutable v6 records. The [continuation guide](CONTINUATION.md) records the remaining engineering work and evidence boundaries.
