# Author: Rajib Dash
"""Configuration tests: agreed values, derived values and rejected input."""

import csv
from pathlib import Path
from shutil import copytree

import pytest
import yaml

from adaptive_waveform.config import ConfigError, SystemConfig, load_config

CONFIGS = Path(__file__).parents[1] / "configs"


def test_agreed_starting_values():
    """These values were agreed. A change needs a decision, not only an edit."""
    config = load_config(CONFIGS)
    assert config.system.carrier_frequency_hz == 3.5e9
    assert min(config.channel.speed_mps) == 0
    assert max(config.channel.speed_mps) == 100
    assert config.channel.interference.type == "neighbouring_cell"


def test_derived_values():
    """Hand-calculated values for the starting configuration."""
    system = load_config(CONFIGS).system
    assert system.sample_rate_hz == pytest.approx(30.72e6)
    assert system.cp_duration_s == pytest.approx(2.34e-6, rel=0.01)
    assert system.max_doppler_hz(100) == pytest.approx(1167.5, rel=0.001)


def test_shared_reference_values():
    """The C++ tests read the same file."""
    with open(Path(__file__).parent / "reference" / "numerology.csv") as file:
        rows = list(csv.DictReader(file))
    assert rows
    for row in rows:
        system = SystemConfig(
            carrier_frequency_hz=float(row["carrier_frequency_hz"]),
            subcarrier_spacing_hz=float(row["subcarrier_spacing_hz"]),
            num_subcarriers=1,
            fft_size=int(row["fft_size"]),
            cp_length_samples=int(row["cp_length_samples"]),
            first_cp_length_samples=int(row["cp_length_samples"]),
            num_ofdm_symbols=14,
            num_tx_antennas=1,
            num_rx_antennas=1,
        )
        assert system.sample_rate_hz == pytest.approx(float(row["sample_rate_hz"]), rel=1e-9)
        assert system.cp_duration_s == pytest.approx(float(row["cp_duration_s"]), rel=1e-9)
        assert system.max_doppler_hz(float(row["speed_mps"])) == pytest.approx(
            float(row["max_doppler_hz"]), rel=1e-9)


def test_held_out_conditions_are_not_used_for_training():
    """Overlap would make the generalization test worthless."""
    channel = load_config(CONFIGS).channel
    training = channel.training_conditions()
    assert len(channel.held_out) == 2
    assert not set(training) & set(channel.held_out)
    assert set(training) | set(channel.held_out) == set(channel.all_conditions())


@pytest.mark.parametrize("name, change, message", [
    ("system", {"fft_size": 512}, "num_subcarriers"),
    ("system", {"cp_length_samples": 1024}, "cp_length_samples"),
    ("system", {"carrier_frequency_hz": "3.5 GHz"}, "carrier_frequency_hz"),
    ("system", {"typo": 1}, "unknown"),
    ("system", {"first_cp_length_samples": 10}, "first_cp_length_samples"),
    ("channel", {"model": "TDL-X"}, "model"),
    ("channel", {"unseen_profiles": ["TDL-C"]}, "both"),
    ("channel", {"speed_mps": []}, "speed_mps"),
    ("channel", {"speed_mps": [-1]}, "negative"),
    ("channel", {"interference": {"type": "other", "inr_db": 0}}, "interference type"),
    ("channel", {"held_out": [{"speed_mps": 7, "delay_spread_ns": 30}]}, "not in the grid"),
    ("constraints", {"min_aclr_db": -30}, "min_aclr_db"),
])
def test_invalid_values_are_rejected(tmp_path, name, change, message):
    """A wrong value must stop the program and name the setting."""
    copytree(CONFIGS, tmp_path / "configs")
    path = tmp_path / "configs" / f"{name}.yaml"
    path.write_text(yaml.safe_dump(yaml.safe_load(path.read_text()) | change))
    with pytest.raises(ConfigError, match=message):
        load_config(tmp_path / "configs")


def test_missing_value_is_rejected(tmp_path):
    """No silent default values."""
    copytree(CONFIGS, tmp_path / "configs")
    path = tmp_path / "configs" / "system.yaml"
    values = yaml.safe_load(path.read_text())
    del values["fft_size"]
    path.write_text(yaml.safe_dump(values))
    with pytest.raises(ConfigError, match="missing"):
        load_config(tmp_path / "configs")
