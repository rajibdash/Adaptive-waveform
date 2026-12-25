# Author: Rajib Dash
"""Transport block processing: CRC, segmentation, rate matching and HARQ combining.

Follows 3GPP TS 38.212 clauses 5.1, 5.2.2, 5.4.2 and 6.2 for one layer, without
limited buffer rate matching. LLR = log(P(bit = 0) / P(bit = 1)).
"""

import math
from functools import lru_cache

import numpy as np

from adaptive_waveform.phy import ldpc

# Exponents of the generator polynomials, clause 5.1
CRC_POLYNOMIALS = {
    "24A": (24, 23, 18, 17, 14, 11, 10, 7, 6, 5, 4, 3, 1, 0),
    "24B": (24, 23, 6, 5, 1, 0),
    "16": (16, 12, 5, 0),
}
MAX_CODE_BLOCK = {1: 8448, 2: 3840}
# Table 5.4.2.1-2: start of each redundancy version, in columns of Z bits
REDUNDANCY_START = {1: (0, 17, 33, 56), 2: (0, 13, 25, 43)}
REDUNDANCY_ORDER = (0, 2, 3, 1)  # Order of the transmissions in TS 38.104 Table 8.2.1.1-1
KNOWN_ZERO = 1e4  # LLR of filler bits, which the receiver knows to be 0


@lru_cache(maxsize=64)
def _crc_matrix(count, name):
    """CRC of each single input bit. The CRC of a message is their XOR."""
    powers = CRC_POLYNOMIALS[name]
    length = powers[0]
    polynomial = sum(1 << p for p in powers)
    matrix = np.zeros((count, length), np.float32)
    remainder = polynomial ^ (1 << length)  # D^length modulo the polynomial
    for row in range(count - 1, -1, -1):
        matrix[row] = [(remainder >> bit) & 1 for bit in range(length - 1, -1, -1)]
        remainder <<= 1
        if remainder >> length:
            remainder ^= polynomial
    return matrix


def crc(bits, name):
    """Parity bits for each row of ``bits``."""
    return (bits.astype(np.float32) @ _crc_matrix(bits.shape[-1], name) % 2).astype(np.uint8)


class TransportBlockCode:
    """Coding of one transport block size at one code rate."""

    def __init__(self, transport_block_size, code_rate, modulation_order, coded_bits):
        self.transport_block_size = size = transport_block_size
        self.modulation_order = modulation_order
        self.coded_bits = coded_bits
        # Clause 6.2.2: small blocks and low rates use base graph 2
        small = size <= 292 or (size <= 3824 and code_rate <= 0.67) or code_rate <= 0.25
        self.base_graph = graph = 2 if small else 1
        self.block_crc = "24A" if size > 3824 else "16"

        # Clause 5.2.2: long blocks are split, and each part gets its own CRC
        total = size + CRC_POLYNOMIALS[self.block_crc][0]
        largest = MAX_CODE_BLOCK[graph]
        self.num_code_blocks = blocks = 1 if total <= largest else math.ceil(total / (largest - 24))
        self.code_block_crc = 24 if blocks > 1 else 0
        self.used_bits = (total + blocks * self.code_block_crc) // blocks
        if graph == 1:
            columns = 22
        else:
            columns = 10 if total > 640 else 9 if total > 560 else 8 if total > 192 else 6
        self.lifting_size = z = min(
            s for sizes in ldpc.LIFTING_SIZES for s in sizes if columns * s >= self.used_bits)
        self.information_bits = ldpc.INFORMATION_COLUMNS[graph] * z
        self.codeword_bits = ldpc.TOTAL_COLUMNS[graph] * z

        # Clause 5.4.2.1: the coded bits are shared as equally as possible
        symbols = coded_bits // modulation_order
        shares = [symbols // blocks + (r >= blocks - symbols % blocks) for r in range(blocks)]
        self.block_lengths = [share * modulation_order for share in shares]
        # Positions that may be sent: not the first two columns and not the filler bits
        sendable = np.arange(2 * z, self.codeword_bits)
        self._sendable = sendable[(sendable < self.used_bits)
                                  | (sendable >= self.information_bits)]

    @lru_cache(maxsize=16)
    def _selected(self, length, version):
        """Codeword position of each transmitted bit, after bit interleaving."""
        z = self.lifting_size
        start = (REDUNDANCY_START[self.base_graph][version] + 2) * z
        first = np.searchsorted(self._sendable, start)
        chosen = self._sendable[(first + np.arange(length)) % len(self._sendable)]
        # Clause 5.4.2.2: early bits, mostly data, go to the most reliable bits of a symbol
        return chosen.reshape(self.modulation_order, -1).T.ravel()

    def encode(self, bits, version=0):
        """Coded bits of one redundancy version, shape (batch, coded bits)."""
        batch, count = bits.shape
        if count != self.transport_block_size:
            raise ValueError("wrong transport block size")
        message = np.concatenate([bits, crc(bits, self.block_crc)], axis=1)
        parts = message.reshape(batch * self.num_code_blocks, -1)
        if self.code_block_crc:
            parts = np.concatenate([parts, crc(parts, "24B")], axis=1)
        padded = np.zeros((len(parts), self.information_bits), np.uint8)
        padded[:, :self.used_bits] = parts
        words = ldpc.encode(padded, self.base_graph, self.lifting_size)
        words = words.reshape(batch, self.num_code_blocks, -1)
        return np.concatenate([words[:, r][:, self._selected(length, version)]
                               for r, length in enumerate(self.block_lengths)], axis=1)

    def new_buffer(self, batch):
        """Empty soft buffer. It keeps the LLRs of all copies of a block."""
        buffer = np.zeros((batch, self.num_code_blocks, self.codeword_bits), np.float32)
        buffer[..., self.used_bits:self.information_bits] = KNOWN_ZERO
        return buffer

    def combine(self, buffer, llrs, version=0):
        """Add the LLRs of one received copy to the buffer."""
        start = 0
        window = len(self._sendable)
        for r, length in enumerate(self.block_lengths):
            positions = self._selected(length, version)
            values = llrs[:, start:start + length]
            if length <= window:
                buffer[:, r, positions] += values
            else:
                # At low rates the same bit is sent more than once in one copy
                for row, value in zip(buffer[:, r], values):
                    row += np.bincount(positions, value, self.codeword_bits)
            start += length

    def decode(self, buffer, iterations=20):
        """Return the decoded bits and whether the CRC is correct, for each block."""
        batch = len(buffer)
        words = ldpc.decode(buffer.reshape(-1, self.codeword_bits), self.base_graph,
                            self.lifting_size, iterations)
        parts = words[:, :self.used_bits]
        correct = np.ones(batch, bool)
        if self.code_block_crc:
            good = np.all(crc(parts[:, :-24], "24B") == parts[:, -24:], axis=1)
            correct &= good.reshape(batch, -1).all(axis=1)
            parts = parts[:, :-24]
        message = parts.reshape(batch, -1)
        bits, check = (message[:, :self.transport_block_size],
                       message[:, self.transport_block_size:])
        correct &= np.all(crc(bits, self.block_crc) == check, axis=1)
        return bits, correct
