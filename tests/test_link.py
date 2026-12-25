# Author: Rajib Dash
"""Pilots, both standard waveforms, the receiver, HARQ and link adaptation."""

import math
from dataclasses import replace

import numpy as np
import pytest

from adaptive_waveform.channel.uplink import Condition, transmit_uplink
from adaptive_waveform.config import ConfigError, load_config
from adaptive_waveform.link.adaptation import OuterLoop, run_adaptive, select_mcs
from adaptive_waveform.link.simulate import Link, LinkResult, link_config, true_channel
from adaptive_waveform.phy import reference_signals as dmrs
from adaptive_waveform.phy.modulation import Mcs, mcs_table
from adaptive_waveform.phy.ofdm import demodulate, modulate
from adaptive_waveform.phy.pusch import Pusch

CONFIG = load_config()
QUIET = replace(CONFIG, channel=replace(CONFIG.channel, interference=replace(
    CONFIG.channel.interference, type="none")))
SMALL = 6  # Resource blocks, keeps the tests fast
# DFT-s-OFDM, CDM groups without data
WAVEFORMS = [(False, 2), (False, 1), (True, 2)]


def small_link(condition, mcs=Mcs(2, 193), precoding=False, groups=2, **options):
    options = {"num_prb": SMALL, "with_impairments": False, **options}
    return Link(QUIET, condition, mcs, precoding, cdm_groups_without_data=groups, **options)


# --- Pilots


def test_pilots_have_constant_power():
    for count in (36, 144, 300):
        assert np.allclose(np.abs(dmrs.pilots_dft_s_ofdm(count)), 1)
        assert np.allclose(np.abs(dmrs.pilots_cp_ofdm(count, 2)), 1)
    assert not np.allclose(dmrs.pilots_cp_ofdm(36, 2), dmrs.pilots_cp_ofdm(36, 11))
    with pytest.raises(ValueError):
        dmrs.pilots_dft_s_ofdm(24)  # Needs another table of the standard


def test_low_papr_pilots_deserve_their_name():
    """The peak of the DFT-s-OFDM pilot is much lower than that of the QPSK pilot."""
    system = link_config(CONFIG, 50).system
    peaks = []
    for precoding in (False, True):
        pusch = Pusch(system, Mcs(2, 193), precoding)
        grid = np.zeros((14, system.num_subcarriers), complex)
        grid[:, ::2] = pusch.pilots[0]
        power = np.abs(modulate(grid, system)) ** 2
        peaks.append(10 * np.log10(power.max() / power.mean()))
    assert peaks[1] < peaks[0] - 2


# --- Grid


@pytest.mark.parametrize("precoding, groups", WAVEFORMS)
@pytest.mark.parametrize("pilots", (1, 2, 3, 4))
def test_grid_positions_and_power(precoding, groups, pilots):
    system = link_config(CONFIG, 50).system
    pusch = Pusch(system, Mcs(2, 526), precoding, pilots, groups)
    bits = np.random.default_rng(0).integers(0, 2, (4, pusch.transport_block_size), np.uint8)
    grid = pusch.grid(bits)
    symbols = list(dmrs.POSITIONS[pilots])
    assert np.mean(np.abs(grid) ** 2) == pytest.approx(1, abs=0.01)
    assert np.allclose(grid[:, symbols, ::2], pusch.pilots)
    empty = np.all(grid[:, symbols, 1::2] == 0)
    assert empty == (groups == 2)
    # 12 subcarriers in each data symbol, plus 6 in each pilot symbol if they are shared
    assert pusch.data.sum() / 50 == 12 * (14 - pilots) + 6 * pilots * (groups == 1)


def test_impossible_settings_are_rejected():
    system = link_config(CONFIG, 50).system
    with pytest.raises(ValueError, match="2\\^a"):
        Pusch(link_config(CONFIG, 51).system, Mcs(2, 193), True)
    with pytest.raises(ValueError, match="pilot symbols"):
        Pusch(system, Mcs(2, 193), True, cdm_groups_without_data=1)
    with pytest.raises(ValueError, match="whole resource blocks"):
        Pusch(replace(system, num_subcarriers=601), Mcs(2, 193))
    with pytest.raises(ValueError, match="14 symbols"):
        Pusch(replace(system, num_ofdm_symbols=7), Mcs(2, 193))
    with pytest.raises(NotImplementedError):
        Link(CONFIG, Condition(3, 100, 10), Mcs(2, 193), num_rx=2)


# --- Receiver


@pytest.mark.parametrize("precoding, groups", WAVEFORMS)
def test_noise_measurement_and_channel_error_match_theory(precoding, groups):
    link = small_link(Condition(30, 100, 5), precoding=precoding, groups=groups, num_prb=24)
    rng, system = np.random.default_rng(1), link.config.system
    bits = rng.integers(0, 2, (60, link.pusch.transport_block_size), np.uint8)
    sent = modulate(link.pusch.grid(bits), system)
    output = transmit_uplink(rng, sent, link.condition, link.config, False)
    received = demodulate(output.received, system)
    noise, _ = link.receiver.noise(received)
    assert noise.mean() == pytest.approx(10 ** -0.5, rel=0.04)
    channel, error = link.receiver.estimate_channel(received, noise)
    measured = np.mean(np.abs(channel - true_channel(output, system)) ** 2)
    assert measured == pytest.approx(error.mean(), rel=0.15)


@pytest.mark.parametrize("precoding, groups", WAVEFORMS)
@pytest.mark.parametrize("mcs", (Mcs(2, 193), Mcs(4, 658), Mcs(6, 567)))
def test_blocks_arrive_with_all_hardware_errors(precoding, groups, mcs):
    link = Link(QUIET, Condition(3, 30, 40), mcs, precoding, SMALL,
                cdm_groups_without_data=groups)
    result = link.run(np.random.default_rng(2), 10)
    assert result.lost == 0


def test_known_channel_is_not_worse():
    link = small_link(Condition(100, 300, 2), Mcs(2, 526), num_prb=12)
    estimated = link.run(np.random.default_rng(3), 60)
    known = link.run(np.random.default_rng(3), 60, known_channel=True)
    assert known.first_failures <= estimated.first_failures


def test_error_rate_without_coding_agrees_with_the_reported_sinr():
    """For QPSK the bit error rate is Q(sqrt(SINR)), here for each data symbol."""
    link = small_link(Condition(3, 100, 3), num_rx=2)
    rng = np.random.default_rng(4)
    bits = rng.integers(0, 2, (60, link.pusch.transport_block_size), np.uint8)
    llrs, sinr, _ = link.send(rng, bits, known_channel=True)
    expected = np.mean([math.erfc(math.sqrt(value / 2)) / 2 for value in sinr.ravel()])
    measured = np.mean((llrs < 0) != link.pusch.code.encode(bits))
    assert measured == pytest.approx(expected, rel=0.08)


# --- HARQ


def test_repetitions_rescue_blocks():
    link = small_link(Condition(100, 100, -2), Mcs(2, 526))
    result = link.run(np.random.default_rng(5), 40)
    assert result.first_failures > 10
    assert result.lost < result.first_failures / 2
    assert result.blocks <= result.transmissions <= 4 * result.blocks


def test_link_result_counts():
    total = LinkResult(10, 4, 1, 16) + LinkResult(10, 0, 0, 10)
    assert total == LinkResult(20, 4, 1, 26)
    assert total.bler == 0.2
    assert total.throughput == 19 / 26


# --- Link adaptation


def test_outer_loop_settles_at_the_target():
    settings = replace(CONFIG.link, target_bler=0.1)
    loop, rng = OuterLoop(200, settings), np.random.default_rng(6)
    everyone, errors = np.arange(200), []
    for _ in range(600):
        # A simple link: an error becomes likely when the offset is above -5 dB
        failed = rng.random(200) < 1 / (1 + np.exp(-(loop.offset_db + 5)))
        loop.update(everyone, ~failed)
        errors.append(failed.mean())
    assert np.mean(errors[200:]) == pytest.approx(0.1, abs=0.01)


def test_outer_loop_stays_within_its_limit():
    loop = OuterLoop(1, CONFIG.link)
    for _ in range(100):
        loop.update(np.array([0]), np.array([False]))
    assert loop.offset_db[0] == -CONFIG.link.olla_max_offset_db


def test_mcs_selection():
    table = mcs_table(False)
    chosen = select_mcs(np.array([-30.0, 0.0, 10.0, 60.0]), table)
    assert chosen[0] == 0 and chosen[-1] == len(table) - 1
    for index, sinr in zip(chosen[1:3], (0.0, 10.0)):
        limit = np.log2(1 + 10 ** (sinr / 10))
        assert table[index].efficiency == max(m.efficiency for m in table
                                              if m.efficiency <= limit)


@pytest.mark.parametrize("precoding, groups", WAVEFORMS)
def test_adaptive_link_uses_a_good_channel(precoding, groups):
    def run(sinr_db):
        return run_adaptive(np.random.default_rng(7), QUIET, Condition(3, 30, sinr_db), 4, 10, 2,
                            transform_precoding=precoding, cdm_groups_without_data=groups,
                            num_prb=SMALL, with_impairments=False)
    weak, strong = run(0.0), run(20.0)
    assert strong.efficiency.mean() > 2 * weak.efficiency.mean()
    # No link can exceed the largest MCS
    assert strong.efficiency.max() <= mcs_table(precoding)[-1].efficiency
    assert 0 <= strong.bler <= 1


@pytest.mark.parametrize("change", (
    {"num_dmrs_symbols": 5}, {"cdm_groups_without_data": 0}, {"target_bler": 1.0},
    {"olla_step_down_db": 0}, {"olla_start_db": -99}, {"max_transmissions": 0}))
def test_invalid_link_settings(change):
    with pytest.raises(ConfigError):
        replace(CONFIG.link, **change)


def test_tracking_removes_the_loss_from_frequency_errors():
    """One pilot symbol cannot show a frequency error, so the receiver has to know it."""
    errors = replace(QUIET.impairments, phase_noise_linewidth_hz=0.0)
    sinr = []
    for track in (True, False):
        config = replace(QUIET, impairments=errors,
                         link=replace(QUIET.link, track_device_errors=track))
        link = Link(config, Condition(3, 100, 25), Mcs(2, 193), num_prb=SMALL,
                    num_dmrs_symbols=1)
        bits = np.zeros((20, link.pusch.transport_block_size), np.uint8)
        _, gain, _ = link.send(np.random.default_rng(8), bits)
        sinr.append(link.pusch.effective_sinr_db(gain).mean())
    assert sinr[0] > sinr[1] + 5
