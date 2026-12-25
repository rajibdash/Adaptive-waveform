# Author: Rajib Dash
"""Time-varying TDL channels from 3GPP TR 38.901.

Each path fades independently with a Jakes Doppler spectrum, made from a sum of
sinusoids. A direct path has a constant strength and one Doppler shift. A
realization stores only the sinusoid parameters, so it is small and can be evaluated
at any time. One transmit and one receive antenna.
"""

from dataclasses import dataclass, replace

import numpy as np

# TR 38.901 Tables 7.7.2-1 to 7.7.2-5: normalized delay, power in dB, 1 for a direct
# path (LOS). TDL-A to TDL-C have no direct path. In TDL-D and TDL-E the first path
# has a direct and a scattered part, which are listed as two paths.
PROFILES = {
    "TDL-A": np.array([
        (0.0000, -13.4, 0), (0.3819, 0.0, 0), (0.4025, -2.2, 0), (0.5868, -4.0, 0),
        (0.4610, -6.0, 0), (0.5375, -8.2, 0), (0.6708, -9.9, 0), (0.5750, -10.5, 0),
        (0.7618, -7.5, 0), (1.5375, -15.9, 0), (1.8978, -6.6, 0), (2.2242, -16.7, 0),
        (2.1718, -12.4, 0), (2.4942, -15.2, 0), (2.5119, -10.8, 0), (3.0582, -11.3, 0),
        (4.0810, -12.7, 0), (4.4579, -16.2, 0), (4.5695, -18.3, 0), (4.7966, -18.9, 0),
        (5.0066, -16.6, 0), (5.3043, -19.9, 0), (9.6586, -29.7, 0),
    ]),
    "TDL-B": np.array([
        (0.0000, 0.0, 0), (0.1072, -2.2, 0), (0.2155, -4.0, 0), (0.2095, -3.2, 0),
        (0.2870, -9.8, 0), (0.2986, -1.2, 0), (0.3752, -3.4, 0), (0.5055, -5.2, 0),
        (0.3681, -7.6, 0), (0.3697, -3.0, 0), (0.5700, -8.9, 0), (0.5283, -9.0, 0),
        (1.1021, -4.8, 0), (1.2756, -5.7, 0), (1.5474, -7.5, 0), (1.7842, -1.9, 0),
        (2.0169, -7.6, 0), (2.8294, -12.2, 0), (3.0219, -9.8, 0), (3.6187, -11.4, 0),
        (4.1067, -14.9, 0), (4.2790, -9.2, 0), (4.7834, -11.3, 0),
    ]),
    "TDL-C": np.array([
        (0.0000, -4.4, 0), (0.2099, -1.2, 0), (0.2219, -3.5, 0), (0.2329, -5.2, 0),
        (0.2176, -2.5, 0), (0.6366, 0.0, 0), (0.6448, -2.2, 0), (0.6560, -3.9, 0),
        (0.6584, -7.4, 0), (0.7935, -7.1, 0), (0.8213, -10.7, 0), (0.9336, -11.1, 0),
        (1.2285, -5.1, 0), (1.3083, -6.8, 0), (2.1704, -8.7, 0), (2.7105, -13.2, 0),
        (4.2589, -13.9, 0), (4.6003, -13.9, 0), (5.4902, -15.8, 0), (5.6077, -17.1, 0),
        (6.3065, -16.0, 0), (6.6374, -15.7, 0), (7.0427, -21.6, 0), (8.6523, -22.8, 0),
    ]),
    "TDL-D": np.array([
        (0.0000, -0.2, 1), (0.0000, -13.5, 0), (0.0350, -18.8, 0), (0.6120, -21.0, 0),
        (1.3630, -22.8, 0), (1.4050, -17.9, 0), (1.8040, -20.1, 0), (2.5960, -21.9, 0),
        (1.7750, -22.9, 0), (4.0420, -27.8, 0), (7.9370, -23.6, 0), (9.4240, -24.8, 0),
        (9.7080, -30.0, 0), (12.5250, -27.7, 0),
    ]),
    "TDL-E": np.array([
        (0.0000, -0.03, 1), (0.0000, -22.03, 0), (0.5133, -15.8, 0), (0.5440, -18.1, 0),
        (0.5630, -19.8, 0), (0.5440, -22.9, 0), (0.7112, -22.4, 0), (1.9092, -18.6, 0),
        (1.9293, -20.8, 0), (1.9589, -22.6, 0), (2.6426, -22.3, 0), (3.7136, -25.6, 0),
        (5.4524, -20.2, 0), (12.0034, -29.8, 0), (20.6519, -29.2, 0),
    ]),
}
# TS 38.104 Tables G.2.1.1-2 to G.2.1.1-4: the shortened profiles used to test base
# stations. The delays are divided by the delay spread of the name, so use 30, 100 or 300 ns.
TEST_PROFILES = {
    "TDLA30": np.array([
        (0, -15.5, 0), (10, 0.0, 0), (15, -5.1, 0), (20, -5.1, 0), (25, -9.6, 0),
        (50, -8.2, 0), (65, -13.1, 0), (75, -11.5, 0), (105, -11.0, 0), (135, -16.2, 0),
        (150, -16.6, 0), (290, -26.2, 0)]) / (30, 1, 1),
    "TDLB100": np.array([
        (0, 0.0, 0), (10, -2.2, 0), (20, -0.6, 0), (30, -0.6, 0), (35, -0.3, 0),
        (45, -1.2, 0), (55, -5.9, 0), (120, -2.2, 0), (170, -0.8, 0), (245, -6.3, 0),
        (330, -7.5, 0), (480, -7.1, 0)]) / (100, 1, 1),
    "TDLC300": np.array([
        (0, -6.9, 0), (65, 0.0, 0), (70, -7.7, 0), (190, -2.5, 0), (195, -2.4, 0),
        (200, -9.9, 0), (240, -8.0, 0), (325, -6.6, 0), (520, -7.1, 0), (1045, -13.0, 0),
        (1510, -14.2, 0), (2595, -16.0, 0)]) / (300, 1, 1),
}
LOS_DOPPLER_SHARE = 0.7  # Doppler of the direct path relative to the maximum, clause 7.7.2
# Enough sinusoids for each path to behave like Rayleigh fading
NUM_SINUSOIDS = 32
GAIN_STEP_SAMPLES = 256  # Gains are interpolated between these points, 8 us apart at 20 MHz


def profile_table(name):
    """Delay, power in dB and direct path mark of each path of a profile."""
    return PROFILES[name] if name in PROFILES else TEST_PROFILES[name]


def _fast_fft_size(minimum):
    """Smallest 1024 x n that fits, with n having no factor above 5."""
    # Division that rounds up
    n = -(-minimum // 1024)
    while True:
        rest = n
        for factor in (2, 3, 5):
            while rest % factor == 0:
                rest //= factor
        if rest == 1:
            return 1024 * n
        n += 1


@dataclass(frozen=True)
class ChannelRealizations:
    """A batch of channels with the same delay spread and speed."""

    delays_s: np.ndarray      # (paths,)
    powers: np.ndarray        # (paths,), sum is 1
    direct: np.ndarray        # (paths,), True for a direct path without fading
    frequencies_hz: np.ndarray  # (batch, paths, sinusoids)
    phases: np.ndarray        # (batch, paths, sinusoids)

    def select(self, chosen):
        """The channels of some of the devices."""
        return replace(self, frequencies_hz=self.frequencies_hz[chosen],
                       phases=self.phases[chosen])

    def path_gains(self, times_s):
        """Complex gain of each path, shape (batch, paths, times)."""
        times_s = np.asarray(times_s, float)
        angle = (2 * np.pi * self.frequencies_hz[..., None] * times_s
                 + self.phases[..., None])
        # Sinusoids with random phases add up in power, the equal ones of a direct
        # path in amplitude. Both cases keep the average path power correct.
        count = self.phases.shape[-1]
        amplitude = np.sqrt(self.powers) / np.where(self.direct, count, np.sqrt(count))
        return amplitude[:, None] * np.exp(1j * angle).sum(axis=-2)

    def frequency_response(self, times_s, frequencies_hz):
        """Channel at each time and frequency, shape (batch, times, frequencies)."""
        rotation = np.exp(-2j * np.pi * np.outer(self.delays_s, frequencies_hz))
        return np.einsum("bpt,pf->btf", self.path_gains(times_s), rotation, optimize=True)

    def apply(self, samples, sample_rate_hz, extra_delay_s=0.0, start_s=0.0):
        """Pass time samples of shape (batch, samples) through the channel.

        ``start_s`` is the time of the first sample. Later slots of the same device
        use the same realization with a later start.
        """
        count = samples.shape[-1]
        # Extra room at the end, so that delayed samples do not wrap around to the start
        longest_s = self.delays_s.max() + np.max(extra_delay_s)
        size = _fast_fft_size(count + int(np.ceil(longest_s * sample_rate_hz)) + 64)
        frequencies = np.fft.fftfreq(size, 1 / sample_rate_hz)
        spectrum = np.fft.fft(samples, size)
        # A delay in time is a phase slope in frequency. This also allows fractions of a sample.
        if np.any(extra_delay_s):
            shift = np.reshape(extra_delay_s, (-1, 1)) * frequencies
            spectrum = spectrum * np.exp(-2j * np.pi * shift)

        # Fading is slow compared with one sample, so the gains are calculated on a coarse
        # time grid and interpolated in between. This is much faster.
        blocks = -(-count // GAIN_STEP_SAMPLES)
        coarse = np.arange(blocks + 1) * GAIN_STEP_SAMPLES
        gains = self.path_gains(start_s + coarse / sample_rate_hz)[..., None]
        weight = np.arange(GAIN_STEP_SAMPLES) / GAIN_STEP_SAMPLES

        # The FFT size is a multiple of the block length, so complete blocks always exist
        output = np.zeros((len(samples), blocks, GAIN_STEP_SAMPLES), complex)
        # Sum of all paths, each with its own delay and changing gain
        for path in range(len(self.delays_s)):
            rotation = np.exp(-2j * np.pi * self.delays_s[path] * frequencies)
            delayed = np.fft.ifft(spectrum * rotation)[:, :blocks * GAIN_STEP_SAMPLES]
            start, end = gains[:, path, :-1], gains[:, path, 1:]
            output += delayed.reshape(output.shape) * (start + (end - start) * weight)
        return output.reshape(len(samples), -1)[:, :count]


def draw_channels(rng, batch, delay_spread_s, max_doppler_hz, profile="TDL-C"):
    """Draw random channels with the given RMS delay spread and maximum Doppler."""
    table = profile_table(profile)
    powers = 10 ** (table[:, 1] / 10)
    shape = (batch, len(table), NUM_SINUSOIDS)
    # Evenly spread arrival angles with a random rotation give a Jakes spectrum
    angles = (2 * np.pi * np.arange(NUM_SINUSOIDS)
              + rng.uniform(-np.pi, np.pi, (batch, len(table), 1))) / NUM_SINUSOIDS
    frequencies = max_doppler_hz * np.cos(angles)
    phases = rng.uniform(0, 2 * np.pi, shape)
    # All sinusoids of a direct path are equal, so there is no fading
    direct = table[:, 2] == 1
    frequencies[:, direct] = LOS_DOPPLER_SHARE * max_doppler_hz
    phases[:, direct] = phases[:, direct, :1]
    return ChannelRealizations(
        delays_s=table[:, 0] * delay_spread_s,
        powers=powers / powers.sum(),
        direct=direct,
        frequencies_hz=frequencies,
        phases=phases,
    )
