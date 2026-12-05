"""Translate shared IR and contracts into a fixed-size Lean proof obligation.

``generate_cli`` calls :func:`write_lean_module`, which calls
:func:`generate_lean_module`; the latter validates both documents and uses the
private formatting helpers below. The written module is consumed next by the
Lean build, not imported back into Python.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from fqv.domain.amplitudes import AmplitudeToken
from fqv.domain.contract_parser import contract_from_dict
from fqv.domain.contract_validation import InvalidContractError
from fqv.ir.checked import CheckedOperation
from fqv.ir.validation import InvalidIrError, check_ir


class UnsupportedFormalizationError(ValueError):
    """Raised when valid shared input exceeds this backend's formal subset.

    The distinction from `InvalidIrError` matters: an input may be valid for
    another backend while still lacking an exact Lean translation.
    """


_LEAN_AMPLITUDES: dict[AmplitudeToken, str] = {
    AmplitudeToken.ZERO: "0",
    AmplitudeToken.ONE: "1",
    AmplitudeToken.MINUS_ONE: "-1",
    AmplitudeToken.I: "Complex.I",
    AmplitudeToken.MINUS_I: "-Complex.I",
    AmplitudeToken.INV_SQRT_TWO: "invSqrtTwo",
    AmplitudeToken.MINUS_INV_SQRT_TWO: "-invSqrtTwo",
}


@dataclass(frozen=True)
class GeneratedLeanModule:
    """Deterministic Lean artifact and its externally relevant theorem name.

    Returning source as data keeps generation testable without writing files.
    File output is a separate responsibility handled by `write_lean_module`.

    generate_lean_module returns this object after assembling definitions and
    a theorem body. `source` is a proof obligation until Lean accepts it;
    generating or saving the string does not certify correctness. The CLI
    writes it, then `lake build` checks imported project modules. Integration
    tests instead use `lake env lean` on temporary generated obligations.
    """

    source: str
    theorem_name: str


def _lean_identifier(value: str) -> str:
    """Create a readable and deterministic Lean identifier.

    Contract names are external data and may contain spaces or punctuation.
    Sanitizing them in one place prevents naming rules from drifting between
    generated definitions and theorem statements.
    """

    words = re.findall(r"[A-Za-z0-9]+", value)
    identifier = "".join(
        word[:1].upper() + word[1:]
        for word in words
    )

    if not identifier:
        raise UnsupportedFormalizationError(
            "contract name cannot produce a Lean identifier"
        )

    if identifier[0].isdigit():
        identifier = f"Contract{identifier}"

    return identifier


def _format_amplitudes(tokens: Sequence[object]) -> list[str]:
    """Translate exact contract amplitudes to Lean expressions."""

    expressions: list[str] = []
    for index, token in enumerate(tokens):
        if not isinstance(token, str):
            raise InvalidContractError(
                f"state amplitude {index} is not supported by Lean"
            )
        try:
            amp_token = AmplitudeToken(token)
            expressions.append(_LEAN_AMPLITUDES[amp_token])
        except (KeyError, ValueError):
            raise InvalidContractError(
                f"state amplitude {index} is not supported by Lean"
            )

    return expressions


def _format_state(
    tokens: Sequence[object],
    *,
    num_qubits: int,
) -> str:
    """Build an exact state function with Qiskit little-endian indexing."""

    amplitudes = _format_amplitudes(tokens)

    def build_tree(
        indices: list[int],
        bit: int,
    ) -> str:
        """Recursively emit one Boolean decision tree over basis bits."""

        if bit < 0:
            return amplitudes[indices[0]]

        # The tree tests the most significant displayed bit first but indexes
        # amplitudes using Qiskit's little-endian integer convention.
        zero_indices = [
            index
            for index in indices
            if not index & (1 << bit)
        ]
        one_indices = [
            index
            for index in indices
            if index & (1 << bit)
        ]
        zero_branch = build_tree(zero_indices, bit - 1)
        one_branch = build_tree(one_indices, bit - 1)
        return (
            f"(if basis {bit} then "
            f"{one_branch} else {zero_branch})"
        )

    expression = build_tree(
        list(range(len(amplitudes))),
        num_qubits - 1,
    )
    return f"fun basis => {expression}"


def _format_gate(operation: CheckedOperation) -> str:
    """Translate one validated IR operation to general Lean gate syntax.

    Distinct CNOT and SWAP operands were checked at the Python boundary. Lean
    still receives `(by decide)` so its own type checker independently confirms
    that the concrete generated operands differ.
    """

    gate = operation.gate
    targets = operation.targets

    if gate == "I":
        return f".identity {targets[0]}"
    if gate in {"X", "Z", "H"}:
        return f".{gate.lower()} {targets[0]}"
    if gate == "CNOT":
        return (
            f".cnot {operation.controls[0]} "
            f"{targets[0]} (by decide)"
        )
    if gate == "SWAP":
        return (
            f".swap {targets[0]} {targets[1]} "
            "(by decide)"
        )

    raise InvalidIrError(f"unsupported gate {gate!r}")


def _format_source_operation(operation: CheckedOperation) -> str:
    """Serialize natural operands separately from the checked target syntax.

    Lean checks the correspondence between these two emitted representations.
    Python still remains trusted to copy the original JSON into source syntax.
    """

    if operation.gate == "CNOT":
        return f".cnot {operation.controls[0]} {operation.targets[0]}"
    if operation.gate == "SWAP":
        return f".swap {operation.targets[0]} {operation.targets[1]}"
    constructor = "identity" if operation.gate == "I" else operation.gate.lower()
    return f".{constructor} {operation.targets[0]}"


def generate_lean_module(
    ir: Mapping[str, Any],
    contract_data: Mapping[str, Any],
) -> GeneratedLeanModule:
    """Generate a kernel-checkable obligation from shared source artifacts.

    Python remains trusted for JSON-to-source and contract serialization. Lean
    checks the emitted source-to-target compilation equality and transfers the
    target theorem through the universally proved compiler preservation result.
    """

    checked_ir = check_ir(ir)

    # Report the boundary mismatch before parsing dimension-dependent fields.
    # This produces the most actionable diagnostic for pipeline users.
    if not isinstance(contract_data, dict):
        raise InvalidContractError("contract must be a JSON object")
    if checked_ir.num_qubits != contract_data.get("qubits"):
        raise InvalidContractError(
            f"circuit has {checked_ir.num_qubits} qubits but contract "
            f"requires {contract_data.get('qubits')}"
        )

    contract = contract_from_dict(contract_data)

    # Parsing checks dimensions, normalization, and schema fields. The typed
    # IR drives gate translation, while validated raw amplitude tokens below
    # retain exact constants that the parsed floating-point states would lose.

    prefix = _lean_identifier(contract.name)
    circuit_name = f"generated{prefix}Circuit"
    source_name = f"generated{prefix}Source"
    input_name = f"generated{prefix}Input"
    target_name = f"generated{prefix}Target"
    theorem_name = f"generated{prefix}Correct"

    # Circuit order is copied directly. Reordering valid gates would be a
    # semantic generator defect, so regression tests compare complete source.
    gates = ", ".join(
        _format_gate(operation)
        for operation in checked_ir.operations
    )
    source_operations = ", ".join(
        _format_source_operation(operation)
        for operation in checked_ir.operations
    )
    initial_state = _format_state(
        contract_data["initial_state"],
        num_qubits=contract.num_qubits,
    )
    target_state = _format_state(
        contract_data["target_state"],
        num_qubits=contract.num_qubits,
    )
    # Fixed-size generated examples use exhaustive Boolean case splitting.
    # Parametric families such as GHZ(n) are proved separately by induction.
    basis_cases = " <;> ".join(
        f"cases bit{index} : basis {index}"
        for index in range(contract.num_qubits)
    )
    case_names = ", ".join(
        f"bit{index}"
        for index in range(contract.num_qubits)
    )

    source = f"""import QuantumValidation.IRTranslation

/-!
Generated from circuit IR and contract schema version 0.1.
Regenerate this module instead of editing it by hand.
-/

namespace QuantumValidation
namespace General

/-- Source operation syntax; copying JSON into this value remains trusted. -/
def {source_name} : List IR.Operation :=
  [{source_operations}]

/-- Gate order is copied from the validated circuit IR. -/
def {circuit_name} : Circuit {contract.num_qubits} :=
  [{gates}]

/-- Lean checks bounds, distinct operands, and exact translation order. -/
theorem {circuit_name}Translation :
    IR.compile {contract.num_qubits} {source_name} = some {circuit_name} := by
  rfl

/-- Exact input amplitudes in little-endian basis order. -/
noncomputable def {input_name} : State {contract.num_qubits} :=
  {initial_state}

/-- Exact target amplitudes; global phase is part of the specification. -/
noncomputable def {target_name} : State {contract.num_qubits} :=
  {target_state}

/-- This obligation proves state preparation, not resource or sampling fields. -/
theorem {theorem_name} :
    denote {circuit_name} {input_name} = {target_name} := by
  classical
  -- Function extensionality reduces state equality to amplitudes.
  funext basis
  -- Exhaustive basis cases are intended only for small fixed-size circuits.
  {basis_cases} <;>
    simp [
      denote,
      {circuit_name},
      {input_name},
      {target_name},
      Gate.apply,
      setBit,
      flipBit,
      {case_names}
    ]

/-- Lift state preparation to the source IR using universal translation soundness. -/
theorem {theorem_name}Source :
    IR.evaluate {source_name} {input_name} = {target_name} := by
  exact IR.source_correct {source_name} {circuit_name}
    {circuit_name}Translation {input_name} {target_name} {theorem_name}

end General
end QuantumValidation
"""

    return GeneratedLeanModule(
        source=source,
        theorem_name=theorem_name,
    )


def write_lean_module(
    ir: Mapping[str, Any],
    contract_data: Mapping[str, Any],
    destination: str | Path,
) -> Path:
    """Write generated Lean source using deterministic UTF-8 output."""

    output_path = Path(destination)
    module = generate_lean_module(ir, contract_data)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(module.source, encoding="utf-8", newline="\n")
    return output_path
