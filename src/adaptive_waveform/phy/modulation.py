# Author: Rajib Dash
"""QAM symbols, soft bits, scrambling, and the MCS and block size tables.

Modulation follows 3GPP TS 38.211 clause 5.1, tables and sizes TS 38.214 clauses
5.1.3 and 6.1.4. LLR = log(P(bit = 0) / P(bit = 1)).
"""

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

# (modulation order, code rate x 1024) for each MCS index
# TS 38.214 Table 5.1.3.1-1, used for CP-OFDM
MCS_CP_OFDM = (
    (2, 120), (2, 157), (2, 193), (2, 251), (2, 308), (2, 379), (2, 449), (2, 526),
    (2, 602), (2, 679), (4, 340), (4, 378), (4, 434), (4, 490), (4, 553), (4, 616),
    (4, 658), (6, 438), (6, 466), (6, 517), (6, 567), (6, 616), (6, 666), (6, 719),
    (6, 772), (6, 822), (6, 873), (6, 910), (6, 948))
# TS 38.214 Table 6.1.4.1-1, used for DFT-s-OFDM. MCS 0 and 1 without pi/2-BPSK (q = 2).
MCS_DFT_S_OFDM = MCS_CP_OFDM[:17] + MCS_CP_OFDM[18:]

# TS 38.214 Table 5.1.3.2-1: block sizes up to 3824 bits
BLOCK_SIZES = (
    24, 32, 40, 48, 56, 64, 72, 80, 88, 96, 104, 112, 120, 128, 136, 144, 152, 160, 168,
    176, 184, 192, 208, 224, 240, 256, 272, 288, 304, 320, 336, 352, 368, 384, 408, 432,
    456, 480, 504, 528, 552, 576, 608, 640, 672, 704, 736, 768, 808, 848, 888, 928, 984,
    1032, 1064, 1128, 1160, 1192, 1224, 1256, 1288, 1320, 1352, 1416, 1480, 1544, 1608,
    1672, 1736, 1800, 1864, 1928, 2024, 2088, 2152, 2216, 2280, 2408, 2472, 2536, 2600,
    2664, 2728, 2792, 2856, 2976, 3104, 3240, 3368, 3496, 3624, 3752, 3824)


@dataclass(frozen=True)
class Mcs:
    """Modulation and coding scheme."""

    modulation_order: int  # Bits per symbol
    rate_x1024: int

    @property
    def code_rate(self):
        return self.rate_x1024 / 1024

    @property
    def efficiency(self):
        """Data bits per symbol."""
        return self.modulation_order * self.code_rate


def mcs_table(transform_precoding):
    """All MCS of a waveform, from robust to fast."""
    return [Mcs(*row) for row in (MCS_DFT_S_OFDM if transform_precoding else MCS_CP_OFDM)]


def transport_block_size(data_elements_per_prb, num_prb, mcs):
    """TS 38.214 clause 5.1.3.2, for one layer and no extra overhead."""
    elements = min(156, data_elements_per_prb) * num_prb
    # Exact fraction first, so that rounding errors cannot change the size
    information = elements * mcs.rate_x1024 * mcs.modulation_order / 1024
    if information <= 3824:
        step = 2 ** max(3, math.floor(math.log2(information)) - 6)
        quantized = max(24, step * math.floor(information / step))
        return next(size for size in BLOCK_SIZES if size >= quantized)
    step = 2 ** (math.floor(math.log2(information - 24)) - 5)
    quantized = max(3840, step * math.floor((information - 24) / step + 0.5))
    if mcs.rate_x1024 <= 256:
        blocks = math.ceil((quantized + 24) / 3816)
    elif quantized > 8424:
        blocks = math.ceil((quantized + 24) / 8424)
    else:
        blocks = 1
    return 8 * blocks * math.ceil((quantized + 24) / (8 * blocks)) - 24


@lru_cache(maxsize=8)
def _amplitudes(bits_per_axis):
    """Amplitude of each bit pattern on one axis, and the patterns."""
    patterns = (np.arange(2 ** bits_per_axis)[:, None]
                >> np.arange(bits_per_axis - 1, -1, -1)) & 1
    signs = 1 - 2 * patterns
    level = signs[:, -1].astype(float)
    # 38.211 builds the level from the inside: s1 (4 - s2 (2 - s3)) for 64QAM
    for column in range(bits_per_axis - 2, -1, -1):
        level = signs[:, column] * (2 ** (bits_per_axis - 1 - column) - level)
    return level / np.sqrt(2 * np.mean(level ** 2)), patterns


def modulate(bits, order):
    """Unit-power QAM symbols from bits of shape (..., count)."""
    half = order // 2
    groups = bits.reshape(*bits.shape[:-1], -1, half, 2)  # Even bits: real, odd bits: imaginary
    index = np.tensordot(groups, 1 << np.arange(half - 1, -1, -1), axes=([-2], [0]))
    level = _amplitudes(half)[0]
    return level[index[..., 0]] + 1j * level[index[..., 1]]


def soft_bits(symbols, noise_power, order):
    """Exact LLRs. ``noise_power`` is the complex noise power of each symbol."""
    level, patterns = _amplitudes(order // 2)
    noise = np.broadcast_to(noise_power, symbols.shape)[..., None]
    result = np.empty((*symbols.shape, order // 2, 2), np.float32)
    for axis, values in enumerate((symbols.real, symbols.imag)):
        metric = -(values[..., None] - level) ** 2 / noise
        metric -= metric.max(axis=-1, keepdims=True)  # Keeps the exponent in a safe range
        likelihood = np.exp(metric)
        for bit in range(order // 2):
            ones = patterns[:, bit] == 1
            tiny = 1e-30  # Limits the certainty instead of dividing by zero
            result[..., bit, axis] = (np.log(likelihood[..., ~ones].sum(-1) + tiny)
                                      - np.log(likelihood[..., ones].sum(-1) + tiny))
    return result.reshape(*symbols.shape[:-1], -1)


@lru_cache(maxsize=256)
def gold_sequence(initial, count):
    """Pseudo-random bits, TS 38.211 clause 5.2.1."""
    skip = 1600
    total = skip + count + 31
    first, second = np.zeros(total, np.uint8), np.zeros(total, np.uint8)
    first[0] = 1
    second[:31] = [(initial >> i) & 1 for i in range(31)]
    # The recursion looks back at least 28 places, so 28 new bits can be made at once
    for n in range(0, total - 31, 28):
        end = min(n + 28, total - 31)
        size = end - n
        first[n + 31:end + 31] = first[n + 3:n + 3 + size] ^ first[n:end]
        second[n + 31:end + 31] = (second[n + 3:n + 3 + size] ^ second[n + 2:n + 2 + size]
                                   ^ second[n + 1:n + 1 + size] ^ second[n:end])
    return (first ^ second)[skip:skip + count]


def scrambling_bits(count, device_id=1, cell_id=0):
    """Scrambling of the PUSCH, TS 38.211 clause 6.3.1.1. It hides regular patterns."""
    return gold_sequence(device_id * 2 ** 15 + cell_id, count)
