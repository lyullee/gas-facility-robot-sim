# Quick start

Use Python 3.11 or newer. The archive/analysis/report APIs need no third-party runtime package or gas engine.

Install the published alpha directly:

```bash
python -m pip install gas-facility-robot-sim==0.1.0a2
gas-facility-sim info
gas-facility-sim report --output inspection-report.html
```

For a source checkout:

```bash
git clone https://github.com/lyullee/gas-facility-robot-sim.git
cd gas-facility-robot-sim
python -m venv .venv
```

Activate on Linux/macOS with `source .venv/bin/activate`, or in Windows PowerShell with `.\.venv\Scripts\Activate.ps1`.

```bash
python -m pip install .
gas-facility-sim info
gas-facility-sim verify
gas-facility-sim summarize
gas-facility-sim report --output work/inspection-report.html
```

Open `work/inspection-report.html` in your browser. It embeds five facility views and ten robot captures, with archived results and attribution. It does not start a live physics run. Existing output files are not replaced.

For offline installation, download a wheel and its `SHA256SUMS` from [GitHub Releases](https://github.com/lyullee/gas-facility-robot-sim/releases), check the digest, then:

```bash
python -m pip install --no-index --no-deps path/to/gas_facility_robot_sim-0.1.0a2-py3-none-any.whl
```

The command and bundled archive work outside the source directory. If the shell cannot find the command, use `python -m gas_facility_robot_sim` with the same interpreter that installed it.

## First Python call

```python
from gas_facility_robot_sim import load_trials, summarize_trials

summary = summarize_trials(load_trials())
print(summary['paired_comparisons'])  # 780
```

See [API contracts](docs/API_REFERENCE.md) and [the complete example](examples/first_analysis.py) for subsets, units and missing estimates. To check the source checkout after installation:

```bash
python scripts/verify_release.py
python -m unittest discover -s tests -v
```

## Find inputs and evidence

| Need | Location |
|---|---|
| Meaning of 780 pairs / 720 leak pairs / 1,560 index rows | [Methods](docs/METHODS.md) |
| Per-facility/robot detection and localization | [Results](docs/RESULTS.md) |
| Procedural scene and prescribed releases | `data/facilities/<facility>/` or `facility_catalog()` |
| Spreadsheet comparisons | `data/results/condition-comparison.csv`, `trial-comparison.csv` |
| Saved simulation-pose captures | `docs/images/` |
| Prepare a new physical run | [External integration](docs/EXTERNAL_RUNTIME.md), [reproduction scope](docs/REPRODUCIBILITY.md) |

Full raw traces, external GADEN/DDA, vendor mesh originals and ONNX weights are not bundled. Fresh-environment whole-matrix physics replay and real robot validation remain separate tasks. [한국어 안내](README.ko.md)
