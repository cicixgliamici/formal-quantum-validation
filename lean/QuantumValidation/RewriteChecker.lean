import QuantumValidation.Transpilation
import QuantumValidation.Resources

/-!
Verified replay of adjacent self-inverse cancellations on the existing syntax.
Positions refer to the current circuit, after all preceding cancellations.
The catalog deliberately matches certificate schema 0.2: X, Z, H, CNOT, SWAP.
Identity is excluded even though its semantic action is also self-inverse.
-/

namespace QuantumValidation.General

-- Structural equality includes gate kind and ordered operands. Proof
-- irrelevance makes different proofs of operand distinctness immaterial.
deriving instance DecidableEq for Gate

/-- Membership in the existing cancellation catalog, independently of semantics. -/
def Cancellable {n : Nat} : Gate n → Prop
  | .identity _ => False
  | _ => True

instance {n : Nat} (gate : Gate n) : Decidable (Cancellable gate) := by
  cases gate <;> unfold Cancellable <;> infer_instance

/-- One adjacent cancellation, possibly underneath an unchanged prefix. -/
inductive Cancellation {n : Nat} : Circuit n → Circuit n → Prop
  | pair (gate : Gate n) (allowed : Cancellable gate) (suffix : Circuit n) :
      Cancellation (gate :: gate :: suffix) suffix
  | keep (gate : Gate n) {source candidate : Circuit n}
      (rewrite : Cancellation source candidate) :
      Cancellation (gate :: source) (gate :: candidate)

/-- A positioned instruction carries the expected gate, so descriptors are checked. -/
structure CancellationStep (n : Nat) where
  position : Nat
  gate : Gate n

/-- A finite sequence may be empty, partial, or ordered differently from the producer. -/
abbrev CancellationCertificate (n : Nat) := List (CancellationStep n)

/-- Fail unless the designated adjacent pair exactly matches an allowed gate. -/
def cancelAt {n : Nat} : Nat → Gate n → Circuit n → Option (Circuit n)
  | 0, expected, first :: second :: rest =>
      if first = expected ∧ second = expected ∧ Cancellable expected then some rest else none
  | position + 1, expected, first :: rest =>
      (cancelAt position expected rest).map (first :: ·)
  | _, _, _ => none

/-- Replay stops at the first invalid step; it never skips or repairs a step. -/
def replayCancellations {n : Nat} :
    Circuit n → CancellationCertificate n → Option (Circuit n)
  | source, [] => some source
  | source, step :: rest =>
      (cancelAt step.position step.gate source).bind
        (fun next => replayCancellations next rest)

/-- Acceptance includes exact equality with the claimed endpoint. -/
def checkCancellationCertificate {n : Nat} (source candidate : Circuit n)
    (certificate : CancellationCertificate n) : Bool :=
  decide (replayCancellations source certificate = some candidate)

/-- Reuse the gate-level results rather than reproving the quantum semantics. -/
theorem cancellable_apply_twice {n : Nat} (gate : Gate n) (allowed : Cancellable gate)
    (state : State n) : gate.apply (gate.apply state) = state := by
  cases gate with
  | identity target => exact False.elim allowed
  | x target => exact x_involutive target state
  | z target => exact z_involutive target state
  | h target => exact h_apply_twice target state
  | cnot control target distinct => exact cnot_involutive control target distinct state
  | swap left right distinct => exact swap_involutive left right distinct state

theorem cancellation_preserves {n : Nat} {source candidate : Circuit n}
    (rewrite : Cancellation source candidate) : CircuitEquivalent source candidate := by
  -- Induction exposes the cancelled pair after executing its unchanged prefix.
  induction rewrite with
  | pair gate allowed suffix =>
      intro input
      simp only [denote, List.foldl_cons, cancellable_apply_twice gate allowed]
  | keep gate rewrite inductionHypothesis =>
      intro input
      exact inductionHypothesis (gate.apply input)

theorem cancellation_gateCount {n : Nat} {source candidate : Circuit n}
    (rewrite : Cancellation source candidate) :
    gateCount source = gateCount candidate + 2 := by
  -- A prefix is retained verbatim; precisely two gate nodes are removed.
  induction rewrite with
  | pair gate allowed suffix => simp [gateCount]
  | keep gate rewrite inductionHypothesis =>
      simp only [gateCount, List.length_cons] at *
      omega

theorem cancelAt_sound {n : Nat} (position : Nat) (expected : Gate n)
    (source candidate : Circuit n) (accepted : cancelAt position expected source = some candidate) :
    Cancellation source candidate := by
  -- Following the position consumes only unchanged prefix gates.
  induction position generalizing source candidate with
  | zero =>
      cases source with
      | nil => simp [cancelAt] at accepted
      | cons first rest =>
          cases rest with
          | nil => simp [cancelAt] at accepted
          | cons second suffix =>
              simp only [cancelAt] at accepted
              split at accepted
              next matchedPair =>
                rcases matchedPair with ⟨firstEqual, secondEqual, allowed⟩
                rw [firstEqual, secondEqual, ← Option.some.inj accepted]
                exact .pair expected allowed suffix
              next => simp at accepted
  | succ previous inductionHypothesis =>
      cases source with
      | nil => simp [cancelAt] at accepted
      | cons first rest =>
          simp only [cancelAt] at accepted
          cases outcome : cancelAt previous expected rest with
          | none => simp [outcome] at accepted
          | some next =>
              simp only [outcome, Option.map_some, Option.some.injEq] at accepted
              subst candidate
              exact .keep first (inductionHypothesis rest next outcome)

/-- Successful replay preserves all-input semantics and removes exactly two gates per step. -/
theorem replayCancellations_correct {n : Nat} (source candidate : Circuit n)
    (certificate : CancellationCertificate n)
    (accepted : replayCancellations source certificate = some candidate) :
    CircuitEquivalent source candidate ∧
      gateCount source = gateCount candidate + 2 * certificate.length := by
  induction certificate generalizing source with
  | nil =>
      simp only [replayCancellations, Option.some.injEq] at accepted
      subst candidate
      exact ⟨fun _ => rfl, by simp⟩
  | cons step rest inductionHypothesis =>
      simp only [replayCancellations] at accepted
      cases outcome : cancelAt step.position step.gate source with
      | none => simp [outcome] at accepted
      | some next =>
          simp only [outcome, Option.bind_some] at accepted
          have rewrite := cancelAt_sound step.position step.gate source next outcome
          have tail := inductionHypothesis next accepted
          constructor
          · intro input
            exact (cancellation_preserves rewrite input).trans (tail.1 input)
          · have removed := cancellation_gateCount rewrite
            simp only [List.length_cons]
            omega

theorem checkCancellationCertificate_sound {n : Nat} (source candidate : Circuit n)
    (certificate : CancellationCertificate n)
    (accepted : checkCancellationCertificate source candidate certificate = true) :
    CircuitEquivalent source candidate := by
  -- `decide` produces a kernel-checked equality, not an external validation claim.
  have replayed : replayCancellations source certificate = some candidate := by
    simpa only [checkCancellationCertificate, decide_eq_true_eq] using accepted
  exact (replayCancellations_correct source candidate certificate replayed).1

theorem checkCancellationCertificate_gateCount {n : Nat} (source candidate : Circuit n)
    (certificate : CancellationCertificate n)
    (accepted : checkCancellationCertificate source candidate certificate = true) :
    gateCount source = gateCount candidate + 2 * certificate.length := by
  have replayed : replayCancellations source certificate = some candidate := by
    simpa only [checkCancellationCertificate, decide_eq_true_eq] using accepted
  exact (replayCancellations_correct source candidate certificate replayed).2

theorem checkCancellationCertificate_gateCount_le {n : Nat} (source candidate : Circuit n)
    (certificate : CancellationCertificate n)
    (accepted : checkCancellationCertificate source candidate certificate = true) :
    gateCount candidate ≤ gateCount source := by
  -- The exact count theorem also accounts for reflexive, zero-step certificates.
  have removed := checkCancellationCertificate_gateCount source candidate certificate accepted
  omega

end QuantumValidation.General
