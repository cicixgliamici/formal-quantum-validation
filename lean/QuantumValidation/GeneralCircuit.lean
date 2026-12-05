import Mathlib.Analysis.Real.Sqrt
import Mathlib.Data.Complex.Basic
import Mathlib.Tactic.Ring

/-!
General finite pure-state semantics for the supported unitary circuit fragment.

A computational-basis element is a Boolean assignment to `n` qubit positions.
Position zero is the least significant Qiskit qubit. This representation keeps
bit ordering explicit and avoids unchecked arithmetic conversions.

Connection to the executable pipeline:
`backend/lean/generator.py` emits source IR operations, target `Gate` constructors,
and exact contract tokens as `State` functions. `IRTranslation` checks lowering
and proves that it preserves the source semantics. Generated theorems invoke
`denote`, which folds `Gate.apply` over the circuit in execution order.
Lean checks these definitions directly; it does not execute Python or Qiskit.
`integration_tests/test_gate_semantics.py` supplies Qiskit-observed targets for
finite basis cases and asks Lean to check the resulting equalities here.
-/

namespace QuantumValidation
namespace General

open Complex

/-- One computational-basis assignment for an `n`-qubit register. -/
abbrev Basis (n : Nat) := Fin n → Bool

/-- An `n`-qubit pure state maps each basis assignment to one amplitude. -/
abbrev State (n : Nat) := Basis n → ℂ

/-- The exact scalar shared by Hadamard and common entangled states. -/
noncomputable def invSqrtTwo : ℂ :=
  ((Real.sqrt 2 : ℝ) : ℂ)⁻¹

/-- This exact scalar identity replaces numerical tolerance in Hadamard evaluations. -/
@[simp] theorem invSqrtTwo_sq : invSqrtTwo * invSqrtTwo = (2 : ℂ)⁻¹ := by
  have square : (Real.sqrt 2 : ℂ) * (Real.sqrt 2 : ℂ) = 2 := by
    norm_cast
    exact Real.mul_self_sqrt (by norm_num)
  calc
    _ = ((Real.sqrt 2 : ℂ) * (Real.sqrt 2 : ℂ))⁻¹ := by
      simp only [invSqrtTwo, mul_inv_rev]
    _ = _ := congrArg Inv.inv square

@[simp] theorem half_add_half_mul (x : ℂ) : (2 : ℂ)⁻¹ * x + (2 : ℂ)⁻¹ * x = x := by ring
@[simp] theorem half_add_half_mul_neg (x : ℂ) : -((2 : ℂ)⁻¹ * x) + -((2 : ℂ)⁻¹ * x) = -x := by ring
@[simp] theorem half_sub_half_mul_neg (x : ℂ) : -((2 : ℂ)⁻¹ * x) - ((2 : ℂ)⁻¹ * x) = -x := by ring
@[simp] theorem two_inv_add_two_inv : (2 : ℂ)⁻¹ + (2 : ℂ)⁻¹ = 1 := by ring
@[simp] theorem neg_two_inv_add_neg_two_inv : -((2 : ℂ)⁻¹) + -((2 : ℂ)⁻¹) = -1 := by ring
@[simp] theorem neg_two_inv_sub_two_inv : -((2 : ℂ)⁻¹) - ((2 : ℂ)⁻¹) = -1 := by ring

/-- Replace one qubit value in a computational-basis assignment. -/
def setBit {n : Nat} (
    basis : Basis n
) (
    target : Fin n
) (
    value : Bool
) : Basis n :=
  Function.update basis target value

/-- Flip one qubit in a computational-basis assignment. -/
def flipBit {n : Nat} (
    basis : Basis n
) (
    target : Fin n
) : Basis n :=
  setBit basis target (!(basis target))

/--
The general gate syntax mirrors circuit IR version 0.1.

Python checks the same operand conditions before emitting these constructors,
but Lean checks them independently: `Fin n` enforces register bounds and each
`distinct` proof prevents a two-qubit gate from aliasing its own operands.
-/
inductive Gate (n : Nat) where
  | identity (target : Fin n)
  | x (target : Fin n)
  | z (target : Fin n)
  | h (target : Fin n)
  | cnot (
      control target : Fin n
    ) (
      distinct : control ≠ target
    )
  | swap (
      left right : Fin n
    ) (
      distinct : left ≠ right
    )

/--
Apply one gate to a quantum state.

A state is a function from computational-basis assignments to amplitudes.
For permutation gates, the output amplitude of `basis` is obtained by reading
the input amplitude from the basis state mapped to `basis` by the inverse gate.

Since `X`, `CNOT`, and `SWAP` are self-inverse, their inverse action is the
same as their forward action.
-/
noncomputable def Gate.apply {n : Nat} :
    Gate n → State n → State n

  -- Identity leaves every amplitude unchanged.
  | .identity _, state =>
      state

  -- X exchanges the amplitudes of basis states that differ at `target`.
  | .x target, state =>
      fun basis =>
        state (flipBit basis target)

  -- Z adds a phase of -1 when the target qubit is 1.
  | .z target, state =>
      fun basis =>
        if basis target then
          -state basis
        else
          state basis

  -- Hadamard combines the amplitudes associated with target values 0 and 1.
  | .h target, state =>
      fun basis =>
        let zeroAmplitude :=
          state (setBit basis target false)
        let oneAmplitude :=
          state (setBit basis target true)

        if basis target then
          (zeroAmplitude - oneAmplitude) * invSqrtTwo
        else
          (zeroAmplitude + oneAmplitude) * invSqrtTwo

  -- CNOT flips the target exactly when the control bit is 1.
  --
  -- To compute the output amplitude of `basis`, read the input amplitude
  -- from the basis state obtained by applying the inverse CNOT.
  | .cnot control target _, state =>
      fun basis =>
        if basis control then
          state (flipBit basis target)
        else
          state basis

  -- SWAP exchanges the values stored at `left` and `right`.
  --
  -- The nested `setBit` calls construct the basis assignment obtained
  -- by replacing the left bit with the original right bit and vice versa.
  | .swap left right _, state =>
      fun basis =>
        state (
          setBit
            (setBit basis left (basis right))
            right
            (basis left)
        )

/-- A general circuit is an execution-ordered list of well-formed gates. -/
abbrev Circuit (n : Nat) := List (Gate n)

/-- Execute circuit gates from left to right, matching circuit IR order. -/
noncomputable def denote {n : Nat} (
    circuit : Circuit n
) (
    input : State n
) : State n :=
  circuit.foldl (fun state gate => gate.apply state) input

end General
end QuantumValidation
