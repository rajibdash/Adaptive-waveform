# Author: Rajib Dash
"""PAPR and ACLR of transmitted signals."""

from dataclasses import replace

import numpy as np
import pytest

from adaptive_waveform.config import load_config
from adaptive_waveform.metrics import aclr_db, oversampled, papr_db
from adaptive_waveform.phy.ofdm import random_qpsk

CONFIG = load_config()
SYSTEM = CONFIG.system
AMPLIFIER = CONFIG.impairments.power_amplifier


def test_papr_of_known_signals():
    grid = np.zeros((2, SYSTEM.num_ofdm_symbols, SYSTEM.num_subcarriers), complex)
    grid[..., 5] = np.sqrt(SYSTEM.num_subcarriers)
    # One subcarrier has a constant envelope
    assert papr_db(grid, SYSTEM) == pytest.approx(0, abs=1e-6)
    # Alternating signs make all subcarriers add up in the middle of the symbol. The CP,
    # a copy of the symbol end, is then nearly empty and lowers the average power.
    grid[:] = (-1.0) ** np.arange(SYSTEM.num_subcarriers)
    length = SYSTEM.symbol_samples / SYSTEM.fft_size
    assert papr_db(grid, SYSTEM) == pytest.approx(
        10 * np.log10(SYSTEM.num_subcarriers * length), abs=0.01)


def test_cp_ofdm_has_the_papr_of_the_limit():
    grid = random_qpsk(np.random.default_rng(0),
                       (150, SYSTEM.num_ofdm_symbols, SYSTEM.num_subcarriers))
    assert papr_db(grid, SYSTEM) == pytest.approx(CONFIG.constraints.max_papr_db, abs=0.2)


def test_oversampling_keeps_the_signal():
    grid = random_qpsk(np.random.default_rng(0),
                       (1, SYSTEM.num_ofdm_symbols, SYSTEM.num_subcarriers))
    samples, fine = oversampled(grid, SYSTEM)
    assert fine.sample_rate_hz == 4 * SYSTEM.sample_rate_hz
    assert samples.shape[-1] == 4 * SYSTEM.slot_samples
    assert np.mean(np.abs(samples) ** 2) == pytest.approx(1, abs=0.05)


def test_aclr_falls_when_the_amplifier_is_driven_harder():
    grid = random_qpsk(np.random.default_rng(0),
                       (20, SYSTEM.num_ofdm_symbols, SYSTEM.num_subcarriers))
    values = [aclr_db(grid, SYSTEM, replace(AMPLIFIER, input_backoff_db=backoff))
              for backoff in (5.0, 8.0, 12.0)]
    assert values[0] < values[1] < values[2]


def test_aclr_measures_leaked_power():
    """Without distortion, a weak signal in the neighbouring channel sets the ACLR."""
    wide = replace(SYSTEM, num_subcarriers=1000)
    grid = np.zeros((4, SYSTEM.num_ofdm_symbols, 1000), complex)
    offsets = (np.arange(1000) - 500) * SYSTEM.subcarrier_spacing_hz
    signal = random_qpsk(np.random.default_rng(0), grid.shape)
    grid[..., abs(offsets) < 5e6] = signal[..., abs(offsets) < 5e6]
    # The neighbouring channel starts at 20 - 19.095 / 2 = 10.45 MHz
    other = offsets > 11e6
    share = other.sum() / (abs(offsets) < 5e6).sum()
    grid[..., other] = 0.1 * signal[..., other]
    linear = replace(AMPLIFIER, input_backoff_db=60.0)
    assert aclr_db(grid, wide, linear) == pytest.approx(20 - 10 * np.log10(share), abs=0.3)
