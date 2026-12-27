# Advanced monitoring protocol (v0.2)

## Real-data evidence

Two offline datasets distributed with scikit-learn are used: Wisconsin
Diagnostic Breast Cancer (569 records) and handwritten digits (1,797 records).
Digits is converted to a binary 0–4 vs 5–9 educational target. Breast-cancer
data is used exclusively as a technical benchmark, not as a clinical tool.
One seeded stratified partition uses half for training, a quarter for reference
and a quarter for evaluation; the model and training-median subgroup boundary
remain frozen. Logistic regression and random forest train only on the
training partition. The seed is 42. No downloads or patient identifiers.

| Dataset | Train | Reference | Current | Monitored features |
|---|---:|---:|---:|---|
| Breast cancer | 284 | 142 | 143 | mean radius, mean texture, mean perimeter |
| Digits | 898 | 449 | 450 | three pixel intensities (flattened indices 10, 20, 42) |

Four scenarios per dataset reuse the same held-out current cohort:
stable; input shift (+2 training SD on first monitored feature, predictions
recomputed); label flip (all observed labels inverted); delayed labels (every
other label masked). Perturbations are artificial and correlated with the
stable case; these are eight scenario evaluations, not eight independent
real-world incidents. No production or clinical claims. Model comparisons use
the unperturbed cohort, with both models scored on identical complete cases.
Only three numeric features plus the prediction score are tested, not all
model inputs. Sample-size threshold is 50 for these small offline datasets.

## Confidence intervals

Independent class-stratified percentile bootstrap, 200 draws by default,
seed 42. The resampling holds observed class proportions fixed and samples
reference and current separately; it assumes independent observations and
does not address repeated batches, selective labels, cluster dependence,
training variability or population prevalence uncertainty. At least five
labeled observations per class in both batches, and the existing coverage
policy, are required. Intervals cover AUROC drop and Brier increase; they
are descriptive and do not replace the original alert rules.

## Subgroup monitoring

Groups may be supplied by the local API. In the examples, groups are technical
slices based on the training-only median of the first monitored feature, not
demographic attributes. Input shift can change group membership. Cells with
fewer than 30 rows in either batch are suppressed (including exact small-cell
counts); group names remain visible, so this is not privacy certification.
Selection rate, TPR, FPR, AUROC and Brier are computed on labeled valid pairs,
with the existing coverage policy; class-dependent metrics require at least
10 observations per class. Report max-minus-min gaps over available groups.
Within-group KS/BH is descriptive; no correction across groups or repeated
runs. No legal fairness conclusion, causal or protected-class inference.

## Triage and incident reports

Rule-based triage prioritizes observed performance degradation, telemetry
loss, prediction shift, feature shift and label coverage. It attaches
concrete next investigations but cannot diagnose root causes. Ranking is by
signal type, then within-type magnitude, not cross-signal comparability.
Markdown reports are generated locally using aggregate evidence. Never publish
user data or real monitoring outputs automatically.

## Model comparison

Both candidate models must supply aligned prediction probabilities and the
same binary labels. Comparison uses complete cases jointly across all models,
requires sufficient row counts and coverage, and reports model metrics and
their changes. No superiority test or automated model selection. The supplied
row alignment is the caller's responsibility.

## API and container

Run locally using `python -m uvicorn driftguard.api:app --host 127.0.0.1 --port 8000`.
Interactive OpenAPI docs at /docs; health at /health; submit batches via
POST /v1/reports; retrieve via GET /v1/reports/{model_id}/{batch_id}; incident
Markdown at the same path plus /incident; offline-style dashboard at /dashboard.
Example submission in [API guide](API.md). Strict input schema, finite numeric
values, bounded array sizes, no remote URLs; identifiers are restricted to
ASCII letters, digits, hyphens, underscores and dots. SQLite stores only
aggregate evidence, not submitted rows. The API is synchronous and local-only,
with no authentication, rate limiting, TLS or production access controls.
Do not expose it to the internet. The database path is configured via
DRIFTGUARD_DB. Use a volume for container persistence.

Docker builds locally or on free public GitHub-hosted runners; no images
are pushed to a registry. The release workflow is manually dispatched with
a version matching the package, validates source and container, then publishes
the matching source tag. It refuses to overwrite an existing release.
