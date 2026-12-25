# Author: Rajib Dash
"""Fair comparison of trained pairs with the standard signal, through the complete uplink."""

from itertools import product

import numpy as np
import torch

from adaptive_waveform.channel.impairments import frequency_offset
from adaptive_waveform.channel.uplink import transmit_uplink
from adaptive_waveform.link.simulate import true_channel
from adaptive_waveform.models.decoder import NeuralDecoder
from adaptive_waveform.models.encoder import (
    StandardEncoder, context_vector, scrambling, send, spread_over_grid, standard_table)
from adaptive_waveform.phy.coding import TransportBlockCode
from adaptive_waveform.phy.ofdm import demodulate, modulate
from adaptive_waveform.training.channel import GridChannels, draw_batch, receive
from adaptive_waveform.training.trainer import measured_noise, rate

# All standard settings: bits per symbol, pilot symbols, CDM groups without data
STANDARD_SETTINGS = tuple(product((2, 4, 6), (1, 2, 3, 4), (1, 2)))


class Classical:
    """A standard setting with the classical receiver, usable like a trained pair."""

    def __init__(self, bits, pilots, groups):
        self.bits, self.table = bits, standard_table(bits, pilots, groups)
        # With neural=False, the untrained network is never used
        self.receiver = NeuralDecoder(bits, 4, 1, 1)

    def encoder(self, context):
        return self.table.expand(len(context), *self.table.shape)

    def decoder(self, *inputs):
        return self.receiver(*inputs, neural=False)


class Rule(Classical):
    """The standard signal that follows the channel, with the classical receiver."""

    def __init__(self, settings):
        super().__init__(settings.bits_per_symbol, 2, 1)
        self.encoder = StandardEncoder(settings)


def context_of(channels):
    """What the base station has measured."""
    return context_vector(channels.delay_spread_s, channels.max_doppler_hz, channels.sinr_db)


@torch.no_grad()
def grid_rate(pair, channels, seed):
    """Rate of each device in the simplified channel of the training."""
    torch.manual_seed(seed)
    context = context_of(channels)
    table = pair.encoder(context)
    bits = torch.randint(0, 2, (*channels.response.shape, pair.bits))
    received = receive(send(table, bits), channels)
    return rate(pair.decoder(received, table, measured_noise(channels), context,
                             channels.statistics), bits).numpy()


@torch.no_grad()
def link_llrs(pair, bits, condition, config, seed, assumed=None, residual_frequency_hz=0.0):
    """Send ``bits`` through the complete uplink. Returns the LLRs.

    The seed fixes the channel, so different waveforms meet the same devices. As in the
    standard link, the timing and frequency error of each device is known, except for
    ``residual_frequency_hz``. ``assumed`` is what the base station believes about the
    channel, if that is different from the truth.
    """
    system, devices = config.system, len(bits)
    known = draw_batch(np.random.default_rng(0), config, [assumed or condition], devices,
                       config.training.terms(config.system))
    context = context_of(known)
    table = pair.encoder(context)
    grid = send(table, bits).numpy().astype(complex)
    phases = scrambling(*grid.shape[1:])
    grid = grid * phases
    output = transmit_uplink(np.random.default_rng(seed), modulate(grid, system),
                             condition, config)
    samples = frequency_offset(output.received,
                               residual_frequency_hz - output.frequency_offset_hz,
                               system.sample_rate_hz)
    received = demodulate(samples, system)
    index = np.arange(system.num_subcarriers)
    slope = np.exp(2j * np.pi * index * system.subcarrier_spacing_hz
                   * output.timing_error_s[:, None, None])
    received = received * slope

    # Average power of the disturbance: what is left after the true signal is removed.
    # One free factor for each symbol takes out the common phase of the oscillator.
    wanted = true_channel(output, system) * grid
    factor = (np.sum(received * wanted.conj(), axis=-1, keepdims=True)
              / (np.sum(np.abs(wanted) ** 2, axis=-1, keepdims=True) + 1e-12))
    noise = np.mean(np.abs(received - factor * wanted) ** 2, axis=(1, 2), keepdims=True)
    # The factor also removes one part in num_subcarriers of the disturbance itself
    noise = noise / (1 - 1 / system.num_subcarriers)
    return pair.decoder(
        torch.tensor(received * phases.conj(), dtype=torch.complex64), table,
        torch.tensor(np.broadcast_to(noise, received.shape).copy(), dtype=torch.float32),
        context, known.statistics)


def link_rate(pair, condition, config, devices, seed, **mismatch):
    """Rate of each device in the complete uplink."""
    bits = random_bits(pair, config, devices, seed)
    return rate(link_llrs(pair, bits, condition, config, seed, **mismatch), bits).numpy()


def same_channels(config, condition, devices, seed) -> GridChannels:
    """Channels for ``grid_rate``. The same seed gives the same channels."""
    return draw_batch(np.random.default_rng(seed), config, [condition], devices,
                      config.training.terms(config.system))


def calibration(llrs, bits, edges=(0.5, 0.6, 0.7, 0.8, 0.9, 0.97, 1.0)):
    """Claimed and real share of correct bits, for groups of equal claimed certainty."""
    claimed = torch.sigmoid(llrs.abs()).flatten()
    right = ((llrs < 0) == (bits == 1)).float().flatten()
    rows = []
    for low, high in zip(edges[:-1], edges[1:]):
        chosen = (claimed >= low) & (claimed <= high if high == 1 else claimed < high)
        if chosen.sum() > 0:
            rows.append((claimed[chosen].mean().item(), right[chosen].mean().item(),
                         int(chosen.sum())))
    return rows


def random_bits(pair, config, devices, seed):
    """Random bits for every position of the slot."""
    torch.manual_seed(seed)
    return torch.randint(0, 2, (devices, config.system.num_ofdm_symbols,
                                config.system.num_subcarriers, pair.bits))


def carries_data(table):
    """Which bits change the signal: false for pilots. Shape (symbols, combs, bits)."""
    points = torch.arange(table.shape[-1])
    order = int(np.log2(len(points)))
    return torch.stack([(table - table[..., points ^ (1 << place)]).abs().amax(-1) > 1e-6
                        for place in range(order - 1, -1, -1)], -1)


def block_errors(llrs, bits, used, sizes, iterations, seed):
    """Failed transport blocks for each block size, shape (sizes, devices).

    ``used`` marks the bits that carry data. One received slot serves all sizes: the
    coded bits are scrambled so that the sent bits result. The receiver removes the
    scrambling, which changes only the signs of the LLRs. All waveforms use the same
    random interleaver and code.
    """
    rng = np.random.default_rng(seed)
    places = rng.permutation(np.flatnonzero(used))
    soft = llrs.reshape(len(llrs), -1)[:, places]
    sent = bits.reshape(len(bits), -1)[:, places].astype(int)
    failed = []
    for size in sizes:
        code = TransportBlockCode(size, size / len(places), 1, len(places))
        data = rng.integers(0, 2, (len(bits), size), np.uint8)
        scrambling_bits = code.encode(data).astype(int) ^ sent
        buffer = code.new_buffer(len(bits))
        code.combine(buffer, soft * (1 - 2 * scrambling_bits))
        decoded, correct = code.decode(buffer, iterations)
        failed.append(~correct | np.any(decoded != data, axis=1))
    return np.array(failed)


def used_places(pair, condition, config):
    """Positions and bits of the slot that carry data, for one condition."""
    context = context_of(same_channels(config, condition, 1, 0))
    with torch.no_grad():
        used = carries_data(pair.encoder(context)[0])
    return spread_over_grid(used[None], config.system.num_subcarriers)[0].numpy().ravel()


def transmitted_grid(pair, context, slots, num_subcarriers, seed):
    """Scrambled grids as the device sends them, for PAPR and ACLR."""
    torch.manual_seed(seed)
    with torch.no_grad():
        table = pair.encoder(context.expand(slots, -1))
        bits = torch.randint(0, 2, (slots, table.shape[1], num_subcarriers, pair.bits))
        return send(table, bits).numpy() * scrambling(table.shape[1], num_subcarriers)
