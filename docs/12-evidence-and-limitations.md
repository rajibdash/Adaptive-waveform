[← Requirements, budgets and KPIs](11-system-engineering.md) · [Contents](../README.md#contents) · [Research plan and work items →](13-research-plan.md)

# 12. Evidence and limitations

**Author**: Rajib Dash · Step 12 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** What has been measured or calculated so far, and what is missing.

**On this page**

* [Evidence and facts](#evidence-and-facts)
* [Limitations](#limitations)

## Evidence and facts

Every number in this document belongs to one of these classes:

* **Specified:** From a 3GPP document. *How far to trust it:* Fixed value for that release.
* **Published:** From a paper or company report. *How far to trust it:* Valid for the conditions of that source.
* **Simulated here:** From a script in this repository. *How far to trust it:* Repeatable with the given seed. Models, not a real radio.
* **Calculated here:** From a formula in this repository. *How far to trust it:* An ideal limit.
* **Assumed:** A provisional setting in `configs/`. *How far to trust it:* Must be confirmed.
* **Not proven:** A hypothesis. *How far to trust it:* No result yet.

**What is known today**

| Statement | Class | Source |
|---|---|---|
| The best number of pilots changes with mobility | Calculated here | Figure 1 |
| The context can be measured from noisy signals above about 10 dB SINR, as an average over many channels. For one device see limitations 22 and 23 | Simulated here | Figure 2, `scripts/check_sounding.py` |
| Doppler and long multipath limit standard OFDM even without noise | Simulated here | Figure 3 |
| DFT-s-OFDM has about 3 dB lower PAPR than CP-OFDM with one layer | Simulated here | Figure 4 |
| Removing pilots pays off only with a small SINR loss | Calculated here | Figure 5 |
| The standard link agrees with theory and meets four requirements of TS 38.104 | Simulated here | `scripts/check_standard_link.py` |
| The agent leaves the normal waveform about 3 ms after a sudden blockage makes the link poor | Simulated here | `scripts/check_blockage.py` |
| Learned modulation helps at high Doppler and little at low Doppler | Published | [10] |
| Learned waveforms can remove pilots with 7% more throughput | Published | [3] |
| **An adaptive learned waveform beats adapted standard OFDM** | **Simulated here at 15 and 25 dB SINR.** Not shown at 5 dB with the real code. One training run, one antenna | [Results](16-results.md#observations) |

**Figure 1: the best standard setting depends on the channel.** This is the main reason for the project. In this ideal calculation, a slow device needs 1 pilot symbol, a medium one 2, and a fast one 3. It leaves out frequency errors and phase noise. The result of a complete link is in [Results](16-results.md#observations).

![Best number of DM-RS symbols for each speed and SINR](figures/adaptation_need.svg)

At 100 m/s, 3 pilot symbols instead of the usual 2 give 8% more at 10 dB SINR and 35% more at 20 dB. At 3 m/s, 1 symbol gives 3 to 7% more. The delay spread changes these values only slightly. The numbers are ideal limits for a receiver that knows the channel statistics. A separate random simulation of 12 cases agrees within about 1.3%.

**Figure 2: the measured context matches the settings.** These are averages over many channels, not the accuracy for one device.

![Set and measured delay spread, Doppler and SINR](figures/context_accuracy.svg)

**Figure 3: highest SINR that standard CP-OFDM can reach without any noise.**

![SINR limit for five channels](figures/sinr_ceiling.svg)

**Figure 4: PAPR of the two standard waveforms.** Lower is better. The advantage of DFT-s-OFDM shrinks with more layers or frequent changes of the antenna weights.

![PAPR of CP-OFDM and DFT-s-OFDM](figures/papr.svg)

**Figure 5: how much SINR a waveform may lose before the saved resources are used up.**

![Allowed SINR loss for three savings](figures/allowed_loss.svg)

All figures are created by `scripts/make_figures.py` from the output of the check scripts, so they cannot differ from the code.

**Have the papers been read?** At first the design was based on abstracts and 3GPP documents. The five closest papers have now been checked in their full text, by reading the main sections and searching the rest. This corrected one important statement about ModNet, see [Research gap](13-research-plan.md#research-gap). Titles and links of all arXiv references were compared with arXiv. The other papers are still known mainly from their abstracts (WI-1).

## Limitations

**Fixed step by step**

| # | Limitation found | What was done |
|---|---|---|
| 1 | Only one multipath profile (TDL-C) | All five TDL profiles of TR 38.901 are available. TDL-A, C and D are for training, TDL-B and E are kept unseen |
| 2 | Every symbol had the same CP | The first symbol of a slot now has the longer standard CP, so a slot lasts exactly 0.5 ms |
| 3 | The channel strength never changed suddenly | A blockage model, and a test of the complete loop with the agent |
| 4 | The agent did not know about handover, beam changes or model drift | A new rule: standard OFDM until the link is confirmed |
| 5 | The context estimate crashed when the signal was lost | It now reports an invalid value, and the agent falls back |
| 6 | The closest papers were known only from abstracts | Full texts checked, one error corrected |

**Still open.** This table explains the effects on the research result. The complete list of missing and simplified parts is in [Technical debt](18-technical-debt.md).

| # | Limitation | Effect | Planned in |
|---|---|---|---|
| 7 | **The learned waveforms were trained once,** with one random seed and exact channel statistics | The main idea is supported, but not proven | WI-5, WI-6 |
| 8 | The standard receiver is given the true channel statistics and the timing and frequency error of each device | The standard link looks a little better than a real one | WI-3 |
| 9 | The neural receiver was trained once, on 1 to 8 resource blocks | Its gain may differ between training runs and at other bandwidths | WI-4 |
| 10 | One measurement in one slot is noisy | In the blockage test, 4 of 200 decisions left the normal waveform without need, and one return took 205 ms. Averaging several slots should help | WI-7 |
| 11 | Doppler is underestimated with a strong direct path | TDL-D and TDL-E show 18 to 19 Hz instead of 350 Hz. The direct path only shifts the frequency, which synchronization can remove, but the effect on the waveform choice must be tested | WI-6 |
| 12 | Delay and Doppler are unreliable at low SINR | The agent uses SINR first | WI-7 |
| 13 | 1 × 1 antennas, no angles | No beamforming or MU-MIMO results | WI-2, WI-13 |
| 14 | One interfering cell with the same speed and a constant level | Real interference changes faster | WI-7 |
| 15 | Simple amplifier model without memory | ACLR results will be optimistic | WI-5 |
| 16 | No TDD pattern, cell load or handover in the simulation | Timing gains are only calculated | WI-7 |
| 17 | C++ covers only the timing values | No real-time L1 | WI-11 |
| 18 | The Docker image has not been built | Training environment not confirmed | Needs a computer with Docker |
| 19 | PAPR and ACLR are only checked after the training, not part of it | A learned waveform could miss the limits | WI-5 |
| 20 | No comparison with Sionna | The channel is checked only against theory | WI-2 |
| 21 | No radio hardware or measured data | Results are simulation only | WI-9 |
| 22 | The context of a single device is much less accurate than the average over many devices | With one SRS at 30 m/s, the middle 80% of the Doppler estimates lie between 0 and 454 Hz for a true value of 350 Hz. The agent needs averages over several cycles | WI-7 |
| 23 | Low Doppler cannot be measured from one SRS | Phase noise looks like movement: 304 Hz instead of 35 Hz at 3 m/s. Without phase noise the median is 0 Hz. Correlation between SRS of different cycles may solve it. The phase noise setting is an assumption | WI-7 |

---

[← Requirements, budgets and KPIs](11-system-engineering.md) · [Contents](../README.md#contents) · [Research plan and work items →](13-research-plan.md)
