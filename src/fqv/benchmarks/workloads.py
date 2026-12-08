"""Small explicit workloads shared by every experimental backend."""

from __future__ import annotations

from collections import Counter

FAMILIES = ("ghz_fanout", "ghz_chain", "bell")
BACKENDS = ("qiskit", "lean_generated", "coq_generated", "lean_parametric")
GUARANTEES = {
    "qiskit": "floating_point_and_seeded_sampling_one_input",
    "lean_generated": "exact_emitted_state_preparation_lean",
    "coq_generated": "exact_emitted_state_preparation_coq_sqir",
    "lean_parametric": "instance_of_universal_lean_ghz_theorem",
}


def circuit_ir(family: str, qubits: int) -> dict:
    """Specify gate lists without constructing an exponential state vector."""

    if family not in FAMILIES or qubits < 1:
        raise ValueError("unknown family or nonpositive register size")
    if family == "bell" and qubits != 2:
        raise ValueError("the existing Bell baseline has exactly two qubits")
    operations = [{"gate": "H", "targets": [0]}]
    for target in range(1, qubits):
        control = target - 1 if family == "ghz_chain" else 0
        operations.append({"gate": "CNOT", "controls": [control], "targets": [target]})
    return {"schema_version": "0.1", "name": f"{family}_{qubits}",
            "qubits": qubits, "operations": operations}


def circuit_metrics(ir: dict) -> dict:
    """Measure the explicit gate list under the documented unit-duration scheduler."""

    clocks = [0] * ir["qubits"]
    width = 0
    counts = Counter(operation["gate"] for operation in ir["operations"])
    for operation in ir["operations"]:
        operands = operation["targets"] + operation.get("controls", [])
        finish = 1 + max(clocks[wire] for wire in operands)
        for wire in operands:
            clocks[wire] = finish
            width = max(width, wire + 1)
    return {"qubits": ir["qubits"], "addressed_width": width,
            "gate_count": len(ir["operations"]), "cnot_count": counts["CNOT"],
            "logical_depth": max(clocks, default=0), "state_dimension": f"2^{ir['qubits']}"}


def contract_document(ir: dict) -> dict:
    """Use the production contract vocabulary, preserving exact intended amplitudes."""

    qubits = ir["qubits"]
    initial = ["zero"] * (1 << qubits)
    target = initial.copy()
    initial[0] = "one"
    target[0] = target[-1] = "inv_sqrt_two"
    counts = Counter("cx" if op["gate"] == "CNOT" else "h" for op in ir["operations"])
    return {
        "schema_version": "0.1", "name": ir["name"], "qubits": qubits,
        "initial_state": initial, "target_state": target,
        "fidelity_threshold": 0.999999999999,
        "resources": {"allow_extra_gates": False, "gate_counts": dict(counts)},
        "probabilities": [
            {"outcome": bit * qubits, "expected": 0.5,
             "exact_tolerance": 1e-12, "sampled_tolerance": 0.05}
            for bit in ("0", "1")
        ],
    }


def parametric_source(qubits: int) -> str:
    """Instantiate the proved fan-out family without enumerating any amplitudes."""

    return f"""import QuantumValidation.ParametricGhz

namespace QuantumValidation.General

-- Imported library construction and its universal proof are charged to setup.
theorem benchmarkGhz :
    denote (ghzCircuit {qubits} (by decide)) (ket (prefixBasis 0)) = ghzState {qubits} :=
  ghz_correct {qubits} (by decide)

end QuantumValidation.General
"""
