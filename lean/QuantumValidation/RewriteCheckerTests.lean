import QuantumValidation.RewriteChecker

/-! Kernel-checked acceptance and rejection tests, independent of Python replay. -/

namespace QuantumValidation.General

-- Fixed addresses keep the tests readable while still checking operand order.
private def firstWire : Fin 3 := ⟨0, by decide⟩
private def middleWire : Fin 3 := ⟨1, by decide⟩
private def lastWire : Fin 3 := ⟨2, by decide⟩
private def forwardCnot : Gate 3 := .cnot firstWire lastWire (by decide)
private def backwardCnot : Gate 3 := .cnot lastWire firstWire (by decide)
private def forwardSwap : Gate 3 := .swap firstWire lastWire (by decide)
private def backwardSwap : Gate 3 := .swap lastWire firstWire (by decide)

-- Every gate in the existing catalog is accepted without gate-specific tactics.
example : checkCancellationCertificate [.x firstWire, .x firstWire] []
    [⟨0, .x firstWire⟩] = true := by decide
example : checkCancellationCertificate [.z firstWire, .z firstWire] []
    [⟨0, .z firstWire⟩] = true := by decide
example : checkCancellationCertificate [.h firstWire, .h firstWire] []
    [⟨0, .h firstWire⟩] = true := by decide
example : checkCancellationCertificate [forwardCnot, forwardCnot] []
    [⟨0, forwardCnot⟩] = true := by decide
example : checkCancellationCertificate [forwardSwap, forwardSwap] []
    [⟨0, forwardSwap⟩] = true := by decide

-- Cancelling inside a prefix exposes a new pair; later positions are dynamic.
private def nestedSource : Circuit 3 :=
  [.x firstWire, .h middleWire, .h middleWire, .x firstWire,
    forwardCnot, forwardCnot, .z lastWire]
private def nestedCertificate : CancellationCertificate 3 :=
  [⟨1, .h middleWire⟩, ⟨0, .x firstWire⟩, ⟨0, forwardCnot⟩]

example : replayCancellations nestedSource nestedCertificate = some [.z lastWire] := by decide
example : checkCancellationCertificate nestedSource [.z lastWire] nestedCertificate = true := by
  decide

-- These specialize the general theorems, including arbitrary complex input states.
example : CircuitEquivalent nestedSource [.z lastWire] :=
  checkCancellationCertificate_sound _ _ nestedCertificate (by decide)
example : gateCount nestedSource = gateCount [.z lastWire] + 2 * nestedCertificate.length :=
  checkCancellationCertificate_gateCount _ _ nestedCertificate (by decide)
example : gateCount [.z lastWire] ≤ gateCount nestedSource :=
  checkCancellationCertificate_gateCount_le _ _ nestedCertificate (by decide)

-- Partial certificates and non-leftmost choices need no producer-specific strategy.
example : checkCancellationCertificate
    [.x firstWire, .x firstWire, .z middleWire, .z middleWire]
    [.z middleWire, .z middleWire] [⟨0, .x firstWire⟩] = true := by decide
example : checkCancellationCertificate
    [.x firstWire, .x firstWire, .z middleWire, .z middleWire] []
    [⟨2, .z middleWire⟩, ⟨0, .x firstWire⟩] = true := by decide

-- Reflexive certificates work on empty registers and on nonempty circuits.
example : checkCancellationCertificate ([] : Circuit 0) [] [] = true := by decide
example : checkCancellationCertificate [.h firstWire] [.h firstWire] [] = true := by decide

-- Invalid positions include past-the-end indices and a missing second gate.
example : checkCancellationCertificate [.x firstWire, .x firstWire] []
    [⟨100, .x firstWire⟩] = false := by decide
example : checkCancellationCertificate [.x firstWire, .x firstWire] []
    [⟨1, .x firstWire⟩] = false := by decide
example : checkCancellationCertificate ([] : Circuit 3) []
    [⟨0, .x firstWire⟩] = false := by decide

-- A descriptor must match both adjacent instructions, including gate kind and operands.
example : checkCancellationCertificate [.x firstWire, .x firstWire] []
    [⟨0, .h firstWire⟩] = false := by decide
example : checkCancellationCertificate [.x firstWire, .h firstWire] []
    [⟨0, .x firstWire⟩] = false := by decide
example : checkCancellationCertificate [.x firstWire, .x middleWire] []
    [⟨0, .x firstWire⟩] = false := by decide
example : checkCancellationCertificate [forwardCnot, backwardCnot] []
    [⟨0, forwardCnot⟩] = false := by decide
example : checkCancellationCertificate [forwardSwap, backwardSwap] []
    [⟨0, forwardSwap⟩] = false := by decide

-- Catalog and adjacency restrictions apply even to semantically harmless changes.
example : checkCancellationCertificate [.identity firstWire, .identity firstWire] []
    [⟨0, .identity firstWire⟩] = false := by decide
example : checkCancellationCertificate [.h firstWire, .x middleWire, .h firstWire]
    [.x middleWire] [⟨0, .h firstWire⟩] = false := by decide

-- Valid local deletions cannot certify a different claimed endpoint.
example : checkCancellationCertificate [.x firstWire, .x firstWire] [.z firstWire]
    [⟨0, .x firstWire⟩] = false := by decide
example : checkCancellationCertificate [.x firstWire, .x firstWire] [] [] = false := by decide

-- A bad later step invalidates the entire certificate, including earlier valid steps.
example : replayCancellations nestedSource
    [⟨1, .h middleWire⟩, ⟨1, .x firstWire⟩] = none := by decide
example : checkCancellationCertificate [.x firstWire, .x firstWire] []
    [⟨0, .x firstWire⟩, ⟨0, .x firstWire⟩] = false := by decide

end QuantumValidation.General
