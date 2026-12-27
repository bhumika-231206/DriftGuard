# DriftGuard incident report

Model: digits
Batch: input_shift
Status: **alert**

## Observed signals

- **prediction_shift** — p: KS effect and adjusted p-value exceed policy criteria. Check collection changes, population mix and feature transformations.
- **feature_shift** — feature_10: KS effect and adjusted p-value exceed policy criteria. Check collection changes, population mix and feature transformations.

## Uncertainty

Bootstrap status: estimated.
- auc_drop: 95% interval [-0.0306, 0.0152]
- brier_increase: 95% interval [-0.0127, 0.0320]

## Subgroup audit

Audited 2 supplied groups; small cells suppressed.

Interpretation: observational signals only. No causal diagnosis or automatic retraining.
