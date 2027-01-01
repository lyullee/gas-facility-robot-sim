# Production publication and clean installation — 0.1.0a2

- [PyPI package and exact version](https://pypi.org/project/gas-facility-robot-sim/0.1.0a2/)
- [Zenodo software record, DOI 10.5281/zenodo.25858698](https://doi.org/10.5281/zenodo.25858698)
- [Immutable GitHub release](https://github.com/lyullee/gas-facility-robot-sim/releases/tag/v0.1.0a2)
- [Successful publish and production-install workflow](https://github.com/lyullee/gas-facility-robot-sim/actions/runs/53094264015)

The release source commit is `52ffbc50fa076448a07f1b04fab4fd639c5cc6b8`. The tag, published distributions and Zenodo files are preserved; main may additionally contain these post-publication evidence documents. Use the release tag when reproducing exact distribution hashes.

## What was installed and run

Two independent checks created a new virtual environment, installed the exact package from **production PyPI**, with pip cache disabled, then executed an isolated interpreter outside the source checkout. Both used the installed wheel's bundled public archive. No external physics runtime was imported.

| Environment | Interpreter | Result | Machine-readable evidence |
|---|---|---|---|
| Windows | Python 3.12.16 | Passed | [Windows receipt](evidence/pypi-install-0.1.0a2-windows.json) |
| GitHub-hosted Linux | Python 3.12.16 | Passed | [Linux receipt](evidence/pypi-install-0.1.0a2-linux.json) |

The checks exercised package import/version, CLI version, data loading, five facility definitions, all declared payload hashes, paired-result analysis, and standalone HTML generation with fifteen embedded saved renders. Windows additionally ran the wheel's bundled `examples/first_analysis.py` and the installed `gas-facility-sim` executable directly.

Expected example outputs were reproduced: **780 pairs**, majority fused detection **224/240 per method**, procedure confirmation **632**, and verified 3D proximity **441**. The pipeline subset retained the worse adaptive errors. The generated HTML views archived results and poses; no new physical experiment or training is represented by these checks.

## Distribution identity

The downloaded production PyPI wheel matched its PyPI JSON digest and the GitHub/Zenodo distribution:

```text
gas_facility_robot_sim-0.1.0a2-py3-none-any.whl
SHA-256: 5dd2d1381e078dd8c1a646b6715cbd807f458b2c938956a0ca07eb0af5657d6a

gas_facility_robot_sim-0.1.0a2.tar.gz
SHA-256: bcaccbaf6fbb4959e1baa66992a94d295a7ab6347dd61e265a78597e59173202
```

GitHub's server-reported asset digests matched the local files. Zenodo's public file sizes and reported MD5 checksums matched the same uploads. `SHA256SUMS` is distributed alongside the two files. The wheel has no third-party runtime requirements; external GADEN/DDA, weights and vendor mesh originals remain excluded.

## Reproduce the registry check

```bash
python scripts/check_registry_install.py --version 0.1.0a2 --work /new/empty/work-directory --output receipt.json
```

Choose a new empty directory appropriate to your OS. The script contacts `https://pypi.org/simple` explicitly and compares the downloaded wheel with the production JSON API. It does not install from a local wheel or rely on the source checkout for imports.

Source/artifact tests are separate evidence: the release also passed the twelve archive/API tests and Linux/Windows Python 3.11/3.13 source verification matrix. These software checks do not establish field accuracy, fresh-environment full physical replay or real robot certification.
