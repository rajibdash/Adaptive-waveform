# Author: Rajib Dash
"""Uplink link budget for CP-OFDM and DFT-s-OFDM, and the value of a waveform gain."""

import math
from pathlib import Path
from statistics import NormalDist

import yaml

from adaptive_waveform.config import load_config

CONFIGS = Path(__file__).parents[1] / "configs"
THERMAL_NOISE_DBM_PER_HZ = -174.0
PATH_LOSS_SLOPE_DB = 39.08  # Per decade of distance, urban macro without line of sight


def interference_rise_db(inr_db):
    """Increase of the noise floor caused by interference."""
    return 10 * math.log10(1 + 10 ** (inr_db / 10))


def distance_m(path_loss_db, carrier_hz):
    """Inverts the TR 38.901 urban macro formula for a device height of 1.5 m."""
    exponent = path_loss_db - 13.54 - 20 * math.log10(carrier_hz / 1e9)
    return 10 ** (exponent / PATH_LOSS_SLOPE_DB)


def range_factor(gain_db):
    """How much the range grows when the link improves by this many dB."""
    return 10 ** (gain_db / PATH_LOSS_SLOPE_DB)


def main():
    """Print noise, path loss and range for each waveform and antenna count."""
    config = load_config(CONFIGS)
    budget = yaml.safe_load((CONFIGS / "link_budget.yaml").read_text())
    system = config.system

    bandwidth_hz = system.num_subcarriers * system.subcarrier_spacing_hz
    noise_dbm = (THERMAL_NOISE_DBM_PER_HZ + 10 * math.log10(bandwidth_hz)
                 + budget["bs_noise_figure_db"])
    rise_db = interference_rise_db(config.channel.interference.inr_db)
    # Extra loss that is not exceeded at the wanted share of cell edge positions
    margin_db = (NormalDist().inv_cdf(budget["cell_edge_reliability"])
                 * budget["shadow_fading_std_db"])
    print(f"Noise in {bandwidth_hz / 1e6:.2f} MHz: {noise_dbm:.1f} dBm")
    print(f"Interference rise: {rise_db:.1f} dB, shadowing margin: {margin_db:.1f} dB")

    for name, reduction_db in budget["max_power_reduction_db"].items():
        eirp_dbm = budget["ue_power_dbm"] - reduction_db + budget["ue_antenna_gain_dbi"]
        for antennas in budget["bs_receive_antennas"]:
            # Weakest received signal that still reaches the required SINR
            sensitivity_dbm = noise_dbm + rise_db + budget["required_sinr_db"]
            path_loss_db = (eirp_dbm + budget["bs_element_gain_dbi"]
                            + 10 * math.log10(antennas) - margin_db - sensitivity_dbm)
            distance = distance_m(path_loss_db, system.carrier_frequency_hz)
            print(f"{name}, {antennas} receive antenna(s): EIRP {eirp_dbm:.1f} dBm, "
                  f"path loss {path_loss_db:.1f} dB, range {distance:.0f} m")

    for gain_db in (1, 2, 3):
        factor = range_factor(gain_db)
        print(f"Gain of {gain_db} dB: range +{100 * (factor - 1):.0f}%, "
              f"area +{100 * (factor ** 2 - 1):.0f}%")
    # Upper limit of the energy gained by dropping CP or pilots
    cp_db = 10 * math.log10(1 + system.cp_length_samples / system.fft_size)
    pilot_db = 10 * math.log10(system.num_ofdm_symbols / (system.num_ofdm_symbols - 2))
    print(f"Energy recovered without CP: {cp_db:.2f} dB, "
          f"without 2 pilot symbols: {pilot_db:.2f} dB")


if __name__ == "__main__":
    main()
