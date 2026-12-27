# Methodology and interpretation

## Experimental design

A logistic regression model is trained on 4,000 synthetic observations per
seed. A separate 1,200-row reference and five independently generated
1,200-row current batches are evaluated using the **same frozen model**.
The label is a Bernoulli draw with logistic probability depending on two
normal features; a third normal feature is irrelevant to the true label.
The benchmark repeats the protocol for seeds 0–9; the dashboard illustrates
seed 42. No real customer data or pretrained models are used.

| Scenario | Intervention | Expected signal |
|---|---|---|
| Stable | No intervention | No alert |
| Covariate shift | +1.5 SD nuisance feature | Distribution drift, not performance |
| Concept shift | Reverse label-generating logit | Performance drop, no feature shift |
| Missingness | Mask 25% of signal_a after prediction | Missingness |
| Delayed labels | Mask 90% of current labels | Performance unknown |

Missingness represents post-prediction telemetry loss; this model does not
demonstrate inference-time imputation or training under missing features.

## Statistical rules

- Two-sided asymptotic two-sample Kolmogorov–Smirnov test for each numeric
  feature and prediction probability, with at least 100 finite values per batch.
  Benjamini–Hochberg adjustment covers the entire tested family, including
  prediction probabilities. Default alert requires q ≤ 0.05 and D ≥ 0.10.
  The q-value is not a posterior probability of drift. Ties, dependence and
  repeated monitoring can affect error control; no sequential guarantee.
- PSI uses reference deciles (duplicate edges collapsed), infinite tails,
  and 0.5 pseudocount smoothing. Constant references use boundaries at the
  point and its next representable float. PSI is descriptive only.
- Missingness increase ≥ five percentage points is a separate quality alert.
  Missing values are excluded from numerical tests, not replaced with zero.
- AUROC, accuracy, F1, Brier and log loss use only pairs with observed binary
  labels and valid probabilities. Accuracy and F1 use a fixed 0.5 threshold.
  AUROC is undefined for single-class observed labels. Metrics may be displayed
  for limited coverage but performance degradation is unknown unless both batches
  have at least 100 labeled pairs, both classes, and at least 80% pair coverage.
- Degradation is a threshold heuristic: AUROC falls ≥ 0.05 or Brier rises
  ≥ 0.03. This is not a hypothesis test; selective labels can bias results
  even at high coverage. No claim of concept drift from alerts alone.
- Overall status is alert if any rule fires, limited when evidence is
  insufficient, otherwise clear. Clear means no threshold alert, not proof
  of identical populations or safe deployment.

## Limitations

Numeric features and binary probabilities only. Independent batches are
assumed; overlapping/autocorrelated rows require a different calibration.
See [advanced protocol](ADVANCED.md) for v0.2 descriptive subgroup auditing and model comparison. No categorical drift, multiple-model baseline registry,
causal attribution, live streaming, or automated retraining. Policies must
be calibrated on representative historical data before operational use.
The benchmark is a synthetic sanity check, not a real-world detection-rate
estimate; 10 seeds are too few for strong generalization claims.
