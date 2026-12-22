"""CLI: python3 -m agent.toolkit [--json | --summary | --markdown]"""
import json
import sys

from . import listing, summary
from .docs import markdown


def main(argv=None):
    args = argv if argv is not None else sys.argv[1:]
    if "--json" in args:
        print(json.dumps(listing(), indent=1))
    elif "--summary" in args:
        print(json.dumps(summary(), indent=1))
    elif "--markdown" in args:
        print(markdown(), end="")
    else:
        for t in listing():
            print(f"{t['name']:28} {t['family']:11} {t['risk']:8} "
                  f"{'approval' if t['approval'] else '-':8} {t['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
