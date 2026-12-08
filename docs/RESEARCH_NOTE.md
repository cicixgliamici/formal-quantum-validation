# Research note: connecting circuit validation to exact proofs

## Problem and scope

Small quantum circuit implementations can satisfy measurement-probability
expectations while preparing the wrong relative phase. Numerical checks are
useful executable evidence but do not establish an exact identity for arbitrary
input states or register sizes. This repository investigates a restricted bridge
from explicit circuit/state specifications to kernel-checked mathematics, while
keeping the extraction and specification boundary visible.

The artifact is a research prototype and academic portfolio, not a claim of a
new quantum verification logic or a generally verified Qiskit compiler. The
[evidence map](EVIDENCE_MAP.md) is the authoritative inventory of implemented
claims and their source theorems. No priority or novelty claim is made.

## Mathematical model

For a finite register of size n, a basis assignment is a function
`Fin n → Bool` and a state is a complex amplitude function on these assignments:

$$\mathcal S_n = (\{0,1\}^n \to \mathbb C).$$

`GeneralCircuit.lean` implements these as `Basis n` and `State n`. Normalization
is a predicate, not a condition built into the state type. Gates are I, X, Z, H,
CNOT, and SWAP, with bounded operands and distinct binary operands. Circuit
lists execute left to right, so
`denote (c ++ d) ψ = denote d (denote c ψ)`. Bit zero is the least significant
IR/Qiskit bit. Coq uses dimension-indexed gate lists compiled to SQIR matrices;
its serializer explicitly converts the basis representation.

State-preparation contracts assert exact vector equality for the declared input,
including global phase. The numerical counterpart uses recorded tolerances;
the separate numerical operator-equivalence check permits global phase. These
are different statements. Mathematical formulas model ideal operations rather
than noisy hardware.

## Contributions and verified statements

The implementation combines checked IR/contracts, deterministic Lean and Coq
clients, and reusable Lean developments. The following summarizes results;
the [evidence table](EVIDENCE_MAP.md) provides precise source names, implementation
links, validation, and hypotheses rather than duplicating that inventory here.

- **F1–F4:** exact preparation for Bell, fixed chain GHZ(3), and two fixed
  Deutsch–Jozsa oracles, plus query-support lemmas for those DJ targets.
- **F5–F6:** an inductive fan-out GHZ theorem for every n>0 and preservation of
  inner products, squared norm, and normalization for the formal gate language.
- **F7–F8:** compositional resource laws and GHZ closed forms. Width is the
  largest addressed wire plus one (zero for empty circuits); counts measure
  syntax nodes and primitive CNOTs. The earliest-start scheduler reserves each
  gate's operands for one unit, preserves their wire order, and permits
  disjoint-wire overlap. Width composes by maximum, counts by addition, and
  depth lies between the maximum and sum of component depths. Fan-out GHZ has
  width n, n gates, n−1 CNOTs, and depth n because all gates share wire zero.
- **F9:** certificate replay checks adjacent equal self-inverse cancellations
  and the final endpoint. Every accepted trace preserves `denote` for **all**
  states and satisfies `gates(source) = gates(candidate) + 2 * steps.length`.
- **F10–F11:** predicates are `State n → Prop`, semantic triples mean
  `∀ ψ, P ψ → Q (denote c ψ)`, and `wp c Q ψ = Q (denote c ψ)`.
  Gate, composition, and consequence rules are sound; every inductive
  derivation yields a semantic triple. Weakest preconditions are valid and
  weakest under implication. Bell and positive-size GHZ reuse existing results.
- **F12–F13:** checked lowering inside Lean preserves source semantics; Coq
  source well-formedness implies SQIR typing. Neither theorem verifies Python
  parsing or specification extraction.

The [resource model](RESOURCE_ANALYSIS.md), [rewrite checker](REWRITE_CHECKER.md),
and [Hoare explanation](HOARE_LOGIC.md) give the full definitions and proofs'
structure. The Hoare development is ordinary assertion logic over deterministic
pure-state transformations. It is not a full quantum Hoare logic over density
operators, effects, probabilistic measurement, or unbounded loops.

## Experimental methodology

The [evaluation protocol](EXPERIMENTS.md) compares numerical Qiskit validation,
generated Lean clients, generated Coq clients, and reuse of the parametric Lean
GHZ theorem on supported families and increasing sizes. Trials run in separate
processes, retain warm-ups and repeated observations, record size guards and
timeouts, and export raw CSV plus environment/source provenance. Plots show
medians and observed ranges, with failures reported separately.

Measurements distinguish generation, compiler wall time, standalone module
kernel replay, source/module bytes, and GNU-time peak RSS where reliable.
Replay includes startup/import loading and trusts imported modules. Module
bytes are not isolated proof-term size; native Windows peak RSS is left missing.
Preparation and shared setup are recorded separately. Parametric reuse does
not time a fresh proof of the universal theorem. Numerical acceptance and formal
acceptance establish different guarantees, so timing does not measure a common
verification strength.

This note reports no performance comparison or scaling conclusion. Local smoke
campaigns test the apparatus; they are not a matched, repeated four-backend
study or a published dataset. A research result requires archiving actual raw
campaign artifacts and interpreting timeout/success bias and environmental
differences explicitly.

## Limitations and future work

The [trust boundary](TRUST_BOUNDARY.md) includes kernels/imports, extraction,
serialization, mathematical gate correspondence, and runtime/hardware. Finite
regressions support boundary consistency without proving universal cross-tool
equivalence. Generated basis-enumeration proofs scale poorly, supported exact
amplitude tokens are restricted, and cancellation covers one rewrite class.
Resource costs assume ideal connectivity and unit gate durations, with SWAP
primitive. There are no device routing, noise, measurement, mixed-state, or loop
theorems. The two DJ examples do not establish all promised-oracle correctness
or query complexity.

Future work could verify more of the serialization boundary, extend certificate
rules with reusable local soundness proofs, prove additional parametric circuit
families, and evaluate matched toolchains on an archived repeated benchmark
campaign. Density-operator/measurement semantics and physical resource models
would require new definitions and proofs rather than an interpretation of the
present results. Licensing and archive preparation remain tracked in the
[release checklist](RELEASE_PREPARATION.md).
