# Author: Rajib Dash
"""PAPR at one antenna after precoding, for OFDM and DFT-s-OFDM.

Shows whether the low PAPR of a layer survives beamforming. Needs only NumPy.
"""

import numpy as np

FFT_SIZE, OVERSAMPLING = 1024, 4
SUBCARRIERS, TRIALS = 612, 1500
PRG_SUBCARRIERS = 48  # Four resource blocks


def make_layers(rng, count, dft_spread):
    """Random QPSK layers. DFT spreading makes them behave like a single carrier."""
    shape = (TRIALS, count, SUBCARRIERS)
    qpsk = (rng.choice([-1, 1], shape) + 1j * rng.choice([-1, 1], shape)) / np.sqrt(2)
    return np.fft.fft(qpsk) / np.sqrt(SUBCARRIERS) if dft_spread else qpsk


def papr_db(grid):
    """99th percentile of the PAPR over OFDM symbols."""
    # Oversampling finds peaks that lie between the normal samples
    padded = np.zeros((TRIALS, FFT_SIZE * OVERSAMPLING), complex)
    padded[:, 1:SUBCARRIERS + 1] = grid
    power = np.abs(np.fft.ifft(padded)) ** 2
    return np.quantile(10 * np.log10(power.max(-1) / power.mean(-1)), 0.99)


def main():
    """Print the PAPR for each waveform, layer count and precoding type."""
    rng = np.random.default_rng(1)
    for name, spread in (("CP-OFDM", False), ("DFT-s-OFDM", True)):
        for count in (1, 2, 4):
            # One phase per layer and no change over frequency
            weights = np.exp(2j * np.pi * rng.random((TRIALS, count, 1)))
            grid = (make_layers(rng, count, spread) * weights).sum(1)
            print(f"{name}, {count} layer(s), same weight on all subcarriers: "
                  f"{papr_db(grid):.1f} dB")
        # New weights in each group break the single-carrier property of DFT-s-OFDM
        groups = -(-SUBCARRIERS // PRG_SUBCARRIERS)
        weights = rng.normal(size=(TRIALS, groups)) + 1j * rng.normal(size=(TRIALS, groups))
        weights = np.repeat(weights, PRG_SUBCARRIERS, 1)[:, :SUBCARRIERS]
        grid = make_layers(rng, 1, spread)[:, 0] * weights
        print(f"{name}, 1 layer, new weight every 4 resource blocks: {papr_db(grid):.1f} dB")


if __name__ == "__main__":
    main()
