# External runtime integration

This repository distributes **only project-authored adapters**, not GADEN, DDA, robot mesh originals, ONNX weights or a prebuilt runtime image. No download or third-party source build occurs during the default result-summary and verification commands.

## Installation boundary

1. Obtain GADEN, its dependencies, Unitree robot models and the two policies independently from the pinned references in `environment/external-dependencies.json`. Review their terms for the intended installation and use.
2. Build/maintain that external environment separately. This repository does not resolve or override the missing DDA license grant.
3. Give the adapter the paths to that existing environment. The bridge links an already-built GADEN library; it does not run GADEN's source build or initialize submodules.

Example for an already configured Linux environment:

```bash
cmake -S runtime -B work/adapter-build \
  -DGADEN_SOURCE_DIR=/opt/gaden \
  -DGADEN_BUILD_DIR=/opt/build/gaden
cmake --build work/adapter-build --target pipe_gaden
```

`fmt`, Eigen and zlib development packages must also already be installed. Their package manager installation is outside this source-only repository. The project bridge is GPL-3.0-only; this command is an integration example, not permission to redistribute the resulting linked library.

The archived research runtime uses these historical absolute paths:

| Path | Externally supplied content |
|---|---|
| `/opt/gaden` | pinned GADEN checkout and its separately obtained headers/dependencies |
| `/opt/build/gaden` | externally built `libgaden.so` and dependent libraries |
| `/opt/bridge/gaden_bridge.cpp` | this repository's bridge source |
| `/opt/unitree/unitree_robots` | pinned vendor robot XML/meshes |
| `/opt/policy` | Go2 ONNX + external data + deploy configuration |
| `/opt/policy-g1` | G1 ONNX + deploy configuration |
| `/app/mission.py` | this repository's runtime source |

`research/review_wind.py` compiles a project-authored spatial-wind adapter **against** the already installed external libraries. Its `-I.../DDA/...` argument is a header search path, not a bundled copy. Compilation still uses that external dependency and does not settle the upstream licensing question.

## Redistribution boundary

- Publishing these project-authored source adapters, dependency names, version hashes, links and path configuration does not itself copy DDA code into the repository.
- Do not add external headers, GADEN source checkouts, generated `.so`/`.mjb`, policy weights, model mesh archives or a Docker image to this release without a new artifact-specific rights review.
- Static or dynamic linking is not treated as a GPL exemption. Keep the project GPL notice; distributing a linked binary may require Corresponding Source and applicable upstream notices. Resolve the DDA grant before distributing a runtime that contains it.
- Moving GADEN to a separately deployed process could change the technical boundary, but an IPC protocol has **not** been implemented or reviewed here. It is not advertised as a licensing workaround.

The historical automatic-download Dockerfile has intentionally not been copied into the public package. Its original remains in the private development workspace. Offline data inspection remains available regardless of external runtime installation.
