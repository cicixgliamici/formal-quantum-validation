# Academic release preparation

This is a preparation record, not a published release announcement. The package
declares version 0.1.0; no new tag, DOI, release date, remote settings, or license
has been created by this documentation work.

## Documentation ownership

| Question | Canonical document |
| --- | --- |
| What problem and mathematical contribution? | [Research note](RESEARCH_NOTE.md) |
| What supports each scientific claim? | [Evidence map](EVIDENCE_MAP.md) |
| How can a reviewer inspect it quickly? | [Five-minute walkthrough](REVIEWER_GUIDE.md) |
| How do components and trust boundaries fit? | [Architecture](ARCHITECTURE.md), [trust boundary](TRUST_BOUNDARY.md) |
| How do I install and run complete suites? | [Development](DEVELOPMENT.md) |
| How do I reproduce measurements? | [Experiments](EXPERIMENTS.md) |
| What changed and how should it be cited? | [Release notes](../CHANGELOG.md), [CITATION.cff](../CITATION.cff) |
| What licensing decisions remain? | [Licensing review](LICENSING_REVIEW.md) |

Mathematical module guides own detailed definitions. The research note
summarizes them; the README routes readers; neither maintains a second evidence
table.

## Before publishing

- Obtain the owner's explicit licensing decision and complete the rights review,
  including PDFs and actual third-party distribution contents.
- Confirm citation authorship against contributor records. The current author
  name follows existing Git commit authorship; no affiliation or ORCID is inferred.
- Freeze a reviewed commit, rerun all three CI tracks, and retain compiler/test
  logs. A local Python check or green default-branch badge is insufficient.
- Review generated-source drift, rejected mutations, and source policy results.
- If reporting experiments, run a matched repeated campaign and archive CSV,
  metadata, source snapshot, logs, commands, and plots. No benchmark performance
  conclusion is supplied by the release candidate itself.
- Select an actual tag/version and release date, update citation metadata and
  release notes together, and verify links after the files reach that tag.
- Optionally archive the reviewed release and obtain a real persistent identifier.
  Add a DOI only after an archive assigns it.
- Inspect source and wheel contents for local credentials, build products, and
  applicable third-party notices before distributing artifacts.

## Repository metadata prepared locally

[pyproject.toml](../pyproject.toml) records the README, research keywords,
development status, Python baseline, repository, documentation, and issues
URLs. The changelog is linked locally until its publication.
[CITATION.cff](../CITATION.cff) follows
[CFF 1.2](https://citation-file-format.github.io/); its version is the package's
declared version, not evidence that a 0.1.0 release was published.

Suggested remote description: “Executable Qiskit validation and exact Lean/Coq
proofs for restricted unitary quantum circuits.”

Suggested topics: `quantum-circuits`, `formal-verification`, `lean4`, `coq`,
`qiskit`, `reproducible-research`. These settings are documented for the owner;
they have not been applied to GitHub. No publication or external write is needed
to review this candidate.

## Verification scope

Local documentation tests check repository targets, Markdown heading anchors,
named theorem links, and metadata consistency. They deliberately do not depend
on live network access. External references should be checked when preparing
the actual tag. Link reachability does not establish a scientific claim or a
license compatibility conclusion.

## Local preparation checks (2026-12-08)

The prepared working tree was checked with Python 3.12.10 on Windows and the
pinned Lean 4.32.1 toolchain. These observations are local preparation evidence,
not a remote CI or publication record:

- Bell JSON report/manifest and the deliberate relative-phase demo behaved as
  described in the walkthrough.
- The complete default Python suite passed: 235 tests; Ruff and `pip check`
  passed. The Lean source policy passed for 25 project files.
- `lake build` completed successfully, including the default regression imports.
  Coq compilation was not repeated for this documentation/metadata change.
- `CITATION.cff` passed the official CFF 1.2.0 JSON schema with format checking,
  using isolated PyYAML 6.0.3 and jsonschema 4.26.0 validation tools.
- A local wheel built through the pinned setuptools build dependency. Its
  metadata contains the Markdown README, project URLs, and research classifiers;
  license fields remain absent. No package was uploaded.
- Local file, heading-anchor, and theorem-reference links passed automated
  documentation tests. Live external URLs were checked; the stale Coq manual
  link was corrected to the pinned-version manual.

Local reports are under ignored `build/reviewer/` (JUnit XML, Bell artifacts,
external-link records, schema validation tools, and wheel). Retain suitable logs
with the frozen release; the source tree alone does not publish these artifacts.
