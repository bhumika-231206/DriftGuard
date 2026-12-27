"""Controlled synthetic experiment with fixed model and independent batches."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from scipy.special import expit

from .monitor import monitor

FEATURES = ["signal_a", "signal_b", "nuisance"]
SCENARIOS = ["stable", "covariate_shift", "concept_shift", "missingness", "delayed_labels"]


def run(seed=42, n=1200):
    rng = np.random.default_rng(seed)

    def sample(size, scenario):
        x = rng.normal(size=(size, 3))
        if scenario == "covariate_shift":
            x[:, 2] += 1.5
        logits = 1.8*x[:, 0] - 1.3*x[:, 1]
        if scenario == "concept_shift":
            logits = -logits
        y = rng.binomial(1, expit(logits)).astype(float)
        return x,y

    x,y = sample(4000, "stable")
    model = LogisticRegression(random_state=seed).fit(x,y)

    def batch(scenario):
        x,y = sample(n, scenario)
        p = model.predict_proba(x)[:,1]
        if scenario == "missingness":
            x[rng.random(n)<.25, 0] = np.nan
        if scenario == "delayed_labels":
            y[rng.random(n)<.9] = np.nan
        return {**dict(zip(FEATURES,x.T)), "probability":p, "label":y}

    reference = batch("stable")
    return [monitor(reference,batch(s),FEATURES,"probability","label",
                    "synthetic-logistic-v1",s) for s in SCENARIOS]


def benchmark(seeds=range(10)):
    counts = {s: {"runs":0,"distribution_alert":0,"missingness_alert":0,
                  "performance_alert":0,"performance_comparable":0}
              for s in SCENARIOS}
    for seed in seeds:
        for report in run(seed):
            c = counts[report["batch_id"]]
            c["runs"] += 1
            for kind in ("distribution","missingness","performance"):
                c[kind+"_alert"] += int(any(a["type"]==kind for a in report["alerts"]))
            c["performance_comparable"] += int(report["performance"]["comparable"])
    return counts
