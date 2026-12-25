# Author: Rajib Dash
"""Agent tests. The rewards are invented to test the logic, not waveform results."""

import random
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from adaptive_waveform.agent.controller import Observation, Waveform, WaveformAgent
from adaptive_waveform.config import load_config

CONFIG = load_config(Path(__file__).parents[1] / "configs").agent
WAVEFORMS = [
    Waveform("CP-OFDM", preparation_symbols=12),
    Waveform("DFT-s-OFDM", preparation_symbols=12),
    Waveform("learned", needs_neural_decoder=True, preparation_symbols=14),
]
LINK = Observation(time_ms=0, context_time_ms=0, doppler_hz=1000, delay_spread_ns=100,
                   sinr_db=10, power_headroom_db=6, available_symbols=26,
                   decoder_available=True)


def at(time_ms, **changes):
    """The normal link at a given time, with fresh context and optional changes."""
    return replace(LINK, **{"time_ms": time_ms, "context_time_ms": time_ms, **changes})


def train(agent, best_waveform, steps, start_ms=0.0, seed=1):
    """Run with a success rate of 90% for the best waveform and 50% for the others."""
    generator, used = random.Random(seed), Counter()
    for step in range(steps):
        time_ms = start_ms + step * CONFIG.hold_time_ms
        observation = at(time_ms, doppler_hz=generator.choice([10, 1000]))
        decision = agent.decide(observation)
        best = decision.waveform == best_waveform(observation)
        success = generator.random() < (0.9 if best else 0.5)
        agent.learn(decision, 6000 if success else 0, 1000, time_ms)
        if decision.reason == "learned choice":
            used[observation.doppler_hz, decision.waveform] += 1
    return used


@pytest.mark.parametrize("changes, reason", [
    ({"context_time_ms": -101.0}, "context too old"),
    ({"sinr_db": float("nan")}, "invalid measurement"),
    ({"urgent": True}, "urgent data"),
    ({"link_confirmed": False}, "link not confirmed"),
])
def test_safety_rules_use_the_fallback(changes, reason):
    """Each fixed rule leads to the fallback, whatever was learned."""
    decision = WaveformAgent(WAVEFORMS, CONFIG).decide(at(0, **changes))
    assert (decision.waveform, decision.reason) == ("CP-OFDM", reason)


@pytest.mark.parametrize("changes", [{"decoder_available": False}, {"available_symbols": 13}])
def test_learned_waveform_needs_capacity_and_time(changes):
    """Never offered without a decoder or enough preparation time."""
    agent = WaveformAgent(WAVEFORMS, CONFIG)
    for step in range(200):
        decision = agent.decide(at(step * 20.0, **changes))
        assert decision.waveform != "learned"
        agent.learn(decision, 0, 1000, step * 20.0)


def test_capacity_loss_ends_the_hold_time():
    """A missing decoder is more important than a steady choice."""
    agent = WaveformAgent(WAVEFORMS[::2], replace(CONFIG, robust_waveform="CP-OFDM"))
    first = agent.decide(at(0))
    agent.learn(first, 0, 1000, 0)
    assert agent.decide(at(20)).waveform == "learned"
    assert agent.decide(at(21)).reason == "hold"
    assert agent.decide(at(22, decoder_available=False)).waveform == "CP-OFDM"


def test_repeated_failures_cause_recovery_and_then_a_new_chance():
    """Failures lead to the fallback for a limited time only."""
    agent = WaveformAgent(WAVEFORMS, CONFIG)
    decision = replace(agent.decide(at(0)), waveform="learned")
    for _ in range(CONFIG.max_consecutive_failures):
        agent.learn(decision, 0, 1000, time_ms=10)
    assert agent.decide(at(11)).reason == "recovery after failures"
    assert agent.decide(at(11 + CONFIG.recovery_time_ms)).reason == "learned choice"


@pytest.mark.parametrize("changes", [
    {"sinr_db": -6}, {"doppler_hz": 1300}, {"delay_spread_ns": 1000}])
def test_poor_channel_uses_the_robust_waveform(changes):
    """One test for each limit: SINR, Doppler and delay spread."""
    agent = WaveformAgent(WAVEFORMS, CONFIG)
    decision = agent.decide(at(0, **changes))
    assert (decision.waveform, decision.reason) == ("DFT-s-OFDM", "poor channel")


def test_poor_channel_ends_the_hold_time_and_has_hysteresis():
    """Entered below -5 dB, left only above -3 dB."""
    agent = WaveformAgent(WAVEFORMS, CONFIG)
    reasons = [agent.decide(at(t, sinr_db=sinr)).reason
               for t, sinr in enumerate([10, 10, -6, -4, -2.5, -4])]
    assert reasons == ["learned choice", "hold", "poor channel", "poor channel",
                       "learned choice", "hold"]


def test_retransmission_keeps_the_waveform():
    """HARQ can only combine soft bits of the same waveform."""
    agent = WaveformAgent(WAVEFORMS, CONFIG)
    original = replace(agent.decide(at(0)), waveform="learned")
    assert agent.retransmit(original).waveform == "learned"


def test_learns_a_different_waveform_for_each_condition():
    """The agent learns separately for low and high Doppler."""
    used = train(WaveformAgent(WAVEFORMS, CONFIG),
                 lambda o: "learned" if o.doppler_hz > 500 else "DFT-s-OFDM", 4000)
    assert used[1000, "learned"] > used[1000, "CP-OFDM"] + used[1000, "DFT-s-OFDM"]
    assert used[10, "DFT-s-OFDM"] > used[10, "CP-OFDM"] + used[10, "learned"]


def test_follows_a_change_of_the_best_waveform():
    """Old results are forgotten when the best waveform changes."""
    agent = WaveformAgent(WAVEFORMS, CONFIG)
    train(agent, lambda o: "learned", 3000)
    used = train(agent, lambda o: "DFT-s-OFDM", 3000, start_ms=1e6, seed=2)
    total = Counter()
    for (_, name), count in used.items():
        total[name] += count
    assert total["DFT-s-OFDM"] > total["learned"] + total["CP-OFDM"]


@pytest.mark.parametrize("role", ["fallback", "robust"])
def test_fallback_and_robust_waveforms_must_be_conventional(role):
    """A learned waveform is refused for both safety roles."""
    with pytest.raises(ValueError, match=role):
        WaveformAgent(WAVEFORMS, replace(CONFIG, **{f"{role}_waveform": "learned"}))


def test_waveform_names_must_be_unique():
    with pytest.raises(ValueError, match="unique"):
        WaveformAgent([*WAVEFORMS, WAVEFORMS[0]], CONFIG)


def test_fallback_if_nothing_else_is_usable():
    decision = WaveformAgent(WAVEFORMS, CONFIG).decide(at(0, available_symbols=5))
    assert (decision.waveform, decision.reason) == ("CP-OFDM", "nothing else usable")


@pytest.mark.parametrize("bits, elements", [(-1, 1000), (100, 0)])
def test_impossible_results_are_rejected(bits, elements):
    agent = WaveformAgent(WAVEFORMS, CONFIG)
    with pytest.raises(ValueError):
        agent.learn(agent.decide(at(0)), bits, elements, 0)
