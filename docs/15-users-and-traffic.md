[← Project structure and risks](14-project-structure.md) · [Contents](../README.md#contents) · [Results and observations →](16-results.md)

# 15. Users and traffic: low latency, FWA and others

**Author**: Rajib Dash · Step 15 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** The feature is chosen for each device and each kind of data. It suits large uploads and stationary or fast users. It is switched off for low-latency data.

**On this page**

* [How the choice is made](#how-the-choice-is-made)
* [Low-latency users](#low-latency-users)
* [Fixed wireless access (FWA)](#fixed-wireless-access-fwa)
* [Other users](#other-users)
* [Different kinds of traffic](#different-kinds-of-traffic)
* [Slices and service classes](#slices-and-service-classes)
* [Limit in the 3GPP block size formula](#limit-in-the-3gpp-block-size-formula)
* [What the scheduler has to do](#what-the-scheduler-has-to-do)

## How the choice is made

Three questions decide whether an adaptive waveform is used:

1. **Is the data urgent or critical?** If yes, standard OFDM.
2. **Is the packet large?** Small packets gain nothing, see [below](#different-kinds-of-traffic).
3. **Does the channel of this user differ from what the usual setting is made for?** Very slow and very fast users gain most.

The present agent knows the channel and an "urgent" mark for each block. It does not know the packet size or the service yet. This is L2-07 in the [technical debt](18-technical-debt.md).

## Low-latency users

*Examples: factory control, remote operation, some games.*

**Today's rule: standard OFDM, always.** The agent has a fixed rule for urgent data, and it is tested. There are five reasons:

1. **The decoder must wait.** The planned neural decoder needs the complete slot. A conventional receiver can start after the first pilot symbol.
2. **Transmissions are short.** Low-latency data often uses only a few symbols. A network trained on 14 symbols does not fit.
3. **There is no time to repeat.** HARQ cannot repair an error of the neural network if the deadline has passed.
4. **The error target is much lower.** 5G has a channel quality table for an error rate of 0.00001 [38], against 0.1 for normal data. To show such a rate with some confidence, millions of test blocks are needed.
5. **Configured grants have no index.** They save time by sending without a new grant. The waveform must then be fixed in advance.

**The waiting time comes mainly from the frame.** In 7D1S2U, data that arrives just after the last uplink slot waits 4 ms for the next full uplink slot. No waveform can shorten this. Low-latency services need another TDD pattern or FDD.

**How these users still benefit.** If large uploads need fewer resource blocks, more are free for urgent data.

**A conflict to solve.** The base station can tell a device to stop a running uplink so that urgent data of another device fits in. 5G has a cancellation message for this [51]. If a learned waveform spreads each bit over the whole slot, stopping it can damage the complete block and not only a part. Such waveforms must be tested with missing symbols.

**What would be needed to use it later:** a decoder for 2 to 7 symbols, a pilot in the first symbol, a fixed waveform for each configured grant, and proof of the very low error rate.

## Fixed wireless access (FWA)

*A stationary receiver at a house or office replaces a cable.*

**FWA is one of the best cases to start with:**

* **The channel hardly changes.** The ideal calculation for a static user gives 7 to 8% more data with one pilot symbol than with 2. This calculation has no phase noise. With the assumed phase noise, one pilot symbol is worse, see [Results](16-results.md#observations).
* **Averaging is easy.** The context can be measured over seconds, which avoids most problems of measuring a single slot.
* **Low signaling.** The waveform changes rarely, so a MAC CE or RRC setting is enough, and no bits are needed in each grant.
* **OLLA settles** and stays settled, because the waveform is rarely switched.
* **The device can compute.** It has mains power and space for cooling.
* **One owner.** The operator often selects the device. That makes a two-sided model realistic before a common standard exists.
* **One place, one channel.** The networks can be fine-tuned for a location. Published work found clear improvements from this [20].

**What is different for FWA**

* **The downlink matters most.** Homes mainly download. The uplink phase of this project helps only a small part of the traffic. FWA is therefore the natural first case for the *downlink* phase, with the neural decoder in the receiver.
* **SINR is often high.** Then 256QAM is used and hardware errors set the limit. The simulator reaches only about 22 dB with its hardware errors, and 256QAM is not included yet.
* **The channel is not completely static.** Moving trees and cars change it. The direct path is usually strong, and this is the case in which the Doppler estimate is wrong today (L1-18).
* **Busy hours.** Many homes use the network in the evening. Capacity is most valuable then, but the decoder needs capacity at the same time.
* **Most of the FWA gain needs no AI.** The number of pilots is a standard setting. AI must bring more than that.

## Other users

* **Smartphones, walking or indoors:** like FWA, but the battery limits the encoder, and hands and bodies change the channel. Small to moderate gain.
* **Cars and trains:** the largest expected gain. The context must be measured quickly, and handovers interrupt the feature often.
* **Sensors and simple devices:** not supported. Their packets are small and their computing power is low.
* **Cell edge:** the robust waveform, DFT-s-OFDM. The device power is the limit.

## Different kinds of traffic

The gain depends on the packet size. The numbers are resource blocks for one packet at MCS 13, with 2, 1 and 0 pilot symbols. [Output](results/traffic_gain.txt)

* **Voice-like packet, 320 bits:** 2, 2 and 2 blocks. **No gain.** A packet cannot use less than whole resource blocks.
* **Small message, 1000 bits:** 4, 4 and 4 blocks. **No gain.**
* **Part of a large upload, 12,000 bits:** 44, 40 and 40 blocks. **About 9% fewer blocks.**

For typical services this means:

* **Uploads of photos, video and backups:** best case. Large blocks, and a repetition does no harm.
* **Video calls and live video:** good if the blocks are large. The rate should stay steady, so a waveform with stable BLER is better than one with the highest average.
* **Downloads and streaming:** little effect in the uplink phase. The uplink then carries mainly short confirmations. The gain comes with the downlink phase.
* **Web and chat:** small and irregular packets. After a pause the context may be older than 100 ms, so standard OFDM is used first.
* **Voice and emergency calls:** standard OFDM.
* **Games and control data:** standard OFDM, as for low-latency users.
* **Augmented reality:** mixed. Position data is urgent and small, while the camera video is large. The two flows need different treatment on the same device.
* **Signaling:** always standard OFDM.

If one block contains data of several services, the strictest one decides.

## Slices and service classes

**In short:** the *service* decides whether an adaptive waveform may be used. The *radio channel* decides which one fits. This section is a design proposal. The code knows only the "urgent" mark so far.

**What 5G offers today**

* A **network slice** is a logical network for one kind of service. Six types are standardized, for example eMBB for broadband, URLLC for very reliable and fast links, and MIoT for sensors [63].
* A **service class (5QI)** sets the delay and error rate of each data flow [63]. Class 9 (file transfer, buffered video) allows 300 ms. Class 80 (augmented reality) and class 82 (factory automation) allow 10 ms.
* One device can use up to eight slices [63]. Uploads and urgent data can therefore come from the *same* device.

The slice alone is not precise enough, because it can contain several service classes. **The rule must therefore use both.**

**Proposed rule**

| Service | Waveform | What is optimized |
|---|---|---|
| File upload, backup (eMBB) | Adaptive | Highest average data rate |
| Live video upload (eMBB) | Adaptive, if the block error rate is stable | Steady data rate |
| Fixed wireless access | Adaptive, changed rarely | Data rate, few switches |
| Augmented reality | Camera video: adaptive only if the delay budget allows it. Position data: standard OFDM | Delay first, then data rate |
| Factory automation (URLLC) | Standard OFDM | Reliability and delay |
| Sensors (MIoT) | Standard OFDM | Battery life |
| Voice, emergency calls, signaling | Standard OFDM | Reliability |

**The device fills the block, not the base station.** The base station chooses the waveform in the grant. Only afterwards does the device decide which data it puts into the block, by priority [52]. Urgent data could therefore end up in a learned waveform by mistake.

5G already has a remedy. Each logical channel can be limited to certain grants [52]:

* **By duration:** urgent channels may only use short transmissions. The adaptive waveform fills a complete slot, so they stay out of it.
* **By priority:** urgent channels may only use grants with a high priority index. Adaptive waveforms are sent with a low one.

Neither needs a change to the standard. The scheduler must then offer suitable grants for urgent data as well, or it would have to wait.

**Rules for the design**

1. **Safety comes first.** A slice can forbid the adaptive waveform, but it can never switch off a safety rule of the agent.
2. **Standard OFDM is the default.** A slice without a setting does not use the learned waveform.
3. **Slices are judged separately.** The agent keeps the results of each service group apart, because the best waveform for a backup is not the best one for live video.
4. **Learning has a limit.** Trying a new waveform costs some data. Each slice sets how much, and for guaranteed data rates it is zero.
5. **The decoder is shared fairly.** Each slice gets a reserved part of the computing capacity. If it is used up, standard OFDM is used and nobody waits.
6. **The promise does not depend on AI.** The guaranteed rate of a slice is planned with standard OFDM. A gain of the learned waveform is extra capacity.

**What the operator could gain.** Resource blocks saved on large uploads can be given to slices with guarantees. A [first simulation](16-results.md#observations) points in this direction, but it is not proven yet.

**What is missing.** The agent needs the slice, service class, packet size and delay budget, and the simulator needs a scheduler with several services. This belongs to WI-7, see L2-07 and L2-22 in the [technical debt](18-technical-debt.md).

## Limit in the 3GPP block size formula

**This was found while calculating the values above.** 3GPP counts at most 156 data positions in one resource block [38]. A slot has 168 positions. With 2 pilot symbols 144 are left for data, with 1 pilot 156, and with none 168.

* From 2 pilots to 1, the block grows by 7 to 10% for the full band.
* From 1 pilot to 0, **it does not grow at all**. The 12 extra positions only add protection.

The 16.7% named for a waveform without pilots is therefore a physical limit. Under the present 5G rules, a waveform without pilots carries the same data as one with 1 pilot symbol, but with more protection. To use the rest, the standard needs another formula or a higher code rate must be chosen.

## What the scheduler has to do

* Mark each block with its slice, service class (5QI), size and deadline.
* Offer adaptive waveforms only for large, non-urgent blocks.
* Give the decoder capacity first to users with the highest *gain for each operation*, and not simply to those with the best channel.
* Never delay urgent data because a neural decoder is busy.
* Report the gain for each user type and service, and not only as an average of the cell.

---

[← Project structure and risks](14-project-structure.md) · [Contents](../README.md#contents) · [Results and observations →](16-results.md)
