# Author: Rajib Dash
"""Waveform control agent for one device. Runs in the MAC scheduler (L2).

The agent repeats four steps: observe the link, apply the safety rules, choose a
waveform, and learn from the result. Learning is a contextual bandit: it keeps the
average reward of each waveform in each group of similar link conditions.

The safety rules are fixed code. Learning can never override them.
"""

import math
from bisect import bisect_right
from dataclasses import dataclass


@dataclass(frozen=True)
class Waveform:
    """A waveform the agent may choose, and what it needs."""

    name: str
    needs_neural_decoder: bool = False
    preparation_symbols: float = 0.0  # Device time for the grant and the encoder


@dataclass(frozen=True)
class Observation:
    """What the scheduler knows when it prepares a grant."""

    time_ms: float
    context_time_ms: float       # When the context was measured
    doppler_hz: float
    delay_spread_ns: float
    sinr_db: float
    power_headroom_db: float
    available_symbols: float     # Between the end of the grant and the start of the data
    decoder_available: bool      # Neural decoder capacity left in the target slot
    urgent: bool = False         # Small or delay-critical data
    # False after a handover, a new beam setup, a lost connection or detected model
    # drift, until both ends have confirmed the waveform configuration again
    link_confirmed: bool = True


@dataclass(frozen=True)
class Decision:
    """The chosen waveform, with the reason for logs and tests."""

    waveform: str
    reason: str
    group: tuple  # Context group, needed later for learning


class WaveformAgent:
    """Chooses the waveform of one device, inside fixed safety rules."""

    def __init__(self, waveforms, config):
        self.config = config
        self.waveforms = {w.name: w for w in waveforms}
        if len(self.waveforms) != len(waveforms):
            raise ValueError("waveform names must be unique")
        # The fallback must work when everything learned fails, so this is checked at the start
        fallback = self.waveforms.get(config.fallback_waveform)
        if fallback is None or fallback.needs_neural_decoder:
            raise ValueError("the fallback must be a listed waveform without a neural decoder")
        robust = self.waveforms.get(config.robust_waveform)
        if robust is None or robust.needs_neural_decoder:
            raise ValueError("the robust waveform must be listed and not need a neural decoder")
        self._statistics = {}  # group -> waveform name -> [weight, sum of rewards]
        self._current = fallback.name
        # Minus infinity means "long ago", so the first choice is always free
        self._chosen_at_ms = -math.inf
        self._failures = 0
        self._recover_until_ms = -math.inf
        self._poor_sinr = False

    def decide(self, observation):
        """Choose the waveform for a new transport block."""
        group = self._group(observation)
        fallback = self.config.fallback_waveform
        # The order matters: safety rules, then poor channel, and only then learning
        reason = self._safety_reason(observation)
        if reason:
            # The next free choice is not delayed by the hold time
            self._current, self._chosen_at_ms = fallback, -math.inf
            return Decision(fallback, reason, group)
        if self._poor_channel(observation):
            robust = self.waveforms[self.config.robust_waveform]
            name = robust.name if self._usable(robust, observation) else fallback
            self._current, self._chosen_at_ms = name, -math.inf
            return Decision(name, "poor channel", group)

        possible = [w.name for w in self.waveforms.values() if self._usable(w, observation)]
        # The hold time avoids switching back and forth
        held = observation.time_ms - self._chosen_at_ms < self.config.hold_time_ms
        if self._current in possible and held:
            return Decision(self._current, "hold", group)
        if not possible:
            return Decision(fallback, "nothing else usable", group)
        self._current = max(possible, key=lambda name: self._score(group, name))
        self._chosen_at_ms = observation.time_ms
        return Decision(self._current, "learned choice", group)

    @staticmethod
    def retransmit(original):
        """A retransmission keeps the waveform, so that soft bits can be combined."""
        return Decision(original.waveform, "retransmission", original.group)

    def learn(self, decision, delivered_bits, resource_elements, time_ms):
        """Report the result of a transmission. It may arrive many slots later.

        ``delivered_bits`` is 0 after a CRC failure. ``resource_elements`` includes
        pilots and signaling, so overhead lowers the reward.
        """
        if resource_elements <= 0 or delivered_bits < 0:
            raise ValueError("resource_elements must be positive, delivered_bits not negative")
        rate = delivered_bits / resource_elements
        reward = min(rate / self.config.max_bits_per_resource_element, 1.0)
        statistics = self._statistics.setdefault(decision.group, {})
        # Old results lose weight, so the agent can follow a changing environment
        for entry in statistics.values():
            entry[0] *= self.config.forgetting
            entry[1] *= self.config.forgetting
        entry = statistics.setdefault(decision.waveform, [0.0, 0.0])
        entry[0] += 1
        entry[1] += reward

        if decision.waveform == self.config.fallback_waveform:
            return
        # Only failures in a row count. A single success resets the counter.
        self._failures = 0 if delivered_bits else self._failures + 1
        if self._failures >= self.config.max_consecutive_failures:
            self._failures = 0
            self._recover_until_ms = time_ms + self.config.recovery_time_ms

    def _safety_reason(self, observation):
        """Reason to use the fallback waveform, or None."""
        if not observation.link_confirmed:
            return "link not confirmed"
        if observation.time_ms < self._recover_until_ms:
            return "recovery after failures"
        if (observation.time_ms - observation.context_time_ms
                > self.config.max_context_age_ms):
            return "context too old"
        if not all(math.isfinite(value) for value in (
                observation.doppler_hz, observation.delay_spread_ns,
                observation.sinr_db, observation.power_headroom_db)):
            return "invalid measurement"
        if observation.urgent:
            return "urgent data"
        return None

    def _poor_channel(self, observation):
        """True outside the range for which learned waveforms are trained."""
        limit = self.config.min_sinr_db
        if self._poor_sinr:
            limit += self.config.sinr_hysteresis_db
        self._poor_sinr = observation.sinr_db < limit
        return (self._poor_sinr
                or observation.doppler_hz > self.config.max_doppler_hz
                or observation.delay_spread_ns > self.config.max_delay_spread_ns)

    @staticmethod
    def _usable(waveform, observation):
        return (waveform.preparation_symbols <= observation.available_symbols
                and (observation.decoder_available or not waveform.needs_neural_decoder))

    def _group(self, observation):
        config = self.config
        return (bisect_right(config.doppler_borders_hz, observation.doppler_hz),
                bisect_right(config.delay_spread_borders_ns, observation.delay_spread_ns),
                bisect_right(config.sinr_borders_db, observation.sinr_db),
                bisect_right(config.power_headroom_borders_db, observation.power_headroom_db))

    def _score(self, group, name):
        """Average reward plus a bonus for waveforms with few recent results."""
        statistics = self._statistics.get(group, {})
        weight, total = statistics.get(name, (0.0, 0.0))
        # An untried waveform is tried first. The safety rules have already passed.
        if weight < 1e-6:
            return math.inf
        everything = sum(entry[0] for entry in statistics.values())
        bonus = math.sqrt(math.log(1 + everything) / weight)
        return total / weight + self.config.exploration * bonus
