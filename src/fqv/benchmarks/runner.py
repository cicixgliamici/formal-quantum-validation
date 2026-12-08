"""Run isolated trials, retaining failures, timeouts, inputs, commands, and artifacts."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import shutil
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

from fqv.benchmarks.environment import capture_environment, command_info
from fqv.benchmarks.measurement import gnu_time, measure
from fqv.benchmarks.workloads import GUARANTEES, circuit_ir, circuit_metrics

RESULT_FIELDS = """schema_version run_id trial_id order_index family backend guarantee qubits
addressed_width gate_count cnot_count logical_depth state_dimension repetition warmup shots seed
timeout_s status reason preparation_s generation_s validation_s generation_wall_s validation_wall_s
compile_s kernel_check_s generation_peak_rss_bytes validation_peak_rss_bytes compile_peak_rss_bytes
kernel_peak_rss_bytes generated_source_bytes compiled_proof_bytes generation_status validation_status
compile_status kernel_status memory_method generation_memory_method validation_memory_method
compile_memory_method kernel_memory_method artifact_dir""".split()


@dataclass(frozen=True)
class Config:
    root: Path
    output: Path
    families: tuple[str, ...] = ("ghz_fanout", "ghz_chain", "bell")
    sizes: tuple[int, ...] = (1, 2, 3, 4)
    backends: tuple[str, ...] = ("qiskit", "lean_generated", "coq_generated", "lean_parametric")
    repetitions: int = 3
    warmups: int = 1
    timeout_s: float = 120
    setup_timeout_s: float = 1800
    max_explicit_qubits: int = 6
    max_coq_qubits: int = 3
    shots: int = 4096
    seed: int = 7
    lake: str = "lake"
    coqc: str = "coqc"
    coqchk: str = "coqchk"
    skip_lean_build: bool = False


def _coq_paths(config: Config) -> list[str]:
    return ["-R", str(config.root / "build/SQIR/SQIR"), "SQIR",
            "-Q", str(config.output / "setup/coq"), "QuantumValidation"]


def _prepare(config: Config, memory_tool: str | None) -> tuple[dict, list[dict]]:
    """Charge shared library construction separately, without downloading dependencies."""

    tools, setup = {}, []
    if any(backend.startswith("lean_") for backend in config.backends):
        tools["lake_path"] = shutil.which(config.lake)
        tools["lake_path"] = shutil.which(config.lake)
        tools["lean_version"] = command_info([config.lake, "env", "lean", "--version"], config.root)
        tools["leanchecker"] = command_info(
            [config.lake, "env", sys.executable, "-c",
             "import shutil; print(shutil.which('leanchecker') or '')"], config.root)
        tools["mathlib_revision"] = command_info(
            ["git", "-C", str(config.root / ".lake/packages/mathlib"), "rev-parse", "HEAD"], config.root)
        tools["mathlib_revision"] = command_info(
            ["git", "-C", str(config.root / ".lake/packages/mathlib"), "rev-parse", "HEAD"], config.root)
        if not config.skip_lean_build:
            result = measure([config.lake, "build", "QuantumValidation.IRTranslation",
                              "QuantumValidation.ParametricGhz"], cwd=config.root,
                             timeout=config.setup_timeout_s, log=config.output / "setup/lean.log",
                             memory_tool=memory_tool)
            setup.append({"name": "lean_library_build", **asdict(result)})
            tools["lean_setup_status"] = result.status
    if "coq_generated" in config.backends:
        version = command_info([config.coqc, "--print-version"], config.root)
        tools["coq_version"] = version
        tools["coqc_path"] = shutil.which(config.coqc)
        tools["coq_config"] = command_info([config.coqc, "-config"], config.root)
        tools["sqir_revision"] = command_info(
            ["git", "-C", str(config.root / "build/SQIR"), "rev-parse", "HEAD"], config.root)
        tools["opam_versions"] = command_info(
            ["opam", "list", "--installed", "--columns=name,version"], config.root)
        tools["coqc_path"] = shutil.which(config.coqc)
        tools["coq_config"] = command_info([config.coqc, "-config"], config.root)
        tools["sqir_revision"] = command_info(
            ["git", "-C", str(config.root / "build/SQIR"), "rev-parse", "HEAD"], config.root)
        tools["opam_versions"] = command_info(
            ["opam", "list", "--installed", "--columns=name,version"], config.root)
        tools["coqchk_path"] = shutil.which(config.coqchk)
        pin = next(line.split("=", 1)[1] for line in
                   (config.root / "coq/toolchain.env").read_text().splitlines()
                   if line.startswith("COQ_VERSION="))
        observed = version.get("stdout", "").split()
        if version.get("returncode") != 0:
            tools["coq_setup_status"] = "unavailable"
        elif not observed or observed[0] != pin:
            tools["coq_setup_status"] = "version_mismatch"
        else:
            library = config.output / "setup/coq"
            library.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(config.root / "coq/QuantumValidation/Circuit.v", library / "Circuit.v")
            result = measure([config.coqc, *_coq_paths(config), str(library / "Circuit.v")],
                             cwd=config.root, timeout=config.setup_timeout_s,
                             log=config.output / "setup/coq.log", memory_tool=memory_tool)
            setup.append({"name": "coq_library_build", **asdict(result)})
            tools["coq_setup_status"] = result.status
    return tools, setup


def _phase(config: Config, directory: Path, name: str, command: list[str],
           row: dict, memory_tool: str | None) -> str:
    result = measure(command, cwd=config.root, timeout=config.timeout_s,
                     log=directory / f"{name}.log", memory_tool=memory_tool)
    time_field = {"generation": "generation_wall_s", "validation": "validation_wall_s",
                  "compile": "compile_s", "kernel": "kernel_check_s"}[name]
    row.update({time_field: result.wall_s, f"{name}_status": result.status,
                f"{name}_peak_rss_bytes": result.peak_rss_bytes,
                f"{name}_memory_method": result.memory_method,
                "memory_method": result.memory_method})
    return result.status


def _artifacts(directory: Path, row: dict, backend: str) -> None:
    """Keep local source/binary sizes separate; imported libraries are excluded."""

    suffix = ".v" if backend == "coq_generated" else ".lean"
    files = [directory / f"BenchmarkCase{suffix}"]
    compiled = (list(directory.glob("BenchmarkCase.vo")) if backend == "coq_generated"
                else list(directory.glob("BenchmarkCase.olean*")))
    if row.get("compile_status") == "ok":
        row["compiled_proof_bytes"] = sum(path.stat().st_size for path in compiled)
        files.extend(compiled)
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
              for path in files if path.exists()}
    (directory / "artifact-hashes.json").write_text(json.dumps(hashes, indent=2), "utf-8")


def _formal(config: Config, directory: Path, row: dict, tools: dict,
            memory_tool: str | None) -> None:
    backend = row["backend"]
    worker = [sys.executable, "-m", "fqv.benchmarks.worker"]
    status = _phase(config, directory, "generation", [*worker, "generate", str(directory)],
                    row, memory_tool)
    if status != "ok":
        row["status"] = status
        return
    data = json.loads((directory / "worker.json").read_text("utf-8"))
    row.update({key: data[key] for key in ("generation_s", "preparation_s")})
    row["generated_source_bytes"] = data["source_bytes"]
    setup_status = tools.get("coq_setup_status" if backend == "coq_generated"
                             else "lean_setup_status", "ok")
    if setup_status != "ok":
        row.update(status="setup_" + setup_status, reason="see metadata.json and setup logs")
        _artifacts(directory, row, backend)
        return
    if backend == "coq_generated":
        compile_command = [config.coqc, *_coq_paths(config), "-Q", str(directory), "BenchmarkCases",
                           str(directory / "BenchmarkCase.v")]
        # -norec checks this module and trusts imports, matching Lean's default replay scope.
        kernel_command = [config.coqchk, "-silent", *_coq_paths(config), "-Q", str(directory),
                          "BenchmarkCases", "-norec", "BenchmarkCases.BenchmarkCase"]
        kernel_available = bool(tools.get("coqchk_path"))
    else:
        compile_command = [config.lake, "env", "lean", f"--root={directory}",
                           "-o", str(directory / "BenchmarkCase.olean"),
                           str(directory / "BenchmarkCase.lean")]
        kernel_command = [config.lake, "env", *worker, "lean-kernel", str(directory)]
        kernel_available = bool(tools.get("leanchecker", {}).get("stdout", "").strip())
    status = _phase(config, directory, "compile", compile_command, row, memory_tool)
    _artifacts(directory, row, backend)
    if status != "ok":
        row["status"] = status
        return
    if not kernel_available:
        row.update(status="kernel_unavailable", kernel_status="unavailable")
        return
    row["status"] = _phase(config, directory, "kernel", kernel_command, row, memory_tool)


def _trial(config: Config, row: dict, tools: dict, memory_tool: str | None) -> dict:
    family, size, backend = row["family"], row["qubits"], row["backend"]
    if family == "bell" and size != 2:
        return {**row, "status": "unsupported", "reason": "Bell is a fixed two-qubit baseline"}
    row.update(circuit_metrics(circuit_ir(family, size)))
    if backend == "lean_parametric" and family != "ghz_fanout":
        return {**row, "status": "unsupported", "reason": "universal proof covers fan-out GHZ only"}
    if backend != "lean_parametric" and size > config.max_explicit_qubits:
        return {**row, "status": "size_cap", "reason": "explicit amplitude-vector size guard"}
    if backend == "coq_generated" and size > config.max_coq_qubits:
        return {**row, "status": "size_cap", "reason": "Coq matrix-tactic size guard"}
    directory = config.output / "trials" / row["trial_id"]
    directory.mkdir(parents=True)
    row["artifact_dir"] = str(directory.relative_to(config.output))
    (directory / "request.json").write_text(json.dumps(row, indent=2), "utf-8")
    if backend == "qiskit":
        command = [sys.executable, "-m", "fqv.benchmarks.worker", "numerical", str(directory)]
        row["status"] = _phase(config, directory, "validation", command, row, memory_tool)
        result_file = directory / "worker.json"
        if result_file.exists():
            data = json.loads(result_file.read_text("utf-8"))
            row.update({key: data[key] for key in ("validation_s", "preparation_s")})
            if not data["passed"]:
                row["status"] = "rejected"
    else:
        _formal(config, directory, row, tools, memory_tool)
    return row


def run(config: Config, on_result: Callable[[dict], None] | None = None) -> list[dict]:
    """Write each observation immediately; never replace an existing campaign directory."""

    from fqv.benchmarks.workloads import BACKENDS, FAMILIES

    if (not config.sizes or min(config.sizes) < 1 or max(config.sizes) > 10000 or
            config.repetitions < 1 or config.warmups < 0 or config.shots < 1 or config.seed < 0 or
            not 1 <= config.max_explicit_qubits <= 20 or not 1 <= config.max_coq_qubits <= 20 or
            any(not math.isfinite(value) or value <= 0 for value in
                (config.timeout_s, config.setup_timeout_s)) or not config.backends or
            not config.families or set(config.backends) - set(BACKENDS) or
            set(config.families) - set(FAMILIES) or any(len(set(values)) != len(values)
                                                      for values in (config.sizes, config.backends,
                                                                     config.families))):
        raise ValueError("invalid benchmark configuration")
    config = replace(config, root=config.root.resolve(), output=config.output.resolve())
    config.output.mkdir(parents=True, exist_ok=False)
    now = datetime.now(timezone.utc).isoformat()
    metadata = {"schema_version": "1", "started_utc": now,
                "config": {key: str(value) if isinstance(value, Path) else value
                           for key, value in asdict(config).items()},
                "environment": capture_environment(config.root, config.output)}
    metadata_path = config.output / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), "utf-8")
    memory_tool = gnu_time()
    tools, setup = _prepare(config, memory_tool)
    metadata.update(tools=tools, memory_tool=memory_tool, setup=setup,
                    memory_tool_version=command_info([memory_tool, "--version"], config.root)
                    if memory_tool else None,
                    kernel_scope="new_module_declarations_only_imports_trusted",
                    cache_policy="fresh_processes_and_trial_artifacts_warm_shared_libraries_os_cache_uncontrolled")
    metadata_path.write_text(json.dumps(metadata, indent=2), "utf-8")
    with (config.output / "setup.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["name", "status", "wall_s", "returncode",
                                                   "peak_rss_bytes", "memory_method", "command", "log"])
        writer.writeheader()
        writer.writerows({**item, "command": json.dumps(item["command"])} for item in setup)
    rng = random.Random(config.seed)
    trials = []
    for warmup, count in ((True, config.warmups), (False, config.repetitions)):
        block = [(family, size, backend, repetition, warmup) for family in config.families
                 for size in config.sizes for backend in config.backends for repetition in range(count)]
        rng.shuffle(block)
        trials.extend(block)
    observations = []
    with (config.output / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=RESULT_FIELDS)
        writer.writeheader()
        for index, (family, size, backend, repetition, warmup) in enumerate(trials):
            row = {"schema_version": "1", "run_id": now, "trial_id": f"trial_{index:05d}",
                   "order_index": index, "family": family, "qubits": size, "backend": backend,
                   "guarantee": GUARANTEES[backend], "repetition": repetition,
                   "warmup": str(warmup).lower(), "shots": config.shots,
                   "seed": config.seed + repetition, "timeout_s": config.timeout_s}
            try:
                row = _trial(config, row, tools, memory_tool)
            except Exception as error:
                # Preserve unexpected infrastructure errors instead of losing preceding observations.
                row.update(status="infrastructure_error", reason=f"{type(error).__name__}: {error}")
            writer.writerow(row)
            handle.flush()
            observations.append(row)
            if on_result:
                on_result(row)
    metadata["finished_utc"] = datetime.now(timezone.utc).isoformat()
    metadata["complete"] = True
    metadata_path.write_text(json.dumps(metadata, indent=2), "utf-8")
    return observations
