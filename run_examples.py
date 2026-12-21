"""Run input.json and every examples/input*.json, saving outputs to examples/outputs/.

Usage (Windows):  py run_examples.py
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    inputs = [ROOT / "input.json"] + sorted((ROOT / "examples").glob("input*.json"))
    failed = []
    for path in inputs:
        output = ROOT / "examples" / "outputs" / f"{path.stem}_output.json"
        print(f"\n===== {path.name} =====", flush=True)
        code = subprocess.call(
            [sys.executable, str(ROOT / "main.py"), "--input", str(path), "--output", str(output)],
            cwd=ROOT,
        )
        if code != 0:
            failed.append(path.name)
    print("\nFailed:", ", ".join(failed) if failed else "none")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())