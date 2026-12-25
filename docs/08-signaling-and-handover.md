[← Antennas, beamforming and MU-MIMO](07-antennas.md) · [Contents](../README.md#contents) · [Scheduler, K2 and interfaces →](09-scheduler-and-interfaces.md)

# 8. Signaling, trigger and handover

**Author**: Rajib Dash · Step 8 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** How L3, L2 and L1 switch the feature on, select a waveform and handle a change of cell.

**On this page**

* [A useful starting point: 5G can already switch uplink waveforms](#a-useful-starting-point-5g-can-already-switch-uplink-waveforms)
* [Signaling from L3 to L2 to L1](#signaling-from-l3-to-l2-to-l1)
* [How the feature is triggered](#how-the-feature-is-triggered)
* [Mobility and handover](#mobility-and-handover)
* [Physical layer procedures and the neural code](#physical-layer-procedures-and-the-neural-code)

This section follows the 3GPP specifications and shows what an adaptive waveform changes in L3, L2 and L1. The existing behaviour is taken from Release 18. Everything marked **Proposal** is this project's idea and is not part of 3GPP.

## A useful starting point: 5G can already switch uplink waveforms

Release 18 already supports three steps that this project can build on:

* **Switching per grant.** RRC can add a one-bit transform precoder indicator to the uplink grant. It selects DFT-s-OFDM or CP-OFDM for that transmission [37], [53].
* **Power information for the other waveform.** A device can report its maximum power for an assumed transmission with the waveform it is *not* using [51]. The base station can then judge whether a switch would help.
* **Separate MCS tables.** RRC has a separate MCS table setting for transmissions with transform precoding [53].

> **Proposal.** Extend this mechanism from one bit (two standard waveforms) to a small waveform index that also covers learned waveforms.

## Signaling from L3 to L2 to L1

5G uses three levels, from slow and detailed to fast and small. The adaptive waveform should follow the same pattern, which is already used for beam indication: RRC configures many options, a MAC control element (MAC CE) activates a few, and DCI selects one.

| Level | Carried by | Speed | Existing role | Proposal for the adaptive waveform |
|---|---|---|---|---|
| L3 | RRC message | Slow | Configures PUSCH, SRS, MCS tables and power control [53] | List of allowed waveforms, encoder and decoder pair IDs, pilot patterns, fallback conditions |
| L2 | MAC CE | Medium | Activates beam states, reports power headroom [52] | Activates a short list of waveforms, for example 4 of 16 |
| L1 | DCI in PDCCH | Every grant | MCS, resources, K2, HARQ process, transform precoder indicator [37] | Waveform index of 1 to 2 bits, pointing into the active list |
| L1 | SRS and UCI | Periodic or on request | Channel sounding and channel reports | Source of the context |

**Diagram 19: signaling from L3 to L2 to L1.**

![signaling from L3 to L2 to L1](diagrams/19-signaling-from-l3-to-l2-to-l1.png)

**Points that need care**

* **Activation time.** Many MAC CE commands take effect 3 ms after the slot that carries the HARQ-ACK. At 30 kHz spacing that is 6 slots, plus one. Waveform activation should follow the same rule, so both ends switch in the same slot.
* **During RRC reconfiguration** the two ends may briefly hold different lists. Only standard OFDM is used until the device confirms.
* **Model files are not sent in DCI, MAC CE or normal RRC signaling.** They are delivered beforehand. Signaling only refers to them by ID.
* **Inside the base station**, the interface between L2 and L1 is not specified by 3GPP. The Small Cell Forum FAPI is a common choice. The new fields are listed in [Impact on interfaces](09-scheduler-and-interfaces.md#impact-on-interfaces).

## How the feature is triggered

**Short answer.** The **base station always triggers** the feature. RRC prepares it, a MAC CE switches it on, and each uplink grant uses it. Standard OFDM is the default, and any doubt leads back to it. The steps for learned waveforms are proposals of this project, not 3GPP procedures.

**Diagram 20: states of the feature for one device.**

![states of the feature for one device](diagrams/20-states-of-the-feature-for-one-device.png)

**What triggers each step**

| Step | Trigger | Checked by | Sent by | Time scale |
|---|---|---|---|---|
| **1. Configure** | Device reports the capability, and both ends hold the same released model pair | RRC (L3) | RRC reconfiguration | Connection setup or handover |
| **2. Activate** | All start conditions below are met | MAC scheduler (L2) | MAC CE | 100 ms to seconds |
| **3. Use** | New data in the uplink buffer, and the agent chooses a waveform | Control agent (L2) | Waveform index in the DCI | Each new block. A new choice at most every 20 ms |
| **4. Suspend** | A safety rule applies | Control agent (L2) | Index of the standard waveform in the next grant. No extra message | Next grant |
| **5. Deactivate** | No net gain over a longer time, or suspended too long | MAC scheduler (L2) | MAC CE | Seconds |
| **6. Release** | Model withdrawn, or handover to a cell without support | RRC (L3), MLOps | RRC reconfiguration | Rare |

**Start conditions for activation.** All must be true:

1. The model pair is released for this device type, band and antenna setup.
2. The context is fresh (at most 100 ms old), and the link is inside the trained range: SINR at least −5 dB, Doppler up to 1200 Hz, delay spread up to 330 ns.
3. The device has enough data to send. For a few small packets, the gain does not pay for the signaling.
4. The neural decoder has free capacity, and K2 leaves enough time for the encoder.
5. A net gain is expected after all overhead, from tests or earlier results. See [Capacity trade-off](06-link-and-capacity.md#capacity-trade-off).

**Which event starts a check?**

* **New SRS measurement shows a changed delay spread, Doppler or SINR:** The agent uses the new context at its next choice
* **Power headroom report shows little power left:** DFT-s-OFDM becomes more attractive
* **Buffer status report shows much data:** Check whether to activate
* **[Cell load](06-link-and-capacity.md#cell-load) becomes high:** Activate first for the users with the largest net gain
* **Four failed blocks in a row:** Suspend for 200 ms
* **SINR below −5 dB:** Suspend, use the [robust waveform](06-link-and-capacity.md#poor-channel-conditions) until the SINR is −3 dB
* **Urgent data:** Standard OFDM for this block only
* **Handover, new beam configuration or lost connection:** Standard OFDM until the configuration and the context are confirmed again
* **Monitoring detects model drift:** Deactivate for all affected devices, see [MLOps](10-agent-and-mlops.md#how-mlops-influences-l1)

**Points that need care**

* **First use.** The real gain on a link is unknown until the waveform has been tried. The agent therefore tries unknown waveforms, but only after all safety rules are passed.
* **No rapid switching.** The 20 ms hold time and the 2 dB SINR hysteresis prevent constant changes. Activation needs its own, longer waiting time, which is still open.
* **Both ends must agree.** Until the activation time of the MAC CE has passed, only standard OFDM is used. A lost MAC CE is detected by the missing HARQ-ACK.
* **Suspending is safe without a message.** The next grant simply names the standard waveform, which every device can always use.
* **Device view.** The device does not start the feature by itself. It reports capability, power headroom and buffer status. Devices can already send assistance information, for example about overheating or power saving preferences [53]. A request to stop the feature would be a natural extension.

**Status.** Steps 3 and 4 exist in the control agent, with tests. For handover, beam and drift events, the agent has one common rule: standard OFDM until the link is confirmed. The units that would report these events do not exist yet. Configuration, activation, deactivation and release belong to WI-7, and model withdrawal to WI-12.

## Mobility and handover

**Short answer.** Mobility affects the feature in two ways. *Inside a cell*, speed changes the best waveform. *Between cells*, the feature is switched off for the change and starts again when the new link is confirmed. A handover must never depend on a learned waveform.

**Diagram 21: handover with the adaptive waveform.**

![handover with the adaptive waveform](diagrams/21-handover-with-the-adaptive-waveform.png)

The handover request over Xn exists today [61]. The waveform fields in it are a proposal.

| Item | At the handover | Reason |
|---|---|---|
| Device capability | Kept | It belongs to the device |
| Model pair | Kept only if the new cell has the same version | Both ends must match |
| Context: SINR, multipath profile | **Deleted** | The path to the new cell is different |
| Context: speed | May be used as a first guess | The device keeps its speed, but the direction to the cell changes |
| Learned values of the agent | Not transferred at first | The new cell has other conditions |
| Open HARQ processes | Ended by the MAC reset | Old and new waveforms are never combined |

* **Normal handover:** As in the diagram
* **Conditional handover: the device decides when a prepared condition is met:** Each prepared cell needs its own waveform list. The old cell learns of the change late
* **DAPS: old and new cell are active together for a short time:** Standard OFDM on both, because power and processing are shared
* **LTM: fast cell change by lower layers, with prepared cells:** Best case. Models for prepared cells can be loaded in advance
* **Beam change in the same cell:** The list stays, but the context is measured again

**How often does this matter?** With a range of 300 m per cell, a device crosses 600 m in 200 s at 3 m/s, 20 s at 30 m/s and 6 s at 100 m/s. If the restart takes 100 ms, an example value, the feature is off for about 2% of the time at 100 m/s. A slow restart would remove much of the gain exactly for the fast users who need it most.

**Measurements for handover are not affected.** They use synchronization signals or CSI-RS, not PUSCH.

> **Project rules for handover**
> * The adaptive waveform stops *before* the handover command is sent.
> * It starts again only after a confirmed configuration, a matching model pair and a fresh context.
> * Failed or repeated handovers lead to standard OFDM, never to a guess.

**Status.** The agent has the rule and a test: it uses standard OFDM while the link is not confirmed. The handover itself is not simulated and belongs to WI-7.

## Physical layer procedures and the neural code

The first two columns follow the specifications. The third says what it means for the encoder and decoder code. File names refer to [Project structure](14-project-structure.md#project-structure).

| Procedure and clause | Influence of the adaptive waveform | What the neural code must do |
|---|---|---|
| Cell search, TS 38.213 clause 4.1 [51] | None. Synchronization signals stay standard | Nothing. Never apply the encoder to these signals |
| Uplink timing, clause 4.2 | Timing error uses part of the CP, critical if the CP is shortened | Train with timing error (`impairments.py`) |
| Radio link monitoring, clause 5 | Based on configured reference signals, not on data. A failing waveform is *not* detected here | Own monitoring from CRC results (`mlops/monitor.py`) |
| Link recovery after beam failure, clause 6 | A new beam changes the context | Return to standard OFDM, then measure the context again |
| Uplink power control, clause 7.1 | The power formula does not know the waveform's required SINR | Provide the required SINR per waveform to the scheduler |
| Power headroom report, clause 7.7 | Headroom depends on the power reduction of the waveform | Provide the measured power reduction per waveform |
| Random access, clause 8 | None. No context exists yet | Standard OFDM only, including the first uplink messages |
| HARQ feedback and UCI on PUSCH, clause 9 | Control bits can be sent inside the data channel, and need high reliability | Keep these positions on standard QPSK with known pilots. The encoder skips them |
| Control channel, clause 10 | DCI needs room for the waveform index | Read the index before selecting the encoder table |
| Slot format, clause 11 | Not every slot has 14 uplink symbols | Support shorter grids by masking, without retraining |
| Bandwidth part, clause 12 | Bandwidth and subcarrier spacing can change | Networks must accept a variable number of subcarriers. The waveform index is valid for one bandwidth part |
| Configured grant, clause 19.1 and TS 38.214 clause 6.1 [38] | No DCI for each transmission, so no waveform index | Fix the waveform at activation, and prefer a robust one |
| MCS and transport block size, TS 38.214 clause 6.1.4 | Pilot overhead enters the size calculation | Report the real number of data positions |
| Resource allocation, clause 6.1.2 | The allocation size changes per grant | Same model for 1 to 51 resource blocks |
| SRS and DM-RS, clause 6.2 | SRS supplies the context, and DM-RS may be reduced | Pilot mask is an input of the decoder |
| Frequency hopping, clause 6.3 | The channel is different after a hop | Do not spread symbols across a hop. The decoder treats each hop as a separate block |
| Repetition and data over several slots, clause 6.1 | Slots are combined at the soft-bit level | Same waveform in all repetitions, with calibrated soft bits |
| Preparation time, clause 6.4 | The encoder must fit in the existing time | Lookup table first, worst-case time tested in C++ |
| CSI reporting, clause 5.2 | Only for the downlink phase | Later work |
| Measurements, TS 38.215 [54] | RSRP and SINR use reference signals, so they stay valid | Use them as inputs, not the decoder's own confidence |

**Main lesson for the code.** The neural networks must work on a *grid with a mask*: a variable number of subcarriers and symbols, and marked positions for pilots, control bits and unused elements. A network fixed to 612 × 14 would fail in real scheduling.

---

[← Antennas, beamforming and MU-MIMO](07-antennas.md) · [Contents](../README.md#contents) · [Scheduler, K2 and interfaces →](09-scheduler-and-interfaces.md)
