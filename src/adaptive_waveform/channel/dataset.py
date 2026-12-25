# Author: Rajib Dash
"""Saves and loads channel realizations with their context labels.

Only the sinusoid parameters are stored. The channel can then be evaluated at any
time and frequency, or applied to a signal, without a large file.
"""

import numpy as np

from adaptive_waveform.channel.models import ChannelRealizations, draw_channels


SPLITS = ("training", "held_out", "unseen_profiles")
ARRAYS = ("delays_s", "powers", "direct", "frequencies_hz", "phases")


def make_split(config, split, per_condition, seed):
    """Draw channels for every (profile, speed, delay spread) of a split."""
    # The split is part of the seed, so the splits never share random numbers
    rng = np.random.default_rng([seed, SPLITS.index(split)])
    return {(profile, speed, delay): draw_channels(
                rng, per_condition, delay * 1e-9, config.system.max_doppler_hz(speed), profile)
            for profile, speed, delay in config.channel.split(split)}


def save_split(path, channels):
    """Write one split to a NumPy ``.npz`` file."""
    content = {"profile": np.array([key[0] for key in channels]),
               "speed_mps": np.array([key[1] for key in channels], float),
               "delay_spread_ns": np.array([key[2] for key in channels], float)}
    # Profiles have different numbers of paths, so each condition gets its own arrays.
    # float32 halves the file size and is precise enough for the random values.
    for i, item in enumerate(channels.values()):
        for name in ARRAYS:
            values = getattr(item, name)
            small = name in ("frequencies_hz", "phases")
            content[f"{name}_{i}"] = values.astype(np.float32) if small else values
    np.savez(path, **content)


def load_split(path):
    """Read a file from ``save_split``. Keys are (profile, speed, delay spread) again."""
    with np.load(path) as data:
        keys = zip(data["profile"].tolist(), data["speed_mps"].tolist(),
                   data["delay_spread_ns"].tolist())
        return {key: ChannelRealizations(**{name: data[f"{name}_{i}"] for name in ARRAYS})
                for i, key in enumerate(keys)}
