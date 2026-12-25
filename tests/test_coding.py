# Author: Rajib Dash
"""Checks of LDPC coding, block sizes and modulation against 3GPP and theory."""

import math

import numpy as np
import pytest

from adaptive_waveform.phy import ldpc
from adaptive_waveform.phy.coding import REDUNDANCY_ORDER, TransportBlockCode, crc
from adaptive_waveform.phy.modulation import (Mcs, gold_sequence, mcs_table, modulate,
                                              scrambling_bits, soft_bits,
                                              transport_block_size)

# TS 38.104 Tables A.3-2, A.4-2 and A.5-2: resource blocks, bits per symbol, rate x 1024,
# payload, number of code blocks, code block size with CRC
REFERENCE_CHANNELS = [
    (51, 2, 193, 2792, 1, 2808), (24, 2, 193, 1320, 1, 1336), (106, 2, 193, 5768, 2, 2920),
    (273, 2, 193, 14856, 4, 3744), (51, 4, 658, 18960, 3, 6352), (24, 4, 658, 8968, 2, 4520),
    (273, 4, 658, 100392, 12, 8392), (51, 6, 567, 24576, 3, 8224),
    (106, 6, 567, 50184, 6, 8392), (273, 6, 567, 131176, 16, 8224)]
DATA_ELEMENTS = 144  # Per resource block, with 2 of 14 symbols used for DM-RS


def make_code(num_prb, mcs):
    size = transport_block_size(DATA_ELEMENTS, num_prb, mcs)
    return TransportBlockCode(size, mcs.code_rate, mcs.modulation_order,
                              DATA_ELEMENTS * num_prb * mcs.modulation_order)


def add_noise(rng, symbols, sinr_db):
    power = 10 ** (-sinr_db / 10)
    noise = rng.normal(size=(2, *symbols.shape)) * np.sqrt(power / 2)
    return symbols + noise[0] + 1j * noise[1], power


@pytest.mark.parametrize("prb, order, rate, payload, blocks, block_size", REFERENCE_CHANNELS)
def test_block_sizes_match_3gpp(prb, order, rate, payload, blocks, block_size):
    code = make_code(prb, Mcs(order, rate))
    assert code.transport_block_size == payload
    assert (code.num_code_blocks, code.used_bits) == (blocks, block_size)


@pytest.mark.parametrize("base_graph", (1, 2))
def test_every_code_fulfils_its_parity_checks(base_graph):
    rng = np.random.default_rng(1)
    for size in (z for sizes in ldpc.LIFTING_SIZES for z in sizes):
        bits = rng.integers(0, 2, (1, ldpc.INFORMATION_COLUMNS[base_graph] * size), np.uint8)
        word = ldpc.encode(bits, base_graph, size)
        assert not ldpc.parity_errors(word, base_graph, size).any()


@pytest.mark.parametrize("name", ("16", "24A", "24B"))
def test_crc_of_message_with_crc_is_zero(name):
    bits = np.random.default_rng(2).integers(0, 2, (3, 100), np.uint8)
    assert not crc(np.concatenate([bits, crc(bits, name)], axis=1), name).any()


@pytest.mark.parametrize("version", REDUNDANCY_ORDER)
def test_combined_copies_are_decoded(version):
    """Two copies in strong noise succeed where the first copy alone fails."""
    rng = np.random.default_rng(3)
    code = make_code(10, Mcs(4, 658))
    bits = rng.integers(0, 2, (4, code.transport_block_size), np.uint8)
    buffer = code.new_buffer(4)
    for number, sent in enumerate((0, version)):
        received, power = add_noise(rng, modulate(code.encode(bits, sent), 4), 7.0)
        code.combine(buffer, soft_bits(received, power, 4), sent)
        decoded, correct = code.decode(buffer)
        assert correct.all() == (number == 1)
    np.testing.assert_array_equal(decoded, bits)


@pytest.mark.parametrize("order, sinr_db", ((2, 6.0), (4, 12.0), (6, 17.0)))
def test_bit_errors_match_theory(order, sinr_db):
    """Uncoded bit error rate of Gray-coded square QAM in white noise."""
    rng = np.random.default_rng(4)
    bits = rng.integers(0, 2, (1, 1_200_000), np.uint8)
    symbols = modulate(bits, order)
    assert np.mean(np.abs(symbols) ** 2) == pytest.approx(1, abs=0.01)
    received, power = add_noise(rng, symbols, sinr_db)
    llrs = soft_bits(received, power, order)
    levels = 2 ** (order // 2)
    distance = math.sqrt(3 / (levels ** 2 - 1) / power)

    def tail(x):
        return 0.5 * math.erfc(x / math.sqrt(2))

    # Exact expression for one axis: average over all bits and decision borders
    expected = 0.0
    for k in range(1, order // 2 + 1):
        for i in range(int((1 - 2 ** -k) * levels)):
            sign = (-1) ** (i * 2 ** (k - 1) // levels)
            weight = 2 ** (k - 1) - math.floor(i * 2 ** (k - 1) / levels + 0.5)
            expected += 2 / levels * sign * weight * tail((2 * i + 1) * distance)
    expected /= order // 2
    assert np.mean((llrs < 0) != bits) == pytest.approx(expected, rel=0.05)
    # Honest soft bits: the claimed error probability equals the real one
    assert np.mean(1 / (1 + np.exp(np.abs(llrs.astype(float))))) == pytest.approx(expected, rel=0.05)


def test_mcs_tables():
    assert len(mcs_table(False)) == 29 and len(mcs_table(True)) == 28
    for table in (mcs_table(False), mcs_table(True)):
        assert table[-1] == Mcs(6, 948)
    # The DFT-s-OFDM table has no step backwards at the change to 64QAM
    rates = [mcs.efficiency for mcs in mcs_table(True)]
    assert rates == sorted(rates)


def test_low_rate_repeats_bits_in_one_copy():
    """More coded bits than the codeword has: repeated bits add up in the buffer."""
    rng = np.random.default_rng(5)
    code = TransportBlockCode(24, 0.03, 2, 800)
    bits = rng.integers(0, 2, (3, 24), np.uint8)
    received, power = add_noise(rng, modulate(code.encode(bits), 2), -5.0)
    buffer = code.new_buffer(3)
    code.combine(buffer, soft_bits(received, power, 2))
    decoded, correct = code.decode(buffer)
    assert correct.all()
    np.testing.assert_array_equal(decoded, bits)


def test_check_rule_agrees_with_the_exact_formula():
    certainty = np.array([0.02, 0.5, 1.7, 6.0], np.float32)
    doubt = ldpc._doubt(certainty)
    for i in range(len(certainty)):
        others = np.delete(certainty, i)
        exact = 2 * np.arctanh(np.prod(np.tanh(others / 2)))
        assert ldpc._doubt(doubt.sum() - doubt[i]) == pytest.approx(exact, rel=1e-3)


def test_uncertain_bits_are_decoded_close_to_the_limit():
    """1.5 dB above the Shannon limit at a low code rate. The min-sum shortcut, which was
    used before, loses about one block in five here."""
    rng = np.random.default_rng(1)
    size, sent = 672, 2496
    code = TransportBlockCode(size, size / sent, 1, sent)
    bits = rng.integers(0, 2, (100, size), np.uint8)
    noise = 1 / ((2 ** (2 * size / sent) - 1) * 10 ** 0.15)
    received = 1 - 2.0 * code.encode(bits) + rng.normal(scale=noise ** 0.5, size=(100, sent))
    buffer = code.new_buffer(100)
    code.combine(buffer, (2 * received / noise).astype(np.float32))
    decoded, correct = code.decode(buffer)
    assert np.mean(~correct | np.any(decoded != bits, axis=1)) <= 0.05


def test_pure_noise_is_reported_as_failure():
    rng = np.random.default_rng(6)
    code = make_code(5, Mcs(2, 193))
    buffer = code.new_buffer(20)
    code.combine(buffer, rng.normal(size=(20, code.coded_bits)).astype(np.float32))
    assert not code.decode(buffer, iterations=5)[1].any()


def test_wrong_block_size_is_rejected():
    with pytest.raises(ValueError):
        make_code(5, Mcs(2, 193)).encode(np.zeros((1, 10), np.uint8))


def test_block_size_never_falls_with_a_higher_mcs():
    for prb in (1, 5, 24, 51, 273):
        sizes = [transport_block_size(DATA_ELEMENTS, prb, mcs) for mcs in mcs_table(True)]
        assert sizes == sorted(sizes)


def test_gold_sequence_follows_its_definition():
    """Compared with a direct bit-by-bit version of TS 38.211 clause 5.2.1."""
    start, count = 12345, 300
    first, second = [1] + [0] * 30, [(start >> i) & 1 for i in range(31)]
    for n in range(1600 + count):
        first.append(first[n + 3] ^ first[n])
        second.append(second[n + 3] ^ second[n + 2] ^ second[n + 1] ^ second[n])
    expected = [a ^ b for a, b in zip(first, second)][1600:1600 + count]
    assert gold_sequence(start, count).tolist() == expected
    assert scrambling_bits(count, device_id=2, cell_id=3).tolist() == gold_sequence(
        2 * 2 ** 15 + 3, count).tolist()
