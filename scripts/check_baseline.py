# Author: Rajib Dash
"""Standard 5G uplink with link adaptation on this project's own channels.

This is what a learned waveform has to beat. Each device sends one slot in each TDD
period. Interference, hardware errors, HARQ and OLLA are included.
"""

import argparse
from dataclasses import replace

import numpy as np

from adaptive_waveform.channel.uplink import Condition
from adaptive_waveform.config import load_config
from adaptive_waveform.link.adaptation import run_adaptive

# Name -> DFT-s-OFDM, pilot symbols, CDM groups without data. With one group, the
# subcarriers between the pilots carry data. This is allowed for one user with CP-OFDM.
SETTINGS = {
    "CP-OFDM, 2 pilot symbols": (False, 2, 2),
    "CP-OFDM, 1 pilot symbol shared with data": (False, 1, 1),
    "CP-OFDM, 2 pilot symbols shared with data": (False, 2, 1),
    "CP-OFDM, 3 pilot symbols shared with data": (False, 3, 1),
    "DFT-s-OFDM, 2 pilot symbols": (True, 2, 2),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("speed_mps", type=float)
    parser.add_argument("--sinr-db", type=float, default=15.0)
    parser.add_argument("--delay-spread-ns", type=float, default=100.0)
    parser.add_argument("--no-phase-noise", action="store_true")
    parser.add_argument("--no-tracking", action="store_true",
                        help="the receiver does not know the timing and frequency error")
    parser.add_argument("--settings", type=int, nargs="+", default=range(len(SETTINGS)),
                        help="numbers of the settings to run, the first is the reference")
    parser.add_argument("--devices", type=int, default=12)
    parser.add_argument("--slots", type=int, default=70)
    parser.add_argument("--settling", type=int, default=20, help="first slots, not counted")
    a = parser.parse_args()
    config = load_config()
    if a.no_phase_noise:
        config = replace(config, impairments=replace(
            config.impairments, phase_noise_linewidth_hz=0.0))
    if a.no_tracking:
        config = replace(config, link=replace(config.link, track_device_errors=False))
    condition = Condition(a.speed_mps, a.delay_spread_ns, a.sinr_db)
    print(f"{a.speed_mps:g} m/s, {a.delay_spread_ns:g} ns, {a.sinr_db:g} dB SINR, phase noise "
          f"{config.impairments.phase_noise_linewidth_hz:g} Hz, device errors "
          f"{'not ' if a.no_tracking else ''}tracked, {a.devices} devices, "
          f"{a.slots - a.settling} counted slots each. +- is a 95% interval.")

    def margin(values):
        """Devices are independent of each other, the slots of one device are not."""
        return 1.96 * values.std(ddof=1) / np.sqrt(len(values))

    reference = None
    for name, (precoding, pilots, groups) in [list(SETTINGS.items())[i] for i in a.settings]:
        # The same seed gives every setting the same devices, so differences are clearer
        result = run_adaptive(np.random.default_rng(0), config, condition, a.devices, a.slots,
                              a.settling, transform_precoding=precoding,
                              num_dmrs_symbols=pilots, cdm_groups_without_data=groups)
        rate = result.efficiency
        reference = rate if reference is None else reference
        change = (rate - reference) / reference.mean()
        print(f"{name}: {rate.mean():.2f} +- {margin(rate):.2f} bits per resource element "
              f"({change.mean():+.1%} +- {margin(change):.1%}), first BLER {result.bler:.0%}, "
              f"offset {result.offset_db.mean():.1f} dB", flush=True)


if __name__ == "__main__":
    main()
