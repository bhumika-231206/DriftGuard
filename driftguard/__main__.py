"""Command line interface for offline monitoring."""
import argparse
import json
from pathlib import Path

from .demo import run, benchmark
from .monitor import Policy, monitor, read_csv
from .store import save, history
from .dashboard import render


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
    args = parser.parse_args()
    try:
        if args.command == "demo":
            reports = run()
            path = Path(args.out)
            write(path/"reports.json",reports)
            write(path/"benchmark.json",benchmark())
            render(reports,path/"dashboard.html")
        elif args.command == "monitor":
            fs = [f.strip() for f in args.features.split(",")]
            if not all(fs) or len(set(fs+[args.probability,args.label])) != len(fs)+2:
                raise ValueError("features, probability and label must be distinct nonempty names")
            required = fs+[args.probability]
            ref = read_csv(Path(args.reference),required,args.label)
            cur = read_csv(Path(args.current),required,args.label)
            policy = Policy(**json.loads(args.policy.read_text())) if args.policy else Policy()
            report = monitor(ref,cur,fs,args.probability,args.label,args.model_id,args.batch_id,policy)
            digest = save(args.db,report)
            write(Path(args.out)/"report.json",report)
            render(history(args.db),Path(args.out)/"dashboard.html")
            print(f"{report['status']}: {len(report['alerts'])} alerts; evidence SHA256 {digest}")
        else:
            render(history(args.db),Path(args.output))
    except (ValueError, OSError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
