# Author: Rajib Dash
"""How much do fewer pilots help for different packet sizes?

Uses the transport block size formula of TS 38.214. It counts at most 156 data
positions in a resource block. With no pilots there are 168, so 12 of them bring no
extra data unless the standard changes.
"""

from adaptive_waveform.phy.modulation import mcs_table, transport_block_size

PILOT_SYMBOLS = (2, 1, 0)
MCS_INDICES = (5, 13, 22)        # QPSK, 16QAM and 64QAM examples
PACKETS = {"voice-like packet": 320, "small message": 1000, "part of a large upload": 12000}
FULL_BAND = 51                   # Resource blocks


def data_elements(pilots):
    """Data positions in one resource block of a full slot."""
    return 12 * (14 - pilots)


def blocks_needed(bits, pilots, mcs, largest=273):
    """Smallest number of resource blocks that carries the packet in one slot."""
    return next(blocks for blocks in range(1, largest + 1)
                if transport_block_size(data_elements(pilots), blocks, mcs) >= bits)


def main():
    """Print the block size for the full band and the blocks needed for each packet."""
    for index in MCS_INDICES:
        mcs = mcs_table(False)[index]
        sizes = [transport_block_size(data_elements(p), FULL_BAND, mcs) for p in PILOT_SYMBOLS]
        print(f"MCS {index}, {2 ** mcs.modulation_order}-point constellation")
        print(f"  Bits in one slot with 2, 1 and 0 pilot symbols: {sizes}, gain "
              + ", ".join(f"{100 * (size / sizes[0] - 1):.1f}%" for size in sizes[1:]))
        for name, bits in PACKETS.items():
            print(f"  Resource blocks for a {name} of {bits} bits: "
                  f"{[blocks_needed(bits, p, mcs) for p in PILOT_SYMBOLS]}")


if __name__ == "__main__":
    main()
