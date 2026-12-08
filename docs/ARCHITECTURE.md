# Architecture

The architecture separates external circuit execution, checked representations,
proof generation, and formal semantics. The arrows below describe data flow;
a generated file reaches a formal guarantee only after successful compilation.

```mermaid
flowchart TD
    Q["Qiskit circuit"] --> X["Python extraction / JSON"]
    X --> V["IR validation: CheckedCircuitIr"]
    C["JSON state contract"] --> P["Python contract parser"]
    V --> N["Qiskit numerical checks"]
    P --> N
    V --> G["Deterministic proof generators"]
    P --> G
    G -. "trusted serialization boundary" .-> L["Lean source IR + target gates"]
    G -. "trusted serialization boundary" .-> K["Coq gate lists + exact states"]
    L --> LC["Lean compiler / kernel"]
    K --> KC["Coq compiler / kernel + SQIR"]
    R["Reusable Lean semantics"] --> LC
    R --> T["GHZ / unitarity / resources / Hoare"]
    E["Source + candidate IR"] --> CP["Python cancellation certificate producer"]
    CP --> CR["Lean typed replay + endpoint check"]
    CR --> LC
    CP --> CG["Coq concrete equality client"]
    CG --> KC
    B["Benchmark orchestration"] --> N
    B --> G
    LC --> A["Logs, commands, hashes, CSV, plots"]
    KC --> A
    N --> A
```

Compiler checks in this diagram are performed by build/test/benchmark tooling,
not implicitly by every CLI invocation. See the [trust boundary](TRUST_BOUNDARY.md)
for kernel/library assumptions and the remaining input/model correspondence.

## Python responsibilities and dependency direction

| Package | Responsibility |
| --- | --- |
| [domain](../src/fqv/domain) | Contracts, exact amplitude vocabulary, expectations, reports; parser also loads JSON files |
| [ir](../src/fqv/ir) | Raw interchange, bounds/arity validation, checked operations in execution order |
| [frontend.qiskit](../src/fqv/frontend/qiskit) | Qiskit conversion/extraction, execution, numerical checks, fixtures |
| [backend.lean](../src/fqv/backend/lean), [backend.coq](../src/fqv/backend/coq) | Deterministic source generation from validated inputs |
| [pipeline](../src/fqv/pipeline) | Workflow policy, numerical transpilation checks, cancellation certificate production |
| [benchmarks](../src/fqv/benchmarks) | Process isolation, tool invocation, measurement/provenance, export and plots |
| [CLI](../src/fqv/cli.py) | User options, input loading, orchestration, reports and optional artifacts |

The [architecture tests](../tests/test_architecture.py) check that domain, IR,
and formal backends have no direct Qiskit imports, and exercise an ordered IR
round trip. They do not prove a complete dependency policy. Backends generate
obligations; compiler invocation belongs to tests, builds, and benchmarks.
Top-level compatibility modules preserve the earlier API during the 0.1 line;
new implementation code uses the layered packages.

## Formal layers

Lean's [GeneralCircuit](../lean/QuantumValidation/GeneralCircuit.lean) is the
shared finite-state denotation. [IRTranslation](../lean/QuantumValidation/IRTranslation.lean)
adds an independent source evaluator and checked lowering. Generated
state-preparation clients prove their translation equality and exact targets.
The older two-qubit [Circuit](../lean/QuantumValidation/Circuit.lean) remains an
independent Bell baseline.

[Unitarity](../lean/QuantumValidation/GeneralUnitarity.lean),
[parametric GHZ](../lean/QuantumValidation/ParametricGhz.lean),
[resources](../lean/QuantumValidation/Resources.lean),
[GHZ costs](../lean/QuantumValidation/GhzResources.lean), and
[Hoare logic](../lean/QuantumValidation/Hoare.lean) reuse that denotation.
[RewriteChecker](../lean/QuantumValidation/RewriteChecker.lean) replays typed
cancellations and checks the endpoint inside Lean; its generic soundness theorem
covers every accepted trace. The Python producer also validates traces before
emission. This does not certify other Qiskit optimizations.

Coq's [Circuit.v](../coq/QuantumValidation/Circuit.v) owns gate decomposition,
execution order, well-formedness, SQIR compilation, and proof tactics. Generated
clients serialize constructors and states and invoke shared tactics. Z compiles
through SQIR rotation and SWAP through three CNOTs; those implementation costs
are distinct from the primitive Lean resource model. Concrete Coq cancellation
clients prove operator equality; reusable certificate replay is currently Lean.

The [Coq guide](COQ_SQIR.md) documents basis conversion and tactics;
[IR lowering](IR_TRANSLATION.md), [resources](RESOURCE_ANALYSIS.md), and
[Hoare logic](HOARE_LOGIC.md) own their mathematical details.

## Evidence lifecycle

[CI](../.github/workflows/ci.yml) separates source drift/policy checks, executable
tests, Lean compilation/integration tests, and Coq compilation/mutations.
Compiler tests use isolated generated clients; finite basis regressions exercise
ordering and gate conventions, including asymmetric cases.

A [verification manifest](../src/fqv/evidence_manifest.py) records one numerical
workflow and labels generation separately from kernel checking. A benchmark
campaign instead archives phase logs, actual commands, inputs, source hashes,
environment metadata, outcomes, and measurement CSV. Neither artifact should be
read as a universal end-to-end compiler theorem. The [evidence map](EVIDENCE_MAP.md)
links claims to those distinct validation routes; the
[experiment guide](EXPERIMENTS.md) defines timing and memory scope.
