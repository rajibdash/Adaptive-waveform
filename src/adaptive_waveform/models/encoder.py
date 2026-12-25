# Author: Rajib Dash
"""The learned waveform: one table of signal points for each position in the slot.

A position is an OFDM symbol and an even or odd subcarrier. The bits of a position select
one point of its table. Pilots, QAM and all mixtures are special cases: a position whose
points are all equal is a pilot, and points around an offset are data on top of a pilot.
The device needs only the finished table, so sending costs no neural computation.
"""

import numpy as np
import torch
from torch import nn

from adaptive_waveform.phy.modulation import gold_sequence, modulate
from adaptive_waveform.phy.reference_signals import AMPLITUDE, POSITIONS

SYMBOLS = 14
COMBS = 2          # Even and odd subcarriers
CONTEXT_SIZE = 3
# Only scale the inputs of the networks to a convenient size. No limits of the system.
DELAY_SCALE_S, DOPPLER_SCALE_HZ, SINR_SCALE_DB = 1e-7, 600.0, 12.5


def context_vector(delay_spread_s, max_doppler_hz, sinr_db):
    """The three measured values, scaled to about -1 to 1. Shape (batch, 3)."""
    delay = torch.log10(torch.clamp(delay_spread_s, min=1e-9) / DELAY_SCALE_S)
    doppler = max_doppler_hz / DOPPLER_SCALE_HZ - 1
    return torch.stack([delay, doppler, sinr_db / SINR_SCALE_DB - 1], dim=-1)


def standard_table(bits_per_symbol, num_dmrs_symbols=2, cdm_groups_without_data=2):
    """CP-OFDM with QAM and DM-RS as a table, shape (symbols, combs, points)."""
    count = 2 ** bits_per_symbol
    bits = (np.arange(count)[:, None] >> np.arange(bits_per_symbol - 1, -1, -1)) & 1
    table = np.tile(modulate(bits, bits_per_symbol).ravel(), (SYMBOLS, COMBS, 1))
    pilots = list(POSITIONS[num_dmrs_symbols])
    table[pilots, 0] = AMPLITUDE[cdm_groups_without_data]
    if cdm_groups_without_data == 2:
        table[pilots, 1] = 0
    return torch.tensor(table, dtype=torch.complex64)


def padded_table(order, bits_per_symbol, pilots):
    """A lower QAM order in a table with more points. The last bits have no effect.

    They carry no information, so the rate is exactly the rate of the lower order.
    """
    return standard_table(order, pilots, 1).repeat_interleave(
        2 ** (bits_per_symbol - order), dim=-1)


def normalize(table):
    """Average power 1 in every OFDM symbol, as for the standard signal."""
    power = table.abs().square().mean(dim=(-1, -2), keepdim=True)
    return table / torch.sqrt(power + 1e-9)


class StandardEncoder(nn.Module):
    """The best standard signal for each context. Nothing is learned.

    Data is sent between the pilots. The limits in ``training.yaml`` say which QAM
    order is used and when a third pilot symbol is added.
    ``scripts/check_standard_choice.py`` compares this rule with all standard settings.
    """

    def __init__(self, settings):
        super().__init__()
        self.limits = settings
        order = settings.bits_per_symbol
        tables = [padded_table(min(order, limit), order, pilots)
                  for limit in (2, 4, 6) for pilots in (2, 3)]
        self.register_buffer("tables", torch.stack(tables), persistent=False)

    def forward(self, context):
        doppler_hz = (context[:, 1] + 1) * DOPPLER_SCALE_HZ
        sinr_db = (context[:, 2] + 1) * SINR_SCALE_DB
        more_pilots = ((doppler_hz > self.limits.standard_third_pilot_doppler_hz)
                       | (sinr_db > self.limits.standard_third_pilot_sinr_db))
        # 0 for QPSK, 1 for 16QAM, 2 for 64QAM
        order = ((sinr_db > self.limits.standard_16qam_sinr_db).long()
                 + (sinr_db > self.limits.standard_64qam_sinr_db).long())
        return self.tables[2 * order + more_pilots.long()]


class LearnedEncoder(nn.Module):
    """A learned table, either the same for all channels or following the context."""

    def __init__(self, bits_per_symbol, width, adaptive):
        super().__init__()
        self.adaptive = adaptive
        # Training starts near a good standard signal. The small random part allows
        # the points of a pilot to separate, which they could not do if exactly equal.
        start = standard_table(bits_per_symbol, 3, 1)
        self.base = nn.Parameter(torch.view_as_real(start + 0.1 * torch.randn_like(start)))
        self.shape = start.shape
        if adaptive:
            self.network = nn.Sequential(
                nn.Linear(CONTEXT_SIZE, width), nn.SiLU(), nn.Linear(width, width), nn.SiLU(),
                nn.Linear(width, self.base.numel()))
            nn.init.zeros_(self.network[-1].weight)
            nn.init.zeros_(self.network[-1].bias)

    def forward(self, context):
        """Tables of shape (batch, symbols, combs, points)."""
        table = self.base.expand(len(context), *self.base.shape)
        if self.adaptive:
            table = table + self.network(context).view(table.shape)
        return normalize(torch.view_as_complex(table.contiguous()))


def scrambling(symbols, subcarriers):
    """Known pseudo-random phase of each grid position, one of the four QPSK phases.

    Without it, equal pilots on all subcarriers would add up to a very high peak. The
    sequence is the one of 5G (TS 38.211 clause 5.2.1). The sender multiplies by it and
    the receiver by its conjugate, so the networks never see it.
    """
    signs = 1.0 - 2.0 * gold_sequence(1, 2 * symbols * subcarriers)
    return ((signs[::2] + 1j * signs[1::2]) / np.sqrt(2)).reshape(symbols, subcarriers)


def spread_over_grid(per_comb, num_subcarriers):
    """Repeat values of shape (batch, symbols, combs, ...) over all subcarriers."""
    return per_comb.repeat(1, 1, num_subcarriers // COMBS, *[1] * (per_comb.dim() - 3))


def send(table, bits):
    """Grid of one slot from bits of shape (batch, symbols, subcarriers, bits per symbol)."""
    weights = 2 ** torch.arange(bits.shape[-1] - 1, -1, -1)
    index = (bits.long() * weights).sum(-1, keepdim=True)
    return spread_over_grid(table, bits.shape[2]).gather(-1, index).squeeze(-1)
