import QuantumValidation.Hoare
import QuantumValidation.GeneratedBell
import QuantumValidation.ParametricGhz

/-! Hoare proofs for the existing general-semantics Bell and GHZ circuit data. -/

namespace QuantumValidation.General.Hoare

/-- Bell preparation derived gate by gate, with a backward intermediate assertion. -/
theorem bell_derivation :
    Derivation (exactState generatedBellStatePreparationInput)
      generatedBellStatePreparationCircuit (exactState generatedBellStatePreparationTarget) := by
  let hadamard : Gate 2 := .h 0
  let cnot : Gate 2 := .cnot 0 1 (by decide)
  let post := exactState generatedBellStatePreparationTarget
  -- The intermediate assertion is the preimage of the Bell target under CNOT.
  let middle : StatePredicate 2 := fun state => post (cnot.apply state)
  have gates : Derivation (fun state => middle (hadamard.apply state))
      [hadamard, cnot] post :=
    .sequence (.gate hadamard middle) (.gate cnot post)
  apply Derivation.consequence ?_ gates (fun _ holds => holds)
  intro state equal
  change state = generatedBellStatePreparationInput at equal
  subst state
  -- Reuse the exact Bell proof for the initial-state entailment. The Hoare
  -- derivation itself still exposes both primitive rules and composition.
  exact generatedBellStatePreparationCorrect

theorem bell_hoare :
    Triple (exactState generatedBellStatePreparationInput)
      generatedBellStatePreparationCircuit (exactState generatedBellStatePreparationTarget) :=
  bell_derivation.sound

/-- Existing parametric state preparation yields a triple at every positive size. -/
theorem ghz_hoare (n : Nat) (nonempty : 0 < n) :
    Triple (exactState (ket (prefixBasis (n := n) 0)))
      (ghzCircuit n nonempty) (exactState (ghzState n)) :=
  exact_rule (ghz_correct n nonempty)

/-- Derive the parametric family via backward propagation and consequence. -/
theorem ghz_derivation (n : Nat) (nonempty : 0 < n) :
    Derivation (exactState (ket (prefixBasis (n := n) 0)))
      (ghzCircuit n nonempty) (exactState (ghzState n)) := by
  apply Derivation.consequence ?_
    (derive_wp (ghzCircuit n nonempty) (exactState (ghzState n))) (fun _ holds => holds)
  -- A semantic triple is definitionally the entailment into its weakest precondition.
  exact wp_weakest (ghz_hoare n nonempty)

/-- Normalization can be an ordinary state predicate, reusing existing unitarity. -/
theorem normalization_hoare {n : Nat} (circuit : Circuit n) :
    Triple IsNormalized circuit IsNormalized := by
  intro state normalized
  exact denote_preserves_normalization circuit normalized

end QuantumValidation.General.Hoare
