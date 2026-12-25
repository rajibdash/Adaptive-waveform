[← The purpose, phrase by phrase](01-purpose.md) · [Contents](../README.md#contents) · [AI/ML in Layer 1 →](03-ai-in-layer-1.md)

# 2. The concept and published research

**Author**: Rajib Dash · Step 2 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** What multipath and movement do to OFDM, and what other researchers have measured.

**On this page**

* [What the channel does to the waveform](#what-the-channel-does-to-the-waveform)
* [Research that supports each mechanism](#research-that-supports-each-mechanism)
* [Neural receiver progress](#neural-receiver-progress)
* [Comparison: legacy OFDM and AI-native adaptive waveform](#comparison-legacy-ofdm-and-ai-native-adaptive-waveform)
* [Published evidence for these features](#published-evidence-for-these-features)
* [Where 6G standardization stands](#where-6g-standardization-stands)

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

## Neural receiver progress

The neural receiver is a practical first step because it can work without changing the transmitted signal.

* **DeepRx [17]:** Replaces the receiver chain from frequency-domain signal to soft bits, and outperforms traditional methods. *Validation:* Simulation with 3GPP channel models.
* **Multi-user MIMO neural receiver [18]:** Within 1 dB of an LMMSE and K-best baseline at much lower complexity. *Validation:* Hardware in the loop.
* **Real-time neural receiver [19]:** Inference under 1 ms on an NVIDIA A100 GPU, with less than 0.7 dB loss from the latency limit. *Validation:* Link simulation and GPU inference timing.
* **Site-specific fine-tuning [20]:** Substantial error-rate improvement from real 5G NR measurements, including high-mobility outdoor data. *Validation:* Over-the-air data.
* **Digital twin-trained receiver [21]:** 16.2 Mb/s at a non-line-of-sight corner, against 4.1 Mb/s for the conventional receiver and 2.4 Mb/s for a 3GPP-trained neural receiver. *Validation:* Over the air with USRP B210 radios.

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
| Standardization | 4G, 5G and the 6G baseline | None found for a fully learned waveform | See [Future design?](../README.md#future-design) |

In this project, the adaptive waveform in the third column stays within the OFDM category. DFT-s-OFDM is a second conventional reference, because it is supported next to CP-OFDM in the 6G uplink [22].

> **Out of scope.** OTFS and AFDM are reported to be more robust to ICI than OFDM [15], and earlier work covers AFDM design [14] and switching between OTFS and OFDM [12]. They are listed only as background. OTFS can be reconsidered if vendor hardware support is confirmed.

## Published evidence for these features

Both features adapt how OFDM is used. Neither one learns the transmitted OFDM signal itself, and that is the gap this project addresses.

* **AI-native link adaptation:** Ericsson reports about 10% average spectral efficiency gain over rule-based link adaptation in live trials, with 25% at certain sites. Throughput gains are up to 20% across sites and reach 50% at the high end [27]. A Cloud RAN proof of concept with AT&T on Intel Xeon 6 reported up to 20% higher throughput [28].
* **AI-managed beamforming:** A trade press report on a T-Mobile US trial gives about 16% higher downlink user throughput and 12% better spectral efficiency [29].

> **Evidence note.** These are vendor or operator figures, not independent benchmarks. The 10% and 20% figures above match Ericsson's published claims. The statement that beamforming doubles capacity for high-traffic users could not be confirmed from a source that gives a baseline and test conditions, so it needs a citation before publication.

## Where 6G standardization stands

* 3GPP has agreed to use CP-OFDM in the 6G downlink. The uplink supports CP-OFDM and DFT-s-OFDM [22].
* A review of early 6G standardization describes CP-OFDM as the retained baseline, without precluding chirp-oriented or Doppler-oriented waveforms, and reports that waveform enhancement questions remain in study. It also notes that 3GPP does not standardize the AI/ML models themselves [23].
* Release 21 will contain the 6G specifications and runs from March 2027 to the end of 2028. Ericsson expects the first commercial 6G systems in 2030 [22].
* A 3GPP-oriented proposal argues for standardizing how AI functions are configured, validated, activated, monitored and reverted to conventional operation, not the models or their weights. Its case study is reference signals adapted to a neural receiver [26].

> **Evidence note.** The 2030 date matches Ericsson's stated expectation. The February 2026 Ericsson and Qualcomm announcement speaks of AI-native, context-aware 6G *networks* and does not mention a new or learned waveform [30]. The learned OFDM-based waveform described here is therefore a **research direction**, not an announced product or an agreed 3GPP feature. Staying within OFDM keeps it close to the agreed 6G baseline.

---

[← The purpose, phrase by phrase](01-purpose.md) · [Contents](../README.md#contents) · [AI/ML in Layer 1 →](03-ai-in-layer-1.md)
