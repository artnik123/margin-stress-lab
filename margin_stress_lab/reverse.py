import argparse
import json
from pathlib import Path

from .engine import run


def first_shortfall(data, symbol, direction, step_bp, limit_bp):
    if direction not in (-1, 1) or not 0 < step_bp <= limit_bp < 10000:
        raise ValueError("expected direction +/-1 and 0 < step <= limit < 10000")
    for size in range(0, limit_bp + 1, step_bp):
        shock = {"price": {symbol: direction * size / 10000}}
        report = run(dict(data, scenarios={"probe": shock}))["scenarios"]["probe"]
        if report["funding"] > 0:
            return dict(move_bp=direction * size, funding=report["funding"],
                        accounts=[k for k, v in report["accounts"].items() if v["shortfall_base"]])
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("symbol")
    parser.add_argument("--step", type=int, default=10)
    parser.add_argument("--limit", type=int, default=5000)
    args = parser.parse_args()
    data = json.loads(args.input.read_bytes())
    result = {key: first_shortfall(data, args.symbol, sign, args.step, args.limit)
              for key, sign in (("down", -1), ("up", 1))}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
