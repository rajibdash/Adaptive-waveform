[← The Layer 1 chain and frame](04-layer-1-chain.md) · [Contents](../README.md#contents) · [Link adaptation, link budget and capacity →](06-link-and-capacity.md)

# 5. Radio channels: PUSCH, PUCCH, PRACH and others

**Author**: Rajib Dash · Step 5 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** What happens to each uplink and downlink channel, and to L2.

**On this page**

* [Channel impacts](#channel-impacts)
* [L1 and L2 impact summary](#l1-and-l2-impact-summary)

## Channel impacts

"Channel" has two meanings here: the **5G channels** that carry data and control, and the **radio channel** between the antennas. Both are listed completely.

### Uplink channels: PUSCH, PUCCH and PRACH

**Diagram 7: which uplink channel may use the adaptive waveform.**

![which uplink channel may use the adaptive waveform](diagrams/07-which-uplink-channel-may-use-the-adaptive-wavefo.png)

| | PUSCH | PUCCH | PRACH |
|---|---|---|---|
| Carries | User data, and control bits if both fall together | HARQ feedback, scheduling requests, channel reports | Preamble for first access, handover and recovery |
| Impact | **High** | **None on the waveform**, medium on planning | **None on the waveform**, low on planning |
| May use a learned waveform | Yes | No | No |
| Reason | Large blocks, protected by LDPC and HARQ | Very few bits without retransmission. An error disturbs the whole link | Sent before both ends have agreed on anything |

#### PUSCH

* **Modulation:** High. *What changes:* The neural encoder replaces QAM mapping.
* **DM-RS:** High. *What changes:* From 2 symbols towards fewer or none, step by step.
* **PT-RS:** Medium. *What changes:* Must stay if phase noise is significant and DM-RS is reduced.
* **Coding and HARQ:** Low. *What changes:* LDPC is unchanged. All copies of a block use the same waveform.
* **Control bits on PUSCH:** High. *What changes:* Their positions depend on DM-RS. They stay on standard symbols, outside the learned part.
* **Resource allocation:** Medium. *What changes:* The encoder must work for any number of resource blocks and for fewer than 14 symbols.
* **Frequency hopping:** Medium. *What changes:* The channel is new after the hop, so each part needs its own reference.
* **Repetition:** Medium. *What changes:* Same waveform in all repetitions.
* **Msg3 (first message after PRACH):** None. *What changes:* Always standard, because the feature is not configured yet.
* **Configured grant:** Medium. *What changes:* No grant means no index, so the waveform is fixed at activation.
* **Power control:** Medium. *What changes:* Another power reduction and required SINR for each waveform.

#### PUCCH

| Format [36] | Symbols | Bits | Waveform |
|---|---|---|---|
| 0 | 1 to 2 | Up to 2 | Standard |
| 1 | 4 to 14 | Up to 2 | Standard |
| 2 | 1 to 2 | More than 2 | Standard |
| 3 and 4 | 4 to 14 | More than 2 | Standard |

The waveform stays the same, but there are indirect effects:

* **Shared slot.** PUCCH uses resource blocks next to PUSCH. A learned PUSCH must not leak more power into them than a standard one. This is tested in WI-5.
* **Collision with PUSCH.** If both fall together, control bits usually move to PUSCH. The learned grid must keep standard places for them.
* **New reports.** Context reports from the device, needed in the downlink phase, would make PUCCH larger.
* **Few uplink slots.** With 7D1S2U, feedback for the downlink slots is concentrated in 2 uplink slots, which reduces the room for PUSCH.
* **Downlink phase.** Neural decoding in the device needs more time before the HARQ feedback on PUCCH.

#### PRACH

PRACH sends a fixed sequence of 839 values in long formats or 139 values in the usual short formats [36]. The base station searches for it without knowing the device, so any change would break access for all devices.

* **First access.** PRACH, Msg3 and all messages up to the RRC configuration use the standard.
* **Recovery.** After a lost connection or failed beam, PRACH starts the link again. The adaptive waveform stays off until the link is confirmed.
* **Handover.** Access to the new cell normally starts with PRACH. See [Mobility and handover](08-signaling-and-handover.md#mobility-and-handover).
* **Neighbouring PUSCH.** Leakage from a learned PUSCH next to PRACH could cause missed or false preambles. The test is the same as for PUCCH.
* **Timing.** PRACH gives the first timing correction. Learned waveforms without CP need more accurate timing than PRACH alone provides.

### Downlink channels and all signals

* **PDSCH, downlink data:** High, later phase. *Rule:* Same changes as PUSCH, but the neural decoder runs in the device.
* **PDCCH, downlink control:** Low. *Rule:* Standard waveform. The grant gets a waveform index of 1 to 2 bits.
* **PBCH and synchronization signals (SSB):** None. *Rule:* Needed before access.
* **SRS:** Medium. *Rule:* Standard signal, also used to measure the context.
* **CSI-RS:** Low. *Rule:* Standard signal, used for the downlink context.
* **DM-RS and PT-RS:** High and medium. *Rule:* See PUSCH.

* **Transport channel UL-SCH (uplink data), later DL-SCH:** Same coding. The waveform is stored with each HARQ process
* **Random access, broadcast and paging channels:** None
* **Logical channels for signaling (CCCH, DCCH):** Prefer standard OFDM, because signaling must arrive
* **Logical channel for user data (DTCH):** May use the adaptive waveform

### Radio channel effects

| Effect | What it does to the signal | What the adaptive waveform can do | In the simulation |
|---|---|---|---|
| Path loss | Weak signal at a distance | Lower PAPR allows more power | In the link budget |
| Shadowing | Slow changes behind buildings | Choose again when the SINR changes | In the link budget, as a margin |
| Multipath fading | Some subcarriers are weak | Spread each bit over frequency | Yes, five profiles |
| Delay longer than the CP | Symbols overlap | Longer CP or a robust decoder | Yes |
| Doppler | Subcarriers disturb each other, the channel changes within a slot | More pilots, spreading over time | Yes, up to 100 m/s |
| Direct path | Little fading, constant frequency shift | Fewer pilots are enough | Yes, TDL-D and TDL-E |
| Sudden blockage | Signal drops within a few slots | Nothing in the waveform. Fast fallback is needed | Yes |
| Thermal noise | Random disturbance | Robust constellation, low code rate | Yes |
| Interference from other cells | Changes with load and scheduling | Decoder trained with interference | One cell |
| Interference from own users (MU-MIMO) | Users disturb each other | Orthogonal pilots, joint decoding | No, WI-13 |
| Frequency offset and phase noise | Rotation of all symbols | Keep some reference signals | Yes |
| Amplifier distortion | Errors in and outside the band | Low PAPR by training | Yes, simple model |
| Angles and polarization | Decide beams and layers | Context for each beam | No, needs spatial channels |
| Changing environment | Paths appear and disappear | Context that forgets old values | Only as blockage |

## L1 and L2 impact summary

This is the complete list of L1 and L2 parts and what the adaptive waveform changes in each. **High** means new design work, **medium** means an extension, **low** means a check or a parameter, and **none** means it stays as it is.

**Diagram 6: L2 and L1 in the uplink base station.** Orange parts are new or strongly changed, green parts carry measurements, blue parts stay or change little.

![L2 and L1 in the uplink base station](diagrams/06-l2-and-l1-in-the-uplink-base-station.png)

**L1 by physical channel and signal**

* **PUSCH, uplink data:** High. *What changes:* First target. Learned symbols, fewer pilots, neural decoder.
* **PDSCH, downlink data:** High, later. *What changes:* Same changes, but the neural decoder runs in the device.
* **PUCCH, uplink control:** None. *What changes:* Stays standard, because it carries HARQ feedback and must be reliable.
* **PDCCH, downlink control:** Low. *What changes:* Stays standard, with 1 to 2 more bits in the grant.
* **PRACH, random access:** None. *What changes:* Used before any waveform is agreed.
* **SSB with broadcast channel:** None. *What changes:* Needed for initial access.
* **DM-RS:** High. *What changes:* Fewer, superimposed or no pilots, changed step by step.
* **PT-RS:** Medium. *What changes:* Must stay if DM-RS is reduced and phase noise is significant.
* **SRS:** Medium. *What changes:* Kept, and used additionally for delay, Doppler and SINR context.
* **CSI-RS:** Low. *What changes:* Kept for the downlink phase.

**L1 by function**

| Function | Impact | What changes | Details |
|---|---|---|---|
| Transport block CRC, LDPC, rate matching | None | Unchanged | [Coding](04-layer-1-chain.md#channel-coding-soft-bits-and-harq) |
| Scrambling | Low | Kept before the encoder, so coded bits stay random | [L1 chain](04-layer-1-chain.md#what-changes-in-the-l1-chain) |
| Modulation mapping | High | Replaced by the neural encoder | [Autoencoder](03-ai-in-layer-1.md#neural-autoencoder-encoder-and-decoder) |
| Layer mapping and precoding | Medium | Unchanged method. Spreading stays inside one precoding group | [Beamforming](07-antennas.md#impact-on-l1-beamforming) |
| Transform precoding | Medium | One of the waveform choices | [3GPP starting point](08-signaling-and-handover.md#a-useful-starting-point-5g-can-already-switch-uplink-waveforms) |
| Resource mapping | High | Variable grid with masks for pilots and control bits | [Procedures](08-signaling-and-handover.md#physical-layer-procedures-and-the-neural-code) |
| OFDM modulation and CP | Low | Unchanged. CP length only as a later option | [Numerology](04-layer-1-chain.md#numerology-and-timing) |
| Power amplifier and RF limits | High | New EVM and power reduction values must be measured | [RF](07-antennas.md#synchronization-and-rf-impairments), [link budget](06-link-and-capacity.md#link-budget) |
| Synchronization and timing advance | Medium | Fewer pilots for tracking, less CP margin | [RF](07-antennas.md#synchronization-and-rf-impairments) |
| Channel estimation, equalization, demapping | High | Replaced by the neural decoder | [Neural receivers](02-concept-and-research.md#neural-receiver-progress) |
| Interference rejection | High | Must handle standard and learned interference | [MU-MIMO](07-antennas.md#mu-mimo-configuration) |
| HARQ soft combining | Medium | Method unchanged, soft bits must be calibrated | [Coding](04-layer-1-chain.md#channel-coding-soft-bits-and-harq) |
| Uplink power control and headroom | Medium | Required SINR and power reduction for each waveform | [Link budget](06-link-and-capacity.md#link-budget) |
| Link and beam recovery | Medium | Return to standard OFDM, then measure again | [Procedures](08-signaling-and-handover.md#physical-layer-procedures-and-the-neural-code) |
| Processing time and memory | High | Neural decoding for each slot, and a full slot must be stored first | [Timing](09-scheduler-and-interfaces.md#k2-tti-and-timing) |

**L2 by function**

| Function | Impact | What changes | Details |
|---|---|---|---|
| Scheduler | High | Chooses waveform, MCS, resources and K2 together, within the decoder capacity | [Scheduler](09-scheduler-and-interfaces.md#scheduler-view) |
| Waveform control agent | New | Learns which waveform suits which link | [Agent](10-agent-and-mlops.md#waveform-control-agent) |
| Link adaptation | High | Tables and offsets for each waveform | [Link adaptation](06-link-and-capacity.md#link-adaptation) |
| Transport block size | Medium | Uses the real pilot overhead | [Link adaptation](06-link-and-capacity.md#link-adaptation) |
| HARQ processes | High | Store waveform index and pair ID. Longer decoding uses more processes in parallel | [L2](09-scheduler-and-interfaces.md#impact-on-l2) |
| Code block group retransmission | Medium | Only failed parts are sent again. The waveform must stay the same, and spreading should not mix different groups | [L2](09-scheduler-and-interfaces.md#impact-on-l2) |
| MAC control elements | Medium | New activation command for the waveform list | [Signaling](08-signaling-and-handover.md#signaling-from-l3-to-l2-to-l1) |
| Power headroom report | Medium | A value for each active waveform | [Link budget](06-link-and-capacity.md#link-budget) |
| Buffer status report | Low | Format unchanged, used to decide whether a learned waveform is worthwhile | [Scheduler](09-scheduler-and-interfaces.md#scheduler-view) |
| Logical channel priority | Low | Urgent or control traffic can be limited to standard OFDM | [Agent](10-agent-and-mlops.md#waveform-control-agent) |
| Configured grant | Medium | Fixed robust waveform until reactivation | [Procedures](08-signaling-and-handover.md#physical-layer-procedures-and-the-neural-code) |
| Carrier aggregation | Medium | Each carrier has its own context, waveform and HARQ state, but device power and decoder capacity are shared | [Scheduler](09-scheduler-and-interfaces.md#scheduler-view) |
| Bandwidth part switch | Medium | The waveform index is valid for one bandwidth part | [Procedures](08-signaling-and-handover.md#physical-layer-procedures-and-the-neural-code) |
| Discontinuous reception | Low | Context is outdated after a long sleep | [L2](09-scheduler-and-interfaces.md#impact-on-l2) |
| Random access | None | Standard OFDM | [Procedures](08-signaling-and-handover.md#physical-layer-procedures-and-the-neural-code) |
| RLC | Low | Format unchanged. Block sizes change after a waveform switch, so more segmentation is possible. More residual errors cause RLC retransmissions | [L2](09-scheduler-and-interfaces.md#impact-on-l2) |
| PDCP | None | Unchanged. Reordering delay should be watched | [L2](09-scheduler-and-interfaces.md#impact-on-l2) |

Interfaces between these parts, and towards other units, are listed in [Impact on interfaces](09-scheduler-and-interfaces.md#impact-on-interfaces).

---

[← The Layer 1 chain and frame](04-layer-1-chain.md) · [Contents](../README.md#contents) · [Link adaptation, link budget and capacity →](06-link-and-capacity.md)
