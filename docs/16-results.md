[← Users and traffic: low latency, FWA and others](15-users-and-traffic.md) · [Contents](../README.md#contents) · [Benefits and costs for the operator →](17-operator-benefits.md)

# 16. Results and observations

**Author**: Rajib Dash · Step 16 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** What the simulations and calculations have shown so far, what follows from it, and where the output is stored.

**On this page**

* [Where the results are](#where-the-results-are)
* [Observations](#observations)
* [Outcome so far](#outcome-so-far)
* [Which results are still missing](#which-results-are-still-missing)

## Where the results are

* **`docs/results/`** holds the text output of every check. It is in git, and each file starts with the command that made it. `python scripts/make_results.py` creates all of them again.
* **`docs/figures/`** holds the figures, made by `scripts/make_figures.py`.
* **`results/`** will hold large files from training, such as model checkpoints. It is created by `scripts/train_waveforms.py` and is not stored in git.
* **`data/`** holds generated channel data, also not in git.

## Observations

> **Decoder changed on 2026-12-25.** The LDPC decoder now uses the exact check rule instead of the min-sum shortcut, which was too weak for very uncertain bits. The standard link needs 0.3 to 0.7 dB less signal with it. All results on this page are measured with the new decoder, except where the old one is named.

**1. The best standard setting depends on speed.** In an ideal calculation, one pilot symbol is best at 0 and 3 m/s, 2 at 30 and 60 m/s, and 2 or 3 at 100 m/s depending on SINR. At 100 m/s and 20 dB, 3 give 35% more than 2. *Meaning:* adaptation has value even without AI. [Output](results/adaptation_need.txt)

**2. Delay spread has little influence on the number of pilots.** Within 30 to 300 ns the best choice hardly changes. *Meaning:* for pilots, Doppler and SINR matter most. Delay spread may matter more for spreading and for the CP. [Output](results/adaptation_need.txt)

**3. Removing pilots allows only a small SINR loss.** All pilots together are worth at most 16.7%, compared with 2 full pilot symbols. At 0 dB SINR this advantage is gone after a loss of 0.9 dB, and at 20 dB after 2.9 dB. *Meaning:* a learned waveform must be almost as robust as the standard. [Output](results/capacity_tradeoff.txt)

**4. DFT-s-OFDM keeps an important advantage.** Its PAPR is about 3 dB lower with one layer, but the advantage shrinks with several layers. *Meaning:* a learned waveform for the cell edge must also have a low PAPR. [Output](results/papr.txt)

**5. The context of one device is hard to measure.** Delay spread becomes reliable after about 100 ms of averaging. Low Doppler does not, because phase noise looks like movement. *Meaning:* the measurement must be improved before the waveform can follow the mobility. [3 m/s](results/sounding_3mps.txt), [30 m/s](results/sounding_30mps.txt), [60 m/s](results/sounding_60mps.txt), [100 m/s](results/sounding_100mps.txt)

**6. The safety loop works, but not fast enough.** After a blockage makes the link poor, the slowest device leaves the normal waveform after 15 ms. The proposed target is 10 ms. [Output](results/blockage.txt)

**7. Standard CP-OFDM has a ceiling at high speed and with long echoes,** even without noise. *Meaning:* more transmit power does not help there, but another waveform might. [Output](results/poor_channel.txt)

**8. The standard link works and meets 3GPP limits.** It reaches 70% of the maximum throughput with about 3 dB less than required. *Meaning:* there is now a trusted reference. [Theory](results/link_theory.txt), [QPSK](results/link_qpsk.txt), [16QAM](results/link_16qam.txt), [64QAM](results/link_64qam.txt), [DFT-s-OFDM](results/link_dft_s_ofdm.txt)

**9. Hardware errors decide how many pilots are needed.** Observation 1 comes from an ideal calculation. In the complete link at 15 dB SINR and 100 ns, one pilot symbol shared with data delivers less than two full ones:

* 3 m/s: 27% less (95% interval: 22 to 31%)
* 30 m/s: 54% less (50 to 57%)
* 100 m/s: 67% less (64 to 71%)

These are 12 simulated devices with 50 slots each, from `scripts/check_baseline.py`. The assumed phase noise is a main cause at low speed. Without phase noise, one shared pilot symbol gives 8% more at 3 m/s (4 to 11%). *Meaning:* the ideal advantage of one pilot symbol for slow users does not hold with the present hardware settings.

**10. Fast users need more pilots, also in the complete link.** At 100 m/s, 3 pilot symbols shared with data deliver 44% more than 2 full ones (40 to 49%), and 42% more without phase noise. DFT-s-OFDM with 2 full pilot symbols delivers 12 to 17% less than CP-OFDM at the same power. Its lower PAPR allows more power, which is not used here. *Meaning:* adapting the standard setting already helps fast users a lot. A learned waveform must beat this, and not the usual setting.

Outputs with phase noise: [3 m/s](results/baseline_3mps.txt), [30 m/s](results/baseline_30mps.txt), [100 m/s](results/baseline_100mps.txt). Without: [3 m/s](results/baseline_3mps_no_phase_noise.txt), [30 m/s](results/baseline_30mps_no_phase_noise.txt), [100 m/s](results/baseline_100mps_no_phase_noise.txt).

**11. A learned waveform delivers more data than the best standard signal.** All systems met the same channels. The values are bits per grid position with an ideal code:

| SINR | Classical | Standard, neural decoder | Fixed learned | Adaptive learned |
|---|---|---|---|---|
| 5 dB | 1.58 | 1.62 | 1.62 | 1.68 |
| 15 dB | 3.42 | 3.71 | 3.92 | 3.96 |
| 25 dB | 4.50 | 4.93 | 5.36 | 5.41 |

The adaptive waveform gains 3.6% (±0.3), 6.5% (±0.2) and 9.5% (±0.2) over the standard signal with an equal decoder. The ranges are 95% intervals over 1170 simulated devices for each SINR. They do not contain the spread between training runs. For the two pairs of speed and delay that were never trained, the gain is 4.2%, 7.6% and 8.1% (±0.3) at 5, 15 and 25 dB. [5 dB](results/waveform_rate_training_5db.txt), [15 dB](results/waveform_rate_training_15db.txt), [25 dB](results/waveform_rate_training_25db.txt), [never trained, 5 dB](results/waveform_rate_held_out_5db.txt), [never trained, 15 dB](results/waveform_rate_held_out_15db.txt), [never trained, 25 dB](results/waveform_rate_held_out_25db.txt)

**12. With an ideal code, following the channel matters at low SINR.** Compared with the *fixed* learned waveform, the adaptive one gains 3.9% (±0.2), 0.8% (±0.1) and 0.9% (±0.1) at 5, 15 and 25 dB. At 5 dB the fixed one is not better than the standard (−0.2% ±0.5). *Meaning:* hypothesis H2, a gain that grows with speed, is not confirmed. At 25 dB the gain over the standard is even smaller at 100 m/s (7.6%) than at 3 m/s (10.1%).

**13. The network turns pilots into partial pilots.** It keeps the pilot places of the standard signal from which the training started, but these places also carry data. At 15 dB the known part takes 4.7% of the power at 3 m/s and 6.2% at 100 m/s. The standard signal spends 7.1% and 10.7%. *Meaning:* the waveform does react to mobility, as intended. [Output](results/waveform_signal.txt)

**14. The gain holds for unknown channel profiles.** For TDL-B and TDL-E, which were never trained, the adaptive waveform gains 3.6% (±0.4), 6.7% (±0.2) and 9.4% (±0.2) at 5, 15 and 25 dB. [5 dB](results/waveform_rate_unseen_profiles_5db.txt), [15 dB](results/waveform_rate_unseen_profiles_15db.txt), [25 dB](results/waveform_rate_unseen_profiles_25db.txt)

**15. The ACLR limit is met, the PAPR limit narrowly not.** The ACLR is at least 34.3 dB at full bandwidth, and the limit is 30 dB. At full bandwidth, the PAPR of the adaptive waveform is 10.8 dB, and 10.9 dB for the fixed one. CP-OFDM has 10.8 dB in the same measurement. The limit of 10.7 dB is therefore narrowly missed by all three. [Output](results/waveform_radio.txt)

**16. With the real LDPC code, the gain remains at 15 and 25 dB, but not at 5 dB.** Gain of the adaptive waveform over the standard signal, 400 devices, 100 ns, no repetition:

| Speed | 5 dB | 15 dB | 25 dB |
|---|---|---|---|
| 3 m/s | −1.0% (±5.7) | +5.6% (±1.9) | +9.5% (±2.1) |
| 30 m/s | −1.7% (±3.6) | +4.2% (±2.5) | +7.9% (±2.1) |
| 100 m/s | −0.7% (±4.1) | +8.3% (±3.2) | +7.7% (±2.8) |

All devices use one block size here, the best one for each system. With the best size for each device, the gain is 0.0 to 1.0% (±0.9) at 5 dB and 4.1 to 7.2% (±0.6) at 15 dB. The files also show this value for 25 dB, but it is too low: many devices reach the largest tested block of 4.75 bits per position.

At 5 dB, the *fixed* learned waveform is worse than the standard (5 to 8%). *Meaning:* an ideal code alone is not enough to judge a waveform, and weak users should stay on the standard. [3 m/s](results/waveform_coded_3mps.txt), [30 m/s](results/waveform_coded_30mps.txt), [100 m/s](results/waveform_coded_100mps.txt)

**Why the gain disappears at 5 dB.** The learned waveforms always carry 6 bits per position, while the standard uses 4 at 5 dB. Each bit is then more uncertain, and a real code probably loses more. In an analysis with 1200 other devices and the best block size for each one, the gain falls from 3.7% with an ideal code to 0.3% (±0.6) with the real one. If all devices share one block size, a second effect adds to this: devices in good moments gain most, but those in bad moments decide how many blocks fail. The old min-sum decoder made the loss larger. That the number of bits is the reason is likely, but not proven. [Analysis](results/low_sinr_cause.txt)

**Waveforms with 4 bits are trained, but not finished.** They cover −5 to 7.5 dB. With an *ideal* code, the adaptive one gains 4.4% (±0.3) at 0 dB and 3.7% (±0.3) at 5 dB over the standard signal. A control with 6 bits, trained on the same range, gains the same. So the ideal code sees no difference between 4 and 6 bits. The test with the real code, which decides the question, is still missing. [0 dB](results/waveform_low_sinr_rate_0db.txt), [5 dB](results/waveform_low_sinr_rate_5db.txt)

**17. The stress test shows where the networks fail.** They stay ahead in most cases, also at full bandwidth (4.6% over the standard signal). The exceptions:

* **Delay spread assumed as 30 ns instead of 300 ns:** all neural systems are worse than the classical receiver, the adaptive one by 30%.
* **Speed assumed as 3 m/s instead of 100 m/s:** the adaptive waveform is 8% worse than the standard signal with a neural decoder.
* **SINR of −5 dB:** the fixed waveform is worse than the classical receiver, and the adaptive one is 4% worse than the standard signal.
* **Echoes longer than the cyclic prefix:** no advantage over the standard signal.

*Meaning:* the agent must choose the standard when the measurement is doubtful. [Channel](results/waveform_robustness_channel.txt), [knowledge and hardware](results/waveform_robustness_knowledge.txt), [full bandwidth](results/waveform_robustness_bandwidth.txt)

**18. The soft bits of the neural decoders are honest.** Claimed and real certainty differ by at most 0.02. The classical receiver claims up to 0.04 too little. [Output](results/waveform_calibration.txt)

## Outcome so far

* **Only partly supported:** that the best setting differs between users. The ideal calculation shows it. In the complete link with the assumed phase noise, 3 pilot symbols shared with data were the best tested setting at 3, 30 and 100 m/s (15 dB SINR, 100 ns). Other SINR values are still missing.
* **Corrected:** the first claim about measurement accuracy. It was true for averages over many channels, but not for one device.
* **New requirement:** OLLA, the context measurement and the agent need matching speeds. See [OLLA](06-link-and-capacity.md#outer-loop-link-adaptation-olla-in-detail).
* **Answer so far:** a learned waveform beats the best standard setting in simulation at 15 and 25 dB SINR, but not at 5 dB with the real code, see observations 11 to 18. Other random seeds, several antennas and measured channel values are open.

## Which results are still missing

* Standard link on this project's channels at other SINR values and other delay spreads (WI-3)
* The 4-bit waveforms with the real code at 0 and 5 dB (WI-5, WI-6)
* Learned waveforms with other random seeds, wider bandwidth in training, and measured instead of exact channel values (WI-4 to WI-6)
* Gain for a complete cell with many users and real traffic (WI-7)
* Anything measured on a real radio (WI-9)

---

[← Users and traffic: low latency, FWA and others](15-users-and-traffic.md) · [Contents](../README.md#contents) · [Benefits and costs for the operator →](17-operator-benefits.md)
