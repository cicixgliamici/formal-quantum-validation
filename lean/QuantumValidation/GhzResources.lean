import QuantumValidation.Resources
import QuantumValidation.ParametricGhz

/-!
Closed forms for the existing fan-out GHZ family, on every nonempty register.
The common control wire serializes its CNOTs under the scheduler in `Resources`.
These are costs of the actual syntax proved correct by `ghz_correct`.
-/

namespace QuantumValidation.General

@[simp] theorem ghzFanout_gateCount {n : Nat} (count : Nat) (inRange : count + 1 ≤ n) :
    gateCount (ghzFanout count inRange) = count := by
  -- The recursive constructor appends exactly one gate at each step.
  induction count with
  | zero => rfl
  | succ previous inductionHypothesis =>
      simp only [ghzFanout, gateCount_append, inductionHypothesis]
      rfl

@[simp] theorem ghzFanout_cnotCount {n : Nat} (count : Nat) (inRange : count + 1 ≤ n) :
    cnotCount (ghzFanout count inRange) = count := by
  induction count with
  | zero => rfl
  | succ previous inductionHypothesis =>
      simp [ghzFanout, inductionHypothesis, cnotCount, fanoutGate, Gate.cnotCost]

/-- Including the initial H's wire handles the empty fan-out uniformly. -/
theorem ghzFanout_width {n : Nat} (count : Nat) (inRange : count + 1 ≤ n) :
    max 1 (circuitWidth (ghzFanout count inRange)) = count + 1 := by
  induction count with
  | zero => rfl
  | succ previous inductionHypothesis =>
      have previousWidth := inductionHypothesis (by omega)
      simp [ghzFanout, circuitWidth_append, circuitWidth, fanoutGate,
        Gate.width, Gate.qubits]
      omega

theorem ghzFanout_shared_control {n : Nat} (count : Nat) (inRange : count + 1 ≤ n)
    (nonempty : 0 < n) :
    ∀ gate ∈ ghzFanout count inRange, (⟨0, nonempty⟩ : Fin n) ∈ gate.qubits := by
  -- Every recursively appended CNOT uses the same control address.
  induction count with
  | zero => simp [ghzFanout]
  | succ previous inductionHypothesis =>
      intro gate member
      simp only [ghzFanout, List.mem_append, List.mem_singleton] at member
      rcases member with earlier | lastGate
      · exact inductionHypothesis (by omega) gate earlier
      · subst gate
        simp [fanoutGate, Gate.qubits]

@[simp] theorem ghzCircuit_width (n : Nat) (nonempty : 0 < n) :
    circuitWidth (ghzCircuit n nonempty) = n := by
  simpa [ghzCircuit, circuitWidth, Gate.width, Gate.qubits,
    Nat.sub_add_cancel (by omega : 1 ≤ n)] using
    ghzFanout_width (n - 1) (by omega : n - 1 + 1 ≤ n)

@[simp] theorem ghzCircuit_gateCount (n : Nat) (nonempty : 0 < n) :
    gateCount (ghzCircuit n nonempty) = n := by
  -- One H plus n - 1 CNOTs, including the one-qubit boundary case.
  rw [ghzCircuit, gateCount_append, ghzFanout_gateCount]
  change 1 + (n - 1) = n
  omega

@[simp] theorem ghzCircuit_cnotCount (n : Nat) (nonempty : 0 < n) :
    cnotCount (ghzCircuit n nonempty) = n - 1 := by
  simp [ghzCircuit, cnotCount, Gate.cnotCost]

@[simp] theorem ghzCircuit_logicalDepth (n : Nat) (nonempty : 0 < n) :
    logicalDepth (ghzCircuit n nonempty) = n := by
  rw [logicalDepth_eq_gateCount_of_shared_wire (ghzCircuit n nonempty) ⟨0, nonempty⟩]
  · exact ghzCircuit_gateCount n nonempty
  · intro gate member
    simp only [ghzCircuit, List.mem_append, List.mem_singleton] at member
    rcases member with initial | fanout
    · subst gate
      simp [Gate.qubits]
    · exact ghzFanout_shared_control (n - 1) _ nonempty gate fanout

end QuantumValidation.General
