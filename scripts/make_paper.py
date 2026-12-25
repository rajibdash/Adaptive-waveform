# Author: Rajib Dash
"""Builds the research paper ``docs/paper/adaptive-waveform-paper.pdf``.

The text is in ``docs/paper/paper.html``. A line ``{{figure name}}`` is replaced by a figure
and ``{{value name}}`` by a number. All measured values are read from ``docs/results/``, so
the paper cannot differ from the results. Needs Google Chrome or Chromium for the PDF.
"""

import argparse
import html
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
RESULTS, PAPER = ROOT / "docs" / "results", ROOT / "docs" / "paper"
CHROME = ("google-chrome", "chromium", "chromium-browser",
          "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
INK, SOFT, GRID = "#1f2328", "#59636e", "#dde1e6"
COLORS = {"classical": "#7a7f87", "standard": "#2a78d6", "fixed": "#e0702a",
          "adaptive": "#0e8f63"}
NAMES = {"classical": "Classical", "standard": "Standard + neural decoder",
         "fixed": "Fixed learned", "adaptive": "Adaptive learned"}
SINRS = (5, 15, 25)


# --- Reading the results ------------------------------------------------------------------

def read(name):
    """Saved output of one check."""
    return (RESULTS / f"{name}.txt").read_text()


def rates(text):
    """Lines of ``print_rates`` as title -> (rates, gains in percent with their interval)."""
    found = {}
    for title, values, gains in re.findall(r"^(.+?): (classical .+?) \| (.+)$", text, re.M):
        found[title] = (
            {k: float(v) for k, v in re.findall(r"(\w+) ([\d.]+)", values)},
            {k: (float(m), float(h)) for k, m, h in
             re.findall(r"(\w+/\w+) ([+-][\d.]+)% ±([\d.]+)", gains)})
    return found


def signal(text):
    """Pilot shares of the encoders: (system, speed, SINR) -> (average, 14 x 2 shares)."""
    found = {}
    for block in re.split(r"\n(?=\w+, [\d.]+ m/s)", text):
        head = re.search(r"(\w+), ([\d.]+) m/s, ([\d.-]+) dB: average pilot share ([\d.]+)", block)
        if head:
            shares = [[float(v) for v in row.split()] for row in
                      re.findall(r"subcarriers, share: (.+)", block)]
            points = {label: [complex(p) for p in row.split()] for label, row in
                      re.findall(r"points, (\w+) pilot, [^:]+: (.+)", block)}
            found[head[1], float(head[2]), float(head[3])] = (float(head[4]), shares, points)
    return found


# --- Drawing ------------------------------------------------------------------------------

def text(x, y, value, size=11, color=INK, anchor="start", weight="400"):
    """One or several lines of text."""
    lines = str(value).split("\n")
    parts = "".join(f'<tspan x="{x}" dy="{0 if i == 0 else size * 1.3}">{html.escape(line)}'
                    "</tspan>" for i, line in enumerate(lines))
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{parts}</text>')


def box(x, y, width, height, title, body="", fill="#eef4fc", stroke="#2a78d6"):
    """A labelled box, with the text in the middle."""
    lines = title.count("\n") + 1 + (body.count("\n") + 1 if body else 0)
    top = y + height / 2 - lines * 7 + 11
    result = (f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="6" fill="{fill}" '
              f'stroke="{stroke}"/>' + text(x + width / 2, top, title, 11.5, INK, "middle", "600"))
    if body:
        result += text(x + width / 2, top + 14.5 * (title.count("\n") + 1), body, 10, SOFT,
                       "middle")
    return result


def arrow(points, label="", at=None, dashed=False):
    """A line with a head along the given points."""
    path = " ".join(f"{x},{y}" for x, y in points)
    style = ' stroke-dasharray="4 3"' if dashed else ""
    result = (f'<polyline points="{path}" fill="none" stroke="{SOFT}" stroke-width="1.4"{style} '
              'marker-end="url(#head)"/>')
    return result + (text(*at, label, 10, SOFT, "middle") if label else "")


def svg(width, height, *parts):
    """A complete drawing."""
    return (f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">'
            '<defs><marker id="head" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" '
            f'markerHeight="7" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="{SOFT}"/></marker>'
            f"</defs>{''.join(parts)}</svg>")


def legend(x, y, names, step=150):
    """Color and name of each system in one row."""
    return "".join(f'<rect x="{x + i * step}" y="{y - 9}" width="10" height="10" rx="2" '
                   f'fill="{COLORS[n]}"/>' + text(x + i * step + 15, y, NAMES[n], 10.5, SOFT)
                   for i, n in enumerate(names))


def bars(groups, series, values, top, unit, label, width=660, height=250):
    """Grouped bars. ``values`` gives (value, interval) for a group and a series."""
    left, bottom, low = 46, height - 34, min(0, *(values(g, s)[0] for g in groups for s in series))
    scale = (bottom - 34) / (top - low)

    def place(value):
        return bottom - (value - low) * scale
    parts = [text(left, 12, label, 10.5, SOFT)]
    for i in range(5):
        value = low + (top - low) * i / 4
        parts.append(f'<line x1="{left}" x2="{width}" y1="{place(value):.1f}" '
                     f'y2="{place(value):.1f}" stroke="{GRID}"/>'
                     + text(left - 6, place(value) + 3.5, f"{value:.3g}", 10, SOFT, "end"))
    room = (width - left) / len(groups)
    wide = min(44, room * 0.8 / len(series))
    for i, group in enumerate(groups):
        start = left + room * (i + 0.5) - wide * len(series) / 2
        for j, name in enumerate(series):
            value, half = values(group, name)
            x, y = start + j * wide, place(max(value, 0))
            tall = abs(place(0) - place(value))
            parts.append(f'<rect x="{x + 1:.1f}" y="{y:.1f}" width="{wide - 2:.1f}" '
                         f'height="{tall:.1f}" rx="2" fill="{COLORS[name]}"/>')
            end = y - 5
            if half:
                middle = x + wide / 2
                parts.append(f'<line x1="{middle}" x2="{middle}" y1="{place(value - half):.1f}" '
                             f'y2="{place(value + half):.1f}" stroke="{INK}" stroke-width="1.2"/>')
                end = place(value + half) - 4
            parts.append(text(x + wide / 2, end, f"{value:.{1 if unit == '%' else 2}f}{unit}",
                              9.5, INK, "middle"))
        parts.append(text(left + room * (i + 0.5), bottom + 16, group, 10.5, INK, "middle"))
    return svg(width, height, *parts, legend(left, height - 2, series))


# --- Figures ------------------------------------------------------------------------------

def figure_loop():
    """The complete system as a feedback loop."""
    return svg(
        700, 260,
        f'<rect x="4" y="22" width="180" height="230" rx="10" fill="none" stroke="{GRID}"/>',
        text(94, 16, "DEVICE (client)", 10, SOFT, "middle", "600"),
        f'<rect x="336" y="22" width="360" height="230" rx="10" fill="none" stroke="{GRID}"/>',
        text(516, 16, "BASE STATION (server)", 10, SOFT, "middle", "600"),
        box(20, 40, 148, 50, "LDPC encoder", "adds redundancy", "#f3f4f6", "#9aa1a9"),
        box(20, 120, 148, 56, "Neural encoder", "looks up signal points", "#e6f5ef", "#0e8f63"),
        box(20, 200, 148, 40, "Sounding signal", "", "#f3f4f6", "#9aa1a9"),
        box(208, 120, 104, 56, "Radio channel", "echoes, motion,\nnoise", "#fff4ea", "#e0702a"),
        box(352, 120, 150, 56, "Neural decoder", "soft bits", "#e6f5ef", "#0e8f63"),
        box(532, 120, 150, 56, "LDPC decoder", "checks the CRC", "#f3f4f6", "#9aa1a9"),
        box(352, 200, 150, 40, "Measure the context", "", "#eef4fc"),
        box(532, 40, 150, 50, "Control agent", "safety rules first", "#eef4fc"),
        arrow([(94, 90), (94, 118)]), arrow([(168, 148), (206, 148)]),
        arrow([(312, 148), (350, 148)]), arrow([(502, 148), (530, 148)]),
        arrow([(168, 220), (350, 220)], "every 5 ms", (260, 214)),
        arrow([(502, 220), (517, 220), (517, 74), (530, 74)]),
        arrow([(607, 120), (607, 92)], "result", (630, 110)),
        arrow([(532, 56), (190, 56), (190, 134), (170, 134)], "waveform choice", (330, 50), True))


def slot(x, y, shares, title):
    """One resource block: 14 symbols and 12 subcarriers, colored by pilot share."""
    parts = [text(x + 126, y - 8, title, 11, INK, "middle", "600")]
    for symbol in range(14):
        for row in range(12):
            share = shares[row % 2][symbol]
            red, green, blue = (round(a + (b - a) * share) for a, b in
                                zip((232, 240, 250), (190, 75, 10)))
            parts.append(f'<rect x="{x + symbol * 18}" y="{y + row * 11}" width="17" height="10" '
                         f'fill="rgb({red},{green},{blue})"/>')
        parts.append(text(x + symbol * 18 + 8.5, y + 144, symbol, 8.5, SOFT, "middle"))
    return "".join(parts)


def share_scale(x, y):
    """Meaning of the colors in ``slot``."""
    parts = [text(x - 6, y + 9, "only data", 10, SOFT, "end"),
             text(x + 126, y + 9, "only pilot", 10, SOFT)]
    for i in range(20):
        color = ",".join(str(round(a + (b - a) * i / 19)) for a, b in
                         zip((232, 240, 250), (190, 75, 10)))
        parts.append(f'<rect x="{x + i * 6}" y="{y}" width="6" height="10" fill="rgb({color})"/>')
    return "".join(parts)


def figure_slot():
    """The grid of a standard slot."""
    shares = signal(read("waveform_signal"))["standard", 100.0, 15.0][1]
    return svg(700, 190, slot(60, 30, shares, "One resource block of a slot (0.5 ms)"),
               text(48, 90, "12 sub-\ncarriers", 10, SOFT, "end"),
               text(186, 186, "14 OFDM symbols (time)", 10, SOFT, "middle"),
               text(350, 48, "Orange: pilots. Known values, no data.", 11),
               text(350, 70, "Blue: data. 2, 4 or 6 bits in each cell.", 11),
               text(350, 100, "Think of a 2D array that is sent as one\npacket. Echoes and motion "
                    "multiply every\ncell by an unknown complex number.\nThe pilots are the test "
                    "values that\nreveal this number.", 11, SOFT))


def figure_learned():
    """What the adaptive encoder sends for a slow and a fast device."""
    found = signal(read("waveform_signal"))
    slow, fast = (found["adaptive", v, 15.0] for v in (3.0, 100.0))
    return svg(700, 205,
               slot(60, 30, slow[1], f"3 m/s: {100 * slow[0]:.1f}% of the power is pilot"),
               slot(400, 30, fast[1], f"100 m/s: {100 * fast[0]:.1f}% of the power is pilot"),
               share_scale(290, 192))


def figure_points():
    """Signal points of a standard pilot, a learned pilot position and learned data."""
    found = signal(read("waveform_signal"))["adaptive", 100.0, 15.0][2]
    levels = [v / 42 ** 0.5 for v in (-7, -5, -3, -1, 1, 3, 5, 7)]
    panels = [("Standard data: 64QAM", [complex(a, b) for a in levels for b in levels]),
              ("Learned data position", found["least"]),
              ("Learned pilot position", found["most"])]
    parts = []
    for i, (title, points) in enumerate(panels):
        middle, y = 118 + i * 232, 112
        parts += [text(middle, 14, title, 11, INK, "middle", "600"),
                  f'<line x1="{middle - 88}" x2="{middle + 88}" y1="{y}" y2="{y}" stroke="{GRID}"/>',
                  f'<line x1="{middle}" x2="{middle}" y1="{y - 88}" y2="{y + 88}" stroke="{GRID}"/>']
        parts += [f'<circle cx="{middle + p.real * 50:.1f}" cy="{y - p.imag * 50:.1f}" r="2.6" '
                  f'fill="{COLORS["adaptive" if i else "standard"]}"/>' for p in points]
        mean = sum(points) / len(points)
        parts.append(f'<path d="M{middle + mean.real * 50 - 5:.1f},{y - mean.imag * 50:.1f} h10 '
                     f'm-5,-5 v10" stroke="#be4b0a" stroke-width="2.2"/>')
    return svg(700, 206, *parts)


def figure_decoder():
    """Data flow of the decoder."""
    parts = [box(4, 62, 92, 56, "Received\ngrid", "", "#fff4ea", "#e0702a")]
    steps = (("1  Estimate", "channel at\neach cell"), ("2  Demap", "soft bits by\nformula"),
             ("3  Correct", "small neural\nnetwork"), ("4  Re-guess", "expected\nsymbols"))
    for i, (title, body) in enumerate(steps):
        learned = i == 2
        parts.append(box(124 + i * 122, 54, 100, 72, title, body,
                         "#e6f5ef" if learned else "#eef4fc", "#0e8f63" if learned else "#2a78d6"))
        parts.append(arrow([(96 if i == 0 else 102 + i * 122, 90), (122 + i * 122, 90)]))
    parts += [arrow([(540, 126), (540, 156), (174, 156), (174, 128)],
                    "second pass: the guessed symbols act as extra pilots", (357, 172), True),
              arrow([(418, 54), (418, 26), (608, 26)]),
              box(610, 6, 86, 40, "Soft bits", "", "#f3f4f6", "#9aa1a9")]
    return svg(700, 180, *parts)


def figure_training():
    """The training with its quality gate."""
    return svg(
        700, 190,
        box(4, 20, 128, 56, "Draw a batch", "channels, bits", "#fff4ea", "#e0702a"),
        box(162, 20, 128, 56, "Encode, send,\ndecode", "", "#e6f5ef", "#0e8f63"),
        box(320, 20, 128, 56, "Rate", "bits that arrive"),
        box(478, 20, 218, 56, "Update both networks", "skip a step with an invalid gradient",
            "#e6f5ef", "#0e8f63"),
        box(478, 120, 218, 56, "Gate, every 100 steps", "same fixed test channels"),
        box(162, 120, 286, 56, "Keep the state only if it is better",
            "and at most 0.2% worse on normal channels", "#f3f4f6", "#9aa1a9"),
        arrow([(132, 48), (160, 48)]), arrow([(290, 48), (318, 48)]),
        arrow([(448, 48), (476, 48)]), arrow([(587, 76), (587, 118)]),
        arrow([(478, 148), (450, 148)]),
        arrow([(162, 148), (68, 148), (68, 78)], "continue", (112, 142)))


def figure_modules():
    """Packages of the code and their dependencies."""
    def layer(y, title, items, fill, stroke):
        """One row of packages."""
        width = 560 / len(items)
        return text(4, y + 30, title, 10.5, SOFT, "start", "600") + "".join(
            box(130 + i * width, y, width - 10, 50, name, body, fill, stroke)
            for i, (name, body) in enumerate(items))
    blue, green, gray = ("#eef4fc", "#2a78d6"), ("#e6f5ef", "#0e8f63"), ("#f3f4f6", "#9aa1a9")
    return svg(
        700, 306,
        layer(4, "Scripts", [("train", "train_waveforms"), ("compare", "evaluate_waveforms"),
                             ("check", "check_*, make_results")], *gray),
        layer(80, "Learning", [("training/", "channel, trainer, evaluation"),
                               ("models/", "encoder, decoder")], *green),
        layer(156, "Radio link", [("link/", "HARQ, adaptation"), ("phy/", "OFDM, pilots, LDPC"),
                                  ("channel/", "echoes, hardware"), ("agent/", "safety, choice")],
              *blue),
        layer(232, "Settings", [("configs/*.yaml → config.py", "every number is validated once "
                                 "and never repeated in the code")], *gray),
        *(arrow([(410, y), (410, y + 24)]) for y in (55, 131, 207)))


def figure_agent():
    """Order of the decisions of the control agent."""
    checks = ("Retransmission?", "Context old or\nlink unconfirmed?", "Urgent data?",
              "Channel outside\ntrained range?")
    results = ("keep the first\nwaveform", "standard\nCP-OFDM", "standard\nCP-OFDM",
               "robust\nDFT-s-OFDM")
    parts = []
    for i, (check, result) in enumerate(zip(checks, results)):
        x = 4 + i * 140
        parts += [box(x, 10, 118, 52, check, "", "#fff4ea", "#e0702a"),
                  box(x, 100, 118, 48, result, "", "#f3f4f6", "#9aa1a9"),
                  arrow([(x + 59, 62), (x + 59, 98)], "yes", (x + 74, 84)),
                  arrow([(x + 118, 36), (x + 138, 36)], "no", (x + 129, 30))]
    parts.append(box(564, 10, 132, 138, "Learned choice", "among the waveforms\nready in time: most\n"
                     "data in similar\nchannels", "#e6f5ef", "#0e8f63"))
    return svg(700, 156, *parts)


def figure_need():
    """Ideal calculation: best number of pilot symbols."""
    table = {(int(a), int(b)): (int(n), float(g)) for a, b, n, g in re.findall(
        r"^\| (\d+) \| 100 \| (-?\d+) \| (\d) \| [\d.]+ \| [\d.]+ \| ([\d.]+) \|",
        read("adaptation_need"), re.M)}
    speeds, sinrs = (100, 60, 30, 3, 0), (-5, 0, 5, 10, 15, 20, 25)
    parts = []
    for i, speed in enumerate(speeds):
        parts.append(text(82, 34 + i * 36, f"{speed} m/s", 10.5, INK, "end"))
        for j, sinr in enumerate(sinrs):
            count, gain = table[speed, sinr]
            strength = min(gain / 50, 1) ** 0.6
            color = ",".join(str(round(a + (b - a) * strength)) for a, b in
                             zip((238, 244, 252), (30, 85, 165)))
            ink = "#ffffff" if strength > 0.5 else INK
            parts.append(f'<rect x="{92 + j * 84}" y="{12 + i * 36}" width="82" height="34" rx="2" '
                         f'fill="rgb({color})"/>'
                         + text(133 + j * 84, 33 + i * 36, f"{count}" + (f"  (+{gain:.0f}%)"
                                if gain else ""), 11, ink, "middle"))
    parts += [text(133 + j * 84, 208, f"{s} dB", 10.5, INK, "middle") for j, s in enumerate(sinrs)]
    return svg(690, 234, *parts, text(386, 224, "Signal quality (SINR)", 10.5, SOFT, "middle"))


def training_rates(sinr, title="all speeds"):
    """Rates and gains on the training channels."""
    return rates(read(f"waveform_rate_training_{sinr}db"))[f"training, {sinr} dB, {title}"]


def figure_rates():
    """Rate of the four systems."""
    return bars([f"{s} dB" for s in SINRS], list(NAMES),
                lambda g, s: (training_rates(int(g.split()[0]))[0][s], 0), 6, "",
                "Bits per grid cell that arrive (ideal code)")


def figure_speed():
    """Gain over the standard signal by speed, at 15 dB."""
    return bars([f"{v} m/s" for v in (0, 3, 30, 60, 100)], ["fixed", "adaptive"],
                lambda g, s: training_rates(15, g)[1][f"{s}/standard"], 12, "%",
                "More data than the standard signal, same type of decoder, 15 dB")


def robustness():
    """All stress cases."""
    return rates("".join(read(f"waveform_robustness_{part}")
                         for part in ("channel", "knowledge", "bandwidth")))


def figure_robustness():
    """Rate of each system relative to the classical receiver in each stress case."""
    cases = robustness()
    left, right, low, high = 190, 690, -40, 60

    def place(value):
        return left + (min(max(value, low), high) - low) / (high - low) * (right - left)
    parts = []
    for value in range(low, high + 1, 20):
        parts.append(f'<line x1="{place(value)}" x2="{place(value)}" y1="14" '
                     f'y2="{22 + 24 * len(cases)}" stroke="{INK if value == 0 else GRID}"/>'
                     + text(place(value), 9, f"{value:+d}%" if value else "classical", 10, SOFT,
                            "middle"))
    for i, (name, (values, _)) in enumerate(cases.items()):
        y = 32 + i * 24
        # The case is named after an older training range. Now -5 dB is its lower end.
        label = {"below_trained_sinr": "very weak signal"}.get(name, name.replace("_", " "))
        parts.append(text(left - 12, y + 4, label, 10.5, INK, "end"))
        for system in ("standard", "fixed", "adaptive"):
            gain = 100 * (values[system] / values["classical"] - 1)
            parts.append(f'<circle cx="{place(gain):.1f}" cy="{y}" r="5" fill="{COLORS[system]}" '
                         'stroke="#fff" stroke-width="1.5"/>')
            if gain > high or gain < low:
                parts.append(text(place(gain) + (-10 if gain > high else 10), y + 4,
                                  f"{gain:+.0f}%", 9.5, INK, "end" if gain > high else "start"))
    height = 52 + 24 * len(cases)
    return svg(718, height, *parts, legend(left, height - 4, ("standard", "fixed", "adaptive"), 165))


def figure_calibration():
    """Claimed against real certainty of the soft bits at 100 m/s."""
    parts, size = [], 200

    def place(share):
        return (share - 0.5) * 2 * size
    for i, name in enumerate(NAMES):
        x0, y0 = 24 + i * 172, 24
        small = size * 0.7
        row = re.search(rf"^{name}, 100 m/s, claimed -> real: (.+)$",
                        read("waveform_calibration"), re.M)[1]
        points = [(float(a), float(b)) for a, b in re.findall(r"([\d.]+) -> ([\d.]+)", row)]
        path = " ".join(f"{x0 + place(a) * 0.7:.1f},{y0 + small - place(b) * 0.7:.1f}"
                        for a, b in points)
        parts += [f'<rect x="{x0}" y="{y0}" width="{small}" height="{small}" fill="none" '
                  f'stroke="{GRID}"/>',
                  f'<line x1="{x0}" y1="{y0 + small}" x2="{x0 + small}" y2="{y0}" stroke="{SOFT}" '
                  'stroke-dasharray="3 3"/>',
                  f'<polyline points="{path}" fill="none" stroke="{COLORS[name]}" '
                  'stroke-width="2"/>',
                  *(f'<circle cx="{p.split(",")[0]}" cy="{p.split(",")[1]}" r="3" '
                    f'fill="{COLORS[name]}"/>' for p in path.split()),
                  text(x0 + small / 2, 14, NAMES[name], 10.5, INK, "middle", "600"),
                  text(x0, y0 + small + 14, "50%", 9.5, SOFT, "middle"),
                  text(x0 + small, y0 + small + 14, "100%", 9.5, SOFT, "middle")]
    return svg(700, 206, *parts, text(350, 200, "Across: claimed certainty. Up: real share of "
                                      "correct bits. On the dashed line, both are equal.", 10.5,
                                      SOFT, "middle"))


# --- Values for the text ------------------------------------------------------------------

def values():
    """Every number that the text uses."""
    found = {}
    for sinr in SINRS:
        rate, gain = training_rates(sinr)
        found |= {f"{name}_{sinr}": f"{value:.2f}" for name, value in rate.items()}
        for name, (mean, half) in gain.items():
            found[f"{name}_{sinr}"] = f"{mean:.1f}%"
            found[f"{name}_{sinr}_pm"] = f"{mean:.1f}% (±{half:.1f})"
        for split in ("held_out", "unseen_profiles"):
            title = f"{split}, {sinr} dB, all speeds"
            mean, half = rates(read(f"waveform_rate_{split}_{sinr}db"))[title][1][
                "adaptive/standard"]
            found[f"{split}_{sinr}"] = f"{mean:+.1f}% (±{half:.1f})"
    for speed in (3, 30, 100):
        for title, (rate, gain) in rates(read(f"waveform_coded_{speed}mps")).items():
            sinr = re.search(r"(\d+) dB", title)[1]
            if "best size" in title:
                sinr += "_adapted"
            mean, half = gain["adaptive/standard"]
            found[f"coded_{speed}_{sinr}"] = f"{mean:+.1f}% (±{half:.1f})"
            found |= {f"coded_{name}_{speed}_{sinr}": f"{v:.2f}" for name, v in rate.items()}
    for blocks, name, mean, _, aclr in re.findall(
            r"(\d+) resource blocks, (\w+): PAPR ([\d.]+) dB \(highest ([\d.]+)\), lowest ACLR "
            r"([\d.]+)", read("waveform_radio")):
        found |= {f"papr_{name}_{blocks}": mean, f"aclr_{name}_{blocks}": aclr}
    for (name, speed, sinr), (share, *_) in signal(read("waveform_signal")).items():
        found[f"pilot_{name}_{speed:g}_{sinr:g}"] = f"{100 * share:.1f}%"
    for case, (rate, _) in robustness().items():
        found |= {f"stress_{case}_{name}": f"{value:.2f}" for name, value in rate.items()}
    return found


def build():
    """The complete page. An unknown name in the text is an error."""
    known = values()

    def fill(match):
        """Figure or value for one mark in the text."""
        kind, name = match[1], match[2]
        return globals()[f"figure_{name}"]() if kind == "figure" else known[name]
    page = (PAPER / "paper.html").read_text()
    return re.sub(r"\{\{(figure|value) ([\w/.-]+)\}\}", fill, page)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", help="path of the browser")
    browser = parser.parse_args().chrome or next(filter(None, map(shutil.which, CHROME)), None)
    if not browser:
        parser.error("no Chrome or Chromium found, use --chrome")
    output = PAPER / "adaptive-waveform-paper.pdf"
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder) / "paper.html"
        page.write_text(build())
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={folder}/profile", f"--print-to-pdf={output}",
                        page.as_uri()], check=True, capture_output=True, timeout=120)
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
