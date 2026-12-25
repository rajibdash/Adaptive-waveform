[← Control agent and model operation](10-agent-and-mlops.md) · [Contents](../README.md#contents) · [Evidence and limitations →](12-evidence-and-limitations.md)

# 11. Requirements, budgets and KPIs

**Author**: Rajib Dash · Step 11 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** The project phases, the requirements with their tests, possible failures, and how success is measured.

**On this page**

* [Project direction](#project-direction)
* [System engineering](#system-engineering)
* [KPIs](#kpis)

## Project direction

**Goal.** Show whether an OFDM waveform that adapts to multipath and mobility delivers more data than the best standard OFDM setting, on real radio links and after all costs are counted.

**The target to beat.** Standard OFDM can already adapt, for example by changing the number of pilots. The learned waveform must beat this *adapted* standard, not only a fixed one. See [Evidence and facts](12-evidence-and-limitations.md#evidence-and-facts).

**Diagram 4: the phases and their decision gates.**

![the phases and their decision gates](diagrams/04-the-phases-and-their-decision-gates.png)

| Phase | Work items | Result | Status |
|---|---|---|---|
| 0. Foundation | WI-2, first part of WI-14 | Channel, impairments, context estimate, agent with safety rules | Working. Open points are in [Limitations](12-evidence-and-limitations.md#limitations) |
| 1. Baselines | WI-1, WI-3, WI-4 | Standard links with coding, and a neural receiver | **Next** |
| 2. Fixed learned waveform | WI-5 | One learned waveform within PAPR and ACLR limits | Training is running |
| 3. Conditioned waveform | WI-6, WI-8 | The waveform follows the context | Open |
| 4. Complete system | WI-7, WI-12, WI-13, WI-14 | Signaling, scheduler, handover, MLOps, MU-MIMO | Open |
| 5. Real radio | WI-9, WI-11, WI-10 | Real-time code, radio tests, publication | Needs radio hardware |

A negative answer at a gate is also a result. It shows where standard OFDM is already good enough.

## System engineering

This section connects the goal to requirements, responsible parts, budgets, failures and tests.

### System requirements

| ID | The system shall | Checked by | Status |
|---|---|---|---|
| SR-1 | deliver more net throughput than the best standard OFDM setting in the target conditions | WI-6 comparison | Open |
| SR-2 | never perform worse than the robust standard waveform once the fallback is included | WI-7, poor channel set | Open |
| SR-3 | use standard OFDM when the context is old or invalid, or the link is not confirmed | `test_safety_rules_use_the_fallback` | **Passed** |
| SR-4 | leave the learned range safely when the channel is poor | `test_poor_channel_uses_the_robust_waveform` | **Passed** |
| SR-5 | keep the waveform for all copies of a block | `test_retransmission_keeps_the_waveform` | **Passed** in the agent |
| SR-6 | offer a learned waveform only if time and decoder capacity are available | `test_learned_waveform_needs_capacity_and_time` | **Passed** |
| SR-7 | measure delay and Doppler within 10%, and SINR within 1 dB, at normal SINR | `check_channel.py`, `check_sounding.py` | **Not met for one device.** Passed only as an average over many channels |
| SR-8 | react to a sudden blockage within 10 ms after the limit is crossed | `check_blockage.py` | **Not met**: slowest case 15 ms |
| SR-9 | meet the PAPR, ACLR and EVM limits | WI-5 | Open. PAPR and ACLR limits are set, EVM is missing |
| SR-10 | decode within the processing time | WI-4, WI-11 | Open |
| SR-11 | work with devices that do not support the feature | WI-7 | Open |
| SR-12 | keep encoder and decoder versions equal | WI-12 | Open |
| SR-13 | give the same result in Python and C++ | Shared reference file | **Passed** for timing values |

### Which part is responsible?

| Function | Device | Radio unit | DU, L1 | DU, L2 | CU, L3 | Management |
|---|---|---|---|---|---|---|
| Create the waveform | **Neural encoder** | | | | | |
| Receive | | FFT, beams | **Neural decoder** | | | |
| Measure the context | | | **Estimator** | | | |
| Choose the waveform | | | | **Control agent** | | |
| Choose MCS, K2 and resources | | | | **Scheduler** | | |
| Configure the feature | Reports capability | | | | **RRC** | |
| Fallback | Follows the grant | | Reports failures | **Safety rules** | | |
| Train and release models | | | | | | **MLOps** |

### Operating modes

| Mode | When | Waveform |
|---|---|---|
| Start | Before configuration | Standard OFDM |
| Normal | Link inside the trained range | Chosen by the agent |
| Robust | Poor channel | DFT-s-OFDM |
| Recovery | After repeated failures, handover or invalid context | CP-OFDM |
| Maintenance | Model update or withdrawal | Standard OFDM |

### Budgets

| Budget | Limit | How it is used |
|---|---|---|
| **Time** | 3.5 ms from the last uplink slot to the next grant with 7D1S2U | FFT and transfer, neural decoder, LDPC decoder, agent and scheduler. The split must be measured in WI-4 |
| **Overhead** | 16.7% more data than with 2 pilot symbols, but only 7.7% more if the standard sends data between the pilots | Signaling, extra reference signals and lower code rate reduce it |
| **SINR** | 0.9 dB loss at 0 dB SINR without pilots | Shared by the decoder loss, context errors, number rounding and hardware errors |
| **Memory** | 612 × 14 values of 8 bytes = 69 kB for each slot and antenna | 4.4 MB for 64 antennas before beam combining |
| **Power** | 23 dBm device power, minus the power reduction of the waveform | See [Link budget](06-link-and-capacity.md#link-budget) |
| **Signaling** | 1 to 2 bits in each grant | See [Signaling](08-signaling-and-handover.md#signaling-from-l3-to-l2-to-l1) |

### What can fail?

| Failure | Effect | How it is noticed | Reaction |
|---|---|---|---|
| Both ends use different waveforms | Block cannot be decoded | CRC failures | Fallback after 4 failures. Pair ID check |
| Old or wrong context | Unsuitable waveform | Age limit, range check | Standard OFDM |
| Sudden blockage | SINR drops | Context estimate | Robust waveform, then beam recovery |
| Decoder overloaded | Deadline missed | Capacity counter | Standard OFDM before the grant is sent |
| Grant lost | No transmission | No signal on PUSCH | New grant |
| Bad model released | Many users affected | Drift monitoring | Withdraw the pair |
| Waveform leaks into neighbours | PUCCH, PRACH or other operators disturbed | ACLR and EVM tests | Not released |
| Handover during use | Context invalid | Link not confirmed | Standard OFDM in the new cell |

### Verification steps

**Diagram 5: from requirement to test.**

![from requirement to test](diagrams/05-from-requirement-to-test.png)

| Level | What is tested | Exists today |
|---|---|---|
| Unit | Each function against theory | Yes, 188 Python tests and 1 C++ test |
| Loop | Channel, context and agent together | Yes, blockage test |
| Link | Complete coded link | Yes, `check_standard_link.py` |
| System | Several users and cells, load, handover | No, WI-7 |
| Radio | Real hardware with movement | No, WI-9 |

## KPIs

**Short answer.** The main KPI is **net throughput**: the data that really arrives, after pilots, CP, signaling and failed blocks are subtracted. All other KPIs protect it from hidden costs. The targets are proposals and not yet agreed.

| KPI | Definition | Proposed target | Value today |
|---|---|---|---|
| **Main** | | | |
| Net throughput gain | Net throughput compared with the *best* standard OFDM setting, at the same power and bandwidth | Above 0 with statistical confidence, for each channel class | Real code: 4 to 10% more than standard OFDM with an equal decoder at 15 and 25 dB SINR, no gain at 5 dB. One training run |
| Cell edge throughput | Throughput of the weakest 5% of users | Not lower than standard OFDM | Not measured |
| **Link quality** | | | |
| BLER | Share of failed blocks, first transmission and after HARQ | 10% for the first transmission, the value used for CQI in 5G [38] | See [Results](16-results.md#observations) |
| Required SINR | SINR needed for that BLER | Lower than standard, or within the limit in [Capacity trade-off](06-link-and-capacity.md#capacity-trade-off) | Limits calculated |
| Pilot overhead | Share of symbols used for DM-RS | Below 7.1% (2 symbols shared with data) | 14.3% with 2 full symbols, 7.1% if shared with data |
| **Radio quality** | | | |
| PAPR | Peak power divided by average power, 99th percentile | Not above CP-OFDM of the same bandwidth | 10.7 dB CP-OFDM, 7.5 dB DFT-s-OFDM, one layer |
| ACLR | Wanted power divided by leaked power | At least 30 dB for the device [40] | Not measured |
| EVM | Error of the transmitted symbols | 3GPP limit for each modulation [40] | Not measured |
| **Adaptation** | | | |
| Context accuracy | Difference between set and measured values | 10% for delay and Doppler, 1 dB for SINR | Average over many channels: within 2 ns, 4 Hz and 0.7 dB. One device after 100 ms: delay spread 101 to 102 ns for 100 ns, Doppler 304 Hz for 35 Hz and 1239 Hz for 1167 Hz |
| Reaction time | From a poor link to the robust waveform | At most 10 ms, two TDD periods | Median 3 ms, slowest 15 ms after the limit is crossed |
| Unneeded fallback | Share of decisions that leave the normal waveform on a good link | Below 1% | 2% (4 of 200) |
| Signaling cost | Extra bits for each grant and activation | 1 to 2 bits in each grant | Design only |
| Generalization | Loss on unseen profiles and speeds | Never worse than the robust standard waveform | Data sets ready |
| **System** | | | |
| Decoder latency | Longest time for one slot | Below 3.5 ms with 7D1S2U, see [Frame structure](04-layer-1-chain.md#frame-structure) | No decoder yet |
| Handover interruption of the feature | Time until the adaptive waveform is active again | Open | Design only |
| Energy per bit | Device and base station energy for each delivered bit | Not higher than standard OFDM | Not measured |

**Two KPIs already miss their proposed target:** the slowest reaction time and the unneeded fallback. Both come from noisy single-slot measurements, see limitation 10 in [Limitations](12-evidence-and-limitations.md#limitations).

**How KPIs are reported**

* Separately for low, medium and high mobility, for each multipath profile, and for low, medium and high [cell load](06-link-and-capacity.md#cell-load).
* Always with the poor channels, never only as an average.
* With the number of simulated blocks and a confidence interval.
* The formula for net throughput is in the [Experiment plan](13-research-plan.md#experiment-plan).

---

[← Control agent and model operation](10-agent-and-mlops.md) · [Contents](../README.md#contents) · [Evidence and limitations →](12-evidence-and-limitations.md)
