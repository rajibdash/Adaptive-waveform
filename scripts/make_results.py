# Author: Rajib Dash
"""Runs every check and saves its output in ``docs/results/``.

These text files are the evidence behind the numbers in the documentation. The
``results/`` folder is different: it is for large files of training runs and not in git.
"""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parents[1]
OUTPUT = ROOT / "docs" / "results"
# File name without ending -> script and arguments. Slow checks are split, so that the
# parts run at the same time.
RUNS = {
    "sounding_100mps": ["check_sounding.py", "100"],
    "sounding_60mps": ["check_sounding.py", "60"],
    "sounding_30mps": ["check_sounding.py", "30"],
    "sounding_3mps": ["check_sounding.py", "3"],
    "channel_spreads": ["check_channel.py", "spreads"],
    "channel_sinr": ["check_channel.py", "sinr"],
    "channel_profiles": ["check_channel.py", "profiles"],
    "blockage": ["check_blockage.py"],
    "adaptation_need": ["check_adaptation_need.py"],
    "poor_channel": ["check_poor_channel.py"],
    "papr": ["check_papr_precoding.py"],
    "link_budget": ["link_budget.py"],
    "capacity_tradeoff": ["capacity_tradeoff.py"],
    "traffic_gain": ["traffic_gain.py"],
    "link_theory": ["check_standard_link.py", "theory"],
    "link_qpsk": ["check_standard_link.py", "qpsk"],
    "link_16qam": ["check_standard_link.py", "16qam"],
    "link_64qam": ["check_standard_link.py", "64qam"],
    "link_dft_s_ofdm": ["check_standard_link.py", "dft_s_ofdm"],
}


def run(name):
    """Run one check and save what it prints. Returns whether it succeeded."""
    script, *arguments = RUNS[name]
    result = subprocess.run([sys.executable, ROOT / "scripts" / script, *arguments],
                            capture_output=True, text=True)
    command = " ".join(["python", f"scripts/{script}", *arguments])
    (OUTPUT / f"{name}.txt").write_text(f"$ {command}\n\n{result.stdout}{result.stderr}")
    print(f"{'ok    ' if result.returncode == 0 else 'FAILED'} {name}", flush=True)
    return result.returncode == 0


def main():
    """Run all checks, four at a time. The exit code is 0 only if all succeed."""
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        return 0 if all(list(pool.map(run, RUNS))) else 1


if __name__ == "__main__":
    sys.exit(main())
