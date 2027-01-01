# Verification and evidence

The public source edition separates three levels of evidence:

1. **Offline artifact verification:** release hashes, original included input hashes, matrix completeness and agreement between archived JSON and independently exported condition tables.
2. **Existing-runtime integration check:** the project C++ adapter compiled and loaded against the separately installed GADEN runtime. This did not run a new physical experiment.
3. **Physical and field validation:** full replay from a fresh environment and real robot/sensor/site validation remain outside the completed checks.

```bash
python scripts/verify_release.py
python -m unittest discover -s tests -v
```

Four archive tests check majority detection against the condition export, retained pipeline error deterioration, two-method episode grouping, and saved aggregate agreement. Eight additional public-API tests check installed archive behavior, partial noise groups, duplicate keys, absent/nonfinite estimates, pipeline subsets, scene resources and attributed non-overwriting reports. Install the project first with `python -m pip install .`.

CI builds and installs the wheel, then runs an isolated interpreter outside the checkout to verify bundled data, hashes, CLI availability and an HTML report without importing MuJoCo/ONNX. The matrix covers Python 3.11 and 3.13 on Linux and Windows. This tests the actual artifact rather than relying only on source-directory imports. The integrity checker also validates the 780-pair matrix and declares the five omitted recomputable wind caches.

- [Detailed local verification record](docs/VALIDATION.md)
- [Current GitHub CI runs](https://github.com/lyullee/gas-facility-robot-sim/actions/workflows/verify.yml)
- [Model scope and limitations](LIMITATIONS.md)
- [Experiment protocol](data/results/protocol.json)
- [Archived experiment provenance](data/results/run-manifest.json)

Passing these checks establishes consistency of the published artifacts. It does not establish field accuracy, gas-safety certification or permission to redistribute unbundled components.
