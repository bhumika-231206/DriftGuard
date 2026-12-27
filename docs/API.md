# Local API quickstart

Install requirements and start the loopback service:

```bash
python -m pip install -r requirements.txt
python -m uvicorn driftguard.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for the typed OpenAPI interface.
Save the following as a local script and run it in the same environment.

```python
import numpy as np
import httpx

rng = np.random.default_rng(42)
def batch(shift):
    x = rng.normal(shift, 1, 300)
    p = 1 / (1 + np.exp(-x))
    y = rng.binomial(1, p)
    return {"signal": x.tolist(), "probability": p.tolist(), "label": y.tolist()}

ref, cur = batch(0), batch(1)
payload = {
    "model_id": "demo-v1", "batch_id": "batch-001",
    "features": ["signal"], "reference": ref, "current": cur,
    "reference_groups": ["upper" if x > 0 else "lower" for x in ref["signal"]],
    "current_groups": ["upper" if x > 0 else "lower" for x in cur["signal"]]
}
response = httpx.post("http://127.0.0.1:8000/v1/reports", json=payload, timeout=60)
response.raise_for_status()
print(response.json()["digest"])
```

The example uses synthetic data. Open /dashboard for comparison and triage;
retrieve /v1/reports/demo-v1/batch-001/incident for Markdown. Identical requests
are idempotent; changed data under an existing batch key returns HTTP 409.
A revised batch with late labels needs a new batch ID.

Container (optional; bind only to loopback):

```bash
docker build -t driftguard:0.2.0 .
docker volume create driftguard-data
docker run --rm -p 127.0.0.1:8000:8000 -v driftguard-data:/data driftguard:0.2.0
```

No external network API is required to run monitoring. Do not expose the
unauthenticated prototype publicly.
