# Formal Quantum Validation

[![CI](https://github.com/cicixgliamici/formal-quantum-validation/actions/workflows/ci.yml/badge.svg)](https://github.com/cicixgliamici/formal-quantum-validation/actions/workflows/ci.yml)

Formal Quantum Validation studies how executable quantum circuit checks can be
connected to exact, machine-checked statements in Lean and Coq/SQIR. Relative
phase errors motivate explicit input/output state contracts: computational-basis
probabilities alone need not detect them.

The repository contains a checked circuit IR, numerical Qiskit validation,
deterministic proof generators, reusable Lean theorems, and a benchmark runner.
Its gate language is `I`, `X`, `Z`, `H`, `CNOT`, and `SWAP`, with finite pure-state
unitary semantics. It does not model measurement, noise, or arbitrary Qiskit
programs. Extraction and specification serialization remain trusted.

## Review the research

- Start with the [five-minute walkthrough](docs/REVIEWER_GUIDE.md).
- Read the [research note](docs/RESEARCH_NOTE.md) for the model, contributions,
  theorem statements, experimental design, and limitations.
- Audit the [claim-to-evidence map](docs/EVIDENCE_MAP.md) and
  [trust boundary](docs/TRUST_BOUNDARY.md). A generated proof file alone is not
  evidence of kernel acceptance.
- Follow the [architecture diagram](docs/ARCHITECTURE.md) and
  [code study guide](docs/CODE_STUDY_GUIDE.md) for implementation review.
- Reproduce checks using [development instructions](docs/DEVELOPMENT.md) and
  experiments using the [evaluation guide](docs/EXPERIMENTS.md).

## Minimal executable example

From the repository root, use Python 3.12.10. On PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints-python312.txt -e ".[dev]"
.\.venv\Scripts\python.exe -m fqv --ir examples/bell_ir.json --contract src/fqv/data/bell.contract.json
.\.venv\Scripts\python.exe -m fqv.failure_demo
```

Bell should pass. The phase demo exits successfully when it detects the
deliberately wrong relative phase: probability checks pass while the state
contract fails. See [expected output](docs/PHASE_DEMO.md). These are numerical
checks; formal compilation needs the separate pinned Lean or Coq toolchain.
POSIX setup is documented in [development](docs/DEVELOPMENT.md#python-environment).

## Repository and evidence

| Location | Responsibility |
| --- | --- |
| `src/fqv/domain`, `src/fqv/ir` | Contracts, exact amplitude tokens, checked IR |
| `src/fqv/frontend/qiskit` | Extraction, execution, numerical validation |
| `src/fqv/backend`, `src/fqv/pipeline` | Proof generation and orchestration |
| `src/fqv/benchmarks` | Isolated trials, environment capture, CSV and plots |
| `lean`, `coq` | Formal semantics, theorems, generated clients |
| `examples`, `schemas` | Circuit inputs and interchange formats |
| `tests`, `integration_tests`, `coq_tests` | Python and compiler-based regressions |

The [CI workflow](.github/workflows/ci.yml) defines Python jobs on Linux/Windows,
separate Lean and Coq jobs, rejected-mutation checks, source drift checks, and
a numerical benchmark smoke test. Inspect the run for the reviewed commit;
this description does not assert that unpublished changes have passed remote CI.
Generated output belongs in ignored `build/`.

## Citation and release status

Use [CITATION.cff](CITATION.cff) and include the exact commit when citing a
checkout. No archived release DOI is recorded. [Release notes](CHANGELOG.md) describe
the unreleased portfolio candidate; [release preparation](docs/RELEASE_PREPARATION.md)
records checks and decisions still required.

No project license has been selected. Public visibility does not establish a
general reuse license; see the [licensing review](docs/LICENSING_REVIEW.md).
Third-party components retain their own licenses. No license is added by this
documentation update.
