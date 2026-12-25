# Author: Rajib Dash
"""Checks that the standard signal in the comparison always uses a good setting.

Compares the rule in ``training.yaml`` with all standard settings: QPSK to 64QAM, one to
four pilot symbols, with and without data between the pilots. A weak rule would make the
learned waveforms look better than they are. Uses the classical receiver. Needs PyTorch.
"""

import argparse

import numpy as np
import torch

from adaptive_waveform.channel.uplink import Condition
from adaptive_waveform.config import load_config
from adaptive_waveform.link.simulate import link_config
from adaptive_waveform.training.evaluation import (
    STANDARD_SETTINGS, Classical, Rule, grid_rate, same_channels)


def compare(config, condition, devices, seed=7):
    """Rate of the rule, and the best setting with its rate. All use the same channels."""
    channels = same_channels(config, condition, devices, seed)
    rates = {setting: grid_rate(Classical(*setting), channels, seed).mean()
             for setting in STANDARD_SETTINGS}
    best = max(rates, key=rates.get)
    return grid_rate(Rule(config.training), channels, seed).mean(), best, rates[best]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--devices", type=int, default=100)
    parser.add_argument("--speeds", type=float, nargs="+", help="default: all of channel.yaml")
    arguments = parser.parse_args()
    torch.set_num_threads(1)
    config = load_config()
    config = link_config(config, config.training.num_resource_blocks)
    low, high = config.training.sinr_db
    losses = []
    print("speed delay SINR | rule | best setting (bits, pilot symbols, CDM groups)")
    for speed in arguments.speeds or config.channel.speed_mps:
        for delay in config.channel.delay_spread_ns:
            for sinr in (s for s in config.channel.sinr_db if low <= s <= high):
                rule, best, value = compare(
                    config, Condition(speed, delay, sinr), arguments.devices)
                losses.append(1 - rule / value)
                print(f"{speed:5g} {delay:5g} {sinr:4g} | {rule:.3f} | {value:.3f} {best}",
                      flush=True)
    print(f"The rule loses {100 * np.mean(losses):.1f}% on average and at most "
          f"{100 * max(losses):.1f}% against the best setting")


if __name__ == "__main__":
    main()
