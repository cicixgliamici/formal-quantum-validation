# A minimal Hoare logic for pure-state circuits

The development in [Hoare.lean](../lean/QuantumValidation/Hoare.lean) adds
assertions and proof rules to the existing finite circuit semantics. All names
below live in `QuantumValidation.General.Hoare`.

## Mathematical definitions

For `n` qubits, a state is the existing amplitude function
`State n = (Fin n → Bool) → ℂ`. Write `U_C(s) = denote C s` for execution of a
finite circuit list. A state predicate is an ordinary function to propositions:

```text
StatePredicate n = State n → Prop
Entails P Q      = ∀ s, P(s) → Q(s)
Triple P C Q     = ∀ s, P(s) → Q(U_C(s))
wp C Q          = λ s, Q(U_C(s))
exactState ψ    = λ s, s = ψ
```

These are the Lean definitions themselves, rather than a separate semantics
for assertions. Predicates quantify over all amplitude functions; normalization
is an explicit assertion when needed. `exactState` preserves global phase and
does not identify vectors differing by a scalar phase.

The weakest precondition is the preimage of the postcondition under execution.
`wp_valid` proves `{wp C Q} C {Q}`. `wp_weakest` proves that every sufficient
precondition `P` implies `wp C Q`. More precisely, `triple_iff_entails_wp` proves

```text
Triple P C Q ↔ Entails P (wp C Q).
```

This establishes actual weakestness in the pointwise implication order, not
just a sufficient precondition. `wp_mono` preserves implication between
postconditions. No algorithm for deciding arbitrary predicates is claimed.

## Rules and their soundness

| Rule | Premises and conclusion | Lean theorem |
| --- | --- | --- |
| Empty circuit | `{P} [] {P}` | `skip_rule` |
| Individual gate | `{λ s, Q(g.apply s)} [g] {Q}` | `gate_rule` |
| Sequence | `{P} A {R}`, `{R} B {Q}` imply `{P} A ++ B {Q}` | `sequence_rule` |
| Consequence | `P ⇒ P'`, `{P'} C {Q'}`, `Q' ⇒ Q` imply `{P} C {Q}` | `consequence_rule` |

The gate rule quantifies over `Gate n`, covering identity, X, Z, H, CNOT, and
SWAP using their existing formulas and operand proofs. It introduces no
gate-specific semantic assumptions. The sequence rule uses the existing
left-fold execution law `U_(A ++ B)(s) = U_B(U_A(s))`. Consequently,

```text
wp (A ++ B) Q = wp A (wp B Q).
```

`wp_append` proves this backward propagation law; `wp_gate`, `wp_cons`, and
`wp_nil` give its elementary forms. Consequence strengthens the required input
condition and weakens the guaranteed output condition.

`Derivation` is a separate inductive proof system with exactly those four
constructors. `Derivation.sound` proves, by induction over derivations, that
every derivable triple is semantically valid. `derive_wp` constructs a canonical
derivation of `{wp C Q} C {Q}` by induction over the finite gate list. Entailment
premises remain mathematical proof obligations; they are not external oracle
results. The generic rules depend only on deterministic execution; unitarity
and normalization preservation are independently proved in the existing model.

## Bell and parametric GHZ

[HoareExamples.lean](../lean/QuantumValidation/HoareExamples.lean) uses existing
circuit data and correctness theorems:

- `bell_derivation` applies the H and CNOT gate rules and sequence. Its
  intermediate assertion is `R(s) = Q(CNOT(s))`, where `Q` asserts the exact
  generated Bell target. Consequence uses the existing Bell equality to show
  that its exact input satisfies `R(H(s))`. `bell_hoare` follows by soundness.
  This uses `GeneratedBell` in the general semantics; the earlier independent
  `Circuit2` Bell baseline is not silently identified with `State 2`.
- `ghz_hoare n nonempty` expresses the existing theorem `ghz_correct` as
  `{exactState |0…0⟩} ghzCircuit n {exactState (ghzState n)}` for every `n > 0`.
  `ghz_derivation` uses `derive_wp` and consequence to obtain a derivation of
  the same triple. These demonstrations reuse the established quantum
  equalities rather than claiming independent proofs of them.
- `normalization_hoare` expresses the existing unitarity result as
  `{IsNormalized} C {IsNormalized}` for every supported circuit.

The bridge `exact_triple_iff` proves that an exact-state triple is equivalent
to the original equation `denote C input = output`; `exact_rule` supplies the
forward use of existing circuit-correctness results.

## Scope and verification

This is a classical assertion logic **about pure-state unitary execution**.
It is not a full quantum Hoare logic over density operators: it has no mixed
states, operator-valued assertions, expectation/trace inequalities, measurement
branches, probabilistic outcomes, or unbounded loops. Every program is a finite
list with total execution, so there is no separate nontermination question.
No density-operator, measurement, or loop rule is inferred from these results.

[HoareTests.lean](../lean/QuantumValidation/HoareTests.lean) checks empty-register
behavior, backward composition, consequence direction, exact-state
counterexamples, Bell normalization, and GHZ sizes 1, 2, and 5. All three modules
are imported by the default `lake build`. Proofs use the existing Lean/mathlib
foundation with no new axioms or proof placeholders. They make no additional
claim about Qiskit extraction, JSON serialization, or physical implementation;
the existing [trust boundary](TRUST_BOUNDARY.md) still applies.
