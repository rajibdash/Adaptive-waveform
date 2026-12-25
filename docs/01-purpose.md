[← README](../README.md) · [Contents](../README.md#contents) · [The concept and published research →](02-concept-and-research.md)

# 1. The purpose, phrase by phrase

**Author**: Rajib Dash · Step 1 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** What each part of the purpose sentence means and how it differs from 5G today.

**On this page**

* [Purpose explained](#purpose-explained)
* [Difference from the conventional approach](#difference-from-the-conventional-approach)

## Purpose explained

This section takes the purpose sentence apart, says what each phrase means in this project, and shows how far it is.

* **AI dynamically constructs:** A neural encoder shapes the symbols on the OFDM grid. See [levels](#what-constructs-means). *Status:* Trained and tested in simulation (WI-5, WI-6), see [results](16-results.md#observations).
* **Context-aware:** The waveform depends on the measured multipath, mobility and SINR. *Status:* The encoder uses all three, but so far with exact values. Measurement exists and is tested. Connecting both is open.
* **Over the air:** The signal and the adaptation must work on a real radio link, not only in simulation. *Status:* Not started (WI-8, WI-9).
* **Real-time:** Each part reacts at the speed its input changes. See [the loops](#what-real-time-means). *Status:* The agent rules exist. They are not connected to the trained networks yet.
* **Multipath profile:** How the received power is spread over delay. *Status:* Only its width, the RMS delay spread, is used so far. See [below](#multipath-profile).
* **Mobility index:** How fast the channel changes compared with the OFDM signal. *Status:* Defined [below](#mobility-index). Doppler is measured.
* **Beyond fixed OFDM configurations:** More freedom than choosing between numerologies, CP lengths and pilot patterns, but still on the OFDM structure. *Status:* Compared with the *best* fixed configuration in WI-5 and WI-6.

**Diagram 2: the purpose as one loop.**

![the purpose as one loop](diagrams/02-the-purpose-as-one-loop.png)

### Mobility index

The term is not a 3GPP quantity, so this project defines it as the maximum Doppler shift divided by the subcarrier spacing:

$$m = \frac{f_D}{\Delta f} = \frac{v \, f_c}{c \, \Delta f}$$

It is better than the speed alone, because it also contains the carrier frequency and the numerology. A larger $m$ means more ICI. Values at 3.5 GHz and 30 kHz:

| Speed | Doppler | Mobility index $m$ | Channel cycles in one slot, $f_D T_{slot}$ |
|---|---|---|---|
| 3 m/s | 35 Hz | 0.12% | 0.02 |
| 30 m/s | 350 Hz | 1.2% | 0.18 |
| 100 m/s | 1167 Hz | 3.9% | 0.58 |

The last column shows how much the channel changes *during* a slot, and therefore how many pilots are needed in time.

| Mobility class (provisional, from `configs/agent.yaml`) | Doppler | Speed at 3.5 GHz | What the waveform should do |
|---|---|---|---|
| Low | Below 100 Hz | Below 31 km/h | Few pilots in time |
| Medium | 100 to 500 Hz | 31 to 154 km/h | More pilots in time, or learned shaping |
| High | Above 500 Hz | Above 154 km/h | Tolerate ICI, spread each bit over time |

### Multipath profile

The RMS delay spread is one number, and it does not describe the full profile. Two channels can have the same delay spread and still need different waveforms:

| Channel with 300 ns RMS delay spread | Last path | Compared with the 2.34 µs CP |
|---|---|---|
| Two equally strong paths | 0.6 µs | Inside |
| TDL-C profile [41] | 2.6 µs | Outside, with about 0.1% of the power |

The context should therefore describe the profile with a few numbers:

| Value | What it decides | Status |
|---|---|---|
| RMS delay spread | Pilot spacing in frequency | Estimated |
| Share of the power that arrives after the CP | CP length and robustness against symbol overlap | Proposed |
| Strength of the direct path compared with the others | Fading depth, and so the need for spreading | Proposed |

> **Gap found and fixed.** At first, all channels came from one profile, TDL-C. A model trained only on it could not learn to react to *different* profiles, which the purpose requires. All five TDL profiles of TR 38.901 are now available [41]. TDL-A and TDL-C (no direct path) and TDL-D (direct path) are used for training. TDL-B and TDL-E are kept unseen.

### What "constructs" means

There are three levels, from simple to ambitious. Each is a step toward the purpose.

| Level | What happens | Agrees with "constructs"? | Work item |
|---|---|---|---|
| 1. **Select** | Choose between CP-OFDM and DFT-s-OFDM | No, only a baseline | Both exist since WI-3. The choice is WI-14 |
| 2. **Shape** | Choose one of several learned tables or networks with an index | Partly. The waveforms are learned, but their number is fixed | WI-5, WI-6 |
| 3. **Generate** | A network creates the signal directly from the context values | Yes | WI-6, as a research variant |

Level 3 gives the most freedom, but both ends must use exactly the same context, and its spectrum and PAPR are harder to guarantee. Level 2 is the practical target. The comparison between levels 2 and 3 shows how much the full idea is worth.

**Shaping in time and frequency.** The original idea includes changing the time-frequency localization on the fly. Within OFDM, these controls are available:

* **Spreading each symbol over several subcarriers:** Uses more of the band for each bit. *Mainly helps against:* Multipath fading.
* **Spreading each symbol over several OFDM symbols:** Uses more of the slot for each bit. *Mainly helps against:* High mobility.
* **Learned constellation:** Changes the points and removes ambiguity without pilots. *Mainly helps against:* Pilot overhead.
* **Number and position of pilots:** Better or cheaper channel estimate. *Mainly helps against:* Both.
* **Power for each subcarrier group:** Energy where it is useful. *Mainly helps against:* Interference.
* **CP length or no CP:** Less overhead or more protection. *Mainly helps against:* Long multipath.
* **Windowing after the IFFT:** Lower leakage outside the band. *Mainly helps against:* ACLR limits. The first version keeps the modulator standard.

### What "real-time" means

The purpose asks for a reaction to the *immediate* channel. The channel information at the transmitter is always somewhat old, so the work is divided:

| What changes | How fast | Who reacts |
|---|---|---|
| Fading of each path | Within a slot at high speed | **Neural decoder**, from the received signal itself |
| Link quality | Each slot | Link adaptation, with the MCS |
| Multipath profile and mobility index | About 20 to 100 ms and slower | **Agent and neural encoder**, with the waveform index |
| Environment and traffic | Hours to weeks | MLOps, with new model versions |

### Keeping both ends in step

The original architecture names two ways to synchronize: **neural weights** or **latent representations**. The sizes below are examples to show the scale, not measured values.

| What is exchanged | Example size | Use in this project |
|---|---|---|
| Waveform index | 2 bits | In every grant. The main method |
| Latent representation: a short list of numbers that describes the channel | 16 values of 8 bits = 128 bits | Too large for each grant, possible in a MAC CE. Compared in WI-8 |
| Small adapter | 10,000 values of 8 bits = 10 kB | Occasional update. Compared in WI-8 |
| All weights | 1 million values of 8 bits = 1 MB | Only as a model release, through [MLOps](10-agent-and-mlops.md#how-mlops-influences-l1) |

A *latent* is more flexible than an index, because it is not limited to a fixed list. It also carries more risk: if one side decodes it wrongly, the pair no longer matches. It therefore needs a check value and a confirmed start time.

### Receiver blocks to be replaced

The [One step](../README.md#one-step) section lists four blocks to replace with neural networks:

* **Channel estimation:** Replaced by the neural decoder
* **Equalization:** Replaced by the neural decoder
* **Demodulation:** Replaced by the neural decoder, which outputs soft bits
* **Bit-level interleaving:** **Kept standard at first.** In 5G it is part of LDPC rate matching [37], and HARQ depends on it. A learned mapping of bits to grid positions is a later comparison in WI-5

### When is the purpose reached?

1. The waveform changes with the multipath profile and the mobility index, and removing either input measurably reduces the gain (WI-6).
2. It gives higher net throughput than the *best* fixed OFDM configuration **and** the best fixed learned waveform, with a neural receiver on both sides of the comparison (WI-6).
3. The gain remains after signaling, HARQ, processing time, PAPR and ACLR limits are included (WI-7).
4. It works on profiles and speeds not seen in training, and is never worse than the robust standard waveform once the fallback is included (WI-6, WI-7).
5. It is shown over the air, with movement (WI-9).

None of these points is reached yet.

## Difference from the conventional approach

**Short answer.** Conventional 5G adapts *how much data* it puts on a fixed waveform. This feature also adapts *the waveform itself*, and lets the receiver learn how to read it.

**Diagram 3: conventional and adaptive link.**

![conventional and adaptive link](diagrams/03-conventional-and-adaptive-link.png)

| Question | Conventional 5G | This project |
|---|---|---|
| What adapts to the channel? | MCS, power, beams, resource blocks | The same, **plus the shape of the signal** |
| What is it based on? | Mainly link quality | Link quality, multipath profile and mobility index |
| How are symbols made? | Fixed QAM points, one symbol for each grid position | Learned points, which can be spread over time and frequency |
| Pilots | Configured pattern, rarely changed | Chosen for the channel, possibly none |
| Receiver | Separate steps, each designed by formula | One neural decoder for estimation, equalization and demapping |
| Design method | Mathematical models | Training on many channels, within fixed limits |
| Agreement between both ends | The standard | The standard, plus the same model version on both sides |
| Behaviour outside the design range | Known | Not guaranteed, so fallback rules are needed |
| Updates | With a new software release | Also with a new model, checked by MLOps |
| Computing effort | Low | Higher, mainly in the base station |

**What stays the same:** OFDM, frame structure, LDPC, HARQ, control channels, first access and handover steps.

**Advantages and price**

* **Less pilot overhead:** A neural decoder is needed
* **Better links at high speed:** Training data and tests for many conditions
* **Waveform shaped for low PAPR:** Extra limits during training
* **Learns effects that formulas ignore:** Decisions are harder to explain

A fair comparison also needs a *middle* step: standard OFDM with a neural receiver. Otherwise a gain of the receiver could be mistaken for a gain of the waveform. The published numbers for each point are in [Comparison: legacy OFDM and AI-native adaptive waveform](02-concept-and-research.md#comparison-legacy-ofdm-and-ai-native-adaptive-waveform).

---

[← README](../README.md) · [Contents](../README.md#contents) · [The concept and published research →](02-concept-and-research.md)
