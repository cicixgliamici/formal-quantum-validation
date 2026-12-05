import QuantumValidation.IRTranslation

/-!
Generated from circuit IR and contract schema version 0.1.
Regenerate this module instead of editing it by hand.
-/

namespace QuantumValidation
namespace General

/-- Source operation syntax; copying JSON into this value remains trusted. -/
def generatedBellStatePreparationSource : List IR.Operation :=
  [.h 0, .cnot 0 1]

/-- Gate order is copied from the validated circuit IR. -/
def generatedBellStatePreparationCircuit : Circuit 2 :=
  [.h 0, .cnot 0 1 (by decide)]

/-- Lean checks bounds, distinct operands, and exact translation order. -/
theorem generatedBellStatePreparationCircuitTranslation :
    IR.compile 2 generatedBellStatePreparationSource = some generatedBellStatePreparationCircuit := by
  rfl

/-- Exact input amplitudes in little-endian basis order. -/
noncomputable def generatedBellStatePreparationInput : State 2 :=
  fun basis => (if basis 1 then (if basis 0 then 0 else 0) else (if basis 0 then 0 else 1))

/-- Exact target amplitudes; global phase is part of the specification. -/
noncomputable def generatedBellStatePreparationTarget : State 2 :=
  fun basis => (if basis 1 then (if basis 0 then invSqrtTwo else 0) else (if basis 0 then 0 else invSqrtTwo))

/-- This obligation proves state preparation, not resource or sampling fields. -/
theorem generatedBellStatePreparationCorrect :
    denote generatedBellStatePreparationCircuit generatedBellStatePreparationInput = generatedBellStatePreparationTarget := by
  classical
  -- Function extensionality reduces state equality to amplitudes.
  funext basis
  -- Exhaustive basis cases are intended only for small fixed-size circuits.
  cases bit0 : basis 0 <;> cases bit1 : basis 1 <;>
    simp [
      denote,
      generatedBellStatePreparationCircuit,
      generatedBellStatePreparationInput,
      generatedBellStatePreparationTarget,
      Gate.apply,
      setBit,
      flipBit,
      bit0, bit1
    ]

/-- Lift state preparation to the source IR using universal translation soundness. -/
theorem generatedBellStatePreparationCorrectSource :
    IR.evaluate generatedBellStatePreparationSource generatedBellStatePreparationInput = generatedBellStatePreparationTarget := by
  exact IR.source_correct generatedBellStatePreparationSource generatedBellStatePreparationCircuit
    generatedBellStatePreparationCircuitTranslation generatedBellStatePreparationInput generatedBellStatePreparationTarget generatedBellStatePreparationCorrect

end General
end QuantumValidation
