# Independent maintenance

All commands run from the repository root on a CPU with Python 3.12. Use a
fresh virtual environment; Windows PowerShell activation is
`.venv\Scripts\Activate.ps1`, and on macOS/Linux use `source .venv/bin/activate`.

```sh
python -m venv .venv
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip check
python -m unittest discover -s tests -v
python -m driftguard demo --out runtime/reproduction
python -m driftguard advanced --out runtime/advanced
python tests/reproduce_advanced.py
```

Activate the environment after creating it and before installing. Compare the
synthetic benchmark in `runtime/reproduction/benchmark.json` with
`examples/benchmark.json`; CI checks parsed JSON equality. The advanced checker
compares generated evidence against the committed example. For dashboards,
run `python tests/browser_smoke.py` with headless Chrome installed. CI also builds
and tests the Docker image; Docker is optional for local Python checks.

## Responding to failures

- Open the failed job under GitHub Actions, locate the first failing step and
  reproduce that step locally. A run that never started is not evidence of a
  test failure; inspect the run status before editing code.
- For dependency PRs, read the upstream release notes and run the checks above.
  Do not silently rewrite frozen evidence to make a result pass. Document any
  legitimate change to the protocol, reason, and resulting metrics.
- Re-run the workflow after a transient runner failure; do not repeatedly
  re-run deterministic failures without addressing the cause.
- Publish a release only after checks pass and the desired version matches
  `driftguard.__version__`. Dispatch the Versioned release workflow on main
  with that version prefixed by `v`. It refuses to overwrite an existing release.
- Public hosted runner jobs are guarded against private-repository execution.
  If the repository becomes private, run the checks locally instead. Keep
  paid runners, external monitoring, registries and automatic merges disabled.

## Data safety

Only controlled example evidence belongs in the public repository. Never commit
real prediction inputs, local SQLite monitoring history, credentials, or customer
reports. The API has no authentication and is intended for loopback use only.
Review the staged diff before publishing; keep real monitoring inputs and
outputs in local ignored directories.
