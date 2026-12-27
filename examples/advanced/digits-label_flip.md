# DriftGuard incident report

Model: digits
Batch: label_flip
Status: **alert**

## Observed signals

- **performance_degradation** — outcomes: Observed labeled metric degradation. Audit label definitions, subgroup metrics and calibration; investigate conditional shift.

## Uncertainty

Bootstrap status: estimated.
- auc_drop: 95% interval [0.8856, 0.9352]
- brier_increase: 95% interval [0.6579, 0.7238]

## Subgroup audit

Audited 2 supplied groups; small cells suppressed.

Interpretation: observational signals only. No causal diagnosis or automatic retraining.
