# Author: Rajib Dash
"""Ideal capacity (Shannon limit) for the main trade-offs of the adaptive waveform.

These are upper bounds for one antenna and a flat channel, not simulated throughput.
"""

import math
from pathlib import Path

import yaml

from adaptive_waveform.config import load_config

CONFIGS = Path(__file__).parents[1] / "configs"
SINR_POINTS_DB = (-10, -5, 0, 5, 10, 20)
# DM-RS symbols in one slot, see "Frame structure" in docs/04-layer-1-chain.md
BASELINE_PILOT_SYMBOLS = 2
NARROW_RESOURCE_BLOCKS = 5
SUBCARRIERS_PER_BLOCK = 12
CELL_LOADS = (0.1, 0.3, 0.6, 0.9)


def bits(sinr_db):
    """Ideal bits per symbol on one subcarrier."""
    return math.log2(1 + 10 ** (sinr_db / 10))


def allowed_loss_db(sinr_db, gain):
    """SINR that may be lost before a resource saving of this factor is used up."""
    return sinr_db - 10 * math.log10(2 ** (bits(sinr_db) / gain) - 1)


def relative_delay(load, gain=1.0):
    """Average time in a simple queue (M/M/1), relative to an empty cell with the baseline."""
    return 1 / (gain - load)


def print_row(label, values):
    """Print one row of a Markdown table."""
    print(f"| {label} | " + " | ".join(values) + " |")


def main():
    """Print the value of saved resources, power, bandwidth and load."""
    config = load_config(CONFIGS)
    system = config.system
    budget = yaml.safe_load((CONFIGS / "link_budget.yaml").read_text())
    symbols, points = system.num_ofdm_symbols, SINR_POINTS_DB
    data_symbols = symbols - BASELINE_PILOT_SYMBOLS
    slot_s = system.slot_samples / system.sample_rate_hz

    print_row("SINR (dB)", [str(x) for x in points])
    rate = system.num_subcarriers * data_symbols / slot_s / 1e6
    print_row("Baseline in an uplink slot (Mbit/s)", [f"{rate * bits(x):.1f}" for x in points])

    # Factor by which the useful resources grow
    cp_gain = system.slot_samples / (symbols * system.fft_size)
    savings = {
        "one pilot symbol": (symbols - 1) / data_symbols,
        "no pilots": symbols / data_symbols,
        "no pilots and no CP": symbols / data_symbols * cp_gain,
    }
    for name, gain in savings.items():
        print_row(f"{name}: +{100 * (gain - 1):.1f}%, allowed SINR loss (dB)",
                  [f"{allowed_loss_db(x, gain):.1f}" for x in points])

    reduction = budget["max_power_reduction_db"]
    power_db = reduction["CP-OFDM"] - reduction["DFT-s-OFDM"]
    print_row(f"{power_db:.0f} dB more power",
              [f"+{100 * (bits(x + power_db) / bits(x) - 1):.0f}%" for x in points])

    blocks = system.num_subcarriers // SUBCARRIERS_PER_BLOCK
    # The same power on fewer blocks raises the SINR by 1 / share
    share = NARROW_RESOURCE_BLOCKS / blocks
    print_row(f"{NARROW_RESOURCE_BLOCKS} of {blocks} blocks, same total power",
              [f"{100 * (share * bits(x - 10 * math.log10(share)) / bits(x) - 1):.0f}%"
               for x in points])

    # The configured interference level is taken as the value at full neighbour load.
    inr = 10 ** (config.channel.interference.inr_db / 10)
    gain = savings["no pilots"]
    print()
    print_row("Load", [f"{100 * load:.0f}%" for load in CELL_LOADS])
    print_row("Noise rise from neighbours with this load (dB)",
              [f"{10 * math.log10(1 + load * inr):.1f}" for load in CELL_LOADS])
    print_row("Load of the own cell without pilots",
              [f"{100 * load / gain:.0f}%" for load in CELL_LOADS])
    print_row("Delay, baseline", [f"{relative_delay(load):.1f}" for load in CELL_LOADS])
    print_row("Delay, no pilots", [f"{relative_delay(load, gain):.1f}" for load in CELL_LOADS])


if __name__ == "__main__":
    main()
