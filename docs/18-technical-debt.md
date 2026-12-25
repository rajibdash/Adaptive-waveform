[← Benefits and costs for the operator](17-operator-benefits.md) · [Contents](../README.md#contents) · [References →](references.md)

# 18. Technical debt

**Author**: Rajib Dash · Step 18 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** Everything known to be missing, simplified or unverified, layer by layer, with its priority and the way to close it. 90 items: 3 blockers, 23 high, 55 medium and 9 low. The list was compared with the uplink chapters of the 3GPP specifications.

**On this page**

* [Layer 1: physical layer](#layer-1-physical-layer): 31 items, 1 blocker
* [Layer 2: MAC, RLC and PDCP](#layer-2-mac-rlc-and-pdcp): 22 items
* [Layer 3: RRC and mobility](#layer-3-rrc-and-mobility): 8 items
* [Interfaces between network parts](#interfaces-between-network-parts): 6 items
* [AI/ML and model operation](#aiml-and-model-operation): 10 items, 1 blocker
* [Software, tests and documents](#software-tests-and-documents): 10 items
* [Decisions needed from people](#decisions-needed-from-people): 3 items, 1 blocker
* [Check against the 3GPP specifications](#check-against-the-3gpp-specifications)

**Priorities**

* **Blocker:** the next main result cannot be reached without it.
* **High:** results could be wrong or misleading.
* **Medium:** needed before the system is complete.
* **Low:** useful, but no result depends on it.

## Layer 1: physical layer

### Transmitter in the device

* **L1-01 · Medium.** ACLR is calculated with a simple amplifier model. EVM is not calculated. *Close by:* WI-5.
* **L1-02 · Medium.** Power control and power headroom are not modelled. The agent gets a constant value. *Close by:* WI-7.
* **L1-03 · Medium.** Transmissions of 2 to 7 symbols and stopped transmissions are not simulated. *Close by:* WI-7.
* **L1-04 · Low.** 256QAM, pi/2-BPSK, PT-RS, frequency hopping, repetition and control bits on PUSCH are missing. *Close by:* When an experiment needs them.
* **L1-05 · High.** **Data between pilots.** With CP-OFDM and one user, the standard may send data on the subcarriers between the pilots (one CDM group without data). A learned waveform that fills these positions blocks the pilot ports 2 and 3 of a paired user. *Close by:* Rule for each port setting, WI-5, WI-13.
* **L1-06 · Medium.** Only DM-RS port 0 exists. Ports 1 to 3, two-symbol pilots, configuration type 2 and the enhanced types are missing. *Close by:* WI-13.
* **L1-07 · Medium.** The power ratio between data and pilots is fixed by a table in the standard. No rule exists for learned or superimposed pilots. *Close by:* WI-5.
* **L1-08 · Medium.** Several layers and uplink precoding (codebook or not) are missing. *Close by:* WI-13.
* **L1-09 · Medium.** Resource blocks are always contiguous and fill the band. Scattered allocation is missing. *Close by:* WI-7.
* **L1-10 · Medium.** Repetition over several slots, one block over several slots, and pilots shared between slots (DM-RS bundling) are missing. They are the standard way to improve coverage, so a comparison at the cell edge is incomplete without them. *Close by:* WI-7.

### Receiver in the base station

* **L1-11 · Medium.** The receiver is given the timing and frequency error of each device, as if they had been averaged over many slots. This averaging is not simulated. *Close by:* WI-3, WI-4.
* **L1-12 · High.** The receiver is given the true channel statistics. A real one must estimate them and is a little worse. The size of this loss is unknown. *Close by:* WI-3.
* **L1-13 · Medium.** Without empty subcarriers or pilots, the base station loses its direct measurement of interference. *Close by:* WI-4.
* **L1-14 · Medium.** Interference is treated as noise. Suppressing it with several antennas (IRC) is missing. *Close by:* WI-13.
* **L1-15 · Medium.** Common phase errors within the slot are not tracked with PT-RS or decided data. A better standard receiver would lose less from phase noise. *Close by:* WI-3, WI-4.

### Channel measurement

* **L1-16 · Blocker.** Low Doppler cannot be measured from one SRS: 304 Hz instead of 35 Hz. *Close by:* Correlate SRS of different cycles, WI-7.
* **L1-17 · High.** Averaging over time exists only in a check script. The agent gets single, noisy values. *Close by:* Filter in `context.py`, WI-7.
* **L1-18 · High.** With a strong direct path, Doppler reads 18 to 19 Hz instead of 350 Hz. *Close by:* Separate frequency shift and spread, WI-6.
* **L1-19 · Medium.** The multipath profile is reduced to one number. Power after the CP and the direct path are not reported. *Close by:* WI-6.
* **L1-20 · Medium.** The real SRS sequence and partial-band SRS are not used. *Close by:* WI-7.
* **L1-21 · Low.** SRS frequency hopping and antenna switching change what the context measurement sees. *Close by:* WI-7.

### Radio channel and hardware models

* **L1-22 · High.** One transmit and one receive antenna, no angles. So there are no results for beamforming or MU-MIMO. *Close by:* CDL channels, WI-2, WI-13.
* **L1-23 · High.** One interferer with constant power and the same speed and profile as the wanted user. *Close by:* WI-7.
* **L1-24 · High.** The phase noise model is simple and its strength of 50 Hz is assumed. In the standard link it costs about 2.5 dB (one test case at 15 dB SINR), so this assumption changes every comparison. *Close by:* Measured oscillator data, WI-2.
* **L1-25 · Medium.** The amplifier model has no memory, so ACLR will look too good. *Close by:* WI-5.
* **L1-26 · Medium.** Paths never appear or disappear. Blockage is one fixed ramp. *Close by:* WI-2.
* **L1-27 · Medium.** No comparison with Sionna or with measured channels. *Close by:* WI-2, WI-9.
* **L1-28 · Medium.** The FWA channel is not simulated: static, direct path, high SINR. *Close by:* WI-2.
* **L1-29 · Low.** IQ imbalance and converter quantization are missing. *Close by:* WI-9.
* **L1-30 · Medium.** Each slot is simulated alone. Late paths of one slot do not disturb the next one. *Close by:* WI-7.
* **L1-31 · Medium.** Timing advance is missing. The late arrival of a device is a random value, not the result of a control loop. *Close by:* WI-7.

## Layer 2: MAC, RLC and PDCP

### Link adaptation and HARQ

* **L2-01 · High.** OLLA and MCS selection exist, but the agent does not use them yet. Its hold time of 20 ms is shorter than the settling time of OLLA. *Close by:* WI-7.
* **L2-02 · Medium.** HARQ repeats failed blocks in the link simulation, with one process for each device. Parallel processes, and a waveform stored with each process, are missing. *Close by:* WI-7.
* **L2-03 · High.** The 3GPP block size formula counts at most 156 data positions in a resource block. Removing the last pilot therefore adds no data. *Close by:* Higher code rate or a new formula, WI-5.
* **L2-04 · Medium.** The MCS is chosen from the channel capacity plus the OLLA offset. There is no measured SINR-to-BLER table for each waveform. *Close by:* WI-7.
* **L2-05 · Medium.** Repeating only the failed parts of a block (code block groups) is missing. *Close by:* WI-7.

### Scheduler

* **L2-06 · High.** There is no scheduler. There is no slot clock: K2, TDD pattern, grant, data and the decoding deadline are not simulated slot by slot. *Close by:* WI-7.
* **L2-07 · High.** The agent does not know packet size, service class or deadline, except for one "urgent" mark. *Close by:* WI-7.
* **L2-08 · Medium.** Only one device is handled. Fairness, pairing of users and shared decoder capacity are missing. *Close by:* WI-7, WI-13.
* **L2-09 · Medium.** There is no traffic or cell load model. *Close by:* WI-7.
* **L2-10 · Medium.** Configured grants have no way to change the waveform. *Close by:* WI-7.
* **L2-11 · Medium.** Buffer status and power headroom reports do not reach the agent. *Close by:* WI-7.
* **L2-12 · Medium.** A running uplink can be cancelled for urgent data. The effect on a learned waveform that spreads bits over the slot is not tested. *Close by:* WI-6, WI-7.
* **L2-13 · Medium.** The standard can already switch between CP-OFDM and DFT-s-OFDM with one bit in each grant. This must be part of the baseline and of the agent's choices. *Close by:* WI-7.
* **L2-14 · Medium.** A device can change its bandwidth part. The valid waveforms for each part are not defined. *Close by:* WI-7.

### Control agent

* **L2-22 · Medium.** No rule in the code says which network slice or service class may use a learned waveform, how much it may lose by trying, or how decoder capacity is shared. The design is in [Slices and service classes](15-users-and-traffic.md#slices-and-service-classes). *Close by:* WI-7.
* **L2-15 · High.** The agent has learned only from invented rewards. *Close by:* WI-14.
* **L2-16 · Medium.** Trying waveforms costs real throughput. This cost is not limited. *Close by:* WI-14.
* **L2-17 · Medium.** Learned knowledge is lost at a restart or handover. *Close by:* WI-7, WI-12.
* **L2-18 · Medium.** All limits of the agent are provisional. *Close by:* WI-7.

### Signaling in MAC, and upper L2

* **L2-19 · High.** The MAC CE that activates waveforms has no defined format or activation time. *Close by:* WI-7.
* **L2-20 · Medium.** The effect of changing data rates on RLC retransmissions and PDCP delay is not studied. *Close by:* WI-7.
* **L2-21 · Low.** The behaviour during sleep phases of the device (DRX) is not defined. The context becomes old there. *Close by:* WI-7.

## Layer 3: RRC and mobility

* **L3-01 · High.** The RRC list of waveforms, pilot patterns and model pairs has no exact format. *Close by:* WI-7.
* **L3-02 · High.** The capability report of the device is not defined: waveforms, model versions and preparation time. *Close by:* WI-7.
* **L3-03 · Medium.** Handover is only described. Transfer of the list and restart in the new cell are neither simulated nor tested. *Close by:* WI-7.
* **L3-04 · Medium.** What happens after a lost connection or a failed reconfiguration is described but not simulated. *Close by:* WI-7.
* **L3-05 · Medium.** The first step without AI, a pilot setting by speed through RRC, has not been evaluated for signaling load. *Close by:* WI-7.
* **L3-06 · Low.** Carrier aggregation and dual connectivity are not considered. *Close by:* After WI-7.
* **L3-07 · Medium.** Fast cell change controlled by L1 and L2 (LTM) and handover without random access are not considered. *Close by:* WI-7.
* **L3-08 · Low.** Devices with reduced capability and small data without a full connection are not considered. They are expected to stay on standard OFDM. *Close by:* WI-7.

## Interfaces between network parts

* **IF-01 · High.** L1 to L2: the new fields for waveform index, pair ID and context are listed, but not defined or implemented. *Close by:* WI-7.
* **IF-02 · High.** Open fronthaul: rounding and compression of a learned constellation are not studied. *Close by:* WI-11.
* **IF-03 · Medium.** The grant (DCI) needs up to 2 more bits. The effect on PDCCH capacity and coverage is not calculated. *Close by:* WI-7.
* **IF-04 · Medium.** F1 and Xn: extensions for waveform lists and handover are only named. *Close by:* WI-7.
* **IF-05 · Medium.** E2 and O1: no data model for monitoring and model installation. *Close by:* WI-12.
* **IF-06 · Medium.** All DCI formats in a cell are padded to few common sizes. More bits for the waveform can therefore enlarge other formats as well. *Close by:* WI-7.

## AI/ML and model operation

* **AI-01 · Blocker.** The neural encoder and decoder are trained, but only once, with one random seed and one antenna. The spread between training runs is unknown. *Close by:* WI-4, WI-5, WI-6.
* **AI-02 · High.** The soft bits are honest, but the gain of the learned waveforms disappears at 5 dB SINR with the real code, and all networks fail when the delay spread is assumed far too low. *Close by:* WI-4.
* **AI-03 · High.** Processing time, memory and energy are estimated by hand only. *Close by:* WI-4, WI-11.
* **AI-04 · Medium.** Rounding to 8 bits for real-time use is not studied. *Close by:* WI-11.
* **AI-05 · Medium.** There is no model registry, release check, drift monitor or signed model file. *Close by:* WI-12.
* **AI-06 · Medium.** No test against manipulated signals or wrong training data. *Close by:* WI-12.
* **AI-07 · Medium.** Pairing tests between vendors and conformance tests after a model update are not specified. *Close by:* WI-10, WI-12.
* **AI-08 · High.** A network must work for every number of resource blocks, pilot port, MCS and position of control bits. Training covers only 1 to 8 resource blocks and one pilot port. *Close by:* WI-4.
* **AI-09 · Medium.** Who trains the encoder and who trains the decoder is open, if device and base station come from different vendors. *Close by:* WI-10, WI-12.
* **AI-10 · Medium.** The compute cost of the standard receiver is not measured, so the extra cost of a neural decoder cannot be stated. *Close by:* WI-4, WI-11.

## Software, tests and documents

* **SW-02 · High.** The Docker image has never been built, so the training environment is unproven. *Close by:* Computer with Docker.
* **SW-03 · High.** C++ contains only timing calculations. OFDM, LDPC and inference are missing. *Close by:* WI-11.
* **SW-04 · Medium.** Package versions are lower limits only, so a later installation may behave differently. *Close by:* Lock file.
* **SW-05 · Medium.** `link_budget.yaml` is read without validation. *Close by:* Add to `config.py`.
* **SW-06 · Medium.** Some scripts contain settings as constants, against the project rule. *Close by:* Move to `configs/`.
* **SW-07 · Medium.** Results use one random seed and have no confidence interval. *Close by:* WI-3.
* **SW-08 · Low.** No automatic style and type checks. C++ test coverage is not measured. *Close by:* Add to the workflow.
* **SW-09 · Low.** 3GPP documents of different versions are mixed. Most papers were read only as abstracts. *Close by:* WI-1.
* **SW-10 · Medium.** Independent check of the link with another simulator, for example Sionna, is missing. The present checks use theory and 3GPP limits. *Close by:* WI-3.
* **SW-11 · Low.** The link simulation runs on one processor core and needs minutes for each setting. *Close by:* WI-4.

## Decisions needed from people

* **DE-02 · Blocker.** GPU for training, and radio hardware for tests. *Close by:* Project owner.
* **DE-03 · High.** TDD pattern, KPI targets and antenna stages B to E. *Close by:* Project owner.
* **DE-04 · Medium.** Cell load levels and the traffic mix. *Close by:* Project owner.

## Check against the 3GPP specifications

To find forgotten items, the uplink chapters of the specifications were compared with the code. This shows what is covered and what is not.

**TS 38.211, signals and modulation [36]**

* *Built and tested:* scrambling, QAM, transform precoding, frequency-first mapping, DM-RS for port 0, OFDM with the standard CP.
* *Simplified:* SRS, which is a known QPSK comb and not the sequence of the standard.
* *Missing:* layers and precoding, other DM-RS ports and types, PT-RS, π/2-BPSK.
* *Left out on purpose:* PUCCH and PRACH. They keep the standard waveform.

**TS 38.212, coding [37]**

* *Built and tested:* CRC, segmentation, LDPC, rate matching, HARQ versions.
* *Missing:* control bits on PUSCH, and the DCI fields as real bits.

**TS 38.213, control procedures [51]**

* *Missing:* power control, power headroom, timing advance, uplink cancellation, bandwidth parts. The agent only gets example values.

**TS 38.214, data procedures [38]**

* *Built and tested:* MCS tables, block sizes, power ratio of data and pilots.
* *Missing:* time and frequency allocation, configured grants, repetition, code block groups, frequency hopping, DM-RS bundling, preparation time.

**TS 38.321, 38.331 and the network interfaces [52], [53], [56], [57], [61]**

* *Missing in code:* everything. Only the design is described, in [Signaling](08-signaling-and-handover.md) and [Scheduler and interfaces](09-scheduler-and-interfaces.md).

**How this list is kept.** An item is removed only when a test or a stored result shows that it is closed.

---

[← Benefits and costs for the operator](17-operator-benefits.md) · [Contents](../README.md#contents) · [References →](references.md)
