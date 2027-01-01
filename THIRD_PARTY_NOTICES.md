# Third-party notices and references

This is a source-and-results release. A reference is not a bundled copy or a grant to any separate artifact. All component revisions below are the revisions used by the recorded runtime, not the latest upstream version.

## GADEN core — external installation only

- Project: [MAPIRlab/gaden_core](https://github.com/MAPIRlab/gaden_core)
- Commit: `1a20e35cd5f174ae9675a2ae3c796137a05c4ee5`
- License evidence: [pinned GPL v3 text](https://github.com/MAPIRlab/gaden_core/blob/1a20e35cd5f174ae9675a2ae3c796137a05c4ee5/LICENSE); verbatim copy in `LICENSES/GPL-3.0.txt`.
- Use: project-authored C++ bridge directly includes GADEN headers and links its library. Project code is distributed under GPL-3.0-only; no external GADEN source or compiled library is bundled.
- DDA submodule: [PepeOjeda/DDA](https://github.com/PepeOjeda/DDA/tree/f0b0675dc39a37a59c0a5c8e5d81efd4957d0c4e), commit `f0b0675dc39a37a59c0a5c8e5d81efd4957d0c4e`. No explicit license grant was found in the inspected pinned tree or inspected headers. **DDA code and any compiled runtime containing it are excluded.** A parent repository's GPL file does not establish a separate submodule owner's grant.
- Other inspected dependencies: yaml-cpp `2f86d13775d119edbb69af52e5f566fd65c6953b` (MIT); Boost.Compute `763f995ed15661701a6ade23159c31747711ed31` (Boost Software License 1.0); GLM `6f14f4792a0cde5d0cf2c910506724d61cb95834` (MIT option in its dual text); vendored libbsc (Apache-2.0, including its own nested component notices). These are not bundled. See the external manifest and obtain their full notices with any independent installation.

## Unitree robot models — originals external, appearance in renders

- Project: [unitreerobotics/unitree_mujoco](https://github.com/unitreerobotics/unitree_mujoco/tree/1eb6642e3f3fdfb7fb13a9794fd6a2dd93ea0e7d)
- Commit: `1eb6642e3f3fdfb7fb13a9794fd6a2dd93ea0e7d`
- Original paths: `unitree_robots/go2/go2.xml` and its `assets`; `unitree_robots/g1/g1_29dof.xml` and its `meshes`.
- Root license: [BSD-3-Clause](https://github.com/unitreerobotics/unitree_mujoco/blob/1eb6642e3f3fdfb7fb13a9794fd6a2dd93ea0e7d/LICENSE).
- Copyright (c) 2016-2024 HangZhou YuShu TECHNOLOGY CO.,LTD. ("Unitree Robotics"). All rights reserved.
- Full conditions and disclaimer: `LICENSES/Unitree-BSD-3-Clause.txt`. Retain that file with the robot-derived rendered images in `docs/images/`.
- Changes for renders: simulated joint poses and world transforms; project-authored gas-sensor marker, camera, procedural facility, caption and composition. No endorsement by Unitree is implied.
- Model originals, exported robot GLBs, binary MuJoCo models and mesh directories are not bundled. The root vendor grant was located; no model-folder override was found in the pinned tree. Other source files in the broader repository have additional notices, including Apache-2.0 in simulator sources. A root BSD notice is not used to relabel all of those files.

## Existing Go2 locomotion policy — external only

- Provider: `diasAiMaster`, [unitree-go2-velocity-flat](https://huggingface.co/diasAiMaster/unitree-go2-velocity-flat/tree/9a723b7ab0784cd86abb942836aa1f208ddde891).
- Revision: `9a723b7ab0784cd86abb942836aa1f208ddde891`.
- Pinned model card declares `license: bsd-3-clause`. The inspected tree has no separate complete license/copyright file. Preserve the model card and seek any missing author notice before packaging a weight distribution; the metadata alone is not substituted with an invented copyright holder.
- Required external files: `policy.onnx`, `policy.onnx.data`, `params/deploy.yaml`. Their actual runtime hashes are in `environment/policy-hashes.json`. The `.onnx.data` sidecar must not be overlooked.
- The policy provider reports PPO training; this project did not perform that training. No weight/checkpoint is bundled.

## Existing G1 locomotion policy — external only

- Project: [unitreerobotics/unitree_rl_mjlab](https://github.com/unitreerobotics/unitree_rl_mjlab/tree/1425b15f73bd4095f0df53709d7c389c3eb9e790).
- Commit: `1425b15f73bd4095f0df53709d7c389c3eb9e790`.
- Exact root license is named **`LICENCE`**, not `LICENSE`: [Apache-2.0 text](https://github.com/unitreerobotics/unitree_rl_mjlab/blob/1425b15f73bd4095f0df53709d7c389c3eb9e790/LICENCE). It retains Isaac Lab attribution; the verbatim copy is `LICENSES/Unitree-RL-Mjlab-Apache-2.0.txt`.
- Policy and config paths: `deploy/robots/g1/config/policy/velocity/v0/exported/policy.onnx` and `.../params/deploy.yaml`.
- The root grant was found, but separate training-data rights and a weight-specific grant were not independently established. This repository lists source and hashes, without redistributing the policy, training framework or its many vendored binaries.

## Wind-vector provenance

- Reference repository: [wsdaniels/DLQ](https://github.com/wsdaniels/DLQ/tree/d289f32264d2d32045a1d486670af9a6dd136c80), commit `d289f32264d2d32045a1d486670af9a6dd136c80`.
- Root code license: MIT, Copyright (c) 2026 William Daniels. Full text: `LICENSES/DLQ-MIT.txt`.
- This project retained two derived numeric wind vectors as synthetic test parameters. It does **not** distribute the METEC/ADED raw dataset or claim that a repository code license proves the rights of every upstream experimental dataset. It does not validate the gas model against METEC experimental concentration measurements.

## Historical external facilities — not distributed

- [Galp Refinery - Leça da Palmeira (Abandoned)](https://sketchfab.com/3d-models/galp-refinery-leca-da-palmeira-abandoned-6f70ca0e8b254ab58588c600b3b7f4e6), VirtualPhoto3D (`johnagotinho`): Sketchfab's inspected model metadata states CC BY 4.0. An eventual derivative release must credit the author, link source and license, and identify scaling/cropping/simplification and other changes. Galp original files and derivatives are excluded from this release because they are outside the current five-facility scope.
- [Moving Atoms Rotterdam sample](https://movingatoms.ai/lidarsample/?scene=rotterdam): no explicit reusable download/redistribution grant was established from the inspected sample page/local provenance. IFC, scan meshes, textures and their derivative historical plant scenes are excluded. Public accessibility alone is not treated as an open license.

## Libraries, fonts, reports and web assets

`environment/python-packages.json` lists 45 observed Python distributions; it is an inventory, **not a complete transitive image SBOM**. Examples include MuJoCo (Apache-2.0), ONNX Runtime (MIT), NumPy/SciPy (BSD-family plus bundled notices), trimesh (MIT), Pillow (HPND family), and optional historical IfcOpenShell (LGPL-3.0-or-later). These wheels/native libraries are not bundled. Any wheel/image distribution needs the actual component and native-library notices, including linked BLAS, libbsc, compilers and multimedia libraries.

No Windows font file, downloaded government PDF, paper PDF, commercial standard, third-party marketing image, video or audio is distributed. Text rasterized in representative images is not a font-file distribution; renderer scripts may name installed fonts but do not grant permission to copy them to a Linux server. See [Microsoft font FAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq) for font-file and document-embedding distinctions. No existing PDF has been declared cleared for public distribution.

No generated legacy HTML viewer is bundled. Historical source templates in `reporting/` contain references to Three.js 0.160.1 (MIT); using or bundling that library later requires retaining its own [license](https://github.com/mrdoob/three.js/blob/r160/LICENSE). CI refers to GitHub Actions by pinned commit, without copying their source.
