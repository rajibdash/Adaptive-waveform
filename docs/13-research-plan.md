[← Evidence and limitations](12-evidence-and-limitations.md) · [Contents](../README.md#contents) · [Project structure and risks →](14-project-structure.md)

# 13. Research plan and work items

**Author**: Rajib Dash · Step 13 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** The gap, the questions and hypotheses, the experiments and all work items.

**On this page**

* [Research gap](#research-gap)
* [Research questions](#research-questions)
* [Proposed system model](#proposed-system-model)
* [Hypotheses](#hypotheses)
* [Experiment plan](#experiment-plan)
* [Work items](#work-items)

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

[Diagram 1](../README.md) shows the same model as a block diagram.

PAPR is limited at the output of the OFDM modulator, and ACLR is measured after a power amplifier model. ACLR uses the 3GPP definition, so higher is better. The context contains slowly changing statistics, for the reasons given in [L1 impact](04-layer-1-chain.md). The fallback to conventional OFDM follows the principle in [26] that AI functions should be monitored and safely reverted.

## Hypotheses

* **H1**: A conditioned waveform gives higher net throughput than a fixed learned waveform when delay and Doppler vary widely.
* **H2**: The gain over OFDM grows with Doppler and is small in static channels with little multipath.
* **H3**: A few context bits keep most of the gain available with ideal context.
* **H4**: Outdated context reduces the gain, and OFDM fallback limits the loss.

## Experiment plan

The experiments are carried out through the [work items](#work-items) below, using these common rules.

**Baselines.** The baselines are CP-OFDM and DFT-s-OFDM with conventional receivers, and CP-OFDM *with a neural receiver*. The last one is essential. Otherwise, gains that come from the receiver could be credited to the waveform. All schemes need equal bandwidth, transmit power, code rate and channel knowledge.

**Metrics.** Block error rate for the first transmission and after HARQ, total [link budget](06-link-and-capacity.md#link-budget) gain, PAPR, EVM, ACLR, worst-case inference latency, adaptation time, and net throughput:

$$T_{net} = (1 - \eta_{pilot} - \eta_{CP} - \eta_{signaling}) \cdot R_{gross} \cdot (1 - \text{BLER})$$

where each $\eta$ is the fraction of resources used by that overhead and $R_{gross}$ is the coded data rate if all resources carried data.

**Channels.** Use 3GPP channel models over a grid of delay spreads and speeds, and keep some combinations out of training to test generalization. Include a non-stationary model, given the findings in [16].

**Tools.** Sionna is an open-source, GPU-accelerated link-level simulator with native neural network support [31]. The Sionna Research Kit connects it to a 5G NR stack based on OpenAirInterface [32]. DeepOFW provides an open-source implementation of a learned OFDM-flexible waveform [33].

## Work items

**Status:** WI-2 passes its completion check for antenna stage A. A first version of WI-14 exists. WI-3 passes its completion check for the standard link with one antenna port, see below. For WI-4 to WI-6, [results of one training run](16-results.md#observations) exist. All other items are open. Each one is finished only when its completion check is met.

**WI-3 result.** `scripts/check_standard_link.py` compares the link with two references:

* **Theory:** bit error rate without coding, noise power and channel estimation error agree within a few percent. [Output](results/link_theory.txt)
* **3GPP TS 38.104, clause 8.2:** with two receive antennas, the link must deliver at least 70% of the maximum throughput at a given SINR. These tests have no interference. It passes for [QPSK](results/link_qpsk.txt), [16QAM](results/link_16qam.txt), [64QAM](results/link_64qam.txt) and [DFT-s-OFDM](results/link_dft_s_ofdm.txt), and reaches 70% with about 3 dB less.

The margin has a reason: the receiver is given the true channel statistics. The value must not be read as better than real base stations. Still open are a comparison with another simulator and the items in [Technical debt](18-technical-debt.md).

**WI-2 result.** `scripts/check_channel.py` compares the generated channels with the settings, averaged over many channels:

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
| WI-6 | Context-conditioned OFDM waveform | Transmitter and receiver conditioned on the multipath profile, mobility index and SINR, with levels 2 and 3 of [Purpose explained](01-purpose.md#what-constructs-means) | H1 and H2 are tested, including removal of one input at a time and all poor channels | WI-5 |
| WI-7 | Feature trigger, context signaling, scheduling, link adaptation, beam interaction and fallback | Slot-level scheduler with the TDD pattern, K2, cell load and decoder capacity, joint waveform and MCS selection, quantized context, a model of delay and estimation error, and an OFDM fallback rule | H3 and H4 are tested with signaling counted in net throughput. Antenna stages B and C show how the gain changes with beamforming | WI-6 |
| WI-8 | Online adaptation | Comparison of conditioning only, a latent representation, a channel adapter and meta-learning | Pilots, computation and adaptation time are reported for each on unseen channels | WI-6 |
| WI-9 | Over-the-air validation | Software-defined radio test, first static and then with mobility or a channel emulator | Measured and simulated results are compared for the same settings | WI-7, WI-11 |
| WI-10 | Results and publication | Filled comparison tables, released code and configurations, and a paper draft | The main results can be reproduced from the released configurations | WI-1, WI-7, WI-8, WI-9, WI-11, WI-12, WI-13, WI-14 |
| WI-11 | C++ L1 path | C++ OFDM processing and neural receiver inference, for real-time tests and the radio link | Matches the Python reference vectors, and worst-case latency is reported | WI-3, WI-4 |
| WI-12 | MLOps pipeline | Model pair registry, release checks, drift monitoring and rollback | A deliberately mismatched or degraded model is detected and rolled back to standard OFDM | WI-5, WI-11 |
| WI-13 | MU-MIMO | Antenna stages D and E with conventional and neural receivers | Total and weakest-user throughput are compared with the conventional baselines | WI-4, WI-7 |
| WI-14 | Waveform control agent | Agent in the scheduler with fixed safety rules. First version exists | Compared with a fixed waveform and with the best choice in hindsight, on simulated links | WI-3, then WI-6 |

**Diagram 26: order of the work items.**

![order of the work items](diagrams/26-order-of-the-work-items.png)

**Suggested first milestone:** WI-1 to WI-4. This gives trusted baselines before any new waveform is designed.

**Decisions still open.** These are configuration values, so they do not change the [project structure](14-project-structure.md#project-structure):

* Bandwidth, subcarrier spacing and the [antenna stages](07-antennas.md#antenna-configuration) B to E
* Cell load levels, proposed in [Cell load](06-link-and-capacity.md#cell-load)
* TDD pattern. 7D1S2U is proposed in [Frame structure](04-layer-1-chain.md#frame-structure)
* Target range for delay spread
* PAPR and ACLR limits
* Available GPU and software-defined radio hardware

---

[← Evidence and limitations](12-evidence-and-limitations.md) · [Contents](../README.md#contents) · [Project structure and risks →](14-project-structure.md)
