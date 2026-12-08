import QuantumValidation.HoareExamples

/-! Kernel-checked examples and counterexamples for the assertion logic. -/

namespace QuantumValidation.General.Hoare

-- Empty registers still have an amplitude function, and skip preserves any predicate.
example (assertion : StatePredicate 0) : Triple assertion [] assertion := skip_rule assertion

-- The composition law fixes the direction of backward assertion propagation.
example {n : Nat} (first second : Circuit n) (post : StatePredicate n) :
    wp (first ++ second) post = wp first (wp second post) := wp_append first second post

-- Consequence strengthens the input requirement and weakens the output guarantee.
example {n : Nat} (pre extra post alternative : StatePredicate n) (circuit : Circuit n)
    (valid : Triple pre circuit post) :
    Triple (fun state => pre state ∧ extra state) circuit
      (fun state => post state ∨ alternative state) :=
  consequence_rule (fun _ holds => holds.1) valid (fun _ holds => Or.inl holds)

-- A derivation constructed by backward propagation works for every finite circuit.
example {n : Nat} (circuit : Circuit n) (post : StatePredicate n) :
    Triple (wp circuit post) circuit post := (derive_wp circuit post).sound

-- Unsatisfiable preconditions are allowed: validity is ordinary logical implication.
example {n : Nat} (circuit : Circuit n) (post : StatePredicate n) :
    Triple (fun _ => False) circuit post := fun _ impossible => False.elim impossible

-- Concrete pure states give counterexamples without any numerical approximation.
private def zeroState : State 1 := fun basis => if basis 0 then 0 else 1
private def oneState : State 1 := fun basis => if basis 0 then 1 else 0

-- Applying X once does not preserve the exact zero state.
example : ¬ Triple (exactState zeroState) [.x 0] (exactState zeroState) := by
  intro valid
  have equal := valid zeroState rfl
  have amplitude := congrFun equal (fun _ => false)
  simp [denote, Gate.apply, zeroState, flipBit, setBit] at amplitude

-- Two X gates restore every amplitude function, including this concrete input.
example : Triple (exactState zeroState) [.x 0, .x 0] (exactState zeroState) := by
  apply exact_rule
  simp [denote, x_involutive]

-- Weakening the precondition of a valid skip triple would be an unsound rule.
example : ¬ Triple (fun _ : State 1 => True) [] (exactState zeroState) := by
  intro valid
  have equal := valid oneState trivial
  have amplitude := congrFun equal (fun _ => false)
  simp [denote, zeroState, oneState] at amplitude

-- The one-qubit GHZ case exercises H alone; larger cases exercise the fan-out.
example : Derivation (exactState (ket (prefixBasis (n := 1) 0)))
    (ghzCircuit 1 (by decide)) (exactState (ghzState 1)) := ghz_derivation 1 (by decide)
example : Triple (exactState (ket (prefixBasis (n := 2) 0)))
    (ghzCircuit 2 (by decide)) (exactState (ghzState 2)) := ghz_hoare 2 (by decide)
example : Triple (exactState (ket (prefixBasis (n := 5) 0)))
    (ghzCircuit 5 (by decide)) (exactState (ghzState 5)) := ghz_hoare 5 (by decide)

-- Both preparation families can also be used with the existing physical invariant.
example : Triple IsNormalized generatedBellStatePreparationCircuit IsNormalized :=
  normalization_hoare _
example (n : Nat) (nonempty : 0 < n) :
    Triple IsNormalized (ghzCircuit n nonempty) IsNormalized := normalization_hoare _

end QuantumValidation.General.Hoare
