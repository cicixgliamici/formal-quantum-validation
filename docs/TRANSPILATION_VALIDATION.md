# Transpilation validation

The transpilation pipeline checks whether Qiskit transpilation preserves the
complete unitary transformation of a logical circuit. This is separate from
checking one state-preparation contract.

For example, identity and `Z` both preserve `|0>`, but they are not equivalent
operators because they act differently on superpositions. The transpilation
check therefore compares operators rather than only the Bell input state.

## Reproducible configuration

The pipeline records:

- Qiskit optimization level
- transpiler random seed
- requested basis gates
- source and transpiled depths
- source and transpiled gate counts
- whether Qiskit attached a layout

The default gate basis matches IR version `0.1`. This allows a successful
logical transpilation to continue through the existing IR-to-Lean pipeline.
Export additionally requires zero stored global phase and no attached layout.
A phase-insensitive equivalence PASS does not waive these exact IR restrictions.
Hardware-native bases containing parameterized rotations are not yet accepted
by the formal IR.

Qiskit's preset transpiler contains stochastic and heuristic passes. A fixed
`seed_transpiler` makes repeated runs reproducible for identical inputs and
tool versions. Qiskit versions remain pinned because pass implementations may
change between releases.

## Equivalence criterion

The checker constructs the complete `Operator` for both circuits using
`Operator.from_circuit`. This method applies layout information stored on a
transpiled circuit when mapping it back to the abstract qubit space.

Two checks must pass:

1. Process fidelity meets the configured threshold.
2. Matrix entries agree after removing one global phase.

Process fidelity is independent of global phase for unitary operators. The
second check supplies a directly interpretable maximum numerical error and
protects the report from relying on a single aggregate metric.

## Command

```powershell
fqv-bell `
  --transpile `
  --optimization-level 2 `
  --seed-transpiler 11 `
  --transpiled-ir-output build/bell_transpiled_ir.json `
  --equivalence-report build/bell_equivalence.json
```

The command fails if either the original executable contract or transpilation
equivalence fails.

## Scope and trust boundary

This milestone uses ideal unitary semantics. It rejects circuits containing
measurements or other operations that cannot be converted to `Operator`.

The result is executable equivalence evidence produced by Qiskit and NumPy; it
is not by itself a proof that the transpiler is semantics-preserving.

## Exact rewrite certificate

The optional certificate path connects one deliberately small Qiskit
optimization class to both formal backends. It recognizes removal of adjacent
equal pairs of `X`, `Z`, `H`, `CNOT`, and `SWAP`. The source and candidate cross
the normal checked-IR boundary, and certificate schema `0.2` records each
`cancel_self_inverse` step with its position, gate, targets, and controls.

```powershell
fqv-verify `
  --ir examples/duplicate_h_ir.json `
  --contract examples/duplicate_h.contract.json `
  --transpile `
  --optimization-level 1 `
  --transpilation-certificate build/duplicate_h_certificate.json `
  --transpilation-proof-output build/GeneratedDuplicateHTranspilation.lean
```

The Lean generator emits the actual certificate steps and a kernel-checked
acceptance theorem for the [verified rewrite checker](REWRITE_CHECKER.md).
Its general soundness theorem derives `CircuitEquivalent`, which quantifies over
every input state. A second corollary proves that gate count never increases;
the general theorem proves exactly two gates are removed per accepted step.
Select `--transpilation-proof-backend coq` and a `.v` output
to generate the analogous exact equality between complete SQIR operators.
Generation is not proof acceptance: run Lean or Coq on the emitted module.

```powershell
lake env lean build/GeneratedDuplicateHTranspilation.lean
```

Both formal generators deterministically replay the certificate in Python before
writing an obligation. Lean additionally replays the emitted trace itself,
checking current positions, gate kinds, ordered operands, and the final endpoint.
Its checker accepts any valid finite cancellation sequence, including partial
and empty traces, independently of the Python producer's narrower strategy.
An unknown optimization or a mutated step fails closed. This proves accepted
rewrite traces without claiming that all Qiskit transpiler passes are verified.
Python tests check recognition, serialization, deterministic replay, and trace
mutation. Lean's default build includes independent positive and negative checker
tests; integration tests also require a forged generated acceptance theorem to
be rejected after its definitions compile. Coq integration continues to check
the separately generated exact operator theorem.

Hardware routing is deferred. A physical backend may introduce extra ancilla
qubits, native parameterized gates, and non-trivial initial/final layouts.
Those cases need an explicit logical-subspace policy before they can be
reported without ambiguity.
