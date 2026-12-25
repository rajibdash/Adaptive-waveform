[← Benefits and costs for the operator](17-operator-benefits.md) · [Contents](../README.md#contents) · [References →](references.md)

# 18. Technical debt

**Author**: Rajib Dash · Step 18 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** Everything known to be missing, simplified or unverified, layer by layer, with its priority and the way to close it. 71 items: 7 blockers, 23 high, 35 medium and 6 low.

**On this page**

* [Layer 1: physical layer](#layer-1-physical-layer): 23 items, 4 blockers
* [Layer 2: MAC, RLC and PDCP](#layer-2-mac-rlc-and-pdcp): 17 items
* [Layer 3: RRC and mobility](#layer-3-rrc-and-mobility): 6 items
* [Interfaces between network parts](#interfaces-between-network-parts): 5 items
* [AI/ML and model operation](#aiml-and-model-operation): 7 items, 1 blocker
* [Software, tests and documents](#software-tests-and-documents): 9 items
* [Decisions needed from people](#decisions-needed-from-people): 4 items, 2 blockers

**Priorities**

* **Blocker:** the next main result cannot be reached without it.
* **High:** results could be wrong or misleading.
* **Medium:** needed before the system is complete.
* **Low:** useful, but no result depends on it.

## Layer 1: physical layer

### Transmitter in the device

* **L1-01 · Blocker.** DM-RS is not generated or mapped. Simulated slots contain known QPSK symbols instead. *Close by:* WI-3.
* **L1-02 · Blocker.** CP-OFDM and DFT-s-OFDM are only names. In the simulated loop both send the same signal. *Close by:* WI-3.
* **L1-03 · Medium.** EVM and ACLR are not calculated, so the emission limits cannot be checked. *Close by:* WI-5.
* **L1-04 · Medium.** Power control and power headroom are not modelled. The agent gets a constant value. *Close by:* WI-7.
* **L1-05 · Medium.** Transmissions of 2 to 7 symbols and stopped transmissions are not simulated. *Close by:* WI-7.
* **L1-06 · Low.** 256QAM, pi/2-BPSK, PT-RS, frequency hopping, repetition and control bits on PUSCH are missing. *Close by:* When an experiment needs them.

### Receiver in the base station

* **L1-07 · Blocker.** There is no channel estimation, equalizer or complete receiver. *Close by:* LMMSE receiver, WI-3.
* **L1-08 · High.** BLER and throughput are not calculated. *Close by:* WI-3.
* **L1-09 · Medium.** The LDPC decoder has not been compared with a theoretical or published error curve. *Close by:* WI-3.
* **L1-10 · Medium.** Timing and frequency errors are simulated but not corrected. *Close by:* WI-3.

### Channel measurement

* **L1-11 · Blocker.** Low Doppler cannot be measured from one SRS: 304 Hz instead of 35 Hz. *Close by:* Correlate SRS of different cycles, WI-7.
* **L1-12 · High.** Averaging over time exists only in a check script. The agent gets single, noisy values. *Close by:* Filter in `context.py`, WI-7.
* **L1-13 · High.** With a strong direct path, Doppler reads 18 to 19 Hz instead of 350 Hz. *Close by:* Separate frequency shift and spread, WI-6.
* **L1-14 · Medium.** The multipath profile is reduced to one number. Power after the CP and the direct path are not reported. *Close by:* WI-6.
* **L1-15 · Medium.** The real SRS sequence and partial-band SRS are not used. *Close by:* WI-7.

### Radio channel and hardware models

* **L1-16 · High.** One transmit and one receive antenna, no angles. So there are no results for beamforming or MU-MIMO. *Close by:* CDL channels, WI-2, WI-13.
* **L1-17 · High.** One interferer with constant power and the same speed and profile as the wanted user. *Close by:* WI-7.
* **L1-18 · High.** The phase noise model is simple and its strength is assumed, although it limits the Doppler measurement. *Close by:* WI-2.
* **L1-19 · Medium.** The amplifier model has no memory, so ACLR will look too good. *Close by:* WI-5.
* **L1-20 · Medium.** Paths never appear or disappear. Blockage is one fixed ramp. *Close by:* WI-2.
* **L1-21 · Medium.** No comparison with Sionna or with measured channels. *Close by:* WI-2, WI-9.
* **L1-22 · Medium.** The FWA channel is not simulated: static, direct path, high SINR. *Close by:* WI-2.
* **L1-23 · Low.** IQ imbalance and converter quantization are missing. *Close by:* WI-9.

## Layer 2: MAC, RLC and PDCP

### Link adaptation and HARQ

* **L2-01 · High.** OLLA and MCS selection do not exist. The agent's hold time of 20 ms is shorter than the settling time of OLLA, about 68 ms in the example. *Close by:* See [OLLA](06-link-and-capacity.md#outer-loop-link-adaptation-olla-in-detail), WI-3, WI-7.
* **L2-02 · High.** HARQ combining works, but no process repeats a failed block, and the waveform is not stored with a HARQ process. *Close by:* WI-3, WI-7.
* **L2-03 · High.** The 3GPP block size formula counts at most 156 data positions in a resource block. Removing the last pilot therefore adds no data. *Close by:* Higher code rate or a new formula, WI-5.
* **L2-04 · Medium.** There is no SINR-to-BLER table for each waveform. *Close by:* WI-3, WI-7.

### Scheduler

* **L2-05 · High.** There is no scheduler. K2, TDD pattern, grant and data are not simulated slot by slot. *Close by:* WI-7.
* **L2-06 · High.** The agent does not know packet size, service class or deadline, except for one "urgent" mark. *Close by:* WI-7.
* **L2-07 · Medium.** Only one device is handled. Fairness, pairing of users and shared decoder capacity are missing. *Close by:* WI-7, WI-13.
* **L2-08 · Medium.** There is no traffic or cell load model. *Close by:* WI-7.
* **L2-09 · Medium.** Configured grants have no way to change the waveform. *Close by:* WI-7.
* **L2-10 · Medium.** Buffer status and power headroom reports do not reach the agent. *Close by:* WI-7.

### Control agent

* **L2-11 · High.** The agent has learned only from invented rewards. *Close by:* WI-14.
* **L2-12 · Medium.** Trying waveforms costs real throughput. This cost is not limited. *Close by:* WI-14.
* **L2-13 · Medium.** Learned knowledge is lost at a restart or handover. *Close by:* WI-7, WI-12.
* **L2-14 · Medium.** All limits of the agent are provisional. *Close by:* WI-7.

### Signaling in MAC, and upper L2

* **L2-15 · High.** The MAC CE that activates waveforms has no defined format or activation time. *Close by:* WI-7.
* **L2-16 · Medium.** The effect of changing data rates on RLC retransmissions and PDCP delay is not studied. *Close by:* WI-7.
* **L2-17 · Low.** The behaviour during sleep phases of the device (DRX) is not defined. The context becomes old there. *Close by:* WI-7.

## Layer 3: RRC and mobility

* **L3-01 · High.** The RRC list of waveforms, pilot patterns and model pairs has no exact format. *Close by:* WI-7.
* **L3-02 · High.** The capability report of the device is not defined: waveforms, model versions and preparation time. *Close by:* WI-7.
* **L3-03 · Medium.** Handover is only described. Transfer of the list and restart in the new cell are neither simulated nor tested. *Close by:* WI-7.
* **L3-04 · Medium.** What happens after a lost connection or a failed reconfiguration is described but not simulated. *Close by:* WI-7.
* **L3-05 · Medium.** The first step without AI, a pilot setting by speed through RRC, has not been evaluated for signaling load. *Close by:* WI-7.
* **L3-06 · Low.** Carrier aggregation and dual connectivity are not considered. *Close by:* After WI-7.

## Interfaces between network parts

* **IF-01 · High.** L1 to L2: the new fields for waveform index, pair ID and context are listed, but not defined or implemented. *Close by:* WI-7.
* **IF-02 · High.** Open fronthaul: rounding and compression of a learned constellation are not studied. *Close by:* WI-11.
* **IF-03 · Medium.** The grant (DCI) needs up to 2 more bits. The effect on PDCCH capacity and coverage is not calculated. *Close by:* WI-7.
* **IF-04 · Medium.** F1 and Xn: extensions for waveform lists and handover are only named. *Close by:* WI-7.
* **IF-05 · Medium.** E2 and O1: no data model for monitoring and model installation. *Close by:* WI-12.

## AI/ML and model operation

* **AI-01 · Blocker.** There is no neural encoder, neural decoder or training code. *Close by:* WI-4, WI-5.
* **AI-02 · High.** The honesty (calibration) of soft bits from a network is not checked. *Close by:* WI-4.
* **AI-03 · High.** Processing time, memory and energy are estimated by hand only. *Close by:* WI-4, WI-11.
* **AI-04 · Medium.** Rounding to 8 bits for real-time use is not studied. *Close by:* WI-11.
* **AI-05 · Medium.** There is no model registry, release check, drift monitor or signed model file. *Close by:* WI-12.
* **AI-06 · Medium.** No test against manipulated signals or wrong training data. *Close by:* WI-12.
* **AI-07 · Medium.** Pairing tests between vendors and conformance tests after a model update are not specified. *Close by:* WI-10, WI-12.

## Software, tests and documents

* **SW-01 · High.** Tests do not run automatically on GitHub. *Close by:* Workflow for Python and C++.
* **SW-02 · High.** The Docker image has never been built, so the training environment is unproven. *Close by:* Computer with Docker.
* **SW-03 · High.** C++ contains only timing calculations. OFDM, LDPC and inference are missing. *Close by:* WI-11.
* **SW-04 · Medium.** Package versions are lower limits only, so a later installation may behave differently. *Close by:* Lock file.
* **SW-05 · Medium.** `link_budget.yaml` is read without validation. *Close by:* Add to `config.py`.
* **SW-06 · Medium.** Some scripts contain settings as constants, against the project rule. *Close by:* Move to `configs/`.
* **SW-07 · Medium.** Results use one random seed and have no confidence interval. *Close by:* WI-3.
* **SW-08 · Low.** No automatic style and type checks. C++ test coverage is not measured. *Close by:* Add to the workflow.
* **SW-09 · Low.** 3GPP documents of different versions are mixed. Most papers were read only as abstracts. *Close by:* WI-1.

## Decisions needed from people

* **DE-01 · Blocker.** PAPR and ACLR limits. *Close by:* Project owner.
* **DE-02 · Blocker.** GPU for training, and radio hardware for tests. *Close by:* Project owner.
* **DE-03 · High.** TDD pattern, KPI targets and antenna stages B to E. *Close by:* Project owner.
* **DE-04 · Medium.** Cell load levels and the traffic mix. *Close by:* Project owner.

**How this list is kept.** An item is removed only when a test or a stored result shows that it is closed.

---

[← Benefits and costs for the operator](17-operator-benefits.md) · [Contents](../README.md#contents) · [References →](references.md)
