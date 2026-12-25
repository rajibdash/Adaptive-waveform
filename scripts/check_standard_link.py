# Author: Rajib Dash
"""Completion check of WI-3: the standard link against theory and 3GPP requirements.

``theory``: noise power, error rate without coding and channel estimation error.
``requirement NAME``: throughput at the SINR required by TS 38.104 clause 8.2.
"""

import argparse
import sys
from dataclasses import replace

import numpy as np

from adaptive_waveform.channel.uplink import Condition, transmit_uplink
from adaptive_waveform.config import SPEED_OF_LIGHT_MPS, load_config
from adaptive_waveform.link.simulate import Link, LinkResult, true_channel
from adaptive_waveform.phy.modulation import Mcs
from adaptive_waveform.phy.ofdm import demodulate, modulate

REQUIRED_THROUGHPUT = 0.7
# TS 38.104 Tables 8.2.1.2-5 and 8.2.2.2-2, one transmit and two receive antennas, 30 kHz:
# profile, delay spread, Doppler, MCS of the reference channel, resource blocks,
# DFT-s-OFDM, required SINR in dB (called SNR in the standard: there is no interference)
REQUIREMENTS = {
    "qpsk": ("TDLB100", 100, 400, Mcs(2, 193), 51, False, -2.9),
    "16qam": ("TDLC300", 300, 100, Mcs(4, 658), 51, False, 10.2),
    "64qam": ("TDLA30", 30, 10, Mcs(6, 567), 51, False, 12.5),
    "dft_s_ofdm": ("TDLB100", 100, 400, Mcs(2, 193), 24, True, -2.5),
}


def noise_only(config):
    """The 3GPP tests have no interference."""
    source = replace(config.channel.interference, type="none")
    return replace(config, channel=replace(config.channel, interference=source))


def test_link(config, name, offset_db=0.0):
    """The link of one requirement, ``offset_db`` away from the required SINR."""
    profile, spread, doppler, mcs, num_prb, precoding, sinr_db = REQUIREMENTS[name]
    speed = doppler * SPEED_OF_LIGHT_MPS / config.system.carrier_frequency_hz
    condition = Condition(speed, spread, sinr_db + offset_db, profile=profile)
    return Link(noise_only(config), condition, mcs, precoding, num_prb, num_rx=2,
                with_impairments=False, num_dmrs_symbols=2, cdm_groups_without_data=2)


def check_requirement(config, name, blocks, seed=0):
    """Throughput at and below the required SINR. Returns whether the link passes."""
    passed = False
    for offset in (-4.0, -3.0, -2.0, 0.0):
        link, total = test_link(config, name, offset), LinkResult(0, 0, 0, 0)
        for part in range(0, blocks, 25):
            rng = np.random.default_rng([seed, part])
            total += link.run(rng, min(25, blocks - part))
        print(f"{name}: {link.condition.sinr_db:6.1f} dB, throughput "
              f"{total.throughput:6.1%}, first transmission BLER {total.bler:6.1%}", flush=True)
        if offset == 0:
            passed = total.throughput >= REQUIRED_THROUGHPUT
    print(f"Required: {REQUIRED_THROUGHPUT:.0%} at {link.condition.sinr_db} dB: "
          f"{'PASS' if passed else 'FAIL'}")
    return passed


def flat_rayleigh_ber(sinr):
    """Theory: QPSK, two receive antennas, independent Rayleigh fading, known channel."""
    mean = np.sqrt(sinr / 2 / (1 + sinr / 2))  # Each of the two bits has half the power
    return ((1 - mean) / 2) ** 2 * (2 + mean)


def check_theory(config, blocks, seed=0):
    """Compare the parts of the link with formulas. Returns whether all agree."""
    config, rng, passed = noise_only(config), np.random.default_rng(seed), True

    def report(what, measured, expected, tolerance):
        nonlocal passed
        good = abs(measured / expected - 1) <= tolerance
        passed &= good
        print(f"{what}: measured {measured:.4f}, theory {expected:.4f}, "
              f"{'PASS' if good else 'FAIL'}")

    for precoding in (False, True):
        # Without delay spread, every subcarrier fades alike and both waveforms are equal
        condition = Condition(0.0, 0.0, 3.0, profile="TDL-A")
        link = Link(config, condition, Mcs(2, 193), precoding, 6, 2, False)
        code, wrong = link.pusch.code, 0.0
        for _ in range(20):
            bits = rng.integers(0, 2, (blocks, code.transport_block_size), np.uint8)
            llrs, _, _ = link.send(rng, bits, known_channel=True)
            wrong += np.mean((llrs < 0) != code.encode(bits)) / 20
        report(f"Bit error rate without coding, {'DFT-s-OFDM' if precoding else 'CP-OFDM'}",
               wrong, flat_rayleigh_ber(10 ** 0.3), 0.06)

    link = test_link(config, "qpsk")
    system, sinr = link.config.system, 10 ** (link.condition.sinr_db / 10)
    bits = rng.integers(0, 2, (blocks, link.pusch.transport_block_size), np.uint8)
    grid = link.pusch.grid(bits)
    output = transmit_uplink(rng, modulate(grid, system), link.condition, link.config, False)
    received, channel = demodulate(output.received, system), true_channel(output, system)
    report("Noise power on the grid", np.mean(np.abs(received - channel * grid) ** 2),
           1 / sinr, 0.02)
    noise, _ = link.receiver.noise(received)
    report("Noise power measured by the receiver", noise.mean(), 1 / sinr, 0.02)
    estimate, error = link.receiver.estimate_channel(received, noise)
    report("Channel estimation error", np.mean(np.abs(estimate - channel) ** 2),
           error.mean(), 0.05)
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=("theory", *REQUIREMENTS))
    parser.add_argument("--blocks", type=int, default=200)
    arguments = parser.parse_args()
    config = load_config()
    if arguments.check == "theory":
        # Formulas need fewer blocks than error rates of whole blocks
        return 0 if check_theory(config, arguments.blocks // 4) else 1
    return 0 if check_requirement(config, arguments.check, arguments.blocks) else 1


if __name__ == "__main__":
    sys.exit(main())
