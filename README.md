<h1 align="center">Adaptive waveform</h1>

<p align="center">
  <a href="https://github.com/rajibdash/Adaptive-waveform/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/rajibdash/Adaptive-waveform/ci.yml?branch=main&label=CI" alt="CI: Python and C++ tests"></a>
  <a href="#11-plan"><img src="https://img.shields.io/badge/Status-phase%201%20of%205-orange" alt="Status: phase 1 of 5"></a>
  <a href="docs/04-layer-1-chain.md"><img src="https://img.shields.io/badge/5G%20NR-uplink%20PUSCH-blue" alt="5G NR: uplink PUSCH"></a>
  <a href="#2-solution"><img src="https://img.shields.io/badge/Waveform-OFDM-blue" alt="Waveform: OFDM"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.11%2B-3776AB" alt="Python: 3.11+"></a>
  <a href="cpp/CMakeLists.txt"><img src="https://img.shields.io/badge/C%2B%2B-17-00599C" alt="C++: 17"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green" alt="License: MIT"></a>
</p>

**Author**: Rajib Dash

**Purpose**: AI dynamically constructs context-aware OFDM-based waveforms over the air (OTA), depending on real-time multipath profiles and mobility indexes, going beyond fixed OFDM configurations as baseline.

**Status**: The current research project, phase 1 of 5. The channel simulator, the channel measurement, the control agent, the standard 5G link and trained neural encoders and decoders exist. In simulation with the real 5G code, the learned waveform delivers 4 to 10% more data than the best standard signal at 15 and 25 dB SINR. At 5 dB no gain is shown. This is one training run with one antenna, and no radio test.

# Contents

**On this page**

1. [Problem](#1-problem)
2. [Solution](#2-solution)
3. [System: who does what, and when](#3-system-who-does-what-and-when)
4. [AI/ML in Layer 1](#4-aiml-in-layer-1)
5. [Difference from 5G today](#5-difference-from-5g-today)
6. [Safety and fallback](#6-safety-and-fallback)
7. [Proof: what must be beaten](#7-proof-what-must-be-beaten)
8. [Results so far](#8-results-so-far)
9. [Users, traffic and operator benefits](#9-users-traffic-and-operator-benefits)
10. [Open problems](#10-open-problems)
11. [Plan](#11-plan)
12. [Run the code](#12-run-the-code)
13. [Original concept](#13-original-concept)
14. [Conclusions](#14-conclusions)
15. [Disclaimer](#15-disclaimer)

**Detail pages, in reading order**

1. [Purpose](docs/01-purpose.md): what each phrase of the goal means
2. [Concept and research](docs/02-concept-and-research.md): the idea and what others have published
3. [AI/ML in Layer 1](docs/03-ai-in-layer-1.md): the networks and how they are trained
4. [Layer 1 chain](docs/04-layer-1-chain.md): frame, slot, pilots and data
5. [Radio channels](docs/05-radio-channels.md): effects on PUSCH, PUCCH and PRACH
6. [Link and capacity](docs/06-link-and-capacity.md): link adaptation, link budget and cell edge
7. [Antennas](docs/07-antennas.md): beamforming and MU-MIMO
8. [Signaling and handover](docs/08-signaling-and-handover.md): messages between L3, L2 and L1
9. [Scheduler and interfaces](docs/09-scheduler-and-interfaces.md): K2 and slot timing
10. [Control agent and MLOps](docs/10-agent-and-mlops.md): safety rules and model updates
11. [System engineering](docs/11-system-engineering.md): requirements and KPIs
12. [Evidence and limitations](docs/12-evidence-and-limitations.md): what is proven and what is not
13. [Research plan](docs/13-research-plan.md): work items and completion checks
14. [Project structure](docs/14-project-structure.md): files and risks
15. [Users and traffic](docs/15-users-and-traffic.md): low latency, FWA and slices
16. [Results](docs/16-results.md): all observations
17. [Operator benefits](docs/17-operator-benefits.md): value and costs
18. [Technical debt](docs/18-technical-debt.md): open items by layer

**Look-up**

* [Glossary](docs/glossary.md): all terms
* [References](docs/references.md): all sources
* [Literature review](docs/literature_review.md): notes on the papers

# 1. Problem

5G uplink data (PUSCH) is sent in slots of 0.5 ms. Each slot has 14 OFDM symbols. Some of them are pilots (DM-RS): known symbols that let the base station measure the channel. Pilots carry no data. With 2 full pilot symbols, 14% of the slot is lost. If data is sent between the pilots, which 5G allows for a single user, it is 7%.

How many pilots are needed depends on the user:

* **Multipath:** reflections arrive late and make the channel different from one frequency to the next.
* **Mobility:** movement makes the channel change *during* the slot. At 100 m/s and 3.5 GHz the Doppler shift is 1167 Hz.

An ideal calculation with this project's settings shows the effect:

* **3 m/s:** 1 pilot symbol is best. It gives 7% more data than 2 (at 10 dB SINR). With hardware errors this is no longer true, see section 8.
* **30 m/s:** 2 are best.
* **100 m/s:** 3 are best. They give 35% more data than 2 (at 20 dB SINR).

![Best number of DM-RS symbols for each speed and SINR](docs/figures/adaptation_need.svg)

*Calculated upper limits for one antenna and 100 ns delay spread, from `scripts/check_adaptation_need.py`. They leave out frequency errors and phase noise. Section 8 shows what remains in a complete link.*

**In this calculation, no single setting is the best for every user.** The number of pilots is only the easiest example, and changing it needs no AI. **The goal of the project goes further:** the constellation and the way bits are spread over the slot shall be learned and adapted as well. Standard 5G keeps these fixed.

Details: [purpose](docs/01-purpose.md), [concept and research](docs/02-concept-and-research.md)

# 2. Solution

## The idea

The base station measures three values for each device, together called the **context**: delay spread, Doppler and SINR. It then selects a waveform that suits them.

A **waveform** here means what is placed on the OFDM grid of one slot: which positions are pilots, which constellation is used, and how each bit is spread over time and frequency. The OFDM modulator, slot timing and spectrum stay standard. OTFS and AFDM are not part of the project.

The project has three levels:

1. **Select:** choose among standard OFDM settings, such as CP-OFDM or DFT-s-OFDM with 1 to 4 pilot symbols.
2. **Shape:** choose among several waveforms that a neural network has learned. Each has an index. *This is the target.*
3. **Generate:** a neural network makes the waveform directly from the context. *This is a research variant.*

The first trained network belongs to level 3, because it shows the largest possible gain of adapting. For level 2, its output for a few typical channels would be stored under an index.

Uplink data (PUSCH) comes first, because the heavy computing is then in the base station and not in the device.

## The study

One question is examined: does a waveform that knows multipath and mobility deliver more data than the best standard OFDM setting? It is answered in four steps. Each step adds one thing, so the source of any gain is visible:

1. **Classical:** the best standard signal for each channel, with a conventional receiver.
2. **Standard:** the same signal, with a neural decoder. *Shows the gain of the receiver.*
3. **Fixed:** one learned waveform for all channels. *Shows the gain of a learned signal.*
4. **Adaptive:** a learned waveform that follows the context. *Shows the gain of adapting it. This is the main question.*

All four meet the same simulated channels. Two expectations are tested: the gain grows with speed (H2 in the [research plan](docs/13-research-plan.md#hypotheses)), and adapting beats one fixed learned waveform when the channels differ widely (H1).

## The settings

* **Carrier:** 3.5 GHz, 20 MHz wide, 30 kHz subcarrier spacing. A full slot has 612 subcarriers and 14 symbols. The networks are trained with 4 of the 51 resource blocks.
* **Antennas:** one at the device and one at the base station, with one layer.
* **Channels:** 3GPP TDL profiles, 0 to 100 m/s, 30 to 300 ns delay spread, −5 to 25 dB SINR.
* **Interference:** one neighbouring cell, 6 dB stronger than the noise.
* **Hardware:** amplifier distortion, phase noise, frequency error and late arrival are included.

Most of these values are assumptions. They are marked in `configs/`.

# 3. System: who does what, and when

**Who**

* **Device:** sends the sounding signal (SRS), receives the grant, and creates the waveform named in it.
* **Radio unit:** converts between radio signal and OFDM grid. Unchanged.
* **Base station L1 (in the DU):** measures the context and decodes the received grid.
* **Base station L2 (MAC, in the DU):** the control agent picks the waveform. The scheduler picks the MCS, the resource blocks and the slot.
* **Base station L3 (RRC, in the CU):** tells the device which waveforms are allowed.
* **Management system:** installs tested model versions, always encoder and decoder together.

**When.** One control cycle takes 5 ms, which is one TDD pattern of 10 slots: 7 downlink, 1 special, 2 uplink.

![One control cycle](docs/diagrams/00-control-cycle.png)

**The timing explained**

* **Slot 7:** the device sends SRS in the 4 uplink symbols of the special slot.
* **Slots 8 to 17:** L1 calculates the context. L2 decides. This leaves several milliseconds.
* **Slot 17:** the grant tells the device the waveform index, MCS and resources. The index needs 2 bits for 4 waveforms.
* **Slot 18:** the device sends its data. With K2 = 1 it has less than one slot to prepare. If the encoder needs more time, the grant must be sent earlier.
* **Slots 19 to 27:** the base station decodes. If it finishes before slot 27, no transmission opportunity is lost.

**Two consequences**

* The context is about 5 ms old when the data is sent. At 100 m/s the channel itself has changed completely by then, but delay spread and Doppler have not. **That is why the waveform follows statistics and not the momentary channel.**
* A retransmission must use the same waveform as the first transmission, because the receiver adds the soft bits of both.

This pattern is a proposal. The simulator does not contain the full cycle yet.

Details: [L1 chain and frame](docs/04-layer-1-chain.md), [radio channels](docs/05-radio-channels.md), [signaling and handover](docs/08-signaling-and-handover.md), [scheduler and interfaces](docs/09-scheduler-and-interfaces.md)

# 4. AI/ML in Layer 1

There are two neural networks and one learning controller. They do different jobs at different speeds.

**Encoder (device): a table of signal points**

* Standard OFDM uses the same QAM points everywhere and reserves some positions for pilots. The encoder learns its own 64 points for each OFDM symbol, separately for even and odd subcarriers.
* A position whose points are all equal is a pilot. Points around an offset carry data *and* help to measure the channel. Training finds the best mixture. **This is how the pilot problem of section 1 is attacked.**
* Delay spread, Doppler and SINR change the table. The device itself only looks up points.

**Decoder (base station): a known formula, corrected by a network**

* First pass: estimate the channel, calculate soft bits, and correct them with a small neural network.
* Second pass: use the decoded symbols as additional pilots and repeat. This helps most when the channel changes quickly.
* The output is one soft bit (LLR) for each coded bit. The LDPC decoder stays standard.

**Training**

* Both networks learn together. The goal is the number of bits that an ideal code could deliver.
* The first part uses normal channels. The second part adds wrong measurements, other hardware, other interference and other bandwidths, for robustness.

**Control agent (base station), decides at most every 20 ms**

* *Input:* the context, decoder capacity, available time and past CRC results.
* *Output:* the waveform index.
* *Learns:* which waveform delivered most data in which channel. This is a small statistical method (contextual bandit), not a neural network.

**What is special about AI in L1**

* **Weights are frozen in operation.** Training runs offline. The device and the base station only run the finished networks.
* **The deadline is hard.** A late result is a lost block, so the slowest case counts and not the average.
* **Soft bits must be honest.** LDPC and HARQ rely on how certain each bit is. An overconfident network does harm even if most bits are right.
* **The input size changes in each slot,** because the scheduler changes the resource blocks. One network must handle all sizes.
* **Encoder and decoder are a pair.** Different versions on the two sides do not understand each other.
* **Unknown channels are dangerous.** A network may fail suddenly outside its training range. The agent therefore limits where it may be used.
* **Real training data is biased.** True bits are known only for blocks with a correct CRC, so difficult channels are missing.

Details: [algorithm and its assumptions](docs/03-ai-in-layer-1.md#the-algorithm-in-this-repository), [AI/ML in Layer 1](docs/03-ai-in-layer-1.md), [agent and model operation](docs/10-agent-and-mlops.md)

# 5. Difference from 5G today

**5G today** measures the link quality and adapts the MCS, power, beams and resource blocks. The waveform follows a fixed configuration.

**This project** also adapts the waveform to delay spread and Doppler, and lets a neural network design it.

![conventional and adaptive link](docs/diagrams/03-conventional-and-adaptive-link.png)

**The price** is a neural decoder in the base station, 2 more bits in each grant, and matching model versions on both sides. The control channels PUCCH and PDCCH, first access (PRACH) and LDPC keep their standard form.

Details: [comparison](docs/01-purpose.md#difference-from-the-conventional-approach), [link budget and capacity](docs/06-link-and-capacity.md)

# 6. Safety and fallback

Standard OFDM must always work without AI. The agent returns to it when:

* the context is older than 100 ms or not valid,
* the link is not confirmed, for example after a handover or beam change,
* 4 blocks in a row fail,
* the SINR is below −5 dB, or Doppler or delay spread is outside the trained range,
* the decoder has no free capacity, or there is too little time.

These rules are fixed code that learning cannot override, and each has a test. The limits are provisional and are set in `configs/agent.yaml`.

Details: [safety rules](docs/10-agent-and-mlops.md#waveform-control-agent), [poor channels](docs/06-link-and-capacity.md#poor-channel-conditions), [possible failures](docs/11-system-engineering.md#what-can-fail)

# 7. Proof: what must be beaten

The main measure is **net throughput**: delivered bits after pilots, signaling and failed blocks are subtracted.

The adaptive waveform must beat the *classical*, *standard* and *fixed* steps of section 2, with the same channels, power and bandwidth. Beating only the usual 5G setting would prove little, because it is often not the best one.

It must also keep two transmit limits: a PAPR not above CP-OFDM (10.7 dB at 51 resource blocks) and an ACLR of at least 30 dB.

**What the comparison assumes.** The receiver knows the channel statistics, the noise level and the timing and frequency error of each device. The context is exact, except in the robustness test. A real network has to measure all of this, so real gains would be smaller. All four systems have the same advantage.

**What others have found.** Published work reports 7% more throughput from learned signals without pilots [3], and gains at high Doppler from a small learned modulator on top of OFDM [10]. A neural receiver trained on general channels was worse than a conventional one at a real location [21]. These results come from other settings and cannot be compared directly with this project.

If it does not win, the result is still useful: it shows where standard OFDM is good enough.

Details: [references](docs/references.md), [assumptions](docs/03-ai-in-layer-1.md#what-the-comparison-assumes), [KPIs](docs/11-system-engineering.md#kpis), [experiment plan](docs/13-research-plan.md#experiment-plan)

# 8. Results so far

All results come from this repository's simulations and calculations. None is from a real radio.

* **Channel simulator:** delay spread within 2 ns and Doppler within 4 Hz of the setting, averaged over many simulated channels.
* **Delay spread of one device, from a realistic SRS:** 102 ns for a true value of 100 ns after averaging 100 ms. The middle 80% of devices lie between 92 and 114 ns (100 m/s, 20 dB SINR).
* **Doppler of one device, from the same SRS:** good at high speed (1239 Hz for 1167 Hz), **wrong at low speed** (304 Hz for 35 Hz). See section 10.
* **Blockage:** after the SINR limit is crossed, the agent reacts within 15 ms in the slowest case.
* **PAPR:** 7.5 dB for DFT-s-OFDM and 10.7 dB for CP-OFDM with one layer.
* **LDPC coding chain:** block sizes agree with ten reference channels of 3GPP TS 38.104.
* **Standard link against 3GPP:** all four tested requirements of TS 38.104 are met. The link reaches 70% of the maximum throughput with about 3 dB less signal than required. Its receiver knows the channel statistics, which a real one must estimate.
* **Standard link on this project's channels** (15 dB SINR, 100 ns): with 2 pilot symbols it delivers 1.6 bits per resource element at 3 m/s, 1.6 at 30 m/s and 1.1 at 100 m/s. With only 1 pilot symbol it delivers 27% less at 3 m/s and 67% less at 100 m/s. **This differs from the ideal calculation in section 1,** which leaves out phase noise. The strength of the phase noise is an assumption, so this is not a final value. With 3 pilot symbols shared with data, it delivers 44% more than with 2 full ones at 100 m/s. DFT-s-OFDM delivers 12 to 17% less than CP-OFDM here, if its power advantage is not used.

**Learned waveform**

The training is finished. All values come from the complete simulator, averaged over 39 channels (three profiles, 0 to 100 m/s). Unless stated otherwise, they count the bits that an *ideal* code could deliver, with an uncertainty of at most ±0.5 percentage points.

* **Adaptive waveform instead of the best standard signal, both with a neural decoder:** 3.6% more data at 5 dB SINR, 6.5% at 15 dB, 9.5% at 25 dB.
* **What following the channel adds** to one fixed learned waveform: 3.9% at 5 dB, but only 0.8% at 15 dB and 0.9% at 25 dB. At high SINR, most of the gain comes from the learned signal itself.
* **With the real LDPC code** (3, 30 and 100 m/s): the adaptive waveform delivers 4 to 8% more at 15 dB and 8 to 10% more at 25 dB. **At 5 dB no gain is shown:** the values are 1 to 2% *below* the standard, within an uncertainty of 4 to 6 points.
* **Why the gain disappears at 5 dB:** the real code loses more with the learned waveform than with the standard. The likely reason is that the learned one always sends 6 bits per position, and the standard only 4, so every single bit is very uncertain. Waveforms with 4 bits are trained, but not yet tested with the real code.
* **Neural decoder instead of the classical receiver, same standard signal:** 2.7% more at 5 dB, 8.6% at 15 dB, 9.7% at 25 dB.
* **Two pairs of speed and delay that were never trained:** 4.2% more at 5 dB, 7.6% at 15 dB and 8.1% at 25 dB. The gain holds there.
* **Speed:** the gain does not clearly grow with speed. This expectation is not confirmed.
* **What was learned:** the network keeps the places of the pilots, but lets them carry data as well. It makes them stronger for fast users.
* **Two channel profiles that were never trained:** 3.6% more at 5 dB, 6.7% at 15 dB and 9.4% at 25 dB. The gain holds there as well.
* **Transmit limits:** the ACLR of 34 dB meets the limit of 30 dB. At full bandwidth, the PAPR of the adaptive waveform is 10.8 dB, and 10.9 dB for the fixed one. CP-OFDM has 10.8 dB in the same measurement. The limit of 10.7 dB is therefore narrowly missed by all three.

* **Soft bits:** claimed and real certainty of the neural decoders differ by at most 0.02. They are honest.
* **Stress test:** the learned waveforms stay ahead with strong interference, more phase noise, a weaker amplifier and at full bandwidth. **They fail when the delay spread is assumed far too low:** then all neural systems are worse than the classical receiver. With a speed assumed too low, or at −5 dB SINR, the adaptive waveform is worse than the standard signal.

Other random seeds of the training are open.

The research paper explains the work for software designers: [paper (PDF)](docs/paper/adaptive-waveform-paper.pdf).

The output of every check is saved in `docs/results/`. Trained models are stored in `results/`, which is not part of the repository.

Details: [results and observations](docs/16-results.md), [evidence](docs/12-evidence-and-limitations.md#evidence-and-facts)

# 9. Users, traffic and operator benefits

**Who gains**

* **Fast users (trains, cars):** the largest expected gain.
* **Stationary receivers (FWA):** good first candidates. The channel is calm, the device has mains power, and the operator often controls it. They profit most from the later downlink phase.
* **Low-latency users:** no direct gain. They always use standard OFDM, but large uploads leave more room for them.
* **Large uploads** gain. **Small packets** such as voice do not, because a packet cannot use less than whole resource blocks.

**Slices and service classes** decide *whether* a service may use the adaptive waveform. The radio channel decides *which* one. Urgent data always stays on standard OFDM. This is a [design proposal](docs/15-users-and-traffic.md#slices-and-service-classes), not yet in the code.

**What an operator could get:** more uplink capacity on the same spectrum, better service at high speed, and possibly more range. **What it costs:** computing power and energy in the base station, new devices, and testing of model pairs.

**One limit was found:** the 3GPP block size formula counts at most 156 data positions in a resource block. Without a new formula, a waveform with no pilots carries no more data than one with a single pilot symbol.

Details: [users and traffic](docs/15-users-and-traffic.md), [operator benefits and costs](docs/17-operator-benefits.md)

# 10. Open problems

1. **The main idea is only partly supported.** The gain disappears at 5 dB SINR with the real code. The likely cause is too many bits per position. Whether 4 bits help is not known yet. Following the channel adds little at high SINR. All results come from one training run, one antenna and exact channel statistics.
2. **Low speed cannot be measured from SRS alone.** The 4 symbols last only 0.14 ms. In that time, the phase noise of the oscillators looks like movement. Without phase noise the error disappears in the simulation. *Possible solution:* compare SRS of different 5 ms cycles.
3. **One measurement is not enough.** For a single device it varies widely, so the agent needs an average over several cycles. That makes it slower to react.
4. **One antenna and one layer only.** MU-MIMO is planned with 2 and then 4 devices, one layer each. It needs a channel model with angles.
5. **No GPU and no radio hardware** are available yet. The networks are therefore small and trained with few resource blocks.
6. **Link adaptation (OLLA) and the agent have conflicting speeds.** OLLA needs about 70 ms to settle in an example, but the agent may switch after 20 ms.

Details: [all 90 items of technical debt, by layer](docs/18-technical-debt.md), [limitations](docs/12-evidence-and-limitations.md#limitations)

# 11. Plan

The work has five phases. WI is the number of the work item.

* **Phase 1: baselines (now).** The standard link (WI-3) works and agrees with theory and 3GPP values. Some comparison runs are missing. The neural decoder (WI-4) is trained and compared. *Finished when* it is compared fairly with the standard receiver and its soft bits are checked.
* **Phase 2: one learned waveform (WI-5).** Trained and compared. *Finished when* it meets the PAPR and ACLR limits and is compared with phase 1.
* **Phase 3: a waveform that follows the context (WI-6, WI-8).** Trained and compared, with one training run. *Finished when* it is known whether it beats everything before. **This answers the main question.**
* **Phase 4: complete system (WI-7, WI-12, WI-13, WI-14).** Full control cycle, several users and antennas, model updates. Open.
* **Phase 5: real radio (WI-9, WI-10, WI-11).** Real-time C++ code, radio test and publication. Open.

Details: [work items](docs/13-research-plan.md#work-items), [requirements](docs/11-system-engineering.md#system-engineering)

# 12. Run the code

```
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest                                        # all tests
.venv/bin/python scripts/check_channel.py               # simulator against its settings
.venv/bin/python scripts/check_adaptation_need.py       # numbers of section 1
.venv/bin/python scripts/check_sounding.py              # context of one device from SRS
.venv/bin/python scripts/check_blockage.py              # reaction to a blockage
.venv/bin/python scripts/check_standard_link.py theory  # link against formulas
.venv/bin/python scripts/check_standard_link.py qpsk    # link against a 3GPP limit
.venv/bin/python scripts/check_baseline.py 30           # what a learned waveform must beat
.venv/bin/python scripts/make_results.py                # all checks, saved in docs/results/
```

The neural networks also need PyTorch. Training takes about an hour for each of the three:

```
python scripts/train_waveforms.py adaptive       # also: standard, fixed
python scripts/evaluate_waveforms.py rate        # comparison of the four steps
python scripts/evaluate_waveforms.py robustness  # unusual channels and wrong measurements
python scripts/evaluate_waveforms.py radio       # PAPR and ACLR against the limits
```

* `configs/`: all settings, such as carrier, speeds and limits
* `src/adaptive_waveform/channel/`: simulated radio channel
* `src/adaptive_waveform/context.py`: measurement of the context
* `src/adaptive_waveform/agent/`: control agent
* `src/adaptive_waveform/phy/`: OFDM, pilots, coding and the standard receiver
* `src/adaptive_waveform/link/`: complete link with repetition and link adaptation
* `src/adaptive_waveform/models/`: neural encoder and decoder
* `src/adaptive_waveform/training/`: training and fair comparison
* `cpp/`: C++ version, so far only the timing calculations

Details: [project structure](docs/14-project-structure.md)

# 13. Original concept

This is the starting text of the project. The sources for its statements are discussed in [concept and research](docs/02-concept-and-research.md). Not all could be confirmed, for example a neural receiver in Release 19.

## Why it is needed?

AI-native adaptive waveforms extend fixed OFDM (Orthogonal Frequency-Division Multiplexing) configurations with real-time, neural-network-generated physical layers tailored to 
immediate varying channel conditions. Instead of relying on a rigid, predefined mathematical grids, an **AI transceiver** constructs custom waveforms over the air based on real time multipath 
profiles and mobility indexes.

## Core Architecture & Mechanism needed

* **E2E Autoencoder Transceivers**: The physical layer is modeled as a deep neural network where the transmitter acts as an encoder and the receiver acts as a decoder.
  The wireless channel (incorporating fading, Doppler shift, and noise) is treated as a non-trainable intermediate layer during training.
  
* **Context-Aware Conditioning**: Real-time Channel State Information (CSI)—specifically delay spread (multipath) and Doppler spread (mobility)—is fed as conditioning inputs
  into the neural transmitter. The AI dynamically shapes the waveform's time-frequency localization on the fly.
  
* **Over-the-Air (OTA) Adaptation**: Because the channel varies continuously in dynamic manner, the transmitter and receiver synchronize their **neural weights** or **latent
  representations** using lightweight control signaling or shared online meta-learning.

## Future design?

While E///'s cloud RAN is currently embedding deep learning directly into the 5G Advanced physical layer (L1/L2 software),
true dynamic waveform generation via AI where the air interface goes beyond fixed OFDM configurations and instead learns 
its own custom OFDM-based waveform using an encoder/decoder neural network is a pillar of AI-native 6G networks. E/// is currently 
designing these native 6G air-interface architectures alongside partners like Qualcomm for commercialization around 2030.
AI-Native Physical Layer (PHY) in 6G and next-generation wireless communications.

```
[Input Bits]
     │
     ▼
[Neural Network Encoder]  <──┐
     │                       │
     ▼                       │  Real-time Channel Feedback:
(Continuous OTA Waveform)    ├─ Multipath & Mobility Index
     │                       │
     ▼                       │
[Neural Network Decoder]  <──┘
     │
     ▼
  [Bits]
```

## How managed today?

Today, E/// follows below ways in short ...

* AI-Native Link Adaptation
     * **What it modifies?**: Modifies the Modulation and Coding Scheme (MCS) dynamically.
     * **How it works?**: Instead of relying on rigid, historical lookup tables to determine how a waveform should carry data,
       an AI-native scheduler continuously predicts channel quality and interference. It optimizes how the OFDM waveform
       is packed with data in real-time, boosting spectral efficiency by up to 10% and downlink throughput by up to 20%.

* AI-Managed Beamforming
     * **What it modifies?**: Real-time spatial wave control.
     * **How it works?**: In short, the Cloud RAN platform processes Sounding Reference Signals (SRS) via low-latency ML(machine
       learning) models to adapt the physical radio beam shape instantaneously to moving users. This doubles the capacity for
       high-traffic users on the exact same physical layer spectrum.

## One step: 
* **Deep Learning Component Replacement**: To replace traditionally engineered blocks (such as
  __channel estimation__, __equalization__, __demodulation__ and __bit-level interleaving__)
  with E2E trained Neural Networks (Release 19 Neural Receiver).
  
* **Comparison needed**: Legacy OFDM vs. AI-Native Adaptive Waveform.

# 14. Conclusions

**What is shown?**

* **The standard 5G uplink works in simulation** and meets the four tested 3GPP requirements. This gives a trusted reference.

* **Fast users need more pilots.** The numbers are in section 8. With the assumed phase noise, 3 pilot symbols shared with data were the best tested setting at all three speeds. That different users need *different* settings is so far shown only by the ideal calculation.

* **The room for saving pilots is small.** Compared with the best standard setting, a waveform without pilots has at most 7.7% more positions for data.

* **Measuring the mobility is difficult.** Low speed cannot be read from a single sounding signal yet.

* **A learned waveform can carry more data in simulation.** With the real code and the same decoder, it beats the best standard signal by 4 to 10% at 15 and 25 dB SINR.

**What is not shown?**

* **Whether the gain remains** with other random seeds of the training and with measured instead of exact channel values.
* **A gain at low SINR.** The ideal calculation shows one at 5 dB, but the real code does not.
* **That following the channel is worth its effort.** At high SINR, one fixed learned waveform is almost as good.
* Any gain in a real network, with real radios, many users or several antennas.

**What follows from this?**

* Saving pilots alone is not a strong enough reason for a learned waveform. The gain has to come from better symbols and better spreading over time and frequency, above all at high speed.
* The delay spread must be measured well before a learned waveform is used. Otherwise the agent must choose the standard.
* For users with a good signal, a single fixed waveform would be the simpler first product. It needs no waveform index and no fast channel measurement. Users with a weak signal should stay on the standard.

# 15. Disclaimer

* **Research only.** This project is an early study. It is not a product and must not be used in a live network.
* **Simulated results.** All results of this project come from simulation or calculation with simplified models. Real radios and networks can behave differently.
* **Provisional settings.** Values marked as provisional in `configs/` are assumptions and can change the results.
* **Not a standard.** Learned waveforms, the waveform index and the signaling described here are proposals. They are not 3GPP features. Only the original 3GPP documents are binding.
* **Statements of others.** Figures from papers and companies are quoted from their sources and were not verified here. Company and product names belong to their owners. Their mention does not mean that they support this project.
* **Radio transmission.** Sending signals over the air needs a licence or permission under local rules.
* **No warranty.** The software is provided as it is, under the [MIT License](LICENSE).

---

[Contents](#contents) · Next: [The purpose, phrase by phrase →](docs/01-purpose.md)
