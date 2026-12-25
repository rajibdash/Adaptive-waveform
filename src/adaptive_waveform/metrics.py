# Author: Rajib Dash
"""Radio quality of a transmitted signal: PAPR and ACLR."""

from dataclasses import replace

import numpy as np

from adaptive_waveform.channel.impairments import power_amplifier
from adaptive_waveform.phy.ofdm import modulate

OVERSAMPLING = 4  # Shows peaks between the samples and the neighbouring channels
# TS 38.101-1 clause 6.5.2.4.1 for a 20 MHz channel: 15 kHz x (12 x 106 + 1), and the
# distance to the neighbouring channel
CHANNEL_SPACING_HZ = 20e6
MEASUREMENT_BANDWIDTH_HZ = 19.095e6


def oversampled(grid, system):
    """Time samples with four times the normal rate, and that rate."""
    fine = replace(system, fft_size=system.fft_size * OVERSAMPLING,
                   cp_length_samples=system.cp_length_samples * OVERSAMPLING,
                   first_cp_length_samples=system.first_cp_length_samples * OVERSAMPLING)
    return modulate(grid, fine), fine


def papr_db(grid, system, quantile=0.99):
    """Peak to average power of each OFDM symbol, exceeded by 1% of the symbols."""
    samples, fine = oversampled(grid, system)
    symbols = samples[:, fine.extra_first_cp_samples:].reshape(-1, fine.symbol_samples)
    power = np.abs(symbols) ** 2
    return np.quantile(10 * np.log10(power.max(-1) / power.mean(-1)), quantile)


def aclr_db(grid, system, amplifier):
    """Wanted power divided by the power in the worse neighbouring channel.

    The amplifier model has no memory and there is no transmit filter, so the value shows
    differences between waveforms better than the quality of a real device.
    """
    samples, fine = oversampled(grid, system)
    sent = power_amplifier(samples, amplifier)
    spectrum = np.mean(np.abs(np.fft.fft(sent)) ** 2, axis=0)
    frequencies = np.fft.fftfreq(sent.shape[-1], 1 / fine.sample_rate_hz)

    def power(centre_hz):
        """Power in one channel, measured with a rectangular filter."""
        return spectrum[np.abs(frequencies - centre_hz) <= MEASUREMENT_BANDWIDTH_HZ / 2].sum()
    leaked = max(power(-CHANNEL_SPACING_HZ), power(CHANNEL_SPACING_HZ))
    return 10 * np.log10(power(0) / leaked)
