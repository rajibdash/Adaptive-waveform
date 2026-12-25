[← Link adaptation, link budget and capacity](06-link-and-capacity.md) · [Contents](../README.md#contents) · [Signaling, trigger and handover →](08-signaling-and-handover.md)

# 7. Antennas, beamforming and MU-MIMO

**Author**: Rajib Dash · Step 7 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** What changes when several antennas, beams and users are involved, and in the radio hardware.

**On this page**

* [MIMO and interference](#mimo-and-interference)
* [Impact on L1 beamforming](#impact-on-l1-beamforming)
* [Antenna configuration](#antenna-configuration)
* [MU-MIMO configuration](#mu-mimo-configuration)
* [Synchronization and RF impairments](#synchronization-and-rf-impairments)

## MIMO and interference

* A learned modulator and detector for multi-user MIMO achieved about 2 dB gain under high multi-user interference in simulation [44].
* EqDeepRx keeps linear equalization, including interference covariance estimation, and adds small neural blocks. Its complexity grows almost linearly with the number of layers, and it was tested with inter-cell interference [43].
* Interference from another cell may use a different waveform, so its statistics can differ from those seen in training.

> **Project rule.** Work starts with one antenna and one layer. The next steps follow the stages in [Antenna configuration](#antenna-configuration). Baselines must include interference rejection when interference is present.

## Impact on L1 beamforming

**Short answer.** Beamforming itself keeps working, because it is linear. The adaptive waveform affects what surrounds it: the pilots, the measured context, the power amplifier and the timing of the control loops.

On subcarrier $k$ the received signal is

$$\mathbf{y}_k = \mathbf{H}_k \mathbf{W}_k \mathbf{s}_k + \mathbf{i}_k + \mathbf{n}_k$$

Here $\mathbf{W}_k$ holds the beam weights and $\mathbf{s}_k$ the transmitted symbols. The waveform changes $\mathbf{s}_k$, and beamforming changes $\mathbf{W}_k$. The two stay separate as long as the learned symbols have normalized power and are uncorrelated between layers.

**Diagram 12: where beamforming and the waveform meet.** The numbers refer to the table below.

![where beamforming and the waveform meet](diagrams/12-where-beamforming-and-the-waveform-meet.png)

| No. | Impact | Why | Project rule |
|---|---|---|---|
| 1 | The context depends on the beam | A narrow beam receives fewer paths. Directional beams can lengthen the channel coherence time [46]. A beam switch can therefore change the best waveform | Measure context on the *beamformed* channel, and measure again after a beam switch |
| 2 | Spreading can cross a precoding boundary | Downlink precoding may change every 2 or 4 resource blocks, or stay the same over the whole allocation [38]. If a learned symbol is spread across a boundary, its parts pass through different channels | Keep each spreading block inside one PRG |
| 3 | Removing DM-RS hides the beam from the receiver | DM-RS is precoded like the data, so the receiver sees the combined channel $\mathbf{H}\mathbf{W}$ without knowing $\mathbf{W}$. Without DM-RS that knowledge is lost | Remove DM-RS only with one layer at first. Keep at least sparse pilots per layer for multi-layer beams |
| 4 | Precoding can cancel a low-PAPR design | Each antenna sends a *mix* of layers, not one layer. See the calculation below | Measure PAPR and ACLR at each antenna, after precoding |
| 5 | Interference between beams changes | Another user's learned waveform is not standard QAM | Train and test with mixed standard and learned users |

**What does not change.** Beam sweeping, SRS-based and CSI-RS-based weight calculation, and beam failure recovery stay conventional, because their reference signals are kept.

**PAPR after precoding.** This calculation uses QPSK, 612 subcarriers and random weights. Values are the 99th percentile at one antenna, from `scripts/check_papr_precoding.py`.

| Case | CP-OFDM | DFT-s-OFDM (low-PAPR example) |
|---|---|---|
| 1 layer, same weight on all subcarriers | 10.7 dB | 7.5 dB |
| 1 layer, new weight every 4 resource blocks | 10.9 dB | 9.9 dB |
| 2 layers | 10.9 dB | 8.7 dB |
| 4 layers | 10.7 dB | 9.5 dB |

The low-PAPR benefit survives beamforming only with one layer and the same weight across the band. A learned low-PAPR waveform should be expected to behave in a similar way. The largest PAPR gain is therefore likely in the single-layer uplink, not in multi-user downlink beamforming.

**Distortion is also beamformed.** With one dominant beam, amplifier distortion is radiated in the same direction as that beam. With many beams of similar strength it spreads almost evenly [47].

**Mobility.** Beam weights calculated from SRS become outdated as the user moves, which creates a growing mismatch between the precoder and the channel [48]. An adaptive waveform can make the link more tolerant, but it does not repair a wrong beam. Tests must separate beam error from waveform gain.

**A useful match with 5G.** The quasi co-location type A relation already covers Doppler shift, Doppler spread, average delay and delay spread [38]. These are nearly the same quantities as this project's context. The beam indication could therefore also tell a device when its context is still valid. This is an idea to study, not an existing 3GPP function.

**Diagram 13: control loops, from slowest to fastest.** Each loop runs only after the slower one has settled.

![control loops, from slowest to fastest](diagrams/13-control-loops-from-slowest-to-fastest.png)

## Antenna configuration

The current setting in `configs/system.yaml` is **1 transmit and 1 receive antenna**. That is a deliberate first step to isolate the waveform effect, but it cannot show any beamforming impact. The stages below are proposed values, not yet agreed.

| Stage | Device (UE) | Base station (gNB) | Layers | What it tests | Status |
|---|---|---|---|---|---|
| A | 1 antenna | 1 antenna | 1 | Waveform gain alone | In the configuration |
| B | 1 transmit | 8 receive (2 × 2 positions, two polarizations) | 1 | Receive combining and interference rejection | Proposed |
| C | 1 transmit, 4 receive | 64 transmit and receive (8 × 4 positions, two polarizations) | 1 | Beamforming impact, uplink and downlink | Proposed |
| D | 2 to 4 devices, 1 transmit each | 64 receive | 1 per device | Uplink [MU-MIMO](#mu-mimo-configuration) | Proposed |
| E | 2 to 4 devices, 4 receive each | 64 transmit | 1 per device | Downlink MU-MIMO | Proposed |

* **Channel model.** The TDL model in the current configuration has no angles, so it cannot represent beams. Stages C to E need a CDL or another spatial model from TR 38.901 [41].
* **Array type.** Fully digital beamforming is assumed at 3.5 GHz. Hybrid or analog arrays are not covered.

## MU-MIMO configuration

In MU-MIMO, several devices share the same resource blocks and are separated by beams. For device $u$ in the downlink:

$$\mathbf{y}_u = \mathbf{H}_u \mathbf{W}_u \mathbf{s}_u + \sum_{j \neq u} \mathbf{H}_u \mathbf{W}_j \mathbf{s}_j + \mathbf{i}_u + \mathbf{n}_u$$

The sum is interference between users. It is zero only when the beams separate the users perfectly, which requires accurate and recent channel knowledge. The SINR in the context must therefore include this interference.

**Proposed configuration**

| Parameter | Stage D: uplink MU-MIMO | Stage E: downlink MU-MIMO |
|---|---|---|
| Base station | 64 receive chains | 64 transmit chains |
| Devices sharing resources | 2, then 4 | 2, then 4 |
| Layers per device | 1 | 1 |
| Device antennas | 1 transmit | 4 receive |
| Conventional baseline | LMMSE receiver with interference rejection | Regularized zero-forcing precoder and LMMSE receiver |
| Neural part | One joint decoder at the base station | One decoder in each device |
| Channel knowledge | DM-RS and SRS | SRS, with a delay that matches the speed |

Uplink comes first because one base station receiver sees all users and can separate them jointly. In the downlink, each device sees only its own signal and does not know the other users' waveforms.

| MU-MIMO topic | Impact of the adaptive waveform | Project rule |
|---|---|---|
| User pairing | Users with different speeds may need different waveforms | First pair users with the *same* waveform index, then test mixed pairs |
| Pilots | Orthogonal DM-RS separates the users. Superimposed or missing pilots mix them | Keep orthogonal DM-RS per user until separation without it is shown |
| Pilot pattern alignment | A 5G device does not expect paired users to have a different number or position of DM-RS symbols [38] | Use one pilot pattern for all paired users |
| Interference statistics | Interference comes from learned symbols, not QAM | Train with random mixes of standard and learned users |
| Outdated beams | At high speed the interference suppression degrades first | Report results against SRS delay, and limit pairing at high speed |
| PAPR | The base station mixes several users, so low PAPR is mostly lost | Do not claim a downlink MU-MIMO gain from low PAPR |
| Number of users | Can change in every slot | One decoder must support a variable number of users, as shown in [18] |

**Evidence.** A neural MU-MIMO receiver came within 1 dB of an LMMSE and K-best baseline and supports a varying number of users and layers without retraining [18]. A learned modulator with a joint detector gained about 2 dB under high multi-user interference, in simulation [44].

**Metrics for MU-MIMO.** Total throughput, throughput of the weakest user, and BLER per user. A higher total must not hide one failing user.

## Synchronization and RF impairments

| Impairment | Reference value | Consequence |
|---|---|---|
| Carrier frequency error | ±0.1 ppm for a device [40], ±0.05 ppm for a wide area base station [39] | 0.1 ppm at 3.5 GHz is 350 Hz, which adds to Doppler |
| Phase noise | Depends on the oscillator | Common phase error and ICI |
| Timing error | Consumes part of the CP | Most critical when the CP is shortened or removed |
| Power amplifier distortion | Depends on power back-off | In-band error and leakage into the adjacent channel |

HybridDeepRx showed that a receiver with layers in both time and frequency domains can demodulate strongly distorted 5G uplink signals, using measured power amplifier characteristics [42].

**Transmit quality limits**

| Requirement | Device (FR1) [40] | Base station [39] |
|---|---|---|
| EVM, QPSK | 17.5% | 17.5% |
| EVM, 16QAM | 12.5% | 12.5% |
| EVM, 64QAM | 8% | 8% |
| EVM, 256QAM | 3.5% | 3.5% |
| ACLR | 30 dB (power class 3, general NR requirement) | 45 dB (38 dB in cases listed in the specification) |

* **EVM needs a new definition.** These limits exist only for standard constellations. A learned constellation needs its own reference points and its own limit.
* **ACLR direction.** 3GPP defines ACLR as wanted power divided by leaked power, so *higher is better*. Papers that report "lower ACLR", such as [1], use the inverse ratio. This project uses the 3GPP definition.

> **Project rule.** Frequency offset, phase noise, timing error and a power amplifier model are included in training and testing. ACLR is measured after the power amplifier.

---

[← Link adaptation, link budget and capacity](06-link-and-capacity.md) · [Contents](../README.md#contents) · [Signaling, trigger and handover →](08-signaling-and-handover.md)
