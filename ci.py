"""The CPU-only CI job, also executable locally to reproduce its exit status."""
import argparse
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--report", type=Path, default=Path("gate_report.md"))
    args = parser.parse_args()
    print("CI: model-free checks", flush=True)
    checks = subprocess.run([sys.executable, "checks.py"], check=False)
    if checks.returncode:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text("# FAIL\n\nModel-free checks failed.\n", encoding="utf-8")
        return checks.returncode
    print("CI: regression gate", flush=True)
    gate = subprocess.run([sys.executable, "gate.py", str(args.base), str(args.candidate),
                           "--report", str(args.report)], check=False)
    print(f"CI exit code: {gate.returncode}", flush=True)
    return gate.returncode


if __name__ == "__main__":
    raise SystemExit(main())
