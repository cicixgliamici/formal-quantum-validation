"""Exercise real numerical smoke trials and explicit failure/censoring behavior."""

from __future__ import annotations

import csv
import json
import sys
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from fqv.benchmarks.cli import main
from fqv.benchmarks.measurement import gnu_time, measure
from fqv.benchmarks.plots import plot_results, summarize
from fqv.benchmarks.runner import Config, run
from fqv.benchmarks.workloads import circuit_ir, circuit_metrics
from fqv.frontend.qiskit.circuits import (
    build_bell_circuit,
    build_ghz3_circuit,
    build_ghz_circuit,
)
from fqv.frontend.qiskit.extraction import circuit_to_ir

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def numerical_campaign(tmp_path_factory):
    """Use actual Qiskit observations for CSV and plotting tests, never invented timings."""

    output = tmp_path_factory.mktemp("benchmark") / "smoke"
    config = Config(root=ROOT, output=output, families=("ghz_fanout",), sizes=(1, 2),
                    backends=("qiskit",), repetitions=1, warmups=0, timeout_s=30)
    return config, run(config)


def test_benchmark_smoke(numerical_campaign) -> None:
    config, rows = numerical_campaign
    assert len(rows) == 2
    assert all(row["status"] == "ok" for row in rows)
    assert {row["gate_count"] for row in rows} == {1, 2}
    with (config.output / "results.csv").open(encoding="utf-8", newline="") as handle:
        raw = list(csv.DictReader(handle))
    assert len(raw) == 2
    assert all(float(row["validation_s"]) > 0 for row in raw)
    # Missing proof and kernel metrics are empty cells, never numerical zero.
    assert all(row["kernel_check_s"] == row["generated_source_bytes"] == "" for row in raw)
    metadata = json.loads((config.output / "metadata.json").read_text("utf-8"))
    assert metadata["complete"] is True
    assert metadata["environment"]["source_snapshot"]["sha256"]
    with zipfile.ZipFile(config.output / "source.zip") as source:
        assert "src/fqv/benchmarks/runner.py" in source.namelist()
        assert source.read("CITATION.cff") == (ROOT / "CITATION.cff").read_bytes()
    for row in rows:
        report = json.loads((config.output / row["artifact_dir"] / "numerical-report.json").read_text())
        assert report["passed"]
    with pytest.raises(FileExistsError):
        run(config)


@pytest.mark.parametrize("size", [1, 2, 5])
def test_workload_matches_existing_fanout(size) -> None:
    ir = circuit_ir("ghz_fanout", size)
    assert ir["operations"] == circuit_to_ir(build_ghz_circuit(size))["operations"]
    metrics = circuit_metrics(ir)
    assert metrics["gate_count"] == metrics["logical_depth"] == metrics["addressed_width"] == size
    assert metrics["cnot_count"] == size - 1


def test_bell_and_chain_match_existing_examples() -> None:
    assert circuit_ir("bell", 2)["operations"] == circuit_to_ir(build_bell_circuit())["operations"]
    assert circuit_ir("ghz_chain", 3)["operations"] == circuit_to_ir(build_ghz3_circuit())["operations"]


def test_caps_and_unsupported_cases_have_no_times(tmp_path) -> None:
    config = Config(root=ROOT, output=tmp_path / "censored", families=("bell", "ghz_chain"),
                    sizes=(4,), backends=("qiskit",), repetitions=1, warmups=0,
                    max_explicit_qubits=2)
    rows = run(config)
    assert {row["status"] for row in rows} == {"unsupported", "size_cap"}
    assert all("validation_s" not in row for row in rows)


def test_missing_coq_keeps_generated_source_but_no_verification_time(tmp_path) -> None:
    config = Config(root=ROOT, output=tmp_path / "missing", families=("ghz_fanout",), sizes=(1,),
                    backends=("coq_generated",), repetitions=1, warmups=0,
                    coqc="missing-fqv-benchmark-coqc")
    row, = run(config)
    assert row["status"] == "setup_unavailable"
    assert row["generated_source_bytes"] > 0
    assert "compile_s" not in row and "kernel_check_s" not in row


def test_timeout_and_process_error_are_not_success(tmp_path) -> None:
    timed_out = measure([sys.executable, "-c", "import time; time.sleep(20)"],
                        cwd=ROOT, timeout=0.2, log=tmp_path / "timeout.log")
    assert timed_out.status == "timeout"
    assert timed_out.peak_rss_bytes is None
    failed = measure([sys.executable, "-c", "raise RuntimeError('deliberate test failure')"],
                     cwd=ROOT, timeout=10, log=tmp_path / "error.log")
    assert failed.status == "error"
    assert "deliberate test failure" in (tmp_path / "error.log").read_text()


def test_linux_peak_rss_or_explicitly_missing(tmp_path) -> None:
    result = measure([sys.executable, "-c", "data = bytearray(8 * 1024 * 1024)"],
                     cwd=ROOT, timeout=10, log=tmp_path / "memory.log", memory_tool=gnu_time())
    assert result.status == "ok"
    if gnu_time():
        assert result.peak_rss_bytes >= 8 * 1024 * 1024
    else:
        assert result.peak_rss_bytes is None


def test_summary_excludes_warmups_and_censored_times() -> None:
    # Synthetic unit-test rows test filtering only; they are never exported as evidence.
    base = {"family": "ghz_fanout", "backend": "lean_generated", "qubits": "2",
            "warmup": "false", "compile_status": "ok", "compile_s": "1.5"}
    rows = [base, {**base, "warmup": "true", "compile_s": "99"},
            {**base, "compile_status": "timeout", "compile_s": "120"}]
    summary, = summarize(rows)
    assert summary["n"] == 1 and summary["median"] == 1.5


def test_publication_artifacts_use_real_smoke_rows(numerical_campaign) -> None:
    pytest.importorskip("matplotlib")
    config, _ = numerical_campaign
    output = config.output / "plots"
    plot_results(config.output / "results.csv", output)
    for suffix in ("pdf", "svg", "png"):
        assert (output / f"ghz_fanout_timings.{suffix}").stat().st_size > 100
        assert (output / f"outcomes.{suffix}").stat().st_size > 100
    assert (output / "summary.csv").is_file() and (output / "outcomes.csv").is_file()
    metadata = json.loads((output / "plot-metadata.json").read_text())
    assert metadata["input_csv_sha256"] and metadata["matplotlib"]


def test_configuration_rejects_unbounded_timeouts(tmp_path) -> None:
    config = Config(root=ROOT, output=tmp_path / "invalid")
    with pytest.raises(ValueError):
        run(replace(config, timeout_s=float("nan")))
    with pytest.raises(SystemExit):
        main(["run", "--output", str(tmp_path / "invalid"), "--timeout", "inf"])
