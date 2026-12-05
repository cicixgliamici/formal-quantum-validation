import QuantumValidation.IRTranslation

/-!
Kernel-checked boundary regressions for the source-to-target compiler.
Concrete checks complement the all-register-size preservation theorem.
-/

namespace QuantumValidation.General.IR

/-- Exercise all six source constructors, reversed operands, and a spectator bit. -/
example : compile 3 [.identity 2, .x 1, .z 0, .h 2, .cnot 2 0, .swap 2 0] =
    some [.identity 2, .x 1, .z 0, .h 2, .cnot 2 0 (by decide),
      .swap 2 0 (by decide)] := by rfl

/-- An empty source keeps every amplitude unchanged. -/
example (n : Nat) : compile n [] = some [] := rfl

/-- Bounds checking must reject the first index outside the register. -/
example : compile 2 [.identity 2] = none := by decide
example : compile 2 [.x 2] = none := by decide
example : compile 2 [.z 2] = none := by decide
example : compile 2 [.h 2] = none := by decide
example : compile 2 [.cnot 2 0] = none := by decide
example : compile 2 [.cnot 0 2] = none := by decide
example : compile 2 [.swap 2 0] = none := by decide
example : compile 2 [.swap 0 2] = none := by decide

/-- In-range indices still cannot alias in a two-qubit gate. -/
example : compile 2 [.cnot 1 1] = none := by decide
example : compile 2 [.swap 0 0] = none := by decide

/-- A failure in the middle rejects the complete circuit, including its suffix. -/
example : compile 2 [.h 0, .x 2, .z 1] = none := by decide

/-- Reordering noncommuting gates cannot satisfy the compilation obligation. -/
example : compile 1 [.x 0, .h 0] ≠ some [.h 0, .x 0] := by
  intro accepted
  cases accepted

/-- Reversing CNOT roles cannot satisfy the compilation obligation. -/
example : compile 2 [.cnot 1 0] ≠ some [.cnot 0 1 (by decide)] := by
  intro accepted
  cases accepted

/-- A zero-qubit register cannot contain a gate, even though its empty list compiles. -/
example : compile 0 [.h 0] = none := by decide

end QuantumValidation.General.IR
