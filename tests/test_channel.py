# Author: Rajib Dash
"""Channel tests against theory: power, fading, SINR, impairments and context."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from adaptive_waveform.channel import impairments
from adaptive_waveform.channel.blockage import blockage_loss_db
from adaptive_waveform.channel.dataset import SPLITS, load_split, make_split, save_split
from adaptive_waveform.channel.interference import interference_and_noise_power
from adaptive_waveform.channel.models import PROFILES, draw_channels
from adaptive_waveform.channel.uplink import (
    Condition,
    grid_conditions,
    poor_conditions,
    transmit_uplink,
)
from adaptive_waveform.config import InterferenceConfig, load_config
from adaptive_waveform.context import estimate_context
from adaptive_waveform.phy.ofdm import demodulate, modulate, random_qpsk

CONFIG = load_config(Path(__file__).parents[1] / "configs")
SYSTEM = CONFIG.system
SYMBOL_S = SYSTEM.symbol_samples / SYSTEM.sample_rate_hz
SUBCARRIERS_HZ = (np.arange(SYSTEM.num_subcarriers) - SYSTEM.num_subcarriers // 2) \
    * SYSTEM.subcarrier_spacing_hz


def slot(rng, batch):
    """Random QPSK grids and their time samples."""
    shape = (batch, SYSTEM.num_ofdm_symbols, SYSTEM.num_subcarriers)
    grid = random_qpsk(rng, shape)
    return grid, modulate(grid, SYSTEM)


def test_ofdm_round_trip_and_power():
    """Demodulation undoes modulation, and the power is 1."""
    grid, samples = slot(np.random.default_rng(0), 4)
    np.testing.assert_allclose(demodulate(samples, SYSTEM), grid, atol=1e-12)
    assert np.mean(np.abs(samples) ** 2) == pytest.approx(1, rel=0.02)


@pytest.mark.parametrize("name", PROFILES)
def test_profile_has_unit_delay_spread(name):
    """Catches typing errors in the TR 38.901 tables, which are normalized to 1."""
    delay, power = PROFILES[name][:, 0], 10 ** (PROFILES[name][:, 1] / 10)
    mean = np.average(delay, weights=power)
    assert np.sqrt(np.average((delay - mean) ** 2, weights=power)) == pytest.approx(1, abs=0.01)


def test_fading_statistics():
    """Path power, time correlation and Rayleigh fading follow theory."""
    doppler = 1000.0
    channels = draw_channels(np.random.default_rng(1), 4000, 100e-9, doppler)
    lags = np.array([0, 1e-4, 2e-4, 3.827e-4])  # The last is the first zero of J0
    gains = channels.path_gains(lags)
    np.testing.assert_allclose(np.mean(np.abs(gains[..., 0]) ** 2, 0), channels.powers, rtol=0.1)
    correlation = np.mean(np.sum(gains[..., :1].conj() * gains, 1), 0)
    # J0(2 pi f t) at these lags
    np.testing.assert_allclose(correlation, [1, 0.9037, 0.6425, 0.0], atol=0.03)
    # Rayleigh fading: E|g|^4 = 2 (E|g|^2)^2
    path = np.abs(gains[:, 5, 0]) ** 2
    assert np.mean(path ** 2) / np.mean(path) ** 2 == pytest.approx(2, abs=0.2)


def test_time_domain_channel_matches_frequency_response():
    """Two independent ways to calculate the channel give the same result."""
    rng = np.random.default_rng(2)
    grid, samples = slot(rng, 3)
    channels = draw_channels(rng, 3, 100e-9, 0.0)
    received = demodulate(channels.apply(samples, SYSTEM.sample_rate_hz), SYSTEM)
    expected = channels.frequency_response([0.0], SUBCARRIERS_HZ) * grid
    error = np.mean(np.abs(received - expected) ** 2) / np.mean(np.abs(expected) ** 2)
    assert 10 * np.log10(error) < -35


@pytest.mark.parametrize("kind", ["none", "neighbouring_cell"])
@pytest.mark.parametrize("sinr_db", [-5, 10])
def test_sinr_on_used_subcarriers(kind, sinr_db):
    """The SINR after the FFT is the configured one, with and without interference."""
    rng = np.random.default_rng(3)
    config = replace(CONFIG, channel=replace(
        CONFIG.channel, interference=InterferenceConfig(kind, 6.0)))
    grid, samples = slot(rng, 100)
    output = transmit_uplink(rng, samples, Condition(0, 300, sinr_db), config,
                             with_impairments=False)
    wanted = output.channels.frequency_response([0.0], SUBCARRIERS_HZ) * grid
    disturbance = np.mean(np.abs(demodulate(output.received, SYSTEM) - wanted) ** 2)
    # The mean wanted power is 1 by design, so fading of the sample is not included
    assert -10 * np.log10(disturbance) == pytest.approx(sinr_db, abs=0.4)


def test_interference_to_noise_ratio():
    """The split keeps both the INR and the SINR."""
    interference, noise = interference_and_noise_power(
        2.0, 3.0, InterferenceConfig("neighbouring_cell", 6.0))
    assert 10 * np.log10(interference / noise) == pytest.approx(6)
    assert 10 * np.log10(2.0 / (interference + noise)) == pytest.approx(3)


def test_impairments():
    """Amplifier limit, frequency rotation and phase noise growth."""
    rng = np.random.default_rng(4)
    _, samples = slot(rng, 200)
    amplified = impairments.power_amplifier(samples, CONFIG.impairments.power_amplifier)
    limit = 10 ** (CONFIG.impairments.power_amplifier.input_backoff_db / 20)
    assert np.abs(amplified).max() < limit * 1.05 < np.abs(samples).max()

    rate = SYSTEM.sample_rate_hz
    ones = np.ones((200, 15344), complex)
    shifted = impairments.frequency_offset(ones[:1], [350.0], rate)
    assert np.angle(shifted[0, 3072] / shifted[0, 0]) == pytest.approx(
        2 * np.pi * 350 * 3072 / rate)
    # The variance of random-walk phase grows as 2 pi x linewidth x time
    noisy = impairments.phase_noise(rng, ones, 50.0, rate)
    assert np.var(np.angle(noisy[:, -1])) == pytest.approx(
        2 * np.pi * 50 * 15344 / rate, rel=0.3)


@pytest.mark.parametrize("speed", [30, 100])
@pytest.mark.parametrize("delay_ns", [30, 300])
def test_context_estimate_from_noisy_channel(speed, delay_ns):
    """The estimate is within 10% at 10 dB SINR."""
    rng = np.random.default_rng(5)
    doppler = SYSTEM.max_doppler_hz(speed)
    channels = draw_channels(rng, 1000, delay_ns * 1e-9, doppler)
    clean = channels.frequency_response(np.arange(14) * SYMBOL_S, SUBCARRIERS_HZ[::4])
    noise = (rng.normal(size=clean.shape) + 1j * rng.normal(size=clean.shape)) / np.sqrt(20)
    context = estimate_context(clean + noise, 4 * SYSTEM.subcarrier_spacing_hz, SYMBOL_S)
    assert context.delay_spread_s == pytest.approx(delay_ns * 1e-9, rel=0.1)
    assert context.max_doppler_hz == pytest.approx(doppler, rel=0.1)
    assert context.sinr_db == pytest.approx(10, abs=0.5)


def test_same_seed_gives_same_result_and_splits_do_not_overlap():
    """Results are reproducible, and held-out points stay unseen."""
    _, samples = slot(np.random.default_rng(6), 2)
    condition = Condition(100, 300, 10)
    first, second = (transmit_uplink(np.random.default_rng(7), samples, condition, CONFIG)
                     for _ in range(2))
    np.testing.assert_array_equal(first.received, second.received)
    training, held_out, unseen = (set(grid_conditions(CONFIG.channel, split))
                                  for split in SPLITS)
    assert held_out and unseen
    assert not training & held_out and not training & unseen
    assert not {c.profile for c in training} & {c.profile for c in unseen}


def test_dataset_round_trip_and_split(tmp_path):
    """Saving and loading keeps the channels."""
    training = make_split(CONFIG, "training", 3, seed=1)
    held_out = make_split(CONFIG, "held_out", 3, seed=1)
    assert {key[1:] for key in held_out} == set(CONFIG.channel.held_out)
    assert not set(training) & set(held_out)
    save_split(tmp_path / "set.npz", training)
    loaded = load_split(tmp_path / "set.npz")
    assert set(loaded) == set(training)
    for pair, channels in training.items():
        np.testing.assert_allclose(loaded[pair].path_gains([0, 1e-3]),
                                   channels.path_gains([0, 1e-3]), atol=1e-4)


def test_poor_conditions_are_outside_the_grid():
    """Poor channels must not be part of the training range."""
    grid = CONFIG.channel
    for condition in poor_conditions(grid).values():
        assert (condition.sinr_db < min(grid.sinr_db)
                or condition.delay_spread_ns > max(grid.delay_spread_ns))


def test_condition_can_set_its_own_interference_level():
    """No value means the level of the configuration file."""
    _, samples = slot(np.random.default_rng(8), 2)
    outputs = [transmit_uplink(np.random.default_rng(9), samples,
                               Condition(0, 30, 0, inr_db), CONFIG, False).received
               for inr_db in (None, CONFIG.channel.interference.inr_db, 20)]
    np.testing.assert_array_equal(outputs[0], outputs[1])
    assert not np.allclose(outputs[0], outputs[2])


def test_direct_path_does_not_fade():
    """Power variation follows Ricean theory for a direct part d and a scattered part s."""
    for name in ("TDL-C", "TDL-D", "TDL-E"):
        channels = draw_channels(np.random.default_rng(10), 5000, 100e-9, 350.0, name)
        power = np.abs(channels.frequency_response([0.0], [0.0])) ** 2
        direct = channels.powers[channels.direct].sum()
        scattered = 1 - direct
        assert np.mean(power) == pytest.approx(1, abs=0.05)
        assert np.std(power) == pytest.approx(
            np.sqrt(2 * direct * scattered + scattered ** 2), rel=0.1)


def test_lost_signal_never_looks_usable():
    """Pure noise gives NaN or a very low SINR. Both make the agent leave normal use."""
    rng = np.random.default_rng(12)
    for _ in range(20):
        noise = rng.normal(size=(1, 14, 612)) + 1j * rng.normal(size=(1, 14, 612))
        sinr_db = estimate_context(noise, SYSTEM.subcarrier_spacing_hz, SYMBOL_S).sinr_db
        assert np.isnan(sinr_db) or sinr_db < CONFIG.agent.min_sinr_db - 5


def test_slot_has_the_standard_length_and_a_longer_first_cp():
    """One slot at 30 kHz lasts 0.5 ms. Each CP repeats the end of its symbol."""
    _, samples = slot(np.random.default_rng(11), 1)
    assert samples.shape[-1] / SYSTEM.sample_rate_hz == pytest.approx(0.5e-3)
    first = SYSTEM.first_cp_length_samples
    np.testing.assert_allclose(samples[0, :first],
                               samples[0, SYSTEM.fft_size:SYSTEM.fft_size + first], atol=1e-12)
    second = first + SYSTEM.fft_size
    cp = SYSTEM.cp_length_samples
    np.testing.assert_allclose(
        samples[0, second:second + cp],
        samples[0, second + SYSTEM.fft_size:second + SYSTEM.fft_size + cp], atol=1e-12)


def test_blockage_falls_and_returns():
    """No loss before and after, full depth in the middle."""
    blockage = CONFIG.channel.blockage
    end = 100 + blockage.duration_ms
    loss = blockage_loss_db([0, 100, 100 + blockage.transition_ms / 2, 250, end,
                             end + blockage.transition_ms], 100, blockage)
    full = blockage.depth_db
    np.testing.assert_allclose(loss, [0, 0, full / 2, full, full, 0])


def test_second_slot_continues_the_same_channel():
    """A static device sees the same channel later. Its hardware errors stay the same too."""
    rng = np.random.default_rng(30)
    _, samples = slot(rng, 2)
    first = transmit_uplink(rng, samples, Condition(0, 100, 60), CONFIG)
    second = transmit_uplink(rng, samples, Condition(0, 100, 60), CONFIG,
                             previous=first, start_s=5e-3)
    assert second.channels is first.channels
    np.testing.assert_array_equal(second.frequency_offset_hz, first.frequency_offset_hz)
    np.testing.assert_array_equal(second.timing_error_s, first.timing_error_s)


def test_start_time_moves_along_the_fading_channel():
    """One long signal equals two parts, if the second starts later."""
    rng = np.random.default_rng(31)
    channels = draw_channels(rng, 1, 0.0, 1000.0)  # No delay, so no overlap at the cut
    samples = random_qpsk(rng, (1, 4096))
    rate = SYSTEM.sample_rate_hz
    whole = channels.apply(samples, rate)
    later = channels.apply(samples[:, 2048:], rate, start_s=2048 / rate)
    np.testing.assert_allclose(later, whole[:, 2048:], atol=1e-9)


def test_unsupported_input_is_rejected():
    rng = np.random.default_rng(32)
    _, samples = slot(rng, 1)
    with pytest.raises(ValueError, match="one slot"):
        transmit_uplink(rng, samples[:, :-1], Condition(3, 100, 10), CONFIG)
    arrays = replace(CONFIG, system=replace(SYSTEM, num_rx_antennas=2))
    with pytest.raises(NotImplementedError):
        transmit_uplink(rng, samples, Condition(3, 100, 10), arrays)
    with pytest.raises(ValueError, match="3 times"):
        estimate_context(np.ones((1, 2, 10)), 30e3, SYMBOL_S)
