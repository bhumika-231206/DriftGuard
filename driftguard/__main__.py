"""Command line interface for offline monitoring."""
import argparse
import json
from pathlib import Path

from .demo import run, benchmark
from .monitor import Policy, monitor, read_csv
from .store import save, history
from .dashboard import render
from .advanced import advanced_report, incident_markdown
from .realdata import run_real


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo")
    demo.add_argument("--out", default="runtime")
    batch = sub.add_parser("monitor")
    for field in ("reference","current","features","model-id","batch-id"):
        batch.add_argument("--"+field, required=True)
    batch.add_argument("--probability", default="probability")
    batch.add_argument("--label", default="label")
    batch.add_argument("--policy", type=Path)
    batch.add_argument("--out", default="runtime")
    batch.add_argument("--db", default="runtime/history.sqlite")
    dashboard = sub.add_parser("dashboard")
    dashboard.add_argument("--db", default="runtime/history.sqlite")
    dashboard.add_argument("--output", default="runtime/dashboard.html")
    advanced = sub.add_parser("advanced", help="Run real-data validation and incident reports")
    advanced.add_argument("--out", default="runtime/advanced")
    advanced.add_argument("--draws", type=int, default=200)
    batch.add_argument("--advanced", action="store_true", help="Include bootstrap and triage")
    args = parser.parse_args()
    try:
        if args.command == "demo":
            reports = run()
            path = Path(args.out)
            write(path/"reports.json",reports)
            write(path/"benchmark.json",benchmark())
            render(reports,path/"dashboard.html")
        elif args.command == "advanced":
            path = Path(args.out)
            datasets = run_real(draws=args.draws)
            write(path/"realdata.json",datasets)
            reports = [r for d in datasets for r in d["cases"]]
            render(reports,path/"dashboard.html")
            for r in reports:
                (path/f"{r['model_id']}-{r['batch_id']}.md").write_text(incident_markdown(r),encoding="utf-8")
        elif args.command == "monitor":
            fs = [f.strip() for f in args.features.split(",")]
            if not all(fs) or len(set(fs+[args.probability,args.label])) != len(fs)+2:
                raise ValueError("features, probability and label must be distinct nonempty names")
            required = fs+[args.probability]
            ref = read_csv(Path(args.reference),required,args.label)
            cur = read_csv(Path(args.current),required,args.label)
            policy = Policy(**json.loads(args.policy.read_text())) if args.policy else Policy()
            evaluate = advanced_report if args.advanced else monitor
            report = evaluate(ref,cur,fs,args.probability,args.label,args.model_id,args.batch_id,policy)
            digest = save(args.db,report)
            write(Path(args.out)/"report.json",report)
            if args.advanced:
                (Path(args.out)/"incident.md").write_text(incident_markdown(report),encoding="utf-8")
            render(history(args.db),Path(args.out)/"dashboard.html")
            print(f"{report['status']}: {len(report['alerts'])} alerts; evidence SHA256 {digest}")
        else:
            render(history(args.db),Path(args.output))
    except (ValueError, OSError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
