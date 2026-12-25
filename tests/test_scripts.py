# Author: Rajib Dash
"""Tests of the scripts, because the numbers in the documentation come from them.

The calculations are compared with limits that are known exactly. The slow scripts
run with fewer samples, which tests that they work, not their final numbers.
"""

import importlib.util
import json
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from adaptive_waveform.channel.dataset import load_split
from adaptive_waveform.channel.models import PROFILES
from adaptive_waveform.config import load_config
from adaptive_waveform.phy.modulation import mcs_table, transport_block_size

SCRIPTS = Path(__file__).parents[1] / "scripts"
CONFIG = load_config(SCRIPTS.parent / "configs")


@pytest.fixture
def script(monkeypatch):
    """Loads a script as a module, with a given command line."""
    def load(name, *arguments):
        monkeypatch.setattr(sys, "argv", [name, *arguments])
        spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    return load


# --- Calculations against known limits -------------------------------------------------

def test_pilot_rate_approaches_capacity_on_an_easy_channel(script):
    """Flat, static and nearly noise-free: only the pilot overhead and noise remain."""
    need = script("check_adaptation_need")
    flat = np.array([(0.0, 0.0, 0)])
    for count in need.PILOT_SYMBOLS:
        ideal = (14 - count) / 14 * math.log2(1 + 10 ** 3)
        assert need.rate(CONFIG.system, flat, 0.0, 0.0, 30.0, count) == pytest.approx(
            ideal, rel=0.01)


def test_best_number_of_pilots_grows_with_speed(script):
    """The main statement of the README."""
    need = script("check_adaptation_need")

    def best(speed, sinr_db):
        rates = {count: need.rate(CONFIG.system, PROFILES["TDL-C"],
                                  CONFIG.system.max_doppler_hz(speed), 100, sinr_db, count)
                 for count in need.PILOT_SYMBOLS}
        return max(rates, key=rates.get), rates

    assert best(3, 10)[0] == 1
    assert best(30, 10)[0] == 2
    count, rates = best(100, 20)
    assert count == 3
    assert rates[3] / rates[2] == pytest.approx(1.35, abs=0.01)
    assert best(3, 10)[1][1] / best(3, 10)[1][2] == pytest.approx(1.07, abs=0.01)


def test_allowed_loss_exactly_uses_up_the_saving(script):
    capacity = script("capacity_tradeoff")
    for sinr_db in (-10, 0, 20):
        loss = capacity.allowed_loss_db(sinr_db, 14 / 12)
        assert 14 / 12 * capacity.bits(sinr_db - loss) == pytest.approx(capacity.bits(sinr_db))
    assert capacity.allowed_loss_db(0, 1.0) == pytest.approx(0)


def test_queue_delay(script):
    capacity = script("capacity_tradeoff")
    assert capacity.relative_delay(0.0) == 1
    assert capacity.relative_delay(0.5) == 2
    assert capacity.relative_delay(0.5, gain=1.5) == 1


def test_link_budget_formulas(script):
    budget = script("link_budget")
    assert budget.interference_rise_db(0) == pytest.approx(3.01, abs=0.01)
    # TR 38.901 urban macro path loss at 1 km and 1 GHz for a device height of 1.5 m
    assert budget.distance_m(13.54 + 39.08 * 3, 1e9) == pytest.approx(1000)
    assert budget.range_factor(39.08) == pytest.approx(10)


def test_papr_of_known_signals(script, monkeypatch):
    papr = script("check_papr_precoding")
    monkeypatch.setattr(papr, "TRIALS", 2)
    one_tone = np.zeros((2, papr.SUBCARRIERS), complex)
    one_tone[:, 5] = 1
    assert papr.papr_db(one_tone) == pytest.approx(0, abs=1e-6)
    # Equal tones add up at one moment: peak / average = number of tones
    equal = np.ones((2, papr.SUBCARRIERS), complex)
    assert papr.papr_db(equal) == pytest.approx(10 * math.log10(papr.SUBCARRIERS), abs=1e-6)


def test_ceiling_falls_with_speed_and_long_echoes(script, monkeypatch):
    poor = script("check_poor_channel")
    monkeypatch.setattr(poor, "SLOTS", 4)
    easy, fast, long_echo = (
        poor.sinr_ceiling_db(np.random.default_rng(1), CONFIG, speed, delay)
        for speed, delay in ((3, 100), (100, 100), (3, 1000)))
    assert easy > fast + 10 and easy > long_echo + 10


def test_block_size_formula_limits_the_gain_without_pilots(script):
    """TS 38.214 counts at most 156 data positions, so the last pilot saves nothing."""
    traffic = script("traffic_gain")
    for mcs in mcs_table(False):
        two, one, none = (transport_block_size(traffic.data_elements(p), 51, mcs)
                          for p in (2, 1, 0))
        assert two < one == none
    # A small packet needs the same whole resource blocks in every case
    assert {traffic.blocks_needed(320, p, mcs_table(False)[13]) for p in (2, 1, 0)} == {2}


def test_results_are_saved_and_failures_reported(script, monkeypatch, tmp_path):
    results = script("make_results")
    monkeypatch.setattr(results, "OUTPUT", tmp_path)
    monkeypatch.setattr(results, "RUNS", {"good": ["traffic_gain.py"], "bad": ["missing.py"]})
    assert results.main() == 1
    assert "voice-like" in (tmp_path / "good.txt").read_text()
    assert "missing.py" in (tmp_path / "bad.txt").read_text()


def test_every_check_has_a_saved_result(script):
    results = script("make_results")
    for name in {**results.RUNS, **results.NETWORK_RUNS}:
        assert (results.OUTPUT / f"{name}.txt").exists(), name


def test_paper_reads_rates_with_their_intervals(script):
    line = ("training, 5 dB, all speeds: classical 1.579 adaptive 1.680 | "
            "adaptive/fixed -0.2% ±0.5, adaptive/standard +3.6% ±0.3")
    rate, gain = script("make_paper").rates(line)["training, 5 dB, all speeds"]
    assert rate == {"classical": 1.579, "adaptive": 1.680}
    assert gain == {"adaptive/fixed": (-0.2, 0.5), "adaptive/standard": (3.6, 0.3)}


def test_paper_is_complete_and_uses_the_saved_results(script):
    paper = script("make_paper")
    page = paper.build()
    # Neither an unfilled mark nor an unfinished text may reach the reader
    assert "{{" not in page and "<!--" not in page
    assert page.count("<svg") == page.count("<figure>") == 13
    saved = (paper.RESULTS / "waveform_rate_training_15db.txt").read_text()
    gain = paper.rates(saved)["training, 15 dB, all speeds"][1]["adaptive/standard"][0]
    assert f"{gain:.1f}%" in page


# --- Complete runs with few samples ----------------------------------------------------

def test_fast_scripts_print_their_results(script, capsys):
    for name, expected in (("capacity_tradeoff", "no pilots: +16.7%"),
                           ("link_budget", "CP-OFDM, 64 receive antenna(s)"),
                           ("traffic_gain", "large upload")):
        script(name).main()
        assert expected in capsys.readouterr().out


def test_adaptation_table_covers_the_grid(script, monkeypatch, capsys):
    need = script("check_adaptation_need")
    monkeypatch.setattr(need, "rate", lambda *arguments: arguments[-1])
    need.main()
    grid = CONFIG.channel
    rows = [line for line in capsys.readouterr().out.splitlines() if line.startswith("| ")]
    assert len(rows) - 1 == len(grid.speed_mps) * len(grid.delay_spread_ns) * len(grid.sinr_db)


def test_papr_script(script, monkeypatch, capsys):
    papr = script("check_papr_precoding")
    monkeypatch.setattr(papr, "TRIALS", 50)
    papr.main()
    assert capsys.readouterr().out.count(" dB") == 8


def test_poor_channel_script(script, monkeypatch, capsys):
    poor = script("check_poor_channel")
    monkeypatch.setattr(poor, "SLOTS", 2)
    poor.main()
    output = capsys.readouterr().out
    assert all(name in output for name in CONFIG.channel.poor_conditions)


def test_channel_check_reports_success_and_failure(script, monkeypatch, capsys):
    check = script("check_channel", "profiles")
    monkeypatch.setattr(check, "CHANNELS", 150)
    assert check.main() == 0
    assert "PASS" in capsys.readouterr().out
    # An impossible limit must lead to a failure, otherwise the check proves nothing
    monkeypatch.setattr(check, "LIMIT_PERCENT", 0)
    assert check.main() == 1
    assert "FAIL" in capsys.readouterr().out


def test_channel_check_of_spreads_and_sinr(script, monkeypatch):
    check = script("check_channel")
    small = replace(CONFIG, channel=replace(
        CONFIG.channel, speed_mps=(30,), delay_spread_ns=(100,), sinr_db=(10,), held_out=()))
    monkeypatch.setattr(check, "SLOTS", 20)
    assert check.check_spreads(small)
    assert check.check_sinr(small)


def test_sounding_script_follows_one_device(script, monkeypatch, capsys):
    sounding = script("check_sounding", "30")
    monkeypatch.setattr(sounding, "DEVICES", 3)
    monkeypatch.setattr(sounding, "AVERAGED", (1, 2))
    sounding.main()
    output = capsys.readouterr().out
    assert "true Doppler 350 Hz" in output and output.count("measurements") == 2


def test_blockage_script(script, monkeypatch, capsys):
    blockage = script("check_blockage")
    monkeypatch.setattr(blockage, "RUNS", 2)
    blockage.main()
    assert "Normal choice again" in capsys.readouterr().out


def test_dataset_script(script, tmp_path):
    script("make_channel_dataset", "--per-condition", "1", "--seed", "7",
           "--output", str(tmp_path)).main()
    assert len(load_split(tmp_path / "training.npz")) == len(CONFIG.channel.split("training"))
    description = json.loads((tmp_path / "metadata.json").read_text())
    assert description["seed"] == 7 and description["config"]["system"]["fft_size"] == 1024


def test_dataset_script_without_git(script, monkeypatch):
    dataset = script("make_channel_dataset")
    assert dataset.git("no-such-command") is None


def test_figures_from_prepared_output(script, monkeypatch, tmp_path):
    pytest.importorskip("matplotlib")
    figures = script("make_figures")
    monkeypatch.setattr(figures, "OUTPUT", tmp_path)
    losses = "".join(f"| {name}: +1%, allowed SINR loss (dB) | 1 | 2 |\n" for name in
                     ("one pilot symbol", "no pilots", "no pilots and no CP"))
    output = {
        "check_adaptation_need.py": "| 3 | 100 | 0 | 1 | 2 | 1 | 30 |\n| 30 | 100 | 0 | 2 | 1 | 1 | 0 |",
        "check_channel.py spreads": "| 3 | 100 | 101 | 35 | 36 |",
        "check_channel.py sinr": "| 0 | 0.1 | 0.2 |",
        "check_poor_channel.py": "| Speed | Delay | SINR |\n| 3 | 100 | 50 |",
        "check_papr_precoding.py": "\n".join(
            f"{name}, case: {i}.0 dB" for name in ("CP-OFDM", "DFT-s-OFDM") for i in range(4)),
        "capacity_tradeoff.py": "| SINR (dB) | 0 | 10 |\n" + losses,
    }
    monkeypatch.setattr(figures, "run", lambda command: output[" ".join(command)])
    figures.main()
    assert len(list(tmp_path.glob("*.svg"))) == 5
    with pytest.raises(ValueError, match="no table"):
        figures.table("text only", 3)


def test_figures_use_the_real_script_output(script):
    pytest.importorskip("matplotlib")
    figures = script("make_figures")
    assert "allowed SINR loss" in figures.run(figures.COMMANDS["capacity"])


def test_standard_link_check_reports_pass_and_fail(script, monkeypatch, capsys):
    check = script("check_standard_link")
    assert check.check_requirement(CONFIG, "dft_s_ofdm", 4)
    assert "PASS" in capsys.readouterr().out
    # A limit that no link can reach must be reported as a failure
    monkeypatch.setattr(check, "REQUIRED_THROUGHPUT", 1.01)
    assert not check.check_requirement(CONFIG, "dft_s_ofdm", 4)
    assert "FAIL" in capsys.readouterr().out


def test_baseline_compares_settings(script, monkeypatch, capsys):
    baseline = script("check_baseline")
    monkeypatch.setattr("sys.argv", ["check_baseline.py", "3", "--devices", "2", "--slots", "3",
                                     "--settling", "1", "--settings", "0", "4",
                                     "--no-phase-noise", "--no-tracking"])
    baseline.main()
    output = capsys.readouterr().out
    assert "phase noise 0 Hz, device errors not tracked" in output
    assert "(+0.0%" in output and "DFT-s-OFDM" in output
