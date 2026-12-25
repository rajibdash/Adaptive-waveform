# Author: Rajib Dash
"""Writes the training, held-out and unseen-profile channel sets to data/."""

import argparse
import json
import subprocess
from dataclasses import asdict
from pathlib import Path

from adaptive_waveform.channel.dataset import SPLITS, make_split, save_split
from adaptive_waveform.config import load_config

ROOT = Path(__file__).parents[1]


def git(*arguments):
    """Output of a git command, or None if it fails."""
    result = subprocess.run(["git", "-C", ROOT, *arguments], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def main():
    """Write all splits and a description that makes them reproducible."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-condition", type=int, default=200)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "channels")
    options = parser.parse_args()

    config = load_config(ROOT / "configs")
    options.output.mkdir(parents=True, exist_ok=True)
    for split in SPLITS:
        channels = make_split(config, split, options.per_condition, options.seed)
        save_split(options.output / f"{split}.npz", channels)
        print(f"{split}: {len(channels)} conditions x {options.per_condition} channels")
    # Seed, code version and settings are enough to create the same data again
    (options.output / "metadata.json").write_text(json.dumps({
        "seed": options.seed,
        "per_condition": options.per_condition,
        "code_version": git("rev-parse", "HEAD"),
        "uncommitted_changes": bool(git("status", "--porcelain")),
        "config": asdict(config),
    }, indent=2))


if __name__ == "__main__":
    main()
