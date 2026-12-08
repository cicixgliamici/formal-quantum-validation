# Compositional circuit resources

[Resources.lean](../lean/QuantumValidation/Resources.lean) analyzes the existing
`QuantumValidation.General.Circuit n`, an execution-ordered list of `Gate n`.
No parallel circuit syntax or replacement quantum semantics is introduced.
[GhzResources.lean](../lean/QuantumValidation/GhzResources.lean) applies the
analysis to the same `ghzCircuit` proved correct by `ghz_correct`.

## Definitions

For a gate `g`, `Gate.qubits g` is its set of operands. Both operands of CNOT
and SWAP are reserved, including the CNOT control. Explicit identity reserves
its target as well.

| Metric | Definition | Empty circuit |
| --- | --- | --- |
| `circuitWidth` | Largest addressed qubit index plus one | 0 |
| `gateCount` | Length of the gate list | 0 |
| `cnotCount` | Number of CNOT constructors | 0 |
| `logicalDepth` | Last completion time under the scheduler below | 0 |

Width is the required address span, including unused holes. For example, an X
on qubit 4 has width 5, even in a declared six-qubit register. The ambient
register size is the type parameter `n`; `circuitWidth_le_register` proves
the required span never exceeds it. An empty circuit on any register has width
zero. This convention distinguishes required addresses from allocated capacity.

Every listed gate costs one gate and one logical time unit. SWAP is a primitive
gate and contributes zero CNOTs. Identity is counted even though its denotation
is the identity function. These are syntactic costs before simplification,
cancellation, decomposition, or hardware transpilation; semantic equivalence
does not imply equal resource costs.

## Scheduling model

A wire clock `t(q)` records the last completion time on wire `q`. All clocks
start at zero. For each gate in list order, with operand set `S`, set

```text
start(g, t) = max { t(q) | q in S }
finish(g, t) = start(g, t) + 1
t'(q) = finish(g, t) if q in S, otherwise t(q)
```

`logicalDepth` is the maximum final clock. The maximum over an empty register
is defined as zero. Each gate starts as early as its wire dependencies allow.
The list order is preserved on every shared wire; disjoint gates may overlap,
including across a sequential composition boundary. For example, H(0) followed
by X(1) has depth 1, while H(0) followed by X(0) has depth 2. A later independent
gate can be assigned an earlier layer than a preceding dependent gate.

The model assumes unit durations, unlimited parallel execution on disjoint
wires, all-to-all connectivity, and no global barriers. It includes no routing,
ancillas, measurement, classical control, noise, or gate-specific duration.
It preserves syntactic dependencies even for commuting gates sharing a wire.
The proofs below concern this explicit scheduler; they make no hardware-optimal
or synthesis-optimal depth claim.

## Composition theorems

Sequential composition is the existing list append `A ++ B` on the same
register. The following laws hold for all register sizes, including zero:

```text
width(A ++ B) = max(width(A), width(B))
gates(A ++ B) = gates(A) + gates(B)
cnots(A ++ B) = cnots(A) + cnots(B)
schedule(A ++ B, t) = schedule(B, schedule(A, t))
max(depth(A), depth(B)) <= depth(A ++ B) <= depth(A) + depth(B)
cnots(A) <= gates(A)
depth(A) <= gates(A)
```

The exact clock transformer composes even when scalar depth is insufficient
to predict overlap. `scheduleGate_inflationary` and `schedule_inflationary`
show clocks never decrease. `schedule_le_offset` propagates pointwise clock
bounds through any circuit; offset zero gives monotonicity. These facts prove
the depth bounds without imposing a barrier between the blocks.

`logicalDepth_eq_gateCount_of_shared_wire` proves that if every gate touches
one fixed wire, depth equals gate count. Together with the disjoint/shared-wire
regressions, this shows both composition bounds can be attained.

## Parametric GHZ costs

The existing family on `n > 0` qubits is H(0), then CNOT(0, j) for
`j = 1, ..., n - 1`. Its helper `fanoutGate` is public so the resource proof
can inspect the existing constructor directly. Its definition and denotation
are unchanged.

| Metric | Closed form | Theorem |
| --- | --- | --- |
| Width | `n` | `ghzCircuit_width` |
| Gate count | `n` | `ghzCircuit_gateCount` |
| CNOT count | `n - 1` | `ghzCircuit_cnotCount` |
| Logical depth | `n` | `ghzCircuit_logicalDepth` |

Induction on `ghzFanout` proves its counts and address span. Its gates all
touch control zero, as does the initial Hadamard, so the shared-wire theorem
proves the depth formula. In particular, all-to-all connectivity does not make
these fan-out CNOTs parallel: they compete for the same control. At `n = 1`
the fan-out is empty and the four metrics are `(1, 1, 0, 1)`. The family has no
zero-qubit constructor because `ghzCircuit` requires a proof of `0 < n`.

## Reproduction

Run `lake build` from the repository root with the pinned toolchain.
[ResourceTests.lean](../lean/QuantumValidation/ResourceTests.lean) is imported
by the default build target. Kernel-checked regressions cover empty registers,
sparse addresses, parallel and serial gates, CNOT synchronization, identity and
SWAP costs, and GHZ sizes 1, 2, and 5. A parametric regression combines semantic
correctness and all four resource formulas for exactly the same GHZ circuit.
No new axioms or proof placeholders are required.
