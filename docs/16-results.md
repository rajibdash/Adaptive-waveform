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

**1. The best standard setting depends on speed.** In an ideal calculation, one pilot symbol is best at 0 and 3 m/s, 2 at 30 and 60 m/s, and 2 or 3 at 100 m/s depending on SINR. At 100 m/s and 20 dB, 3 give 35% more than 2. *Meaning:* adaptation has value even without AI. [Output](results/adaptation_need.txt)

**2. Delay spread has little influence on the number of pilots.** Within 30 to 300 ns the best choice hardly changes. *Meaning:* for pilots, Doppler and SINR matter most. Delay spread may matter more for spreading and for the CP. [Output](results/adaptation_need.txt)

**3. Removing pilots allows only a small SINR loss.** All pilots together are worth at most 16.7%, compared with 2 full pilot symbols. At 0 dB SINR this advantage is gone after a loss of 0.9 dB, and at 20 dB after 2.9 dB. *Meaning:* a learned waveform must be almost as robust as the standard. [Output](results/capacity_tradeoff.txt)

**4. DFT-s-OFDM keeps an important advantage.** Its PAPR is about 3 dB lower with one layer, but the advantage shrinks with several layers. *Meaning:* a learned waveform for the cell edge must also have a low PAPR. [Output](results/papr.txt)

**5. The context of one device is hard to measure.** Delay spread becomes reliable after about 100 ms of averaging. Low Doppler does not, because phase noise looks like movement. *Meaning:* the measurement must be improved before the waveform can follow the mobility. [3 m/s](results/sounding_3mps.txt), [30 m/s](results/sounding_30mps.txt), [60 m/s](results/sounding_60mps.txt), [100 m/s](results/sounding_100mps.txt)

**6. The safety loop works, but not fast enough.** After a blockage makes the link poor, the slowest device leaves the normal waveform after 15 ms. The proposed target is 10 ms. [Output](results/blockage.txt)

**7. Standard CP-OFDM has a ceiling at high speed and with long echoes,** even without noise. *Meaning:* more transmit power does not help there, but another waveform might. [Output](results/poor_channel.txt)

**8. The standard link works and meets 3GPP limits.** It reaches 70% of the maximum throughput with about 3 dB less than required. *Meaning:* there is now a trusted reference. [Theory](results/link_theory.txt), [QPSK](results/link_qpsk.txt), [16QAM](results/link_16qam.txt), [64QAM](results/link_64qam.txt), [DFT-s-OFDM](results/link_dft_s_ofdm.txt)

**9. Hardware errors decide how many pilots are needed.** Observation 1 comes from an ideal calculation. In the complete link at 15 dB SINR and 100 ns, one pilot symbol shared with data delivers less than two full ones:

* 3 m/s: 28% less (95% interval: 23 to 34%)
* 30 m/s: 54% less (50 to 58%)
* 100 m/s: 65% less (59 to 71%)

These are 12 simulated devices with 50 slots each, from `scripts/check_baseline.py`. The assumed phase noise is a main cause at low speed. Without phase noise, one shared pilot symbol gives 5% more at 3 m/s (1 to 8%). *Meaning:* the ideal advantage of one pilot symbol for slow users does not hold with the present hardware settings.

**10. Fast users need more pilots, also in the complete link.** At 100 m/s, 3 pilot symbols shared with data deliver 50% more than 2 full ones (44 to 55%), and 36% more without phase noise. *Meaning:* adapting the standard setting already helps fast users a lot. A learned waveform must beat this, and not the usual setting.

Outputs with phase noise: [3 m/s](results/baseline_3mps.txt), [30 m/s](results/baseline_30mps.txt), [100 m/s](results/baseline_100mps.txt). Without: [3 m/s](results/baseline_3mps_no_phase_noise.txt), [30 m/s](results/baseline_30mps_no_phase_noise.txt), [100 m/s](results/baseline_100mps_no_phase_noise.txt). Files marked as stopped do not contain all settings, and DFT-s-OFDM is missing.

**11. Interim: a learned waveform delivers more data than the best standard signal.** Measured before the training was finished, with an ideal code. All systems met the same channels, and the values are bits per grid position:

| SINR | Classical | Standard, neural decoder | Fixed learned | Adaptive learned |
|---|---|---|---|---|
| 5 dB | 1.52 | 1.56 | 1.55 | 1.63 |
| 15 dB | 3.35 | 3.64 | 3.84 | 3.88 |
| 25 dB | 4.46 | 4.91 | 5.32 | 5.38 |

The adaptive waveform gains 4.1% (±0.6), 6.6% (±0.5) and 9.5% (±0.4) over the standard signal with an equal decoder. The ranges are 95% intervals over 390 simulated devices for each SINR. They do not contain the spread between training runs. Compared with the *fixed* learned waveform it gains 4.6%, 1.1% and 1.0%. *Meaning:* the learned signal helps, but following the channel matters mainly at low SINR. Hypothesis H2, a gain that grows with speed, is not confirmed. [5 dB](results/interim_waveform_rate_5db.txt), [15 dB](results/interim_waveform_rate_15db.txt), [25 dB](results/interim_waveform_rate_25db.txt), [channels never trained](results/interim_waveform_rate_held_out_15db.txt), [PAPR and ACLR](results/interim_waveform_radio.txt)

## Outcome so far

* **Only partly supported:** that the best setting differs between users. The ideal calculation shows it. In the complete link with the assumed phase noise, 3 pilot symbols shared with data were the best tested setting at 3, 30 and 100 m/s (15 dB SINR, 100 ns). Other SINR values are still missing.
* **Corrected:** the first claim about measurement accuracy. It was true for averages over many channels, but not for one device.
* **New requirement:** OLLA, the context measurement and the agent need matching speeds. See [OLLA](06-link-and-capacity.md#outer-loop-link-adaptation-olla-in-detail).
* **Interim answer:** a learned waveform beats the best standard setting in simulation, see observation 11. The final result is open.

## Which results are still missing

* Standard link with DFT-s-OFDM on this project's channels, other SINR values and other delay spreads (WI-3)
* Final results of the neural decoder and the learned waveforms, with soft-bit quality, real coding and the stress test (WI-4 to WI-6)
* Gain for a complete cell with many users and real traffic (WI-7)
* Anything measured on a real radio (WI-9)

---

[← Users and traffic: low latency, FWA and others](15-users-and-traffic.md) · [Contents](../README.md#contents) · [Benefits and costs for the operator →](17-operator-benefits.md)
