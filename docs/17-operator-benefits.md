[← Results and observations](16-results.md) · [Contents](../README.md#contents) · [Technical debt →](18-technical-debt.md)

# 17. Benefits and costs for the operator

**Author**: Rajib Dash · Step 17 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** What an operator could gain, where it pays off, what it costs, and how it could be introduced step by step.

> **How to read the numbers.** The adaptive waveform has only been tested [in simulation](16-results.md#observations), with one training run. The numbers below are ideal limits or simple models from this repository. They show the possible size of an effect and are not a promise.

**On this page**

* [Possible benefits](#possible-benefits)
* [Where it pays off](#where-it-pays-off)
* [What it costs](#what-it-costs)
* [How much of the gain reaches the network](#how-much-of-the-gain-reaches-the-network)
* [Introduction in four steps](#introduction-in-four-steps)
* [Wider view](#wider-view)
* [Questions an operator should ask](#questions-an-operator-should-ask)

## Possible benefits

**More uplink capacity on the same spectrum.** Slow users need fewer pilots, and fast users get a more suitable signal. In an ideal calculation without hardware errors, choosing the best standard setting gives about 7% for slow users and up to 35% for very fast users with good SINR. Removing all pilots would give at most 16.7%, and only 7.7% compared with the best standard setting for a single user.

**Better service at high speed.** Trains and motorways gain most, because the usual setting fits them least.

**More range at the cell edge.** Each 1 dB gained in the link budget gives about 6% more range and 13% more area in the example model. This gain needs a waveform with a lower PAPR or a lower required SINR.

**Shorter waiting time in busy cells.** In a simple queue model, a cell with 90% load that needs no pilots has an average delay of 3.7 instead of 10 units. This is the ideal case with all users.

**Later investment.** If busy cells get more capacity, additional carriers or sites may be needed later. The amount cannot be stated before cell simulations exist (WI-7).

**A path to 6G.** The feature stays within OFDM, the waveform already agreed for the 6G downlink and uplink [22]. Experience with model management, testing and fallback can be used for other AI functions in L1.

## Where it pays off

* **High-speed rail and motorways: best case.** High Doppler, and usual pilots that do not fit.
* **Stationary receivers for home internet: moderate.** Channels change slowly, so pilots can be saved. Such devices also have more power for computing.
* **Busy city cells: open.** Many users move slowly, but interference and MU-MIMO dominate. Pilots also separate users, so fewer can be removed.
* **Cell edge in rural areas: only with low PAPR.** The usable device power is the limit there, not the pilots.
* **Lightly loaded cells: little value.** Capacity is not scarce. Standard OFDM saves the energy of the neural decoder.

## What it costs

* **Computing in the base station.** The example decoder needs about 2 trillion multiplications per second for one antenna and one layer. MU-MIMO needs a multiple of that.
* **Energy.** The decoder uses power whenever it runs. The gain must be compared in energy per delivered bit, not only in throughput.
* **Devices.** Levels 2 and 3 need new device software or hardware.
* **Testing.** Every encoder and decoder pair must be tested together, also between vendors.
* **Operation.** Models need versions, monitoring and a way back. This is new work for the network operations team.
* **Signaling.** About 2 bits in each grant, and the storage of waveform lists.

## How much of the gain reaches the network

Only devices that support the feature gain. If a share $p$ of the traffic comes from such devices and each gains $g$, the cell gains

$$G = \frac{1}{(1-p) + \frac{p}{1+g}} - 1$$

Example with the upper limit $g$ = 16.7%, which is not an expected value:

* With 10% of the traffic: **1.4%**
* With 30% of the traffic: **4.5%**
* With 60% of the traffic: **9.4%**

In the proposed TDD pattern, only 2 of 10 slots are full uplink slots. The first phase of the project improves these slots and **not the downlink**, where most networks carry most of their data.

## Introduction in four steps

1. **Adapt the standard pilots. No AI and no new waveform.** The number of additional DM-RS positions is already a 5G RRC setting [53]. The base station could set it by speed. Changing it needs an RRC reconfiguration, so it follows slow changes only. *This is a low-risk first step, and it sets the baseline that AI must beat.*
2. **Neural receiver in the base station.** One-sided, works with devices that send the standard signal, and can be switched off for each cell.
3. **Learned waveforms with selected devices.** For example stationary receivers or trains, where operator and vendors control both ends.
4. **General use.** Only after standardization and tests between vendors.

After each step the operator can stop and keep the gain reached so far.

## Wider view

* **Vendors.** With a two-sided model, device and network vendors depend on each other. A reference decoder or a published test set could reduce this.
* **Standardization.** No agreed 3GPP feature for a learned waveform was found. The 6G specification period is the realistic window.
* **Regulation.** The transmitted signal must meet the same emission limits as today. A model update that changes the signal may need new conformance tests.
* **Security.** A model file must be signed and checked. A manipulated signal could try to mislead the context measurement or the agent, so the fixed safety rules also limit an attack.
* **Neighbouring cells and shared networks.** A learned signal is different interference for others. Its effect on cells without the feature must be tested.
* **Services.** Voice, emergency calls and very short delays stay on standard OFDM.
* **Sensing and positioning.** Pilots are also used to measure position and surroundings. Fewer pilots could harm these services. SRS is therefore kept.
* **Other frequency bands.** At higher carriers Doppler and phase noise grow, so the need is larger but the measurement is harder. Only 3.5 GHz has been studied.
* **Traffic.** Small packets gain less than large uploads, because control information is a larger part of them.

## Questions an operator should ask

1. How is the speed of my users distributed, and which pilot setting do my cells use today?
2. Is my limit the uplink, the downlink or the cell edge?
3. How much of the traffic comes from devices that could support the feature?
4. Does the base station have free computing capacity in the busy hour?
5. What does one delivered bit cost in energy, with and without the neural decoder?

---

[← Results and observations](16-results.md) · [Contents](../README.md#contents) · [Technical debt →](18-technical-debt.md)
