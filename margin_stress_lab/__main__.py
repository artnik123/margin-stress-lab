import argparse
import hashlib
import json
from pathlib import Path

from .engine import run
from .dashboard import write
from .paths import run_paths


def main():
    parser = argparse.ArgumentParser(prog="margin-stress-lab")
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--html", type=Path)
    args = parser.parse_args()
    try:
        if args.output and args.output.resolve() == args.input.resolve():
            parser.error("choose a different file for the report")
        raw = args.input.read_bytes()
        data = json.loads(raw)
        mode = data.get("mode", "classic")
        if args.html:
            if mode != "paths":
                parser.error("--html requires mode paths")
            if args.html.resolve() in {x.resolve() for x in (args.input, args.output) if x}:
                parser.error("HTML path must be distinct")
        report = {"classic": run, "paths": run_paths}[mode](data)
        report["input_sha256"] = hashlib.sha256(raw).hexdigest()
        result = json.dumps(report, indent=2, sort_keys=True, allow_nan=False)
        if args.html:
            write(report, args.html)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(result + "\n", encoding="utf-8")
        else:
            print(result)
    except (ValueError, ArithmeticError, OSError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
