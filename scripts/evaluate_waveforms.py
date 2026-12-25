# Author: Rajib Dash
"""Compares the trained pairs with the best standard signal in the complete uplink.

    rate         bits per grid position that an ideal code could deliver
    coded        transport blocks with the LDPC code of 5G
    radio        PAPR and ACLR against the limits in constraints.yaml
    calibration  whether the soft bits are as certain as they claim
    signal       what the encoders have learned to send
    robustness   one change at a time, mostly outside the range of the training

Four systems are compared, and all of them meet the same channels:

    classical    standard signal, LMMSE receiver
    standard     standard signal, neural decoder
    fixed        one learned waveform, neural decoder
    adaptive     learned waveform that follows the channel, neural decoder

A folder can also hold ``adaptive_6bit``, a control with more bits for each position.

Needs PyTorch and the models from ``scripts/train_waveforms.py``.
"""

import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np
import torch
import yaml

from adaptive_waveform.channel.uplink import Condition
from adaptive_waveform.config import PowerAmplifierConfig, TrainingConfig, load_config
from adaptive_waveform.link.simulate import link_config
from adaptive_waveform.metrics import aclr_db, papr_db
from adaptive_waveform.models.encoder import context_vector
from adaptive_waveform.training import evaluation
from adaptive_waveform.training.trainer import SCHEMES, load

ROOT = Path(__file__).parents[1]
SPLITS = ("training", "held_out", "unseen_profiles")
# Block sizes for the coded test, in data bits per grid position
# The steps are finer for low rates, where one step is a larger share
EFFICIENCIES = np.concatenate([np.arange(0.125, 2, 0.125), np.arange(2, 4.76, 0.25)])
GROUP_RESOURCE_BLOCKS = 400  # Devices times resource blocks that are simulated at once


def interval(values):
    """Mean and half of its 95% confidence interval."""
    return values.mean(), 1.96 * values.std(ddof=1) / np.sqrt(len(values))


def print_rates(title, rates):
    """One line: the mean of each system, and the gain of the learned ones."""
    text = " ".join(f"{name} {value.mean():.3f}" for name, value in rates.items())
    # The same devices in each system, so the differences are compared device by device
    gains = []
    for name, reference in (("standard", "classical"), ("fixed", "standard"),
                            ("adaptive", "standard"), ("adaptive", "fixed"),
                            ("adaptive_6bit", "standard"), ("adaptive", "adaptive_6bit")):
        if name not in rates or reference not in rates:
            continue
        mean, half = interval(rates[name] - rates[reference])
        base = rates[reference].mean()
        gains.append(f"{name}/{reference} {100 * mean / base:+.1f}% ±{100 * half / base:.1f}")
    print(f"{title}: {text} | {', '.join(gains)}", flush=True)


def check_rate(pairs, config, arguments):
    """Rate over all channels of one split, by speed and over all speeds."""
    for sinr in arguments.sinr:
        by_speed = {}
        for number, (profile, speed, delay) in enumerate(config.channel.split(arguments.split)):
            condition = Condition(speed, delay, sinr, profile=profile)
            for name, pair in pairs.items():
                by_speed.setdefault(speed, {}).setdefault(name, []).append(
                    evaluation.link_rate(pair, condition, config, arguments.devices, number))
        joined = {speed: {name: np.concatenate(parts) for name, parts in rates.items()}
                  for speed, rates in by_speed.items()}
        for speed, rates in joined.items():
            print_rates(f"{arguments.split}, {sinr:g} dB, {speed:g} m/s", rates)
        print_rates(f"{arguments.split}, {sinr:g} dB, all speeds",
                    {name: np.concatenate([r[name] for r in joined.values()]) for name in pairs})


def check_coded(pairs, config, arguments):
    """Delivered bits with real coding.

    First with one block size for all devices, the best one for each system. Then with the
    best size for each device: what perfect link adaptation could reach.
    """
    positions = config.system.num_ofdm_symbols * config.system.num_subcarriers
    sizes = [int(round(e * positions / 8)) * 8 for e in EFFICIENCIES]
    for speed in arguments.speeds:
        for sinr in arguments.sinr:
            condition = Condition(speed, arguments.delay, sinr)
            delivered, adapted, notes = {}, {}, []
            for name, pair in pairs.items():
                bits = evaluation.random_bits(pair, config, arguments.devices, 1)
                llrs = evaluation.link_llrs(pair, bits, condition, config, 1).numpy()
                used = evaluation.used_places(pair, condition, config)
                fitting = [s for s in sizes if s < 0.93 * used.sum()]
                failed = evaluation.block_errors(llrs, bits.numpy(), used, fitting,
                                                 config.link.ldpc_iterations, 2)
                good = np.array(fitting)[:, None] * ~failed / positions
                best = good.mean(1).argmax()
                delivered[name], adapted[name] = good[best], good.max(0)
                notes.append(f"{fitting[best]} ({100 * failed[best].mean():.0f}%)")
            print_rates(f"{speed:g} m/s, {sinr:g} dB", delivered)
            print(f"    block size (failed blocks): {', '.join(notes)}", flush=True)
            print_rates(f"{speed:g} m/s, {sinr:g} dB, best size for each device", adapted)


def check_radio(pairs, config, arguments):
    """PAPR and ACLR, for the bandwidth of the training and the full bandwidth."""
    limits, amplifier = config.constraints, config.impairments.power_amplifier
    print(f"Limits: PAPR of CP-OFDM ({limits.max_papr_db} dB at 51 resource blocks), "
          f"ACLR {limits.min_aclr_db:g} dB")
    for blocks in (config.training.num_resource_blocks, 51):
        system = link_config(config, blocks).system
        for name, pair in pairs.items():
            if name == "classical":
                continue  # Sends the same signal as "standard"
            papr, aclr = [], []
            for speed in arguments.speeds:
                for sinr in arguments.sinr:
                    context = context_vector(torch.tensor([arguments.delay * 1e-9]),
                                             torch.tensor([system.max_doppler_hz(speed)]),
                                             torch.tensor([float(sinr)]))
                    grid = evaluation.transmitted_grid(
                        pair, context, arguments.devices, system.num_subcarriers, 1)
                    papr.append(papr_db(grid, system))
                    aclr.append(aclr_db(grid, system, amplifier))
            print(f"{blocks} resource blocks, {name}: PAPR {np.mean(papr):.2f} dB "
                  f"(highest {max(papr):.2f}), lowest ACLR {min(aclr):.1f} dB", flush=True)


def check_calibration(pairs, config, arguments):
    """Claimed and real share of correct bits."""
    for name, pair in pairs.items():
        for speed in arguments.speeds:
            llrs, sent = [], []
            for sinr in arguments.sinr:
                bits = evaluation.random_bits(pair, config, arguments.devices, 1)
                llrs.append(evaluation.link_llrs(
                    pair, bits, Condition(speed, arguments.delay, sinr), config, 1))
                sent.append(bits)
            rows = evaluation.calibration(torch.cat(llrs), torch.cat(sent))
            print(f"{name}, {speed:g} m/s, claimed -> real: "
                  + ", ".join(f"{a:.3f} -> {b:.3f}" for a, b, _ in rows), flush=True)


def check_signal(pairs, config, arguments):
    """Pilot share of each position, and the signal points of the strongest pilot position.

    The pilot share is the power of the average point divided by the total power: 1 for a
    pilot, 0 for normal data.
    """
    for name in ("standard", "fixed", "adaptive"):
        for speed in arguments.speeds:
            for sinr in arguments.sinr:
                context = context_vector(torch.tensor([arguments.delay * 1e-9]),
                                         torch.tensor([config.system.max_doppler_hz(speed)]),
                                         torch.tensor([float(sinr)]))
                with torch.no_grad():
                    table = pairs[name].encoder(context)[0].numpy()
                power = np.mean(np.abs(table) ** 2, axis=-1)
                share = np.abs(table.mean(-1)) ** 2 / power
                print(f"{name}, {speed:g} m/s, {sinr:g} dB: average pilot share "
                      f"{np.sum(share * power) / power.sum():.4f}")
                for comb, label in enumerate(("even", "odd")):
                    print(f"  {label} subcarriers, share: "
                          + " ".join(f"{v:.3f}" for v in share[:, comb]))
                    print(f"  {label} subcarriers, power: "
                          + " ".join(f"{v:.3f}" for v in power[:, comb]))
                if name == "standard":
                    continue
                pilot = np.unravel_index(share.argmax(), share.shape)
                data = np.unravel_index(share.argmin(), share.shape)
                for label, place in (("most pilot", pilot), ("least pilot", data)):
                    print(f"  points, {label}, symbol {place[0]}, comb {place[1]}: "
                          + " ".join(f"{v.real:.3f}{v.imag:+.3f}j" for v in table[place]))


def stress_case(config, normal, case):
    """Configuration, real channel and wrong beliefs of one case in robustness.yaml."""
    case = dict(case)
    condition = Condition(**{**normal, **case.pop("condition", {})})
    mismatch = {"residual_frequency_hz": case.pop("residual_frequency_hz", 0.0)}
    if "assumed" in case:
        mismatch["assumed"] = replace(condition, **case.pop("assumed"))
    hardware = dict(case.pop("impairments", {}))
    if "power_amplifier" in hardware:
        hardware["power_amplifier"] = PowerAmplifierConfig(**hardware["power_amplifier"])
    config = link_config(config, case.pop("num_resource_blocks",
                                          config.training.num_resource_blocks))
    if case:
        raise ValueError(f"unknown entries in robustness.yaml: {sorted(case)}")
    return replace(config, impairments=replace(config.impairments, **hardware)), \
        condition, mismatch


def check_robustness(pairs, config, arguments):
    """Rate in unusual situations. Failing means losing to the standard."""
    settings = yaml.safe_load((ROOT / "configs" / "robustness.yaml").read_text())
    for name, case in {"normal": {}, **settings["cases"]}.items():
        if arguments.cases and name not in arguments.cases:
            continue
        changed, condition, mismatch = stress_case(config, settings["normal"], case)
        # Wide signals need much memory, so the devices are simulated in small groups
        group = max(1, GROUP_RESOURCE_BLOCKS * 12 // changed.system.num_subcarriers)
        starts = range(0, arguments.devices, group)
        rates = {system: np.concatenate([
            evaluation.link_rate(pair, condition, changed,
                                 min(group, arguments.devices - start), 1 + start, **mismatch)
            for start in starts]) for system, pair in pairs.items()}
        print_rates(name, rates)
        for system in SCHEMES:
            mean, half = interval(rates[system] - rates["classical"])
            if mean + half < 0:
                print(f"    FAILS: {system} is worse than the classical receiver")


CHECKS = {"rate": check_rate, "coded": check_coded, "radio": check_radio,
          "calibration": check_calibration, "robustness": check_robustness,
          "signal": check_signal}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("check", choices=CHECKS)
    parser.add_argument("--models", type=Path, default=ROOT / "results" / "models")
    parser.add_argument("--split", choices=SPLITS, default="training")
    parser.add_argument("--sinr", type=float, nargs="+", default=[5.0, 15.0, 25.0])
    parser.add_argument("--speeds", type=float, nargs="+", default=[3.0, 30.0, 100.0])
    parser.add_argument("--delay", type=float, default=100.0, help="delay spread in ns")
    parser.add_argument("--cases", nargs="+", help="only these cases of the robustness check")
    parser.add_argument("--devices", type=int, default=50, help="for each channel")
    arguments = parser.parse_args()
    torch.set_num_threads(1)
    torch.set_flush_denormal(True)

    config = load_config(ROOT / "configs")
    config = link_config(config, config.training.num_resource_blocks)
    pairs = {"classical": evaluation.Rule(config.training)}
    for scheme in SCHEMES:
        pairs[scheme], _ = load(arguments.models / f"{scheme}.pt", TrainingConfig)
    if (control := arguments.models / "adaptive_6bit.pt").exists():
        pairs["adaptive_6bit"], _ = load(control, TrainingConfig)
    CHECKS[arguments.check](pairs, config, arguments)


if __name__ == "__main__":
    main()
