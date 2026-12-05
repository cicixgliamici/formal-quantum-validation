# Verified IR lowering to Lean

The state-preparation generator now connects an explicit source operation list
to the existing Lean circuit model through a checked compiler. Its preservation
theorem applies to every register size, accepted circuit, and input state.
It is exact amplitude equality, including global phase.

## The source and target languages

[`IRTranslation.lean`](../lean/QuantumValidation/IRTranslation.lean) defines
`IR.Operation` for `I`, `X`, `Z`, `H`, `CNOT`, and `SWAP`. Constructors encode
arity, but operands are ordinary natural numbers. Invalid bounds and aliased
binary operands can therefore be represented without proof witnesses.

The target is `General.Gate n`: indices are `Fin n`, and binary constructors
require a proof of distinct operands. `IR.compileIndex`, `IR.compilePair`, and
`IR.compileOperation` check these conditions. `IR.compile` preserves list order
and returns `none` if any operation fails. It never truncates an index or drops
an invalid operation.

The source evaluator is independent of the compiler and target gate evaluator.
It reads and writes basis bits by natural-number positions. Out-of-range reads
default to false and out-of-range writes change no bit, making the definition
total. These defaults provide no guarantee for invalid inputs: compilation
rejects them before any preservation claim applies.

## The preservation statement

The central theorem is:

```text
IR.compile n operations = some circuit
    implies
denote circuit input = IR.evaluate operations input
```

`compileOperation_preserves` proves the gate cases. `compile_preserves` lifts
them to lists by induction, with an arbitrary input state at each step. This
proves equality of state transformations, rather than only the behavior on a
finite collection of basis inputs. The source and target share the state space
and exact Hadamard scalar; the theorem does not establish that these definitions
model a physical device or the Qiskit implementation.

`source_correct` transfers any target-state proof to the compiled source list.
Successful compilation is the premise; there is no separate general theorem
that every structurally valid source list compiles.

## Generated obligations

[`generator.py`](../src/fqv/backend/lean/generator.py) emits:

1. A source list with natural-number operands, such as `[.h 0, .cnot 0 1]`.
2. The existing bounded target circuit.
3. A `CircuitTranslation` theorem, checked by reduction, asserting that compiling
   this source produces exactly this target.
4. The existing `Correct` state-preparation theorem.
5. A `CorrectSource` theorem obtained through `IR.source_correct`.

The existing theorem names remain available. A mismatch between emitted source
and target now fails at the compilation equality even when the target's own
state-preparation proof is valid. The Bell, GHZ(3), and both fixed DJ modules
use this path. The separate transpilation certificate generator still emits
target-language circuits directly; it has not been migrated to source lowering.

## Remaining trusted input boundary

This verifies the typed operation fragment inside Lean, not the complete JSON
frontend. Python still parses the schema, checks gate arity, enforces positive
register size, copies gate names and operands into source syntax, and serializes
contract states. Names and schema metadata have no source semantic role.

The formal definitions also admit the empty operation list at dimension zero.
IR 0.1 rejects that register size at the Python boundary. Unsupported gate names,
parameters, layouts, and stored phase never enter `IR.Operation`; their rejection
remains the frontend's responsibility.

If Python changes both source and target consistently, the new equality cannot
detect their disagreement with the original JSON. If it changes a contract,
the kernel checks that changed proposition. No verified JSON parser, verified
contract translation, or Qiskit extraction theorem is claimed. See the
[trust boundary](TRUST_BOUNDARY.md) for the complete pipeline.

## Reproduce the evidence

```text
lake build
python -m pytest
python -m pytest integration_tests -v
python scripts/check_formal_sources.py
```

[`IRTranslationTests.lean`](../lean/QuantumValidation/IRTranslationTests.lean)
checks all supported constructors, invalid operands, an invalid interior gate,
empty lists, reversed CNOT operands, and noncommuting gate order. The root module
imports these obligations, so the existing CI build checks them.

The [Lean integration suite](../integration_tests/test_gate_semantics.py) runs
production generation on 248 Qiskit gate/basis cases. It also checks that a
correct two-gate example compiles before requiring source mutations (reordered
gates, reversed CNOT roles, and an omitted gate) to fail at the translation proof.
These are regression checks around the universal theorem, not additional
universal claims about the Python frontend.
