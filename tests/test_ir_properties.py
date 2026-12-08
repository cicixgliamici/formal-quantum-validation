"""Bounded generative checks of IR structure and complete circuit operators.

These are numerical Python regressions, not universal proofs. The reference
evaluator uses little-endian basis-action rules without Qiskit or the production
adapter, so matching bugs in extraction and conversion cannot cancel unnoticed.
"""

from __future__ import annotations

import copy
import json

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from qiskit.quantum_info import Operator

from fqv.frontend.qiskit.conversion import checked_ir_to_qiskit
from fqv.frontend.qiskit.extraction import circuit_to_ir
from fqv.ir.raw import RawCircuitIr, RawOperation, load_raw_ir
from fqv.ir.serialization import checked_ir_to_dict, write_checked_ir
from fqv.ir.validation import InvalidIrError, check_ir
from fqv.pipeline.transpilation import TranspilationConfig, check_operator_equivalence

SINGLE_GATES = ("I", "X", "Z", "H")
ALL_GATES = (*SINGLE_GATES, "CNOT", "SWAP")
OPERAND_FIELDS = [(gate, "targets") for gate in ALL_GATES] + [("CNOT", "controls")]
# A stable default corpus supports review; --hypothesis-seed explores other corpora.
# Bound dimensions and length rather than imposing machine-dependent timing limits.
PROPERTY_CASES = settings(max_examples=80, derandomize=True, deadline=None, print_blob=True)


@st.composite
def operation_ir(draw: st.DrawFn, qubits: int, gate: str | None = None) -> RawOperation:
    """Construct valid operands directly, without filtering or calling validation."""

    available = ALL_GATES if qubits >= 2 else SINGLE_GATES
    gate = gate or draw(st.sampled_from(available))
    arity = 2 if gate in ("CNOT", "SWAP") else 1
    wires = draw(st.lists(st.integers(0, qubits - 1), min_size=arity, max_size=arity, unique=True))
    if gate == "CNOT":
        return {"gate": gate, "controls": [wires[0]], "targets": [wires[1]]}
    return {"gate": gate, "targets": wires}


@st.composite
def circuit_ir(draw: st.DrawFn, min_qubits: int = 1) -> RawCircuitIr:
    """Keep exponential matrix costs small while varying order, wires, and names."""

    qubits = draw(st.integers(min_qubits, 3))
    return {
        "schema_version": "0.1",
        "name": draw(st.text(alphabet="abcXYZ09_-éλ", min_size=1, max_size=20)),
        "qubits": qubits,
        "operations": draw(st.lists(operation_ir(qubits), max_size=12)),
    }


def reference_step(state: np.ndarray, operation: RawOperation) -> np.ndarray:
    """Apply literal basis rules, including Hadamard signs and CNOT direction."""

    result = np.zeros_like(state)
    gate = operation["gate"]
    target_mask = 1 << operation["targets"][0]
    for basis, amplitude in enumerate(state):
        target_bit = bool(basis & target_mask)
        if gate == "H":
            result[basis] += (-1 if target_bit else 1) * amplitude / np.sqrt(2)
            result[basis ^ target_mask] += amplitude / np.sqrt(2)
            continue
        destination = basis
        if gate == "X":
            destination ^= target_mask
        elif gate == "Z" and target_bit:
            amplitude = -amplitude
        elif gate == "CNOT" and basis & (1 << operation["controls"][0]):
            destination ^= target_mask
        elif gate == "SWAP":
            other_mask = 1 << operation["targets"][1]
            if target_bit != bool(basis & other_mask):
                destination ^= target_mask | other_mask
        result[destination] += amplitude
    return result


def reference_operator(raw: RawCircuitIr) -> np.ndarray:
    """Evaluate every basis input; checking only zero input can hide wrong gates."""

    identity = np.eye(2 ** raw["qubits"], dtype=complex)
    columns = []
    for state in identity.T:
        for operation in raw["operations"]:
            state = reference_step(state, operation)
        columns.append(state)
    return np.column_stack(columns)


def circuit_operator(raw: RawCircuitIr) -> np.ndarray:
    """Reach the public checked-IR adapter rather than constructing Qiskit fixtures."""

    return Operator(checked_ir_to_qiskit(check_ir(raw))).data


@PROPERTY_CASES
@example(raw={"schema_version": "0.1", "name": "empty", "qubits": 1, "operations": []})
@example(
    raw={
        "schema_version": "0.1",
        "name": "all_gates",
        "qubits": 3,
        "operations": [
            {"gate": "I", "targets": [2]},
            {"gate": "H", "targets": [0]},
            {"gate": "CNOT", "controls": [0], "targets": [2]},
            {"gate": "Z", "targets": [2]},
            {"gate": "SWAP", "targets": [2, 1]},
            {"gate": "X", "targets": [1]},
        ],
    }
)
@given(raw=circuit_ir())
def test_composed_operator_matches_independent_basis_rules(raw: RawCircuitIr) -> None:
    np.testing.assert_allclose(circuit_operator(raw), reference_operator(raw), atol=1e-12, rtol=0)


@PROPERTY_CASES
@given(raw=circuit_ir())
def test_json_and_qiskit_round_trips_preserve_order_and_operands(raw: RawCircuitIr) -> None:
    checked = check_ir(raw)
    serialized = checked_ir_to_dict(checked)
    assert serialized == raw
    assert check_ir(json.loads(json.dumps(serialized))) == checked
    assert circuit_to_ir(checked_ir_to_qiskit(checked)) == raw


@PROPERTY_CASES
@given(raw=circuit_ir())
def test_file_round_trip_is_deterministic_and_does_not_alias_checked_ir(
    tmp_path_factory: pytest.TempPathFactory,
    raw: RawCircuitIr,
) -> None:
    # A fresh directory per generated example avoids state leaking through fixtures.
    directory = tmp_path_factory.mktemp("property-ir")
    checked = check_ir(raw)
    first = write_checked_ir(checked, directory / "first.json")
    second = write_checked_ir(checked, directory / "second.json")
    assert first.read_bytes() == second.read_bytes()
    assert check_ir(load_raw_ir(first)) == checked
    serialized = checked_ir_to_dict(checked)
    serialized["operations"].append({"gate": "X", "targets": [0]})
    if checked.operations:
        # Nested operand arrays must also be fresh, not aliases into checked data.
        serialized["operations"][0]["targets"][0] = raw["qubits"]
    assert checked_ir_to_dict(checked) == raw


@PROPERTY_CASES
@given(raw=circuit_ir())
def test_circuit_followed_by_reversed_self_inverse_gates_is_identity(raw: RawCircuitIr) -> None:
    # All six IR 0.1 gates are self-inverse; reversing their order gives the inverse.
    combined = {**raw, "operations": raw["operations"] + raw["operations"][::-1]}
    np.testing.assert_allclose(
        circuit_operator(combined), np.eye(2 ** raw["qubits"]), atol=1e-12, rtol=0
    )


@pytest.mark.parametrize("gate", ALL_GATES)
@PROPERTY_CASES
@given(raw=circuit_ir(min_qubits=2), data=st.data())
def test_inserting_adjacent_equal_gates_preserves_the_full_operator(
    gate: str,
    raw: RawCircuitIr,
    data: st.DataObject,
) -> None:
    operation = data.draw(operation_ir(raw["qubits"], gate), label="inserted gate")
    position = data.draw(st.integers(0, len(raw["operations"])), label="insertion position")
    operations = raw["operations"]
    candidate = {
        **raw,
        "operations": operations[:position] + [operation, operation] + operations[position:],
    }
    np.testing.assert_allclose(
        circuit_operator(candidate), circuit_operator(raw), atol=1e-12, rtol=0
    )


def mutation_pair(kind: str, wires: list[int]) -> tuple[list[RawOperation], list[RawOperation]]:
    """Choose differences that are observable even when global phase is ignored."""

    first, second = wires
    hadamard = {"gate": "H", "targets": [first]}
    if kind == "deleted_gate":
        return [hadamard], []
    if kind == "relative_sign":
        return [{"gate": "Z", "targets": [first]}], [{"gate": "I", "targets": [first]}]
    if kind == "reversed_cnot":
        return (
            [{"gate": "CNOT", "controls": [first], "targets": [second]}],
            [{"gate": "CNOT", "controls": [second], "targets": [first]}],
        )
    bit_flip = {"gate": "X", "targets": [first]}
    # H/X ordering changes more than global phase; X/Z would be a poor negative control.
    return [hadamard, bit_flip], [bit_flip, hadamard]


@pytest.mark.parametrize("kind", ["deleted_gate", "relative_sign", "reversed_cnot", "gate_order"])
@PROPERTY_CASES
@given(raw=circuit_ir(min_qubits=2), data=st.data())
def test_equivalence_rejects_semantic_mutations_in_generated_contexts(
    kind: str,
    raw: RawCircuitIr,
    data: st.DataObject,
) -> None:
    wires = data.draw(
        st.lists(st.integers(0, raw["qubits"] - 1), min_size=2, max_size=2, unique=True),
        label="mutation wires",
    )
    position = data.draw(st.integers(0, len(raw["operations"])), label="mutation position")
    original, mutated = mutation_pair(kind, wires)
    prefix, suffix = raw["operations"][:position], raw["operations"][position:]
    source = {**raw, "operations": prefix + original + suffix}
    candidate = {**raw, "operations": prefix + mutated + suffix}
    # Common unitary prefixes and suffixes cannot hide these operator differences.
    report = check_operator_equivalence(
        checked_ir_to_qiskit(check_ir(source)),
        checked_ir_to_qiskit(check_ir(candidate)),
        config=TranspilationConfig(),
    )
    assert not report.passed
    assert not report.equivalent_up_to_global_phase
    assert np.isfinite(report.max_phase_aligned_error)


@pytest.mark.parametrize(("gate", "field"), OPERAND_FIELDS)
@PROPERTY_CASES
@given(raw=circuit_ir(min_qubits=2), data=st.data())
def test_invalid_operand_indices_are_rejected(
    gate: str,
    field: str,
    raw: RawCircuitIr,
    data: st.DataObject,
) -> None:
    operation = data.draw(operation_ir(raw["qubits"], gate), label="valid operation")
    invalid = st.one_of(
        st.integers(max_value=-1),
        st.integers(min_value=raw["qubits"]),
        st.booleans(),
        st.floats(),
        st.text(max_size=5),
        st.none(),
    )
    operation[field][0] = data.draw(invalid, label="invalid index")
    raw["operations"].append(operation)
    with pytest.raises(InvalidIrError, match="must be an index"):
        check_ir(raw)


@pytest.mark.parametrize(("gate", "field"), OPERAND_FIELDS)
@PROPERTY_CASES
@given(raw=circuit_ir(min_qubits=2), data=st.data())
def test_wrong_operand_arities_are_rejected(
    gate: str,
    field: str,
    raw: RawCircuitIr,
    data: st.DataObject,
) -> None:
    operation = data.draw(operation_ir(raw["qubits"], gate), label="valid operation")
    expected = len(operation[field])
    length = data.draw(st.sampled_from([0, expected + 1, expected + 2]), label="invalid arity")
    operation[field] = [0] * length
    raw["operations"].append(operation)
    with pytest.raises(InvalidIrError, match="must contain"):
        check_ir(raw)


@pytest.mark.parametrize("gate", ["CNOT", "SWAP"])
@PROPERTY_CASES
@given(raw=circuit_ir(min_qubits=2), data=st.data())
def test_two_qubit_gates_reject_aliased_operands(
    gate: str,
    raw: RawCircuitIr,
    data: st.DataObject,
) -> None:
    operation = data.draw(operation_ir(raw["qubits"], gate), label="valid operation")
    if gate == "CNOT":
        operation["controls"] = operation["targets"][:]
    else:
        operation["targets"][1] = operation["targets"][0]
    raw["operations"].append(operation)
    with pytest.raises(InvalidIrError, match="same"):
        check_ir(raw)


@pytest.mark.parametrize("field", ["schema_version", "name", "qubits", "operations"])
@PROPERTY_CASES
@given(raw=circuit_ir())
def test_missing_circuit_fields_are_rejected(field: str, raw: RawCircuitIr) -> None:
    del raw[field]
    with pytest.raises(InvalidIrError, match="missing fields"):
        check_ir(raw)


@pytest.mark.parametrize("field", ["gate", "targets", "controls"])
@PROPERTY_CASES
@given(raw=circuit_ir(min_qubits=2), data=st.data())
def test_missing_operation_fields_are_rejected(
    field: str,
    raw: RawCircuitIr,
    data: st.DataObject,
) -> None:
    operation = data.draw(operation_ir(raw["qubits"], "CNOT"), label="valid operation")
    del operation[field]
    raw["operations"].append(operation)
    with pytest.raises(InvalidIrError):
        check_ir(raw)


@pytest.mark.parametrize("location", ["circuit", "operation"])
@PROPERTY_CASES
@given(raw=circuit_ir(min_qubits=2), data=st.data(), suffix=st.text(max_size=10))
def test_unknown_fields_and_gates_fail_closed(
    location: str,
    raw: RawCircuitIr,
    data: st.DataObject,
    suffix: str,
) -> None:
    operation = data.draw(operation_ir(raw["qubits"]), label="valid operation")
    raw["operations"].append(operation)
    unsupported = copy.deepcopy(raw)
    unsupported["operations"][-1]["gate"] = "unsupported_" + suffix
    with pytest.raises(InvalidIrError, match="unsupported gate"):
        check_ir(unsupported)
    container = raw if location == "circuit" else operation
    container["unsupported_" + suffix] = True
    with pytest.raises(InvalidIrError, match="unexpected fields"):
        check_ir(raw)
