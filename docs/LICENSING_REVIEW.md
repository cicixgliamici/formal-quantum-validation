# Licensing review for release preparation

Status reviewed: 2026-12-08. No project license file or package license declaration
was found. This review does not select, grant, or change a license.

## Project material and decisions required

The owner must decide the intended license and confirm authority over the source,
documentation, generated examples, and bundled PDFs before an academic release
is distributed with reuse permissions. Confirm contributor consent where needed,
and check the provenance of any copied/adapted code and figures. Git authorship
alone does not establish ownership or clear third-party rights.

Public repository visibility is not a general permission to reuse the work.
[GitHub's licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)
describes the default copyright position and the separate platform viewing/forking
permissions. The release checklist therefore treats the owner's licensing
decision as unresolved. No license classifier, SPDX identifier, or license field
has been invented in the package or citation metadata.

Review both bundled academic PDFs, their figures, quotations, and references:
[research project](RESEARCH_PROJECT.pdf) and [survey](QUANTUM_COMPUTING_SURVEY.pdf).
They are not automatically covered by a future code license. This audit has not
established the right to redistribute every embedded item.

## Dependency inventory and redistribution scope

The following is a starting inventory, not a complete transitive license bill of
materials or a compatibility opinion. Pins are authoritative in
[Python constraints](../constraints-python312.txt),
[plotting constraints](../constraints-benchmarks-python312.txt),
[Lake manifest](../lake-manifest.json), and [Coq pins](../coq/toolchain.env).

| Component | Observed license evidence | Release consideration |
| --- | --- | --- |
| Qiskit 2.4.0 | Installed distribution metadata: Apache-2.0; [upstream license](https://github.com/Qiskit/qiskit/blob/2.4.0/LICENSE.txt) | Retain applicable license/notice material when redistributing covered code or binaries |
| NumPy 2.3.5 | Installed distribution license: BSD conditions plus bundled-component notices; [upstream license](https://github.com/numpy/numpy/blob/v2.3.5/LICENSE.txt) | Binary wheel inventory also includes numerical/runtime libraries; preserve their separate notices |
| Matplotlib 3.10.8 (optional plotting) | Installed distribution includes Matplotlib/PSF-derived and bundled notices; [upstream license](https://github.com/matplotlib/matplotlib/blob/v3.10.8/LICENSE/LICENSE) | Include applicable notices if shipping the dependency; inspect bundled fonts and libraries for an artifact bundle |
| mathlib, pinned revision | Local fetched LICENSE: Apache-2.0; [upstream at pin](https://github.com/leanprover-community/mathlib4/blob/520045ab14e26149ee970e2e617ca04b09bde5d6/LICENSE) | mathlib's dependent Lean packages have separate licenses |
| SQIR, pinned revision | Local fetched LICENSE.md: MIT, with named copyright holders; [upstream at pin](https://github.com/inQWIRE/SQIR/blob/134fb942265091baa3e3972f78f72da41827351f/LICENSE.md) | Retain copyright and permission text for redistributed covered material |
| Lean 4.32.1 | [Pinned license text](https://github.com/leanprover/lean4/blob/v4.32.1/LICENSE): Apache 2.0 | Inspect bundled runtime and other third-party notices when distributing the toolchain |
| Coq 8.19.2 | [Pinned license text](https://github.com/rocq-prover/rocq/blob/V8.19.2/LICENSE): GNU LGPL 2.1 | Review compiler/library distribution contents and applicable source/notice obligations before bundling |
| QuantumLib 1.7.0 | [Pinned license](https://github.com/inQWIRE/QuantumLib/blob/v1.7.0/LICENSE): MIT, explicitly excluding LGPL-covered `Complex.v` | Preserve both the MIT attribution and the exception; do not describe the entire library as MIT-only |
| Additional Lake packages at manifest revisions | Local fetched LICENSE files: Apache 2.0 for aesop, batteries, importGraph, LeanSearchClient, plausible, proofwidgets, Qq; MIT for Cli | Preserve their individual notices if distributing dependencies; this inventory does not include every bundled subcomponent |
| OCaml, opam, Python, packaging/test/plotting dependencies and bundled libraries | Full distribution inventory still required | Review exact installed source/binary license files before bundling a toolchain or container |

Local `.lake/`, `.venv/`, and `build/SQIR/` are ignored, not vendored release
sources. Installing dependencies from upstream and redistributing their binaries
are different release activities. A future source archive, wheel, container, or
benchmark bundle must be reviewed according to what it actually contains.
The benchmark source snapshot includes project sources and documentation, not
binary toolchains; its rights still depend on the project licensing decision.

After owner approval, add the chosen text, consistent package/citation metadata,
and any required attribution/NOTICE material. Do not copy dependency licenses
into a new project license or assume one permissive dependency license covers
the whole repository.
