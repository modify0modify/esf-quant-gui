"""One command:  python run_all.py   (add --refresh to force fresh data, --no-charts to skip PNGs)"""
import argparse
import sys
import pipeline


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--no-charts", action="store_true")
    args = ap.parse_args()
    try:
        res = pipeline.execute(refresh=args.refresh, no_charts=args.no_charts, log=print)
    except RuntimeError as e:
        sys.exit(str(e))
    pipeline.console_summary(res, log=print)


if __name__ == "__main__":
    main()