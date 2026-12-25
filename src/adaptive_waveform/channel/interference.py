# Author: Rajib Dash
"""Neighbouring cell interference, noise and SINR scaling.

SINR = signal / (interference + noise), measured on the used subcarriers and
averaged over fading. Noise fills the whole sampled bandwidth, so its power per
sample is larger than its power on the used subcarriers.
"""

import numpy as np

from adaptive_waveform.phy.ofdm import modulate, random_qpsk


def interference_and_noise_power(signal_power, sinr_db, interference):
    """Split the disturbance on the used subcarriers into (interference, noise)."""
    # SINR fixes the sum of interference and noise. INR fixes how the sum is divided.
    total = signal_power / 10 ** (sinr_db / 10)
    ratio = 0.0 if interference.type == "none" else 10 ** (interference.inr_db / 10)
    noise = total / (1 + ratio)
    return ratio * noise, noise


def neighbouring_cell_signal(rng, batch, system):
    """Unit-power OFDM signal whose symbols are not aligned with the wanted signal."""
    # One extra symbol allows a cut at a random position and still fills one slot
    shape = (batch, system.num_ofdm_symbols + 1, system.num_subcarriers)
    samples = modulate(random_qpsk(rng, shape), system)
    starts = rng.integers(0, system.symbol_samples, batch)
    length = system.slot_samples
    return np.stack([row[start:start + length] for row, start in zip(samples, starts)])


def white_noise(rng, shape, power_on_used_subcarriers, system):
    """Complex noise with the wanted power on the used subcarriers."""
    # Noise covers all FFT bins, the signal only the used ones
    power = power_on_used_subcarriers * system.fft_size / system.num_subcarriers
    return np.sqrt(power / 2) * (rng.normal(size=shape) + 1j * rng.normal(size=shape))
