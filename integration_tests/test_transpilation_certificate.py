"""Ask Lean to check the proof generated from a live Qiskit rewrite."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from qiskit import QuantumCircuit

from fqv.backend.lean.transpilation import generate_transpilation_lean_module
from fqv.domain.transpilation import certify_self_inverse_cancellations
from fqv.ir.validation import check_ir
from fqv.pipeline.transpilation import TranspilationConfig, transpile_check_and_certify


def _compile_lean(destination: Path, source: str) -> subprocess.CompletedProcess[str]:
    """Use the production Lake environment for both acceptance and rejection."""

    lake = shutil.which("lake")
    assert lake is not None, "Install Lean and run lake build before integration tests"
    destination.write_text(source, encoding="utf-8", newline="\n")
    return subprocess.run(
        [lake, "env", "lean", str(destination)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
        check=False,
    )


def test_duplicate_h_certificate_compiles(tmp_path) -> None:
    """Cover Qiskit, checked IR, certificate replay, generation, and Lean."""

    circuit = QuantumCircuit(1, name="duplicate_h")
    circuit.h(0)
    circuit.h(0)
    _, report, certificate = transpile_check_and_certify(
        circuit,
        config=TranspilationConfig(optimization_level=1),
    )
    assert report.passed

    generated = generate_transpilation_lean_module(certificate)
    # Compilation is the evidence; source-string assertions alone cannot show
    # that the emitted theorem is meaningful or accepted by Lean's kernel.
    result = _compile_lean(tmp_path / "DuplicateHTranspilation.lean", generated.source)
    assert result.returncode == 0, result.stdout + result.stderr


def test_nested_certificate_and_forged_lean_step(tmp_path) -> None:
    """Compile a mixed trace, then bypass Python to test Lean's rejection boundary."""

    h_pair = {"gate": "H", "targets": [1]}
    x_pair = {"gate": "X", "targets": [0]}
    other_pairs = [
        {"gate": "Z", "targets": [2]},
        {"gate": "CNOT", "controls": [0], "targets": [2]},
        {"gate": "SWAP", "targets": [1, 2]},
    ]
    # Removing the inner H pair exposes the outer X pair. Every catalog gate
    # is exercised while the final H remains as a nonempty endpoint.
    operations = [x_pair, h_pair, h_pair, x_pair]
    operations.extend(operation for pair in other_pairs for operation in (pair, pair))
    suffix = {"gate": "H", "targets": [2]}
    base = {"schema_version": "0.1", "qubits": 3}
    source = check_ir({**base, "name": "nested", "operations": [*operations, suffix]})
    candidate = check_ir({**base, "name": "suffix", "operations": [suffix]})
    certificate = certify_self_inverse_cancellations(source, candidate)
    generated = generate_transpilation_lean_module(certificate).source
    result = _compile_lean(tmp_path / "NestedCertificate.lean", generated)
    assert result.returncode == 0, result.stdout + result.stderr

    assert "position := 1" in generated
    mutated = generated.replace("position := 1", "position := 99", 1)
    # First check the mutated definitions alone: an import or syntax failure
    # must never count as evidence that the checker rejected a forged trace.
    definitions = mutated.split("/-- Lean replays", 1)[0]
    definitions += "end General\nend QuantumValidation\n"
    result = _compile_lean(tmp_path / "ForgedDefinitions.lean", definitions)
    assert result.returncode == 0, result.stdout + result.stderr
    result = _compile_lean(tmp_path / "ForgedCertificate.lean", mutated)
    output = result.stdout + result.stderr
    assert result.returncode != 0, "Lean accepted a forged cancellation position"
    assert "decide" in output and "false" in output, output
