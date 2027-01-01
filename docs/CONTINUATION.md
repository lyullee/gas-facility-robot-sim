# Research continuation and handoff

## Current reusable boundary

The public package provides independently callable archive loading, subset-aware paired analysis, facility metadata, integrity checks and offline reports. It includes the reviewed synthetic input/result archive. The historical physical engine source stays in `runtime/` and `research/`, with external dependencies separately installed.

Software version 0.1.0a1 identifies this public interface. The recorded physical study is still v6; packaging and documentation changes did not run new gas trials or retrain a policy.

## Priorities

1. **Pipeline localization:** retain the worse adaptive errors and matched-time comparison as the baseline. Test information-value selection, sensor height, candidate bias and stopping criteria before claiming improvement.
2. **Portable physical replay:** replace historical absolute deployment paths with a versioned external-runtime configuration, test one pilot from a fresh environment, and retain the original input hashes. Do not copy GADEN/DDA, weights or robot mesh originals into the public package.
3. **Scientific evidence:** quantify position/sensor error, wind variability, finite candidate advantage and held-out source locations; then obtain independent physical references and field calibration.
4. **Learning-data completeness:** define full controller observations/actions and beam metadata, record them under a versioned schema, and group shared physics prefixes/facility/source variants together when splitting data.
5. **Real deployment:** evaluate payload, communications, terrain/stairs and applicable site safety requirements separately. Archive-vantage success does not supply field certification or safe approach distance.

## Maintain a public release

Run source integrity checks, API tests and an isolated wheel smoke test. Update the reviewed manifest after intentional source changes. Build only the project source/data package; retain all license files. Attach wheel/source archives and hashes to GitHub Releases. PyPI or DOI registration is a separate action and must not be advertised until actually completed.
