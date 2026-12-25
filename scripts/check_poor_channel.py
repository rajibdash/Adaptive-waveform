# Author: Rajib Dash
"""Shows what poor channels do to standard OFDM and to the context estimate."""

from pathlib import Path

import numpy as np

from adaptive_waveform.channel.models import draw_channels
from adaptive_waveform.channel.uplink import poor_conditions, transmit_uplink
from adaptive_waveform.config import load_config
from adaptive_waveform.context import estimate_context
from adaptive_waveform.phy.ofdm import demodulate, modulate, random_qpsk

# Slots averaged for each result
SLOTS = 40


def sinr_ceiling_db(rng, config, speed, delay_ns):
    """SINR left without noise or interference: only ICI and symbol overlap remain."""
    system = config.system
    grid = random_qpsk(rng, (SLOTS, system.num_ofdm_symbols, system.num_subcarriers))
    channels = draw_channels(rng, SLOTS, delay_ns * 1e-9, system.max_doppler_hz(speed))
    received = demodulate(channels.apply(modulate(grid, system), system.sample_rate_hz), system)
    # Compare with the channel in the middle of each symbol. What remains is ICI and
    # symbol overlap.
    middle = (np.arange(system.num_ofdm_symbols) * system.symbol_samples
              + system.first_cp_length_samples
              + system.fft_size / 2) / system.sample_rate_hz
    frequencies = ((np.arange(system.num_subcarriers) - system.num_subcarriers // 2)
                   * system.subcarrier_spacing_hz)
    wanted = channels.frequency_response(middle, frequencies) * grid
    # The first symbol has no predecessor and so no overlap. It is left out.
    error = np.mean(np.abs(received - wanted)[:, 1:] ** 2)
    return -10 * np.log10(error / np.mean(np.abs(wanted[:, 1:]) ** 2))


def main():
    """Print the SINR ceilings and the context estimates."""
    config = load_config(Path(__file__).parents[1] / "configs")
    system, rng = config.system, np.random.default_rng(21)
    symbol_s = system.symbol_samples / system.sample_rate_hz

    print("| Speed (m/s) | Delay spread (ns) | SINR ceiling of standard CP-OFDM (dB) |")
    print("|---|---|---|")
    for speed, delay in ((3, 100), (3, 300), (100, 100), (3, 1000), (100, 1000)):
        print(f"| {speed} | {delay} | {sinr_ceiling_db(rng, config, speed, delay):.0f} |",
              flush=True)

    print(f"\n| Poor channel | Set: delay (ns), Doppler (Hz), SINR (dB) "
          f"| Estimated from {SLOTS} slots |")
    print("|---|---|---|")
    for name, condition in poor_conditions(config.channel).items():
        symbols = random_qpsk(rng, (SLOTS, system.num_ofdm_symbols, system.num_subcarriers))
        output = transmit_uplink(rng, modulate(symbols, system), condition, config)
        result = estimate_context(demodulate(output.received, system) * symbols.conj(),
                                  system.subcarrier_spacing_hz, symbol_s)
        doppler = system.max_doppler_hz(condition.speed_mps)
        print(f"| {name} | {condition.delay_spread_ns}, {doppler:.0f}, {condition.sinr_db} "
              f"| {result.delay_spread_s * 1e9:.0f}, {result.max_doppler_hz:.0f}, "
              f"{result.sinr_db:.1f} |", flush=True)


if __name__ == "__main__":
    main()
