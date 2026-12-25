# Author: Rajib Dash
"""The standard 5G uplink data channel with CP-OFDM or DFT-s-OFDM.

Both waveforms use the same resource blocks, pilot positions, coding and power. They
differ in the DFT before the subcarriers, in the pilot sequence and in the MCS table.
"""

import numpy as np

from adaptive_waveform.phy import reference_signals as dmrs
from adaptive_waveform.phy.coding import TransportBlockCode
from adaptive_waveform.phy.modulation import (
    modulate, scrambling_bits, soft_bits, transport_block_size)

SUBCARRIERS_PER_PRB = 12


class Pusch:
    """Turns transport blocks into the grid of a slot, and equalized symbols into LLRs."""

    def __init__(self, system, mcs, transform_precoding=False, num_dmrs_symbols=2,
                 cdm_groups_without_data=2):
        if system.num_ofdm_symbols != dmrs.SYMBOLS_PER_SLOT:
            raise ValueError("The pilot positions need a slot of 14 symbols")
        num_prb, rest = divmod(system.num_subcarriers, SUBCARRIERS_PER_PRB)
        if rest:
            raise ValueError("The PUSCH uses whole resource blocks")
        if transform_precoding:
            if cdm_groups_without_data != 2:
                raise ValueError("DFT-s-OFDM has no data in the pilot symbols")
            # TS 38.211 clause 6.3.1.4: the DFT size may only have the factors 2, 3 and 5
            for factor in (2, 3, 5):
                while num_prb % factor == 0:
                    num_prb //= factor
            if num_prb != 1:
                raise ValueError("DFT-s-OFDM needs a number of resource blocks 2^a 3^b 5^c")
            num_prb = system.num_subcarriers // SUBCARRIERS_PER_PRB
        self.system, self.mcs = system, mcs
        self.transform_precoding = transform_precoding
        self.pilot_symbols = np.array(dmrs.POSITIONS[num_dmrs_symbols])
        self.cdm_groups_without_data = cdm_groups_without_data
        # True for every grid position with data
        self.data = np.ones((system.num_ofdm_symbols, system.num_subcarriers), bool)
        self.data[self.pilot_symbols, ::2] = False
        if cdm_groups_without_data == 2:
            self.data[self.pilot_symbols] = False

        count = system.num_subcarriers // 2
        self.pilots = np.stack([
            dmrs.pilots_dft_s_ofdm(count) if transform_precoding
            else dmrs.pilots_cp_ofdm(count, symbol)
            for symbol in self.pilot_symbols]) * dmrs.AMPLITUDE[cdm_groups_without_data]

        per_prb = int(self.data.sum()) // num_prb
        size = transport_block_size(per_prb, num_prb, mcs)
        coded_bits = per_prb * num_prb * mcs.modulation_order
        self.code = TransportBlockCode(size, mcs.code_rate, mcs.modulation_order, coded_bits)
        self._scrambling = scrambling_bits(coded_bits)

    @property
    def transport_block_size(self):
        """Data bits in one slot."""
        return self.code.transport_block_size

    def grid(self, bits, version=0):
        """Grid of one slot, shape (batch, symbols, subcarriers), with an average power of 1."""
        coded = self.code.encode(bits, version) ^ self._scrambling
        data = modulate(coded, self.mcs.modulation_order)
        # Frequency first, then time
        if self.transform_precoding:
            data = np.fft.fft(self._by_symbol(data), norm="ortho").reshape(len(bits), -1)
        grid = np.zeros((len(bits), self.system.num_ofdm_symbols,
                         self.system.num_subcarriers), complex)
        grid[:, self.data] = data
        grid[:, self.pilot_symbols, ::2] = self.pilots
        return grid

    def _by_symbol(self, values):
        """One row for each OFDM symbol. Only for DFT-s-OFDM, whose data symbols are full."""
        return values.reshape(len(values), -1, self.system.num_subcarriers)

    def llrs(self, combined, gain):
        """Soft bits from the output of the matched filter.

        ``combined`` is conj(h) y / noise, summed over the receive antennas, and ``gain``
        is |h|^2 / noise, which is the SINR. Both have the shape (batch, data positions).
        """
        if self.transform_precoding:
            # MMSE equalizer. After the inverse DFT, all symbols see the average quality.
            combined, gain = self._by_symbol(combined), self._by_symbol(gain)
            quality = np.mean(gain / (1 + gain), axis=-1, keepdims=True)
            symbols = np.fft.ifft(combined / (1 + gain), norm="ortho") / quality
            noise = (1 - quality) / quality
        else:
            symbols, noise = combined / gain, 1 / gain
        values = soft_bits(symbols, noise, self.mcs.modulation_order)
        return values.reshape(len(combined), -1) * (1 - 2.0 * self._scrambling)

    def effective_sinr_db(self, gain):
        """One SINR for each slot, with the same capacity as the varying SINR of its symbols."""
        if self.transform_precoding:
            gain = self._by_symbol(gain)
            quality = np.mean(gain / (1 + gain), axis=-1)
            gain = quality / (1 - quality)
        capacity = np.log2(1 + gain).reshape(len(gain), -1).mean(axis=1)
        return 10 * np.log10(2 ** capacity - 1)
