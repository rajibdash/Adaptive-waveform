# Author: Rajib Dash
"""Compares the simplified channel of the training, and the link used for the evaluation,
with the complete uplink. Skipped where PyTorch is not installed."""

import importlib.util
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import yaml

torch = pytest.importorskip("torch")

from adaptive_waveform.channel.uplink import Condition, transmit_uplink  # noqa: E402
from adaptive_waveform.config import load_config  # noqa: E402
from adaptive_waveform.link.simulate import Link, link_config, true_channel  # noqa: E402
from adaptive_waveform.models import decoder  # noqa: E402
from adaptive_waveform.phy.modulation import Mcs  # noqa: E402
from adaptive_waveform.phy.ofdm import demodulate, modulate, random_qpsk  # noqa: E402
from adaptive_waveform.phy.lmmse import ChannelStatistics  # noqa: E402
from adaptive_waveform.training import evaluation  # noqa: E402
from adaptive_waveform.training.channel import (  # noqa: E402
    Variation, amplifier_distortion, channel_basis, draw_batch)

CONFIG = link_config(load_config(), 4)


def quiet(**changes):
    """No interference, no timing and frequency error, and other hardware changes."""
    return replace(
        CONFIG,
        impairments=replace(CONFIG.impairments, max_frequency_error_ppm=0.0,
                            max_timing_error_samples=0, **changes),
        channel=replace(CONFIG.channel, interference=replace(
            CONFIG.channel.interference, type="none")))


def through_uplink(config, condition, devices):
    """Sent grid, received grid and true channel of the complete uplink."""
    rng = np.random.default_rng(3)
    grid = random_qpsk(rng, (devices, 14, config.system.num_subcarriers))
    output = transmit_uplink(rng, modulate(grid, config.system), condition, config)
    return grid, demodulate(output.received, config.system), true_channel(output, config.system)


@pytest.mark.parametrize("blocks", (1, 4, 51))
def test_enough_terms_for_every_bandwidth(blocks):
    """What the basis leaves out must be far below the noise at the highest SINR."""
    config = link_config(load_config(), blocks)
    statistics = ChannelStatistics.of(Condition(100, 300, 10), config, True)
    left = channel_basis(statistics, config.system, config.training.terms(config.system))[2]
    assert left.mean() < 0.3 * 10 ** (-config.training.sinr_db[1] / 10)


def test_changed_hardware_reaches_the_channel():
    condition = Condition(0, 30, 100)
    hardware = CONFIG.impairments

    def draw(**changes):
        variation = Variation(condition, replace(hardware, **changes.pop("hardware", {})),
                              changes.pop("residual", 0.0))
        return draw_batch(np.random.default_rng(1), quiet(), [condition], 50, 20, [variation])
    normal, noisy = draw(), draw(hardware={"phase_noise_linewidth_hz": 200.0})
    assert noisy.noise.mean() > 1.5 * normal.noise.mean()
    weak = replace(hardware.power_amplifier, input_backoff_db=5.0)
    assert draw(hardware={"power_amplifier": weak}).noise.mean() > normal.noise.mean()
    # A frequency error turns the channel by the expected angle from symbol to symbol
    still = {"phase_noise_linewidth_hz": 0.0}
    response = draw(hardware=still, residual=100.0).response.numpy()
    angle = np.angle(np.sum(response[:, 1:] * response[:, :-1].conj()))
    symbol = CONFIG.system.symbol_samples / CONFIG.system.sample_rate_hz
    assert angle == pytest.approx(2 * np.pi * 100 * symbol, rel=0.01)


@pytest.mark.parametrize("speed", (3, 100))
def test_disturbance_inside_a_symbol(speed):
    """Amplifier, phase noise and Doppler: the calculated noise is the simulated one."""
    config, condition = quiet(), Condition(speed, 30, 100)  # 100 dB: no other noise
    grid, received, channel = through_uplink(config, condition, 300)
    wanted = channel * grid
    factor = (np.sum(received * wanted.conj(), -1, keepdims=True)
              / np.sum(np.abs(wanted) ** 2, -1, keepdims=True))
    simulated = (np.sum(np.abs(received - factor * wanted) ** 2)
                 / np.sum(np.abs(factor * wanted) ** 2))
    channels = draw_batch(np.random.default_rng(4), config, [condition], 300, 20)
    calculated = (channels.noise.mean() / channels.response.abs().square().mean()).item()
    assert calculated == pytest.approx(simulated, rel=0.15)


def test_phase_change_between_symbols():
    """The oscillator turns the symbols against each other as in the complete uplink."""
    config, condition = quiet(), Condition(0, 30, 100)  # Speed 0: only the oscillator
    grid, received, channel = through_uplink(config, condition, 400)
    phase = np.sum(received * (channel * grid).conj(), -1)
    simulated = np.angle(phase[:, 1:] * phase[:, :-1].conj()).var()
    response = draw_batch(np.random.default_rng(4), config, [condition], 400,
                          20).response.numpy()
    turn = np.sum(response[:, 1:] * response[:, :-1].conj(), -1)
    assert np.angle(turn).var() == pytest.approx(simulated, rel=0.1)


def test_amplifier_distortion_follows_the_configuration():
    amplifier = CONFIG.impairments.power_amplifier
    values = [amplifier_distortion(replace(amplifier, input_backoff_db=backoff), CONFIG.system)
              for backoff in (5.0, 8.0, 30.0)]
    assert values[0] > values[1] > values[2]
    assert values[2] < 1e-6  # Far below its limit, the amplifier is linear


def test_basis_describes_the_channel():
    """The chosen patterns and the rest together contain the complete channel power."""
    condition = Condition(100, 300, 10)
    statistics = ChannelStatistics.of(condition, quiet(), True)
    terms = CONFIG.training.channel_terms
    basis, powers, residual = channel_basis(statistics, CONFIG.system, terms)
    assert np.allclose(basis.conj().T @ basis, np.eye(terms), atol=1e-8)
    assert np.allclose(np.abs(basis) ** 2 @ powers + residual, 1, atol=1e-4)
    # The fastest channel with the longest delay needs the most terms
    assert residual.mean() < 0.01


@pytest.mark.parametrize("speed,sinr", ((3, 15), (100, 15), (30, 5)))
def test_classical_receiver_equals_the_standard_link(speed, sinr, monkeypatch):
    """The comparison must not weaken the standard receiver of the project.

    There is one intended difference: here the error of the channel estimate counts more
    for strong points of the constellation. The standard link uses the average. With the
    average here as well, both rates must agree. The exact weight may only help.
    """
    condition, devices, seed = Condition(speed, 100, sinr), 150, 5

    def rate():
        return evaluation.link_rate(
            evaluation.Classical(6, 2, 1), condition, CONFIG, devices, seed).mean()
    exact = rate()
    original = decoder.soft_bits
    monkeypatch.setattr(decoder, "soft_bits", lambda received, channel, disturbance, table:
                        original(received, channel, disturbance.mean(-1, keepdim=True), table))
    averaged = rate()
    link = Link(load_config(), condition, Mcs(6, 567), num_prb=4, num_dmrs_symbols=2,
                cdm_groups_without_data=1)
    bits = np.random.default_rng(0).integers(
        0, 2, (devices, link.pusch.transport_block_size), np.uint8)
    # The same seed gives the same channels
    llrs, _, _ = link.send(np.random.default_rng(seed), bits)
    signs = 1 - 2.0 * link.pusch.code.encode(bits)
    lost = np.mean(np.logaddexp(0, -signs * llrs), axis=1) / np.log(2)
    theirs = (6 * (1 - lost) * link.pusch.data.mean()).mean()
    assert averaged == pytest.approx(theirs, rel=0.015)
    assert exact > averaged - 0.005


def test_training_channel_gives_the_rate_of_the_complete_uplink():
    pair, condition = evaluation.Classical(6, 2, 1), Condition(100, 100, 15)
    grid = evaluation.grid_rate(
        pair, evaluation.same_channels(CONFIG, condition, 600, 1), 1)
    link = evaluation.link_rate(pair, condition, CONFIG, 600, 2)
    # Different devices, so the difference contains chance
    error = np.hypot(grid.std(), link.std()) / np.sqrt(600)
    assert abs(grid.mean() - link.mean()) < 3 * error
    assert error < 0.03 * link.mean()


def test_calibration_finds_wrong_certainty():
    torch.manual_seed(0)
    bits = torch.randint(0, 2, (200000,))
    # LLRs of BPSK in noise of power 1 are exactly right
    llrs = 2 * ((1 - 2.0 * bits) + torch.randn(200000))
    for claimed, right, count in evaluation.calibration(llrs, bits):
        assert right == pytest.approx(claimed, abs=0.02) and count > 1000
    claimed, right, _ = evaluation.calibration(3 * llrs, bits)[2]
    assert claimed - right > 0.05


def test_only_data_positions_are_used_for_coding():
    condition = Condition(3, 100, 15)
    used = evaluation.used_places(evaluation.Classical(6, 2, 1), condition, CONFIG)
    # 48 subcarriers x 14 symbols, without the 2 x 24 pilots, 6 bits each
    assert used.sum() == (48 * 14 - 2 * 24) * 6
    # 16QAM at low SINR leaves two of the six bits unused
    rule = evaluation.Rule(CONFIG.training)
    used = evaluation.used_places(rule, Condition(3, 100, 0), CONFIG)
    assert used.sum() == (48 * 14 - 2 * 24) * 4


def test_block_errors_follow_the_rate():
    """In plain noise, the code fails above the capacity and works well below it."""
    rng = np.random.default_rng(0)
    bits = rng.integers(0, 2, (20, 4000))
    power = 0.5
    llrs = 2 / power * ((1 - 2 * bits) + np.sqrt(power) * rng.normal(size=bits.shape))
    ideal = 1 - np.mean(np.logaddexp(0, -(1 - 2 * bits) * llrs)) / np.log(2)
    used = np.ones(4000, bool)
    used[:400] = False  # Pilots must not matter
    sizes = [int(share * ideal * 3600 / 8) * 8 for share in (0.8, 1.1)]
    failed = evaluation.block_errors(llrs, bits, used, sizes, 20, 1)
    assert failed.shape == (2, 20)
    assert failed[0].mean() == 0 and failed[1].mean() == 1


def test_transmitted_grid_has_power_one():
    pair = evaluation.Classical(4, 2, 1)
    context = evaluation.context_of(evaluation.same_channels(CONFIG, Condition(3, 100, 9), 1, 0))
    grid = evaluation.transmitted_grid(pair, context, 50, 48, 1)
    assert grid.shape == (50, 14, 48)
    assert np.mean(np.abs(grid) ** 2) == pytest.approx(1, abs=0.02)


def test_wrong_knowledge_about_the_channel_costs_rate():
    """The stress test really gives the receiver wrong values."""
    pair, condition = evaluation.Classical(6, 2, 1), Condition(100, 100, 20)
    right = evaluation.link_rate(pair, condition, CONFIG, 60, 1).mean()
    same = evaluation.link_rate(pair, condition, CONFIG, 60, 1, assumed=condition).mean()
    slow = evaluation.link_rate(pair, condition, CONFIG, 60, 1,
                                assumed=Condition(3, 100, 20)).mean()
    shifted = evaluation.link_rate(pair, condition, CONFIG, 60, 1,
                                   residual_frequency_hz=500.0).mean()
    assert same == right
    assert slow < 0.9 * right and shifted < 0.95 * right


def test_every_robustness_case_can_be_built():
    """No typing error in robustness.yaml, and every case really changes something."""
    path = Path(__file__).parents[1]
    spec = importlib.util.spec_from_file_location(
        "evaluate", path / "scripts" / "evaluate_waveforms.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    settings = yaml.safe_load((path / "configs" / "robustness.yaml").read_text())
    normal = script.stress_case(CONFIG, settings["normal"], {})
    for name, case in settings["cases"].items():
        assert script.stress_case(CONFIG, settings["normal"], case) != normal, name
    with pytest.raises(ValueError):
        script.stress_case(CONFIG, settings["normal"], {"unknown": 1})
