"""Uncertainty, subgroup audits, model comparison and incident triage."""
import html
from collections import Counter

import numpy as np
from sklearn.metrics import roc_auc_score

from .monitor import Policy, clean, monitor


def _pairs(data, probability, label):
    p = np.asarray(data[probability], dtype=float)
    y = np.asarray(data.get(label, np.full(len(p), np.nan)), dtype=float)
    valid = np.isfinite(y) & np.isfinite(p)
    return y[valid], p[valid]


def _metrics(y, p, threshold):
    positive, negative = y == 1, y == 0
    predicted = p >= threshold
    return {
        "auc": roc_auc_score(y, p) if positive.any() and negative.any() else None,
        "brier": float(np.mean((p-y)**2)),
        "selection_rate": float(predicted.mean()),
        "tpr": float(predicted[positive].mean()) if positive.any() else None,
        "fpr": float(predicted[negative].mean()) if negative.any() else None,
    }


def _interval(values):
    low, high = np.quantile(values, [.025, .975])
    return {"lower": float(low), "upper": float(high)}


def uncertainty(reference, current, probability, label, report, draws=200, seed=42):
    """Independent stratified bootstrap for two disjoint batches."""
    if not 50 <= draws <= 2000:
        raise ValueError("bootstrap draws must be 50–2000")
    base = {"method": "independent class-stratified percentile bootstrap",
            "confidence": .95, "draws": draws, "seed": seed}
    if not report["performance"]["comparable"]:
        return {**base, "status": "insufficient", "auc_drop": None, "brier_increase": None}
    y0,p0 = _pairs(reference,probability,label)
    y1,p1 = _pairs(current,probability,label)
    # Tiny class strata do not support meaningful uncertainty estimates.
    if min(np.sum(y0==0),np.sum(y0==1),np.sum(y1==0),np.sum(y1==1)) < 5:
        return {**base, "status": "insufficient_class_support", "auc_drop": None, "brier_increase": None}
    rng = np.random.default_rng(seed)
    strata = [[np.flatnonzero(y==c) for c in (0,1)] for y in (y0,y1)]
    auc, brier = [], []
    for _ in range(draws):
        i,j = [np.concatenate([rng.choice(s, size=len(s), replace=True) for s in group])
               for group in strata]
        auc.append(roc_auc_score(y0[i],p0[i])-roc_auc_score(y1[j],p1[j]))
        brier.append(np.mean((p1[j]-y1[j])**2)-np.mean((p0[i]-y0[i])**2))
    return clean({**base, "status": "estimated", "auc_drop": _interval(auc),
                  "brier_increase": _interval(brier)})


def _groups(values, expected):
    values = np.asarray(values, dtype=object)
    if values.ndim != 1 or len(values) != expected:
        raise ValueError("group column must align with batch rows")
    if any(not isinstance(v,str) or not v.strip() or len(v)>80 for v in values):
        raise ValueError("group values must be nonempty strings of at most 80 characters")
    return values


def subgroup_audit(reference,current,ref_groups,cur_groups,features,probability,label,
                   policy=Policy(),min_group=30):
    """Descriptive subgroup monitoring with explicit small-group suppression."""
    if min_group < 20:
        raise ValueError("min_group must be >= 20")
    g0 = _groups(ref_groups,len(reference[probability]))
    g1 = _groups(cur_groups,len(current[probability]))
    counts0,counts1 = Counter(g0),Counter(g1)
    names = sorted(set(counts0)|set(counts1))
    if len(names)>30:
        raise ValueError("at most 30 groups")
    rows = []
    for name in names:
        a,b = g0==name,g1==name
        # Suppress even the exact count of small cells; group name remains visible.
        row = {"group":name,"reference_n":int(a.sum()) if a.sum()>=min_group else None,
               "current_n":int(b.sum()) if b.sum()>=min_group else None}
        if min(a.sum(),b.sum())<min_group:
            rows.append({**row,"status":"suppressed"}); continue
        ref = {k:np.asarray(v)[a] for k,v in reference.items()}
        cur = {k:np.asarray(v)[b] for k,v in current.items()}
        row["share_delta"] = b.mean()-a.mean()
        y,p = _pairs(cur,probability,label)
        row["coverage"] = len(y)/b.sum()
        row["metrics"] = None
        if len(y)>=min_group and row["coverage"]>=policy.min_label_coverage:
            # Rate estimates require minimum support in each outcome class.
            m = _metrics(y,p,policy.threshold)
            if min(np.sum(y==0),np.sum(y==1))<10:
                m.update(auc=None,tpr=None,fpr=None)
            row["metrics"] = m
        detail = monitor(ref,cur,features,probability,label,"subgroup",name,policy)
        row["drift_features"] = [r["feature"] for r in detail["distributions"]
                                 if r["drift"]=="alert"]
        row["status"] = "evaluated" if row["metrics"] is not None else "limited"
        rows.append(row)
    gaps = {}
    for metric in ("selection_rate","tpr","fpr","auc","brier"):
        vals = [r["metrics"][metric] for r in rows
                if r.get("metrics") and r["metrics"][metric] is not None]
        gaps[metric] = max(vals)-min(vals) if len(vals)>=2 else None
    return clean({"groups":rows,"current_max_minus_min":gaps,"min_group":min_group,
                  "scope":"descriptive; not a fairness certification; within-group BH only"})


def compare_models(reference,current,features,models,label,policy=Policy()):
    """Compare on the identical complete-case cohort for all supplied models."""
    if not 2 <= len(models) <= 10 or len(set(models.values()))!=len(models):
        raise ValueError("provide 2–10 distinct model probability columns")
    rows = []
    def cohort(data):
        if label not in data:
            raise ValueError("comparison requires labels in both batches")
        y = np.asarray(data[label])
        valid = np.isfinite(y)
        if np.any(valid & ~np.isin(y,[0,1])):
            raise ValueError("invalid labels")
        for col in models.values():
            p = np.asarray(data[col])
            if len(p)!=len(y) or np.any(np.isinf(p)) or np.any(np.isfinite(p)&((p<0)|(p>1))):
                raise ValueError("invalid or misaligned model probability")
            valid &= np.isfinite(p)
        return {k:np.asarray(v)[valid] for k,v in data.items()},int(valid.sum()),len(y)
    a,n0,t0=cohort(reference)
    b,n1,t1=cohort(current)
    if min(n0,n1)<policy.min_samples or min(n0/t0,n1/t1)<policy.min_label_coverage:
        return {"status":"limited","reference_n":n0,"current_n":n1,
                "reference_total":t0,"current_total":t1,"models":[]}
    for name,col in sorted(models.items()):
        data0={k:a[k] for k in features+[col,label]}
        data1={k:b[k] for k in features+[col,label]}
        r=monitor(data0,data1,features,col,label,name,"comparison",policy)
        rows.append({"model":name,"reference":r["performance"]["reference"],
                     "current":r["performance"]["current"],
                     "auc_drop":r["performance"]["auc_drop"],"status":r["status"]})
    return {"status":"evaluated" if all(r["current"]["auc"] is not None and
                 r["reference"]["auc"] is not None for r in rows) else "limited",
            "reference_n":n0,"current_n":n1,"reference_total":t0,"current_total":t1,
            "models":rows,"scope":"same complete-case cohorts; no superiority inference"}


def triage(report):
    """Rank directly observed signals, not causes; suggest next diagnostic steps."""
    findings=[]
    for r in report["distributions"]:
        if r["missing_alert"]:
            findings.append({"signal":"telemetry_quality","subject":r["feature"],
                "severity":r["missing_delta"],"evidence":"missing fraction increased",
                "next_step":"Check schema, collection and missingness by source."})
        if r["drift"]=="alert":
            findings.append({"signal":"prediction_shift" if r["kind"]=="prediction" else "feature_shift",
                "subject":r["feature"],"severity":r["ks"],"evidence":"KS effect and adjusted p-value exceed policy criteria",
                "next_step":"Check collection changes, population mix and feature transformations."})
    p=report["performance"]
    if not p["comparable"]:
        findings.append({"signal":"label_coverage","subject":"outcomes","severity":None,
            "evidence":"Comparable labeled evaluation unavailable",
            "next_step":"Wait for outcomes; check label sampling and class coverage."})
    elif p["degradation"]:
        findings.append({"signal":"performance_degradation","subject":"outcomes",
            "severity":max(p["auc_drop"],p["brier_increase"]),
            "evidence":"Observed labeled metric degradation",
            "next_step":"Audit label definitions, subgroup metrics and calibration; investigate conditional shift."})
    order={"performance_degradation":0,"telemetry_quality":1,"prediction_shift":2,"feature_shift":3,"label_coverage":4}
    findings.sort(key=lambda r:(order[r["signal"]],-(r["severity"] or 0),r["subject"]))
    return {"findings":findings,"scope":"rule-based triage, not causal attribution"}


def advanced_report(reference,current,features,probability,label,model_id,batch_id,
                    policy=Policy(),groups=None,draws=200,seed=42):
    report=monitor(reference,current,features,probability,label,model_id,batch_id,policy)
    report["schema_version"]=2
    report["uncertainty"]=uncertainty(reference,current,probability,label,report,draws,seed)
    report["triage"]=triage(report)
    if groups is not None:
        report["subgroups"]=subgroup_audit(reference,current,*groups,features,probability,label,policy)
    return report


def incident_markdown(report):
    """Generate a local, human-readable incident summary; escape markup."""
    def esc(s):
        return html.escape(str(s)).replace("\n"," ").replace("\r"," ").replace("|","&#124;").replace("[","&#91;").replace("]","&#93;")
    lines=["# DriftGuard incident report","",f"Model: {esc(report['model_id'])}",
           f"Batch: {esc(report['batch_id'])}",f"Status: **{esc(report['status'])}**","",
           "## Observed signals",""]
    for f in report["triage"]["findings"]:
        lines.append(f"- **{esc(f['signal'])}** — {esc(f['subject'])}: {esc(f['evidence'])}. {esc(f['next_step'])}")
    if not report["triage"]["findings"]:
        lines.append("- No threshold alerts; this does not establish safety.")
    lines+=["","## Uncertainty","",f"Bootstrap status: {report['uncertainty']['status']}."]
    for key in ("auc_drop","brier_increase"):
        ci=report["uncertainty"][key]
        if ci is not None:
            lines.append(f"- {key}: 95% interval [{ci['lower']:.4f}, {ci['upper']:.4f}]")
    if "subgroups" in report:
        lines+=["","## Subgroup audit","",f"Audited {len(report['subgroups']['groups'])} supplied groups; small cells suppressed."]
    lines+=["","Interpretation: observational signals only. No causal diagnosis or automatic retraining.",""]
    return "\n".join(lines)
