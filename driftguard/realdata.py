"""Offline real-data validation with held-out batches and controlled perturbations."""
import numpy as np
from sklearn.datasets import load_breast_cancer, load_digits
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier

from .advanced import advanced_report, compare_models
from .monitor import Policy


def run_real(seed=42,draws=200):
    results=[]
    for name, loader in [("breast_cancer",load_breast_cancer),("digits",load_digits)]:
        dataset=loader()
        X,y=dataset.data,dataset.target
        if name=="digits":
            y=(y>=5).astype(int)
        # Inspect three actual numeric telemetry features with nonconstant values.
        idx=[0,1,2] if name=="breast_cancer" else [10,20,42]
        features=[f"feature_{i}" for i in idx]
        train,held=train_test_split(np.arange(len(y)),test_size=.5,random_state=seed,stratify=y)
        ref,cur=train_test_split(held,test_size=.5,random_state=seed+1,stratify=y[held])
        logistic=make_pipeline(StandardScaler(),LogisticRegression(max_iter=2000,random_state=seed))
        forest=RandomForestClassifier(n_estimators=100,random_state=seed,n_jobs=1)
        for model in (logistic,forest):
            model.fit(X[train],y[train])
        cut=np.median(X[train,idx[0]])
        def batch(indices, scenario):
            x=X[indices].copy()
            labels=y[indices].astype(float)
            if scenario=="input_shift":
                x[:,idx[0]]+=2*np.std(X[train,idx[0]])
            p=logistic.predict_proba(x)[:,1]
            q=forest.predict_proba(x)[:,1]
            if scenario=="label_flip":
                labels=1-labels
            if scenario=="delayed_labels":
                labels[::2]=np.nan
            return ({**{f:x[:,i] for f,i in zip(features,idx)},"p":p,"forest":q,"label":labels},
                    np.where(x[:,idx[0]]>cut,"above_train_median","at_or_below_train_median"))
        reference,g0=batch(ref,"stable")
        policy=Policy(min_samples=50)
        cases=[]
        for scenario in ("stable","input_shift","label_flip","delayed_labels"):
            current,g1=batch(cur,scenario)
            r=advanced_report(reference,current,features,"p","label",name,scenario,policy,
                              groups=(g0,g1),draws=draws,seed=seed)
            cases.append(r)
        current,_=batch(cur,"stable")
        comparison=compare_models(reference,current,features,{"logistic":"p","random_forest":"forest"},"label",policy)
        cases[0]["model_comparison"] = comparison
        results.append({"dataset":name,"total":len(y),"train":len(train),"reference":len(ref),
                        "current":len(cur),"seed":seed,"features":features,
                        "cases":cases,"model_comparison":comparison})
    return results
