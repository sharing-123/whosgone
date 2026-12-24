"""`whosgone` runs the demo. The package itself is used from Python."""
import argparse
import json


def main(argv=None):
    from . import __version__, demo
    parser = argparse.ArgumentParser(prog="whosgone", description="Watch a synthetic cohort lose its oldest members.")
    parser.add_argument("command", nargs="?", choices=["demo"], default="demo")
    parser.add_argument("--svg", metavar="FILE", help="also write the flow diagram")
    parser.add_argument("--json", metavar="FILE", help="also write the findings as JSON")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    w = demo.main()
    if args.svg:
        w.save(args.svg, labels={1: "Not enrolled", 2: "No walking test"}, title="People assessed")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as file:
            json.dump(w.to_dict(), file, indent=1)


if __name__ == "__main__":
    main()
