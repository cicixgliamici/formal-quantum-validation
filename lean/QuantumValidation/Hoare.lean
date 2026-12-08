import QuantumValidation.GeneralCircuit

/-!
A minimal assertion logic for deterministic, finite pure-state circuits.
Assertions are ordinary propositions about amplitude functions, not positive
operators on density matrices. No measurement, branching, or loop is modeled.
-/

namespace QuantumValidation.General.Hoare

/-- Predicates may express exact amplitudes, normalization, or other state properties. -/
abbrev StatePredicate (n : Nat) := State n → Prop

/-- Logical implication is pointwise over all states, without a normalization restriction. -/
def Entails {n : Nat} (pre post : StatePredicate n) : Prop :=
  ∀ state, pre state → post state

/-- A semantic triple refers directly to the existing left-to-right evaluator. -/
def Triple {n : Nat} (pre : StatePredicate n) (circuit : Circuit n)
    (post : StatePredicate n) : Prop :=
  ∀ state, pre state → post (denote circuit state)

/-- The exact preimage of a postcondition under deterministic circuit execution. -/
def wp {n : Nat} (circuit : Circuit n) (post : StatePredicate n) : StatePredicate n :=
  fun state => post (denote circuit state)

/-- Exact state assertions retain global phase, as the existing contracts do. -/
def exactState {n : Nat} (expected : State n) : StatePredicate n :=
  fun state => state = expected

@[simp] theorem wp_nil {n : Nat} (post : StatePredicate n) : wp [] post = post := rfl

@[simp] theorem wp_gate {n : Nat} (gate : Gate n) (post : StatePredicate n) :
    wp [gate] post = (fun state => post (gate.apply state)) := rfl

@[simp] theorem wp_cons {n : Nat} (gate : Gate n) (rest : Circuit n)
    (post : StatePredicate n) :
    wp (gate :: rest) post = (fun state => wp rest post (gate.apply state)) := rfl

theorem wp_append {n : Nat} (first second : Circuit n) (post : StatePredicate n) :
    wp (first ++ second) post = wp first (wp second post) := by
  -- Preconditions propagate backwards, although gates execute forwards.
  funext state
  simp only [wp, denote, List.foldl_append]

theorem wp_mono {n : Nat} (circuit : Circuit n) {first second : StatePredicate n}
    (implication : Entails first second) : Entails (wp circuit first) (wp circuit second) := by
  intro state holds
  exact implication (denote circuit state) holds

theorem triple_iff_entails_wp {n : Nat} (pre post : StatePredicate n) (circuit : Circuit n) :
    Triple pre circuit post ↔ Entails pre (wp circuit post) := Iff.rfl

/-- The weakest precondition is itself sufficient. -/
theorem wp_valid {n : Nat} (circuit : Circuit n) (post : StatePredicate n) :
    Triple (wp circuit post) circuit post := fun _ holds => holds

/-- Every sufficient precondition implies `wp`, which is therefore the weakest one. -/
theorem wp_weakest {n : Nat} {pre post : StatePredicate n} {circuit : Circuit n}
    (valid : Triple pre circuit post) : Entails pre (wp circuit post) := valid

theorem skip_rule {n : Nat} (assertion : StatePredicate n) : Triple assertion [] assertion :=
  fun _ holds => holds

/-- This single rule covers each of identity, X, Z, H, CNOT, and SWAP. -/
theorem gate_rule {n : Nat} (gate : Gate n) (post : StatePredicate n) :
    Triple (fun state => post (gate.apply state)) [gate] post :=
  fun _ holds => holds

theorem sequence_rule {n : Nat} {pre middle post : StatePredicate n}
    {first second : Circuit n} (left : Triple pre first middle)
    (right : Triple middle second post) : Triple pre (first ++ second) post := by
  intro state holds
  -- The fold-append law is the only circuit-semantic fact needed by this rule.
  simpa only [denote, List.foldl_append] using right (denote first state) (left state holds)

theorem consequence_rule {n : Nat} {pre strongerPost weakerPre post : StatePredicate n}
    {circuit : Circuit n} (strengthen : Entails pre weakerPre)
    (valid : Triple weakerPre circuit strongerPost) (weaken : Entails strongerPost post) :
    Triple pre circuit post := by
  intro state holds
  exact weaken (denote circuit state) (valid state (strengthen state holds))

/-- Existing exact circuit-correctness theorems become Hoare triples without new physics. -/
theorem exact_rule {n : Nat} {circuit : Circuit n} {input output : State n}
    (computed : denote circuit input = output) :
    Triple (exactState input) circuit (exactState output) := by
  intro state equal
  change state = input at equal
  subst state
  exact computed

theorem exact_triple_iff {n : Nat} (circuit : Circuit n) (input output : State n) :
    Triple (exactState input) circuit (exactState output) ↔ denote circuit input = output := by
  constructor
  · intro valid
    exact valid input rfl
  · exact exact_rule

/-- A small proof system whose only primitive execution rule is one gate. -/
inductive Derivation {n : Nat} : StatePredicate n → Circuit n → StatePredicate n → Prop
  | skip (assertion : StatePredicate n) : Derivation assertion [] assertion
  | gate (gate : Gate n) (post : StatePredicate n) :
      Derivation (fun state => post (gate.apply state)) [gate] post
  | sequence {pre middle post : StatePredicate n} {first second : Circuit n}
      (left : Derivation pre first middle) (right : Derivation middle second post) :
      Derivation pre (first ++ second) post
  | consequence {pre weakerPre strongerPost post : StatePredicate n} {circuit : Circuit n}
      (strengthen : Entails pre weakerPre) (proof : Derivation weakerPre circuit strongerPost)
      (weaken : Entails strongerPost post) : Derivation pre circuit post

/-- Every syntactic derivation denotes a valid semantic Hoare triple. -/
theorem Derivation.sound {n : Nat} {pre post : StatePredicate n} {circuit : Circuit n}
    (proof : Derivation pre circuit post) : Triple pre circuit post := by
  -- Each constructor is discharged by its independently proved semantic rule.
  induction proof with
  | skip assertion => exact skip_rule assertion
  | gate gate post => exact gate_rule gate post
  | sequence left right leftSound rightSound => exact sequence_rule leftSound rightSound
  | consequence strengthen proof weaken inductionHypothesis =>
      exact consequence_rule strengthen inductionHypothesis weaken

/-- Backward propagation constructs a canonical derivation for every finite list. -/
theorem derive_wp {n : Nat} (circuit : Circuit n) (post : StatePredicate n) :
    Derivation (wp circuit post) circuit post := by
  induction circuit with
  | nil => exact .skip post
  | cons gate rest inductionHypothesis =>
      exact .sequence (.gate gate (wp rest post)) inductionHypothesis

end QuantumValidation.General.Hoare
