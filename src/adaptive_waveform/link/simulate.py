# Author: Rajib Dash
"""Simulation of the standard link: transmitter, uplink, receiver and HARQ."""

from copy import copy
from dataclasses import dataclass, replace

import numpy as np

from adaptive_waveform.channel.impairments import frequency_offset
from adaptive_waveform.channel.uplink import transmit_uplink
from adaptive_waveform.phy.coding import REDUNDANCY_ORDER
from adaptive_waveform.phy.lmmse import ChannelStatistics, LmmseReceiver
from adaptive_waveform.phy.ofdm import demodulate, modulate
from adaptive_waveform.phy.pusch import SUBCARRIERS_PER_PRB, Pusch


def link_config(config, num_prb=None):
    """The same settings with the bandwidth of the data channel."""
    subcarriers = SUBCARRIERS_PER_PRB * (num_prb or config.link.num_resource_blocks)
    return replace(config, system=replace(config.system, num_subcarriers=subcarriers))


@dataclass(frozen=True)
class LinkResult:
    """Counts of a simulation. Results of independent runs can be added."""

    blocks: int
    first_failures: int   # Blocks that failed in the first transmission
    lost: int             # Blocks that failed in all transmissions
    transmissions: int    # All transmissions, including repetitions

    def __add__(self, other):
        return LinkResult(*(getattr(self, name) + getattr(other, name)
                            for name in self.__dataclass_fields__))

    @property
    def bler(self):
        """Error rate of the first transmission."""
        return self.first_failures / self.blocks

    @property
    def throughput(self):
        """Delivered blocks per transmission: the share of the maximum throughput."""
        return (self.blocks - self.lost) / self.transmissions


def true_channel(output, system, start_s=0.0):
    """Channel in the middle of each symbol, for a link without hardware errors."""
    middle = (system.first_cp_length_samples + system.fft_size / 2
              + np.arange(system.num_ofdm_symbols) * system.symbol_samples)
    frequencies = ((np.arange(system.num_subcarriers) - system.num_subcarriers // 2)
                   * system.subcarrier_spacing_hz)
    return output.channels.frequency_response(
        start_s + middle / system.sample_rate_hz, frequencies)


class Link:
    """One waveform and MCS on one kind of channel."""

    def __init__(self, config, condition, mcs, transform_precoding=False, num_prb=None,
                 num_rx=1, with_impairments=True, num_dmrs_symbols=None,
                 cdm_groups_without_data=None):
        self.config, self.condition = link_config(config, num_prb), condition
        self.num_rx, self.with_impairments = num_rx, with_impairments
        if num_rx > 1 and (with_impairments
                           or config.channel.interference.type != "none"):
            # The antennas are simulated separately, so they cannot share an error source
            raise NotImplementedError("Several antennas work only with noise")
        self.pusch = Pusch(self.config.system, mcs, transform_precoding,
                           num_dmrs_symbols or config.link.num_dmrs_symbols,
                           cdm_groups_without_data or config.link.cdm_groups_without_data)
        self.track_errors = with_impairments and config.link.track_device_errors
        statistics = ChannelStatistics.of(condition, self.config, with_impairments)
        if self.track_errors:
            statistics = replace(statistics, max_timing_s=0.0, max_frequency_offset_hz=0.0)
        self.receiver = LmmseReceiver(self.pusch, statistics)

    def with_mcs(self, mcs):
        """The same link with another MCS. The channel estimator is kept, as it is costly."""
        old, other = self.pusch, copy(self)
        other.pusch = Pusch(old.system, mcs, old.transform_precoding,
                            len(old.pilot_symbols), old.cdm_groups_without_data)
        other.receiver = copy(self.receiver)
        other.receiver.pusch = other.pusch
        return other

    def send(self, rng, bits, version=0, previous=None, start_s=0.0, known_channel=False):
        """Send one slot of each device. Returns LLRs, SINR of the data and channel state."""
        system = self.config.system
        samples = modulate(self.pusch.grid(bits, version), system)
        # Antennas far apart have independent fading, so each is simulated like a device
        output = transmit_uplink(rng, np.repeat(samples, self.num_rx, axis=0), self.condition,
                                 self.config, self.with_impairments, previous, start_s)
        received = output.received
        if self.track_errors:
            received = frequency_offset(received, -output.frequency_offset_hz,
                                        system.sample_rate_hz)
        grid = demodulate(received, system)
        if self.track_errors:
            # A late arrival is a phase slope over the subcarriers
            frequencies = np.arange(system.num_subcarriers) * system.subcarrier_spacing_hz
            grid = grid * np.exp(2j * np.pi * frequencies
                                 * output.timing_error_s[:, None, None])
        grid = grid.reshape(len(bits), self.num_rx, *grid.shape[1:])
        channel = None
        if known_channel:
            channel = true_channel(output, system, start_s).reshape(grid.shape)
        llrs, sinr = self.receiver.receive(grid, channel)
        return llrs, sinr, output

    def run(self, rng, blocks, known_channel=False):
        """Send independent transport blocks and repeat each one until it is correct."""
        settings, code = self.config.link, self.pusch.code
        bits = rng.integers(0, 2, (blocks, code.transport_block_size), np.uint8)
        buffer, state = code.new_buffer(blocks), None
        transmissions = first_failures = 0
        for attempt in range(settings.max_transmissions):
            version = REDUNDANCY_ORDER[attempt % len(REDUNDANCY_ORDER)]
            llrs, _, state = self.send(rng, bits, version, state,
                                       attempt * settings.harq_round_trip_ms * 1e-3,
                                       known_channel)
            code.combine(buffer, llrs, version)
            decoded, correct = code.decode(buffer, settings.ldpc_iterations)
            # A CRC can pass by chance, so the data itself is compared as well
            failed = ~correct | np.any(decoded != bits, axis=1)
            transmissions += len(bits)
            if attempt == 0:
                first_failures = int(failed.sum())
            bits, buffer = bits[failed], buffer[failed]
            state = state.select(np.repeat(failed, self.num_rx))
            if not len(bits):
                break
        return LinkResult(blocks, first_failures, len(bits), transmissions)
