# Author: Rajib Dash
"""How fast does the agent react when the signal is suddenly blocked?

Runs the complete loop: channel, context estimate from one received slot, then the
decision of the control agent. Prints the reaction and the recovery time.
"""

from pathlib import Path

import numpy as np

from adaptive_waveform.agent.controller import Observation, Waveform, WaveformAgent
from adaptive_waveform.channel.blockage import blockage_loss_db
from adaptive_waveform.channel.uplink import Condition, transmit_uplink
from adaptive_waveform.config import load_config
from adaptive_waveform.context import estimate_context
from adaptive_waveform.phy.ofdm import demodulate, modulate, random_qpsk

START_MS, TOTAL_MS = 100.0, 600.0
NORMAL_SINR_DB, SPEED_MPS, DELAY_NS = 10.0, 3, 100
RUNS = 10  # Independent devices, because fading changes the reaction time


def run(rng, config):
    """All devices at once: for each, a list of (time, decision)."""
    system, blockage = config.system, config.channel.blockage
    symbol_s = system.symbol_samples / system.sample_rate_hz
    agents = [WaveformAgent([Waveform("CP-OFDM"), Waveform("DFT-s-OFDM")], config.agent)
              for _ in range(RUNS)]
    history = [[] for _ in agents]
    times = np.arange(0, TOTAL_MS, blockage.measurement_interval_ms)
    for time_ms, loss_db in zip(times, blockage_loss_db(times, START_MS, blockage)):
        symbols = random_qpsk(rng, (RUNS, system.num_ofdm_symbols, system.num_subcarriers))
        output = transmit_uplink(rng, modulate(symbols, system), Condition(
            SPEED_MPS, DELAY_NS, NORMAL_SINR_DB - loss_db), config)
        estimates = demodulate(output.received, system) * symbols.conj()
        # The measurement is used one interval later, as in the proposed TDD pattern
        now_ms = time_ms + blockage.measurement_interval_ms
        for device, agent in enumerate(agents):
            context = estimate_context(estimates[device:device + 1],
                                       system.subcarrier_spacing_hz, symbol_s)
            history[device].append((now_ms, agent.decide(Observation(
                time_ms=now_ms, context_time_ms=time_ms,
                doppler_hz=context.max_doppler_hz,
                delay_spread_ns=context.delay_spread_s * 1e9,
                sinr_db=context.sinr_db, power_headroom_db=6, available_symbols=26,
                decoder_available=True))))
    return history


def main():
    """Print the times relative to the start and the end of the blockage."""
    config = load_config(Path(__file__).parents[1] / "configs")
    blockage, limit = config.channel.blockage, config.agent.min_sinr_db
    end_ms = START_MS + blockage.duration_ms
    reaction, recovery, false_alarms = [], [], 0
    for history in run(np.random.default_rng(22), config):
        # A signal too weak to measure also ends the normal choice
        poor = [(t, d.reason in ("poor channel", "invalid measurement"))
                for t, d in history]
        reaction.append(next(t for t, p in poor if p and t > START_MS) - START_MS)
        # Recovered at the first time after which the poor state does not return
        recovery.append(max(t for t, p in poor if p) + blockage.measurement_interval_ms - end_ms)
        false_alarms += sum(p for t, p in poor if t <= START_MS)
    # The SINR falls linearly, so the limit is crossed after this time
    crossing = (NORMAL_SINR_DB - limit) / blockage.depth_db * blockage.transition_ms
    print(f"SINR falls below {limit:.0f} dB after {crossing:.0f} ms")
    print(f"Robust or fallback waveform after {np.median(reaction):.0f} ms "
          f"(slowest of {RUNS}: {max(reaction):.0f} ms)")
    print(f"Normal choice again {np.median(recovery):.0f} ms after the return starts "
          f"(slowest: {max(recovery):.0f} ms)")
    print(f"False alarms before the blockage: {false_alarms}")


if __name__ == "__main__":
    main()
