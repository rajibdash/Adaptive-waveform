# Author: Rajib Dash
"""Does the best OFDM setting change with the channel? Calculated, not simulated.

Compares 1 to 4 DM-RS symbols for each speed, delay spread and SINR. The receiver
uses the best linear channel estimate (LMMSE) and knows the channel statistics.
The rate is an ideal limit that includes pilot overhead, channel estimation error
and inter-carrier interference (ICI). One antenna, TDL-C, Jakes Doppler spectrum.
"""

from pathlib import Path

import numpy as np

from adaptive_waveform.channel.models import PROFILES
from adaptive_waveform.config import load_config

# TS 38.211 Table 6.4.1.1.3-3, mapping type A, 14 symbols, first DM-RS in symbol 2
PILOT_SYMBOLS = {1: (2,), 2: (2, 11), 3: (2, 7, 11), 4: (2, 5, 8, 11)}
FIXED = 2                 # The usual setting, one additional DM-RS position
PILOT_SPACING = 2         # Subcarriers, DM-RS configuration type 1
PILOT_BOOST = 2.0         # The unused pilot positions give 3 dB more power
WINDOW = 96               # Subcarriers used for one estimate, 8 resource blocks


def bessel_j0(x):
    """Time correlation of a Jakes spectrum."""
    angles = (np.arange(64) + 0.5) * np.pi / 64
    return np.mean(np.cos(np.multiply.outer(x, np.sin(angles))), axis=-1)


def rate(system, profile, doppler_hz, delay_ns, sinr_db, count):
    """Ideal bits per resource element, averaged over the slot."""
    noise = 10 ** (-sinr_db / 10)
    # Power of the ICI for a Jakes spectrum and small Doppler
    ici = (np.pi * doppler_hz / system.subcarrier_spacing_hz) ** 2 / 6
    symbol_s = system.symbol_samples / system.sample_rate_hz

    # Normalized delays become real delays. Powers are scaled to a sum of 1.
    delays_s = profile[:, 0] * delay_ns * 1e-9
    powers = 10 ** (profile[:, 1] / 10)
    powers = powers / powers.sum()

    def correlation(times_a, tones_a, times_b, tones_b):
        """Similarity of the channel at two sets of positions, 1 means equal."""
        time = bessel_j0(2 * np.pi * doppler_hz * symbol_s * np.subtract.outer(times_a, times_b))
        spacing = np.subtract.outer(tones_a, tones_b) * system.subcarrier_spacing_hz
        return time * (np.exp(-2j * np.pi * np.multiply.outer(spacing, delays_s)) @ powers)

    # Positions of pilots and data. Data is taken in the middle of the window, where
    # the estimate is not affected by the window edges.
    pilot_t, pilot_f = (x.ravel() for x in np.meshgrid(
        PILOT_SYMBOLS[count], np.arange(0, WINDOW, PILOT_SPACING), indexing="ij"))
    data_symbols = [s for s in range(system.num_ofdm_symbols) if s not in PILOT_SYMBOLS[count]]
    middle = WINDOW // 2
    data_t, data_f = (x.ravel() for x in np.meshgrid(
        data_symbols, (middle, middle + 1), indexing="ij"))

    # LMMSE: weigh all pilots by how similar their channel is to the data position
    pilots = correlation(pilot_t, pilot_f, pilot_t, pilot_f)
    pilots = pilots + (noise + ici) / PILOT_BOOST * np.eye(len(pilot_t))
    cross = correlation(data_t, data_f, pilot_t, pilot_f)
    # Share of the channel power that the receiver knows at each data position
    known = np.real(np.sum(cross * np.linalg.solve(pilots, cross.conj().T).T, axis=1))
    if known.min() < -1e-9 or known.max() > 1 + 1e-9:
        raise ArithmeticError("the channel estimate is not valid")
    # The unknown share of the channel acts like additional noise
    sinr = known / (1 - known + noise + ici)
    return len(data_symbols) / system.num_ofdm_symbols * np.mean(np.log2(1 + sinr))


def main():
    """Print the best pilot count for every point of the channel grid."""
    config = load_config(Path(__file__).parents[1] / "configs")
    system, grid = config.system, config.channel
    profile = PROFILES[grid.model]
    print("| Speed (m/s) | Delay spread (ns) | SINR (dB) | Best number of DM-RS symbols "
          "| Rate with best | Rate with 2 | Gain (%) |")
    print("|---|---|---|---|---|---|---|")
    for delay in grid.delay_spread_ns:
        for speed in grid.speed_mps:
            for sinr in grid.sinr_db:
                rates = {count: rate(system, profile, system.max_doppler_hz(speed),
                                     delay, sinr, count) for count in PILOT_SYMBOLS}
                best = max(rates, key=rates.get)
                gain = 100 * (rates[best] / rates[FIXED] - 1)
                print(f"| {speed} | {delay} | {sinr} | {best} | {rates[best]:.2f} "
                      f"| {rates[FIXED]:.2f} | {gain:.1f} |")


if __name__ == "__main__":
    main()
