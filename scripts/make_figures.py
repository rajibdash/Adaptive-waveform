# Author: Rajib Dash
"""Creates the figures in docs/figures/ from the output of the check scripts.

The numbers are read from the printed tables, so a figure always shows what the code
calculates. Needs matplotlib: pip install -e ".[plots]"
"""

import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import matplotlib
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

matplotlib.use("Agg")  # Writes files, needs no display
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).parents[1]
OUTPUT = ROOT / "docs" / "figures"
BLUE, ORANGE, GREEN = "#257de0", "#f47230", "#00b894"  # Distinct for colour-blind readers
TEXT, MUTED, GRID = "#191919", "#666666", "#e4e4e4"

COMMANDS = {
    "need": ["check_adaptation_need.py"],
    "spreads": ["check_channel.py", "spreads"],
    "sinr": ["check_channel.py", "sinr"],
    "poor": ["check_poor_channel.py"],
    "papr": ["check_papr_precoding.py"],
    "capacity": ["capacity_tradeoff.py"],
}


def run(command):
    """Output of one check script. A failed check stops the figure creation."""
    script, *arguments = command
    return subprocess.run([sys.executable, ROOT / "scripts" / script, *arguments],
                          capture_output=True, text=True, check=True).stdout


def table(text, columns):
    """Numeric rows of a printed Markdown table with this many columns."""
    rows = []
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        try:
            values = [float(cell) for cell in cells]
        except ValueError:
            continue  # Header, separator or text row
        if len(values) == columns:
            rows.append(values)
    if not rows:
        raise ValueError("no table found in the script output")
    return np.array(rows)


def style(axis, title, x_label, y_label):
    """Same quiet look for every plot."""
    axis.set_title(title, loc="left", fontsize=11, color=TEXT, pad=10)
    axis.set_xlabel(x_label, color=MUTED)
    axis.set_ylabel(y_label, color=MUTED)
    axis.tick_params(colors=MUTED, length=0)
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color(GRID)
    axis.set_axisbelow(True)


def save(figure, name):
    figure.savefig(OUTPUT / f"{name}.svg", bbox_inches="tight", facecolor="white",
                   metadata={"Date": None})  # No date, so equal data gives an equal file
    plt.close(figure)


def adaptation_need(text, delay_ns=100):
    """Heat map: number of pilots as text, gain over 2 pilots as colour."""
    rows = table(text, 7)
    rows = rows[rows[:, 1] == delay_ns]
    speeds, sinrs = np.unique(rows[:, 0]), np.unique(rows[:, 2])
    gain = np.zeros((len(speeds), len(sinrs)))
    figure, axis = plt.subplots(figsize=(8, 3.8))
    for speed, _, sinr, best, _, _, percent in rows:
        row, column = np.searchsorted(speeds, speed), np.searchsorted(sinrs, sinr)
        gain[row, column] = percent
        label = f"{best:.0f}" if percent < 0.05 else f"{best:.0f}\n+{percent:.0f}%"
        axis.text(column, row, label, ha="center", va="center", fontsize=10,
                  color="white" if percent > 18 else TEXT)
    ramp = LinearSegmentedColormap.from_list("blue", ["#f3f8fe", "#84b9f3", BLUE, "#0e3d7e"])
    axis.imshow(gain, cmap=ramp, aspect="auto", origin="lower")
    axis.set_xticks(range(len(sinrs)), [f"{x:.0f}" for x in sinrs])
    axis.set_yticks(range(len(speeds)), [f"{x:.0f}" for x in speeds])
    # White lines separate the cells
    axis.set_xticks(np.arange(len(sinrs) + 1) - 0.5, minor=True)
    axis.set_yticks(np.arange(len(speeds) + 1) - 0.5, minor=True)
    axis.grid(which="minor", color="white", linewidth=2)
    axis.tick_params(which="minor", length=0)
    style(axis, f"Best number of DM-RS symbols, and gain over the usual 2 "
                f"(TDL-C, {delay_ns} ns)", "SINR (dB)", "Speed (m/s)")
    axis.spines[["left", "bottom"]].set_visible(False)
    save(figure, "adaptation_need")


def context_accuracy(spreads, sinr):
    """Set value against measured value. Points on the line are exact."""
    spread, quality = table(spreads, 5), table(sinr, 3)
    figure, axes = plt.subplots(1, 3, figsize=(11, 3.7))
    panels = [("Delay spread (ns)", spread[:, 1], [(spread[:, 2], BLUE, None)]),
              ("Maximum Doppler shift (Hz)", spread[:, 3], [(spread[:, 4], BLUE, None)]),
              ("SINR (dB)", quality[:, 0], [(quality[:, 1], BLUE, "Ideal hardware"),
                                            (quality[:, 2], ORANGE, "With impairments")])]
    for axis, (title, setting, series) in zip(axes, panels):
        ends = [setting.min(), setting.max()]
        axis.plot(ends, ends, color=MUTED, linewidth=1.2, linestyle=(0, (5, 3)), zorder=1)
        for measured, colour, label in series:
            axis.scatter(setting, measured, s=48, color=colour, edgecolor="white",
                         linewidth=1, label=label, zorder=2)
        axis.grid(color=GRID, linewidth=0.8)
        style(axis, title, "Set", "Measured")
    axes[2].legend(frameon=False, loc="upper left", labelcolor=TEXT)
    figure.tight_layout(w_pad=2.5)
    save(figure, "context_accuracy")


def sinr_ceiling(text):
    """Horizontal bars, one for each channel."""
    rows = table(text, 3)
    labels = [f"{speed:.0f} m/s, {delay:.0f} ns" for speed, delay, _ in rows]
    figure, axis = plt.subplots(figsize=(8, 2.9))
    axis.barh(labels, rows[:, 2], height=0.5, color=BLUE)
    for i, value in enumerate(rows[:, 2]):
        axis.text(value + 0.7, i, f"{value:.0f}", va="center", color=TEXT)
    axis.invert_yaxis()
    axis.grid(axis="x", color=GRID, linewidth=0.8)
    style(axis, "Highest possible SINR without noise (dB)", "", "")
    save(figure, "sinr_ceiling")


def papr(text):
    """Two bars for each case, one for each waveform."""
    values = {name: [float(x) for x in re.findall(rf"^{name}, .*: ([\d.]+) dB", text, re.M)]
              for name in ("CP-OFDM", "DFT-s-OFDM")}
    cases = ["1 layer", "2 layers", "4 layers", "1 layer, weights\nchange in frequency"]
    figure, axis = plt.subplots(figsize=(8, 3.5))
    for shift, (name, colour) in zip((-0.17, 0.17),
                                     (("CP-OFDM", BLUE), ("DFT-s-OFDM", ORANGE))):
        positions = np.arange(len(cases)) + shift
        axis.bar(positions, values[name], width=0.3, color=colour, label=name)
        for x, value in zip(positions, values[name]):
            axis.text(x, value + 0.15, f"{value:.1f}", ha="center", color=TEXT, fontsize=9)
    axis.set_xticks(range(len(cases)), cases)
    axis.set_ylim(0, 14)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.legend(frameon=False, ncols=2, loc="upper right", labelcolor=TEXT)
    style(axis, "PAPR, 99th percentile (dB)", "", "")
    save(figure, "papr")


def allowed_loss(text):
    """One line for each saving, named at its end."""
    sinr = [float(x) for x in re.search(r"\| SINR \(dB\) \| (.*) \|", text)[1].split("|")]
    figure, axis = plt.subplots(figsize=(8, 3.7))
    for name, colour in (("no pilots and no CP", GREEN), ("no pilots", ORANGE),
                         ("one pilot symbol", BLUE)):
        row = re.search(rf"\| {name}: .*?\(dB\) \| (.*) \|", text)[1]
        loss = [float(x) for x in row.split("|")]
        axis.plot(sinr, loss, color=colour, linewidth=2, marker="o", markersize=7,
                  markeredgecolor="white")
        axis.text(sinr[-1] + 0.7, loss[-1], f"{name[0].upper()}{name[1:]}: {loss[-1]} dB",
                  va="center", color=TEXT)
    axis.set_ylim(0)
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    style(axis, "SINR loss at which the saving is used up (dB)", "SINR (dB)", "")
    save(figure, "allowed_loss")


def main():
    """Run all check scripts, two at a time, and draw every figure."""
    OUTPUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 10,
                         "svg.hashsalt": "adaptive-waveform"})
    with ThreadPoolExecutor(max_workers=2) as pool:
        text = dict(zip(COMMANDS, pool.map(run, COMMANDS.values())))
    adaptation_need(text["need"])
    context_accuracy(text["spreads"], text["sinr"])
    sinr_ceiling(text["poor"])
    papr(text["papr"])
    allowed_loss(text["capacity"])
    print(f"5 figures written to {OUTPUT}")


if __name__ == "__main__":
    main()
