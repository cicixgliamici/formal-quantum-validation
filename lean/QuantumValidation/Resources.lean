import QuantumValidation.GeneralCircuit
import Mathlib.Data.Finset.Lattice.Fold

/-!
Compositional, syntactic resources for the existing `General.Circuit` language.
Every listed gate, including identity and SWAP, costs one logical time unit.
The scheduler preserves order on each wire and starts each gate as soon as all
its operands are free. It assumes unlimited parallelism on disjoint wires,
all-to-all connectivity, and no routing, measurement, or optimization pass.
-/

namespace QuantumValidation.General

/-- Operands reserved by a gate, including the operand of explicit identity. -/
def Gate.qubits {n : Nat} : Gate n → Finset (Fin n)
  | .identity target | .x target | .z target | .h target => {target}
  | .cnot control target _ => {control, target}
  | .swap left right _ => {left, right}

/-- Address span: zero for no operands, otherwise the largest index plus one. -/
def Gate.width {n : Nat} (gate : Gate n) : Nat :=
  gate.qubits.sup (fun qubit => qubit.val + 1)

/-- Required register span; holes below the largest address still occupy wires. -/
def circuitWidth {n : Nat} : Circuit n → Nat
  | [] => 0
  | gate :: rest => max gate.width (circuitWidth rest)

/-- Count all syntax nodes, without removing explicit identities. -/
def gateCount {n : Nat} (circuit : Circuit n) : Nat := circuit.length

/-- CNOTs count once; SWAP remains a primitive and contributes zero here. -/
def Gate.cnotCost {n : Nat} : Gate n → Nat
  | .cnot _ _ _ => 1
  | _ => 0

/-- Count only CNOT constructors in the execution-ordered list. -/
def cnotCount {n : Nat} : Circuit n → Nat
  | [] => 0
  | gate :: rest => gate.cnotCost + cnotCount rest

/-- Completion time of the last scheduled gate on each wire. -/
abbrev WireClocks (n : Nat) := Fin n → Nat

/-- The next gate waits for its latest occupied operand. -/
def gateStart {n : Nat} (gate : Gate n) (clocks : WireClocks n) : Nat :=
  gate.qubits.sup clocks

/-- Reserve all operands until one unit after the gate's earliest start. -/
def scheduleGate {n : Nat} (gate : Gate n) (clocks : WireClocks n) : WireClocks n :=
  fun qubit => if qubit ∈ gate.qubits then gateStart gate clocks + 1 else clocks qubit

/-- Schedule in list order; wire clocks allow independent gates to overlap. -/
def schedule {n : Nat} (circuit : Circuit n) (clocks : WireClocks n) : WireClocks n :=
  circuit.foldl (fun current gate => scheduleGate gate current) clocks

/-- The empty supremum is zero, covering a zero-qubit empty circuit. -/
def clockHeight {n : Nat} (clocks : WireClocks n) : Nat :=
  Finset.univ.sup clocks

/-- Last completion time when every wire is initially free at time zero. -/
def logicalDepth {n : Nat} (circuit : Circuit n) : Nat :=
  clockHeight (schedule circuit (fun _ => 0))

@[simp] theorem circuitWidth_append {n : Nat} (first second : Circuit n) :
    circuitWidth (first ++ second) = max (circuitWidth first) (circuitWidth second) := by
  -- Sharing a register reuses addresses instead of adding register sizes.
  induction first with
  | nil => simp [circuitWidth]
  | cons gate rest inductionHypothesis =>
      simp [circuitWidth, inductionHypothesis, max_assoc]

@[simp] theorem gateCount_append {n : Nat} (first second : Circuit n) :
    gateCount (first ++ second) = gateCount first + gateCount second := by
  simp [gateCount]

@[simp] theorem cnotCount_append {n : Nat} (first second : Circuit n) :
    cnotCount (first ++ second) = cnotCount first + cnotCount second := by
  induction first with
  | nil => simp [cnotCount]
  | cons gate rest inductionHypothesis =>
      simp [cnotCount, inductionHypothesis, Nat.add_assoc]

theorem circuitWidth_le_register {n : Nat} (circuit : Circuit n) :
    circuitWidth circuit ≤ n := by
  -- `Fin n` is already the bounds certificate in the existing semantics.
  induction circuit with
  | nil => exact Nat.zero_le _
  | cons gate rest inductionHypothesis =>
      apply max_le _ inductionHypothesis
      exact Finset.sup_le (fun qubit _ => by omega)

theorem cnotCount_le_gateCount {n : Nat} (circuit : Circuit n) :
    cnotCount circuit ≤ gateCount circuit := by
  induction circuit with
  | nil => simp [cnotCount, gateCount]
  | cons gate rest inductionHypothesis =>
      cases gate <;> simp_all [cnotCount, Gate.cnotCost, gateCount] <;> omega

@[simp] theorem schedule_append {n : Nat} (first second : Circuit n)
    (clocks : WireClocks n) :
    schedule (first ++ second) clocks = schedule second (schedule first clocks) := by
  -- This is the same execution-order fold law used by `denote`.
  simp [schedule, List.foldl_append]

theorem clock_le_height {n : Nat} (clocks : WireClocks n) (qubit : Fin n) :
    clocks qubit ≤ clockHeight clocks :=
  Finset.le_sup (f := clocks) (Finset.mem_univ qubit)

theorem clockHeight_mono {n : Nat} {left right : WireClocks n}
    (bounded : ∀ qubit, left qubit ≤ right qubit) :
    clockHeight left ≤ clockHeight right := by
  -- Taking a maximum preserves every pointwise clock bound.
  exact Finset.sup_le (fun qubit _ => (bounded qubit).trans (clock_le_height right qubit))

theorem scheduleGate_inflationary {n : Nat} (gate : Gate n) (clocks : WireClocks n)
    (qubit : Fin n) : clocks qubit ≤ scheduleGate gate clocks qubit := by
  -- Occupied wires advance past their own clock; other wires retain it.
  by_cases occupied : qubit ∈ gate.qubits
  · have waiting := Finset.le_sup (f := clocks) occupied
    simp only [scheduleGate, if_pos occupied, gateStart]
    omega
  · simp [scheduleGate, occupied]

/-- Offset bounds make composition possible without inserting a global barrier. -/
theorem scheduleGate_le_offset {n : Nat} (gate : Gate n)
    (left right : WireClocks n) (offset : Nat)
    (bounded : ∀ qubit, left qubit ≤ offset + right qubit) :
    ∀ qubit, scheduleGate gate left qubit ≤ offset + scheduleGate gate right qubit := by
  -- Operand maxima preserve the offset bound, as does the unit duration.
  have starts : gateStart gate left ≤ offset + gateStart gate right := by
    apply Finset.sup_le
    intro qubit occupied
    exact (bounded qubit).trans (Nat.add_le_add_left (Finset.le_sup occupied) offset)
  intro qubit
  by_cases occupied : qubit ∈ gate.qubits
  · simp only [scheduleGate, if_pos occupied]
    omega
  · simpa [scheduleGate, occupied] using bounded qubit

theorem schedule_le_offset {n : Nat} (circuit : Circuit n)
    (left right : WireClocks n) (offset : Nat)
    (bounded : ∀ qubit, left qubit ≤ offset + right qubit) :
    ∀ qubit, schedule circuit left qubit ≤ offset + schedule circuit right qubit := by
  -- Generalize initial clocks because every induction step changes them.
  induction circuit generalizing left right with
  | nil => exact bounded
  | cons gate rest inductionHypothesis =>
      exact inductionHypothesis _ _ (scheduleGate_le_offset gate left right offset bounded)

theorem schedule_inflationary {n : Nat} (circuit : Circuit n) (clocks : WireClocks n) :
    ∀ qubit, clocks qubit ≤ schedule circuit clocks qubit := by
  -- Compose the one-gate lower bounds in execution order.
  induction circuit generalizing clocks with
  | nil => intro qubit; exact le_rfl
  | cons gate rest inductionHypothesis =>
      intro qubit
      exact (scheduleGate_inflationary gate clocks qubit).trans
        (inductionHypothesis (scheduleGate gate clocks) qubit)

/-- Composition can overlap disjoint wires, but cannot shorten either block. -/
theorem logicalDepth_append_lower {n : Nat} (first second : Circuit n) :
    max (logicalDepth first) (logicalDepth second) ≤ logicalDepth (first ++ second) := by
  unfold logicalDepth
  rw [schedule_append]
  apply max_le
  · exact clockHeight_mono (schedule_inflationary second (schedule first (fun _ => 0)))
  · apply clockHeight_mono
    simpa only [Nat.zero_add] using
      schedule_le_offset second (fun _ => 0) (schedule first (fun _ => 0)) 0
        (fun qubit => Nat.zero_le _)

/-- Finishing the first block before starting the second is always an upper bound. -/
theorem logicalDepth_append_upper {n : Nat} (first second : Circuit n) :
    logicalDepth (first ++ second) ≤ logicalDepth first + logicalDepth second := by
  have bounded := schedule_le_offset second (schedule first (fun _ => 0))
    (fun _ => 0) (logicalDepth first) (fun qubit => clock_le_height _ qubit)
  rw [logicalDepth, schedule_append]
  apply Finset.sup_le
  intro qubit _
  exact (bounded qubit).trans (Nat.add_le_add_left (clock_le_height _ qubit) _)

theorem scheduleGate_height_le {n : Nat} (gate : Gate n) (clocks : WireClocks n) :
    clockHeight (scheduleGate gate clocks) ≤ clockHeight clocks + 1 := by
  -- No operand starts later than the previous global maximum.
  have starts : gateStart gate clocks ≤ clockHeight clocks :=
    Finset.sup_le (fun qubit _ => clock_le_height clocks qubit)
  apply Finset.sup_le
  intro qubit _
  by_cases occupied : qubit ∈ gate.qubits
  · simpa [scheduleGate, occupied] using Nat.add_le_add_right starts 1
  · simp only [scheduleGate, if_neg occupied]
    exact (clock_le_height clocks qubit).trans (Nat.le_succ _)

theorem schedule_height_le {n : Nat} (circuit : Circuit n) (clocks : WireClocks n) :
    clockHeight (schedule circuit clocks) ≤ clockHeight clocks + gateCount circuit := by
  -- Each listed gate raises the maximum clock by at most one unit.
  induction circuit generalizing clocks with
  | nil => simp [schedule, gateCount]
  | cons gate rest inductionHypothesis =>
      have tailBound := inductionHypothesis (scheduleGate gate clocks)
      have headBound := scheduleGate_height_le gate clocks
      simp only [schedule, List.foldl_cons, gateCount, List.length_cons] at *
      omega

theorem logicalDepth_le_gateCount {n : Nat} (circuit : Circuit n) :
    logicalDepth circuit ≤ gateCount circuit := by
  -- Prove the zero-clock height directly, including an empty register.
  have zeroHeight : clockHeight (fun _ : Fin n => 0) = 0 := by
    apply Nat.eq_zero_of_le_zero
    exact Finset.sup_le (fun _ _ => le_rfl)
  simpa only [logicalDepth, zeroHeight, Nat.zero_add] using
    schedule_height_le circuit (fun _ => 0)

/-- A common operand forces every gate to wait for its predecessor. -/
theorem shared_wire_serial {n : Nat} (circuit : Circuit n) (qubit : Fin n)
    (shared : ∀ gate ∈ circuit, qubit ∈ gate.qubits) (clocks : WireClocks n) :
    clocks qubit + gateCount circuit ≤ schedule circuit clocks qubit := by
  induction circuit generalizing clocks with
  | nil => simp [gateCount, schedule]
  | cons gate rest inductionHypothesis =>
      have occupied := shared gate (by simp)
      have waiting : clocks qubit ≤ gateStart gate clocks := Finset.le_sup occupied
      have next := inductionHypothesis (fun item member => shared item (by simp [member]))
        (scheduleGate gate clocks)
      simp only [scheduleGate, if_pos occupied] at next
      simp only [gateCount, List.length_cons, schedule, List.foldl_cons] at *
      omega

theorem logicalDepth_eq_gateCount_of_shared_wire {n : Nat} (circuit : Circuit n)
    (qubit : Fin n) (shared : ∀ gate ∈ circuit, qubit ∈ gate.qubits) :
    logicalDepth circuit = gateCount circuit := by
  apply Nat.le_antisymm (logicalDepth_le_gateCount circuit)
  have serial := shared_wire_serial circuit qubit shared (fun _ => 0)
  have lower : gateCount circuit ≤ schedule circuit (fun _ => 0) qubit := by
    simpa using serial
  exact lower.trans (clock_le_height _ qubit)

end QuantumValidation.General
