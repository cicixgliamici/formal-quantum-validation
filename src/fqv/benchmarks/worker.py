"""One fresh process per generation or numerical phase; imports are not timed internally."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from time import perf_counter

from fqv.benchmarks.workloads import circuit_ir, contract_document, parametric_source


def generate(request: dict, directory: Path) -> dict:
    """Measure production generation separately from input preparation and file I/O."""

    backend = request["backend"]
    if backend == "lean_parametric":
        generator = None
    elif backend == "lean_generated":
        from fqv.backend.lean.generator import generate_lean_module
        generator = generate_lean_module
    else:
        from fqv.backend.coq.generator import generate_coq_module
        generator = generate_coq_module
    start = perf_counter()
    ir = circuit_ir(request["family"], request["qubits"])
    document = contract_document(ir) if generator else None
    preparation_s = perf_counter() - start
    start = perf_counter()
    source = (generator(ir, document).source if generator else parametric_source(ir["qubits"]))
    generation_s = perf_counter() - start
    suffix = ".v" if backend == "coq_generated" else ".lean"
    (directory / f"BenchmarkCase{suffix}").write_text(source, encoding="utf-8", newline="\n")
    (directory / "inputs.json").write_text(json.dumps({"ir": ir, "contract": document}), "utf-8")
    return {"generation_s": generation_s, "preparation_s": preparation_s,
            "source_bytes": len(source.encode("utf-8"))}


def numerical(request: dict, directory: Path) -> dict:
    """Run the existing validation battery, preserving its numerical/statistical meaning."""

    from fqv.domain.contract_parser import contract_from_dict
    from fqv.frontend.qiskit.conversion import checked_ir_to_qiskit
    from fqv.frontend.qiskit.verification import verify_contract
    from fqv.ir.validation import check_ir

    start = perf_counter()
    ir = circuit_ir(request["family"], request["qubits"])
    document = contract_document(ir)
    circuit = checked_ir_to_qiskit(check_ir(ir))
    contract = contract_from_dict(document)
    preparation_s = perf_counter() - start
    start = perf_counter()
    report = verify_contract(circuit, contract, shots=request["shots"], seed=request["seed"])
    validation_s = perf_counter() - start
    (directory / "numerical-report.json").write_text(report.to_json(), "utf-8")
    (directory / "inputs.json").write_text(json.dumps({"ir": ir, "contract": document}), "utf-8")
    return {"validation_s": validation_s, "preparation_s": preparation_s,
            "passed": report.passed}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("generate", "numerical", "lean-kernel"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.action == "lean-kernel":
        # Lake supplies dependency paths; append this fresh module's private directory.
        os.environ["LEAN_PATH"] = str(args.directory) + os.pathsep + os.environ.get("LEAN_PATH", "")
        os.execvp("leanchecker", ["leanchecker", "BenchmarkCase"])
    request = json.loads((args.directory / "request.json").read_text("utf-8"))
    result = (generate(request, args.directory) if args.action == "generate"
              else numerical(request, args.directory))
    (args.directory / "worker.json").write_text(json.dumps(result, indent=2), "utf-8")
    return 0 if result.get("passed", True) else 2


if __name__ == "__main__":
    raise SystemExit(main())
