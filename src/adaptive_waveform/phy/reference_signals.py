# Author: Rajib Dash
"""Pilots (DM-RS) of the PUSCH for one antenna port, 3GPP TS 38.211 clause 6.4.1.1.

Mapping type A, configuration type 1, first pilot in symbol 2, one symbol each. The
pilots use every second subcarrier (antenna port 0, CDM group 0). The other subcarriers
belong to CDM group 1. They are either empty, because another user may have pilots there
("2 CDM groups without data"), or they carry data of the same user ("1 group").
"""

import numpy as np

from adaptive_waveform.phy.modulation import gold_sequence

# Table 6.4.1.1.3-3 for a slot of 14 symbols: number of pilot symbols -> their positions
POSITIONS = {1: (2,), 2: (2, 11), 3: (2, 7, 11), 4: (2, 5, 8, 11)}
# TS 38.214 Table 6.2.2-1: when the other group is empty, its power goes to the pilots
AMPLITUDE = {1: 1.0, 2: np.sqrt(2)}
SYMBOLS_PER_SLOT = 14


def pilots_cp_ofdm(count, symbol, slot=0, scrambling_id=0):
    """QPSK pilots, clause 6.4.1.1.1.1 with n_SCID = 0."""
    initial = (2 ** 17 * (SYMBOLS_PER_SLOT * slot + symbol + 1) * (2 * scrambling_id + 1)
               + 2 * scrambling_id) % 2 ** 31
    signs = 1.0 - 2.0 * gold_sequence(initial, 2 * count)
    return (signs[::2] + 1j * signs[1::2]) / np.sqrt(2)


def pilots_dft_s_ofdm(count, group=0):
    """Pilots with a low PAPR, clause 5.2.2.1 without hopping (v = 0)."""
    if count < 36:
        raise ValueError("Shorter sequences need the tables of TS 38.211 clause 5.2.2.2")
    # The largest prime below the length gives a Zadoff-Chu sequence of constant power
    prime = next(n for n in range(count - 1, 1, -1)
                 if all(n % d for d in range(2, int(n ** 0.5) + 1)))
    root = int(prime * (group + 1) / 31 + 0.5)
    m = np.arange(count) % prime
    return np.exp(-1j * np.pi * root * m * (m + 1) / prime)
