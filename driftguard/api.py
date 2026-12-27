"""Local FastAPI service; callers supply explicit reference/current telemetry."""
import json
import os
import sqlite3
from pathlib import Path
from typing import Annotated

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field

from .advanced import advanced_report, incident_markdown
from .dashboard import TEMPLATE
from .monitor import Policy
from .store import history, save

Name = Annotated[str, Field(min_length=1,max_length=80,pattern=r"^[A-Za-z0-9_.-]+$")]
Numeric = Annotated[float,Field(allow_inf_nan=False)]
Column = Annotated[list[Numeric|None],Field(min_length=1,max_length=10000)]
Group = Annotated[str,Field(min_length=1,max_length=80)]


class BatchRequest(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    model_id: Name
    batch_id: Name
    features: Annotated[list[Name],Field(min_length=1,max_length=30)]
    probability: Name="probability"
    label: Name="label"
    reference: Annotated[dict[Name,Column],Field(min_length=1,max_length=32)]
    current: Annotated[dict[Name,Column],Field(min_length=1,max_length=32)]
    reference_groups: Annotated[list[Group],Field(max_length=10000)]|None=None
    current_groups: Annotated[list[Group],Field(max_length=10000)]|None=None
    bootstrap_draws: Annotated[int,Field(ge=50,le=500)]=200


def create_app(db_path=None):
    db=Path(db_path or os.environ.get("DRIFTGUARD_DB","runtime/history.sqlite"))
    app=FastAPI(title="DriftGuard local monitoring API",version="0.2.0")
    def reports():
        if not db.exists():
            return []
        try:
            return history(db)
        except sqlite3.OperationalError as exc:
            # An empty database can exist during the first request.
            if "no such table" in str(exc):
                return []
            raise HTTPException(503,"Evidence store unavailable") from exc

    @app.get("/health")
    def health():
        return {"status":"ok","version":"0.2.0"}

    @app.post("/v1/reports",status_code=201)
    def create(request:BatchRequest):
        allowed=set(request.features+[request.probability,request.label])
        if (set(request.reference)-allowed or set(request.current)-allowed):
            raise HTTPException(422,"Undeclared columns are not accepted")
        if (request.reference_groups is None)!=(request.current_groups is None):
            raise HTTPException(422,"Provide both group arrays or neither")
        groups=None if request.reference_groups is None else (request.reference_groups,request.current_groups)
        try:
            r=advanced_report(
                {k:np.asarray(v,dtype=float) for k,v in request.reference.items()},
                {k:np.asarray(v,dtype=float) for k,v in request.current.items()},
                request.features,request.probability,request.label,request.model_id,
                request.batch_id,Policy(),groups,request.bootstrap_draws)
        except (ValueError,KeyError,TypeError) as exc:
            raise HTTPException(422,str(exc)) from exc
        try:
            digest=save(db,r)
        except ValueError as exc:
            raise HTTPException(409,str(exc)) from exc
        except sqlite3.Error as exc:
            raise HTTPException(503,"Evidence store unavailable") from exc
        return {"digest":digest,"report":r}

    @app.get("/v1/reports")
    def list_reports():
        return [{"model_id":r["model_id"],"batch_id":r["batch_id"],"status":r["status"]}
                for r in reports()]

    @app.get("/v1/reports/{model_id}/{batch_id}")
    def retrieve(model_id:Name,batch_id:Name):
        for r in reports():
            if r["model_id"]==model_id and r["batch_id"]==batch_id:
                return r
        raise HTTPException(404,"Report not found")

    @app.get("/v1/reports/{model_id}/{batch_id}/incident",response_class=PlainTextResponse)
    def incident(model_id:Name,batch_id:Name):
        r=retrieve(model_id,batch_id)
        if "triage" not in r:
            raise HTTPException(409,"Advanced evidence not available for this legacy report")
        return incident_markdown(r)

    @app.get("/dashboard",response_class=HTMLResponse)
    def dashboard():
        data=json.dumps(reports(),allow_nan=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
        return TEMPLATE.replace("__DATA__",data)

    return app


app=create_app()
