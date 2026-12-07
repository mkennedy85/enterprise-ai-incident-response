"""Command-line entry point for the semester-project MVP."""
import argparse
import json

parser = argparse.ArgumentParser(description="Evidence-grounded incident-response MVP")
parser.add_argument("command", choices=("dashboard", "evaluate"), help="run the web dashboard or evaluation")
args = parser.parse_args()

if args.command == "dashboard":
    from . import dashboard  # noqa: F401 - module starts the server
else:
    from .evaluate import run
    print(json.dumps({mode: run(mode) for mode in ("keyword", "single", "multi")}, indent=2))
