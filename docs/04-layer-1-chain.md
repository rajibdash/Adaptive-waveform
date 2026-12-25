[← AI/ML in Layer 1](03-ai-in-layer-1.md) · [Contents](../README.md#contents) · [Radio channels: PUSCH, PUCCH, PRACH and others →](05-radio-channels.md)

# 4. The Layer 1 chain and frame

**Author**: Rajib Dash · Step 4 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** Which processing steps change, how the slot is built, and how much time there is.

**On this page**

* [What changes in the L1 chain](#what-changes-in-the-l1-chain)
* [Numerology and timing](#numerology-and-timing)
* [Frame structure](#frame-structure)
* [Reference signals](#reference-signals)
* [DM-RS ports and data between the pilots](#dm-rs-ports-and-data-between-the-pilots)
* [Channel coding, soft bits and HARQ](#channel-coding-soft-bits-and-harq)
* [Processing time](#processing-time)
* [Control channels, multiplexing and fallback](#control-channels-multiplexing-and-fallback)
* [Recommended starting point](#recommended-starting-point)

An adaptive waveform changes the core of the physical layer (L1). This section goes through the L1 chain, states what changes, and sets the rules this project follows. Values come from the 3GPP specifications. Statements marked **Project rule** are design choices of this project.

## What changes in the L1 chain

**Diagram 9: the L1 chain.** Orange blocks change, blue blocks stay standard.

![the L1 chain](diagrams/09-the-l1-chain.png)

DFT-s-OFDM adds one more standard step, transform precoding, before the precoding block. Modulation mapping can become a learned constellation or learned time-frequency spreading. Pilots can become sparser, superimposed on data, or absent. The receiver must still deliver valid soft bits (LLRs) to HARQ and LDPC.

* **CRC, LDPC, rate matching:** None. *What has to be solved:* The neural receiver must output valid soft bits for the existing decoder.
* **Modulation mapping:** High. *What has to be solved:* The constellation is no longer standard QAM, and both ends must use the same one.
* **DM-RS and channel estimation:** High. *What has to be solved:* Less pilot overhead, but other functions also rely on DM-RS.
* **HARQ:** High. *What has to be solved:* Combining retransmissions that may use different waveforms.
* **Link adaptation (CQI and MCS):** High. *What has to be solved:* Existing tables assume standard modulation.
* **Beamforming, precoding and layers:** High. *What has to be solved:* Pilots, context, per-antenna PAPR and interference all depend on the beam. See [Impact on L1 beamforming](07-antennas.md#impact-on-l1-beamforming).
* **Synchronization and frequency offset:** Medium. *What has to be solved:* Removing pilots also removes a tracking reference.
* **RF transmit quality:** High. *What has to be solved:* EVM, ACLR and PAPR must be met by a learned signal.
* **Processing time:** High. *What has to be solved:* Inference must fit the L1 deadline.
* **Control channels and initial access:** None, by rule. *What has to be solved:* Must work before any waveform context is agreed.

## Numerology and timing

For normal CP, 3GPP defines 14 OFDM symbols per slot, and the slot shortens as the subcarrier spacing grows [36]. The Doppler column is calculated for this project's extreme case of 100 m/s at 3.5 GHz, where $f_D \approx 1167$ Hz.

| Subcarrier spacing | Slot length | Normal CP (most symbols) | $f_D$ as a share of the spacing |
|---|---|---|---|
| 15 kHz | 1 ms | 4.69 µs | 7.8% |
| 30 kHz | 0.5 ms | 2.34 µs | 3.9% |
| 60 kHz | 0.25 ms | 1.17 µs | 1.9% |
| 120 kHz | 0.125 ms | 0.59 µs | 1.0% |

* **Trade-off.** A wider spacing reduces ICI but shortens the CP, so it tolerates less multipath. Numerology selection is therefore a conventional form of adaptation, and the learned waveform must be compared with the *best* numerology for each channel.
* **CP limit.** In the TDL-C channel profile, the last path arrives at 8.65 times the RMS delay spread [41]. With a 300 ns delay spread that is about 2.6 µs, longer than the 2.34 µs CP at 30 kHz. That path carries only about 0.1% of the power, so the effect matters mainly at high SINR.
* **Outdated channel state.** At 1167 Hz the channel phase can rotate by half a cycle in about 0.43 ms, which is less than one 0.5 ms slot. Instantaneous CSI is outdated before it can be used.

> **Project rule.** The transmitter is conditioned on *slowly changing statistics* (delay spread, Doppler spread and average SINR), not on instantaneous CSI. The receiver may use the instantaneous channel.

## Frame structure

**Short answer.** The project uses the 5G NR frame with 30 kHz spacing and normal CP. The simulation currently covers **one full uplink slot of 14 symbols**. For the scheduler and timing work, the proposed pattern is **TDD 7D1S2U**, which is not yet agreed or simulated.

| Level | Value at 30 kHz | Source |
|---|---|---|
| Radio frame | 10 ms, 10 subframes, 20 slots | [36], clause 4.3 |
| Slot (one TTI here) | 0.5 ms, 14 OFDM symbols | [36], clause 4.3.2 |
| Duplex mode | TDD, because 3.5 GHz lies in band n78 | [39] |
| Pattern | 7D1S2U: 7 downlink slots, 1 special slot, 2 uplink slots. It repeats every 5 ms | Default for the 30 kHz PUSCH tests in [39], clause 8.2 |
| Special slot | 6 downlink, 4 guard and 4 uplink symbols | [39], clause 8.2 |
| Uplink data | All 14 symbols of an uplink slot | [39], clause 8.2 |
| Baseline DM-RS | 2 symbols: symbol 2 or 3, and symbol 11 (mapping type A, one additional position) | [36], Table 6.4.1.1.3-3 |

**Slot start and end in the simulation.** There is no running clock. Each slot is one block of samples with a fixed length:

* **Length:** 88 + 13 × 72 samples of CP and 14 × 1024 samples of symbols are 15,360 samples. At 30.72 MHz this is exactly 0.5 ms.
* **Start:** the signal of each device arrives 0 to 16 samples late, at most 0.52 µs. This uses part of the 2.34 µs CP. The receiver knows the value and corrects it.
* **Several slots:** a repetition starts at its real later time, so the channel has moved on.
* **Missing:** the end of one slot does not overlap the start of the next, there is no timing advance, and a decoder that finishes too late is not noticed. See L1-30, L1-31 and L2-06 in [Technical debt](18-technical-debt.md).

**Diagram 10: from the radio frame to the uplink slot.** The orange slots can carry the adaptive waveform.

![from the radio frame to the uplink slot](diagrams/10-from-the-radio-frame-to-the-uplink-slot.png)

**What the pattern means for the adaptive waveform**

* **Uplink share:** 2 of 10 slots carry full uplink data, so uplink throughput is about one fifth of the value for a continuous uplink
* **K2:** Grants come from slots 0 to 7. A grant in slot 7 needs K2 = 1 for slot 8 and K2 = 2 for slot 9. A grant in slot 0 needs K2 = 8 or 9. K2 = 0 cannot reach a full uplink slot
* **Neural decoder time:** If the next grant is sent in slot 7 of the next pattern, 7 slots (3.5 ms) lie between slot 9 and that grant. Decoding within this time adds no extra delay
* **Age of the context:** Uplink measurements come in groups 5 ms apart. This fits statistics, but not instantaneous CSI at high speed
* **Special slot:** Its 4 uplink symbols can carry SRS. They stay standard and carry no learned waveform
* **Interference:** Neighbouring cells are assumed to use the same pattern at the same time, so interference comes from other uplink devices

**What the code does today**

* It simulates separate uplink slots. There is no downlink, guard period or TDD pattern yet. The pattern is needed for WI-7.
* The standard link in `link/simulate.py` uses this DM-RS layout. The channel checks fill all 14 symbols with known QPSK symbols.
* The CP has 72 samples (2.34 µs). The first symbol of each slot has 88 samples (2.86 µs), as in the standard at 30 kHz [36], so a slot lasts exactly 0.5 ms.

> **Project rule.** The waveform changes only between uplink slots. The frame, slot and symbol timing always stay standard, so legacy devices can share the carrier.

## Reference signals

* **DM-RS** supports demodulation. The PUSCH tables define up to three additional DM-RS positions in a slot for mobility [36]. This is the main overhead that learned schemes reduce.
* **PT-RS** tracks phase noise, and has a separate design for DFT-s-OFDM [36].
* **CSI-RS and SRS** measure the channel for link adaptation and beamforming. They are also the natural source of the delay and Doppler context.

If DM-RS is removed, its side uses need another solution: timing and frequency tracking, interference estimation, and separating users or layers.

> **Project rule.** CSI-RS and SRS are kept. DM-RS is reduced step by step: standard, sparse, superimposed, then none. Each step is reported separately.

## DM-RS ports and data between the pilots

**Short answer.** Yes, this feature influences both. The DM-RS port tells users and layers apart, and the positions between the pilots may carry data. A learned waveform that uses these positions takes them away from another user.

**How the standard works** (configuration type 1, one pilot symbol)

* A port places its pilots on every second subcarrier. The even subcarriers form **CDM group 0** with ports 0 and 1. The odd ones form **group 1** with ports 2 and 3. Two ports in one group use the same subcarriers and are separated by a sign pattern [36].
* The grant says how many groups are **without data** [37]:
  * **2 groups:** the odd subcarriers stay empty for this user. Another user can place its pilots there. Always used with DFT-s-OFDM.
  * **1 group:** the odd subcarriers carry data of this user. Only with CP-OFDM, and only if nobody else has pilots there.
* With 2 groups, the pilots are sent with twice the power. With 1 group, with the same power as the data [38].

**What this means for the possible gain.** One resource block has 168 positions in a slot. The number of data positions is:

* 2 pilot symbols, odd subcarriers empty: **144**
* 2 pilot symbols, shared with data: **156**
* 1 pilot symbol, shared with data: **162**
* No pilots: **168**

Without any pilots there are 16.7% more data positions than in the first case, but only **7.7%** more than in the second, which the standard already offers to a single user. The gain must be measured against the best of these cases. In addition, the block size formula counts at most 156 positions. See [the limit](15-users-and-traffic.md#limit-in-the-3gpp-block-size-formula).

**What an adaptive waveform influences**

* **Pairing of users.** A waveform with learned values on all positions disturbs the pilots of a user on port 2 or 3. *Rule:* such a waveform is allowed only for a user who is alone on its resource blocks.
* **Separation of ports.** Two ports in one group are separated only if the channel is nearly equal on neighbouring pilots. Fewer or learned pilots weaken this. *Rule:* paired users keep standard pilots until WI-13 shows something better.
* **Interference measurement.** Empty subcarriers show the interference directly. If they carry data, it must be measured in another way.
* **Power.** The standard fixes the power ratio of pilots and data. A learned waveform needs its own rule, and the total power must stay equal in a comparison.
* **Signaling.** The antenna port field of the grant already carries port and group. For one layer with type 1 pilots, 2 of its 8 values are reserved [37]. *Idea, not a 3GPP function:* the waveform index could be linked to this field.

**In the code.** `phy/pusch.py` supports port 0 with 1 to 4 pilot symbols, with and without data between the pilots. Other ports are missing. See [Technical debt](18-technical-debt.md#layer-1-physical-layer).

## Channel coding, soft bits and HARQ

* 5G NR uses LDPC codes for data and polar codes for downlink control information. LDPC has two base graphs, with maximum code block sizes of 8448 and 3840 bits [37].
* Training on bit-wise mutual information allows a learned transmitter and receiver to work with a conventional bit-metric decoder [45]. DeepRx outputs soft bits compatible with 5G channel coding [17].
* Rate matching defines four redundancy versions [37]. A device supports up to 16 downlink HARQ processes per cell, or 32 subject to its capability [38].

HARQ combining adds soft bits from several transmissions. It still works when the waveform changes between them, but only if the soft bits are correctly scaled.

> **Project rule.** Channel coding stays unchanged. Soft-bit calibration is tested, and results are reported for the first transmission and after HARQ combining.

## Processing time

Under device processing capability 1 with 30 kHz spacing, the specified times are:

| Quantity | Value [38] | Approximate time |
|---|---|---|
| N1, downlink data to HARQ feedback, front-loaded DM-RS | 10 symbols | 0.36 ms |
| N1, with additional DM-RS | 13 symbols | 0.46 ms |
| N2, uplink grant to uplink data | 12 symbols | 0.43 ms |

These values cover *all* device processing, so the neural network can use only a part. The real-time neural receiver in [19] needed almost 1 ms on a data center GPU, which would not fit this device budget. Base station timing depends on the implementation.

> **Project rule.** The transmitter should be a stored table or a very small network chosen by context. Latency is reported as the worst case, not only the average. Reduced-precision (fixed-point or 8-bit) models are tested as well.

## Control channels, multiplexing and fallback

* **Initial access.** Synchronization signals, broadcast, random access and control channels stay conventional. A device must connect before a waveform context can be agreed.
* **Signaling.** The waveform index needs a defined place in control signaling and a defined time when it takes effect. If one end misses it, decoding fails.
* **Coexistence.** Users with standard and learned waveforms share a slot. Keeping the same subcarrier spacing, symbol timing and FFT preserves orthogonality between them in frequency.
* **Fallback.** Repeated CRC failures or a large context mismatch trigger a return to standard OFDM.
* **Device capability.** A device must report which waveforms it supports.

**Diagram 17: how both ends agree on a waveform.** Uplink example.

![how both ends agree on a waveform](diagrams/17-how-both-ends-agree-on-a-waveform.png)

**Diagram 18: fallback behaviour.**

![fallback behaviour](diagrams/18-fallback-behaviour.png)

## Recommended starting point

Start with the **uplink shared channel (PUSCH)**, one layer and 30 kHz spacing:

* The neural receiver then runs in the base station, where more computing power is available.
* The device transmitter can stay simple, using a stored table chosen by context.
* CP-OFDM and DFT-s-OFDM are both available as standard baselines [22].
* Most of the neural receiver work above is also on the uplink [18], [20], [21].

---

[← AI/ML in Layer 1](03-ai-in-layer-1.md) · [Contents](../README.md#contents) · [Radio channels: PUSCH, PUCCH, PRACH and others →](05-radio-channels.md)
