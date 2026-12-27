# DriftGuard incident report

Model: breast_cancer
Batch: input_shift
Status: **alert**

## Observed signals

- **feature_shift** — feature_0: KS effect and adjusted p-value exceed policy criteria. Check collection changes, population mix and feature transformations.

## Uncertainty

Bootstrap status: estimated.
- auc_drop: 95% interval [-0.0649, 0.0000]
- brier_increase: 95% interval [-0.0357, 0.0231]

## Subgroup audit

Audited 2 supplied groups; small cells suppressed.

Interpretation: observational signals only. No causal diagnosis or automatic retraining.
