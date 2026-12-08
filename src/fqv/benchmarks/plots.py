"""Publication artifacts from observed rows; no imputed times or fitted complexity claims."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from fqv.benchmarks.workloads import BACKENDS

LABELS = {"qiskit": "Qiskit numerical", "lean_generated": "Lean generated",
          "coq_generated": "Coq generated", "lean_parametric": "Lean theorem reuse"}
COLORS = ("#0072B2", "#D55E00", "#009E73", "#CC79A7")
METRICS = {
    "generation_s": ("generation_status", "Generation function (s)", 1),
    "validation_s": ("validation_status", "Numerical validation (s)", 1),
    "compile_s": ("compile_status", "Elaboration + kernel checking (s)", 1),
    "kernel_check_s": ("kernel_status", "Module kernel replay, imports trusted (s)", 1),
    "generated_source_bytes": ("generation_status", "Generated source (KiB)", 1024),
    "compiled_proof_bytes": ("compile_status", "Compiled module (KiB)", 1024),
    "generation_peak_rss_bytes": ("generation_status", "Generation process max RSS (MiB)", 2**20),
    "validation_peak_rss_bytes": ("validation_status", "Numerical process max RSS (MiB)", 2**20),
    "compile_peak_rss_bytes": ("compile_status", "Compilation process max RSS (MiB)", 2**20),
    "kernel_peak_rss_bytes": ("kernel_status", "Kernel replay process max RSS (MiB)", 2**20),
}


def summarize(rows: list[dict]) -> list[dict]:
    """Retain successful phases even if a different phase of the same trial fails."""

    groups = defaultdict(list)
    for row in rows:
        if row["warmup"] == "true":
            continue
        for metric, (phase, _, _) in METRICS.items():
            if row.get(phase) != "ok" or not row.get(metric):
                continue
            value = float(row[metric])
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"invalid observation for {metric}")
            groups[(row["family"], row["backend"], int(row["qubits"]), metric)].append(value)
    return [{"family": family, "backend": backend, "qubits": size, "metric": metric,
             "n": len(values), "median": median(values), "minimum": min(values),
             "maximum": max(values)}
            for (family, backend, size, metric), values in sorted(groups.items())]


def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _panel(axis, summaries: list[dict], family: str, metric: str) -> None:
    _, label, scale = METRICS[metric]
    visible = False
    for backend, color in zip(BACKENDS, COLORS, strict=True):
        selected = sorted((item for item in summaries if item["family"] == family and
                           item["backend"] == backend and item["metric"] == metric),
                          key=lambda item: item["qubits"])
        if not selected:
            continue
        visible = True
        sizes = [item["qubits"] for item in selected]
        center = [item["median"] / scale for item in selected]
        lower = [(item["median"] - item["minimum"]) / scale for item in selected]
        upper = [(item["maximum"] - item["median"]) / scale for item in selected]
        axis.errorbar(sizes, center, yerr=[lower, upper], label=LABELS[backend], color=color,
                      marker="o", markersize=4, linewidth=1.3, capsize=3)
    axis.set(xlabel="Register size (qubits)", ylabel=label)
    # Nonnegative measurements use a zero baseline so tiny smoke-run noise is not exaggerated.
    axis.set_ylim(bottom=0)
    axis.grid(alpha=0.2)
    axis.set_axisbelow(True)
    if visible:
        axis.legend(fontsize=7)
    else:
        axis.text(0.5, 0.5, "No available observations", ha="center", transform=axis.transAxes)


def plot_results(source: Path, output: Path) -> None:
    """Write vector PDF/SVG, 300-dpi PNG, summaries, and all outcome counts."""

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    with source.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("results.csv contains no observations")
    if len({row.get("run_id") for row in rows}) != 1:
        raise ValueError("plot one campaign at a time; do not silently merge environments")
    summaries = summarize(rows)
    output.mkdir(parents=True, exist_ok=True)
    metadata = {"run_id": rows[0]["run_id"], "created_utc": datetime.now(timezone.utc).isoformat(),
                "python": sys.version, "matplotlib": matplotlib.__version__,
                "input_csv_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "plotter_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "statistic": "median and observed min-max, not confidence intervals"}
    (output / "plot-metadata.json").write_text(json.dumps(metadata, indent=2), "utf-8")
    _write_csv(output / "summary.csv", ["family", "backend", "qubits", "metric", "n",
                                        "median", "minimum", "maximum"], summaries)
    counts = Counter((row["family"], row["backend"], row["qubits"], row["status"])
                     for row in rows if row["warmup"] != "true")
    outcomes = [{"family": family, "backend": backend, "qubits": size,
                 "status": status, "count": count}
                for (family, backend, size, status), count in sorted(counts.items())]
    _write_csv(output / "outcomes.csv", ["family", "backend", "qubits", "status", "count"], outcomes)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9,
                         "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none"})
    groups = {
        "timings": ("generation_s", "validation_s", "compile_s", "kernel_check_s"),
        "sizes": ("generated_source_bytes", "compiled_proof_bytes"),
        "memory": ("generation_peak_rss_bytes", "validation_peak_rss_bytes",
                   "compile_peak_rss_bytes", "kernel_peak_rss_bytes"),
    }
    for family in sorted({row["family"] for row in rows}):
        for name, metrics in groups.items():
            figure, axes = plt.subplots(len(metrics) // 2, 2, squeeze=False,
                                        figsize=(8.2, 2.8 * (len(metrics) // 2)), layout="constrained")
            for axis, metric in zip(axes.flat, metrics, strict=True):
                _panel(axis, summaries, family, metric)
                axis.xaxis.set_major_locator(MaxNLocator(integer=True))
            counts = [item["n"] for item in summaries if item["family"] == family and
                      item["metric"] in metrics]
            sample_label = f"successful n={min(counts)}–{max(counts)} per point" if counts else "no data"
            figure.suptitle(f"{family}: medians and observed min–max; {sample_label}; warm-ups excluded\n"
                            "Timing comparisons do not equate numerical and formal guarantees", fontsize=10)
            for suffix in ("pdf", "svg", "png"):
                figure.savefig(output / f"{family}_{name}.{suffix}", dpi=300)
            plt.close(figure)
    # Statuses get a separate figure so censored trials never disappear behind timing medians.
    labels = sorted({f"{item['family']} / {item['backend']} / n={item['qubits']}" for item in outcomes})
    figure, axis = plt.subplots(figsize=(9, max(2.5, 0.25 * len(labels))), layout="constrained")
    left = [0] * len(labels)
    for status in sorted({item["status"] for item in outcomes}):
        values = [sum(item["count"] for item in outcomes if item["status"] == status and
                      f"{item['family']} / {item['backend']} / n={item['qubits']}" == label)
                  for label in labels]
        axis.barh(labels, values, left=left, label=status)
        left = [total + value for total, value in zip(left, values, strict=True)]
    axis.set(xlabel="Observed trials (warm-ups excluded)", title="All outcomes, including unavailable and timed-out cases")
    axis.xaxis.set_major_locator(MaxNLocator(integer=True))
    axis.legend(fontsize=7, loc="upper right")
    for suffix in ("pdf", "svg", "png"):
        figure.savefig(output / f"outcomes.{suffix}", dpi=300)
    plt.close(figure)
