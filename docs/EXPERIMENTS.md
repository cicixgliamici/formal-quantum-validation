# Reproducible experimental evaluation

The framework in [`src/fqv/benchmarks`](../src/fqv/benchmarks) measures actual
executions. It exports every requested trial, including unavailable tools,
unsupported combinations, size guards, failures, and timeouts. It contains no
precomputed performance claims or fabricated fallback measurements.

## Compared methods and guarantees

| Backend | Work performed | Meaning of success |
| --- | --- | --- |
| `qiskit` | Existing `verify_contract`: structure, numerical state vector, probabilities, seeded ideal sampling | Floating-point/statistical evidence for one declared input under recorded tolerances |
| `lean_generated` | Production Lean generator, Lean compilation, module kernel replay | Exact emitted state-preparation equality; source-IR lowering also checked by the generated client |
| `coq_generated` | Production Coq generator, `coqc`, `coqchk` | Exact emitted state-preparation equality in Coq/SQIR, with the generated typing obligations |
| `lean_parametric` | Small instance of the existing universal `ghz_correct` theorem, then compilation and kernel replay | A checked use of the theorem for that positive register size |

These are different guarantees and workloads. Timing ratios do not make
numerical validation equivalent to formal proof. The preparation theorems concern
the specified input, not arbitrary-input operator equivalence. The parametric
theorem quantifies over register sizes; its universal proof is reused rather
than reconstructed for every instance. JSON/Qiskit extraction, specification
serialization, and the connection between formal gates and physical operations
retain the [existing trust boundary](TRUST_BOUNDARY.md).

The `guarantee` CSV field describes the method **on success**. A failed or
unavailable row does not establish that guarantee. Compiler acceptance already
includes proof checking; standalone replay is an additional measured phase.

## Circuit families

All families use H followed by CNOTs, with exact zero input and a two-branch
target. The explicit vectors use the existing symbolic amplitude vocabulary.

| Family | Sizes | Circuit | Parametric method |
| --- | --- | --- | --- |
| `ghz_fanout` | `n >= 1` | H(0), CNOT(0,j) for j=1,…,n−1 | Supported by the existing GHZ theorem |
| `ghz_chain` | `n >= 1` | H(0), CNOT(j−1,j) for j=1,…,n−1 | Explicitly unsupported; no chain theorem is substituted for the fan-out theorem |
| `bell` | Exactly 2 | Existing H(0); CNOT(0,1) baseline | Explicitly unsupported; use the generated methods for this baseline |

Widths, gate/CNOT counts, and depth are calculated from each actual IR gate
list before state-vector construction. Depth uses the same unit-duration,
per-wire earliest-start model as the [formal resource analysis](RESOURCE_ANALYSIS.md).
Register size and addressed width are recorded separately. `state_dimension`
is written as `2^n` without allocating that many amplitudes for parametric trials.

The default explicit-vector cap is six qubits, and the additional Coq cap is
three because its matrix tactic can grow rapidly. Above-cap cases are exported
as `size_cap`, with no invented time. `--max-explicit-qubits` and
`--max-coq-qubits` can change these guards; raising them is not a promise of
tractability. Registers above 10,000 and explicit-vector caps above 20 are
rejected by this runner's safety policy.

## Setup and matched comparison

Use the [pinned development environment](DEVELOPMENT.md) and a clean, idle
machine. Install the optional plotting dependencies:

```text
python -m pip install -c constraints-python312.txt -c constraints-benchmarks-python312.txt -e ".[dev,bench]"
lake exe cache get
lake build
```

For Coq, first follow [Coq/SQIR setup](COQ_SQIR.md) and run inside the pinned
opam environment. Linux or WSL is recommended for a complete campaign; native
Windows supports the Python/Lean methods but may have no native Coq installation.
The runner never installs a missing toolchain or rebuilds upstream SQIR for you.
It checks the actual Coq version against `coq/toolchain.env` and records version
mismatches. All subprocesses are shell-free argument lists.

For an initial matched comparison of all four methods on identical fan-out
circuits, run from the checkout on Linux/WSL:

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
opam exec -- python -m fqv.benchmarks.cli run \
  --root . --output build/benchmarks/ghz-comparison \
  --families ghz_fanout --sizes 1 2 3 \
  --backends qiskit lean_generated coq_generated lean_parametric \
  --repetitions 5 --warmups 1 --timeout 120 --setup-timeout 1800 \
  --require-success
python -m fqv.benchmarks.cli plot build/benchmarks/ghz-comparison/results.csv \
  --output build/benchmarks/ghz-comparison/plots
```

The installed `fqv-benchmark` command is equivalent to `python -m
fqv.benchmarks.cli`. Output directories must be new: existing campaigns are
never overwritten. Change the directory name for each rerun. Keep the same
hardware, toolchain, thread settings, timeout, and caps across compared runs.
`--lake`, `--coqc`, and `--coqchk` accept executable paths if PATH needs to be
made explicit. On PowerShell, environment variables use `$env:NAME = '1'`.

To explore additional sizes and the chain/Bell baselines, select
`--families ghz_fanout ghz_chain bell --sizes 1 2 3 4 5 6`. Unsupported and
capped combinations will be retained. Do not use `--require-success` when those
outcomes are intentionally part of the design. Normally completion of a
campaign returns zero even if some observations fail; `--require-success`
instead returns nonzero for **any** non-successful requested trial.

## What is timed and measured

| CSV field | Exact interpretation |
| --- | --- |
| `preparation_s` | In-worker construction of IR/contract and, for numerical trials, parsing and Qiskit conversion; excludes imports |
| `generation_s` | Production generator function, or construction of the parametric instance source; excludes imports, input preparation, and file writes |
| `generation_wall_s` | Entire generation worker process, including imports and output I/O |
| `validation_s` | Existing numerical validation function, including ideal sampling, after preparation |
| `validation_wall_s` | Entire numerical worker process |
| `compile_s` | Full compiler command: startup, imports, elaboration/tactics, kernel checks, and artifact output |
| `kernel_check_s` | Standalone module replay command wall time, including startup/import loading; not an isolated kernel CPU timer |
| `generated_source_bytes` | UTF-8 bytes of the complete emitted proof/specification module |
| `compiled_proof_bytes` | Local `.olean` parts or `.vo` size; includes definitions and proofs, excludes imported libraries; not an isolated theorem-term size |
| `*_peak_rss_bytes` | GNU `time` maximum RSS where supported; see below |

Every timed phase runs in a fresh process. Warm-ups are retained in raw results
with `warmup=true`; plotting excludes them. Warm-up trials precede measured
trials, and each block is shuffled with the recorded seed. Repetition indices
start at zero. Sampling uses `seed + repetition`, recorded per row. The default
is three repetitions and one warm-up; the example above uses five repetitions.
No parallel benchmark jobs are launched by the runner.

The default `timeout_s` applies **separately** to each phase, not to an entire
trial. Timeouts terminate the subprocess tree/group; their observed wall time
includes startup and termination overhead. They are censored observations,
not successful times equal to the threshold. Interrupted campaigns retain
flushed rows, but lack `complete=true` in metadata.

Lean replay uses the pinned toolchain's `leanchecker` to recheck the new module's
declarations against imported definitions. Coq uses
[`coqchk -norec`](https://rocq-prover.org/doc/V8.19.2/refman/practical-tools/coq-commands.html#compiled-libraries-checker-coqchk)
to select the same scope. Imports are trusted in these per-instance measurements;
this is not a fresh recheck of all mathlib, SQIR, or the universal GHZ proof.
The full commands are archived. See the pinned
[Lean checker source](https://github.com/leanprover/lean4/blob/v4.32.1/src/LeanChecker.lean)
for the replay scope and its distinction from an independent verifier.

Shared Lean library builds and compilation of the copied Coq `Circuit.v` are
reported separately in `setup.csv`, with a separate setup timeout. Installed
dependencies and upstream SQIR preparation are outside the timed trial phases.
Lean setup may be a cache hit; this is **not** a measurement of building its
universal theorem from scratch. `--skip-lean-build` is available only when the
required Lean imports are already built and records that choice in metadata.
The runner does not flush OS caches or delete libraries: process/artifact
isolation does not imply cold filesystem caches.

On Linux, an available GNU `/usr/bin/time` supplies `%M` in KiB, converted to
bytes. This is the maximum per-process RSS reported by its resource accounting,
**not** the sum of simultaneous memory usage of an entire process tree. Compiler
wrappers and interpreters are included in the observed scope. Timeout or
incomplete accounting produces a blank cell. Native Windows and other unhandled
platforms also produce blank cells with an explicit method/reason. No sampled
RSS or Python-only allocation count is mislabeled as peak process memory.

## Artifacts and plotting policy

- `results.csv`: one raw row per requested backend/family/size/repetition,
  including warm-ups and all non-success outcomes; missing measurements are
  empty cells, never zero or an estimated value.
- `metadata.json`: actual Python/packages, CPU/OS/architecture/RAM where available,
  thread environment, tool commands/versions, mathlib/SQIR revisions, opam versions,
  source pins, configuration, timestamps, cache/kernel scope, and setup results.
- `source.zip` and its file hashes: source/configuration snapshot, including
  uncommitted code. Git revision alone is not assumed to describe a dirty tree.
  `python-packages.txt` records the installed package versions.
- `trials/`: requests, exact inputs, numerical reports or generated source,
  compiled artifacts, hashes, stdout/stderr logs, and per-phase process records.
- `plots/`: vector PDF/SVG, 300-dpi PNG, `summary.csv`, and `outcomes.csv`.
  `plot-metadata.json` records the plotting Python/Matplotlib versions, input CSV
  hash, and plotter source hash, even if rendering occurs in a separate environment.

Plots show medians and the observed minimum–maximum range, **not confidence
intervals**, with zero baselines for nonnegative measurements. Summary rows
include the count of successful observations. A
successful generation phase is retained even if later compilation fails.
Failures/timeouts are excluded from that phase's timing summary and remain
visible in the outcome table and figure. There is no imputation, hidden
replacement run, asymptotic fit, or automatic speedup/conclusion statement.
Success-only timing summaries can be biased when slower trials time out;
always interpret them together with the recorded outcomes.
Do not combine runs from different machines or toolchains into an unqualified
performance ranking. With one repetition the range is zero and supports no
variability or scaling conclusion.

## CI smoke check and limitations

The Python CI jobs on Linux and Windows run one numerical repetition at sizes
1 and 2, render plots, and upload the evidence. They require no formal compiler
and assert measurement/export/plotting behavior, not a performance threshold.
Unit tests also cover timeouts, missing Coq, caps, warm-up filtering, and RSS
availability. Reproduce the smoke check with:

```text
python -m fqv.benchmarks.cli run --output build/benchmark-smoke --families ghz_fanout --sizes 1 2 --backends qiskit --repetitions 1 --warmups 0 --timeout 30 --require-success
python -m fqv.benchmarks.cli plot build/benchmark-smoke/results.csv --output build/benchmark-smoke/plots
python -m pytest tests/test_benchmarks.py -v
```

CI virtual machines, small state sizes, interpreter/import overhead, tactic
heuristics, filesystem caches, shared host load, sampling, platform-specific
memory coverage, and different proof architectures all limit interpretation.
Source snapshots do not contain binary dependencies or provide a hermetic
machine image. Host RAM is not a container/process memory limit. A process
timeout is not an OS memory limit, and this framework cannot guarantee recovery
from an OS-wide out-of-memory event. A complete four-backend comparison requires
all four tools on the same recorded environment; missing tool rows are useful
diagnostics, not substitutes for that experiment.
