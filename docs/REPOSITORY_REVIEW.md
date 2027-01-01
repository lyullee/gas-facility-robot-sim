# Account-wide review and corrective scope

## What was actually reviewed

The earlier upload examined six related repositories. That was a sample and did not establish that the new repository matched the account's overall software-publication practices.

The corrective review enumerated **44 public repositories**, retrieved their current root README and recursive file trees, and recorded their source-tree identity. No retrieval failed. Excluding the account profile, website and this project leaves **41 other software repositories** for the software-convention comparison. This is a documentation/structure review of all public repositories, not a claim to have executed or validated all their scientific implementations.

Snapshot metadata and item-by-item results are in [repository-conventions.json](evidence/repository-conventions.json). Additional representative technical/installation examples were read from PressureVesselCore, PipingCore-H2, RotorVibe and Monitoring Diagnostics Toolkit, alongside the original six.

## Concrete omissions and corrections

| Item | Initial upload | Corrective implementation |
|---|---|---|
| Primary introduction | Mostly Korean prose with a short English summary | English default README; full Korean README retained with language links |
| Software identity | Repository name and loose scripts | Explicit distribution `gas-facility-robot-sim`, import `gas_facility_robot_sim`, CLI `gas-facility-sim`, Python/version metadata |
| Installation | Clone and run individual scripts | Actual `pip install .`, wheel build, isolated installed-data and CLI checks |
| Reusable modules | Script-only loading/aggregation | Callable archive/analysis/catalog/verification/report modules with documented inputs, outputs, units and failure semantics |
| First user result | JSON-only script output | Executable API example and one-file offline visual report using the preserved archive |
| Portability proof | Checks inside a Linux source copy | Installed wheel checked outside checkout; Linux/Windows and Python 3.11/3.13 CI |
| Research handoff | Many preserved historical scripts | Current API boundary and explicit continuation priorities; historical code identified separately |
| Release identity | Main-branch source upload | Versioned alpha package, citation metadata, wheel/source archives and hashes through GitHub Releases |

At the review snapshot, **33/41** other software repositories had a root `pyproject.toml`, **36/41** had one at any depth, **34/41** had root citation metadata and **32/41** had CI workflow files. These are descriptive counts, not a rule that every research archive needs a Python package. The actual need here is a clear, working public entry point and reusable functions with a bounded claim.

## Practices not copied blindly

Existing repositories use different rights policies, engines and publication stages. This project keeps its own GPL/asset conditions and external GADEN/DDA boundary. It does not inherit someone else's validation results, dependencies, DOI, PyPI version, standards authority or all-rights-reserved notice. Eight-language navigation on the profile/website is not represented as a universal requirement for every software repository; this project supplies English and Korean.

The original v6 source inputs and results remain the recorded baseline. Packaging, API and presentation corrections do not count as new physical experiments, independent field validation or trained control policies.
