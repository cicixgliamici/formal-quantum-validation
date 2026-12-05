import QuantumValidation.GeneralCircuit

/-!
Checked lowering of the typed operation fragment of circuit IR 0.1.

Source operands are natural numbers, so malformed bounds and aliased operands
can be represented and rejected. The source evaluator uses natural-number bit
access directly; it does not call the compiler or the target gate evaluator.
JSON parsing, schema/arity validation, and contract serialization are outside
this theorem. In particular, this is not a verified Qiskit extractor.
-/

namespace QuantumValidation.General.IR

/-- Source syntax fixes gate arity but deliberately leaves indices unchecked. -/
inductive Operation where
  | identity (target : Nat)
  | x (target : Nat)
  | z (target : Nat)
  | h (target : Nat)
  | cnot (control target : Nat)
  | swap (left right : Nat)
  deriving DecidableEq, Repr

/-- Read an unchecked index; invalid reads have a total, explicit default. -/
def readBit {n : Nat} (basis : Basis n) (index : Nat) : Bool :=
  if bound : index < n then basis ⟨index, bound⟩ else false

/-- Update by integer position, independently of target `Function.update`. -/
def writeBit {n : Nat} (basis : Basis n) (index : Nat) (value : Bool) : Basis n :=
  fun bit => if bit.val = index then value else basis bit

/-- Source semantics is total, but only successfully compiled inputs are certified. -/
noncomputable def Operation.apply {n : Nat} : Operation → State n → State n
  | .identity _, state => state
  | .x target, state =>
      fun basis => state (writeBit basis target (!(readBit basis target)))
  | .z target, state =>
      fun basis => if readBit basis target then -state basis else state basis
  | .h target, state =>
      fun basis =>
        let zeroAmplitude := state (writeBit basis target false)
        let oneAmplitude := state (writeBit basis target true)
        if readBit basis target then
          (zeroAmplitude - oneAmplitude) * invSqrtTwo
        else
          (zeroAmplitude + oneAmplitude) * invSqrtTwo
  | .cnot control target, state =>
      fun basis =>
        if readBit basis control then
          state (writeBit basis target (!(readBit basis target)))
        else state basis
  | .swap left right, state =>
      fun basis => state
        (writeBit (writeBit basis left (readBit basis right)) right (readBit basis left))

/-- Compile bounds into `Fin` witnesses; never truncate an invalid index. -/
def compileIndex (n index : Nat) : Option (Fin n) :=
  if bound : index < n then some ⟨index, bound⟩ else none

/-- Two-qubit gates additionally require distinct operands in the target type. -/
def compilePair (n left right : Nat)
    (constructor : (a b : Fin n) → a ≠ b → Gate n) : Option (Gate n) := do
  let a ← compileIndex n left
  let b ← compileIndex n right
  if distinct : a ≠ b then some (constructor a b distinct) else none

/-- A failed operation rejects the translation instead of omitting a gate. -/
def compileOperation (n : Nat) : Operation → Option (Gate n)
  | .identity target => (compileIndex n target).map Gate.identity
  | .x target => (compileIndex n target).map Gate.x
  | .z target => (compileIndex n target).map Gate.z
  | .h target => (compileIndex n target).map Gate.h
  | .cnot control target => compilePair n control target Gate.cnot
  | .swap left right => compilePair n left right Gate.swap

/-- Recursive compilation preserves the execution order of the source list. -/
def compile (n : Nat) : List Operation → Option (Circuit n)
  | [] => some []
  | operation :: remaining => do
      let gate ← compileOperation n operation
      let circuit ← compile n remaining
      pure (gate :: circuit)

/-- Source circuits execute from left to right, like IR 0.1. -/
noncomputable def evaluate {n : Nat} (operations : List Operation) (input : State n) :
    State n :=
  operations.foldl (fun state operation => operation.apply state) input

@[simp] theorem readBit_valid {n : Nat} (basis : Basis n) (target : Fin n) :
    readBit basis target.val = basis target := by
  simp [readBit, target.isLt]

@[simp] theorem writeBit_valid {n : Nat} (basis : Basis n) (target : Fin n)
    (value : Bool) : writeBit basis target.val value = setBit basis target value := by
  -- Integer equality and bounded-index equality identify the same bit.
  funext bit
  simp [writeBit, setBit, Function.update_apply, Fin.ext_iff]

theorem compileIndex_value {n index : Nat} {target : Fin n}
    (accepted : compileIndex n index = some target) : target.val = index := by
  unfold compileIndex at accepted
  split at accepted
  · cases accepted
    rfl
  · contradiction

theorem compilePair_preserves {n left right : Nat}
    (constructor : (a b : Fin n) → a ≠ b → Gate n)
    {gate : Gate n} (accepted : compilePair n left right constructor = some gate) :
    ∃ (a b : Fin n) (distinct : a ≠ b),
      a.val = left ∧ b.val = right ∧ gate = constructor a b distinct := by
  -- Exposing each successful bind also exposes its checked operand witnesses.
  unfold compilePair at accepted
  cases first : compileIndex n left with
  | none => simp [first] at accepted
  | some a =>
    cases second : compileIndex n right with
    | none => simp [first, second] at accepted
    | some b =>
      by_cases distinct : a ≠ b
      · simp [first, second, distinct] at accepted
        exact ⟨a, b, distinct, compileIndex_value first,
          compileIndex_value second, accepted.symm⟩
      · simp [first, second, distinct] at accepted

/-- Every accepted gate preserves exact amplitudes for every input state. -/
theorem compileOperation_preserves {n : Nat} (operation : Operation)
    (gate : Gate n) (accepted : compileOperation n operation = some gate)
    (input : State n) : gate.apply input = operation.apply input := by
  cases operation with
  | identity target | x target | z target | h target =>
    simp only [compileOperation] at accepted
    cases checked : compileIndex n target with
    | none => simp [checked] at accepted
    | some operand =>
      have position := compileIndex_value checked
      simp [checked] at accepted
      subst gate
      subst target
      simp [Gate.apply, Operation.apply, flipBit]
  | cnot control target | swap control target =>
    obtain ⟨a, b, distinct, first, second, result⟩ :=
      compilePair_preserves _ accepted
    subst gate
    subst control
    subst target
    simp [Gate.apply, Operation.apply, flipBit]

/-- Translation preserves the whole operator, not only a selected initial state. -/
theorem compile_preserves {n : Nat} (operations : List Operation)
    (circuit : Circuit n) (accepted : compile n operations = some circuit)
    (input : State n) : denote circuit input = evaluate operations input := by
  induction operations generalizing circuit input with
  | nil =>
    simp [compile] at accepted
    subst circuit
    rfl
  | cons operation remaining inductionHypothesis =>
    cases first : compileOperation n operation with
    | none => simp [compile, first] at accepted
    | some gate =>
      cases rest : compile n remaining with
      | none => simp [compile, first, rest] at accepted
      | some tail =>
        simp [compile, first, rest] at accepted
        subst circuit
        change denote tail (gate.apply input) = evaluate remaining (operation.apply input)
        rw [compileOperation_preserves operation gate first]
        exact inductionHypothesis tail rest _

/-- Transfer a target-state proof back to the source operations actually compiled. -/
theorem source_correct {n : Nat} (operations : List Operation) (circuit : Circuit n)
    (accepted : compile n operations = some circuit) (input target : State n)
    (correct : denote circuit input = target) : evaluate operations input = target := by
  rw [← compile_preserves operations circuit accepted input]
  exact correct

end QuantumValidation.General.IR
