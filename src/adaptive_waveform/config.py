# Author: Rajib Dash
"""Loads and validates the files in ``configs/``."""

from dataclasses import dataclass, fields
from itertools import product
from pathlib import Path

import yaml

SPEED_OF_LIGHT_MPS = 299_792_458.0
INTERFERENCE_TYPES = ("none", "neighbouring_cell")
CHANNEL_MODELS = ("TDL-A", "TDL-B", "TDL-C", "TDL-D", "TDL-E")


class ConfigError(ValueError):
    """A configuration file has a missing, unknown or invalid value."""


def _require(condition, message):
    """Raise a ConfigError unless the condition holds."""
    if not condition:
        raise ConfigError(message)


def _is_number(value):
    """True for int and float. Python counts bool as int, so it is excluded."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _build(cls, values, name):
    """Create ``cls`` from a mapping, rejecting missing and unknown keys."""
    _require(isinstance(values, dict), f"{name}: expected a mapping")
    expected = {f.name for f in fields(cls)}
    missing, unknown = expected - values.keys(), values.keys() - expected
    _require(not missing, f"{name}: missing {sorted(missing)}")
    _require(not unknown, f"{name}: unknown {sorted(map(str, unknown))}")
    return cls(**values)


@dataclass(frozen=True)
class SystemConfig:
    """Radio link settings from ``system.yaml``."""

    carrier_frequency_hz: float
    subcarrier_spacing_hz: float
    num_subcarriers: int
    fft_size: int
    cp_length_samples: int
    first_cp_length_samples: int  # The first symbol of a slot has a longer CP
    num_ofdm_symbols: int
    num_tx_antennas: int
    num_rx_antennas: int

    def __post_init__(self):
        for name in ("carrier_frequency_hz", "subcarrier_spacing_hz"):
            value = getattr(self, name)
            _require(_is_number(value) and value > 0, f"{name} must be a positive number")
        for name in ("num_subcarriers", "fft_size", "num_ofdm_symbols",
                     "num_tx_antennas", "num_rx_antennas"):
            value = getattr(self, name)
            _require(type(value) is int and value > 0, f"{name} must be a positive integer")
        _require(type(self.cp_length_samples) is int
                 and 0 <= self.cp_length_samples < self.fft_size,
                 "cp_length_samples must be an integer from 0 to fft_size - 1")
        _require(type(self.first_cp_length_samples) is int
                 and self.cp_length_samples <= self.first_cp_length_samples < self.fft_size,
                 "first_cp_length_samples must be from cp_length_samples to fft_size - 1")
        # Unused subcarriers at the edges leave room for filtering
        _require(self.num_subcarriers < self.fft_size,
                 "num_subcarriers must be smaller than fft_size")

    @property
    def sample_rate_hz(self):
        """An FFT of N points at spacing df covers N x df of bandwidth."""
        return self.fft_size * self.subcarrier_spacing_hz

    @property
    def cp_duration_s(self):
        """Longest path delay that does not cause overlap between symbols."""
        return self.cp_length_samples / self.sample_rate_hz

    @property
    def symbol_samples(self):
        """Length of a normal symbol with its CP. Also the distance between symbols."""
        return self.fft_size + self.cp_length_samples

    @property
    def extra_first_cp_samples(self):
        """Additional CP samples at the start of a slot."""
        return self.first_cp_length_samples - self.cp_length_samples

    @property
    def slot_samples(self):
        return self.extra_first_cp_samples + self.num_ofdm_symbols * self.symbol_samples

    def max_doppler_hz(self, speed_mps):
        """Maximum Doppler shift, f_D = v * f_c / c."""
        return speed_mps * self.carrier_frequency_hz / SPEED_OF_LIGHT_MPS


@dataclass(frozen=True)
class InterferenceConfig:
    """Kind of interference and its power relative to the noise (INR)."""

    type: str
    inr_db: float

    def __post_init__(self):
        _require(self.type in INTERFERENCE_TYPES,
                 f"interference type must be one of {INTERFERENCE_TYPES}")
        _require(_is_number(self.inr_db), "inr_db must be a number")


@dataclass(frozen=True)
class PoorCondition:
    """A channel outside the normal grid, with its own interference level."""

    speed_mps: float
    delay_spread_ns: float
    sinr_db: float
    inr_db: float

    def __post_init__(self):
        _require(all(_is_number(getattr(self, f.name)) for f in fields(self)),
                 "poor condition values must be numbers")
        _require(self.speed_mps >= 0 and self.delay_spread_ns >= 0,
                 "poor condition speed and delay spread must not be negative")


@dataclass(frozen=True)
class BlockageConfig:
    """A sudden loss of signal strength, for example behind a vehicle."""

    depth_db: float
    transition_ms: float
    duration_ms: float
    measurement_interval_ms: float

    def __post_init__(self):
        _require(all(_is_number(getattr(self, f.name)) and getattr(self, f.name) > 0
                     for f in fields(self)), "blockage values must be positive numbers")


@dataclass(frozen=True)
class ChannelConfig:
    """Channel grid from ``channel.yaml``: every scheme is compared on the same points."""

    model: str               # Profile used when a script does not name another one
    training_profiles: tuple
    unseen_profiles: tuple   # Used only to test generalization
    speed_mps: tuple
    delay_spread_ns: tuple
    sinr_db: tuple
    interference: InterferenceConfig
    held_out: tuple  # (speed_mps, delay_spread_ns) pairs
    poor_conditions: dict  # name -> PoorCondition
    blockage: BlockageConfig

    def __post_init__(self):
        _require(self.model in CHANNEL_MODELS, f"model must be one of {CHANNEL_MODELS}")
        for name in ("training_profiles", "unseen_profiles"):
            values = getattr(self, name)
            _require(isinstance(values, (list, tuple)) and len(values) > 0
                     and all(v in CHANNEL_MODELS for v in values),
                     f"{name} must be a list with values from {CHANNEL_MODELS}")
            object.__setattr__(self, name, tuple(values))
        _require(not set(self.training_profiles) & set(self.unseen_profiles),
                 "a profile cannot be both in training_profiles and unseen_profiles")
        if not isinstance(self.blockage, BlockageConfig):
            object.__setattr__(self, "blockage", _build(
                BlockageConfig, self.blockage, "blockage"))
        for name in ("speed_mps", "delay_spread_ns", "sinr_db"):
            values = getattr(self, name)
            _require(isinstance(values, (list, tuple)) and len(values) > 0
                     and all(map(_is_number, values)),
                     f"{name} must be a non-empty list of numbers")
            _require(len(set(values)) == len(values), f"{name} has repeated values")
            # The dataclass is frozen, so a normal assignment is not possible here
            object.__setattr__(self, name, tuple(values))
        _require(min(self.speed_mps) >= 0, "speed_mps must not be negative")
        _require(min(self.delay_spread_ns) >= 0, "delay_spread_ns must not be negative")

        if not isinstance(self.interference, InterferenceConfig):
            object.__setattr__(self, "interference", _build(
                InterferenceConfig, self.interference, "interference"))

        _require(isinstance(self.held_out, (list, tuple)), "held_out must be a list")
        # YAML gives mappings. dataclasses.replace() passes the finished tuples again
        pairs = []
        for item in self.held_out:
            if isinstance(item, dict):
                _require(item.keys() == {"speed_mps", "delay_spread_ns"},
                         "each held_out item needs speed_mps and delay_spread_ns")
                item = (item["speed_mps"], item["delay_spread_ns"])
            _require(isinstance(item, tuple), "each held_out item must be a mapping")
            pair = item
            _require(pair in self.all_conditions(), f"held_out {pair} is not in the grid")
            pairs.append(pair)
        object.__setattr__(self, "held_out", tuple(pairs))
        _require(self.training_conditions(), "held_out leaves nothing to train on")

        _require(isinstance(self.poor_conditions, dict), "poor_conditions must be a mapping")
        object.__setattr__(self, "poor_conditions", {
            name: value if isinstance(value, PoorCondition)
            else _build(PoorCondition, value, f"poor condition {name}")
            for name, value in self.poor_conditions.items()})

    def all_conditions(self):
        """Every (speed_mps, delay_spread_ns) pair in the grid."""
        return list(product(self.speed_mps, self.delay_spread_ns))

    def training_conditions(self):
        """The grid without the held-out pairs."""
        return [c for c in self.all_conditions() if c not in self.held_out]

    def split(self, name):
        """(profile, speed_mps, delay_spread_ns) of one part of the data.

        ``training``: known profiles without the held-out pairs.
        ``held_out``: known profiles, but new combinations of speed and delay spread.
        ``unseen_profiles``: profiles that never appear in training, on the full grid.
        """
        profiles, pairs = {
            "training": (self.training_profiles, self.training_conditions()),
            "held_out": (self.training_profiles, self.held_out),
            "unseen_profiles": (self.unseen_profiles, self.all_conditions()),
        }[name]
        return [(profile, *pair) for profile in profiles for pair in pairs]


@dataclass(frozen=True)
class ConstraintsConfig:
    """Transmit limits from ``constraints.yaml``. ``None`` means not decided yet."""

    max_papr_db: float | None
    min_aclr_db: float | None

    def __post_init__(self):
        _require(self.max_papr_db is None
                 or (_is_number(self.max_papr_db) and self.max_papr_db > 0),
                 "max_papr_db must be null or a positive number")
        _require(self.min_aclr_db is None
                 or (_is_number(self.min_aclr_db) and self.min_aclr_db > 0),
                 "min_aclr_db must be null or a positive number")


@dataclass(frozen=True)
class PowerAmplifierConfig:
    """Rapp model of the transmitter amplifier."""

    input_backoff_db: float
    smoothness: float

    def __post_init__(self):
        _require(_is_number(self.input_backoff_db), "input_backoff_db must be a number")
        _require(_is_number(self.smoothness) and self.smoothness > 0,
                 "smoothness must be a positive number")


@dataclass(frozen=True)
class ImpairmentsConfig:
    """Radio hardware errors from ``impairments.yaml``."""

    max_frequency_error_ppm: float
    max_timing_error_samples: float
    phase_noise_linewidth_hz: float
    power_amplifier: PowerAmplifierConfig

    def __post_init__(self):
        for name in ("max_frequency_error_ppm", "max_timing_error_samples",
                     "phase_noise_linewidth_hz"):
            value = getattr(self, name)
            _require(_is_number(value) and value >= 0, f"{name} must be zero or positive")
        if not isinstance(self.power_amplifier, PowerAmplifierConfig):
            object.__setattr__(self, "power_amplifier", _build(
                PowerAmplifierConfig, self.power_amplifier, "power_amplifier"))


@dataclass(frozen=True)
class AgentConfig:
    """Safety limits and learning settings from ``agent.yaml``."""

    fallback_waveform: str
    max_context_age_ms: float
    max_consecutive_failures: int
    recovery_time_ms: float
    hold_time_ms: float
    robust_waveform: str
    min_sinr_db: float
    max_doppler_hz: float
    max_delay_spread_ns: float
    sinr_hysteresis_db: float
    exploration: float
    forgetting: float
    max_bits_per_resource_element: float
    doppler_borders_hz: tuple
    delay_spread_borders_ns: tuple
    sinr_borders_db: tuple
    power_headroom_borders_db: tuple

    def __post_init__(self):
        for name in ("max_context_age_ms", "recovery_time_ms", "hold_time_ms", "exploration",
                     "max_doppler_hz", "max_delay_spread_ns", "sinr_hysteresis_db"):
            value = getattr(self, name)
            _require(_is_number(value) and value >= 0, f"{name} must be zero or positive")
        _require(_is_number(self.min_sinr_db), "min_sinr_db must be a number")
        _require(type(self.max_consecutive_failures) is int
                 and self.max_consecutive_failures > 0,
                 "max_consecutive_failures must be a positive integer")
        _require(_is_number(self.forgetting) and 0 < self.forgetting <= 1,
                 "forgetting must be above 0 and at most 1")
        _require(_is_number(self.max_bits_per_resource_element)
                 and self.max_bits_per_resource_element > 0,
                 "max_bits_per_resource_element must be positive")
        for name in ("doppler_borders_hz", "delay_spread_borders_ns",
                     "sinr_borders_db", "power_headroom_borders_db"):
            values = getattr(self, name)
            _require(isinstance(values, (list, tuple)) and all(map(_is_number, values))
                     and list(values) == sorted(set(values)),
                     f"{name} must be a list of increasing numbers")
            object.__setattr__(self, name, tuple(values))


@dataclass(frozen=True)
class LinkConfig:
    """Settings of the standard uplink data channel from ``link.yaml``."""

    num_resource_blocks: int
    num_dmrs_symbols: int
    cdm_groups_without_data: int
    ldpc_iterations: int
    track_device_errors: bool
    max_transmissions: int
    harq_round_trip_ms: float
    target_bler: float
    olla_step_down_db: float
    olla_start_db: float
    olla_max_offset_db: float

    def __post_init__(self):
        for name, largest in (("num_resource_blocks", 273), ("num_dmrs_symbols", 4),
                              ("cdm_groups_without_data", 2),
                              ("ldpc_iterations", 1000), ("max_transmissions", 16)):
            value = getattr(self, name)
            _require(type(value) is int and 0 < value <= largest,
                     f"{name} must be an integer from 1 to {largest}")
        _require(type(self.track_device_errors) is bool,
                 "track_device_errors must be true or false")
        for name in ("harq_round_trip_ms", "olla_step_down_db", "olla_max_offset_db"):
            value = getattr(self, name)
            _require(_is_number(value) and value > 0, f"{name} must be a positive number")
        _require(_is_number(self.olla_start_db)
                 and abs(self.olla_start_db) <= self.olla_max_offset_db,
                 "olla_start_db must be within olla_max_offset_db")
        _require(_is_number(self.target_bler) and 0 < self.target_bler < 1,
                 "target_bler must be between 0 and 1")


@dataclass(frozen=True)
class RobustConfig:
    """Second part of the training, with changed channels, hardware and knowledge."""

    steps: int
    learning_rate: float
    share: float
    max_loss: float
    held_out_margin: float
    inr_db: tuple
    phase_noise_linewidth_hz: tuple
    input_backoff_db: tuple
    resource_blocks: tuple
    residual_frequency_hz: float
    delay_error: float
    doppler_error_hz: float
    sinr_error_db: float

    def __post_init__(self):
        _require(type(self.steps) is int and self.steps >= 0,
                 "robust steps must be zero or a positive integer")
        _require(_is_number(self.learning_rate) and self.learning_rate > 0,
                 "robust learning_rate must be a positive number")
        for name in ("share", "max_loss", "held_out_margin"):
            value = getattr(self, name)
            _require(_is_number(value) and 0 <= value <= 1, f"{name} must be from 0 to 1")
        for name in ("inr_db", "phase_noise_linewidth_hz"):
            value = getattr(self, name)
            _require(isinstance(value, (list, tuple)) and len(value) == 2
                     and all(map(_is_number, value)) and value[0] <= value[1],
                     f"{name} must be the lowest and the highest value")
        _require(self.phase_noise_linewidth_hz[0] >= 0,
                 "phase_noise_linewidth_hz must not be negative")
        _require(isinstance(self.input_backoff_db, (list, tuple)) and self.input_backoff_db
                 and all(map(_is_number, self.input_backoff_db)),
                 "input_backoff_db must be a list of numbers")
        _require(isinstance(self.resource_blocks, (list, tuple)) and self.resource_blocks
                 and all(type(v) is int and v > 0 for v in self.resource_blocks),
                 "resource_blocks must be a list of positive integers")
        for name in ("inr_db", "phase_noise_linewidth_hz", "input_backoff_db",
                     "resource_blocks"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        for name in ("residual_frequency_hz", "delay_error", "doppler_error_hz",
                     "sinr_error_db"):
            value = getattr(self, name)
            _require(_is_number(value) and value >= 0, f"{name} must be zero or positive")


@dataclass(frozen=True)
class TrainingConfig:
    """Sizes and optimization of the neural networks from ``training.yaml``."""

    num_resource_blocks: int
    bits_per_symbol: int
    sinr_db: tuple
    standard_16qam_sinr_db: float
    standard_64qam_sinr_db: float
    standard_third_pilot_sinr_db: float
    standard_third_pilot_doppler_hz: float
    encoder_width: int
    decoder_width: int
    decoder_blocks: int
    decoder_passes: int
    channel_terms: int
    batch_conditions: int
    batch_devices: int
    steps: int
    learning_rate: float
    seed: int
    validation_devices: int
    robust: RobustConfig

    def __post_init__(self):
        for name in ("num_resource_blocks", "encoder_width", "decoder_width", "decoder_blocks",
                     "decoder_passes", "channel_terms", "batch_conditions", "batch_devices",
                     "steps", "validation_devices"):
            value = getattr(self, name)
            _require(type(value) is int and value > 0, f"{name} must be a positive integer")
        _require(self.bits_per_symbol in (2, 4, 6), "bits_per_symbol must be 2, 4 or 6")
        _require(self.decoder_width % 4 == 0, "decoder_width must be a multiple of 4")
        _require(isinstance(self.sinr_db, (list, tuple)) and len(self.sinr_db) == 2
                 and all(map(_is_number, self.sinr_db))
                 and self.sinr_db[0] < self.sinr_db[1],
                 "sinr_db must be the lowest and the highest value")
        object.__setattr__(self, "sinr_db", tuple(self.sinr_db))
        for name in ("standard_16qam_sinr_db", "standard_64qam_sinr_db", "standard_third_pilot_sinr_db",
                     "standard_third_pilot_doppler_hz"):
            _require(_is_number(getattr(self, name)), f"{name} must be a number")
        _require(_is_number(self.learning_rate) and self.learning_rate > 0,
                 "learning_rate must be a positive number")
        _require(type(self.seed) is int, "seed must be an integer")
        if not isinstance(self.robust, RobustConfig):
            object.__setattr__(self, "robust", _build(RobustConfig, self.robust, "robust"))

    def terms(self, system):
        """Channel terms for a bandwidth. A wider channel has more independent parts."""
        trained = 12 * self.num_resource_blocks
        return max(self.channel_terms,
                   -(-self.channel_terms * system.num_subcarriers // trained))


@dataclass(frozen=True)
class ProjectConfig:
    """All settings. Each field name is also the name of its YAML file."""

    system: SystemConfig
    channel: ChannelConfig
    impairments: ImpairmentsConfig
    agent: AgentConfig
    constraints: ConstraintsConfig
    link: LinkConfig
    training: TrainingConfig


def load_config(directory="configs"):
    """Load the YAML file of each ``ProjectConfig`` section."""
    sections = {}
    # The type of each field is the class that checks the section
    for field in fields(ProjectConfig):
        path = Path(directory) / f"{field.name}.yaml"
        with open(path, encoding="utf-8") as file:
            sections[field.name] = _build(field.type, yaml.safe_load(file), path.name)
    return ProjectConfig(**sections)
