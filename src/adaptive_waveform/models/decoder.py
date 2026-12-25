# Author: Rajib Dash
"""The neural decoder: channel estimate, soft bits, and networks that correct them.

It works in passes. Each pass estimates the channel from what is known about the sent
signal, calculates soft bits, and corrects them with a small network. The first pass knows
only the average of each table, which is the pilot part. The next one also uses the soft
bits of the pass before, so data positions help to estimate the channel.
"""

import math

import torch
from torch import nn

from adaptive_waveform.models.encoder import CONTEXT_SIZE, spread_over_grid


# The network may change the certainty of a soft bit by a factor of up to exp(2), about 7
MAX_LOG_SCALE = 2.0


def power(values):
    """Squared absolute value. Much faster than ``abs() ** 2``, which needs a square root."""
    return values.real.square() + values.imag.square()


def estimate_channel(received, mean, variance, noise, basis, powers, residual):
    """LMMSE estimate when the sent values are known only with an uncertainty.

    ``basis`` (batch, positions, terms) and ``powers`` (batch, terms) describe the channel
    statistics. ``variance`` is the uncertainty of the sent values. All others have the
    shape (batch, positions). Returns the channel and the power of its error.
    """
    # Unknown data and the part of the channel outside the basis act like noise
    total = noise + variance + residual * (power(mean))
    weighted = basis * (mean / total)[..., None]
    normal = basis.mH @ (basis * (power(mean) / total)[..., None])
    inverse = torch.linalg.inv(normal + torch.diag_embed(1 / powers).to(normal.dtype))
    estimate = basis @ (inverse @ (weighted.mH @ received[..., None]))
    error = ((basis @ inverse) * basis.conj()).sum(-1).real
    return estimate[..., 0], error + residual


def bit_labels(points):
    """Bits of each point, first bit most significant. Shape (points, bits)."""
    order = int(math.log2(points))
    return ((torch.arange(points)[:, None] >> torch.arange(order - 1, -1, -1)) & 1).float()


def soft_bits(received, channel, disturbance, table):
    """LLRs of each bit. ``disturbance`` (batch, positions, points) depends on the point."""
    distance = power(received[..., None] - channel[..., None] * table)
    metric = -distance / disturbance - torch.log(disturbance)
    probability = torch.softmax(metric, -1)
    # Column by column, the probability that a bit is 1. The small number limits the
    # certainty instead of dividing by zero.
    one = probability @ bit_labels(table.shape[-1])
    zero = probability @ (1 - bit_labels(table.shape[-1]))
    return torch.log(zero + 1e-6) - torch.log(one + 1e-6)


def expected_symbols(llrs, table):
    """Average and uncertainty of the sent value, given the soft bits."""
    # For independent bits, the probability of a point is proportional to exp(-sum(LLR))
    # over its bits that are 1
    probability = torch.softmax(-llrs @ bit_labels(table.shape[-1]).T, -1)
    mean = (probability * table).sum(-1)
    variance = (probability * power(table)).sum(-1) - power(mean)
    return mean, torch.clamp(variance, min=0)


class Block(nn.Module):
    """Two convolutions over time and frequency with a shortcut."""

    def __init__(self, width):
        super().__init__()
        self.layers = nn.Sequential(
            nn.GroupNorm(4, width), nn.SiLU(), nn.Conv2d(width, width, 3, padding=1),
            nn.SiLU(), nn.Conv2d(width, width, 3, padding=1))

    def forward(self, values):
        return values + self.layers(values)


class NeuralDecoder(nn.Module):
    """Soft bits from the received grid. Works for any number of subcarriers."""

    def __init__(self, bits_per_symbol, width, blocks, passes):
        super().__init__()
        features = 2 * bits_per_symbol + 8 + CONTEXT_SIZE
        self.networks = nn.ModuleList()
        for _ in range(passes):
            last = nn.Conv2d(width, 2 * bits_per_symbol, 1)
            # At the start the network changes nothing: no correction, scale 1
            nn.init.zeros_(last.weight)
            nn.init.zeros_(last.bias)
            self.networks.append(nn.Sequential(
                nn.Conv2d(features, width, 3, padding=1),
                *[Block(width) for _ in range(blocks)], last))

    def forward(self, received, table, noise, context, statistics, neural=True):
        """LLRs of shape (batch, symbols, subcarriers, bits per symbol).

        ``neural=False`` gives the classical receiver with one pass.
        """
        batch, symbols, subcarriers = received.shape
        shape = (batch, symbols, subcarriers)
        full = spread_over_grid(table, subcarriers).reshape(batch, -1, table.shape[-1])
        flat = received.reshape(batch, -1)
        noise_flat = noise.reshape(batch, -1)
        mean = full.mean(-1)
        variance = power(full).mean(-1) - power(mean)
        pilot, spread = mean, variance
        previous = torch.zeros(*shape, int(math.log2(table.shape[-1])))
        for network in self.networks:
            channel, error = estimate_channel(flat, mean, variance, noise_flat, *statistics)
            # The channel error disturbs strong points more than weak ones
            disturbance = noise_flat[..., None] + error[..., None] * power(full)
            llrs = soft_bits(flat, channel, disturbance, full).reshape(*shape, -1)
            if not neural:
                return llrs
            gain = power(channel) + error
            equalized = flat * channel.conj() / (gain + noise_flat)
            time = torch.linspace(-1, 1, symbols)[:, None].expand(symbols, subcarriers)
            maps = [equalized.real, equalized.imag, torch.log(gain / noise_flat + 1e-3) / 3,
                    torch.log(error / noise_flat + 1e-3) / 3, pilot.real, pilot.imag, spread]
            maps = [m.reshape(shape) for m in maps] + [time.expand(shape)]
            features = torch.cat([
                torch.tanh(llrs / 8), torch.tanh(previous / 8), torch.stack(maps, -1),
                context[:, None, None].expand(*shape, CONTEXT_SIZE)], -1)
            output = network(features.permute(0, 3, 1, 2)).permute(0, 2, 3, 1)
            shift, scale = output.chunk(2, -1)
            # Without a limit, a single huge factor made the gradient infinite in training
            llrs = llrs * torch.exp(MAX_LOG_SCALE * torch.tanh(scale / MAX_LOG_SCALE)) + shift
            previous = llrs
            mean, variance = expected_symbols(llrs.reshape(batch, -1, llrs.shape[-1]), full)
        return llrs
