# Author: Rajib Dash
"""Trains a neural encoder and decoder and saves the pair in ``results/models/``.

Needs PyTorch. One scheme takes about an hour on one processor core, so the three schemes
can be trained at the same time.
"""

import argparse
from dataclasses import replace
from pathlib import Path

import torch
import yaml

from adaptive_waveform.config import load_config
from adaptive_waveform.link.simulate import link_config
from adaptive_waveform.training.trainer import SCHEMES, save, train

ROOT = Path(__file__).parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scheme", choices=SCHEMES)
    parser.add_argument("--steps", type=int, nargs=2, metavar=("NORMAL", "ROBUST"),
                        help="instead of the values in training.yaml")
    parser.add_argument("--low-sinr", action="store_true",
                        help="train for a weak signal, with training_low_sinr.yaml")
    parser.add_argument("--bits", type=int, choices=(2, 4, 6),
                        help="bits per grid position, instead of the value in the settings. "
                             "The number becomes part of the file name")
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--output", type=Path,
                        help="default: results/models, or results/models_low_sinr")
    arguments = parser.parse_args()
    torch.set_num_threads(arguments.threads)
    torch.set_flush_denormal(True)  # Very small numbers are slow on some processors

    config = load_config(ROOT / "configs")
    changes = {}
    if arguments.low_sinr:
        changes = yaml.safe_load((ROOT / "configs" / "training_low_sinr.yaml").read_text())
    if arguments.bits:
        changes["bits_per_symbol"] = arguments.bits
    config = replace(config, training=replace(config.training, **changes))
    if arguments.steps:
        normal, robust = arguments.steps
        config = replace(config, training=replace(
            config.training, steps=normal,
            robust=replace(config.training.robust, steps=robust)))
    config = link_config(config, config.training.num_resource_blocks)
    folder = arguments.output or (
        ROOT / "results" / ("models_low_sinr" if arguments.low_sinr else "models"))
    folder.mkdir(parents=True, exist_ok=True)
    name = arguments.scheme + (f"_{arguments.bits}bit" if arguments.bits else "")
    path = folder / f"{name}.pt"

    def report(model, values):
        """Show the progress. A state that was kept is also saved."""
        print(f"{arguments.scheme}, {values['part']} part, step {values['step']}: "
              f"bits per position {values['normal']:.4f} on normal and "
              f"{values['changed']:.4f} on changed channels, "
              f"{'kept' if values['kept'] else 'not kept'}, "
              f"{values['skipped']} invalid steps, {values['seconds'] / 60:.1f} min", flush=True)
        if values["kept"]:
            save(path, model, config.training)

    model, _ = train(arguments.scheme, config, report)
    save(path, model, config.training)
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
