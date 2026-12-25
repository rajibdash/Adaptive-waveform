# Author: Rajib Dash
"""How well can the context of ONE device be measured from its sounding signal (SRS)?

``check_channel.py`` averages over many devices and uses 14 known symbols. A real base
station sees one device, and in the proposed TDD pattern only the 4 uplink symbols at
the end of the special slot are free for SRS, once every 5 ms. This script follows
single devices over time and averages 1, 4 or 20 of these measurements.

Usage: check_sounding.py [speed in m/s ...]
"""

import sys
from pathlib import Path

import numpy as np

from adaptive_waveform.channel.uplink import Condition, transmit_uplink
from adaptive_waveform.config import load_config
from adaptive_waveform.context import estimate_context
from adaptive_waveform.phy.ofdm import demodulate, modulate, random_qpsk

DEVICES = 50
SINR_DB, DELAY_NS = 20.0, 100
FIRST_SYMBOL, COMB = 10, 2       # SRS in symbols 10 to 13, on every second subcarrier
AVERAGED = (1, 4, 20)            # Number of measurements


def main():
    """Print the median and the middle 80% of the devices."""
    config = load_config(Path(__file__).parents[1] / "configs")
    system = config.system
    interval_s = config.channel.blockage.measurement_interval_ms * 1e-3
    symbol_s = system.symbol_samples / system.sample_rate_hz
    speeds = [float(x) for x in sys.argv[1:]] or config.channel.speed_mps
    shape = (DEVICES, system.num_ofdm_symbols, system.num_subcarriers)
    print(f"{DEVICES} devices, {DELAY_NS} ns, {SINR_DB:.0f} dB SINR. Median (10% to 90%)")
    for speed in speeds:
        rng = np.random.default_rng([31, int(speed)])
        output, measured = None, []
        for number in range(max(AVERAGED)):
            symbols = random_qpsk(rng, shape)
            output = transmit_uplink(rng, modulate(symbols, system),
                                     Condition(speed, DELAY_NS, SINR_DB), config,
                                     previous=output, start_s=number * interval_s)
            estimate = demodulate(output.received, system) * symbols.conj()
            measured.append(estimate[:, FIRST_SYMBOL:, ::COMB])
        measured = np.stack(measured, axis=1)  # (devices, measurements, symbols, subcarriers)
        lines = [f"{speed:.0f} m/s, true Doppler {system.max_doppler_hz(speed):.0f} Hz"]
        for count in AVERAGED:
            results = [estimate_context(device[:count], COMB * system.subcarrier_spacing_hz,
                                        symbol_s) for device in measured]
            doppler = np.nanpercentile([c.max_doppler_hz for c in results], (50, 10, 90))
            delay = np.nanpercentile([c.delay_spread_s * 1e9 for c in results], (50, 10, 90))
            lines.append(f"  {count:2d} measurements ({count * interval_s * 1e3:3.0f} ms): "
                         f"Doppler {doppler[0]:5.0f} ({doppler[1]:.0f} to {doppler[2]:.0f}) Hz, "
                         f"delay spread {delay[0]:3.0f} ({delay[1]:.0f} to {delay[2]:.0f}) ns")
        print("\n".join(lines), flush=True)


if __name__ == "__main__":
    main()
