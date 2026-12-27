"""Statistical monitoring with explicit contracts and delayed-label awareness."""
import csv
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from scipy.stats import ks_2samp
from sklearn.metrics import accuracy_score, brier_score_loss, f1_score, log_loss, roc_auc_score


@dataclass(frozen=True)
class Policy:
    alpha: float = 0.05
    min_samples: int = 100
    min_ks: float = 0.1
    max_missing_delta: float = 0.05
    max_auc_drop: float = 0.05
    max_brier_increase: float = 0.03
    min_label_coverage: float = 0.8
    threshold: float = 0.5

    def __post_init__(self):
        if self.min_samples < 2:
            raise ValueError("min_samples must be >= 2")
        for name, value in asdict(self).items():
            if name != "min_samples" and not 0 < value < 1:
                raise ValueError(f"{name} must be between 0 and 1")


def read_csv(path: Path, required: list[str], label: str | None = None):
    """Reject malformed rows, duplicate headers and invalid numeric values."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        headers = reader.fieldnames or []
        if len(headers) != len(set(headers)):
            raise ValueError("duplicate CSV headers")
        missing = set(required) - set(headers)
        if missing:
            raise ValueError(f"missing required columns: {sorted(missing)}")
        names = required + ([label] if label else [])
        columns = {name: [] for name in names}
        for line, row in enumerate(reader, 2):
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"malformed CSV row {line}")
            for name in names:
                raw = row.get(name, "").strip()
                if not raw:
                    columns[name].append(np.nan)
                    continue
                try:
                    value = float(raw)
                except ValueError as exc:
                    raise ValueError(f"non-numeric value in {name}, row {line}") from exc
                if not np.isfinite(value):
                    raise ValueError(f"non-finite value in {name}, row {line}")
                columns[name].append(value)
    if not len(columns[required[0]]):
        raise ValueError("empty batch")
    return {k: np.asarray(v, dtype=float) for k, v in columns.items()}


def bh_adjust(pvalues):
    """Benjamini-Hochberg adjusted p-values, retaining original order."""
    p = np.asarray(pvalues, dtype=float)
    if not p.size:
        return []
    order = np.argsort(p)
    ranked = p[order] * len(p) / np.arange(1, len(p) + 1)
    adjusted = np.empty_like(p)
    adjusted[order] = np.minimum(1, np.minimum.accumulate(ranked[::-1])[::-1])
    return adjusted.tolist()


def psi(a, b):
    """Reference-quantile PSI; half-count smoothing, infinite tail bins."""
    edges = np.unique(np.quantile(a, np.arange(1, 10) / 10))
    if np.all(a == a[0]):
        edges = np.array([a[0], np.nextafter(a[0], np.inf)])
    edges = np.r_[-np.inf, edges, np.inf]
    x = np.histogram(a, bins=edges)[0] + 0.5
    y = np.histogram(b, bins=edges)[0] + 0.5
    x, y = x / x.sum(), y / y.sum()
    return float(np.sum((y-x)*np.log(y/x)))


def distribution(a, b, policy):
    a, b = np.asarray(a), np.asarray(b)
    x, y = a[np.isfinite(a)], b[np.isfinite(b)]
    missing_a, missing_b = 1-len(x)/len(a), 1-len(y)/len(b)
    result = dict(reference_n=len(x), current_n=len(y), reference_missing=missing_a,
                  current_missing=missing_b, missing_delta=missing_b-missing_a,
                  missing_alert=missing_b-missing_a >= policy.max_missing_delta,
                  reference_mean=float(x.mean()) if len(x) else None,
                  current_mean=float(y.mean()) if len(y) else None,
                  ks=None, p=None, q=None, psi=None, drift="insufficient")
    if min(len(x), len(y)) >= policy.min_samples:
        test = ks_2samp(x, y, method="asymp")
        result.update(ks=float(test.statistic), p=float(test.pvalue), psi=psi(x,y))
    return result


def performance(data, probability, label, policy):
    p = np.asarray(data[probability])
    y = np.asarray(data.get(label, np.full(len(p), np.nan)))
    if np.any(np.isfinite(p) & ((p < 0) | (p > 1))):
        raise ValueError("probabilities must be in [0, 1]")
    if np.any(np.isfinite(y) & ~np.isin(y, [0, 1])):
        raise ValueError("labels must be 0 or 1")
    valid = np.isfinite(y) & np.isfinite(p)
    yy, pp = y[valid], p[valid]
    n = int(valid.sum())
    result = dict(n=n, coverage=n/len(p), auc=None, accuracy=None, f1=None,
                  brier=None, log_loss=None, status="insufficient")
    if n < policy.min_samples:
        return result
    result.update(accuracy=accuracy_score(yy, pp >= policy.threshold),
                  f1=f1_score(yy, pp >= policy.threshold, zero_division=0),
                  brier=brier_score_loss(yy, pp), log_loss=log_loss(yy, pp, labels=[0,1]))
    if len(np.unique(yy)) == 2:
        result["auc"] = roc_auc_score(yy, pp)
    result["status"] = ("evaluated" if result["coverage"] >= policy.min_label_coverage
                        and result["auc"] is not None else "limited")
    return result


def monitor(reference, current, features, probability, label, model_id, batch_id,
            policy=Policy()):
    if not features or len(set(features + [probability, label])) != len(features)+2:
        raise ValueError("features, probability and label must be distinct")
    if not model_id or not batch_id:
        raise ValueError("model and batch identifiers are required")
    for data in (reference, current):
        required = features + [probability]
        if not set(required) <= set(data):
            raise ValueError("missing required columns")
        n = len(data[probability])
        if not n or any(len(v) != n for v in data.values()):
            raise ValueError("empty or misaligned batch")
        if any(np.isinf(v).any() for v in data.values()):
            raise ValueError("infinite values are not accepted")
    rows = [dict(feature=f, kind="prediction" if f==probability else "feature",
                 **distribution(reference[f], current[f], policy))
            for f in features+[probability]]
    tested = [r for r in rows if r["p"] is not None]
    for r, q in zip(tested, bh_adjust([r["p"] for r in tested])):
        r["q"] = q
        r["drift"] = "alert" if q <= policy.alpha and r["ks"] >= policy.min_ks else "clear"
    before = performance(reference, probability, label, policy)
    after = performance(current, probability, label, policy)
    comparable = before["status"] == after["status"] == "evaluated"
    auc_drop = before["auc"]-after["auc"] if comparable else None
    brier_rise = after["brier"]-before["brier"] if comparable else None
    degradation = bool(comparable and (auc_drop >= policy.max_auc_drop
                                      or brier_rise >= policy.max_brier_increase))
    alerts = [{"type": "distribution", "subject": r["feature"]} for r in rows
              if r["drift"] == "alert"]
    alerts += [{"type": "missingness", "subject": r["feature"]} for r in rows
               if r["missing_alert"]]
    if degradation:
        alerts.append({"type": "performance", "subject": "labeled outcomes"})
    unknown = not comparable or any(r["drift"] == "insufficient" for r in rows)
    status = "alert" if alerts else ("limited" if unknown else "clear")
    return clean(dict(schema_version=1, model_id=model_id, batch_id=batch_id,
                      status=status, policy=asdict(policy), distributions=rows,
                      reference_rows=len(reference[probability]), current_rows=len(current[probability]),
                      performance=dict(reference=before, current=after, comparable=comparable,
                                       auc_drop=auc_drop, brier_increase=brier_rise,
                                       degradation=degradation if comparable else None),
                      alerts=alerts))


def clean(value):
    """Round only report values, never statistical decisions."""
    if isinstance(value, dict):
        return {k: clean(v) for k,v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, (float, np.floating)):
        return round(float(value), 8)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value
