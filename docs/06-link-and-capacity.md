[← Radio channels: PUSCH, PUCCH, PRACH and others](05-radio-channels.md) · [Contents](../README.md#contents) · [Antennas, beamforming and MU-MIMO →](07-antennas.md)

# 6. Link adaptation, link budget and capacity

**Author**: Rajib Dash · Step 6 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** When a new waveform is worth its price: SINR, range, capacity, cell load and poor channels.

**On this page**

* [Link adaptation](#link-adaptation)
* [Link budget](#link-budget)
* [Capacity trade-off](#capacity-trade-off)
* [Cell load](#cell-load)
* [Poor channel conditions](#poor-channel-conditions)

## Link adaptation

**Short answer.** Today, link adaptation chooses *how much data* to send on a fixed waveform. Here it must choose the waveform *and* the amount of data together, because each waveform needs a different SINR for the same data rate.

**How it works today**

* **Inner loop.** In the downlink, the device reports a CQI. For the standard tables used with normal data traffic, it is the highest CQI whose block error probability does not exceed 10% [38]. In the uplink, the base station measures the SINR itself.
* **Outer loop (OLLA).** A correction offset is adjusted from the ACK and NACK results to reach the block error target [27]. For a 10% target, one NACK lowers the offset nine times as much as one ACK raises it.

**Diagram 11: joint waveform and MCS selection.**

![joint waveform and MCS selection](diagrams/11-joint-waveform-and-mcs-selection.png)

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

**Pilot savings need a larger transport block.** 5G calculates the transport block size from the resource elements left after DM-RS, multiplied by code rate, modulation order and number of layers [38]. If the calculation still assumes standard DM-RS, removing pilots only lowers the effective code rate. That improves reliability but does not increase the peak rate. For example, going from 2 full DM-RS symbols in a 14-symbol slot to none raises the data positions from 12 to 14 symbols, at most 16.7% more. The present 3GPP formula does not even allow this: it counts at most 156 positions in a resource block, so the step from 1 pilot symbol to none adds no data. See [the limit](15-users-and-traffic.md#limit-in-the-3gpp-block-size-formula).

**With beamforming and MU-MIMO.** The SINR changes when the beam or the paired users change. The number of layers, the pairing, the waveform and the MCS are then linked. To keep the search small, they are decided in this order: beam and pairing, layers, waveform, MCS.

**Relation to AI-native link adaptation.** The method described in [How managed today?](../README.md#how-managed-today) predicts the best MCS for a standard OFDM waveform. It is a strong baseline, and it could be extended with the waveform index as one more choice. The two gains must be reported separately, otherwise a better MCS prediction could be mistaken for a waveform gain.

**What to test**

* Standard OFDM and the adaptive waveform, both with the *same* link adaptation method
* Ideal MCS selection, to show the waveform gain alone, and then real selection with delay
* Time needed to reach the 10% target again after a waveform switch
* Unwanted switching back and forth when two waveforms perform almost equally. A minimum gain and a minimum hold time prevent this

### Outer loop link adaptation (OLLA) in detail

**Short answer.** OLLA is strongly influenced. Its algorithm stays the same, but it needs one offset for each waveform, and the control agent must wait until the offset has settled.

**What OLLA does.** The measured SINR is never exactly right. OLLA adds an offset $\Delta$ to it before the MCS is chosen, and learns the offset from the CRC results:

$$\Delta \leftarrow \Delta + \delta \, \frac{\text{BLER}_{target}}{1-\text{BLER}_{target}} \;\;\text{after an ACK}, \qquad \Delta \leftarrow \Delta - \delta \;\;\text{after a NACK}$$

**Example.** The step $\delta = 1$ dB is an assumption for this example. With a 10% target, a NACK lowers the offset by 1 dB and an ACK raises it by 0.11 dB. If the offset is 3 dB too low, OLLA needs 27 ACKs. With 2 uplink slots in every 5 ms, that takes about **68 ms**.

**Four influences of the adaptive waveform**

1. **The offset belongs to one waveform.** It contains the errors of the SINR measurement *and* of the BLER table of that waveform. Used for another waveform, it gives a wrong MCS: too high means failed blocks, too low means lost capacity.
2. **OLLA is slower than the agent.** The agent may switch every 20 ms, but OLLA can need about 70 ms after a switch. The agent would then judge a waveform by its unsettled MCS and could reject a good one. **This conflict exists in the present settings.**
3. **Two loops learn from the same CRC result.** A failed block can mean a wrong MCS or a wrong waveform. If both loops react, they can work against each other.
4. **A rarely used waveform has an old offset.** The channel may have changed since its last use.

**Project rules**

* Keep one offset for each waveform and each device. Freeze it while the waveform is not used.
* Start a new waveform from its measured SINR-to-BLER table, with a safety margin, and not from the offset of the previous waveform.
* Make the agent slower than OLLA. The hold time must be longer than the settling time, so it has to grow from 20 ms to about 100 ms, or the first results after a switch must not count for the agent.
* Four failures in a row still lead to the fallback at once. Safety does not wait for OLLA.
* Move an old offset slowly back to its start value.

**Status.** OLLA works for one waveform, in `link/adaptation.py`. The agent does not use it yet, and one offset for each waveform is part of WI-7. The conflict is listed as L2-01 in the [technical debt](18-technical-debt.md).

## Link budget

**Short answer.** The adaptive waveform changes two entries of the link budget: how much power the transmitter can really use, and how much SINR the receiver needs. Path loss, noise and antenna gain stay the same.

$$PL_{max} = \underbrace{P_{max} - MPR}_{\text{waveform}} + G_{tx} + G_{rx} + G_{array} - \left(N + \Delta_I\right) - \underbrace{SINR_{req}}_{\text{waveform}} - M_{shadow}$$

$MPR$ is the maximum power reduction, $N$ the noise power including the receiver noise figure, $\Delta_I$ the noise rise caused by interference, and $M_{shadow}$ the shadowing margin. The gain of a waveform over a reference, in dB, is therefore

$$G_{waveform} = \left(MPR_{ref} - MPR_{new}\right) + \left(SINR_{req,ref} - SINR_{req,new}\right)$$

**Diagram 14: where the waveform enters the budget.**

![where the waveform enters the budget](diagrams/14-where-the-waveform-enters-the-budget.png)

**What the waveform changes**

* **Usable transmit power:** A lower PAPR can allow less power reduction. The real limit is set by EVM, ACLR and emission rules, so a PAPR gain does not convert fully into power
* **Required SINR:** Can fall through better channel estimation, tolerance to Doppler and better detection. Can rise if the model meets an unknown channel
* **Pilot energy:** At a fixed amount of data, using 2 pilot symbols of 14 for data instead gives up to 0.67 dB more energy per bit
* **CP energy:** Removing the CP saves up to 0.30 dB in the current configuration, if the receiver can handle the extra interference between symbols
* **Array gain:** Unchanged, as long as removing pilots does not weaken channel knowledge
* **Noise, path loss, shadowing:** Unchanged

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

**What a learned waveform would be worth.** No gain in dB has been measured yet. This table only converts a gain in dB, *if it is measured*, into coverage under the same path loss model.

| Total waveform gain | Range | Covered area |
|---|---|---|
| 1 dB | +6% | +13% |
| 2 dB | +13% | +27% |
| 3 dB | +19% | +42% |

DFT-s-OFDM already has a 2 dB power advantage over CP-OFDM in this example. A learned waveform for the cell edge must therefore be compared with **DFT-s-OFDM**, not only with CP-OFDM.

**When the gain is real**

* **Uplink, cell edge, limited by device power:** Yes, both lower power reduction and lower required SINR help
* **Limited by interference:** Only a lower required SINR helps. If every device sends more power, interference rises too
* **Close to the base station:** Power is not the limit. The gain appears as a higher MCS
* **Downlink with many beams:** Little power gain, because precoding mixes layers. See [Impact on L1 beamforming](07-antennas.md#impact-on-l1-beamforming)
* **High speed:** A lower required SINR is the main benefit, through tolerance to Doppler

**Link to waveform selection.** A device limited by power needs low PAPR, while a fast device with power to spare needs Doppler tolerance. Power headroom, which a device already reports to the base station in 5G, is therefore a useful extra input for choosing the waveform. It is a proposed extension of the context, to be tested in WI-7.

> **Project rule.** Every waveform is compared on its *total* link budget gain. The power reduction is found by backing off the amplifier model until EVM, ACLR and emission limits are met. The required SINR is taken at 10% BLER, for the same data rate, with impairments included. 3GPP defines no power reduction for a learned waveform, so this value must be measured.

## Capacity trade-off

**Short answer.** Removing pilots or the CP frees resources, but usually costs some SINR. It pays off only while the SINR loss is smaller than a limit, and that limit is **tight at low SINR**. A power gain is the opposite: it is worth most at low SINR.

The tables show the ideal (Shannon) limit for one antenna and a flat channel, from `scripts/capacity_tradeoff.py`. They are **upper bounds, not simulated throughput**. The baseline is CP-OFDM with 2 DM-RS symbols in a slot of 14.

| SINR | −10 dB | −5 dB | 0 dB | 5 dB | 10 dB | 20 dB |
|---|---|---|---|---|---|---|
| Baseline in one uplink slot (Mbit/s) | 2.0 | 5.8 | 14.7 | 30.2 | 50.8 | 97.8 |

With the proposed [TDD pattern](04-layer-1-chain.md#frame-structure), the average is about one fifth of these values.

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

![what to optimize at each load](diagrams/15-what-to-optimize-at-each-load.png)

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

![reaction to a poor channel](diagrams/16-reaction-to-a-poor-channel.png)

**What each step can gain**

| Step | Possible gain | Cost |
|---|---|---|
| DFT-s-OFDM instead of CP-OFDM | Up to 2 dB more power for QPSK. See [Link budget](#link-budget) | One layer in this project |
| 5 instead of 51 resource blocks | 10 dB more power on each | Much lower peak rate. At −10 dB the ideal loss is 28%. See [Capacity trade-off](#capacity-trade-off) |
| 4 repetitions | 6 dB with ideal combining | Four times the time |
| HARQ retransmission | About 3 dB for a second copy, plus diversity | Delay |
| Frequency hopping | Diversity, no fixed value | More DM-RS |

**Impact on the different parts**

* **Neural encoder:** Not used outside its trained range
* **Neural decoder:** May still run on the standard waveform if it was trained for low SINR. Otherwise the conventional receiver is used
* **DM-RS:** Full standard pattern. Pilot reduction is switched off
* **Link adaptation:** Low spectral efficiency MCS table, larger SINR margin
* **Scheduler:** Few resource blocks with high power. No MU-MIMO pairing for this user
* **HARQ:** Waveform stays the same for all copies of a block
* **K2:** Short to medium, because old information is even less useful
* **Control channels:** More robust settings, always standard
* **MLOps:** Records poor channels as data for later training

**Could a learned waveform help here?** Possibly. High Doppler and few pilots are cases where published work reports gains [10]. That must be shown for this project first. If WI-5 and WI-6 show a stable gain below −5 dB, the training range and the agent limits can be extended together.

> **Project rules for poor channels**
> * The limits of the agent are equal to the edges of the training range.
> * Poor channels are a separate test set in `configs/channel.yaml` and are never used for training.
> * Every result reports poor channels separately. A better average must not hide a worse cell edge.
> * No adaptive waveform may be worse than the robust standard waveform in any poor channel, once the fallback is included.

---

[← Radio channels: PUSCH, PUCCH, PRACH and others](05-radio-channels.md) · [Contents](../README.md#contents) · [Antennas, beamforming and MU-MIMO →](07-antennas.md)
