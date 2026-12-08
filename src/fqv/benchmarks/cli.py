"""Run and plot reproducible Formal Quantum Validation experiments."""

from __future__ import annotations

import argparse
import math
from collections import Counter
from pathlib import Path

from fqv.benchmarks.runner import Config, run
from fqv.benchmarks.workloads import BACKENDS, FAMILIES


def _positive(value: str) -> int:
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return result


def _report(row: dict) -> None:
    """Keep long campaigns observable without mixing progress with CSV data."""

    print(f"{row['trial_id']}: {row['backend']} / {row['family']} / "
          f"n={row['qubits']} -> {row['status']}", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    campaign = commands.add_parser("run", help="create a new campaign directory")
    campaign.add_argument("--root", type=Path, default=Path.cwd())
    campaign.add_argument("--output", type=Path, required=True)
    campaign.add_argument("--families", nargs="+", choices=FAMILIES, default=list(FAMILIES))
    campaign.add_argument("--sizes", nargs="+", type=_positive, default=[1, 2, 3, 4])
    campaign.add_argument("--backends", nargs="+", choices=BACKENDS, default=list(BACKENDS))
    campaign.add_argument("--repetitions", type=_positive, default=3)
    campaign.add_argument("--warmups", type=int, default=1)
    campaign.add_argument("--timeout", type=float, default=120)
    campaign.add_argument("--setup-timeout", type=float, default=1800)
    campaign.add_argument("--max-explicit-qubits", type=_positive, default=6)
    campaign.add_argument("--max-coq-qubits", type=_positive, default=3)
    campaign.add_argument("--shots", type=_positive, default=4096)
    campaign.add_argument("--seed", type=int, default=7)
    campaign.add_argument("--lake", default="lake")
    campaign.add_argument("--coqc", default="coqc")
    campaign.add_argument("--coqchk", default="coqchk")
    campaign.add_argument("--skip-lean-build", action="store_true")
    campaign.add_argument("--require-success", action="store_true",
                          help="exit nonzero if any requested trial is not successful")
    plotting = commands.add_parser("plot", help="render only recorded observations")
    plotting.add_argument("results", type=Path)
    plotting.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.action == "plot":
        from fqv.benchmarks.plots import plot_results
        plot_results(args.results, args.output)
        return 0
    if args.warmups < 0 or args.seed < 0 or any(not math.isfinite(value) or value <= 0
                                              for value in (args.timeout, args.setup_timeout)):
        parser.error("warmups/seed must be nonnegative and timeouts must be positive")
    if max(args.sizes) > 10000:
        parser.error("register sizes above 10000 exceed this workload builder's safety limit")
    if args.max_explicit_qubits > 20 or args.max_coq_qubits > 20:
        parser.error("explicit-vector limits above 20 require a separate resource policy")
    root = args.root.resolve()
    if not (root / "lean-toolchain").is_file():
        parser.error("--root must identify the Formal Quantum Validation checkout")
    config = Config(root=root, output=args.output.resolve(), families=tuple(args.families),
                    sizes=tuple(args.sizes), backends=tuple(args.backends),
                    repetitions=args.repetitions, warmups=args.warmups, timeout_s=args.timeout,
                    setup_timeout_s=args.setup_timeout, max_explicit_qubits=args.max_explicit_qubits,
                    max_coq_qubits=args.max_coq_qubits,
                    shots=args.shots, seed=args.seed, lake=args.lake, coqc=args.coqc,
                    coqchk=args.coqchk, skip_lean_build=args.skip_lean_build)
    observations = run(config, on_result=_report)
    print(dict(Counter(row["status"] for row in observations)))
    print(f"Raw results: {config.output / 'results.csv'}")
    return int(args.require_success and any(row["status"] != "ok" for row in observations))


if __name__ == "__main__":
    raise SystemExit(main())
