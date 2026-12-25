# Author: Rajib Dash
"""Radio hardware impairments. Signals have the shape (batch, samples)."""

import numpy as np


def power_amplifier(samples, config):
    """Rapp model: large amplitudes are compressed, the phase is kept."""
    mean_power = np.mean(np.abs(samples) ** 2, axis=-1, keepdims=True)
    # The back-off is the distance between the mean power and the amplifier limit
    saturation = np.sqrt(mean_power * 10 ** (config.input_backoff_db / 10))
    order = 2 * config.smoothness
    return samples / (1 + (np.abs(samples) / saturation) ** order) ** (1 / order)


def frequency_offset(samples, offset_hz, sample_rate_hz):
    """Rotate each signal by its own offset in Hz, shape (batch,)."""
    times = np.arange(samples.shape[-1]) / sample_rate_hz
    return samples * np.exp(2j * np.pi * np.reshape(offset_hz, (-1, 1)) * times)


def phase_noise(rng, samples, linewidth_hz, sample_rate_hz):
    """Random-walk phase with the given oscillator linewidth."""
    # Standard deviation of the phase change from one sample to the next
    step = np.sqrt(2 * np.pi * linewidth_hz / sample_rate_hz)
    return samples * np.exp(1j * np.cumsum(step * rng.normal(size=samples.shape), axis=-1))
