# Author: Rajib Dash
"""Runs every check and saves its output in ``docs/results/``.

These text files are the evidence behind the numbers in the documentation. The
``results/`` folder is different: it is for large files of training runs and not in git.

The checks of the neural networks need PyTorch and trained models, so they run only with
the argument ``networks``.
"""

import argparse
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
    **{f"baseline_{speed}mps": ["check_baseline.py", speed] for speed in ("3", "30", "100")},
    **{f"baseline_{speed}mps_no_phase_noise": ["check_baseline.py", speed, "--no-phase-noise"]
       for speed in ("3", "30", "100")},
}
NETWORK_RUNS = {
    "standard_choice_slow": ["check_standard_choice.py", "--speeds", "0", "3"],
    "standard_choice_fast": ["check_standard_choice.py", "--speeds", "30", "60", "100"],
    **{f"waveform_rate_{split}_{sinr}db":
       ["evaluate_waveforms.py", "rate", "--split", split, "--sinr", sinr, "--devices", devices]
       for split, devices in (("training", "30"), ("held_out", "150"),
                              ("unseen_profiles", "30"))
       for sinr in ("5", "15", "25")},
    **{f"waveform_coded_{speed}mps": ["evaluate_waveforms.py", "coded", "--speeds", speed,
                                      "--devices", "400"] for speed in ("3", "30", "100")},
    **{f"waveform_low_sinr_rate_{sinr}db": [
        "evaluate_waveforms.py", "rate", "--models", "results/models_low_sinr", "--sinr", sinr,
        "--devices", "30"] for sinr in ("0", "5")},
    "waveform_signal": ["evaluate_waveforms.py", "signal"],
    "waveform_radio": ["evaluate_waveforms.py", "radio", "--devices", "100"],
    "waveform_robustness_channel": [
        "evaluate_waveforms.py", "robustness", "--devices", "200", "--cases", "normal",
        "between_grid_points", "below_trained_sinr", "above_trained_speed",
        "echoes_beyond_cp", "strong_interference", "frequency_error_left"],
    "waveform_robustness_knowledge": [
        "evaluate_waveforms.py", "robustness", "--devices", "200", "--cases",
        "speed_unknown_too_low", "speed_unknown_too_high", "delay_unknown", "sinr_unknown",
        "more_phase_noise", "weaker_amplifier", "one_resource_block"],
    "waveform_robustness_bandwidth": ["evaluate_waveforms.py", "robustness", "--devices",
                                      "60", "--cases", "full_bandwidth"],
    "waveform_calibration": ["evaluate_waveforms.py", "calibration", "--devices", "100"],
}


def run(name):
    """Run one check and save what it prints. Returns whether it succeeded."""
    script, *arguments = {**RUNS, **NETWORK_RUNS}[name]
    result = subprocess.run([sys.executable, ROOT / "scripts" / script, *arguments],
                            capture_output=True, text=True)
    command = " ".join(["python", f"scripts/{script}", *arguments])
    (OUTPUT / f"{name}.txt").write_text(f"$ {command}\n\n{result.stdout}{result.stderr}")
    print(f"{'ok    ' if result.returncode == 0 else 'FAILED'} {name}", flush=True)
    return result.returncode == 0


def main():
    """Run all checks, four at a time. The exit code is 0 only if all succeed."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", nargs="?", choices=("standard", "networks"),
                        default="standard")
    runs = NETWORK_RUNS if parser.parse_args().group == "networks" else RUNS
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        return 0 if all(list(pool.map(run, runs))) else 1


if __name__ == "__main__":
    sys.exit(main())
