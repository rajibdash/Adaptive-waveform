# Author: Rajib Dash
"""The conventional receiver: LMMSE channel estimation from the pilots.

The estimator knows the channel statistics (multipath profile, Doppler, range of the
timing and frequency errors), but not the channel itself. For fading without a direct
path this is the best possible linear estimator, so it is a strong baseline. A real base
station has to estimate the statistics as well, and is a little worse.
"""

from dataclasses import dataclass

import numpy as np

from adaptive_waveform.channel.models import LOS_DOPPLER_SHARE, profile_table

NOISE_SUBCARRIERS = 48  # Interference is measured separately in parts of 4 resource blocks


def _bessel_j0(values):
    """Time correlation of fading with a Jakes spectrum: the mean over all directions."""
    angles = 2 * np.pi * (np.arange(128) + 0.5) / 128
    return np.cos(np.multiply.outer(values, np.cos(angles))).mean(axis=-1)


@dataclass(frozen=True)
class ChannelStatistics:
    """What the receiver knows in advance. The average channel power is 1."""

    delays_s: np.ndarray
    powers: np.ndarray
    direct: np.ndarray
    max_doppler_hz: float
    max_timing_s: float = 0.0
    max_frequency_offset_hz: float = 0.0
    phase_noise_linewidth_hz: float = 0.0

    @classmethod
    def of(cls, condition, config, with_impairments=True):
        """Statistics that match a condition of the uplink."""
        table = profile_table(condition.profile or config.channel.model)
        powers = 10 ** (table[:, 1] / 10)
        system, errors = config.system, config.impairments
        known = {} if not with_impairments else {
            "max_timing_s": errors.max_timing_error_samples / system.sample_rate_hz,
            "max_frequency_offset_hz":
                errors.max_frequency_error_ppm * 1e-6 * system.carrier_frequency_hz,
            "phase_noise_linewidth_hz": errors.phase_noise_linewidth_hz}
        return cls(table[:, 0] * condition.delay_spread_ns * 1e-9, powers / powers.sum(),
                   table[:, 2] == 1, system.max_doppler_hz(condition.speed_mps), **known)

    def frequency_correlation(self, difference_hz):
        """Correlation of the channel at two subcarriers."""
        path = np.exp(-2j * np.pi * difference_hz[..., None] * self.delays_s) @ self.powers
        # A random arrival time from 0 to the maximum looks like additional delay spread
        spread = difference_hz * self.max_timing_s
        return path * np.sinc(spread) * np.exp(-1j * np.pi * spread)

    def time_correlation(self, difference_s):
        """Correlation of the channel at two times."""
        share = self.powers[self.direct].sum()
        angle = 2 * np.pi * self.max_doppler_hz * difference_s
        fading = (1 - share) * _bessel_j0(angle) + share * np.exp(1j * LOS_DOPPLER_SHARE * angle)
        return (fading * np.sinc(2 * self.max_frequency_offset_hz * difference_s)
                * np.exp(-np.pi * self.phase_noise_linewidth_hz * np.abs(difference_s)))


class LmmseReceiver:
    """Channel estimation, noise measurement and combining of the receive antennas."""

    def __init__(self, pusch, statistics):
        self.pusch, system = pusch, pusch.system
        times = np.arange(system.num_ofdm_symbols) * system.symbol_samples / system.sample_rate_hz
        frequencies = np.arange(system.num_subcarriers) * system.subcarrier_spacing_hz

        def prepare(correlation, points, pilots):
            """Eigenvalues of the pilot correlation, and the way from pilots to all points."""
            pilot_points = points[pilots]
            values, vectors = np.linalg.eigh(
                correlation(pilot_points[:, None] - pilot_points))
            # Rounding can make eigenvalues that are really zero slightly negative
            return (np.maximum(values, 0), vectors,
                    correlation(points[:, None] - pilot_points) @ vectors)

        # Time and frequency are treated separately, which avoids one very large matrix
        self._time = prepare(statistics.time_correlation, times, pusch.pilot_symbols)
        self._frequency = prepare(statistics.frequency_correlation, frequencies,
                                  np.arange(0, system.num_subcarriers, 2))

    def noise(self, grid):
        """Interference and noise power: the average, and the value at each subcarrier.

        With empty subcarriers between the pilots, the power there is measured directly.
        Otherwise the part of the pilots counts that no channel with these statistics can
        cause, because it changes too fast from one subcarrier to the next.
        """
        pilot_symbols = grid[..., self.pusch.pilot_symbols, :]
        if self.pusch.cdm_groups_without_data == 2:
            rest, share = pilot_symbols[..., 1::2], 1.0
        else:
            vectors = self._frequency[1]
            count = vectors.shape[1] // 2  # The eigenvalues are sorted, weakest first
            weak = vectors[:, :count]
            rest = (pilot_symbols[..., ::2] / self.pusch.pilots) @ weak.conj() @ weak.T
            share = count / vectors.shape[1]
        power = np.mean(np.abs(rest) ** 2, axis=-2) / share
        width = NOISE_SUBCARRIERS // 2
        starts = np.arange(0, power.shape[-1] - width + 1, width)
        ends = np.append(starts[1:], power.shape[-1])  # The last part takes the rest
        parts = np.add.reduceat(power, starts, axis=-1) / (ends - starts)
        return power.mean(axis=-1), np.repeat(parts, 2 * (ends - starts), axis=-1)

    def estimate_channel(self, grid, noise):
        """Channel at every position and the power of the remaining error."""
        time_values, time_vectors, time_filter = self._time
        frequency_values, frequency_vectors, frequency_filter = self._frequency
        pilots = self.pusch.pilots
        rough = grid[..., self.pusch.pilot_symbols, ::2] / pilots
        # Pilots can be stronger than data, which makes their relative noise lower
        noise = noise[..., None, None] / np.mean(np.abs(pilots) ** 2)
        weight = 1 / (np.outer(time_values, frequency_values) + noise)
        inner = time_vectors.conj().T @ rough @ frequency_vectors.conj() * weight
        channel = time_filter @ inner @ frequency_filter.T
        explained = np.abs(time_filter) ** 2 @ weight @ (np.abs(frequency_filter) ** 2).T
        return channel, np.maximum(1 - explained, 0)

    def receive(self, grid, channel=None):
        """LLRs and post-combining SINR of a grid (batch, antennas, symbols, subcarriers).

        ``channel`` replaces the estimate, to see the loss from channel estimation.
        """
        average, noise = self.noise(grid)
        error = 0.0
        if channel is None:
            channel, error = self.estimate_channel(grid, average)
        # The estimation error of the channel acts like additional noise
        noise = noise[..., None, :] + error
        data = self.pusch.data
        combined = np.sum(channel.conj() * grid / noise, axis=1)[:, data]
        gain = np.sum(np.abs(channel) ** 2 / noise, axis=1)[:, data]
        return self.pusch.llrs(combined, gain), gain
