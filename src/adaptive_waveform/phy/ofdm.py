# Author: Rajib Dash
"""The OFDM modulator and demodulator shared by every scheme.

Grids have the shape (..., symbols, subcarriers). The subcarriers are centred
around the carrier frequency. A unit-power grid gives a unit-power signal.
"""

import numpy as np


def _bins(system):
    """FFT bin of each subcarrier."""
    return (np.arange(system.num_subcarriers) - system.num_subcarriers // 2) % system.fft_size


def _scale(system):
    """Makes the average power in time equal to the average power on the grid."""
    return system.fft_size / np.sqrt(system.num_subcarriers)


def modulate(grid, system):
    """Turn the grid of one slot into time samples with cyclic prefixes."""
    spectrum = np.zeros((*grid.shape[:-1], system.fft_size), complex)
    spectrum[..., _bins(system)] = grid
    symbols = np.fft.ifft(spectrum) * _scale(system)
    start = system.fft_size - system.cp_length_samples
    # The CP is a copy of the symbol end. It turns late paths into a simple phase and
    # gain for each subcarrier, as long as they arrive within the CP.
    with_cp = np.concatenate([symbols[..., start:], symbols], axis=-1)
    samples = with_cp.reshape(*grid.shape[:-2], -1)
    # The first CP of a slot starts earlier, so it copies more of the symbol end
    first_start = system.fft_size - system.first_cp_length_samples
    return np.concatenate([symbols[..., 0, first_start:start], samples], axis=-1)


def demodulate(samples, system):
    """Remove the cyclic prefix and return the grid."""
    samples = samples[..., system.extra_first_cp_samples:]
    symbols = samples.reshape(*samples.shape[:-1], -1, system.symbol_samples)
    # Dropping the CP also drops the overlap from the previous symbol
    spectrum = np.fft.fft(symbols[..., system.cp_length_samples:])
    return spectrum[..., _bins(system)] / _scale(system)


def random_qpsk(rng, shape):
    """Unit-power QPSK symbols."""
    signs = rng.choice([-1.0, 1.0], (2, *shape))
    return (signs[0] + 1j * signs[1]) / np.sqrt(2)
