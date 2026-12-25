[← Signaling, trigger and handover](08-signaling-and-handover.md) · [Contents](../README.md#contents) · [Control agent and model operation →](10-agent-and-mlops.md)

# 9. Scheduler, K2 and interfaces

**Author**: Rajib Dash · Step 9 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** How grant timing, the scheduler and the interfaces between the network parts change.

**On this page**

* [Impact on L2](#impact-on-l2)
* [Impact on interfaces](#impact-on-interfaces)
* [K2, TTI and timing](#k2-tti-and-timing)
* [Scheduler view](#scheduler-view)
* [Specification map](#specification-map)

## Impact on L2

* **Scheduler:** High. *Change needed:* Chooses waveform, MCS, resources and K2 together. See [Scheduler view](#scheduler-view).
* **HARQ entity:** High. *Change needed:* Stores the waveform index and pair ID for each HARQ process. Retransmissions keep both.
* **MAC CE:** Medium. *Change needed:* New command to activate the waveform list.
* **Power headroom report:** Medium. *Change needed:* One value for each active waveform, or a table known to both ends.
* **Transport block size and multiplexing:** Medium. *Change needed:* Must use the pilot overhead of the selected waveform. A mismatch causes decoding failure.
* **Configured grants:** Medium. *Change needed:* Store a fixed waveform. Change it only by reactivation.
* **Discontinuous reception:** Low to medium. *Change needed:* After a long sleep the context is outdated, so restart with standard OFDM.
* **Buffer status report:** Low. *Change needed:* Format unchanged. Large buffers justify the effort of a learned waveform, very small ones do not.
* **Random access:** None. *Change needed:* Standard OFDM.
* **RLC:** Low. *Change needed:* Format unchanged. More residual errors during a bad switch would cause retransmissions here.
* **PDCP:** None. *Change needed:* Below its scope. Delay variation should be watched.

## Impact on interfaces

The adaptive waveform is created in L1, but its configuration, results and models cross many interfaces.

**Diagram 22: interfaces and their impact.** Orange boxes handle new information. Blue boxes are not affected.

![interfaces and their impact](diagrams/22-interfaces-and-their-impact.png)

| Interface | Connects | Impact | What must be added or checked (**Proposal**) |
|---|---|---|---|
| Uu | Device and base station | High | Capability, waveform list, activation, index in the grant. See [Signaling](08-signaling-and-handover.md#signaling-from-l3-to-l2-to-l1) |
| Open fronthaul | Radio unit and DU | High | Depends on pilots and constellation. See below |
| L1 to L2, such as FAPI | High PHY and MAC | High | New fields for each transmission. See below |
| Accelerator interface | High PHY and accelerator | High | Load a model pair, run it with a deadline, report missed deadlines |
| F1-C | DU and CU | Medium | The CU hosts RRC, and the DU hosts RLC, MAC and PHY [56]. The DU must tell the CU which waveforms it supports, and the CU builds the RRC message. UE context setup and modification [57] are the natural place |
| F1-U | DU and CU | None | User data format unchanged |
| E1 | Control and user parts of the CU | None | Not aware of the waveform |
| Xn | Neighbouring base stations | Medium | Waveform configuration during handover, optional interference information. See below |
| NG | Base station and core network | Low | Stored device capability grows. No new procedure expected |
| E2 | Near-RT RIC and base station | Medium | Reports per waveform, and policies for the control agent |
| A1 | Non-RT RIC and near-RT RIC | Low | Policies such as allowed waveforms for each cell |
| O1 | Management and base station | Medium | Model pair delivery, versions, counters and alarms |

**Open fronthaul (split 7.2x).** In this split the radio unit removes the CP, performs the FFT and combines beams. The DU receives frequency-domain streams.

* **Uplink data:** The neural decoder sees beams, not all antennas. *Rule:* Train with the same beam combining as in operation.
* **Beams calculated from DM-RS:** A newer O-RAN uplink method lets the radio unit estimate channels and calculate beams from DM-RS [58]. **Without DM-RS it cannot work**. *Rule:* Keep at least sparse DM-RS for such radio units, or use SRS-based beams.
* **Compression of uplink samples:** Adds distortion that is not present in training. *Rule:* Include it in the impairments.
* **Compression of downlink symbols:** Methods that send constellation points instead of samples assume standard QAM. To be checked in the O-RAN specification. *Rule:* Use normal sample compression for learned constellations.
* **CP removal:** Done in the radio unit, so the DU never sees the CP. *Rule:* A decoder that uses the CP, or a waveform without CP, needs a different radio unit.
* **Mixed radio units:** Different vendors have different filters and amplifiers. *Rule:* Validate each model pair for each radio unit type.

**L1 to L2 interface.** Existing message names are taken from a public description of a FAPI implementation [59].

| Existing message | Direction | Addition |
|---|---|---|
| Configuration | L2 to L1 | Model pair list, waveform list |
| UL_TTI.request | L2 to L1 | Waveform index, pair ID, pilot mask, positions of control bits |
| CRC.indication | L1 to L2 | Link quality from soft bits, and a flag that shows whether the neural or the conventional receiver was used |
| SRS.indication | L1 to L2 | Delay spread, Doppler spread and SINR with a time stamp |
| Error or slot response | L1 to L2 | Decoder overload and missed deadline |

These fields feed the control agent directly: its observation, decision and result use the same values.

**Xn and handover**

* The new cell may not support the waveform or may have another pair version. The device uses standard OFDM for the handover, and adaptive waveforms start again after a new RRC configuration.
* The learned values of the control agent are not transferred at first, because the new cell has different conditions.
* Neighbouring cells could exchange which resource blocks use learned waveforms. This is optional and only useful if tests show an effect on interference rejection.

**RIC interfaces.** The near-RT RIC controls the network between 10 ms and 1 s through E2, and A1 carries policies, extra information and models from the non-RT RIC [60]. The control agent decides every 20 to 100 ms, so it could run in either place:

| Location of the agent | Advantage | Disadvantage |
|---|---|---|
| **DU, inside the MAC (chosen)** | Direct access to CRC, HARQ and K2 timing | Sees only its own cells |
| Near-RT RIC, as an application | Sees several cells | Delay through E2, less detailed data |

The safety rules stay in the DU in both cases, so a lost E2 connection cannot stop the fallback.

**Interface rules**

* Every new field is optional. A unit that does not know it uses standard OFDM.
* The same waveform index and pair ID are used on all interfaces.
* The first implementation covers Uu, the L1 to L2 interface and the accelerator, all inside the simulator. The other interfaces are documented only.

## K2, TTI and timing

**Short answer.** Yes, K2 is affected. K2 is the number of slots between the grant and the uplink data, from 0 to 32 [53]. The waveform index travels in the grant, so K2 decides both how much time the encoder has and how old the information behind the choice is.

**The preparation rule.** The first uplink symbol must not start before the preparation time has passed after the grant. Otherwise the device may ignore the grant [38]. At 30 kHz the time is 12 symbols for capability 1 and 5.5 symbols for capability 2.

| K2 | Behaviour today | Impact of the adaptive waveform |
|---|---|---|
| **0, same slot (within one TTI)** | With a one-symbol grant at the slot start, capability 1 leaves about 1 usable symbol. Capability 2 leaves about 7 | Practically only for capability 2. Use standard OFDM or an already loaded table |
| **Normal, 1 to 4 slots** | The default table at 30 kHz uses 1 to 4 slots [38] | Suitable for table-based encoding. K2 = 1 with data from symbol 0 has almost no spare time, and timing advance reduces it further |
| **Large, more than about 8 slots** | Used for power saving or special slot patterns. RRC can also set a minimum K2 [53] | Plenty of time for a neural encoder, but MCS and waveform decisions are older |

**Inside the TTI.** One TTI is one slot of 0.5 ms here. Example with K2 = 1:

| Time | Device | Base station |
|---|---|---|
| Slot n, symbols 0 to 1 | Receives the grant | Sends waveform index, MCS and K2 |
| Slot n, symbols 2 to 13 | Decodes the grant, builds the block, LDPC, **neural encoder**, OFDM modulation | Loads the matching decoder |
| Slot n+1, symbols 0 to 13 | Sends PUSCH | Receives samples and performs the FFT for each symbol |
| Slot n+2 and later | Waits | **Neural decoder**, LDPC decoding, CRC, then a new grant |

* **The waveform never changes inside a TTI.** One transport block uses one waveform.
* **Decoding starts later.** A conventional receiver can start after the first DM-RS. A decoder that uses the whole slot must wait for the last symbol.
* **Processing in parallel** keeps the data rate when decoding takes longer than one slot, but it adds delay. With 16 uplink HARQ processes [38], the complete round trip must stay below 16 slots (8 ms) for continuous transmission to one device. This is the case of an uplink in every slot. With the proposed TDD pattern, the limits in [Frame structure](04-layer-1-chain.md#frame-structure) apply.

**How fast information ages with K2.** The table shows the correlation between the channel at the grant and at the transmission, for a Jakes spectrum at 3.5 GHz and 30 kHz. A value of 1 means unchanged. A value near 0 or below means the instantaneous channel is unknown.

| K2 | 3 m/s | 30 m/s | 100 m/s |
|---|---|---|---|
| 1 | 1.00 | 0.72 | −0.40 |
| 2 | 0.99 | 0.11 | 0.29 |
| 4 | 0.95 | −0.34 | 0.05 |
| 8 | 0.82 | −0.04 | −0.14 |
| 16 | 0.36 | −0.09 | 0.02 |

The real age is longer, because it also includes the time since the last SRS. This supports the project rule: delay and Doppler *statistics* remain valid over a large K2, while instantaneous CSI does not. A waveform chosen from statistics is therefore less sensitive to K2 than the MCS is.

> **Project rules for K2**
> * The waveform index refers to the **PUSCH slot**, not to the slot of the grant. Grants with different K2 may otherwise apply in the wrong order.
> * A model or list change is not applied while grants from the old list are still open.
> * The scheduler adds the encoder preparation time to its minimum K2. The device reports this time as a capability.
> * For large K2, a larger SINR margin is used, and waveforms that tolerate Doppler are preferred.

## Scheduler view

Today the uplink scheduler chooses the users, resource blocks, layers, MCS and K2 for each slot. The adaptive waveform adds one more choice and one new limited resource: **neural decoder capacity**.

**Diagram 23: scheduler decision for one slot.**

![scheduler decision for one slot](diagrams/23-scheduler-decision-for-one-slot.png)

| Scheduler decision | Today | With the adaptive waveform |
|---|---|---|
| User priority | Expected rate compared with the user's past average rate | Same rule, but the expected rate uses the best waveform and MCS pair |
| Resource blocks | Based on buffer, channel and power headroom | A waveform with less power reduction can support more resource blocks at the cell edge |
| MU-MIMO pairing | Users with separable beams | Also the same pilot pattern, and preferably the same waveform |
| K2 | Device timing and slot pattern | Also encoder preparation time and age of the context |
| Retransmission | Flexible MCS and resources | Waveform and pair ID stay fixed |
| Receiver resources | Usually not visible to the scheduler | Limited number of neural decodings per slot |
| Small or urgent data | Short allocations | Standard OFDM, because the gain is small and the delay matters |

**Risks for the scheduler**

* **Search size.** With 4 waveforms, the number of rate calculations grows four times. Choosing the waveform per user every 20 to 100 ms, and only the MCS per slot, avoids this. The interval is a starting value to be tested.
* **Fairness.** Users with old devices cannot use learned waveforms. Their throughput must not fall when others gain.
* **Unused gain.** If the scheduler reserves standard DM-RS overhead, the saved pilots bring no throughput.
* **Overload.** When decoder capacity is exceeded, the scheduler must switch some users to standard OFDM *before* sending the grant. It cannot change the waveform afterwards.

## Specification map

| Specification | Subject | Expected impact |
|---|---|---|
| TS 38.211 [36] | Modulation, DM-RS, resource grid | High: new constellations and pilot patterns |
| TS 38.212 [37] | Coding, DCI and UCI | Medium: coding unchanged, new DCI field |
| TS 38.213 [51] | Control procedures, power, timing | Medium: power headroom, timing, fallback |
| TS 38.214 [38] | Data procedures, MCS, block size, K2 | High: tables, block size and preparation time |
| TS 38.215 [54] | Measurements | Low: new context report |
| TS 38.321 [52] | MAC | Medium: activation command, HARQ information |
| TS 38.331 [53] | RRC | Medium: configuration and capability |
| TS 38.401, TS 38.473 and TS 38.423 [56], [57], [61] | Architecture, F1 and Xn | Medium: waveform support in the device context |
| TS 38.101-1 and TS 38.104 [40], [39] | Radio requirements | High: EVM and power reduction for learned constellations |

Sidelink, positioning, broadcast services, integrated access and backhaul, and satellite links are out of scope.

---

[← Signaling, trigger and handover](08-signaling-and-handover.md) · [Contents](../README.md#contents) · [Control agent and model operation →](10-agent-and-mlops.md)
