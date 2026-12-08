import QuantumValidation.GhzResources

/-! Kernel-checked resource regressions, included in the default Lake target. -/

namespace QuantumValidation.General

-- Empty registers and empty circuits have no resource requirements.
example : (circuitWidth ([] : Circuit 0), gateCount ([] : Circuit 0),
    cnotCount ([] : Circuit 0), logicalDepth ([] : Circuit 0)) = (0, 0, 0, 0) := by decide

-- Sparse addressing uses the register span, rather than counting active wires.
example : circuitWidth ([.x ⟨4, by decide⟩] : Circuit 6) = 5 := by decide

-- Disjoint gates overlap even when they lie on opposite sides of composition.
example : logicalDepth (([.h ⟨0, by decide⟩] : Circuit 2) ++
    [.x ⟨1, by decide⟩]) = 1 := by decide

-- A common operand forces the second gate to occupy a new time layer.
example : logicalDepth ([.h ⟨0, by decide⟩, .x ⟨0, by decide⟩] : Circuit 2) = 2 := by decide

-- A two-wire gate waits for both operands and updates both completion times.
example : logicalDepth ([.h ⟨0, by decide⟩, .x ⟨1, by decide⟩,
    .cnot ⟨0, by decide⟩ ⟨1, by decide⟩ (by decide),
    .z ⟨1, by decide⟩] : Circuit 2) = 3 := by decide

-- Earliest-start scheduling can place a later independent gate in an earlier layer.
example : logicalDepth ([.h ⟨0, by decide⟩, .x ⟨0, by decide⟩,
    .z ⟨1, by decide⟩] : Circuit 2) = 2 := by decide

-- A late target delays CNOT, whose completion also reserves its control wire.
example : logicalDepth ([.x ⟨1, by decide⟩, .z ⟨1, by decide⟩,
    .cnot ⟨0, by decide⟩ ⟨1, by decide⟩ (by decide),
    .h ⟨0, by decide⟩] : Circuit 2) = 4 := by decide

-- Width takes a maximum while both counters add across a shared register.
example : let first : Circuit 3 := [.h ⟨0, by decide⟩]
    let second : Circuit 3 := [.cnot ⟨0, by decide⟩ ⟨2, by decide⟩ (by decide)]
    (circuitWidth (first ++ second), gateCount (first ++ second),
      cnotCount (first ++ second)) = (3, 2, 1) := by decide

-- A late target delays CNOT, whose completion also reserves its control wire.
example : logicalDepth ([.x ⟨1, by decide⟩, .z ⟨1, by decide⟩,
    .cnot ⟨0, by decide⟩ ⟨1, by decide⟩ (by decide),
    .h ⟨0, by decide⟩] : Circuit 2) = 4 := by decide

-- Width takes a maximum while both counters add across a shared register.
example : let first : Circuit 3 := [.h ⟨0, by decide⟩]
    let second : Circuit 3 := [.cnot ⟨0, by decide⟩ ⟨2, by decide⟩ (by decide)]
    (circuitWidth (first ++ second), gateCount (first ++ second),
      cnotCount (first ++ second)) = (3, 2, 1) := by decide

-- Identity is an explicit instruction; SWAP is one primitive, not three CNOTs.
example : (gateCount ([.identity ⟨0, by decide⟩,
    .swap ⟨0, by decide⟩ ⟨1, by decide⟩ (by decide)] : Circuit 2),
    cnotCount ([.identity ⟨0, by decide⟩,
    .swap ⟨0, by decide⟩ ⟨1, by decide⟩ (by decide)] : Circuit 2),
    logicalDepth ([.identity ⟨0, by decide⟩,
    .swap ⟨0, by decide⟩ ⟨1, by decide⟩ (by decide)] : Circuit 2)) = (2, 0, 2) := by decide

-- Boundary and larger cases guard the closed forms for the existing GHZ family.
example : (circuitWidth (ghzCircuit 1 (by decide)), gateCount (ghzCircuit 1 (by decide)),
    cnotCount (ghzCircuit 1 (by decide)), logicalDepth (ghzCircuit 1 (by decide))) =
    (1, 1, 0, 1) := by decide

example : (circuitWidth (ghzCircuit 2 (by decide)), gateCount (ghzCircuit 2 (by decide)),
    cnotCount (ghzCircuit 2 (by decide)), logicalDepth (ghzCircuit 2 (by decide))) =
    (2, 2, 1, 2) := by decide

example : (circuitWidth (ghzCircuit 5 (by decide)), gateCount (ghzCircuit 5 (by decide)),
    cnotCount (ghzCircuit 5 (by decide)), logicalDepth (ghzCircuit 5 (by decide))) =
    (5, 5, 4, 5) := by decide

-- Resource and semantic theorems refer to exactly the same circuit expression.
example (n : Nat) (nonempty : 0 < n) :
    denote (ghzCircuit n nonempty) (ket (prefixBasis 0)) = ghzState n ∧
    circuitWidth (ghzCircuit n nonempty) = n ∧
    gateCount (ghzCircuit n nonempty) = n ∧
    cnotCount (ghzCircuit n nonempty) = n - 1 ∧
    logicalDepth (ghzCircuit n nonempty) = n := by
  exact ⟨ghz_correct n nonempty, ghzCircuit_width n nonempty,
    ghzCircuit_gateCount n nonempty, ghzCircuit_cnotCount n nonempty,
    ghzCircuit_logicalDepth n nonempty⟩

end QuantumValidation.General
