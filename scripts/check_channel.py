# Author: Rajib Dash
"""Completion check of WI-2: compares measured channel statistics with the settings."""

import argparse
import sys
from pathlib import Path

import numpy as np

from adaptive_waveform.channel.models import PROFILES, draw_channels
from adaptive_waveform.channel.uplink import Condition, transmit_uplink
from adaptive_waveform.config import load_config
from adaptive_waveform.context import estimate_context
from adaptive_waveform.phy.ofdm import demodulate, modulate, random_qpsk

# Sample counts are a balance between random error and a run time below one minute
CHANNELS = 500
SLOTS = 60
SNAPSHOTS, SYMBOLS_BETWEEN = 40, 4
COMB = 4  # Every fourth subcarrier carries a reference signal
# Largest allowed difference between the setting and the measurement
LIMIT_PERCENT, LIMIT_HZ, LIMIT_DB = 10, 10, 1.0


def check_spreads(config):
    """Delay and Doppler spread for every grid point."""
    system, grid = config.system, config.channel
    symbol_s = system.symbol_samples / system.sample_rate_hz
    step_s = SYMBOLS_BETWEEN * symbol_s
    frequencies = np.arange(0, system.num_subcarriers, COMB) * system.subcarrier_spacing_hz
    rng = np.random.default_rng(11)
    ok = True
    print("| Speed (m/s) | Delay spread set (ns) | Measured (ns) "
          "| Doppler set (Hz) | Measured (Hz) |")
    print("|---|---|---|---|---|")
    for speed, delay in grid.all_conditions():
        doppler = system.max_doppler_hz(speed)
        channels = draw_channels(rng, CHANNELS, delay * 1e-9, doppler, grid.model)
        clean = channels.frequency_response(np.arange(SNAPSHOTS) * step_s, frequencies)
        noise = rng.normal(size=(2, *clean.shape)) / np.sqrt(20)  # 10 dB SINR
        result = estimate_context(clean + noise[0] + 1j * noise[1],
                                  COMB * system.subcarrier_spacing_hz, step_s)
        measured_ns = result.delay_spread_s * 1e9
        # Near 0 Hz a percentage makes no sense, so an absolute limit is used as well
        ok &= abs(measured_ns - delay) <= LIMIT_PERCENT / 100 * delay
        ok &= abs(result.max_doppler_hz - doppler) <= max(LIMIT_PERCENT / 100 * doppler, LIMIT_HZ)
        print(f"| {speed} | {delay} | {measured_ns:.0f} | {doppler:.0f} "
              f"| {result.max_doppler_hz:.0f} |", flush=True)
    return ok


def check_profiles(config):
    """Delay spread and channel power for every multipath profile.

    Doppler is printed but not judged: a direct path only shifts the frequency, so the
    estimate, which assumes many moving paths, reads much lower in TDL-D and TDL-E.
    """
    system, rng = config.system, np.random.default_rng(13)
    step_s = SYMBOLS_BETWEEN * system.symbol_samples / system.sample_rate_hz
    frequencies = np.arange(0, system.num_subcarriers, COMB) * system.subcarrier_spacing_hz
    delay, doppler = 100, system.max_doppler_hz(30)
    ok = True
    print("| Profile | Delay spread set (ns) | Measured (ns) | Power | Doppler set (Hz) "
          "| Measured (Hz) |")
    print("|---|---|---|---|---|---|")
    for profile in PROFILES:
        channels = draw_channels(rng, CHANNELS, delay * 1e-9, doppler, profile)
        clean = channels.frequency_response(np.arange(SNAPSHOTS) * step_s, frequencies)
        result = estimate_context(clean, COMB * system.subcarrier_spacing_hz, step_s)
        measured_ns, power = result.delay_spread_s * 1e9, np.mean(np.abs(clean) ** 2)
        ok &= abs(measured_ns - delay) <= LIMIT_PERCENT / 100 * delay
        ok &= abs(power - 1) <= LIMIT_PERCENT / 100
        print(f"| {profile} | {delay} | {measured_ns:.0f} | {power:.2f} | {doppler:.0f} "
              f"| {result.max_doppler_hz:.0f} |", flush=True)
    return ok


def check_sinr(config):
    """SINR through the complete uplink, with and without impairments."""
    system = config.system
    symbol_s = system.symbol_samples / system.sample_rate_hz
    shape = (SLOTS, system.num_ofdm_symbols, system.num_subcarriers)
    rng = np.random.default_rng(12)
    ok = True
    print("| SINR set (dB) | Measured without impairments (dB) | With impairments (dB) |")
    print("|---|---|---|")
    for sinr_db in config.channel.sinr_db:
        values = []
        for impaired in (False, True):
            symbols = random_qpsk(rng, shape)
            output = transmit_uplink(rng, modulate(symbols, system),
                                     Condition(3, 300, sinr_db), config, impaired)
            # Division by unit-power QPSK gives a noisy channel estimate
            estimates = demodulate(output.received, system) * symbols.conj()
            values.append(estimate_context(
                estimates, system.subcarrier_spacing_hz, symbol_s).sinr_db)
        ok &= abs(values[0] - sinr_db) <= LIMIT_DB
        print(f"| {sinr_db} | {values[0]:.1f} | {values[1]:.1f} |", flush=True)
    return ok


def main():
    """Run the selected checks. The exit code is 0 only if all of them pass."""
    checks = {"spreads": check_spreads, "profiles": check_profiles, "sinr": check_sinr}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", nargs="?", choices=[*checks, "all"], default="all")
    part = parser.parse_args().part
    config = load_config(Path(__file__).parents[1] / "configs")
    passed = [check(config) for name, check in checks.items() if part in (name, "all")]
    print("PASS" if all(passed) else "FAIL")
    return 0 if all(passed) else 1


if __name__ == "__main__":
    sys.exit(main())
