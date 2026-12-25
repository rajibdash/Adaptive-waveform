# Author: Rajib Dash
"""Neural encoder, decoder and training. Skipped where PyTorch is not installed."""

import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from adaptive_waveform.channel.uplink import Condition  # noqa: E402
from adaptive_waveform.config import ConfigError, TrainingConfig, load_config  # noqa: E402
from adaptive_waveform.link.simulate import link_config  # noqa: E402
from adaptive_waveform.models.decoder import (  # noqa: E402
    NeuralDecoder, bit_labels, expected_symbols, soft_bits)
from adaptive_waveform.models.encoder import (  # noqa: E402
    LearnedEncoder, StandardEncoder, context_vector, padded_table, scrambling, send,
    standard_table)
from adaptive_waveform.metrics import papr_db  # noqa: E402
from adaptive_waveform.phy import modulation  # noqa: E402
from adaptive_waveform.phy.ofdm import random_qpsk  # noqa: E402
from adaptive_waveform.phy.pusch import Pusch  # noqa: E402
from adaptive_waveform.training import trainer  # noqa: E402
from adaptive_waveform.training.channel import draw_batch, receive  # noqa: E402

CONFIG = link_config(load_config(), 1)
CONFIG = replace(CONFIG, training=replace(
    CONFIG.training, bits_per_symbol=2, encoder_width=8, decoder_width=8, decoder_blocks=1,
    channel_terms=20, batch_conditions=2, batch_devices=2, steps=100, validation_devices=2,
    robust=replace(CONFIG.training.robust, steps=20, resource_blocks=(1, 2))))
CONTEXT = context_vector(torch.tensor([3e-8, 3e-7]), torch.tensor([35.0, 1167.0]),
                         torch.tensor([5.0, 20.0]))


@pytest.mark.parametrize("order", (2, 4, 6))
@pytest.mark.parametrize("groups", (1, 2))
def test_table_sends_the_standard_signal(order, groups):
    """The table form gives the same data positions, pilots power and QAM points."""
    table = standard_table(order, 2, groups)
    bits = torch.randint(0, 2, (3, 14, 12, order))
    grid = send(table.expand(3, *table.shape), bits).numpy()
    pusch = Pusch(CONFIG.system, modulation.Mcs(order, 400), False, 2, groups)
    expected = modulation.modulate(bits.numpy().reshape(3, -1), order).reshape(3, 14, 12)
    assert np.allclose(grid[:, pusch.data], expected[:, pusch.data], atol=1e-6)
    pilots = grid[:, pusch.pilot_symbols, ::2]
    assert np.allclose(np.abs(pilots), np.abs(pusch.pilots[0, 0]), atol=1e-6)
    if groups == 2:
        assert np.all(grid[:, pusch.pilot_symbols, 1::2] == 0)


@pytest.mark.parametrize("adaptive", (False, True))
def test_learned_encoder_keeps_the_power(adaptive):
    encoder = LearnedEncoder(4, 8, adaptive)
    if adaptive:
        torch.nn.init.normal_(encoder.network[-1].weight)
    table = encoder(CONTEXT)
    power = table.abs().square().mean(dim=(-1, -2))
    assert torch.allclose(power, torch.ones_like(power), atol=1e-4)
    # Only the adaptive waveform reacts to the context
    assert torch.allclose(table[0], table[1]) != adaptive


def test_standard_encoder_follows_the_channel():
    settings = replace(CONFIG.training, bits_per_symbol=6)
    context = context_vector(torch.full((4,), 1e-7), torch.tensor([35.0, 1167.0, 35.0, 35.0]),
                             torch.tensor([5.0, 10.0, 20.0, -5.0]))
    tables = StandardEncoder(settings)(context)
    is_pilot = (tables - tables[..., :1]).abs().sum(-1) < 1e-6
    assert is_pilot.sum(dim=(1, 2)).tolist() == [2, 3, 3, 2]
    # 16QAM at 5 dB, 64QAM above, QPSK at -5 dB. The first symbol contains only data
    different = [len(torch.unique(torch.view_as_real(table[0, 0]), dim=0)) for table in tables]
    assert different == [16, 64, 64, 4]


def test_lower_order_in_a_larger_table_keeps_its_rate():
    """The unused bits must cost nothing, or the standard would look too weak."""
    points = padded_table(4, 6, 2)[0, 0]
    noise = 0.3
    torch.manual_seed(0)
    bits = torch.randint(0, 2, (1, 1, 40000, 6))
    index = (bits * 2 ** torch.arange(5, -1, -1)).sum(-1)[0]
    received = points[index] + noise ** 0.5 * torch.randn(1, 40000, dtype=torch.complex64)
    level = torch.full((1, 40000, 1), noise)
    padded = soft_bits(received, torch.ones(1, 40000), level, points)
    plain = soft_bits(received, torch.ones(1, 40000), level, standard_table(4)[0, 0])
    assert trainer.rate(padded[None], bits).item() == pytest.approx(
        trainer.rate(plain[None], bits[..., :4]).item(), abs=1e-3)


def test_scrambling_removes_the_peak_of_equal_pilots():
    phases = scrambling(14, 612)
    assert np.allclose(np.abs(phases), 1)
    system = load_config().system
    bits = torch.randint(0, 2, (60, 14, 612, 6))
    table = standard_table(6, 2, 1)
    grid = send(table.expand(60, *table.shape), bits).numpy()
    other = random_qpsk(np.random.default_rng(0), grid.shape)
    assert papr_db(grid * phases, system) == pytest.approx(papr_db(other, system), abs=0.4)
    assert papr_db(grid, system) > 15


def test_soft_bits_agree_with_the_standard_demapper():
    rng = np.random.default_rng(0)
    symbols = rng.normal(size=(1, 50)) + 1j * rng.normal(size=(1, 50))
    table = standard_table(4)[0, 0]
    ours = soft_bits(torch.tensor(symbols, dtype=torch.complex64), torch.ones(1, 50),
                     torch.full((1, 50, 1), 0.3), table)
    expected = modulation.soft_bits(symbols, 0.3, 4).reshape(1, 50, 4)
    # Above about 13, the certainty is limited on purpose
    assert np.allclose(np.clip(ours.numpy(), -9, 9), np.clip(expected, -9, 9), atol=0.05)


def test_expected_symbols():
    table = standard_table(4)[0, 0]
    certain = 40 * (1 - 2 * bit_labels(16))
    mean, variance = expected_symbols(certain, table)
    assert torch.allclose(mean, table, atol=1e-4) and variance.max() < 1e-4
    mean, variance = expected_symbols(torch.zeros(1, 4), table)
    assert mean.abs().max() < 1e-6 and variance.item() == pytest.approx(1, abs=1e-5)


def test_training_channel_has_the_set_sinr():
    channels = draw_batch(np.random.default_rng(1), CONFIG, [Condition(3, 100, 10)] * 40, 10, 20)
    assert channels.response.abs().square().mean().item() == pytest.approx(1, abs=0.1)
    # Interference and noise, plus a small part for the hardware
    assert channels.noise.mean().item() == pytest.approx(0.1, rel=0.12)
    assert receive(torch.ones_like(channels.response), channels).shape == (400, 14, 12)


def test_untrained_decoder_equals_its_model():
    """The networks start without effect, so training begins at the classical receiver."""
    channels = draw_batch(np.random.default_rng(2), CONFIG, [Condition(3, 100, 15)], 8, 20)
    table = standard_table(2, 2, 1).expand(8, 14, 2, 4)
    bits = torch.randint(0, 2, (8, 14, 12, 2))
    received = receive(send(table, bits), channels)
    context = context_vector(channels.delay_spread_s, channels.max_doppler_hz, channels.sinr_db)
    inputs = (received, table, trainer.measured_noise(channels), context, channels.statistics)
    decoder = NeuralDecoder(2, 8, 1, 1)
    assert torch.allclose(decoder(*inputs), decoder(*inputs, neural=False))
    assert trainer.rate(decoder(*inputs), bits).mean() > 1


def test_rate_punishes_wrong_certainty():
    bits = torch.zeros(1, 1, 1, 1)
    assert trainer.rate(torch.full((1, 1, 1, 1), 30.0), bits).item() == pytest.approx(1)
    assert trainer.rate(torch.zeros(1, 1, 1, 1), bits).item() == pytest.approx(0)
    assert trainer.rate(torch.full((1, 1, 1, 1), -5.0), bits).item() < -1


@pytest.mark.parametrize("scheme", trainer.SCHEMES)
def test_training_learns_and_the_pair_can_be_stored(scheme, tmp_path):
    reports = []
    model, history = trainer.train(scheme, CONFIG, lambda _, values: reports.append(values))
    assert history == reports
    assert [(h["part"], h["step"]) for h in history] == [("normal", 100), ("robust", 20)]
    assert history[0]["kept"] and history[0]["skipped"] == 0
    # The returned pair is the kept one, and it is better than an untrained pair
    test = trainer.Validation(CONFIG, False)
    kept = [h for h in history if h["kept"]][-1]
    assert test.rate(model) == pytest.approx(kept["normal"], abs=1e-6)
    torch.manual_seed(CONFIG.training.seed)
    assert test.rate(model) > test.rate(trainer.Transceiver(scheme, CONFIG.training))
    trainer.save(tmp_path / "pair.pt", model, CONFIG.training)
    loaded, settings = trainer.load(tmp_path / "pair.pt", TrainingConfig)
    assert settings == CONFIG.training and loaded.scheme == scheme
    assert torch.equal(loaded.encoder(CONTEXT), model.encoder(CONTEXT))


def test_robust_part_never_lowers_the_normal_rate(monkeypatch):
    """A harmful second part must be rejected, however good it is on changed channels."""
    values = iter([(2.0, 1.0), (1.9, 1.8), (1.9999, 1.5)])  # (normal, changed) at each test
    current = {}

    def fake(self, model):
        """Returns the prepared rates instead of measured ones."""
        if not current:
            current.update(zip(("normal", "changed"), next(values)))
        return current.pop(self.name)
    monkeypatch.setattr(trainer.Validation, "rate", fake)
    original = trainer.Validation.__init__

    def named(self, config, robust, seed=1000):
        original(self, config, robust, seed)
        self.name = "changed" if robust else "normal"
    monkeypatch.setattr(trainer.Validation, "__init__", named)
    settings = replace(CONFIG.training, steps=5,
                       robust=replace(CONFIG.training.robust, steps=101))
    _, history = trainer.train("standard", replace(CONFIG, training=settings))
    assert [h["kept"] for h in history] == [True, False, True]


def test_invalid_steps_are_skipped_and_reported(monkeypatch):
    """One bad gradient must not destroy the weights. Many of them stop the training."""
    original, calls = trainer.rate, []

    def broken(every):
        def rate(llrs, bits):
            calls.append(1)
            value = original(llrs, bits)
            return value * float("nan") if llrs.requires_grad and len(calls) % every == 0 \
                else value
        return rate
    monkeypatch.setattr(trainer, "rate", broken(70))
    model, history = trainer.train("fixed", CONFIG)
    assert sum(h["skipped"] for h in history) >= 1
    assert all(torch.isfinite(p).all() for p in model.parameters())
    monkeypatch.setattr(trainer, "rate", broken(1))
    with pytest.raises(FloatingPointError):
        trainer.train("fixed", CONFIG)


def test_robust_conditions_stay_in_range_and_away_from_the_test_channels():
    rng, robust, channel = np.random.default_rng(0), CONFIG.training.robust, CONFIG.channel
    pairs = [trainer.robust_condition(rng, CONFIG) for _ in range(500)]
    low, high = CONFIG.training.sinr_db
    for condition, variation in pairs:
        assert 0 <= condition.speed_mps <= 100 and 30 <= condition.delay_spread_ns <= 300
        assert low <= condition.sinr_db <= high
        assert condition.profile in channel.training_profiles
        assert abs(variation.residual_frequency_hz) <= robust.residual_frequency_hz
        for speed, delay in channel.held_out:
            assert (abs(condition.speed_mps / speed - 1) >= robust.held_out_margin
                    or abs(condition.delay_spread_ns / delay - 1) >= robust.held_out_margin)
    errors = [v.believed.sinr_db - c.sinr_db for c, v in pairs]
    assert np.std(errors) == pytest.approx(robust.sinr_error_db, rel=0.15)


def test_validation_is_repeatable_and_leaves_the_training_unchanged():
    model = trainer.Transceiver("fixed", CONFIG.training)
    torch.manual_seed(5)
    expected = torch.rand(1)
    torch.manual_seed(5)
    first = trainer.Validation(CONFIG, True).rate(model)
    assert torch.rand(1) == expected
    assert trainer.Validation(CONFIG, True).rate(model) == first


@pytest.mark.parametrize("change", ({"bits_per_symbol": 3}, {"decoder_width": 6},
                                    {"sinr_db": [5, 5]}, {"steps": 0}, {"learning_rate": 0},
                                    {"standard_64qam_sinr_db": "low"},
                                    {"validation_devices": 0}, {"robust": {"steps": 5}}))
def test_invalid_training_settings(change):
    with pytest.raises(ConfigError):
        replace(CONFIG.training, **change)


@pytest.mark.parametrize("change", ({"steps": -1}, {"learning_rate": 0}, {"share": 1.5},
                                    {"inr_db": [5]}, {"phase_noise_linewidth_hz": [-1, 5]},
                                    {"input_backoff_db": []}, {"resource_blocks": [0]},
                                    {"doppler_error_hz": -1}))
def test_invalid_robust_settings(change):
    with pytest.raises(ConfigError):
        replace(CONFIG.training.robust, **change)


def test_evaluation_script_compares_all_systems(tmp_path):
    """Every check of the script runs with small untrained pairs."""
    root = Path(__file__).parents[1]
    for scheme in trainer.SCHEMES:
        trainer.save(tmp_path / f"{scheme}.pt", trainer.Transceiver(scheme, CONFIG.training),
                     CONFIG.training)
    # The control has another number of bits than the others, as in the low SINR training
    more = replace(CONFIG.training, bits_per_symbol=6)
    trainer.save(tmp_path / "adaptive_6bit.pt", trainer.Transceiver("adaptive", more), more)
    small = ["--models", tmp_path, "--devices", "4", "--sinr", "10"]
    for check, extra in (("rate", ["--split", "held_out"]), ("coded", ["--speeds", "3"]),
                         ("radio", ["--speeds", "3"]), ("calibration", ["--speeds", "3"]), ("signal", ["--speeds", "3"]),
                         ("robustness", ["--cases", "normal", "speed_unknown_too_low",
                                         "weaker_amplifier", "one_resource_block"])):
        result = subprocess.run(
            [sys.executable, root / "scripts" / "evaluate_waveforms.py", check, *small, *extra],
            capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(root / "src")})
        assert result.returncode == 0, result.stderr
        assert "adaptive" in result.stdout
        assert "adaptive/adaptive_6bit" in result.stdout or check not in ("rate", "coded")


def test_training_script_uses_the_low_sinr_settings(tmp_path):
    root = Path(__file__).parents[1]
    for extra, name, bits in (([], "adaptive.pt", 4), (["--bits", "6"], "adaptive_6bit.pt", 6)):
        subprocess.run([sys.executable, root / "scripts" / "train_waveforms.py", "adaptive",
                        "--low-sinr", "--steps", "1", "1", "--output", tmp_path, *extra],
                       check=True, env={**os.environ, "PYTHONPATH": str(root / "src")})
        model, settings = trainer.load(tmp_path / name, type(CONFIG.training))
        assert model.bits == bits
        # The standard signal must not need more bits than the learned one has
        assert settings.sinr_db[1] <= settings.standard_64qam_sinr_db


def test_extreme_network_output_keeps_the_gradient_finite():
    """Found in a real run: one huge correction factor destroyed the training."""
    channels = draw_batch(np.random.default_rng(2), CONFIG, [Condition(3, 100, 25)], 4, 20)
    model = trainer.Transceiver("fixed", CONFIG.training)
    with torch.no_grad():
        for network in model.decoder.networks:
            network[-1].bias[model.bits:] = 60.0  # exp(60) without the limit
    bits = torch.randint(0, 2, (4, 14, 12, 2))
    trainer.rate(model(bits, channels), bits).mean().backward()
    size = sum(p.grad.square().sum() for p in model.parameters() if p.grad is not None)
    assert torch.isfinite(size) and size < 1e6
