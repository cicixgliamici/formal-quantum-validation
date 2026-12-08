# Five-minute reviewer walkthrough

This route assumes the [pinned Python environment](DEVELOPMENT.md#python-environment)
is installed and activated, and commands run at the repository root. Installation
and an initial Lean/mathlib or Coq/SQIR build are outside the five-minute budget.
Times are a reading budget, not a performance guarantee.

## 0:00-1:00 — Identify the question and guarantee

Read the [research note](RESEARCH_NOTE.md), then rows F1, F5, F7, and F9 of the
[evidence map](EVIDENCE_MAP.md). Distinguish a fixed-input state-preparation
theorem from all-input cancellation equivalence and a universal GHZ theorem.

## 1:00-2:00 — Run the executable examples

These commands work in an activated PowerShell or POSIX environment:

```text
python -m fqv --ir examples/bell_ir.json --contract src/fqv/data/bell.contract.json --json-report build/reviewer/bell.json --verification-manifest build/reviewer/manifest.json
python -m fqv.failure_demo
```

Expect Bell to pass and the phase demo to report a deliberately failed state
check alongside passing probability checks. Open `build/reviewer/manifest.json`:
its overall numerical result does not claim that a formal compiler ran.
The [phase explanation](PHASE_DEMO.md) gives the expected interpretation.

## 2:00-3:00 — Exercise the review safeguards

```text
python -m pytest tests/test_documentation.py tests/test_transpilation_certificate.py -q
python scripts/check_formal_sources.py
```

The certificate tests include rejected traces. The source policy rejects Lean
placeholders/project axioms syntactically; it does not replace kernel checking
or audit imported library assumptions.

## 3:00-4:00 — Inspect or reproduce formal acceptance

With the pinned Lean toolchain and dependencies already installed:

```text
lake build
```

The default target imports the resource, rewrite-checker, and Hoare modules and
their regression examples. An incremental build can fit this slot; an initial
build may exceed it. If Lean is unavailable, inspect the source and the matching
commit's [CI run](https://github.com/cicixgliamici/formal-quantum-validation/actions)
and record that local formal checking was skipped. A Python-only pass is not
formal acceptance. Full compiler suites are in [development](DEVELOPMENT.md).

## 4:00-5:00 — Audit scope and evidence

Read the [architecture diagram](ARCHITECTURE.md), the
[trust boundary](TRUST_BOUNDARY.md), and row E1 of the evidence map. The
[experiment guide](EXPERIMENTS.md) specifies how to generate raw results and
plots; this walkthrough is not a scaling experiment. Inspect all CI jobs and
their artifacts for the exact commit, not only the badge on the default branch.

For deeper review follow the [code study guide](CODE_STUDY_GUIDE.md),
[IR conventions](IR_CONVENTIONS.md), [contract format](CONTRACT_FORMAT.md), and
[Coq guide](COQ_SQIR.md). The background [research project](RESEARCH_PROJECT.pdf)
and [survey](QUANTUM_COMPUTING_SURVEY.pdf) are historical context; the current
source and evidence map determine implemented scope.

## Claims and evidence

The canonical table is the [evidence map](EVIDENCE_MAP.md). This heading preserves
older links without maintaining a second claims table.
