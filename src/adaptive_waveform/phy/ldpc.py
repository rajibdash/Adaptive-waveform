# Author: Rajib Dash
"""LDPC encoder and decoder for the 5G base graphs, 3GPP TS 38.212 clause 5.3.2.

A codeword consists of columns of Z bits. Each non-zero element of the base graph
connects one column to one row of Z parity checks, with a cyclic shift. All columns
are handled here. The first two are never transmitted, which ``coding.py`` takes care of.
"""

from functools import lru_cache
from importlib.resources import files

import numpy as np

# TS 38.212 Table 5.3.2-1. The position in the tuple is the set index.
LIFTING_SIZES = (
    (2, 4, 8, 16, 32, 64, 128, 256), (3, 6, 12, 24, 48, 96, 192, 384),
    (5, 10, 20, 40, 80, 160, 320), (7, 14, 28, 56, 112, 224),
    (9, 18, 36, 72, 144, 288), (11, 22, 44, 88, 176, 352),
    (13, 26, 52, 104, 208), (15, 30, 60, 120, 240))
INFORMATION_COLUMNS = {1: 22, 2: 10}
TOTAL_COLUMNS = {1: 68, 2: 52}
CORE_ROWS = 4  # The first rows have connected parity bits, the others one parity bit each
# Range of certainties in the check rule. Outside of it, 32-bit numbers lose all precision.
MIN_CERTAINTY, MAX_CERTAINTY = 1e-6, 30.0


@lru_cache(maxsize=None)
def _table():
    text = files("adaptive_waveform.phy").joinpath("ldpc_base_graphs.csv").read_text("utf-8")
    return np.array([[int(x) for x in line.split(",")]
                     for line in text.splitlines() if not line.startswith("#")])


@lru_cache(maxsize=16)
def rows(base_graph, lifting_size):
    """For each row of the base graph: its columns and their shifts."""
    set_index = next(i for i, sizes in enumerate(LIFTING_SIZES) if lifting_size in sizes)
    table = _table()[_table()[:, 0] == base_graph]
    result = []
    for row in range(table[:, 1].max() + 1):
        entries = table[table[:, 1] == row]
        result.append((entries[:, 2], entries[:, 3 + set_index] % lifting_size))
    return result


def _shifted(columns, shift):
    """Multiply by the identity matrix whose rows are shifted right by ``shift``."""
    return np.roll(columns, -int(shift), axis=-1)


def encode(bits, base_graph, lifting_size):
    """Add the parity bits. ``bits`` has the shape (blocks, information bits)."""
    graph = rows(base_graph, lifting_size)
    information = INFORMATION_COLUMNS[base_graph]
    word = np.zeros((len(bits), TOTAL_COLUMNS[base_graph], lifting_size), np.uint8)
    word[:, :information] = bits.reshape(len(bits), information, lifting_size)

    def known_sum(row, known):
        """XOR of the columns of a row that are already known."""
        total = np.zeros((len(bits), lifting_size), np.uint8)
        for column, shift in zip(*graph[row]):
            if known(column):
                total ^= _shifted(word[:, column], shift)
        return total

    # Adding the four core rows cancels all parity columns except one shifted copy of the first
    total = np.zeros((len(bits), lifting_size), np.uint8)
    remaining = set()
    for row in range(CORE_ROWS):
        total ^= known_sum(row, lambda column: column < information)
        for column, shift in zip(*graph[row]):
            if column >= information:
                remaining ^= {(int(column), int(shift))}
    (first, shift), = remaining
    word[:, first] = np.roll(total, shift, axis=-1)

    # Every other row now has exactly one unknown column, with shift 0
    done = set(range(information)) | {first}
    waiting = list(range(len(graph)))
    while waiting:
        for row in list(waiting):
            unknown = [int(c) for c in graph[row][0] if int(c) not in done]
            if len(unknown) > 1:
                continue
            if unknown:
                word[:, unknown[0]] = known_sum(row, lambda column: column in done)
                done.add(unknown[0])
            waiting.remove(row)
    return word.reshape(len(bits), -1)


def parity_errors(word, base_graph, lifting_size):
    """Number of failed parity checks for each codeword."""
    columns = word.reshape(len(word), -1, lifting_size)
    errors = np.zeros(len(word), int)
    for indices, shifts in rows(base_graph, lifting_size):
        check = np.zeros((len(word), lifting_size), np.uint8)
        for column, shift in zip(indices, shifts):
            check ^= _shifted(columns[:, column], shift)
        errors += check.sum(-1, dtype=int)
    return errors


@lru_cache(maxsize=16)
def _positions(base_graph, lifting_size):
    """Codeword positions used by each row, shape (columns in the row, Z)."""
    offsets = np.arange(lifting_size)
    return [np.asarray(columns)[:, None] * lifting_size
            + (offsets + np.asarray(shifts)[:, None]) % lifting_size
            for columns, shifts in rows(base_graph, lifting_size)]


def _doubt(certainty):
    """Turns certainty into doubt, and doubt back into certainty.

    The doubts of several bits in one check simply add up. The function is its own inverse.
    """
    return -np.log(np.tanh(np.clip(certainty, MIN_CERTAINTY, MAX_CERTAINTY) / 2))


def decode(llrs, base_graph, lifting_size, iterations=20):
    """Layered decoder with the exact check rule (sum-product). Returns hard decisions
    for the whole codeword.

    The common min-sum shortcut is not used: it loses accuracy if many bits are very
    uncertain, and this would favour waveforms with fewer bits for each grid position.

    ``llrs`` has the shape (blocks, codeword bits). Positive means 0. A value of zero
    means that nothing is known about this bit.
    """
    beliefs = np.asarray(llrs, np.float32).T.copy()  # (codeword bits, blocks)
    information = INFORMATION_COLUMNS[base_graph]
    positions = _positions(base_graph, lifting_size)
    # A later row only helps if its own parity bit was received. Skipping the others
    # does not change the result, but saves most of the time at high code rates.
    parity = beliefs[(information + CORE_ROWS) * lifting_size:]
    received = np.any(parity.reshape(-1, lifting_size * beliefs.shape[1]) != 0, axis=1)
    active = list(range(CORE_ROWS)) + [CORE_ROWS + int(i) for i in np.flatnonzero(received)]

    result = np.zeros(beliefs.shape, np.uint8)
    blocks = np.arange(beliefs.shape[1])
    messages = {row: np.zeros((*positions[row].shape, len(blocks)), np.float32)
                for row in active}
    for _ in range(iterations):
        satisfied = np.ones(len(blocks), bool)
        for row in active:
            index = positions[row]
            current = beliefs[index]
            # Parity before the update. Odd means that this check still fails.
            odd = np.logical_xor.reduce(current < 0, axis=0)
            satisfied &= ~odd.any(axis=0)
            # Remove what this check said before, so that it does not confirm itself
            incoming = current - messages[row]
            negative = incoming < 0
            # Each bit gets the certainty that follows from the *other* bits of the check
            doubt = _doubt(np.abs(incoming))
            size = _doubt(doubt.sum(axis=0) - doubt)
            flip = negative ^ np.logical_xor.reduce(negative, axis=0)
            np.negative(size, out=size, where=flip)
            messages[row] = size
            beliefs[index] = incoming + size
        # Finished codewords leave the calculation
        result[:, blocks[satisfied]] = beliefs[:, satisfied] < 0
        keep = ~satisfied
        blocks, beliefs = blocks[keep], beliefs[:, keep]
        if not len(blocks):
            return result.T
        messages = {row: value[..., keep] for row, value in messages.items()}
    result[:, blocks] = beliefs < 0
    return result.T
