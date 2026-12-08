# Release notes

## Unreleased — academic portfolio candidate

The package version remains `0.1.0`; this entry does not announce a published
tag or archived release.

- Checked circuit IR and explicit state contracts connect numerical Qiskit
  validation to deterministic Lean and Coq/SQIR proof generation.
- Fixed Bell, GHZ(3), and two Deutsch–Jozsa clients are accompanied by source
  drift checks, compiler regressions, and deliberately rejected mutations.
- Reusable Lean developments cover finite unitary semantics, positive-size
  fan-out GHZ preparation, resource composition and GHZ costs, cancellation
  certificate replay, and a pure-state Hoare logic.
- The benchmark runner records actual phase measurements, unavailable outcomes,
  environment/source provenance, raw CSV, and publication plot artifacts.
- Reviewer documentation separates the research note, architecture,
  walkthrough, and canonical claim-to-evidence table. Citation and package
  metadata support review without asserting publication or novelty.

See the [evidence map](docs/EVIDENCE_MAP.md) for exact statements and limits.
Generated proof output is not itself a compiler acceptance record. No matched
multi-backend performance conclusion is included. The remaining
[release checks](docs/RELEASE_PREPARATION.md), including owner-approved licensing,
must be completed before publishing an academic release.
