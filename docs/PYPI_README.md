# Gas Facility Robot Inspection Simulator

[![Checks](https://github.com/lyullee/gas-facility-robot-sim/actions/workflows/verify.yml/badge.svg)](https://github.com/lyullee/gas-facility-robot-sim/actions/workflows/verify.yml)
[![Code: GPL-3.0-only](https://img.shields.io/badge/code-GPL--3.0--only-blue.svg)](LICENSE)

[PyPI 0.1.0a2](https://pypi.org/project/gas-facility-robot-sim/0.1.0a2/) · [GitHub release](https://github.com/lyullee/gas-facility-robot-sim/releases/tag/v0.1.0a2) · [Zenodo software archive](https://doi.org/10.5281/zenodo.25858698)

**Reusable Python analysis and archived synthetic evaluation for quadruped and humanoid gas-facility inspection.**

Compare fixed patrol with post-alarm resurvey and observation-vantage approach for Unitree Go2 and G1. The study covers five procedural facilities, primarily gas pipelines. Physics research source connects MuJoCo, fixed ONNX locomotion policies, GADEN gas dispersion, point concentration and idealized remote methane line integrals.

[한국어 설명](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/README.ko.md) · [Quick start](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/QUICKSTART.md) · [Python API](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/API_REFERENCE.md) · [User guide](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/USER_GUIDE.md) · [Results](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/RESULTS.md)

| Item | Public alpha 0.1.0a2 |
|---|---|
| Distribution / import | `gas-facility-robot-sim` / `gas_facility_robot_sim` |
| Command | `gas-facility-sim` or `python -m gas_facility_robot_sim` |
| Python / core dependencies | Python 3.11+ / standard library only |
| Included | Analysis APIs, full reviewed synthetic archive, five facility scenes, saved captures, research source |
| External physics runtime | Separately installed GADEN/DDA, robot model originals, ONNX policies; no automatic download |
| Code / original synthetic assets | GPL-3.0-only / CC BY 4.0 with retained third-party notices |

This release makes the archived study usable from a source checkout or installed wheel. It does not qualify a fresh installation of the complete physical experiment or a real robot. New policy training was not performed for v6.

<!-- readme-navigation:start -->
**On this page**

- **Scope** · [Modules and contracts](#modules-and-contracts) · [What is included](#what-is-included)
- **Getting started** · [Install](#install) · [First analysis](#first-analysis) · [Open a visual report](#open-a-visual-report)
- **Evidence and limitations** · [Recorded results](#recorded-results) · [Verification](#verification) · [Model limits](#model-limits)
- **License and citation** · [Rights and citation](#rights-and-citation)
<!-- readme-navigation:end -->

## Install

Install the released alpha from PyPI. No MuJoCo, ROS, ONNX or gas engine is needed for archive analysis.

```bash
python -m pip install gas-facility-robot-sim==0.1.0a2
gas-facility-sim info
gas-facility-sim verify
```

For a source installation or development:

```bash
git clone https://github.com/lyullee/gas-facility-robot-sim.git
cd gas-facility-robot-sim
python -m venv .venv
```

Activate with `source .venv/bin/activate` on Linux/macOS or `.\.venv\Scripts\Activate.ps1` on Windows PowerShell, then:

```bash
python -m pip install .
gas-facility-sim info
gas-facility-sim verify
```

Wheels and source archives are supplied through [GitHub Releases](https://github.com/lyullee/gas-facility-robot-sim/releases). To install a downloaded wheel offline, check its digest against the accompanying `SHA256SUMS`, then use `python -m pip install --no-index --no-deps path/to/the.whl`. The wheel contains the reviewed public source/data and notices; it contains no external physics engine or policy weights. The Zenodo DOI identifies the preserved software publication, not independent physical validation.

## First analysis

The same functions can be called from your application, notebook or script without starting a server or simulator:

```python
from gas_facility_robot_sim import load_trials, summarize_trials

trials = load_trials()                 # bundled v6 paired-record JSON
result = summarize_trials(trials)      # pure analysis of supplied records
print(result["paired_comparisons"])    # 780
print(result["procedure_confirmed"])   # 632
print(result["verified_3d_approaches"]) # 441

pipeline = [r for r in trials if r["facility"] == "gas_pipeline"]
for row in summarize_trials(pipeline)["by_facility_robot"]:
    print(row["robot"], row["fixed_endpoint_error_m"], row["adaptive_endpoint_error_m"])
```

The pipeline output retains the worse adaptive localization: Go2 approximately `0.325 → 0.506 m`, G1 `0.267 → 0.460 m`. You can pass your own unique v6-format records or a subset. A partial set of noise seeds is explicitly excluded from majority-condition counts. See the [API contracts](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/API_REFERENCE.md) and [complete example](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/examples/first_analysis.py).

## Modules and contracts

| Module / function | Input | Output and units |
|---|---|---|
| `archive.load_trials(path=None, root=None)` | Optional v6 JSON file or explicit public project root | Paired record list; missing estimates remain `null`/`None` |
| `analysis.summarize_trials(records)` | Unique complete records or a subset | Counts, eligible three-seed majority groups, matched endpoint/equal-time errors in m |
| `archive.facility_catalog(root=None)` | Optional explicit public archive root | Five scene/collision paths, facility definitions and 12 source coordinates per facility, m |
| `archive.verify_archive(root=None)` | Public archive root or installed bundle | Declared payload hash check; not a signature or legal certification |
| `report.write_report(output, root=None)` | New HTML output path | Standalone offline report with 15 saved renders and retained Unitree attribution |
| `runtime/`, `research/` adapters | Separately supplied physical runtime and versioned inputs | Physical execution/research code; fresh-environment full replay remains unqualified |

The installed APIs use the same reviewed archive as the repository. They can be combined with other software without importing physics libraries. The project does not silently replace the external gas runtime with a different model.

## Open a visual report

```bash
gas-facility-sim report --output work/inspection-report.html
```

Open the generated file in a browser. It contains the five facility views, saved Go2/G1 final-pose images and position-error comparisons. All images are embedded; no CDN or web server is needed. These are archived captures, not a live physics run. Existing output files are not overwritten.

![Procedural pipeline facility](https://raw.githubusercontent.com/lyullee/gas-facility-robot-sim/v0.1.0a2/docs/images/gas_pipeline-facility.png)

| Saved Go2 pose | Saved G1 pose |
|---|---|
| ![Go2](https://raw.githubusercontent.com/lyullee/gas-facility-robot-sim/v0.1.0a2/docs/images/gas_pipeline_go2_final.png) | ![G1](https://raw.githubusercontent.com/lyullee/gas-facility-robot-sim/v0.1.0a2/docs/images/gas_pipeline_g1_final.png) |

Poses are from the predetermined scenario 01, SE wind, seed17, not success-selected examples. Unitree model attribution and its complete BSD notice accompany the images.

## Recorded results

Five facilities × 12 leaks × two wind vectors at **30 g/h methane**, plus a non-leak condition per facility/wind. Facilities are pipeline, regulation/metering, tank storage, compression and vaporizer/supply. Dense-plant and historical Galp/Rotterdam scans are excluded from the active benchmark.

| Quantity | Recorded result | Meaning |
|---|---:|---|
| Environments | 130 | 120 leak + 10 non-leak combinations |
| Paired comparisons | 780 | 130 × two robots × three sensor-noise seeds; two methods per pair |
| Leak / non-leak pairs | 720 / 60 | Shared pre-alarm patrols; not independent physical runs per method |
| Initial fused detection | 224/240 in both methods | Majority of three seeds, across 120 leak environments × two robots |
| Resurvey/vantage confirmation | 632/720 | Three resurvey stations, observation-vantage arrival and confirmation |
| Procedure plus true 3D proximity | 441/720 | Final sensor within 1.5 m of the prescribed source after procedure completion |
| Non-leak alarms | 0/60 per method | Synthetic test result; not an estimated field false-alarm rate |
| Episode index | 1,560 rows | Two records per pair, not independent worlds or complete policy-training data |

The first alarm is identical by construction because the two methods share patrol until alarm. Over the 672 pairs with estimates in both methods, trial-weighted endpoint error is **0.792 → 0.422 m**. At the same measurement time it is **0.471 → 0.422 m**. Pipeline errors increase for both robots. Full per-facility results and denominators are in [RESULTS.md](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/RESULTS.md), with [METHODS.md](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/METHODS.md) defining each metric.

## Verification

From a source checkout after installation:

```bash
python scripts/verify_release.py
python -m unittest discover -s tests -v
gas-facility-sim summarize
```

CI checks archive consistency, public API contracts, an actual wheel installation outside the checkout, and the offline report. Tests distinguish incomplete noise groups, duplicate pairs and missing estimates. [Validation](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/VALIDATION.md) separates software/artifact checks, existing-runtime integration and unperformed field validation.

## What is included

```text
src/gas_facility_robot_sim/  composable archive, analysis, report and CLI modules
data/facilities/            five procedural GLB/XML/grid/source/task inputs
data/results/               v6 paired records, exports, protocol and provenance
runtime/ research/          historical and current external-runtime source
reporting/                  preserved report generators with historical dependencies
examples/ tests/ scripts/   executable examples, contract tests, archive checks
docs/ environment/ LICENSES/ guides, limits, fixed external references and notices
```

See the [documentation index](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/README.md), [system description](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/SYSTEM_OVERVIEW.md), [change record](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/CHANGELOG.md) and [research continuation guide](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/CONTINUATION.md). The wheel bundles only manifest-reviewed public files, retaining sources and license notices. It does not bundle your working directory, download cache, private material or an external executable.

## Model limits

Facilities are hypothetical procedural scenes. Flow is a steady potential-flow approximation; turbulence, buoyancy and calibrated field sensor behavior are not validated. Localization uses exact robot position and 977 candidates including the true source. Vantage arrival is not proof of true-source proximity. The 1.5 m threshold is an evaluation rule, not a safe approach distance. v6 covers ground locomotion, not qualified stair or ladder access. No new v6 locomotion training or complete fresh-environment replay was performed. See [LIMITATIONS.md](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/LIMITATIONS.md) and [external runtime integration](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/EXTERNAL_RUNTIME.md).

## Rights and citation

Maintainer: **Ugwiyeon Lee (lyullee)**. Original project code: [GPL-3.0-only](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/LICENSE). Original synthetic geometry, numeric results and prose: CC BY 4.0 within [LICENSE_SCOPE.md](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/LICENSE_SCOPE.md). Unitree-derived render appearance retains its vendor BSD notice. External components retain their own rights. See [THIRD_PARTY_NOTICES.md](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/THIRD_PARTY_NOTICES.md), [asset provenance](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/ASSET_PROVENANCE.md) and [license review](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/docs/LICENSE_AUDIT.md).

GADEN/DDA source, compiled libraries, policy weights, original robot meshes, third-party site scans, fonts and existing PDFs are excluded. The source/wheel release does not authorize a future bundled external runtime. This is independent research software, not an official Unitree, MAPIR or institutional product. Cite the exact version/commit using [CITATION.cff](https://github.com/lyullee/gas-facility-robot-sim/blob/v0.1.0a2/CITATION.cff), and cite upstream methods separately where used.
