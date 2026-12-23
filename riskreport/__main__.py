"""Command line: ``python -m riskreport`` downloads the data, checks it and writes the report."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from .data import DataError, fetch, load, save
from .portfolio import load_config
from .report import build, write_site

ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="riskreport", description=__doc__)
    parser.add_argument("--offline", action="store_true", help="use the stored data instead of downloading")
    parser.add_argument("--save-snapshot", action="store_true", help="store the downloaded data in the repository")
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "portfolio.json")
    parser.add_argument("--snapshot", type=Path, default=ROOT / "data" / "ecb_market_data.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "site")
    args = parser.parse_args(argv)

    try:
        stored = load(args.snapshot) if args.snapshot.exists() else None
        if args.offline:
            if stored is None:
                raise DataError(f"No stored data at {args.snapshot}")
            data, previous = stored, None
            today = data.index[-1] + pd.Timedelta(days=1)
        else:
            data, previous, today = fetch(), stored, pd.Timestamp.now(tz="UTC").tz_localize(None)
        report = build(data, load_config(args.config), today, previous)
        write_site(report, data, ROOT / "site_template", args.out)
        if args.save_snapshot and not args.offline:
            save(data, args.snapshot)
    except DataError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    print(f"Report as of {report['asof']} written to {args.out}")
    for check in report["checks"]:
        print(f"  [{check['status']:>4}] {check['en']}")
    for sentence in report["commentary"]["en"]:
        print(f"  {sentence}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
