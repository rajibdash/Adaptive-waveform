# Author: Rajib Dash
"""Choice of the MCS with outer loop link adaptation (OLLA).

The base station measures the SINR of the last slot of a device, corrects it with a
learned offset and takes the fastest MCS that should still work. The offset follows the
CRC results, so that the agreed share of first transmissions fails.
"""

from dataclasses import dataclass

import numpy as np

from adaptive_waveform.link.simulate import Link
from adaptive_waveform.phy.coding import REDUNDANCY_ORDER
from adaptive_waveform.phy.modulation import mcs_table


class OuterLoop:
    """The SINR offset in dB of each device."""

    def __init__(self, devices, settings):
        self.offset_db = np.full(devices, float(settings.olla_start_db))
        self._down = settings.olla_step_down_db
        # At the target error rate, the steps in both directions cancel on average
        self._up = self._down * settings.target_bler / (1 - settings.target_bler)
        self._limit = settings.olla_max_offset_db

    def update(self, devices, correct):
        """Use the CRC results of first transmissions."""
        self.offset_db[devices] = np.clip(
            self.offset_db[devices] + np.where(correct, self._up, -self._down),
            -self._limit, self._limit)


def select_mcs(sinr_db, table):
    """Index of the fastest MCS below the capacity log2(1 + SINR), for each device.

    Real codes need more SINR than this limit. The outer loop learns the difference.
    """
    limit = np.log2(1 + 10 ** (np.asarray(sinr_db) / 10))
    efficiency = np.array([mcs.efficiency for mcs in table])
    # Two entries of the 3GPP table are out of order, so all are compared
    usable = np.where(efficiency <= limit[:, None], efficiency, -1)
    return np.where(usable.max(axis=1) < 0, 0, usable.argmax(axis=1))


@dataclass(frozen=True)
class AdaptiveResult:
    """Result of each device after the settling time."""

    delivered_bits: np.ndarray  # (devices,)
    elements: int               # Resource elements given to each device, pilots included
    first_errors: int
    first_transmissions: int
    offset_db: np.ndarray       # (devices,) at the end

    @property
    def bler(self):
        """Error rate of first transmissions."""
        return self.first_errors / self.first_transmissions

    @property
    def efficiency(self):
        """Delivered bits per resource element, for each device."""
        return self.delivered_bits / self.elements


def run_adaptive(rng, config, condition, devices, slots, settling=0, **link_options):
    """Follow devices over time: one PUSCH per HARQ round trip, always with data to send.

    ``settling`` is the number of first slots that are not counted.
    """
    device_rng, rng = rng.spawn(2)
    settings = config.link
    table = mcs_table(link_options.get("transform_precoding", False))
    first = Link(config, condition, table[0], **link_options)
    links = {0: first}

    def link(index):
        if index not in links:
            links[index] = first.with_mcs(table[index])
        return links[index]

    # One slot with the most robust MCS measures the channel and starts the simulation
    bits = rng.integers(0, 2, (devices, first.pusch.transport_block_size), np.uint8)
    # An own generator, so that the same seed gives the same devices for every waveform
    _, sinr, state = first.send(device_rng, bits)
    measured_db = first.pusch.effective_sinr_db(sinr)
    loop = OuterLoop(devices, settings)
    mcs, attempt = np.zeros(devices, int), np.zeros(devices, int)
    data, buffers = [None] * devices, [None] * devices
    delivered, errors, count = np.zeros(devices), 0, 0

    for slot in range(1, slots + 1):
        counted = slot > settling
        new = attempt == 0
        mcs[new] = select_mcs(measured_db[new] + loop.offset_db[new], table)
        # Devices with the same MCS and redundancy version are calculated together
        for index, tries in sorted(set(zip(mcs.tolist(), attempt.tolist()))):
            group = np.flatnonzero((mcs == index) & (attempt == tries))
            current, code = link(index), link(index).pusch.code
            if tries == 0:
                bits = rng.integers(0, 2, (len(group), code.transport_block_size), np.uint8)
                buffer = code.new_buffer(len(group))
            else:
                bits = np.stack([data[d] for d in group])
                buffer = np.stack([buffers[d] for d in group])
            version = REDUNDANCY_ORDER[tries % len(REDUNDANCY_ORDER)]
            llrs, sinr, _ = current.send(
                rng, bits, version, state.select(np.repeat(np.isin(np.arange(devices), group),
                                                           current.num_rx)),
                slot * settings.harq_round_trip_ms * 1e-3)
            measured_db[group] = current.pusch.effective_sinr_db(sinr)
            code.combine(buffer, llrs, version)
            decoded, correct = code.decode(buffer, settings.ldpc_iterations)
            if tries == 0:
                loop.update(group, correct)
                errors += int((~correct).sum()) * counted
                count += len(group) * counted
            # The CRC decides in a real system. Wrongly accepted data is not counted here
            right = correct & np.all(decoded == bits, axis=1)
            delivered[group] += right * code.transport_block_size * counted
            for row, device in enumerate(group):
                data[device], buffers[device] = bits[row], buffer[row]
            again = ~correct & (tries + 1 < settings.max_transmissions)
            attempt[group] = np.where(again, tries + 1, 0)

    system = first.config.system
    elements = (slots - settling) * system.num_ofdm_symbols * system.num_subcarriers
    return AdaptiveResult(delivered, elements, errors, count, loop.offset_db)
