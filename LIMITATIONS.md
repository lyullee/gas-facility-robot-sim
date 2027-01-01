# Model scope and limitations

This is a research source edition for pre-deployment evaluation, not a certified robot controller or field-validated gas inspection product.

| Boundary | Meaning |
|---|---|
| Facilities | Five synthetic, procedurally authored archetypes; not as-built industrial sites |
| Robot motion | Simulated Go2/G1 with fixed pre-existing ONNX policies; v6 is ground locomotion, not validated stair/ladder access |
| Gas | Methane at 30 g/h under two fixed ambient wind vectors; no independent turbulent weather replications |
| Flow | Steady potential-flow approximation with partial-cell conductivity; not validated turbulent CFD or cryogenic dense-gas physics |
| Sensors | Idealized point concentration and TDLAS line integrals; field calibration, reflection variability and localization errors remain unverified |
| Inverse estimate | 977 known surface candidates include the true source; this is easier than unconstrained discovery of an unknown defect |
| Detection comparison | Shared pre-alarm patrol means first fused detection is identical by design; resurvey does not demonstrate better initial detection |
| Localization | Aggregate endpoint error decreases, but pipeline errors increase for both robots; equal-time comparison is reported separately |
| Approach | Arrival at an estimated observation position differs from being within 1.5 m of the true source; 1.5 m is a test threshold, not a safe standoff |
| Learning data | 1,560 indexed records share physical prefixes and lack complete 50 Hz observations/actions and synchronized imagery; no new v6 policy training |
| Reproduction | Archived results can be checked offline; full fresh-environment physical reproduction has not been qualified |
| Rights | External runtime, weights, mesh originals and scans are not bundled. A source release does not clear a future binary/image distribution. |

See [methods](docs/METHODS.md), [results](docs/RESULTS.md), [reproducibility](docs/REPRODUCIBILITY.md) and [license audit](docs/LICENSE_AUDIT.md) for the evidence and exact scope.
