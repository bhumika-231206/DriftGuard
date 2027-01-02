# DriftGuard

**Know when your model's environment changes — and when its predictions actually deteriorate.**

[![Research and quality checks](https://github.com/bhumika-231206/DriftGuard/actions/workflows/ci.yml/badge.svg)](https://github.com/bhumika-231206/DriftGuard/actions/workflows/ci.yml)

Local-first statistical monitoring for binary classifiers, with a reproducible
synthetic incident benchmark and a self-contained interactive dashboard.
Designed as an ML engineering research prototype: no GPU, external APIs,
paid services, or cloud database.

## Why it matters

Feature drift, telemetry failures and degraded predictive performance are
different incidents. Treating them identically produces noisy alerts and
unnecessary retraining. DriftGuard separates each signal and explicitly marks
insufficient labeled evidence.

## Evidence from 50 synthetic batch evaluations

| Intervention | Distribution alerts | Missingness alerts | Performance alerts | Comparable labels |
|---|---:|---:|---:|---:|
| Stable | 0/10 | 0/10 | 0/10 | 10/10 |
| Nuisance-feature shift | 10/10 | 0/10 | 0/10 | 10/10 |
| Concept shift | 0/10 | 0/10 | 10/10 | 10/10 |
| Missing telemetry | 0/10 | 10/10 | 0/10 | 10/10 |
| Delayed labels | 0/10 | 0/10 | 0/10 | 0/10 |

These are measured controlled synthetic results, not production claims.
The seed-42 example yields AUROC 0.891 for the stable batch and 0.115 for the
concept-shift batch; feature drift alone would miss the degradation.
See [benchmark data](examples/benchmark.json) and [methodology](docs/METHODOLOGY.md).

## v0.2 — advanced monitoring

- Two bundled real datasets, eight held-out scenario evaluations, and two frozen
  candidate models per dataset. The interventions are controlled perturbations,
  not observed real-world incidents.
- 95% class-stratified bootstrap intervals for metric changes; coverage-aware
  subgroup audits and complete-case model comparisons.
- Rule-based incident triage, automatically generated Markdown evidence, local
  FastAPI service with OpenAPI docs, and non-root Docker deployment.

| Dataset | Stable AUROC | Label-flip AUROC | Label-flip AUROC drop (95% interval) |
|---|---:|---:|---:|
| Breast cancer (educational benchmark) | 0.9996 | 0.0004 | [0.9347, 0.9994] |
| Digits (binary 0–4 vs 5–9) | 0.9587 | 0.0413 | [0.8856, 0.9352] |

Both label-flip experiments generated performance alerts; the input-shift
experiments generated distribution alerts and delayed-label experiments were
marked limited. These single-seed controlled results do not establish real-world
detection rates or clinical validity.

[Advanced methodology](docs/ADVANCED.md) · [Evidence JSON](examples/advanced/realdata.json)
· [Advanced dashboard (download and open offline)](examples/advanced/dashboard.html)
· [Example incident report](examples/advanced/digits-label_flip.md) · [API guide](docs/API.md)

```bash
python -m driftguard advanced --out runtime/advanced
python -m uvicorn driftguard.api:app --host 127.0.0.1 --port 8000
```

Open the local service at `http://127.0.0.1:8000/docs` or `/dashboard`.
The prototype has no authentication; do not expose it publicly.

## Run locally

Python 3.12, CPU only. In a virtual environment:

```bash
python -m pip install -r requirements.txt
python -m driftguard demo --out runtime
python -m unittest discover -s tests -v
```

Open `runtime/dashboard.html` in a browser (no server required). The dashboard
supports batch selection, feature filtering, comparative metric bars and JSON export.
A pre-generated [dashboard](examples/dashboard.html) is available to download
and open locally. The committed example contains aggregate synthetic data only.

## Monitor your own predictions

Provide two numeric CSV batches with columns such as:

```csv
signal_a,signal_b,probability,label
0.8,-0.4,0.83,1
-0.2,0.5,0.31,
```

The label column is optional; blank values are missing. The example above
illustrates the schema, not enough rows for statistical inference.

```bash
python -m driftguard monitor --reference reference.csv --current current.csv --features signal_a,signal_b --model-id classifier-v1 --batch-id 2026-12-27 --out runtime
python -m driftguard dashboard --db runtime/history.sqlite
```

Override thresholds with a JSON file using `--policy policy.json` (see
[policy fields](driftguard/monitor.py)). Use a fresh batch ID for revised
evidence when labels arrive. Raw rows are not stored; the aggregate report and
SHA-256 evidence identifier are saved locally. Keep sensitive inputs and
outputs outside tracked folders.

## Technical architecture

| Module | Responsibility |
|---|---|
| `monitor.py` | CSV contract, KS test, BH correction, PSI, coverage-aware metrics |
| `demo.py` | Frozen-model synthetic scenarios and repeated-seed benchmark |
| `store.py` | Aggregate SQLite history, idempotence and conflict detection |
| `dashboard.py` | Offline interactive evidence dashboard |
| `__main__.py` | CLI, policy overrides, report generation |

Read the [architecture](docs/ARCHITECTURE.md) and [methodology](docs/METHODOLOGY.md)
for assumptions and limits.

## Automation

CI runs unit tests, regenerates and compares both synthetic and real-data evidence,
builds and smoke-tests a non-root Docker container, and checks both dashboards in headless Chrome on pushes, pull requests, manual dispatch and
weekly schedules. CI and release jobs are guarded to run only while this repository
is public (to avoid using private-repository hosted runner minutes). Superseded CI
runs are cancelled; releases are serialized and never cancelled mid-publication.
Dependabot checks dependencies monthly. No automatic
merges, retraining, or publication of local monitoring reports. A manually triggered versioned release
workflow verifies the package version, tests, real-data reproduction, dashboard
and container before publishing a source release; no container registry is used.
See [independent maintenance](docs/MAINTENANCE.md) for troubleshooting and local checks.

## Scope

Research prototype, not a production monitoring service. Numeric features and
binary classification only. No causal guarantees; low coverage is not proof
of model safety. Further work: calibrated sequential detection, categorical
features, streaming, secure multi-user deployment and real operational incident evaluation.
