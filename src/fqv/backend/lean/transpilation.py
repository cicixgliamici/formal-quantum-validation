"""Generate Lean obligations from validated exact-rewrite certificates."""

from __future__ import annotations

from pathlib import Path

from fqv.backend.lean.generator import GeneratedLeanModule, _format_gate, _lean_identifier
from fqv.domain.transpilation import (
    TranspilationCertificate,
    TranspilationStep,
    certify_self_inverse_cancellations,
)
from fqv.ir.checked import CheckedOperation


def _format_circuit(certificate: TranspilationCertificate, *, source: bool) -> str:
    """Serialize one certificate endpoint with the established Lean syntax."""

    circuit = certificate.source if source else certificate.candidate
    return ", ".join(_format_gate(operation) for operation in circuit.operations)


def _format_step(step: TranspilationStep) -> str:
    """Reuse operand serialization for the descriptor checked during Lean replay."""

    operation = CheckedOperation(step.gate, step.targets, step.controls)
    return f"{{ position := {step.position}, gate := {_format_gate(operation)} }}"


def generate_transpilation_lean_module(
    certificate: TranspilationCertificate,
) -> GeneratedLeanModule:
    """Emit certificate acceptance, all-input equivalence, and a count bound."""

    replayed = certify_self_inverse_cancellations(
        certificate.source, certificate.candidate
    )
    if replayed.steps != certificate.steps:
        raise ValueError("certificate steps do not match deterministic replay")

    prefix = _lean_identifier(f"{certificate.source.name} transpilation")
    source_name = f"generated{prefix}Source"
    candidate_name = f"generated{prefix}Candidate"
    certificate_name = f"generated{prefix}Certificate"
    acceptance_name = f"generated{prefix}Accepted"
    theorem_name = f"generated{prefix}Correct"
    source_gates = _format_circuit(certificate, source=True)
    candidate_gates = _format_circuit(certificate, source=False)
    steps = ", ".join(
        f"{step.rule}:{step.gate.value}@{step.position}"
        for step in certificate.steps
    )
    certificate_steps = ",\n    ".join(_format_step(step) for step in certificate.steps)

    source = f"""import QuantumValidation.RewriteChecker

/-!
Generated exact transpilation certificate.

Recognized steps: {steps}
Regenerate this module instead of editing it by hand.
-/

namespace QuantumValidation
namespace General

def {source_name} : Circuit {certificate.source.num_qubits} :=
  [{source_gates}]

def {candidate_name} : Circuit {certificate.candidate.num_qubits} :=
  [{candidate_gates}]

def {certificate_name} : CancellationCertificate {certificate.source.num_qubits} :=
  [{certificate_steps}]

/-- Lean replays the emitted steps and checks the exact claimed endpoint. -/
theorem {acceptance_name} :
    checkCancellationCertificate {source_name} {candidate_name} {certificate_name} = true := by
  decide

/-- The generated endpoints agree on every possible input state. -/
theorem {theorem_name} :
    CircuitEquivalent {source_name} {candidate_name} :=
  checkCancellationCertificate_sound _ _ _ {acceptance_name}

/-- Accepted cancellations never increase the syntactic gate count. -/
theorem generated{prefix}GateCount :
    gateCount {candidate_name} ≤ gateCount {source_name} :=
  checkCancellationCertificate_gateCount_le _ _ _ {acceptance_name}

end General
end QuantumValidation
"""
    return GeneratedLeanModule(source=source, theorem_name=theorem_name)


def write_transpilation_lean_module(
    certificate: TranspilationCertificate,
    destination: str | Path,
) -> Path:
    """Write the Lean obligation; a later Lean invocation checks it."""

    output = Path(destination)
    module = generate_transpilation_lean_module(certificate)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(module.source, encoding="utf-8", newline="\n")
    return output
