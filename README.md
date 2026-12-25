# Adaptive waveform

**Author**: Rajib Dash

**Purpose**: AI dynamically constructs context-aware OFDM-based waveforms over the air (OTA), depending on real-time multipath profiles and mobility indexes, going beyond fixed OFDM configurations.

> **How to read this document.** The sections up to *Future design?* describe the idea and the published evidence for it. The sections after that are a research proposal, so the hypotheses and targets there are not results. Numbers in brackets such as [5] point to the [References](#references). Notes marked **Evidence note** compare a statement with the sources found in December 2026. The five closest papers [1], [9], [10], [11] and [13] were checked in their full text. Most other papers were reviewed at abstract level, so check the full text before quoting a figure in a publication. Sources [25], [28] and [29] could only be read as search excerpts, and [49] only as an abstract and an excerpt.

> **Waveform scope.** This project uses only the OFDM waveform category: CP-OFDM, DFT-s-OFDM, and learned waveforms built on the OFDM structure. "Adaptive" therefore means adapting the signal *within* OFDM, not replacing it. OTFS is still under study, and its support in vendor-specific hardware is not confirmed, so it is out of scope. AFDM is also excluded because it is outside the OFDM category.

# At a glance

**Contents:** [Purpose explained](#purpose-explained) · [Difference from the conventional approach](#difference-from-the-conventional-approach) · [Project direction](#project-direction) · [System engineering](#system-engineering) · [KPIs](#kpis) · [Evidence and facts](#evidence-and-facts) · [Limitations](#limitations) · [L1 and L2 impact summary](#l1-and-l2-impact-summary) · [Channel impacts](#channel-impacts) · [Why it is needed?](#why-it-is-needed) · [How managed today?](#how-managed-today) · [Core Architecture & Mechanism needed](#core-architecture--mechanism-needed) · [One step](#one-step) · [L1 impact](#l1-impact) · [3GPP procedures, signaling and scheduling](#3gpp-procedures-signaling-and-scheduling) · [Waveform control agent](#waveform-control-agent) · [How MLOps influences L1](#how-mlops-influences-l1) · [Future design?](#future-design) · [Proposed research work](#proposed-research-work) · [References](#references)

**The idea in one sentence:** measure how the radio channel behaves, then let a small neural network choose or shape the OFDM signal that suits it, while everything else in L1 stays as standard as possible.

**Diagram 1: the whole system.** Orange is learned, blue is standard, green is measured channel information.

![the whole system](docs/diagrams/01-the-whole-system.png)


| Question | Short answer | Details |
|---|---|---|
| What are the neural encoder and decoder? | The learned parts of the transmitter and receiver, trained together as an autoencoder | [Neural autoencoder](#neural-autoencoder-encoder-and-decoder) |
| What does the purpose mean exactly? | Each phrase explained, with its status | [Purpose explained](#purpose-explained) |
| How does it differ from conventional 5G? | The waveform itself adapts, not only the data rate | [Difference](#difference-from-the-conventional-approach) |
| How is the system engineered? | 13 requirements linked to tests, budgets and failure reactions | [System engineering](#system-engineering) |
| Where is the project going? | Five phases with three decision gates | [Project direction](#project-direction) |
| Which KPIs are used? | Net throughput first, then link, radio, adaptation and system KPIs | [KPIs](#kpis) |
| What is proven, and what is not? | Facts by class, with five figures | [Evidence and facts](#evidence-and-facts) |
| What are the limits? | Six fixed, fifteen open | [Limitations](#limitations) |
| What is adapted? | The symbols and pilots placed on the OFDM grid | [L1 impact](#l1-impact) |
| What is the impact on L1 and L2? | Complete tables for every channel and function | [L1 and L2 impact summary](#l1-and-l2-impact-summary) |
| What happens to PUSCH, PUCCH and PRACH? | PUSCH data can use the adaptive waveform. PUCCH and PRACH always stay standard | [Channel impacts](#channel-impacts) |
| What happens in a handover? | The feature stops, and starts again in the new cell with a new context | [Mobility and handover](#mobility-and-handover) |
| Which interfaces are affected? | Mainly Uu, open fronthaul, L1 to L2 and the accelerator. F1, Xn, E2 and O1 need extensions | [Interfaces](#impact-on-interfaces) |
| Who controls the waveform? | An agent in the MAC scheduler, limited by fixed safety rules | [Waveform control agent](#waveform-control-agent) |
| What stays standard? | LDPC coding, the OFDM modulator, control channels and initial access | [L1 impact](#l1-impact) |
| What happens to link adaptation? | It must choose the waveform and the MCS together, with separate tables and offsets per waveform | [Link adaptation](#link-adaptation) |
| When is a waveform gain worth it? | When the SINR loss stays below a limit, for example 0.9 dB at 0 dB SINR without pilots | [Capacity trade-off](#capacity-trade-off) |
| What does cell load change? | Low load favours reliability, high load favours bits per resource | [Cell load](#cell-load) |
| What happens in a poor channel? | Return to DFT-s-OFDM with full pilots, then add energy and repetition | [Poor channel conditions](#poor-channel-conditions) |
| What happens to the link budget? | Usable transmit power and required SINR change. Each 1 dB gained adds about 6% range in the example model | [Link budget](#link-budget) |
| What triggers the feature? | The base station: RRC prepares, a MAC CE activates, each grant uses it. Safety rules suspend it at once | [Trigger](#how-the-feature-is-triggered) |
| What changes in 3GPP procedures and signaling? | RRC configures a waveform list, a MAC CE activates a few, and the grant selects one. K2 and the scheduler are affected | [3GPP procedures](#3gpp-procedures-signaling-and-scheduling) |
| What happens to beamforming? | The method still works, but pilots, context, PAPR and timing are affected | [Beamforming](#impact-on-l1-beamforming) |
| Which frame structure is used? | 5G NR frame, 30 kHz, 0.5 ms slots. TDD 7D1S2U is proposed | [Frame structure](#frame-structure) |
| Which antennas are used? | 1 transmit and 1 receive antenna first, then arrays | [Antenna configuration](#antenna-configuration) |
| Is MU-MIMO covered? | Yes, uplink first and then downlink | [MU-MIMO](#mu-mimo-configuration) |
| How are the models operated? | Encoder and decoder are versioned, released and rolled back as a pair | [MLOps](#how-mlops-influences-l1) |
| What is new in this research? | Channel-conditioned OFDM that counts signaling cost and is tested over the air with mobility | [Research gap](#research-gap) |
| What is the work? | Fourteen work items | [Work items](#work-items) |
| How is the code organized? | Python for research, C++ for real-time L1 | [Project structure](#project-structure) |

**Terms used often**

| Term | Meaning |
|---|---|
| Neural encoder | The learned transmitter part. Turns coded bits into symbols on the OFDM grid |
| Neural decoder | The learned receiver part. Turns received symbols into soft bits. It is *not* the LDPC decoder |
| Autoencoder | Neural encoder, channel and neural decoder trained as one system |
| RRC, MAC CE, DCI | Signaling at L3, L2 and L1, from slow to fast |
| K2 | Number of slots between an uplink grant and the uplink data |
| TTI | Transmission time interval. One slot in this project |
| MCS | Modulation and coding scheme, which sets the data rate |
| CQI | Channel quality report from the device |
| OLLA | Outer loop link adaptation. Corrects the SINR estimate from ACK and NACK results |
| MU-MIMO | Several devices served on the same time and frequency through different beams |
| MLOps | Managing models after design: data, training, release, monitoring and rollback |
| Context | Delay spread, Doppler spread and average SINR. They change slowly |
| Mobility index | Maximum Doppler shift divided by the subcarrier spacing |
| Multipath profile | Received power at each delay |
| CSI | The detailed channel at one moment. It changes quickly |
| DM-RS | Pilots sent with the data, used to estimate the channel |
| CSI-RS and SRS | Downlink and uplink reference signals used to measure the channel |
| PRG | Group of resource blocks that share the same precoding |
| PAPR | Peak-to-average power ratio. High values waste amplifier power |
| MPR | Maximum power reduction. How far a device may lower its power to keep the signal clean |
| ACLR | Wanted power divided by power leaked into the next channel |
| HARQ | Retransmission with combining of the received copies |
| gNB and UE | 5G base station and user device |
| PUSCH, PUCCH, PRACH | Uplink channels for data, control and first access |
| PDSCH, PDCCH, PBCH | Downlink channels for data, control and broadcast |
| SSB | Synchronization signals and broadcast channel together |
| PT-RS | Reference signal that tracks phase noise |
| CP, FFT | Cyclic prefix, a copy of the symbol end. Fast Fourier transform, which creates and separates the subcarriers |
| ICI | Inter-carrier interference. Subcarriers disturb each other |
| SINR, INR | Signal divided by interference plus noise. Interference divided by noise |
| EVM | Error vector magnitude. Distance between the sent and the ideal symbols |
| BLER, CRC | Share of blocks with errors, and the checksum that finds them |
| ACK, NACK | Feedback: block received, or not received |
| LDPC | The error correction code for 5G data |
| LLR | Soft bit: the value of a bit and how certain it is |
| LMMSE | Best linear estimate when noise and channel statistics are known |
| QPSK, QAM | Standard constellations with 2 or more bits per symbol |
| UCI | Uplink control information, such as ACK and channel reports |
| N1, N2 | Shortest device processing time for downlink data, and for an uplink grant |
| RMS delay spread | Typical width of the multipath profile |
| TDL, CDL | 3GPP channel models without angles, and with angles |
| TDD, 7D1S2U | Uplink and downlink take turns, here 7 downlink, 1 special and 2 uplink slots |
| CU, DU | Central and distributed unit of a base station |
| F1, Xn, E2, O1, A1, NG | Interfaces between base station parts, base stations, controllers and core network |
| FAPI | Common interface between L1 and L2 software |
| RIC | RAN intelligent controller, a network control platform |
| RLC, PDCP | L2 layers above the MAC |
| PRB | Physical resource block, 12 subcarriers |
| DAPS, LTM | Two fast handover types: two active cells, or a change by lower layers |
| GPU | Processor for training and running neural networks |

# Purpose explained

This section takes the purpose sentence apart, says what each phrase means in this project, and shows how far it is.

| Phrase in the purpose | Meaning here | Status |
|---|---|---|
| **AI dynamically constructs** | A neural encoder shapes the symbols on the OFDM grid. See [levels](#what-constructs-means) | Designed. No learned waveform exists yet (WI-5, WI-6) |
| **Context-aware** | The waveform depends on the measured multipath, mobility and SINR | Measurement exists and is tested. Using it in the encoder is WI-6 |
| **Over the air** | The signal and the adaptation must work on a real radio link, not only in simulation | Not started (WI-8, WI-9) |
| **Real-time** | Each part reacts at the speed its input changes. See [the loops](#what-real-time-means) | The agent rules exist. Learned parts are open |
| **Multipath profile** | How the received power is spread over delay | Only its width, the RMS delay spread, is used so far. See [below](#multipath-profile) |
| **Mobility index** | How fast the channel changes compared with the OFDM signal | Defined [below](#mobility-index). Doppler is measured |
| **Beyond fixed OFDM configurations** | More freedom than choosing between numerologies, CP lengths and pilot patterns, but still on the OFDM structure | Compared with the *best* fixed configuration in WI-5 and WI-6 |

**Diagram 2: the purpose as one loop.**

![the purpose as one loop](docs/diagrams/02-the-purpose-as-one-loop.png)


## Mobility index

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

## Multipath profile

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

## What "constructs" means

There are three levels, from simple to ambitious. Each is a step toward the purpose.

| Level | What happens | Agrees with "constructs"? | Work item |
|---|---|---|---|
| 1. **Select** | Choose between CP-OFDM and DFT-s-OFDM | No, only a baseline | WI-3, WI-14 |
| 2. **Shape** | Choose one of several learned tables or networks with an index | Partly. The waveforms are learned, but their number is fixed | WI-5, WI-6 |
| 3. **Generate** | A network creates the signal directly from the context values | Yes | WI-6, as a research variant |

Level 3 gives the most freedom, but both ends must use exactly the same context, and its spectrum and PAPR are harder to guarantee. Level 2 is the practical target. The comparison between levels 2 and 3 shows how much the full idea is worth.

**Shaping in time and frequency.** The original idea includes changing the time-frequency localization on the fly. Within OFDM, these controls are available:

| Control | Effect | Mainly helps against |
|---|---|---|
| Spreading each symbol over several subcarriers | Uses more of the band for each bit | Multipath fading |
| Spreading each symbol over several OFDM symbols | Uses more of the slot for each bit | High mobility |
| Learned constellation | Changes the points and removes ambiguity without pilots | Pilot overhead |
| Number and position of pilots | Better or cheaper channel estimate | Both |
| Power for each subcarrier group | Energy where it is useful | Interference |
| CP length or no CP | Less overhead or more protection | Long multipath |
| Windowing after the IFFT | Lower leakage outside the band | ACLR limits. The first version keeps the modulator standard |

## What "real-time" means

The purpose asks for a reaction to the *immediate* channel. The channel information at the transmitter is always somewhat old, so the work is divided:

| What changes | How fast | Who reacts |
|---|---|---|
| Fading of each path | Within a slot at high speed | **Neural decoder**, from the received signal itself |
| Link quality | Each slot | Link adaptation, with the MCS |
| Multipath profile and mobility index | About 20 to 100 ms and slower | **Agent and neural encoder**, with the waveform index |
| Environment and traffic | Hours to weeks | MLOps, with new model versions |

## Keeping both ends in step

The original architecture names two ways to synchronize: **neural weights** or **latent representations**. The sizes below are examples to show the scale, not measured values.

| What is exchanged | Example size | Use in this project |
|---|---|---|
| Waveform index | 2 bits | In every grant. The main method |
| Latent representation: a short list of numbers that describes the channel | 16 values of 8 bits = 128 bits | Too large for each grant, possible in a MAC CE. Compared in WI-8 |
| Small adapter | 10,000 values of 8 bits = 10 kB | Occasional update. Compared in WI-8 |
| All weights | 1 million values of 8 bits = 1 MB | Only as a model release, through [MLOps](#how-mlops-influences-l1) |

A *latent* is more flexible than an index, because it is not limited to a fixed list. It also carries more risk: if one side decodes it wrongly, the pair no longer matches. It therefore needs a check value and a confirmed start time.

## Receiver blocks to be replaced

The [One step](#one-step) section lists four blocks to replace with neural networks:

| Block | Plan |
|---|---|
| Channel estimation | Replaced by the neural decoder |
| Equalization | Replaced by the neural decoder |
| Demodulation | Replaced by the neural decoder, which outputs soft bits |
| Bit-level interleaving | **Kept standard at first.** In 5G it is part of LDPC rate matching [37], and HARQ depends on it. A learned mapping of bits to grid positions is a later comparison in WI-5 |

## When is the purpose reached?

1. The waveform changes with the multipath profile and the mobility index, and removing either input measurably reduces the gain (WI-6).
2. It gives higher net throughput than the *best* fixed OFDM configuration **and** the best fixed learned waveform, with a neural receiver on both sides of the comparison (WI-6).
3. The gain remains after signaling, HARQ, processing time, PAPR and ACLR limits are included (WI-7).
4. It works on profiles and speeds not seen in training, and is never worse than the robust standard waveform once the fallback is included (WI-6, WI-7).
5. It is shown over the air, with movement (WI-9).

None of these points is reached yet.

# Difference from the conventional approach

**Short answer.** Conventional 5G adapts *how much data* it puts on a fixed waveform. This feature also adapts *the waveform itself*, and lets the receiver learn how to read it.

**Diagram 3: conventional and adaptive link.**

![conventional and adaptive link](docs/diagrams/03-conventional-and-adaptive-link.png)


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

| Expected advantage | Price |
|---|---|
| Less pilot overhead | A neural decoder is needed |
| Better links at high speed | Training data and tests for many conditions |
| Waveform shaped for low PAPR | Extra limits during training |
| Learns effects that formulas ignore | Decisions are harder to explain |

A fair comparison also needs a *middle* step: standard OFDM with a neural receiver. Otherwise a gain of the receiver could be mistaken for a gain of the waveform. The published numbers for each point are in [Comparison: legacy OFDM and AI-native adaptive waveform](#comparison-legacy-ofdm-and-ai-native-adaptive-waveform).

# Project direction

**Goal.** Show whether an OFDM waveform that adapts to multipath and mobility delivers more data than the best standard OFDM setting, on real radio links and after all costs are counted.

**The target to beat.** Standard OFDM can already adapt, for example by changing the number of pilots. The learned waveform must beat this *adapted* standard, not only a fixed one. See [Evidence and facts](#evidence-and-facts).

**Diagram 4: the phases and their decision gates.**

![the phases and their decision gates](docs/diagrams/04-the-phases-and-their-decision-gates.png)


| Phase | Work items | Result | Status |
|---|---|---|---|
| 0. Foundation | WI-2, first part of WI-14 | Channel, impairments, context estimate, agent with safety rules | Working. Open points are in [Limitations](#limitations) |
| 1. Baselines | WI-1, WI-3, WI-4 | Standard links with coding, and a neural receiver | **Next** |
| 2. Fixed learned waveform | WI-5 | One learned waveform within PAPR and ACLR limits | Needs limits and a GPU |
| 3. Conditioned waveform | WI-6, WI-8 | The waveform follows the context | Open |
| 4. Complete system | WI-7, WI-12, WI-13, WI-14 | Signaling, scheduler, handover, MLOps, MU-MIMO | Open |
| 5. Real radio | WI-9, WI-11, WI-10 | Real-time code, radio tests, publication | Needs radio hardware |

A negative answer at a gate is also a result. It shows where standard OFDM is already good enough.

# System engineering

This section connects the goal to requirements, responsible parts, budgets, failures and tests.

## System requirements

| ID | The system shall | Checked by | Status |
|---|---|---|---|
| SR-1 | deliver more net throughput than the best standard OFDM setting in the target conditions | WI-6 comparison | Open |
| SR-2 | never perform worse than the robust standard waveform once the fallback is included | WI-7, poor channel set | Open |
| SR-3 | use standard OFDM when the context is old or invalid, or the link is not confirmed | `test_safety_rules_use_the_fallback` | **Passed** |
| SR-4 | leave the learned range safely when the channel is poor | `test_poor_channel_uses_the_robust_waveform` | **Passed** |
| SR-5 | keep the waveform for all copies of a block | `test_retransmission_keeps_the_waveform` | **Passed** in the agent |
| SR-6 | offer a learned waveform only if time and decoder capacity are available | `test_learned_waveform_needs_capacity_and_time` | **Passed** |
| SR-7 | measure delay and Doppler within 10%, and SINR within 1 dB, at normal SINR | `check_channel.py` | **Passed** |
| SR-8 | react to a sudden blockage within 10 ms after the limit is crossed | `check_blockage.py` | **Not met**: slowest case 15 ms |
| SR-9 | meet the PAPR, ACLR and EVM limits | WI-5 | Open, limits missing |
| SR-10 | decode within the processing time | WI-4, WI-11 | Open |
| SR-11 | work with devices that do not support the feature | WI-7 | Open |
| SR-12 | keep encoder and decoder versions equal | WI-12 | Open |
| SR-13 | give the same result in Python and C++ | Shared reference file | **Passed** for timing values |

## Which part is responsible?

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

## Operating modes

| Mode | When | Waveform |
|---|---|---|
| Start | Before configuration | Standard OFDM |
| Normal | Link inside the trained range | Chosen by the agent |
| Robust | Poor channel | DFT-s-OFDM |
| Recovery | After repeated failures, handover or invalid context | CP-OFDM |
| Maintenance | Model update or withdrawal | Standard OFDM |

## Budgets

| Budget | Limit | How it is used |
|---|---|---|
| **Time** | 3.5 ms from the last uplink slot to the next grant with 7D1S2U | FFT and transfer, neural decoder, LDPC decoder, agent and scheduler. The split must be measured in WI-4 |
| **Overhead** | 16.7% more data is the most that removing all pilots can give | Signaling, extra reference signals and lower code rate reduce it |
| **SINR** | 0.9 dB loss at 0 dB SINR without pilots | Shared by the decoder loss, context errors, number rounding and hardware errors |
| **Memory** | 612 × 14 values of 8 bytes = 69 kB for each slot and antenna | 4.4 MB for 64 antennas before beam combining |
| **Power** | 23 dBm device power, minus the power reduction of the waveform | See [Link budget](#link-budget) |
| **Signaling** | 1 to 2 bits in each grant | See [Signaling](#signaling-from-l3-to-l2-to-l1) |

## What can fail?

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

## Verification steps

**Diagram 5: from requirement to test.**

![from requirement to test](docs/diagrams/05-from-requirement-to-test.png)


| Level | What is tested | Exists today |
|---|---|---|
| Unit | Each function against theory | Yes, 60 Python tests and 1 C++ test |
| Loop | Channel, context and agent together | Yes, blockage test |
| Link | Complete coded link | No, WI-3 |
| System | Several users and cells, load, handover | No, WI-7 |
| Radio | Real hardware with movement | No, WI-9 |

# KPIs

**Short answer.** The main KPI is **net throughput**: the data that really arrives, after pilots, CP, signaling and failed blocks are subtracted. All other KPIs protect it from hidden costs. The targets are proposals and not yet agreed.

| KPI | Definition | Proposed target | Value today |
|---|---|---|---|
| **Main** | | | |
| Net throughput gain | Net throughput compared with the *best* standard OFDM setting, at the same power and bandwidth | Above 0 with statistical confidence, for each channel class | No learned waveform yet |
| Cell edge throughput | Throughput of the weakest 5% of users | Not lower than standard OFDM | Not measured |
| **Link quality** | | | |
| BLER | Share of failed blocks, first transmission and after HARQ | 10% for the first transmission, the value used for CQI in 5G [38] | Not measured |
| Required SINR | SINR needed for that BLER | Lower than standard, or within the limit in [Capacity trade-off](#capacity-trade-off) | Limits calculated |
| Pilot overhead | Share of symbols used for DM-RS | Below 14.3% (2 of 14 symbols) | 14.3% in the baseline |
| **Radio quality** | | | |
| PAPR | Peak power divided by average power, 99th percentile | Limit open | 10.7 dB CP-OFDM, 7.5 dB DFT-s-OFDM, one layer |
| ACLR | Wanted power divided by leaked power | At least 30 dB for the device [40] | Not measured |
| EVM | Error of the transmitted symbols | 3GPP limit for each modulation [40] | Not measured |
| **Adaptation** | | | |
| Context accuracy | Difference between set and measured values | 10% for delay and Doppler, 1 dB for SINR | Within 2 ns, 4 Hz and 0.7 dB in the WI-2 check |
| Reaction time | From a poor link to the robust waveform | At most 10 ms, two TDD periods | Median 3 ms, slowest 15 ms after the limit is crossed |
| Unneeded fallback | Share of decisions that leave the normal waveform on a good link | Below 1% | 2% (4 of 200) |
| Signaling cost | Extra bits for each grant and activation | 1 to 2 bits in each grant | Design only |
| Generalization | Loss on unseen profiles and speeds | Never worse than the robust standard waveform | Data sets ready |
| **System** | | | |
| Decoder latency | Longest time for one slot | Below 3.5 ms with 7D1S2U, see [Frame structure](#frame-structure) | No decoder yet |
| Handover interruption of the feature | Time until the adaptive waveform is active again | Open | Design only |
| Energy per bit | Device and base station energy for each delivered bit | Not higher than standard OFDM | Not measured |

**Two KPIs already miss their proposed target:** the slowest reaction time and the unneeded fallback. Both come from noisy single-slot measurements, see limitation 10 in [Limitations](#limitations).

**How KPIs are reported**

* Separately for low, medium and high mobility, for each multipath profile, and for low, medium and high [cell load](#cell-load).
* Always with the poor channels, never only as an average.
* With the number of simulated blocks and a confidence interval.
* The formula for net throughput is in the [Experiment plan](#experiment-plan).

# Evidence and facts

Every number in this document belongs to one of these classes:

| Class | Meaning | How far to trust it |
|---|---|---|
| **Specified** | From a 3GPP document | Fixed value for that release |
| **Published** | From a paper or company report | Valid for the conditions of that source |
| **Simulated here** | From a script in this repository | Repeatable with the given seed. Models, not a real radio |
| **Calculated here** | From a formula in this repository | An ideal limit |
| **Assumed** | A provisional setting in `configs/` | Must be confirmed |
| **Not proven** | A hypothesis | No result yet |

**What is known today**

| Statement | Class | Source |
|---|---|---|
| The best number of pilots changes with mobility | Calculated here | Figure 1 |
| The context can be measured from noisy signals above about 10 dB SINR | Simulated here | Figure 2 |
| Doppler and long multipath limit standard OFDM even without noise | Simulated here | Figure 3 |
| DFT-s-OFDM has about 3 dB lower PAPR than CP-OFDM with one layer | Simulated here | Figure 4 |
| Removing pilots pays off only with a small SINR loss | Calculated here | Figure 5 |
| The agent leaves the normal waveform about 3 ms after a sudden blockage makes the link poor | Simulated here | `scripts/check_blockage.py` |
| Learned modulation helps at high Doppler and little at low Doppler | Published | [10] |
| Learned waveforms can remove pilots with 7% more throughput | Published | [3] |
| **An adaptive learned waveform beats adapted standard OFDM** | **Not proven** | WI-6 |

**Figure 1: the best standard setting depends on the channel.** This is the main reason for the project. A slow device needs 1 pilot symbol, a medium one 2, and a fast one 3.

![Best number of DM-RS symbols for each speed and SINR](docs/figures/adaptation_need.svg)

At 100 m/s, 3 pilot symbols instead of the usual 2 give 8% more at 10 dB SINR and 35% more at 20 dB. At 3 m/s, 1 symbol gives 3 to 7% more. The delay spread changes these values only slightly. The numbers are ideal limits for a receiver that knows the channel statistics. A separate random simulation of 12 cases agrees within about 1.3%.

**Figure 2: the measured context matches the settings.**

![Set and measured delay spread, Doppler and SINR](docs/figures/context_accuracy.svg)

**Figure 3: highest SINR that standard CP-OFDM can reach without any noise.**

![SINR limit for five channels](docs/figures/sinr_ceiling.svg)

**Figure 4: PAPR of the two standard waveforms.** Lower is better. The advantage of DFT-s-OFDM shrinks with more layers or frequent changes of the antenna weights.

![PAPR of CP-OFDM and DFT-s-OFDM](docs/figures/papr.svg)

**Figure 5: how much SINR a waveform may lose before the saved resources are used up.**

![Allowed SINR loss for three savings](docs/figures/allowed_loss.svg)

All figures are created by `scripts/make_figures.py` from the output of the check scripts, so they cannot differ from the code.

**Have the papers been read?** At first the design was based on abstracts and 3GPP documents. The five closest papers have now been checked in their full text, by reading the main sections and searching the rest. This corrected one important statement about ModNet, see [Research gap](#research-gap). Titles and links of all arXiv references were compared with arXiv. The other papers are still known mainly from their abstracts (WI-1).

# Limitations

**Fixed step by step**

| # | Limitation found | What was done |
|---|---|---|
| 1 | Only one multipath profile (TDL-C) | All five TDL profiles of TR 38.901 are available. TDL-A, C and D are for training, TDL-B and E are kept unseen |
| 2 | Every symbol had the same CP | The first symbol of a slot now has the longer standard CP, so a slot lasts exactly 0.5 ms |
| 3 | The channel strength never changed suddenly | A blockage model, and a test of the complete loop with the agent |
| 4 | The agent did not know about handover, beam changes or model drift | A new rule: standard OFDM until the link is confirmed |
| 5 | The context estimate crashed when the signal was lost | It now reports an invalid value, and the agent falls back |
| 6 | The closest papers were known only from abstracts | Full texts checked, one error corrected |

**Still open**

| # | Limitation | Effect | Planned in |
|---|---|---|---|
| 7 | **No learned waveform exists** | The main idea is not proven | WI-5, WI-6 |
| 8 | No coding, DM-RS or receiver yet | No BLER or real throughput | WI-3 |
| 9 | No neural receiver | The learned gain cannot be separated from the receiver gain | WI-4 |
| 10 | One measurement in one slot is noisy | In the blockage test, 4 of 200 decisions left the normal waveform without need, and one return took 205 ms. Averaging several slots should help | WI-7 |
| 11 | Doppler is underestimated with a strong direct path | TDL-D and TDL-E show 18 to 19 Hz instead of 350 Hz. The direct path only shifts the frequency, which synchronization can remove, but the effect on the waveform choice must be tested | WI-6 |
| 12 | Delay and Doppler are unreliable at low SINR | The agent uses SINR first | WI-7 |
| 13 | 1 × 1 antennas, no angles | No beamforming or MU-MIMO results | WI-2, WI-13 |
| 14 | One interfering cell with the same speed and a constant level | Real interference changes faster | WI-7 |
| 15 | Simple amplifier model without memory | ACLR results will be optimistic | WI-5 |
| 16 | No TDD pattern, cell load or handover in the simulation | Timing gains are only calculated | WI-7 |
| 17 | C++ covers only the timing values | No real-time L1 | WI-11 |
| 18 | The Docker image has not been built | Training environment not confirmed | Needs a computer with Docker |
| 19 | PAPR and ACLR limits are not set | Training of WI-5 cannot start | Decision needed |
| 20 | No comparison with Sionna | The channel is checked only against theory | WI-2 |
| 21 | No radio hardware or measured data | Results are simulation only | WI-9 |

# L1 and L2 impact summary

This is the complete list of L1 and L2 parts and what the adaptive waveform changes in each. **High** means new design work, **medium** means an extension, **low** means a check or a parameter, and **none** means it stays as it is.

**Diagram 6: L2 and L1 in the uplink base station.** Orange parts are new or strongly changed, green parts carry measurements, blue parts stay or change little.

![L2 and L1 in the uplink base station](docs/diagrams/06-l2-and-l1-in-the-uplink-base-station.png)


**L1 by physical channel and signal**

| Channel or signal | Impact | What changes |
|---|---|---|
| PUSCH, uplink data | High | First target. Learned symbols, fewer pilots, neural decoder |
| PDSCH, downlink data | High, later | Same changes, but the neural decoder runs in the device |
| PUCCH, uplink control | None | Stays standard, because it carries HARQ feedback and must be reliable |
| PDCCH, downlink control | Low | Stays standard, with 1 to 2 more bits in the grant |
| PRACH, random access | None | Used before any waveform is agreed |
| SSB with broadcast channel | None | Needed for initial access |
| DM-RS | High | Fewer, superimposed or no pilots, changed step by step |
| PT-RS | Medium | Must stay if DM-RS is reduced and phase noise is significant |
| SRS | Medium | Kept, and used additionally for delay, Doppler and SINR context |
| CSI-RS | Low | Kept for the downlink phase |

**L1 by function**

| Function | Impact | What changes | Details |
|---|---|---|---|
| Transport block CRC, LDPC, rate matching | None | Unchanged | [Coding](#channel-coding-soft-bits-and-harq) |
| Scrambling | Low | Kept before the encoder, so coded bits stay random | [L1 chain](#what-changes-in-the-l1-chain) |
| Modulation mapping | High | Replaced by the neural encoder | [Autoencoder](#neural-autoencoder-encoder-and-decoder) |
| Layer mapping and precoding | Medium | Unchanged method. Spreading stays inside one precoding group | [Beamforming](#impact-on-l1-beamforming) |
| Transform precoding | Medium | One of the waveform choices | [3GPP starting point](#a-useful-starting-point-5g-can-already-switch-uplink-waveforms) |
| Resource mapping | High | Variable grid with masks for pilots and control bits | [Procedures](#physical-layer-procedures-and-the-neural-code) |
| OFDM modulation and CP | Low | Unchanged. CP length only as a later option | [Numerology](#numerology-and-timing) |
| Power amplifier and RF limits | High | New EVM and power reduction values must be measured | [RF](#synchronization-and-rf-impairments), [link budget](#link-budget) |
| Synchronization and timing advance | Medium | Fewer pilots for tracking, less CP margin | [RF](#synchronization-and-rf-impairments) |
| Channel estimation, equalization, demapping | High | Replaced by the neural decoder | [Neural receivers](#neural-receiver-progress) |
| Interference rejection | High | Must handle standard and learned interference | [MU-MIMO](#mu-mimo-configuration) |
| HARQ soft combining | Medium | Method unchanged, soft bits must be calibrated | [Coding](#channel-coding-soft-bits-and-harq) |
| Uplink power control and headroom | Medium | Required SINR and power reduction for each waveform | [Link budget](#link-budget) |
| Link and beam recovery | Medium | Return to standard OFDM, then measure again | [Procedures](#physical-layer-procedures-and-the-neural-code) |
| Processing time and memory | High | Neural decoding for each slot, and a full slot must be stored first | [Timing](#k2-tti-and-timing) |

**L2 by function**

| Function | Impact | What changes | Details |
|---|---|---|---|
| Scheduler | High | Chooses waveform, MCS, resources and K2 together, within the decoder capacity | [Scheduler](#scheduler-view) |
| Waveform control agent | New | Learns which waveform suits which link | [Agent](#waveform-control-agent) |
| Link adaptation | High | Tables and offsets for each waveform | [Link adaptation](#link-adaptation) |
| Transport block size | Medium | Uses the real pilot overhead | [Link adaptation](#link-adaptation) |
| HARQ processes | High | Store waveform index and pair ID. Longer decoding uses more processes in parallel | [L2](#impact-on-l2) |
| Code block group retransmission | Medium | Only failed parts are sent again. The waveform must stay the same, and spreading should not mix different groups | [L2](#impact-on-l2) |
| MAC control elements | Medium | New activation command for the waveform list | [Signaling](#signaling-from-l3-to-l2-to-l1) |
| Power headroom report | Medium | A value for each active waveform | [Link budget](#link-budget) |
| Buffer status report | Low | Format unchanged, used to decide whether a learned waveform is worthwhile | [Scheduler](#scheduler-view) |
| Logical channel priority | Low | Urgent or control traffic can be limited to standard OFDM | [Agent](#waveform-control-agent) |
| Configured grant | Medium | Fixed robust waveform until reactivation | [Procedures](#physical-layer-procedures-and-the-neural-code) |
| Carrier aggregation | Medium | Each carrier has its own context, waveform and HARQ state, but device power and decoder capacity are shared | [Scheduler](#scheduler-view) |
| Bandwidth part switch | Medium | The waveform index is valid for one bandwidth part | [Procedures](#physical-layer-procedures-and-the-neural-code) |
| Discontinuous reception | Low | Context is outdated after a long sleep | [L2](#impact-on-l2) |
| Random access | None | Standard OFDM | [Procedures](#physical-layer-procedures-and-the-neural-code) |
| RLC | Low | Format unchanged. Block sizes change after a waveform switch, so more segmentation is possible. More residual errors cause RLC retransmissions | [L2](#impact-on-l2) |
| PDCP | None | Unchanged. Reordering delay should be watched | [L2](#impact-on-l2) |

Interfaces between these parts, and towards other units, are listed in [Impact on interfaces](#impact-on-interfaces).

# Channel impacts

"Channel" has two meanings here: the **5G channels** that carry data and control, and the **radio channel** between the antennas. Both are listed completely.

## Uplink channels: PUSCH, PUCCH and PRACH

**Diagram 7: which uplink channel may use the adaptive waveform.**

![which uplink channel may use the adaptive waveform](docs/diagrams/07-which-uplink-channel-may-use-the-adaptive-wavefo.png)


| | PUSCH | PUCCH | PRACH |
|---|---|---|---|
| Carries | User data, and control bits if both fall together | HARQ feedback, scheduling requests, channel reports | Preamble for first access, handover and recovery |
| Impact | **High** | **None on the waveform**, medium on planning | **None on the waveform**, low on planning |
| May use a learned waveform | Yes | No | No |
| Reason | Large blocks, protected by LDPC and HARQ | Very few bits without retransmission. An error disturbs the whole link | Sent before both ends have agreed on anything |

### PUSCH

| Part of PUSCH | Impact | What changes |
|---|---|---|
| Modulation | High | The neural encoder replaces QAM mapping |
| DM-RS | High | From 2 symbols towards fewer or none, step by step |
| PT-RS | Medium | Must stay if phase noise is significant and DM-RS is reduced |
| Coding and HARQ | Low | LDPC is unchanged. All copies of a block use the same waveform |
| Control bits on PUSCH | High | Their positions depend on DM-RS. They stay on standard symbols, outside the learned part |
| Resource allocation | Medium | The encoder must work for any number of resource blocks and for fewer than 14 symbols |
| Frequency hopping | Medium | The channel is new after the hop, so each part needs its own reference |
| Repetition | Medium | Same waveform in all repetitions |
| Msg3 (first message after PRACH) | None | Always standard, because the feature is not configured yet |
| Configured grant | Medium | No grant means no index, so the waveform is fixed at activation |
| Power control | Medium | Another power reduction and required SINR for each waveform |

### PUCCH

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

### PRACH

PRACH sends a fixed sequence of 839 values in long formats or 139 values in the usual short formats [36]. The base station searches for it without knowing the device, so any change would break access for all devices.

* **First access.** PRACH, Msg3 and all messages up to the RRC configuration use the standard.
* **Recovery.** After a lost connection or failed beam, PRACH starts the link again. The adaptive waveform stays off until the link is confirmed.
* **Handover.** Access to the new cell normally starts with PRACH. See [Mobility and handover](#mobility-and-handover).
* **Neighbouring PUSCH.** Leakage from a learned PUSCH next to PRACH could cause missed or false preambles. The test is the same as for PUCCH.
* **Timing.** PRACH gives the first timing correction. Learned waveforms without CP need more accurate timing than PRACH alone provides.

## Downlink channels and all signals

| Channel or signal | Impact | Rule |
|---|---|---|
| PDSCH, downlink data | High, later phase | Same changes as PUSCH, but the neural decoder runs in the device |
| PDCCH, downlink control | Low | Standard waveform. The grant gets a waveform index of 1 to 2 bits |
| PBCH and synchronization signals (SSB) | None | Needed before access |
| SRS | Medium | Standard signal, also used to measure the context |
| CSI-RS | Low | Standard signal, used for the downlink context |
| DM-RS and PT-RS | High and medium | See PUSCH |

| Higher-layer channel | Impact |
|---|---|
| Transport channel UL-SCH (uplink data), later DL-SCH | Same coding. The waveform is stored with each HARQ process |
| Random access, broadcast and paging channels | None |
| Logical channels for signaling (CCCH, DCCH) | Prefer standard OFDM, because signaling must arrive |
| Logical channel for user data (DTCH) | May use the adaptive waveform |

## Radio channel effects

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

# Why it is needed?

AI-native adaptive waveforms extend fixed OFDM (Orthogonal Frequency-Division Multiplexing) configurations with real-time, neural-network-generated physical layers tailored to 
immediate varying channel conditions. Instead of relying on a rigid, predefined mathematical grids, an **AI transceiver** constructs custom waveforms over the air based on real time multipath 
profiles and mobility indexes.

## What the channel does to the waveform

The two conditioning inputs, multipath and mobility, each break a different assumption that OFDM depends on.

| Channel property | Measure | Useful approximation | Effect on OFDM |
|---|---|---|---|
| Multipath | RMS delay spread $\tau_{rms}$ | Coherence bandwidth $B_c \propto 1/\tau_{rms}$ | Needs a cyclic prefix (CP) to prevent inter-symbol interference, and enough pilots in frequency |
| Mobility | Maximum Doppler shift $f_D = v f_c / c$ | Coherence time $T_c \propto 1/f_D$ | Causes inter-carrier interference (ICI), and needs enough pilots in time |

For example, a speed of 100 m/s at a 2 GHz carrier gives $f_D \approx 667$ Hz, which is about 4.4% of a 15 kHz subcarrier spacing.

The CP and the pilots are overhead that a fixed design must size for difficult channels. An adaptive waveform tries to spend only what the current channel requires. Published results support parts of this argument:

* Learned constellations with a neural receiver removed orthogonal pilots at the same bit error rate, with about 7% higher throughput [3].
* Removing both the CP and the pilots gave at least 18% higher throughput than a baseline that uses both. Against a system that already had a neural receiver with pilots but no CP, the gain was at least 4% [4].
* On a 3GPP multipath channel, a learned waveform reached competitive or higher rates than OFDM, with 10 dB lower adjacent channel leakage ratio (ACLR) and 2 dB lower peak-to-average power ratio (PAPR) [1].

There is also evidence for caution. With imperfect channel knowledge, the constellation shaping gains seen on simple noise-only channels vanish [3]. The choice of OFDM has support as well: a 2026 study with a more realistic channel model found that tuned OFDM and DFT-s-OFDM can give better reliability and more stable performance than non-OFDM alternatives [16].

# How managed today?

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

## Published evidence for these features

Both features adapt how OFDM is used. Neither one learns the transmitted OFDM signal itself, and that is the gap this project addresses.

| Feature | What the sources report |
|---|---|
| AI-native link adaptation | Ericsson reports about 10% average spectral efficiency gain over rule-based link adaptation in live trials, with 25% at certain sites. Throughput gains are up to 20% across sites and reach 50% at the high end [27]. A Cloud RAN proof of concept with AT&T on Intel Xeon 6 reported up to 20% higher throughput [28]. |
| AI-managed beamforming | A trade press report on a T-Mobile US trial gives about 16% higher downlink user throughput and 12% better spectral efficiency [29]. |

> **Evidence note.** These are vendor or operator figures, not independent benchmarks. The 10% and 20% figures above match Ericsson's published claims. The statement that beamforming doubles capacity for high-traffic users could not be confirmed from a source that gives a baseline and test conditions, so it needs a citation before publication.

# Core Architecture & Mechanism needed

* **E2E Autoencoder Transceivers**: The physical layer is modeled as a deep neural network where the transmitter acts as an encoder and the receiver acts as a decoder.
  The wireless channel (incorporating fading, Doppler shift, and noise) is treated as a non-trainable intermediate layer during training.
  
* **Context-Aware Conditioning**: Real-time Channel State Information (CSI)—specifically delay spread (multipath) and Doppler spread (mobility)—is fed as conditioning inputs
  into the neural transmitter. The AI dynamically shapes the waveform's time-frequency localization on the fly.
  
* **Over-the-Air (OTA) Adaptation**: Because the channel varies continuously in dynamic manner, the transmitter and receiver synchronize their **neural weights** or **latent
  representations** using lightweight control signaling or shared online meta-learning.

## Neural autoencoder: encoder and decoder

An autoencoder is two neural networks trained together: an **encoder** that produces a representation, and a **decoder** that recovers the input from it. In this project the radio channel sits between them, so the representation must survive fading, Doppler, interference and noise.

This differs from an autoencoder for images, which *compresses* data. Here the encoder makes the signal *robust*.

**Diagram 8: training and operation.**

![training and operation](docs/diagrams/08-training-and-operation.png)


| | Neural encoder $f_\theta$ | Neural decoder $g_\phi$ |
|---|---|---|
| Location, uplink | Device | Base station |
| Location, downlink | Base station | Device |
| Input | Coded bits and the waveform index | Received OFDM grid, remaining pilots and the waveform index |
| Output | One complex symbol per grid position, with normalized power | One soft bit (LLR) for each coded bit |
| Grid in the current configuration | 612 subcarriers × 14 symbols | The same grid, for each receive antenna or beam |
| Replaces | QAM mapping, and possibly pilots | Channel estimation, equalization and demapping |
| Does not replace | LDPC encoder, OFDM modulator, beamforming | LDPC decoder, HARQ combining, synchronization |
| Proposed first design | Learned constellation table for each waveform index, then a small convolutional network | Convolutional residual network over time and frequency |
| Main limit | Device power and complexity, PAPR and EVM | Processing time |

**Training loss.** Both networks minimize the binary cross-entropy between transmitted and estimated bits. Lower cross-entropy means a higher bit-wise mutual information, the rate that a conventional LDPC system can use [45].

**The gradient problem.** The encoder learns only if the gradient can pass back through the channel. A simulated channel allows this. A real channel does not, so over-the-air training needs one of these methods:

* Train in simulation, then fine-tune only the decoder on real data [6].
* Estimate the encoder gradient from transmissions and feedback [7].
* Use meta-learning to adapt with few pilots [8], [9].

**One-sided and two-sided use**

| Option | Learned part | Standard impact |
|---|---|---|
| Neural decoder only (WI-4) | Receiver | Can work with the standard transmitted signal |
| Autoencoder (WI-5 and WI-6) | Encoder and decoder | Both ends need matching versions and signaling |

## Research that supports each mechanism

**E2E autoencoder transceivers**

* O'Shea and Hoydis introduced the view of a communication system as an autoencoder, with transmitter and receiver optimized jointly [5].
* Dörner et al. built a link made only of neural networks on software-defined radios. It came within about 1 dB of a practical baseline over the air. They identified the *missing channel gradient* as a main obstacle [6].
* Treating the channel as a fixed layer requires a differentiable channel model. Ait Aoudia and Hoydis removed that requirement by training the transmitter with an approximate gradient, and showed it working on real radio hardware [7].

**Context-aware conditioning**

* ModNet uses channel matrices as input to a network that designs the modulation. It outperformed OFDM in simulated high-mobility channels [11]. **Correction after reading the full paper:** the training deliberately ends with *one fixed modulation for all channels*, so ModNet does not adapt during operation. It also replaces the OFDM waveform, so it is outside the scope of this project.
* DeepOFDM adds a small convolutional modulator to OFDM, trained jointly with a neural receiver. It improves block error rate and goodput at high Doppler, with sparse pilots or none, and stays compatible with FFT-based processing. Its over-the-air test used two software-defined radios about 5 m apart indoors, with no mobility [10].

**Over-the-air adaptation**

* Online meta-learning reduces the pilots needed to adapt to a new channel, with a feedback link needed only during meta-training [8].
* OML-CAE extends few-pilot online adaptation to channels that change over time [9].
* A lightweight channel adapter updates only a small set of parameters instead of the whole transceiver, in a pilot-free and CP-free design [13].

These options differ in what must be exchanged over the air:

| Adaptation method | What changes at run time | Main cost |
|---|---|---|
| Conditioning on CSI | Only the input to a fixed network | CSI feedback, sensitive to outdated CSI |
| OFDM configuration switching | An index to a known OFDM configuration | Few signaling bits, limited flexibility |
| Channel adapter | A small set of parameters | Pilots and some online computation |
| Meta-learning | Network weights, in a few steps | Pilots, computation, and keeping both ends consistent |

---

# One step: 
* **Deep Learning Component Replacement**: To replace traditionally engineered blocks (such as
  __channel estimation__, __equalization__, __demodulation__ and __bit-level interleaving__)
  with E2E trained Neural Networks (Release 19 Neural Receiver).
  
* **Comparison needed**: Legacy OFDM vs. AI-Native Adaptive Waveform.
   

## Neural receiver progress

The neural receiver is a practical first step because it can work without changing the transmitted signal.

| Work | Result | Validation |
|---|---|---|
| DeepRx [17] | Replaces the receiver chain from frequency-domain signal to soft bits, and outperforms traditional methods | Simulation with 3GPP channel models |
| Multi-user MIMO neural receiver [18] | Within 1 dB of an LMMSE and K-best baseline at much lower complexity | Hardware in the loop |
| Real-time neural receiver [19] | Inference under 1 ms on an NVIDIA A100 GPU, with less than 0.7 dB loss from the latency limit | Link simulation and GPU inference timing |
| Site-specific fine-tuning [20] | Substantial error-rate improvement from real 5G NR measurements, including high-mobility outdoor data | Over-the-air data |
| Digital twin-trained receiver [21] | 16.2 Mb/s at a non-line-of-sight corner, against 4.1 Mb/s for the conventional receiver and 2.4 Mb/s for a 3GPP-trained neural receiver | Over the air with USRP B210 radios |

The last result also carries a warning: a neural receiver trained on generic channels performed worse than the conventional one at that location.

> **Evidence note.** The sources reviewed describe the Release 19 air-interface AI/ML work as covering beam management, positioning and CSI prediction [24], [25]. No source was found that lists a neural receiver as a Release 19 feature. The label "Release 19 Neural Receiver" should be checked against the 3GPP work item before it is cited.

## Comparison: legacy OFDM and AI-native adaptive waveform

| Aspect | Legacy OFDM | AI-native adaptive waveform | Status of the evidence |
|---|---|---|---|
| Waveform | Fixed Fourier basis with configurable numerology | Learned, or selected from the channel state | Shown in simulation [1], [11] |
| Multipath handling | Cyclic prefix | Learned constellation and receiver, CP can be removed | At least 18% throughput gain over a pilot and CP baseline [4] |
| Channel estimation | Dedicated pilots | Fewer pilots, superimposed pilots or none | About 7% throughput gain [3] |
| High mobility | ICI and unreliable channel estimates | Learned time-frequency spreading | Improved block error rate and goodput [10] |
| PAPR and ACLR | High PAPR, handled by separate techniques | Included as training constraints | 10 dB lower ACLR and 2 dB lower PAPR [1] |
| Adaptation | Modulation and coding, numerology, beams | The waveform as well | Few-pilot adaptation shown [8], [9] |
| Complexity | Low, based on the FFT | Depends on the network, and may need an accelerator | Under 1 ms shown for a receiver on an A100 GPU [19] |
| Behaviour outside the design conditions | Well understood | Can degrade on unseen channels | Seen over the air [21] |
| Standardization | 4G, 5G and the 6G baseline | None found for a fully learned waveform | See [Future design?](#future-design) |

In this project, the adaptive waveform in the third column stays within the OFDM category. DFT-s-OFDM is a second conventional reference, because it is supported next to CP-OFDM in the 6G uplink [22].

> **Out of scope.** OTFS and AFDM are reported to be more robust to ICI than OFDM [15], and earlier work covers AFDM design [14] and switching between OTFS and OFDM [12]. They are listed only as background. OTFS can be reconsidered if vendor hardware support is confirmed.

# L1 impact

An adaptive waveform changes the core of the physical layer (L1). This section goes through the L1 chain, states what changes, and sets the rules this project follows. Values come from the 3GPP specifications. Statements marked **Project rule** are design choices of this project.

## What changes in the L1 chain

**Diagram 9: the L1 chain.** Orange blocks change, blue blocks stay standard.

![the L1 chain](docs/diagrams/09-the-l1-chain.png)


DFT-s-OFDM adds one more standard step, transform precoding, before the precoding block. Modulation mapping can become a learned constellation or learned time-frequency spreading. Pilots can become sparser, superimposed on data, or absent. The receiver must still deliver valid soft bits (LLRs) to HARQ and LDPC.

| L1 function | Impact | What has to be solved |
|---|---|---|
| CRC, LDPC, rate matching | None | The neural receiver must output valid soft bits for the existing decoder |
| Modulation mapping | High | The constellation is no longer standard QAM, and both ends must use the same one |
| DM-RS and channel estimation | High | Less pilot overhead, but other functions also rely on DM-RS |
| HARQ | High | Combining retransmissions that may use different waveforms |
| Link adaptation (CQI and MCS) | High | Existing tables assume standard modulation |
| Beamforming, precoding and layers | High | Pilots, context, per-antenna PAPR and interference all depend on the beam. See [Impact on L1 beamforming](#impact-on-l1-beamforming) |
| Synchronization and frequency offset | Medium | Removing pilots also removes a tracking reference |
| RF transmit quality | High | EVM, ACLR and PAPR must be met by a learned signal |
| Processing time | High | Inference must fit the L1 deadline |
| Control channels and initial access | None, by rule | Must work before any waveform context is agreed |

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

**Diagram 10: from the radio frame to the uplink slot.** The orange slots can carry the adaptive waveform.

![from the radio frame to the uplink slot](docs/diagrams/10-from-the-radio-frame-to-the-uplink-slot.png)


**What the pattern means for the adaptive waveform**

| Topic | Effect of 7D1S2U |
|---|---|
| Uplink share | 2 of 10 slots carry full uplink data, so uplink throughput is about one fifth of the value for a continuous uplink |
| K2 | Grants come from slots 0 to 7. A grant in slot 7 needs K2 = 1 for slot 8 and K2 = 2 for slot 9. A grant in slot 0 needs K2 = 8 or 9. K2 = 0 cannot reach a full uplink slot |
| Neural decoder time | If the next grant is sent in slot 7 of the next pattern, 7 slots (3.5 ms) lie between slot 9 and that grant. Decoding within this time adds no extra delay |
| Age of the context | Uplink measurements come in groups 5 ms apart. This fits statistics, but not instantaneous CSI at high speed |
| Special slot | Its 4 uplink symbols can carry SRS. They stay standard and carry no learned waveform |
| Interference | Neighbouring cells are assumed to use the same pattern at the same time, so interference comes from other uplink devices |

**What the code does today**

* It simulates separate uplink slots. There is no downlink, guard period or TDD pattern yet. The pattern is needed for WI-7.
* All 14 symbols carry known QPSK symbols for the channel checks. The DM-RS layout above is needed for WI-3.
* The CP has 72 samples (2.34 µs). The first symbol of each slot has 88 samples (2.86 µs), as in the standard at 30 kHz [36], so a slot lasts exactly 0.5 ms.

> **Project rule.** The waveform changes only between uplink slots. The frame, slot and symbol timing always stay standard, so legacy devices can share the carrier.

## Reference signals

* **DM-RS** supports demodulation. The PUSCH tables define up to three additional DM-RS positions in a slot for mobility [36]. This is the main overhead that learned schemes reduce.
* **PT-RS** tracks phase noise, and has a separate design for DFT-s-OFDM [36].
* **CSI-RS and SRS** measure the channel for link adaptation and beamforming. They are also the natural source of the delay and Doppler context.

If DM-RS is removed, its side uses need another solution: timing and frequency tracking, interference estimation, and separating users or layers.

> **Project rule.** CSI-RS and SRS are kept. DM-RS is reduced step by step: standard, sparse, superimposed, then none. Each step is reported separately.

## Channel coding, soft bits and HARQ

* 5G NR uses LDPC codes for data and polar codes for downlink control information. LDPC has two base graphs, with maximum code block sizes of 8448 and 3840 bits [37].
* Training on bit-wise mutual information allows a learned transmitter and receiver to work with a conventional bit-metric decoder [45]. DeepRx outputs soft bits compatible with 5G channel coding [17].
* Rate matching defines four redundancy versions [37]. A device supports up to 16 downlink HARQ processes per cell, or 32 subject to its capability [38].

HARQ combining adds soft bits from several transmissions. It still works when the waveform changes between them, but only if the soft bits are correctly scaled.

> **Project rule.** Channel coding stays unchanged. Soft-bit calibration is tested, and results are reported for the first transmission and after HARQ combining.

## Link adaptation

**Short answer.** Today, link adaptation chooses *how much data* to send on a fixed waveform. Here it must choose the waveform *and* the amount of data together, because each waveform needs a different SINR for the same data rate.

**How it works today**

* **Inner loop.** In the downlink, the device reports a CQI. For the standard tables used with normal data traffic, it is the highest CQI whose block error probability does not exceed 10% [38]. In the uplink, the base station measures the SINR itself.
* **Outer loop (OLLA).** A correction offset is adjusted from the ACK and NACK results to reach the block error target [27]. For a 10% target, one NACK lowers the offset nine times as much as one ACK raises it.

**Diagram 11: joint waveform and MCS selection.**

![joint waveform and MCS selection](docs/diagrams/11-joint-waveform-and-mcs-selection.png)


**What changes**

| Part | Today | With the adaptive waveform | Project rule |
|---|---|---|---|
| SINR-to-BLER mapping | One set of tables for standard QAM | One set for each waveform and model version | Measure a table for each waveform |
| CQI meaning | Assumes standard modulation | Not valid for a learned constellation | Convert the SINR with the table of the selected waveform. Start with the uplink, which needs no CQI |
| SINR after the receiver | Calculated from the equalizer | A neural decoder has no separate equalizer output | Estimate link quality from the soft bits, after checking their calibration |
| Outer loop | One offset | An offset learned on one waveform is wrong for another | Keep a separate offset per waveform, and restore it after a switch |
| Modulation order | QPSK to 1024QAM | The learned constellation has the same number of bits per symbol | Keep the MCS index and code rate unchanged |
| Transport block size | Subtracts DM-RS overhead | Fewer pilots leave more room for data | Update the overhead used in the calculation, as explained below |
| HARQ | Same modulation family | The retransmission may prefer another waveform | Keep the waveform for all transmissions of one block |
| Outdated reports | The MCS is wrong at high speed | The waveform may be wrong as well | Choose the waveform from slow statistics, and rely on the outer loop at high speed |

**Selection rule.** For each waveform $w$ and MCS $m$, choose the pair with the highest expected rate:

$$(w^*, m^*) = \arg\max_{w, m} \; R_{w,m} \left(1 - \text{BLER}_{w,m}\left(\text{SINR} + \Delta_w\right)\right) \quad \text{subject to} \quad \text{BLER}_{w,m} \le 0.1$$

$R_{w,m}$ is the data rate after pilot and signaling overhead, and $\Delta_w$ is the outer loop offset for waveform $w$. In practice $w$ changes slowly and $m$ can change in every slot.

**Pilot savings need a larger transport block.** 5G calculates the transport block size from the resource elements left after DM-RS, multiplied by code rate, modulation order and number of layers [38]. If the calculation still assumes standard DM-RS, removing pilots only lowers the effective code rate. That improves reliability but does not increase the peak rate. For example, going from 2 full DM-RS symbols in a 14-symbol slot to none raises the data positions from 12 to 14 symbols, at most 16.7% more.

**With beamforming and MU-MIMO.** The SINR changes when the beam or the paired users change. The number of layers, the pairing, the waveform and the MCS are then linked. To keep the search small, they are decided in this order: beam and pairing, layers, waveform, MCS.

**Relation to AI-native link adaptation.** The method described in [How managed today?](#how-managed-today) predicts the best MCS for a standard OFDM waveform. It is a strong baseline, and it could be extended with the waveform index as one more choice. The two gains must be reported separately, otherwise a better MCS prediction could be mistaken for a waveform gain.

**What to test**

* Standard OFDM and the adaptive waveform, both with the *same* link adaptation method
* Ideal MCS selection, to show the waveform gain alone, and then real selection with delay
* Time needed to reach the 10% target again after a waveform switch
* Unwanted switching back and forth when two waveforms perform almost equally. A minimum gain and a minimum hold time prevent this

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

![where beamforming and the waveform meet](docs/diagrams/12-where-beamforming-and-the-waveform-meet.png)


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

![control loops, from slowest to fastest](docs/diagrams/13-control-loops-from-slowest-to-fastest.png)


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

## Link budget

**Short answer.** The adaptive waveform changes two entries of the link budget: how much power the transmitter can really use, and how much SINR the receiver needs. Path loss, noise and antenna gain stay the same.

$$PL_{max} = \underbrace{P_{max} - MPR}_{\text{waveform}} + G_{tx} + G_{rx} + G_{array} - \left(N + \Delta_I\right) - \underbrace{SINR_{req}}_{\text{waveform}} - M_{shadow}$$

$MPR$ is the maximum power reduction, $N$ the noise power including the receiver noise figure, $\Delta_I$ the noise rise caused by interference, and $M_{shadow}$ the shadowing margin. The gain of a waveform over a reference, in dB, is therefore

$$G_{waveform} = \left(MPR_{ref} - MPR_{new}\right) + \left(SINR_{req,ref} - SINR_{req,new}\right)$$

**Diagram 14: where the waveform enters the budget.**

![where the waveform enters the budget](docs/diagrams/14-where-the-waveform-enters-the-budget.png)


**What the waveform changes**

| Budget entry | Effect of the adaptive waveform |
|---|---|
| Usable transmit power | A lower PAPR can allow less power reduction. The real limit is set by EVM, ACLR and emission rules, so a PAPR gain does not convert fully into power |
| Required SINR | Can fall through better channel estimation, tolerance to Doppler and better detection. Can rise if the model meets an unknown channel |
| Pilot energy | At a fixed amount of data, using 2 pilot symbols of 14 for data instead gives up to 0.67 dB more energy per bit |
| CP energy | Removing the CP saves up to 0.30 dB in the current configuration, if the receiver can handle the extra interference between symbols |
| Array gain | Unchanged, as long as removing pilots does not weaken channel knowledge |
| Noise, path loss, shadowing | Unchanged |

**Example: uplink with standard waveforms.** 3GPP already allows different power reductions for the two standard waveforms. For a power class 3 device (23 dBm) with QPSK and an outer allocation, the limit is 3 dB for CP-OFDM and 1 dB for DFT-s-OFDM [40].

| Entry | CP-OFDM | DFT-s-OFDM | Source |
|---|---|---|---|
| Device power | 23 dBm | 23 dBm | [40] |
| Power reduction (largest allowed) | 3 dB | 1 dB | [40] |
| Radiated power | 20 dBm | 22 dBm | Calculated, 0 dBi antenna assumed |
| Base station element gain | 8 dBi | 8 dBi | [41] |
| Noise in 18.36 MHz | −96.4 dBm | −96.4 dBm | Calculated, 5 dB noise figure assumed |
| Noise rise from interference | 7.0 dB | 7.0 dB | Calculated from the configured 6 dB interference-to-noise ratio |
| Shadowing margin | 7.7 dB | 7.7 dB | Calculated, 90% cell edge reliability assumed, 6 dB deviation [41] |
| Required SINR | 0 dB | 0 dB | **Assumed equal**, to show the power effect alone |
| **Maximum path loss, 1 receive antenna** | **109.7 dB** | **111.7 dB** | Calculated |

| Antenna stage | Range, CP-OFDM | Range, DFT-s-OFDM |
|---|---|---|
| A: 1 receive antenna | 152 m | 171 m |
| B: 8 receive antennas | 259 m | 291 m |
| C: 64 receive antennas | 441 m | 496 m |

Ranges use the urban macro model without line of sight [41], outdoors, with ideal combining over all antennas and the full bandwidth given to one device. They compare waveforms and are **not a coverage prediction**. The values come from `scripts/link_budget.py` and `configs/link_budget.yaml`.

**What a learned waveform would be worth.** No gain is claimed yet. This table only converts a gain in dB, *if it is measured*, into coverage under the same path loss model.

| Total waveform gain | Range | Covered area |
|---|---|---|
| 1 dB | +6% | +13% |
| 2 dB | +13% | +27% |
| 3 dB | +19% | +42% |

DFT-s-OFDM already has a 2 dB power advantage over CP-OFDM in this example. A learned waveform for the cell edge must therefore be compared with **DFT-s-OFDM**, not only with CP-OFDM.

**When the gain is real**

| Situation | Is a waveform gain useful? |
|---|---|
| Uplink, cell edge, limited by device power | Yes, both lower power reduction and lower required SINR help |
| Limited by interference | Only a lower required SINR helps. If every device sends more power, interference rises too |
| Close to the base station | Power is not the limit. The gain appears as a higher MCS |
| Downlink with many beams | Little power gain, because precoding mixes layers. See [Impact on L1 beamforming](#impact-on-l1-beamforming) |
| High speed | A lower required SINR is the main benefit, through tolerance to Doppler |

**Link to waveform selection.** A device limited by power needs low PAPR, while a fast device with power to spare needs Doppler tolerance. Power headroom, which a device already reports to the base station in 5G, is therefore a useful extra input for choosing the waveform. It is a proposed extension of the context, to be tested in WI-7.

> **Project rule.** Every waveform is compared on its *total* link budget gain. The power reduction is found by backing off the amplifier model until EVM, ACLR and emission limits are met. The required SINR is taken at 10% BLER, for the same data rate, with impairments included. 3GPP defines no power reduction for a learned waveform, so this value must be measured.

## Capacity trade-off

**Short answer.** Removing pilots or the CP frees resources, but usually costs some SINR. It pays off only while the SINR loss is smaller than a limit, and that limit is **tight at low SINR**. A power gain is the opposite: it is worth most at low SINR.

The tables show the ideal (Shannon) limit for one antenna and a flat channel, from `scripts/capacity_tradeoff.py`. They are **upper bounds, not simulated throughput**. The baseline is CP-OFDM with 2 DM-RS symbols in a slot of 14.

| SINR | −10 dB | −5 dB | 0 dB | 5 dB | 10 dB | 20 dB |
|---|---|---|---|---|---|---|
| Baseline in one uplink slot (Mbit/s) | 2.0 | 5.8 | 14.7 | 30.2 | 50.8 | 97.8 |

With the proposed [TDD pattern](#frame-structure), the average is about one fifth of these values.

**How much SINR may be lost before the saving is used up**

| Saving | Extra resources | −10 dB | −5 dB | 0 dB | 5 dB | 10 dB | 20 dB |
|---|---|---|---|---|---|---|---|
| 1 pilot symbol instead of 2 | +8.3% | 0.4 dB | 0.4 dB | 0.5 dB | 0.6 dB | 0.9 dB | 1.6 dB |
| No pilots | +16.7% | 0.7 dB | 0.8 dB | 0.9 dB | 1.2 dB | 1.7 dB | 2.9 dB |
| No pilots and no CP | +25.0% | 1.0 dB | 1.1 dB | 1.3 dB | 1.7 dB | 2.4 dB | 4.1 dB |

*Example.* At 0 dB SINR, a waveform without pilots must work with less than 0.9 dB SINR loss. Otherwise the standard waveform carries more data.

**What power and bandwidth are worth**

| Change | −10 dB | −5 dB | 0 dB | 5 dB | 10 dB | 20 dB |
|---|---|---|---|---|---|---|
| 2 dB more power, as with DFT-s-OFDM and QPSK | +54% | +48% | +37% | +26% | +18% | +10% |
| 5 instead of 51 resource blocks, same total power | −28% | −49% | −66% | −76% | −81% | −85% |

The SINR in the last row is the value with 51 blocks. A weak user loses little with few blocks and leaves 46 blocks to others. A strong user should get more blocks.

**The trade-offs in one view**

| Choice | Gain | Cost | Best used when |
|---|---|---|---|
| Fewer pilots | More data symbols | Weaker channel estimate, neural decoder needed | Medium to high SINR |
| No CP | 7% more time | Symbols overlap | Short multipath, or a decoder proven to handle it |
| DFT-s-OFDM | More transmit power | One layer in this project, less flexible | Low SINR, cell edge |
| Lower code rate | Fewer failed blocks | Fewer data bits | Unstable channel |
| More waveforms in the list | Better match to the channel | More signaling, training and tests | Conditions vary widely |
| MU-MIMO | More users on the same resources | Interference between users, orthogonal pilots | High load, separable users |

> **Project rules for capacity**
> * Every learned waveform is compared by net throughput at the *same* transmit power and bandwidth, and its SINR loss is reported next to the limit above.
> * A saving counts only if the scheduler fills the freed resources with data.

## Cell load

**Short answer.** Cell load decides *which* gain matters. In an empty cell, freed resources are not needed, so reliability and device power count. In a full cell, every freed resource carries more data.

**Diagram 15: what to optimize at each load.**

![what to optimize at each load](docs/diagrams/15-what-to-optimize-at-each-load.png)


**Effect of load in numbers**

| Load | 10% | 30% | 60% | 90% |
|---|---|---|---|---|
| Noise rise if the *neighbours* have this load | 1.5 dB | 3.4 dB | 5.3 dB | 6.6 dB |
| *Own* load for the same traffic without pilots, no SINR loss | 9% | 26% | 51% | 77% |
| Relative delay, baseline | 1.1 | 1.4 | 2.5 | 10.0 |
| Relative delay without pilots | 0.9 | 1.2 | 1.8 | 3.7 |

* The noise rise takes the configured interference of 6 dB above noise as the level at 100% neighbour load, and uses the average over time.
* The delay uses a simple queue model (M/M/1), where 1.0 is an empty cell with the baseline. It shows the trend, not a predicted delay.
* The ideal saving of 16.7% hardly changes the delay at 10% load, but cuts it by more than half at 90%.

**What load changes in each part**

| Part | Low load | High load |
|---|---|---|
| Interference | Low on average, but it comes in bursts that are hard to predict | High and more constant, so SINR falls |
| Scheduler | Enough resource blocks for everyone | Waveform gain counts in the user priority |
| Neural decoder capacity | Usually enough | The bottleneck. Remaining users get standard OFDM |
| Link adaptation | SINR margin for interference bursts | Steadier SINR, but lower MCS |
| MU-MIMO | Rarely needed | More pairing, so orthogonal pilots matter more |
| Neighbour cells | Little influence | Fewer resources for the same traffic also means less interference to others |

**How load is known.** The own cell knows its load in the scheduler. Neighbouring base stations can already exchange resource use over Xn with the resource status messages [61]. Load is a slowly changing statistic, so it fits the context, but it is used **in the base station only** and is not sent to the device.

**Status.** Load is not yet simulated, and the control agent does not observe it. The current agent reward, delivered bits per resource element, suits a full cell. For low load, a reward that also counts transmit energy and failed blocks should be tested in WI-7 and WI-14.

> **Project rules for cell load**
> * System results are reported at low, medium and high load. The levels 10%, 30%, 60% and 90% are a proposal.
> * The load of neighbouring cells is varied separately from the own load.
> * Under overload, users without a learned waveform must not get less throughput than with standard OFDM alone.

## Poor channel conditions

**Short answer.** In a poor channel the system goes back to a *robust standard waveform* and spends its resources on reliability. A learned waveform is used only inside the range for which it was trained.

**What makes a channel poor**

| Problem | Typical cause | Effect on L1 | First reaction |
|---|---|---|---|
| Weak signal | Cell edge, walls, blocked path | Pilots and data are close to the noise | More energy per bit: lower MCS, fewer resource blocks, repetition |
| Long multipath | Hills, large open areas | Late paths arrive after the CP, so symbols overlap | A longer CP or smaller subcarrier spacing. Low MCS |
| High Doppler with weak signal | Fast train or car at the cell edge | ICI, and channel estimates that are both noisy and outdated | More DM-RS positions, robust MCS |
| Strong interference | Neighbour cell, crowded network | Low SINR although the signal is strong | Interference rejection, other resources or beam. More power does not help in general |
| Sudden blockage | A vehicle or person in the path | SINR drops within a few slots | Fallback after failures, then beam recovery |

**How much standard CP-OFDM can still deliver.** Even without any noise, Doppler and long multipath limit the SINR. Simulated with the TDL-C channel at 3.5 GHz and 30 kHz spacing:

| Speed | Delay spread | Highest possible SINR | Cause |
|---|---|---|---|
| 3 m/s | 100 ns | 52 dB | No practical limit |
| 3 m/s | 300 ns | 47 dB | No practical limit |
| 100 m/s | 100 ns | 26 dB | ICI from Doppler |
| 3 m/s | 1000 ns | 23 dB | Paths later than the CP |
| 100 m/s | 1000 ns | 21 dB | Both |

At low SINR these limits hardly matter, because noise and interference dominate. In a weak channel, the *energy* per bit and the quality of the channel estimate are therefore the main problems.

**The measurements also become unreliable.** The table shows the context estimated from 40 slots, with all impairments. Each slot has its own frequency error, which makes the Doppler estimate somewhat worse than for one real device.

| Poor channel | Real delay, Doppler, SINR | Estimated delay, Doppler, SINR |
|---|---|---|
| Weak signal | 100 ns, 35 Hz, −10 dB | 169 ns, 345 Hz, −10.9 dB |
| Long multipath | 1000 ns, 350 Hz, 10 dB | 956 ns, 471 Hz, 9.0 dB |
| Fast and weak | 300 ns, 1167 Hz, −10 dB | 234 ns, 1250 Hz, −10.3 dB |
| Strong interference | 100 ns, 350 Hz, −10 dB | 180 ns, 499 Hz, −9.8 dB |
| All combined | 1000 ns, 1167 Hz, −10 dB | **401 ns**, 1146 Hz, −10.4 dB |

The SINR estimate stays within about 1 dB, but delay and Doppler can be badly wrong. **SINR is therefore checked first**, and the waveform is not chosen from delay or Doppler when the SINR is low. The results come from `scripts/check_poor_channel.py`.

**Diagram 16: reaction to a poor channel.**

![reaction to a poor channel](docs/diagrams/16-reaction-to-a-poor-channel.png)


**What each step can gain**

| Step | Possible gain | Cost |
|---|---|---|
| DFT-s-OFDM instead of CP-OFDM | Up to 2 dB more power for QPSK. See [Link budget](#link-budget) | One layer in this project |
| 5 instead of 51 resource blocks | 10 dB more power on each | Much lower peak rate. At −10 dB the ideal loss is 28%. See [Capacity trade-off](#capacity-trade-off) |
| 4 repetitions | 6 dB with ideal combining | Four times the time |
| HARQ retransmission | About 3 dB for a second copy, plus diversity | Delay |
| Frequency hopping | Diversity, no fixed value | More DM-RS |

**Impact on the different parts**

| Part | Behaviour in a poor channel |
|---|---|
| Neural encoder | Not used outside its trained range |
| Neural decoder | May still run on the standard waveform if it was trained for low SINR. Otherwise the conventional receiver is used |
| DM-RS | Full standard pattern. Pilot reduction is switched off |
| Link adaptation | Low spectral efficiency MCS table, larger SINR margin |
| Scheduler | Few resource blocks with high power. No MU-MIMO pairing for this user |
| HARQ | Waveform stays the same for all copies of a block |
| K2 | Short to medium, because old information is even less useful |
| Control channels | More robust settings, always standard |
| MLOps | Records poor channels as data for later training |

**Could a learned waveform help here?** Possibly. High Doppler and few pilots are cases where published work reports gains [10]. That must be shown for this project first. If WI-5 and WI-6 show a stable gain below −5 dB, the training range and the agent limits can be extended together.

> **Project rules for poor channels**
> * The limits of the agent are equal to the edges of the training range.
> * Poor channels are a separate test set in `configs/channel.yaml` and are never used for training.
> * Every result reports poor channels separately. A better average must not hide a worse cell edge.
> * No adaptive waveform may be worse than the robust standard waveform in any poor channel, once the fallback is included.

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

![how both ends agree on a waveform](docs/diagrams/17-how-both-ends-agree-on-a-waveform.png)


**Diagram 18: fallback behaviour.**

![fallback behaviour](docs/diagrams/18-fallback-behaviour.png)


## Recommended starting point

Start with the **uplink shared channel (PUSCH)**, one layer and 30 kHz spacing:

* The neural receiver then runs in the base station, where more computing power is available.
* The device transmitter can stay simple, using a stored table chosen by context.
* CP-OFDM and DFT-s-OFDM are both available as standard baselines [22].
* Most of the neural receiver work above is also on the uplink [18], [20], [21].

# 3GPP procedures, signaling and scheduling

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

![signaling from L3 to L2 to L1](docs/diagrams/19-signaling-from-l3-to-l2-to-l1.png)


**Points that need care**

* **Activation time.** Many MAC CE commands take effect 3 ms after the slot that carries the HARQ-ACK. At 30 kHz spacing that is 6 slots, plus one. Waveform activation should follow the same rule, so both ends switch in the same slot.
* **During RRC reconfiguration** the two ends may briefly hold different lists. Only standard OFDM is used until the device confirms.
* **Model files are not sent in DCI, MAC CE or normal RRC signaling.** They are delivered beforehand. Signaling only refers to them by ID.
* **Inside the base station**, the interface between L2 and L1 is not specified by 3GPP. The Small Cell Forum FAPI is a common choice. The new fields are listed in [Impact on interfaces](#impact-on-interfaces).

## How the feature is triggered

**Short answer.** The **base station always triggers** the feature. RRC prepares it, a MAC CE switches it on, and each uplink grant uses it. Standard OFDM is the default, and any doubt leads back to it. The steps for learned waveforms are proposals of this project, not 3GPP procedures.

**Diagram 20: states of the feature for one device.**

![states of the feature for one device](docs/diagrams/20-states-of-the-feature-for-one-device.png)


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
5. A net gain is expected after all overhead, from tests or earlier results. See [Capacity trade-off](#capacity-trade-off).

**Which event starts a check?**

| Event | Reaction |
|---|---|
| New SRS measurement shows a changed delay spread, Doppler or SINR | The agent uses the new context at its next choice |
| Power headroom report shows little power left | DFT-s-OFDM becomes more attractive |
| Buffer status report shows much data | Check whether to activate |
| [Cell load](#cell-load) becomes high | Activate first for the users with the largest net gain |
| Four failed blocks in a row | Suspend for 200 ms |
| SINR below −5 dB | Suspend, use the [robust waveform](#poor-channel-conditions) until the SINR is −3 dB |
| Urgent data | Standard OFDM for this block only |
| Handover, new beam configuration or lost connection | Standard OFDM until the configuration and the context are confirmed again |
| Monitoring detects model drift | Deactivate for all affected devices, see [MLOps](#how-mlops-influences-l1) |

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

![handover with the adaptive waveform](docs/diagrams/21-handover-with-the-adaptive-waveform.png)


The handover request over Xn exists today [61]. The waveform fields in it are a proposal.

| Item | At the handover | Reason |
|---|---|---|
| Device capability | Kept | It belongs to the device |
| Model pair | Kept only if the new cell has the same version | Both ends must match |
| Context: SINR, multipath profile | **Deleted** | The path to the new cell is different |
| Context: speed | May be used as a first guess | The device keeps its speed, but the direction to the cell changes |
| Learned values of the agent | Not transferred at first | The new cell has other conditions |
| Open HARQ processes | Ended by the MAC reset | Old and new waveforms are never combined |

| Type of handover in 5G [53] | Extra point for the adaptive waveform |
|---|---|
| Normal handover | As in the diagram |
| Conditional handover: the device decides when a prepared condition is met | Each prepared cell needs its own waveform list. The old cell learns of the change late |
| DAPS: old and new cell are active together for a short time | Standard OFDM on both, because power and processing are shared |
| LTM: fast cell change by lower layers, with prepared cells | Best case. Models for prepared cells can be loaded in advance |
| Beam change in the same cell | The list stays, but the context is measured again |

**How often does this matter?** With a range of 300 m per cell, a device crosses 600 m in 200 s at 3 m/s, 20 s at 30 m/s and 6 s at 100 m/s. If the restart takes 100 ms, an example value, the feature is off for about 2% of the time at 100 m/s. A slow restart would remove much of the gain exactly for the fast users who need it most.

**Measurements for handover are not affected.** They use synchronization signals or CSI-RS, not PUSCH.

> **Project rules for handover**
> * The adaptive waveform stops *before* the handover command is sent.
> * It starts again only after a confirmed configuration, a matching model pair and a fresh context.
> * Failed or repeated handovers lead to standard OFDM, never to a guess.

**Status.** The agent has the rule and a test: it uses standard OFDM while the link is not confirmed. The handover itself is not simulated and belongs to WI-7.

## Physical layer procedures and the neural code

The first two columns follow the specifications. The third says what it means for the encoder and decoder code. File names refer to [Project structure](#project-structure).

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

## Impact on L2

| L2 function | Impact | Change needed |
|---|---|---|
| Scheduler | High | Chooses waveform, MCS, resources and K2 together. See [Scheduler view](#scheduler-view) |
| HARQ entity | High | Stores the waveform index and pair ID for each HARQ process. Retransmissions keep both |
| MAC CE | Medium | New command to activate the waveform list |
| Power headroom report | Medium | One value for each active waveform, or a table known to both ends |
| Transport block size and multiplexing | Medium | Must use the pilot overhead of the selected waveform. A mismatch causes decoding failure |
| Configured grants | Medium | Store a fixed waveform. Change it only by reactivation |
| Discontinuous reception | Low to medium | After a long sleep the context is outdated, so restart with standard OFDM |
| Buffer status report | Low | Format unchanged. Large buffers justify the effort of a learned waveform, very small ones do not |
| Random access | None | Standard OFDM |
| RLC | Low | Format unchanged. More residual errors during a bad switch would cause retransmissions here |
| PDCP | None | Below its scope. Delay variation should be watched |

## Impact on interfaces

The adaptive waveform is created in L1, but its configuration, results and models cross many interfaces.

**Diagram 22: interfaces and their impact.** Orange boxes handle new information. Blue boxes are not affected.

![interfaces and their impact](docs/diagrams/22-interfaces-and-their-impact.png)


| Interface | Connects | Impact | What must be added or checked (**Proposal**) |
|---|---|---|---|
| Uu | Device and base station | High | Capability, waveform list, activation, index in the grant. See [Signaling](#signaling-from-l3-to-l2-to-l1) |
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

| Topic | Impact | Rule |
|---|---|---|
| Uplink data | The neural decoder sees beams, not all antennas | Train with the same beam combining as in operation |
| **Beams calculated from DM-RS** | A newer O-RAN uplink method lets the radio unit estimate channels and calculate beams from DM-RS [58]. **Without DM-RS it cannot work** | Keep at least sparse DM-RS for such radio units, or use SRS-based beams |
| Compression of uplink samples | Adds distortion that is not present in training | Include it in the impairments |
| Compression of downlink symbols | Methods that send constellation points instead of samples assume standard QAM. To be checked in the O-RAN specification | Use normal sample compression for learned constellations |
| CP removal | Done in the radio unit, so the DU never sees the CP | A decoder that uses the CP, or a waveform without CP, needs a different radio unit |
| Mixed radio units | Different vendors have different filters and amplifiers | Validate each model pair for each radio unit type |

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
* **Processing in parallel** keeps the data rate when decoding takes longer than one slot, but it adds delay. With 16 uplink HARQ processes [38], the complete round trip must stay below 16 slots (8 ms) for continuous transmission to one device. This is the case of an uplink in every slot. With the proposed TDD pattern, the limits in [Frame structure](#frame-structure) apply.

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

![scheduler decision for one slot](docs/diagrams/23-scheduler-decision-for-one-slot.png)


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

# Waveform control agent

The agent is the software that controls the adaptive waveform while the link is running. It sits in the MAC scheduler (L2), observes the link, picks a waveform, and learns from the result. The neural encoder and decoder *create and receive* the signal. The agent decides *which one to use, and when*.

**Diagram 24: agent control loop.**

![agent control loop](docs/diagrams/24-agent-control-loop.png)


| Part | Design |
|---|---|
| Observes | Doppler, delay spread, SINR, power headroom, age of the context, time before the uplink data, decoder capacity, urgency of the data |
| Decides | One waveform from the active list, at most every 20 ms by default |
| Reward | Delivered bits divided by *all* resource elements, including pilots. A failed block gives 0 |
| Learning method | Contextual bandit: an average reward for each waveform in each group of similar link conditions, plus a bonus for waveforms with few results |
| Changing conditions | Old results slowly lose weight |
| Delayed results | Each decision keeps its context group, so a result can arrive many slots later |

**Safety rules.** These are fixed code, and learning cannot override them:

* Context older than 100 ms, or an invalid measurement: use standard OFDM.
* Poor channel (SINR below −5 dB, or delay or Doppler outside the trained range): use the robust standard waveform, DFT-s-OFDM. It is left only when the SINR is 2 dB above the limit.
* Link not confirmed after a handover, beam change, lost connection or detected drift: use standard OFDM.
* Four failed blocks in a row on another waveform: use standard OFDM for 200 ms.
* Urgent data: use standard OFDM.
* Not enough preparation time for this K2, or no decoder capacity: the waveform is not offered.
* A retransmission always keeps the waveform of the first transmission.

The numbers are provisional and set in `configs/agent.yaml`.

**Why this method first.** A contextual bandit is small, fast and easy to inspect. It fits because a waveform choice has little effect on later link conditions. Deeper reinforcement learning has been studied for link adaptation, where generalization to unseen conditions is a main difficulty [55]. It can be compared later against this simpler agent. A large language model is not suitable inside this loop, because its response time and predictability do not fit L1 and L2 timing.

**How the agent works with other loops**

| Loop | Speed | Controls |
|---|---|---|
| Link adaptation | Every slot | MCS for the current waveform |
| **Waveform control agent** | Every 20 to 100 ms | Waveform |
| MLOps | Hours to weeks | Which trained models are available |

**Current state.** The code is in `agent/controller.py`, with tests for each safety rule, delayed learning and changing conditions. The tests use *invented* rewards, so they show that the logic works and say nothing about real waveform gains. Until WI-5 and WI-6 are finished, the agent can only choose between CP-OFDM and DFT-s-OFDM.

# How MLOps influences L1

MLOps covers what happens to a model after it is designed: data collection, training, release, monitoring and rollback. In L1 it matters more than in most software, because a wrong model breaks the radio link itself, and because the encoder and decoder sit in *different devices*.

**Diagram 25: model life cycle.**

![model life cycle](docs/diagrams/25-model-life-cycle.png)


3GPP already describes a similar life cycle for AI in the network, with data collection, training, inference, monitoring and management, including switching and fallback to non-AI operation. For two-sided CSI compression, the control protocol covers model pairing, activation, fallback and version synchronization between vendors [24]. A learned waveform is also two-sided, so it needs the same functions.

**Influence on each L1 part**

| L1 part | How MLOps influences it | Rule |
|---|---|---|
| Neural encoder and decoder | A version mismatch between the two ends causes decoding failure | Release them as a pair, with one pair ID. The waveform index refers to that pair |
| Neural decoder alone | Can be updated without changing the transmitted signal | Shadow test it next to the conventional receiver on the same signal |
| Neural encoder alone | Cannot be shadow tested, because a changed signal is really transmitted | Check EVM, ACLR and PAPR offline first, then release to a few users |
| Beamforming | New antenna weights, tilt or beam sets change the channel seen by the model | Treat a beam configuration change as a trigger for revalidation |
| MU-MIMO | One user on an old version affects the joint decoder | Pair only users whose versions are compatible |
| Link adaptation | Each new model changes the SINR needed for a given BLER | Rebuild the SINR-to-BLER table for every release |
| HARQ | A model change during retransmissions gives soft bits on a different scale | Change versions only between HARQ processes, not inside one |
| Processing time | A larger model may miss the slot deadline | Worst-case C++ latency is a release condition |
| Fallback | Needed when monitoring detects a problem | Standard OFDM always stays available |

**Three time scales**

| Time scale | What changes | Where it runs |
|---|---|---|
| Every slot | Waveform index, MCS, and the choice between neural and conventional receiver | C++ L1 |
| Seconds to minutes | Monitoring decisions, model activation and deactivation | Network management |
| Hours to weeks | Data collection, retraining, validation and release | Python training environment |

Training never runs inside the slot deadline.

**What to monitor**

* CRC failure rate compared with the 10% target of link adaptation
* Soft-bit calibration: whether the confidence matches the real error rate
* Context outside the range used in training
* Inference time and missed deadlines
* Transmit EVM and ACLR

**Data and labels.** Bits that pass the CRC are nearly error-free labels, so they suit receiver training [34]. They carry a bias, because failed blocks are missing. Failed blocks must be recorded and counted separately. User data in recordings also needs privacy protection.

**Evidence.** One study benchmarks how DeepRx-type receivers behave when conditions drift away from training, and proposes detection with rollback to a conventional receiver [49]. In O-RAN tests, models degraded strongly after network reconfiguration, and preparing them *before* the change reduced AI downtime by 85% to 94% compared with reactive retraining [50].

**In this repository.** Each training run stores its configuration, data version, random seed, code version and metrics. Model tracking and registry tools are not chosen yet.

# Future design?

While E///'s cloud RAN is currently embedding deep learning directly into the 5G Advanced physical layer (L1/L2 software),
true dynamic waveform generation via AI where the air interface goes beyond fixed OFDM configurations and instead learns 
its own custom OFDM-based waveform using an encoder/decoder neural network is a pillar of AI-native 6G networks. E/// is currently 
designing these native 6G air-interface architectures alongside partners like Qualcomm for commercialization around 2030.
AI-Native Physical Layer (PHY) in 6G and next-generation wireless communications.

```
[Input Bits] ──> [Neural Network Encoder] ──> (Continuous OTA Waveform) ──> [Neural Network Decoder] ──> [Bits]
                     │                                                                     ▲
                     └─── Real-time Channel Feedback: Multipath & Mobility Index ──────────┘
```

## Where 6G standardization stands

* 3GPP has agreed to use CP-OFDM in the 6G downlink. The uplink supports CP-OFDM and DFT-s-OFDM [22].
* A review of early 6G standardization describes CP-OFDM as the retained baseline, without precluding chirp-oriented or Doppler-oriented waveforms, and reports that waveform enhancement questions remain in study. It also notes that 3GPP does not standardize the AI/ML models themselves [23].
* Release 21 will contain the 6G specifications and runs from March 2027 to the end of 2028. Ericsson expects the first commercial 6G systems in 2030 [22].
* A 3GPP-oriented proposal argues for standardizing how AI functions are configured, validated, activated, monitored and reverted to conventional operation, not the models or their weights. Its case study is reference signals adapted to a neural receiver [26].

> **Evidence note.** The 2030 date matches Ericsson's stated expectation. The February 2026 Ericsson and Qualcomm announcement speaks of AI-native, context-aware 6G *networks* and does not mention a new or learned waveform [30]. The learned OFDM-based waveform described here is therefore a **research direction**, not an announced product or an agreed 3GPP feature. Staying within OFDM keeps it close to the agreed 6G baseline.

---

# Proposed research work

> This section is a proposal. It contains no experimental results.

## Research gap

| Capability | Learned waveform [1] | DeepOFDM [10] | ModNet [11] | Channel adapter [13] | OML-CAE [9] |
|---|---|---|---|---|---|
| Transmitter is learned | Yes | Yes | Yes | Yes, constellation | Yes |
| Built on OFDM | No, single-carrier | Yes | No | Yes | Not found |
| Transmitted signal follows the measured channel | No, one filter after training | No, one modulator for all speeds | No, one modulation at the end | No, only the receiver is adapted | Through online training |
| PAPR or ACLR limits | Both | PAPR | Not found | PAPR | Not found |
| Speeds tested | Not found | Up to 100 m/s, simulated | 360 and 500 km/h, simulated | 30, 120 and 300 km/h, simulated | Not found |
| Over-the-air test | Not found | Yes, about 5 m indoors, no movement | Not found | Not found | Not found |

"Not found" means that the main sections and a keyword search of the full paper showed nothing about it. Details are in `docs/literature_review.md`.

**The gap.** None of these five papers has a transmitter that follows the *measured* delay and Doppler spread during operation, on the OFDM structure, with PAPR and ACLR limits, counted signaling cost, and an over-the-air test with movement. OML-CAE comes closest to adaptation, but needs new training for each channel. The gap comes from a targeted search, not a systematic review, so WI-1 must be completed before claiming novelty.

**Support for hypothesis H2.** DeepOFDM reports that a learned transmitter gives limited benefit at low Doppler or with enough pilots, and substantial gains at high Doppler [10].

## Research questions

1. Does conditioning the transmitter on delay and Doppler spread give a higher *net* throughput than one fixed learned waveform, after counting feedback and signaling?
2. In which delay and Doppler regions does it beat tuned CP-OFDM and DFT-s-OFDM?
3. How accurate and how recent must the channel information be for the gain to remain?
4. How can the transmitter and receiver stay consistent with only a few control bits?
5. Does the gain remain after HARQ, link adaptation, RF impairments and L1 processing time are included?

## Proposed system model

Let $\mathbf{b}$ be the bits and $\mathbf{c} = [\hat{\tau}_{rms}, \hat{f}_D, \widehat{SINR}]$ the measured context, where SINR is the signal-to-interference-plus-noise ratio. The context is quantized to $q(\mathbf{c})$ so that both ends use the same value:

$$\mathbf{x} = \mathcal{M}\left(f_\theta(\mathbf{b}, q(\mathbf{c}))\right), \qquad \mathbf{y} = \mathbf{H}(\tau, \nu)\,\mathbf{x} + \mathbf{i} + \mathbf{n}, \qquad \hat{\mathbf{b}} = g_\phi(\mathbf{y}, q(\mathbf{c}))$$

Here $f_\theta$ is the neural encoder, which produces the time-frequency grid, $\mathcal{M}$ is the standard OFDM modulator (inverse FFT with an optional CP), $g_\phi$ is the neural decoder, and $\mathbf{H}(\tau, \nu)$ is the channel with delay $\tau$ and Doppler $\nu$. The terms $\mathbf{i}$ and $\mathbf{n}$ are interference and noise. Training maximizes an achievable rate $R$ under hardware and spectrum limits, following the constrained approach in [1] and [2]:

$$\max_{\theta, \phi} \; \mathbb{E}\left[R(\theta, \phi)\right] \quad \text{subject to} \quad \text{PAPR} \le \gamma_P, \;\; \text{ACLR} \ge \gamma_A$$

[Diagram 1](#at-a-glance) shows the same model as a block diagram.

PAPR is limited at the output of the OFDM modulator, and ACLR is measured after a power amplifier model. ACLR uses the 3GPP definition, so higher is better. The context contains slowly changing statistics, for the reasons given in [L1 impact](#l1-impact). The fallback to conventional OFDM follows the principle in [26] that AI functions should be monitored and safely reverted.

## Hypotheses

* **H1**: A conditioned waveform gives higher net throughput than a fixed learned waveform when delay and Doppler vary widely.
* **H2**: The gain over OFDM grows with Doppler and is small in static channels with little multipath.
* **H3**: A few context bits keep most of the gain available with ideal context.
* **H4**: Outdated context reduces the gain, and OFDM fallback limits the loss.

## Experiment plan

The experiments are carried out through the [work items](#work-items) below, using these common rules.

**Baselines.** The baselines are CP-OFDM and DFT-s-OFDM with conventional receivers, and CP-OFDM *with a neural receiver*. The last one is essential. Otherwise, gains that come from the receiver could be credited to the waveform. All schemes need equal bandwidth, transmit power, code rate and channel knowledge.

**Metrics.** Block error rate for the first transmission and after HARQ, total [link budget](#link-budget) gain, PAPR, EVM, ACLR, worst-case inference latency, adaptation time, and net throughput:

$$T_{net} = (1 - \eta_{pilot} - \eta_{CP} - \eta_{signaling}) \cdot R_{gross} \cdot (1 - \text{BLER})$$

where each $\eta$ is the fraction of resources used by that overhead and $R_{gross}$ is the coded data rate if all resources carried data.

**Channels.** Use 3GPP channel models over a grid of delay spreads and speeds, and keep some combinations out of training to test generalization. Include a non-stationary model, given the findings in [16].

**Tools.** Sionna is an open-source, GPU-accelerated link-level simulator with native neural network support [31]. The Sionna Research Kit connects it to a 5G NR stack based on OpenAirInterface [32]. DeepOFW provides an open-source implementation of a learned OFDM-flexible waveform [33].

## Work items

**Status:** WI-2 passes its completion check for antenna stage A. A first version of WI-14 exists. All other items are open. Each one is finished only when its completion check is met.

**WI-2 result.** `scripts/check_channel.py` compares the generated channels with the settings:

| Quantity | Range checked | Largest difference |
|---|---|---|
| RMS delay spread | 30 to 300 ns, 15 grid points | 2 ns |
| Maximum Doppler shift | 0 to 1167 Hz, 15 grid points | 4 Hz |
| SINR without impairments | −5 to 25 dB, 7 points | 0.7 dB |

With all impairments switched on, the measured SINR reaches only about 22 dB at a setting of 25 dB. Hardware distortion then dominates. Five poor channels are available as a separate test set. All five TDL profiles reach the set delay spread within 1 ns and the set power within 2%. Sudden blockage is available as a simple model. Still open in WI-2: a channel in which paths appear and disappear, a comparison with Sionna, and spatial channels for antenna stages B to E.

| ID | Work item | Deliverable | Completion check | Depends on |
|---|---|---|---|---|
| WI-1 | Full literature review | Review table based on full papers, starting with [1], [10], [11] and [13] | Every "Not stated" entry in the research gap table is resolved, and the gap is confirmed or revised | None |
| WI-2 | Channel and context dataset | Channel generator covering a grid of delay spread, speed and SINR, including interference, frequency offset, phase noise and a power amplifier model, with held-out combinations | Generated delay and Doppler statistics match the configured values | None |
| WI-3 | Classical baselines | CP-OFDM and DFT-s-OFDM uplinks with LDPC, DM-RS, HARQ, link adaptation and LMMSE receivers | Each link matches a published or theoretical reference curve | WI-2 |
| WI-4 | Neural receiver baseline | CP-OFDM with a neural receiver | Compared with the LMMSE receiver under equal conditions, and soft-bit calibration is checked | WI-3 |
| WI-5 | Fixed learned waveform | One end-to-end model on the OFDM structure, trained over all channels, with PAPR and ACLR constraints and a measured link budget gain | Constraints are met, and results are compared with WI-3 and WI-4 | WI-4 |
| WI-6 | Context-conditioned OFDM waveform | Transmitter and receiver conditioned on the multipath profile, mobility index and SINR, with levels 2 and 3 of [Purpose explained](#what-constructs-means) | H1 and H2 are tested, including removal of one input at a time and all poor channels | WI-5 |
| WI-7 | Feature trigger, context signaling, scheduling, link adaptation, beam interaction and fallback | Slot-level scheduler with the TDD pattern, K2, cell load and decoder capacity, joint waveform and MCS selection, quantized context, a model of delay and estimation error, and an OFDM fallback rule | H3 and H4 are tested with signaling counted in net throughput. Antenna stages B and C show how the gain changes with beamforming | WI-6 |
| WI-8 | Online adaptation | Comparison of conditioning only, a latent representation, a channel adapter and meta-learning | Pilots, computation and adaptation time are reported for each on unseen channels | WI-6 |
| WI-9 | Over-the-air validation | Software-defined radio test, first static and then with mobility or a channel emulator | Measured and simulated results are compared for the same settings | WI-7, WI-11 |
| WI-10 | Results and publication | Filled comparison tables, released code and configurations, and a paper draft | The main results can be reproduced from the released configurations | WI-1, WI-7, WI-8, WI-9, WI-11, WI-12, WI-13, WI-14 |
| WI-11 | C++ L1 path | C++ OFDM processing and neural receiver inference, for real-time tests and the radio link | Matches the Python reference vectors, and worst-case latency is reported | WI-3, WI-4 |
| WI-12 | MLOps pipeline | Model pair registry, release checks, drift monitoring and rollback | A deliberately mismatched or degraded model is detected and rolled back to standard OFDM | WI-5, WI-11 |
| WI-13 | MU-MIMO | Antenna stages D and E with conventional and neural receivers | Total and weakest-user throughput are compared with the conventional baselines | WI-4, WI-7 |
| WI-14 | Waveform control agent | Agent in the scheduler with fixed safety rules. First version exists | Compared with a fixed waveform and with the best choice in hindsight, on simulated links | WI-3, then WI-6 |

**Diagram 26: order of the work items.**

![order of the work items](docs/diagrams/26-order-of-the-work-items.png)


**Suggested first milestone:** WI-1 to WI-4. This gives trusted baselines before any new waveform is designed.

**Decisions still open.** These are configuration values, so they do not change the [project structure](#project-structure):

* Bandwidth, subcarrier spacing and the [antenna stages](#antenna-configuration) B to E
* Cell load levels, proposed in [Cell load](#cell-load)
* TDD pattern. 7D1S2U is proposed in [Frame structure](#frame-structure)
* Target range for delay spread
* PAPR and ACLR limits
* Available GPU and software-defined radio hardware

## Project structure

> This is the planned layout. The base project and WI-2 exist: `pyproject.toml`, `Dockerfile`, the files in `configs/`, `config.py`, `context.py`, `channel/`, `phy/ofdm.py`, `agent/`, `cpp/` with the numerology calculations, tests for both languages, the calculation, dataset and check scripts, `AGENTS.md`, `CLAUDE.md`, and an empty `docs/literature_review.md`. Everything else is added when its work item starts.

```
Adaptive-waveform/
├── README.md
├── AGENTS.md                   Instructions for AI coding agents
├── CLAUDE.md                   Points Claude Code to AGENTS.md
├── pyproject.toml              Package definition and pinned dependencies
├── Dockerfile                  Linux environment, for CPU or GPU
├── configs/
│   ├── system.yaml             Carrier, bandwidth, subcarrier spacing, antennas
│   ├── channel.yaml            Delay spread, speed, SINR and interference grid, held-out cases
│   ├── constraints.yaml        PAPR and ACLR limits
│   ├── agent.yaml              Safety limits and learning settings (exists)
│   ├── impairments.yaml        Frequency, timing and phase errors, power amplifier (exists)
│   ├── link_budget.yaml        Power, noise figure and margins (exists)
│   └── experiments/            One file per experiment, such as wi3_baselines.yaml
├── src/adaptive_waveform/
│   ├── config.py               Loads and validates the configuration files
│   ├── context.py              Delay, Doppler and SINR estimates
│   ├── channel/
│   │   ├── models.py           3GPP TDL-A to TDL-E channels with Doppler
│   │   ├── uplink.py           Complete uplink: amplifier, channel, interference, noise
│   │   ├── dataset.py          Saves and loads training, held-out and unseen channels
│   │   ├── blockage.py         Sudden loss of signal strength
│   │   ├── impairments.py      Frequency offset, phase noise, timing error, power amplifier
│   │   └── interference.py     Interference signal and SINR scaling
│   ├── phy/
│   │   ├── ofdm.py             Shared OFDM modulator and demodulator, with optional CP
│   │   ├── cp_ofdm.py          CP-OFDM baseline
│   │   ├── dft_s_ofdm.py       DFT-s-OFDM baseline
│   │   ├── reference_signals.py  DM-RS and PT-RS patterns
│   │   ├── coding.py           LDPC, rate matching and HARQ combining
│   │   ├── beamforming.py      Precoding, combining and PRG handling
│   │   └── lmmse.py            Conventional receiver
│   ├── models/
│   │   ├── encoder.py          Neural encoder (transmitter), fixed or conditioned
│   │   ├── decoder.py          Neural decoder (receiver), single or multi-user
│   │   ├── autoencoder.py      Joins encoder, channel and decoder for training
│   │   └── adapter.py          Channel adapter
│   ├── training/
│   │   ├── losses.py           Rate objective with PAPR and ACLR penalties
│   │   ├── trainer.py          End-to-end training
│   │   └── meta.py             Meta-learning
│   ├── mlops/
│   │   ├── registry.py         Encoder and decoder pairs with versions
│   │   ├── release_checks.py   BLER, EVM, ACLR and latency conditions
│   │   └── monitor.py          Drift detection and rollback decision
│   ├── agent/
│   │   └── controller.py       Waveform control agent with safety rules (exists)
│   ├── mac/
│   │   ├── scheduler.py        Waveform, MCS, K2 and decoder capacity for each slot
│   │   ├── signaling.py        RRC list, MAC CE activation and DCI index
│   │   └── l1_interface.py     Slot commands and reports between L2 and L1
│   ├── link/
│   │   ├── simulate.py         One simulation loop used by every scheme
│   │   ├── adaptation.py       Joint waveform and MCS selection, outer loop
│   │   └── fallback.py         Switch to conventional OFDM
│   ├── metrics.py              BLER, PAPR, EVM, ACLR, latency and net throughput
│   └── ota/                    Software-defined radio interface, capture and synchronization
├── cpp/
│   ├── CMakeLists.txt
│   ├── include/adaptive_waveform/   Public headers
│   ├── src/                    OFDM processing, neural receiver inference, radio I/O
│   └── tests/                  Checks against the same reference values as Python
├── scripts/
│   ├── check_papr_precoding.py  PAPR after beamforming (exists)
│   ├── make_channel_dataset.py  Writes the channel sets to data/ (exists)
│   ├── check_channel.py        Completion check of WI-2 (exists)
│   ├── check_poor_channel.py   Limits and context errors in poor channels (exists)
│   ├── check_adaptation_need.py  Best number of pilots for each channel (exists)
│   ├── check_blockage.py       Reaction time of the agent (exists)
│   ├── make_figures.py         Creates the figures of this document (exists)
│   ├── link_budget.py          Path loss and range for each waveform (exists)
│   ├── capacity_tradeoff.py    Ideal capacity limits and effect of load (exists)
│   ├── train.py                Trains the model named in a configuration file
│   ├── evaluate.py             Runs a scheme over the channel grid
│   └── plot.py                 Builds figures from saved results
├── tests/                      Reference curve, metric and channel statistics checks
│   └── reference/              Reference values shared by the Python and C++ tests
├── docs/
│   ├── diagrams/               Images of the diagrams, with their Mermaid source (exists)
│   ├── figures/                Result figures (exists)
│   └── literature_review.md    Output of WI-1
├── data/                       Channel datasets and captures, not in git
└── results/                    Checkpoints and raw results, not in git
```

**Design rules**

* **One OFDM modulator.** The baselines and the learned waveforms all use `phy/ofdm.py`. This enforces the OFDM-only scope and keeps comparisons fair.
* **One simulation loop.** Every scheme has the same interface and runs through `link/simulate.py`, with the same channels, SINR definition and metrics.
* **No fixed values in code.** Carrier frequency, speed range and limits come from `configs/`.
* **Reproducible results.** Each run saves its configuration, random seed and code version next to its results.

**Diagram 27: how the software parts work together.**

![how the software parts work together](docs/diagrams/27-how-the-software-parts-work-together.png)


**Python and C++**

| Language | Used for | Reason |
|---|---|---|
| Python | Channel simulation, model design, training, evaluation and plots | Sionna and PyTorch are Python libraries |
| C++ (C++17) | OFDM processing, neural receiver inference, radio I/O and latency measurement | L1 deadlines need predictable execution time |

* Python is the reference. The C++ code must reproduce its results within a stated tolerance.
* Both languages test against the same files in `tests/reference/`.
* Trained models are exported to a file that the C++ code loads, so no model is written twice. The export format and inference library are chosen in WI-11.

**Coding agents**

This is separate from the [waveform control agent](#waveform-control-agent), which is part of the product.

AI coding agents can work in this repository. `AGENTS.md` gives them the project scope, commands and rules, and `CLAUDE.md` points Claude Code to the same file.

* One work item, or a smaller part of it, per task. The completion check in the work item table is the goal.
* An agent runs the Python and C++ tests before it reports a task as finished.
* An agent does not invent results, citations or 3GPP values. Unknown values stay marked as open.
* A person reviews changes to reference values, configuration limits and research conclusions.

**Where each work item lives**

| Work item | Main location |
|---|---|
| WI-1 | `docs/literature_review.md` |
| WI-2 | `channel/`, `context.py`, `configs/channel.yaml` |
| WI-3 | `phy/`, `link/simulate.py`, `metrics.py`, `tests/` |
| WI-4 | `models/decoder.py`, `training/trainer.py` |
| WI-5 | `models/encoder.py`, `models/autoencoder.py`, `training/losses.py` |
| WI-6 | `models/`, `context.py` |
| WI-7 | `link/adaptation.py`, `mac/`, `link/fallback.py`, `context.py` |
| WI-8 | `models/adapter.py`, `training/meta.py` |
| WI-9 | `ota/` |
| WI-10 | `scripts/`, `results/`, `docs/` |
| WI-11 | `cpp/`, `tests/reference/` |
| WI-12 | `mlops/`, `link/fallback.py` |
| WI-14 | `agent/`, `mac/scheduler.py`, `configs/agent.yaml` |
| WI-13 | `phy/beamforming.py`, `models/`, `configs/system.yaml` |

**Environment**

* Python 3.11 or newer, PyTorch, and Sionna. Sionna 2.2.1 requires PyTorch 2.9.1 or newer [35].
* Current PyTorch releases have no prebuilt package for Intel Macs. On such a machine, use the Linux container for development and small tests, and a Linux computer or cloud service with a GPU for training.

**Getting started**

```
# Configuration code and tests, on any computer
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/python scripts/make_channel_dataset.py
.venv/bin/python scripts/check_channel.py

# C++ code and tests, needs CMake 3.20 or newer and a C++17 compiler
cmake -S cpp -B build
cmake --build build
ctest --test-dir build --output-on-failure

# Full simulation environment, on a computer with Docker
docker build -t adaptive-waveform .
docker run --rm adaptive-waveform
```

**Build order:** environment and configuration, then WI-2, WI-3 and WI-4. The remaining folders are added when their work item starts. WI-1 runs in parallel.

## Risks

| Risk | Mitigation |
|---|---|
| Little gain over OFDM with a neural receiver | Report the regions with and without gain, since the boundary is itself a useful result |
| Poor performance on unseen or poor channels | Held-out and poor channel tests, limits in the agent, site-specific fine-tuning [20] and OFDM fallback |
| Transmitter and receiver use different context | Shared quantized context, protected signaling and fallback |
| Out-of-band emission or power amplifier distortion | PAPR and ACLR constraints, and an amplifier model in training |
| Training data from over-the-air tests is noisy | Prefer decoded bits to estimated channels as labels. Measured data helped an end-to-end receiver consistently, while a channel estimator got worse with fully measured training [34] |

---

# References

**Learned waveforms and end-to-end learning**

1. F. Ait Aoudia, J. Hoydis, "Waveform Learning for Next-Generation Wireless Communication Systems," 2021. [arXiv:2109.00998](https://arxiv.org/abs/2109.00998)
2. M. Goutay, F. Ait Aoudia, J. Hoydis, J.-M. Gorce, "End-to-End Learning of OFDM Waveforms with PAPR and ACLR Constraints," 2021. [arXiv:2106.16039](https://arxiv.org/abs/2106.16039)
3. F. Ait Aoudia, J. Hoydis, "End-to-end Learning for OFDM: From Neural Receivers to Pilotless Communication," 2020. [arXiv:2009.05261](https://arxiv.org/abs/2009.05261)
4. F. Ait Aoudia, J. Hoydis, "Trimming the Fat from OFDM: Pilot- and CP-less Communication with End-to-end Learning," 2021. [arXiv:2101.08213](https://arxiv.org/abs/2101.08213)
5. T. J. O'Shea, J. Hoydis, "An Introduction to Deep Learning for the Physical Layer," 2017. [arXiv:1702.00832](https://arxiv.org/abs/1702.00832)

**Over-the-air training and adaptation**

6. S. Dörner, S. Cammerer, J. Hoydis, S. ten Brink, "Deep Learning-Based Communication Over the Air," 2017. [arXiv:1707.03384](https://arxiv.org/abs/1707.03384)
7. F. Ait Aoudia, J. Hoydis, "Model-free Training of End-to-end Communication Systems," 2018. [arXiv:1812.05929](https://arxiv.org/abs/1812.05929)
8. S. Park, O. Simeone, J. Kang, "End-to-End Fast Training of Communication Links Without a Channel Model via Online Meta-Learning," 2020. [arXiv:2003.01479](https://arxiv.org/abs/2003.01479)
9. A. Owfi, J. Ashdown, K. Turck, F. Afghah, "Online Meta-Learning Channel Autoencoder for Dynamic End-to-end Physical Layer Optimization," 2025. [arXiv:2501.01608](https://arxiv.org/abs/2501.01608)

**Channel-adaptive and high-mobility designs**

10. S. A. Hebbar et al., "Deep-OFDM: Neural Modulation for High Mobility," 2025. [arXiv:2506.17530](https://arxiv.org/abs/2506.17530)
11. H. Zhang, X. Wang, J. Tan, J. Wang, "Modem Optimization of High-Mobility Scenarios: A Deep-Learning-Inspired Approach" (ModNet), 2024. [arXiv:2403.14345](https://arxiv.org/abs/2403.14345)
12. I. Z. Ahmed, H. R. Sadjadpour, "An ML-assisted OTFS vs. OFDM adaptable modem," 2023. [arXiv:2309.01319](https://arxiv.org/abs/2309.01319)
13. J. Cheng, W. Chen, B. Ai, "Adaptive End-to-End Transceiver Design for NextG Pilot-Free and CP-Free Wireless Systems," 2025. [arXiv:2510.25416](https://arxiv.org/abs/2510.25416)
14. A. Bemani, N. Ksairi, M. Kountouris, "Affine Frequency Division Multiplexing for Next Generation Wireless Communications," 2022. [arXiv:2204.12798](https://arxiv.org/abs/2204.12798)
15. H. S. Rou et al., "From OTFS to AFDM: A Comparative Study of Next-Generation Waveforms for ISAC in Doubly-Dispersive Channels," 2024. [arXiv:2401.07700](https://arxiv.org/abs/2401.07700)
16. H. Haif, A. Arous, H. Arslan, "Channel-Aware Waveform Selection Criteria Across Different Waveform Domains," 2026. [arXiv:2605.01587](https://arxiv.org/abs/2605.01587)

**Neural receivers**

17. M. Honkala, D. Korpi, J. M. J. Huttunen, "DeepRx: Fully Convolutional Deep Learning Receiver," 2020. [arXiv:2005.01494](https://arxiv.org/abs/2005.01494)
18. S. Cammerer et al., "A Neural Receiver for 5G NR Multi-user MIMO," 2023. [arXiv:2312.02601](https://arxiv.org/abs/2312.02601)
19. R. Wiesmayr et al., "Design of a Standard-Compliant Real-Time Neural Receiver for 5G NR," 2024. [arXiv:2409.02912](https://arxiv.org/abs/2409.02912)
20. N. B. Baytekin et al., "Site-Specific Finetuning of Neural Receivers with Real-World 5G NR Measurements," 2026. [arXiv:2603.09644](https://arxiv.org/abs/2603.09644)
21. Q. Chen et al., "Design and Over-the-Air Evaluation of a Digital Twin-Driven Site-Specific Neural Receiver for 5G NR on NVIDIA DGX Spark," 2026. [arXiv:2611.13490](https://arxiv.org/abs/2611.13490)

**Standardization and industry**

22. Ericsson, "6G standardization milestones and RAN decisions," June 2026. [ericsson.com](https://www.ericsson.com/en/blog/2026/6/6g-standardization-key-milestones-and-ran-decisions)
23. N. H. Tu et al., "6G as It Is Actually Being Built: Insights from Early 3GPP Standardization," 2026. [arXiv:2610.05694](https://arxiv.org/abs/2610.05694)
24. C.-H. Huang et al., "AI/ML Life Cycle Management for Interoperable AI Native RAN," 2025. [arXiv:2507.18538](https://arxiv.org/abs/2507.18538)
25. X. Lin, "A Tale of Two Mobile Generations: 5G-Advanced and 6G in 3GPP Release 20," 2025. [arXiv:2506.11828](https://arxiv.org/abs/2506.11828)
26. X. Lin, "Toward AI-Native 6G Air Interface: A 3GPP Perspective on Protocol Framework," 2026. [arXiv:2606.27466](https://arxiv.org/abs/2606.27466)
27. Ericsson, "AI-Native Link Adaptation for Spectral Gains," October 2026. [ericsson.com](https://www.ericsson.com/en/blog/2026/10/ai-native-link-adaptation-for-spectral-gains)
28. Ericsson, "AT&T and Ericsson enhance Cloud RAN performance with AI-native software on Intel Xeon 6 SoC," March 2026. [ericsson.com](https://www.ericsson.com/en/news/2026/3/att-and-ericsson-enhance-cloud-ran-performance-with-ai-native-software-on-intel-xeon-6-soc)
29. Mobile World Live, "T-Mobile US, Ericsson tout AI beamforming gains." [mobileworldlive.com](https://www.mobileworldlive.com/t-mobile-us/t-mobile-us-ericsson-tout-ai-beamforming-gains/)
30. Ericsson, "Ericsson and Qualcomm advance 6G toward commercialization," February 2026. [ericsson.com](https://www.ericsson.com/en/news/2026/2/ericsson-qualcomm-advance-6g-toward-commercialization)

**Tools and training data**

31. J. Hoydis et al., "Sionna: An Open-Source Library for Next-Generation Physical Layer Research," 2022. [arXiv:2203.11854](https://arxiv.org/abs/2203.11854)
32. S. Cammerer et al., "Sionna Research Kit: A GPU-Accelerated Research Platform for AI-RAN," 2025. [arXiv:2505.15848](https://arxiv.org/abs/2505.15848)
33. R. Greidi, K. Cohen, "DeepOFW: Deep Learning-Driven OFDM-Flexible Waveform Modulation for Peak-to-Average Power Ratio Reduction," 2026. [arXiv:2603.23544](https://arxiv.org/abs/2603.23544)
34. R. Luostari, D. Korpi, O. Tirkkonen, H. Holma, "Input-Correlated Supervision Noise Limits the Benefits of OTA Training for Learned Receivers," 2026. [arXiv:2608.12918](https://arxiv.org/abs/2608.12918)
35. NVIDIA, "Sionna" Python package, version 2.2.1. [pypi.org](https://pypi.org/project/sionna/)

**L1 specifications and related work**

36. 3GPP TS 38.211, "NR; Physical channels and modulation," V18.10.0. [3gpp.org](https://www.3gpp.org/ftp/specs/PDF/2026-09/Rel-18/38_series/38211-ia0.pdf)
37. 3GPP TS 38.212, "NR; Multiplexing and channel coding," V18.2.0. [etsi.org](https://www.etsi.org/deliver/etsi_ts/138200_138299/138212/18.02.00_60/ts_138212v180200p.pdf)
38. 3GPP TS 38.214, "NR; Physical layer procedures for data," V18.11.0. [3gpp.org](https://www.3gpp.org/ftp/specs/PDF/2026-09/Rel-18/38_series/38214-ib0.pdf)
39. 3GPP TS 38.104, "NR; Base Station (BS) radio transmission and reception," Release 18. [3gpp.org](https://www.3gpp.org/ftp/specs/PDF/2026-09/Rel-18/38_series/38104-if0.pdf)
40. 3GPP TS 38.101-1, "NR; User Equipment (UE) radio transmission and reception; Part 1: Range 1 Standalone," Release 18. [3gpp.org](https://www.3gpp.org/ftp/specs/PDF/2026-09/Rel-18/38_series/38101-1-if0.pdf)
41. 3GPP TR 38.901, "Study on channel model for frequencies from 0.5 to 100 GHz," Release 19. [3gpp.org](https://www.3gpp.org/ftp/specs/PDF/2026-09/Rel-19/38_series/38901-j50.pdf)
42. J. Pihlajasalo et al., "HybridDeepRx: Deep Learning Receiver for High-EVM Signals," 2021. [arXiv:2106.16079](https://arxiv.org/abs/2106.16079)
43. M. Honkala et al., "EqDeepRx: Learning a Scalable and Interference Mitigating MIMO Receiver," 2026. [arXiv:2602.11834](https://arxiv.org/abs/2602.11834)
44. H. Chang et al., "Graph Neural Network-based End-to-End Learning for Multi-User MIMO Systems," 2024. [arXiv:2411.16112](https://arxiv.org/abs/2411.16112)
45. S. Cammerer et al., "Trainable Communication Systems: Concepts and Prototype," 2019. [arXiv:1911.13055](https://arxiv.org/abs/1911.13055)
46. V. Va, J. Choi, R. W. Heath, "The Impact of Beamwidth on Temporal Channel Variation in Vehicular Channels and its Implications," 2015. [arXiv:1511.02937](https://arxiv.org/abs/1511.02937)
47. C. Mollén, U. Gustavsson, T. Eriksson, E. G. Larsson, "Spatial Characteristics of Distortion Radiated from Antenna Arrays with Transceiver Nonlinearities," 2017. [arXiv:1711.02439](https://arxiv.org/abs/1711.02439)
48. Z. Wang et al., "End-to-End SIP-OFDM Neural Transceiver with Dual-Axis Time-Frequency Token Mixing for High-Mobility MIMO Systems," 2026. [arXiv:2612.01297](https://arxiv.org/abs/2612.01297)
49. A. Elnashar, "When Does a Neural Receiver Help? Calibration-Drift Benchmarking and Detect-and-Rollback for 5G/6G NR," 2026. [arXiv:2605.26157](https://arxiv.org/abs/2605.26157)
50. S. Yu et al., "RANPilot: Making AI Functionalities Robust to Dynamic O-RAN Reconfigurations," 2026. [arXiv:2607.05038](https://arxiv.org/abs/2607.05038)
51. 3GPP TS 38.213, "NR; Physical layer procedures for control," V18.9.0. [3gpp.org](https://www.3gpp.org/ftp/specs/PDF/2026-09/Rel-18/38_series/38213-i90.pdf)
52. 3GPP TS 38.321, "NR; Medium Access Control (MAC) protocol specification," V18.2.0. [etsi.org](https://www.etsi.org/deliver/etsi_ts/138300_138399/138321/18.02.00_60/ts_138321v180200p.pdf)
53. 3GPP TS 38.331, "NR; Radio Resource Control (RRC); Protocol specification," V18.11.0. [3gpp.org](https://www.3gpp.org/ftp/specs/PDF/2026-09/Rel-18/38_series/38331-ib0.pdf)
54. 3GPP TS 38.215, "NR; Physical layer measurements," V18.2.0. [etsi.org](https://www.etsi.org/deliver/etsi_ts/138200_138299/138215/18.02.00_60/ts_138215v180200p.pdf)
55. B. Demirel, Y. Wang, C. Tatino, P. Soldati, "Generalization in Reinforcement Learning for Radio Access Networks," 2025. [arXiv:2507.06602](https://arxiv.org/abs/2507.06602)
56. 3GPP TS 38.401, "NG-RAN; Architecture description," V18.2.0. [etsi.org](https://www.etsi.org/deliver/etsi_ts/138400_138499/138401/18.02.00_60/ts_138401v180200p.pdf)
57. 3GPP TS 38.473, "NG-RAN; F1 Application Protocol (F1AP)," V18.2.0. [etsi.org](https://www.etsi.org/deliver/etsi_ts/138400_138499/138473/18.02.00_60/ts_138473v180200p.pdf)
58. Keysight, "O-RAN Massive MIMO ULPI Capable Radio Unit Testing," application note, read as a search excerpt. [keysight.com](https://www.keysight.com/zz/en/assets/3124-1876/application-notes/O-RAN-Massive-MIMO-ULPI-Capable-Radio-Unit-Testing.pdf)
59. NVIDIA, "FAPI Message Formats and Specifications," Aerial CUDA-Accelerated RAN documentation, read as a search excerpt. [docs.nvidia.com](https://docs.nvidia.com/aerial/cuda-accelerated-ran/latest/cubb/cubb_integration_guide/scf_fapi/message_details.html)
60. M. Hoffmann et al., "Open RAN xApps Design and Evaluation: Lessons Learnt and Identified Challenges," 2023, read as a search excerpt. [arXiv:2311.04380](https://arxiv.org/abs/2311.04380)
61. 3GPP TS 38.423, "NG-RAN; Xn Application Protocol (XnAP)," V18.2.0. [etsi.org](https://www.etsi.org/deliver/etsi_ts/138400_138499/138423/18.02.00_60/ts_138423v180200p.pdf)
