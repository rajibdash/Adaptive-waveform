# Author: Rajib Dash
"""End-to-end training of encoder and decoder, and the rate they reach."""

import copy
import time
from dataclasses import asdict, replace

import numpy as np
import torch
from torch import nn

from adaptive_waveform.channel.uplink import Condition
from adaptive_waveform.models.decoder import NeuralDecoder
from adaptive_waveform.models.encoder import (
    LearnedEncoder, StandardEncoder, context_vector, send)
from adaptive_waveform.training.channel import Variation, draw_batch, receive

# The three systems that are compared. All use the same decoder.
#   standard: CP-OFDM with QAM and the best pilot setting, neural decoder (WI-4)
#   fixed:    one learned waveform for all channels (WI-5)
#   adaptive: a learned waveform that follows the context (WI-6)
SCHEMES = ("standard", "fixed", "adaptive")
# More invalid steps than this mean that something is wrong, not only bad luck
MAX_SKIPPED_SHARE = 0.01


class Transceiver(nn.Module):
    """An encoder and its decoder. They are trained, stored and used only as a pair."""

    def __init__(self, scheme, settings):
        super().__init__()
        self.scheme, self.bits = scheme, settings.bits_per_symbol
        self.encoder = (StandardEncoder(settings) if scheme == "standard"
                        else LearnedEncoder(self.bits, settings.encoder_width,
                                            scheme == "adaptive"))
        self.decoder = NeuralDecoder(self.bits, settings.decoder_width,
                                     settings.decoder_blocks, settings.decoder_passes)

    def forward(self, bits, channels):
        """LLRs for the sent bits."""
        context = context_vector(channels.delay_spread_s, channels.max_doppler_hz,
                                 channels.sinr_db)
        table = self.encoder(context)
        received = receive(send(table, bits), channels)
        return self.decoder(received, table, measured_noise(channels), context,
                            channels.statistics)


def measured_noise(channels):
    """What a receiver can know: the average over the slot, not each position."""
    return channels.noise.mean(dim=(1, 2), keepdim=True).expand_as(channels.noise)


def rate(llrs, bits):
    """Data bits for each grid position that an ideal code could deliver, per device.

    This is the bit-wise mutual information. Wrong certainty in the soft bits lowers it.
    """
    loss = nn.functional.softplus(-(1 - 2 * bits.float()) * llrs) / np.log(2)
    return bits.shape[-1] * (1 - loss.mean(dim=(1, 2, 3)))


def training_conditions(rng, config, count):
    """Random points: known profiles and pairs of speed and delay, any SINR in the range."""
    choices = config.channel.split("training")
    low, high = config.training.sinr_db
    return [Condition(speed, delay, rng.uniform(low, high), profile=profile)
            for profile, speed, delay in (choices[i] for i in rng.integers(
                0, len(choices), count))]


def robust_condition(rng, config):
    """One changed situation: channel between the grid points, hardware and knowledge."""
    settings, channel = config.training.robust, config.channel
    system, hardware = config.system, config.impairments
    while True:
        speed = rng.uniform(min(channel.speed_mps), max(channel.speed_mps))
        delay = np.exp(rng.uniform(*np.log([min(channel.delay_spread_ns),
                                            max(channel.delay_spread_ns)])))
        # Stay away from the pairs that are reserved for the test of generalization
        if not any(abs(speed / v - 1) < settings.held_out_margin
                   and abs(delay / d - 1) < settings.held_out_margin
                   for v, d in channel.held_out):
            break
    sinr = rng.uniform(*config.training.sinr_db)
    condition = Condition(speed, delay, sinr, inr_db=rng.uniform(*settings.inr_db),
                          profile=str(rng.choice(channel.training_profiles)))
    doppler = abs(system.max_doppler_hz(speed) + settings.doppler_error_hz * rng.normal())
    believed = replace(condition,
                       speed_mps=doppler / system.max_doppler_hz(1.0),
                       delay_spread_ns=delay * np.exp(settings.delay_error * rng.normal()),
                       sinr_db=sinr + settings.sinr_error_db * rng.normal())
    amplifier = replace(hardware.power_amplifier,
                        input_backoff_db=float(rng.choice(settings.input_backoff_db)))
    hardware = replace(hardware, power_amplifier=amplifier,
                       phase_noise_linewidth_hz=rng.uniform(*settings.phase_noise_linewidth_hz))
    limit = settings.residual_frequency_hz
    return condition, Variation(believed, hardware, rng.uniform(-limit, limit))


def draw_training(rng, config, robust):
    """One batch of the first (normal) or the second (robust) part of the training."""
    settings = config.training
    conditions = training_conditions(rng, config, settings.batch_conditions)
    variations = [Variation(c, config.impairments, 0.0) for c in conditions]
    system = config.system
    if robust:
        blocks = int(rng.choice(settings.robust.resource_blocks))
        system = replace(system, num_subcarriers=12 * blocks)
        config = replace(config, system=system)
        for i in range(round(settings.robust.share * len(conditions))):
            conditions[i], variations[i] = robust_condition(rng, config)
    return draw_batch(rng, config, conditions, settings.batch_devices,
                      settings.terms(system), variations)


class Validation:
    """Fixed channels, bits and noise, so that two states can be compared exactly."""

    def __init__(self, config, robust, seed=1000):
        settings = config.training
        rng = np.random.default_rng(seed)
        self.seed, self.sets = seed, []
        channels = config.channel.split("training")
        low, high = settings.sinr_db
        for start in range(0, len(channels), settings.batch_conditions):
            part = channels[start:start + settings.batch_conditions]
            if robust:
                pairs = [robust_condition(rng, config) for _ in part]
                conditions, variations = map(list, zip(*pairs))
            else:
                conditions = [Condition(v, d, rng.uniform(low, high), profile=p)
                              for p, v, d in part]
                variations = None
            self.sets.append(draw_batch(rng, config, conditions, settings.validation_devices,
                                        settings.terms(config.system), variations))

    @torch.no_grad()
    def rate(self, model):
        """Average rate. Does not change the random numbers of the training."""
        state = torch.get_rng_state()
        torch.manual_seed(self.seed)
        values = []
        for channels in self.sets:
            bits = torch.randint(0, 2, (*channels.response.shape, model.bits))
            values.append(rate(model(bits, channels), bits))
        torch.set_rng_state(state)
        return torch.cat(values).mean().item()


def train(scheme, config, report=None):
    """Train one scheme. ``config.system`` must have the bandwidth of the training.

    The first part uses normal channels, the second part mixes in changed ones. After
    every 100 steps the state is tested on fixed channels. The first part keeps the state
    with the best rate on normal channels. The second part keeps the best rate on changed
    channels, but only if the rate on normal channels did not fall by more than
    ``max_loss``. So robustness is never paid for with a hidden loss.

    ``report`` is called at each test with the model and a dictionary of values.
    Returns the kept model and the list of these dictionaries.
    """
    settings, extra = config.training, config.training.robust
    # The same seed gives every scheme the same channels
    torch.manual_seed(settings.seed)
    rng = np.random.default_rng(settings.seed)
    model = Transceiver(scheme, settings)
    tests = {"normal": Validation(config, False), "changed": Validation(config, True)}
    best = {"state": None, "normal": -np.inf, "changed": -np.inf}
    history, start = [], time.time()

    def test(part, step, average, skipped, required):
        """Test the present state and keep it if it is better."""
        values = {name: validation.rate(model) for name, validation in tests.items()}
        goal = "normal" if part == "normal" else "changed"
        kept = values[goal] > best[goal] and values["normal"] >= required
        if kept:
            best.update(values, state=copy.deepcopy(model.state_dict()))
        history.append({"part": part, "step": step, "training": average, **values,
                        "kept": kept, "skipped": skipped, "seconds": time.time() - start})
        if report:
            report(model, history[-1])

    for part, steps, learning_rate in (("normal", settings.steps, settings.learning_rate),
                                       ("robust", extra.steps, extra.learning_rate)):
        if not steps:
            continue
        required = -np.inf
        if part == "robust":
            model.load_state_dict(best["state"])
            required = best["normal"] * (1 - extra.max_loss)
        optimizer = torch.optim.Adam(model.parameters(), learning_rate)
        schedule = torch.optim.lr_scheduler.OneCycleLR(
            optimizer, learning_rate, total_steps=steps, pct_start=0.1)
        average, skipped = [], 0
        for step in range(1, steps + 1):
            channels = draw_training(rng, config, part == "robust")
            bits = torch.randint(0, 2, (*channels.response.shape, model.bits))
            value = rate(model(bits, channels), bits).mean()
            optimizer.zero_grad()
            (-value).backward()
            size = nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            # One step with an invalid gradient would destroy all weights for good
            if torch.isfinite(size):
                optimizer.step()
                average.append(value.item())
            else:
                skipped += 1
                if skipped > MAX_SKIPPED_SHARE * steps:
                    raise FloatingPointError(f"{scheme}: {skipped} steps were invalid")
            schedule.step()
            if step % 100 == 0 or step == steps:
                test(part, step, float(np.mean(average[-100:])), skipped, required)
    if best["state"] is None:
        raise FloatingPointError(f"{scheme}: no valid state was found")
    model.load_state_dict(best["state"])
    return model.eval(), history


def save(path, model, settings):
    """Store the pair with everything needed to build it again."""
    torch.save({"scheme": model.scheme, "weights": model.state_dict(),
                "settings": asdict(settings)}, path)


def load(path, settings_class):
    """Read a stored pair."""
    # weights_only: a model file must never be able to run code
    stored = torch.load(path, weights_only=True)
    settings = settings_class(**stored["settings"])
    model = Transceiver(stored["scheme"], settings)
    model.load_state_dict(stored["weights"])
    return model.eval(), settings
