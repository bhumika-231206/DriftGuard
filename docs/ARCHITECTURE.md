# Architecture

```mermaid
flowchart LR
  A[Reference CSV] --> V[Contract validation]
  B[Current CSV] --> V
  V --> D[KS / BH / PSI]
  V --> Q[Missingness]
  V --> P[Delayed-label metrics]
  D --> R[Incident report]
  Q --> R
  P --> R
  R --> S[(Aggregate SQLite)]
  R --> J[Evidence JSON]
  S --> H[Offline HTML dashboard]
```

The CLI validates numeric inputs before analysis. Additional CSV columns are
ignored and never saved. The label column may be absent. Blank cells are
missing; invalid numerals, infinities, malformed rows and required-column
omissions fail the run rather than silently changing the denominator.

Evidence is serialized canonically with sorted keys and hashed using SHA-256.
SQLite uses a composite model/batch key: an identical report is idempotent;
different evidence under the same key is rejected. A revised batch with
late-arriving labels must receive a new batch ID. The hash identifies the
aggregate report, not the source file or individual observations.

Dashboard rendering embeds aggregate JSON, escapes script delimiters and uses
text-only DOM insertion for content. It is self-contained and works offline.
Never treat aggregates as anonymized by default; keep potentially sensitive
reports in ignored runtime directories, not public Git history.

The repository publishes synthetic example reports only. GitHub Actions tests
the code and regenerates the synthetic benchmark; it never needs private data,
secrets, a hosted database, or paid compute.
