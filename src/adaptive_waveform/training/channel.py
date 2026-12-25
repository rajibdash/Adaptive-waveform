# Author: Rajib Dash
"""The uplink on the OFDM grid, for training.

Training needs a channel through which gradients can pass. This model uses the same TDL
channels, interference level and hardware settings as ``channel/uplink.py``, but works on
the grid instead of time samples. Doppler, amplifier and phase noise inside a symbol are
added as noise. The final check always uses the complete uplink.
"""

from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np
import torch

from adaptive_waveform.channel.impairments import power_amplifier
from adaptive_waveform.channel.interference import interference_and_noise_power
from adaptive_waveform.channel.models import draw_channels
from adaptive_waveform.phy.lmmse import ChannelStatistics
from adaptive_waveform.phy.ofdm import demodulate, modulate, random_qpsk

PHASE_STEPS = 8  # Parts of a symbol for which the oscillator phase is drawn


@dataclass(frozen=True)
class GridChannels:
    """One batch of channels. The first axis is always the device."""

    response: torch.Tensor      # (batch, symbols, subcarriers), with phase noise
    noise: torch.Tensor         # Same shape, total power of all disturbances
    interference: torch.Tensor  # Same shape, power of the neighbouring cell alone
    delay_spread_s: torch.Tensor
    max_doppler_hz: torch.Tensor
    sinr_db: torch.Tensor
    statistics: tuple           # Basis, power of each term, power outside the basis


def channel_basis(statistics, system, terms):
    """Most important patterns of the channel over a slot, strongest first."""
    times = np.arange(system.num_ofdm_symbols) * system.symbol_samples / system.sample_rate_hz
    frequencies = np.arange(system.num_subcarriers) * system.subcarrier_spacing_hz
    time_values, time_vectors = np.linalg.eigh(
        statistics.time_correlation(times[:, None] - times))
    frequency_values, frequency_vectors = np.linalg.eigh(
        statistics.frequency_correlation(frequencies[:, None] - frequencies))
    values = np.outer(time_values, frequency_values)
    chosen = np.argsort(values.ravel())[::-1][:terms]
    t, f = np.unravel_index(chosen, values.shape)
    basis = time_vectors[:, None, t] * frequency_vectors[None, :, f]
    basis = basis.reshape(-1, terms)
    powers = np.maximum(values[t, f], 1e-5)
    residual = np.maximum(1 - (np.abs(basis) ** 2 @ powers), 1e-6)
    return basis, powers, residual


@lru_cache(maxsize=32)
def amplifier_distortion(amplifier, system):
    """Power of the amplifier distortion on the used subcarriers, relative to the signal.

    Found by sending random QPSK through the amplifier model. The common gain of all
    positions is no distortion, because the channel estimate contains it.
    """
    rng = np.random.default_rng(0)
    grid = random_qpsk(rng, (50, system.num_ofdm_symbols, system.num_subcarriers))
    received = demodulate(power_amplifier(modulate(grid, system), amplifier), system)
    gain = np.vdot(grid, received) / np.vdot(grid, grid)
    return float(np.mean(np.abs(received - gain * grid) ** 2) / np.abs(gain) ** 2)


@dataclass(frozen=True)
class Variation:
    """What differs from the normal situation for one condition."""

    believed: object              # The Condition that the base station assumes
    impairments: object           # Hardware of this link
    residual_frequency_hz: float  # Frequency error left after the correction


def draw_batch(rng, config, conditions, devices, terms, variations=None):
    """Channels for a list of ``Condition``, ``devices`` for each one.

    Without ``variations``, the base station knows the true conditions and the hardware
    is the one of the configuration.
    """
    system = config.system
    variations = variations or [Variation(c, config.impairments, 0.0) for c in conditions]
    times = np.arange(system.num_ofdm_symbols) * system.symbol_samples / system.sample_rate_hz
    frequencies = np.arange(system.num_subcarriers) * system.subcarrier_spacing_hz
    parts = {name: [] for name in ("response", "noise", "interference", "basis", "powers",
                                   "residual")}
    for condition, variation in zip(conditions, variations, strict=True):
        errors = variation.impairments
        step = np.sqrt(2 * np.pi * errors.phase_noise_linewidth_hz * system.symbol_samples
                       / system.sample_rate_hz / PHASE_STEPS)
        # Phase noise inside a symbol: a random walk varies around its own mean by one sixth
        # of its variance at the end of the symbol
        distortion = (2 * np.pi * errors.phase_noise_linewidth_hz
                      / system.subcarrier_spacing_hz / 6
                      + amplifier_distortion(errors.power_amplifier, system))
        # A constant frequency error inside a symbol disturbs in the same way
        turns = np.pi * variation.residual_frequency_hz / system.subcarrier_spacing_hz
        distortion += turns ** 2 / 3
        doppler = system.max_doppler_hz(condition.speed_mps)

        def draw():
            return draw_channels(rng, devices, condition.delay_spread_ns * 1e-9, doppler,
                                 condition.profile or config.channel.model
                                 ).frequency_response(times, frequencies)
        response = draw()
        walk = np.cumsum(step * rng.normal(
            size=(devices, system.num_ofdm_symbols * PHASE_STEPS)), axis=1)
        walk += (2 * np.pi * variation.residual_frequency_hz * np.repeat(times, PHASE_STEPS))
        turn = np.exp(1j * walk).reshape(devices, system.num_ofdm_symbols, -1).mean(-1)
        source = config.channel.interference
        if condition.inr_db is not None:
            source = replace(source, inr_db=condition.inr_db)
        interference, noise = interference_and_noise_power(1.0, condition.sinr_db, source)
        # Doppler inside a symbol, for a Jakes spectrum and a small shift
        between = (np.pi * doppler / system.subcarrier_spacing_hz) ** 2 / 6 + distortion
        power = np.mean(np.abs(response) ** 2, axis=(1, 2), keepdims=True)
        other = interference * np.abs(draw()) ** 2 if interference > 0 else np.zeros(
            response.shape)
        parts["response"].append(response * turn[..., None])
        parts["interference"].append(other)
        parts["noise"].append(other + noise + between * power)
        known = ChannelStatistics.of(variation.believed, config, True)
        known = ChannelStatistics(known.delays_s, known.powers, known.direct,
                                  known.max_doppler_hz,
                                  phase_noise_linewidth_hz=known.phase_noise_linewidth_hz)
        for name, value in zip(("basis", "powers", "residual"),
                               channel_basis(known, system, terms)):
            parts[name].append(np.repeat(value[None], devices, 0))

    def tensor(name, kind):
        return torch.tensor(np.concatenate(parts[name]), dtype=kind)

    def column(values):
        return torch.tensor(np.repeat(np.asarray(values, float), devices), dtype=torch.float32)
    return GridChannels(
        tensor("response", torch.complex64), tensor("noise", torch.float32),
        tensor("interference", torch.float32),
        column([v.believed.delay_spread_ns * 1e-9 for v in variations]),
        column([system.max_doppler_hz(v.believed.speed_mps) for v in variations]),
        column([v.believed.sinr_db for v in variations]),
        (tensor("basis", torch.complex64), tensor("powers", torch.float32),
         tensor("residual", torch.float32)))


def receive(grid, channels):
    """The received grid for a sent grid. Gradients pass through."""
    disturbance = torch.randn_like(grid) * torch.sqrt(channels.noise)
    return channels.response * grid + disturbance
