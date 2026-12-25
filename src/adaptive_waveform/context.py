# Author: Rajib Dash
"""Estimates the context: delay spread, Doppler spread and SINR.

The input is a set of noisy channel estimates, such as those from SRS or DM-RS.
Delay spread and SINR come from the average power at each delay. Doppler comes
from how fast the channel correlation falls over time. White noise only affects
the correlation at distance zero, which is not used.
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np


@dataclass(frozen=True)
class Context:
    """Slowly changing channel statistics that the waveform depends on."""

    delay_spread_s: float
    max_doppler_hz: float  # Assumes a Jakes spectrum
    sinr_db: float


def _delay_spread_and_sinr(estimates, frequency_step_hz):
    """Get delay spread (s) and SINR (dB) from the average power at each delay."""
    count = estimates.shape[-1]
    # The window lowers the side lobes of strong paths, which would look like weak late paths
    window = np.hanning(count + 2)[1:-1]
    window = window / np.sqrt(np.sum(window ** 2))
    # Zero padding gives four times finer steps in delay
    size = 4 * count
    response = np.fft.ifft(estimates * window, size) * np.sqrt(size)
    profile = np.mean(np.abs(response) ** 2, axis=tuple(range(estimates.ndim - 1)))

    # Put the strongest delay at one quarter. The last quarter contains only noise.
    profile = np.roll(profile, size // 4 - int(np.argmax(profile)))
    noise_part = profile[3 * size // 4:]
    noise = noise_part.mean()
    # Keep only delays that stand clearly above the noise. The second term removes
    # rounding errors when the input has no noise.
    excess = profile - noise
    signal = np.where(excess > 4 * noise_part.std() + 1e-9 * profile.max(), excess, 0.0)
    signal[3 * size // 4:] = 0.0
    if not signal.any():
        # No path is visible above the noise, so nothing can be measured
        return np.nan, np.nan

    delays = np.arange(size) / (size * frequency_step_hz)
    centre = np.average(delays, weights=signal)
    spread = np.average((delays - centre) ** 2, weights=signal)
    # The window widens the profile by a known amount
    slope = np.diff(window, prepend=0.0, append=0.0)
    widening = np.sum(slope ** 2) / (2 * np.pi * frequency_step_hz) ** 2
    sinr = signal.mean() / max(noise, 1e-12 * signal.mean())
    return np.sqrt(max(spread - widening, 0.0)), 10 * np.log10(sinr)


def _bessel_j0(x):
    """Bessel function J0 from its integral form, so that SciPy is not needed."""
    angles = (np.arange(64) + 0.5) * np.pi / 64
    return np.mean(np.cos(np.multiply.outer(x, np.sin(angles))), axis=-1)


@lru_cache(maxsize=8)
def _doppler_shapes(count, time_step_s):
    """Candidate Doppler shifts and |J0(2 pi f d)| for each. Slow, so it is kept."""
    candidates = np.linspace(0, 0.5 / time_step_s, 5001)
    lags = np.arange(1, count)
    return candidates, np.abs(_bessel_j0(2 * np.pi * time_step_s * np.outer(candidates, lags)))


def _max_doppler(estimates, time_step_s):
    """Find the Doppler shift whose Jakes correlation fits the measured one best."""
    count = estimates.shape[-2]
    lags = np.arange(1, count)
    correlation = np.array([
        np.abs(np.mean(estimates[..., :-lag, :].conj() * estimates[..., lag:, :]))
        for lag in lags])
    # Correlation follows |J0(2 pi f d)|. Fit its shape and an unknown scale.
    candidates, shape = _doppler_shapes(count, time_step_s)
    # Short distances have more sample pairs, so they count more
    weights = count - lags
    # Best scale for each candidate (least squares). It absorbs the unknown signal power.
    scale = (shape * correlation * weights).sum(1) / (shape ** 2 * weights).sum(1)
    error = ((correlation - scale[:, None] * shape) ** 2 * weights).sum(1)
    return candidates[np.argmin(error)]


def estimate_context(estimates, frequency_step_hz, time_step_s):
    """Estimate the context from estimates of shape (batch, times, frequencies).

    Needs at least 3 times. The time step must be short enough that the maximum
    Doppler is below half of its inverse. All values are NaN if the signal is too weak
    to be seen. The control agent treats that as an invalid measurement.
    """
    if estimates.shape[-2] < 3:
        raise ValueError("at least 3 times are needed")
    delay_spread_s, sinr_db = _delay_spread_and_sinr(estimates, frequency_step_hz)
    if np.isnan(sinr_db):
        return Context(np.nan, np.nan, np.nan)
    return Context(delay_spread_s, _max_doppler(estimates, time_step_s), sinr_db)
