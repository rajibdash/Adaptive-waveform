# Author: Rajib Dash
"""The uplink from the device transmitter to the base station receiver."""

from dataclasses import dataclass, replace

import numpy as np

from adaptive_waveform.channel import impairments, interference
from adaptive_waveform.channel.models import draw_channels


@dataclass(frozen=True)
class Condition:
    """One point of the channel grid."""

    speed_mps: float
    delay_spread_ns: float
    sinr_db: float
    inr_db: float | None = None  # None uses the value in channel.yaml
    profile: str | None = None   # None uses the model in channel.yaml


def grid_conditions(channel, split):
    """Conditions of one split, see ``ChannelConfig.split``."""
    return [Condition(speed, delay, sinr, profile=profile)
            for profile, speed, delay in channel.split(split) for sinr in channel.sinr_db]


def poor_conditions(channel):
    """The named poor channels, which are outside the normal grid."""
    return {name: Condition(c.speed_mps, c.delay_spread_ns, c.sinr_db, c.inr_db)
            for name, c in channel.poor_conditions.items()}


@dataclass(frozen=True)
class UplinkOutput:
    """Received samples and the true values needed to check a receiver."""

    received: np.ndarray             # (batch, samples)
    channels: object                 # ChannelRealizations of the wanted signal
    frequency_offset_hz: np.ndarray  # (batch,)
    timing_error_s: np.ndarray       # (batch,)

    def select(self, chosen):
        """The output of some of the devices."""
        return UplinkOutput(self.received[chosen], self.channels.select(chosen),
                            self.frequency_offset_hz[chosen], self.timing_error_s[chosen])


def transmit_uplink(rng, samples, condition, config, with_impairments=True,
                    previous=None, start_s=0.0):
    """Send one slot of time samples, shape (batch, samples), through the uplink.

    To follow the same devices over time, pass an earlier output as ``previous`` and
    the start time of the slot. The channel then continues, and the frequency and timing
    errors stay the same, because they belong to the device. The interferer changes.
    """
    system, settings = config.system, config.impairments
    if (system.num_tx_antennas, system.num_rx_antennas) != (1, 1):
        raise NotImplementedError("Only antenna stage A (1 x 1) is supported")
    batch, count = samples.shape
    if count != system.slot_samples:
        raise ValueError("samples must contain exactly one slot")
    rate = system.sample_rate_hz

    def draw():
        """New independent fading for this condition."""
        return draw_channels(rng, batch, condition.delay_spread_ns * 1e-9,
                             system.max_doppler_hz(condition.speed_mps),
                             condition.profile or config.channel.model)

    offset_hz, timing_s = np.zeros(batch), np.zeros(batch)
    # Errors of the device transmitter come first, before the channel
    if with_impairments:
        samples = impairments.power_amplifier(samples, settings.power_amplifier)
        limit_hz = settings.max_frequency_error_ppm * 1e-6 * system.carrier_frequency_hz
        offset_hz = rng.uniform(-limit_hz, limit_hz, batch)
        timing_s = rng.uniform(0, settings.max_timing_error_samples, batch) / rate
    if previous is not None:
        offset_hz, timing_s = previous.frequency_offset_hz, previous.timing_error_s

    # Power after the amplifier is the reference, so the SINR setting stays correct
    channels = draw() if previous is None else previous.channels
    signal_power = np.mean(np.abs(samples) ** 2)
    received = channels.apply(samples, rate, timing_s, start_s)
    if with_impairments:
        received = impairments.frequency_offset(received, offset_hz, rate)

    # Poor channels bring their own interference level
    source = config.channel.interference
    if condition.inr_db is not None:
        source = replace(source, inr_db=condition.inr_db)
    interference_power, noise_power = interference.interference_and_noise_power(
        signal_power, condition.sinr_db, source)
    if interference_power > 0:
        # The interferer has its own channel, independent of the wanted signal
        other = interference.neighbouring_cell_signal(rng, batch, system)
        received = received + np.sqrt(interference_power) * draw().apply(other, rate)
    # The oscillator turns signal and interference alike, so phase noise comes after both
    if with_impairments:
        received = impairments.phase_noise(
            rng, received, settings.phase_noise_linewidth_hz, rate)
    received = received + interference.white_noise(rng, received.shape, noise_power, system)
    return UplinkOutput(received, channels, offset_hz, timing_s)
