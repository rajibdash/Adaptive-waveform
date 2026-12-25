# Literature review (WI-1)

Status: in progress. The five closest papers were checked in their full text (main sections read, the rest searched by keyword). All other references are still open.
Reference numbers match the [README](../README.md#references). "Not found" means that neither the main sections nor the keyword search showed it.

| Paper | Transmitted signal follows the current channel | PAPR or ACLR limits | Signaling cost counted | Over-the-air test | Mobility tested | Pages |
|---|---|---|---|---|---|---|
| [1] Learned waveform | No. Filter and constellation are fixed after training. Single-carrier, not OFDM | Both | Not found | Not found | Not found | 1, 2 |
| [10] DeepOFDM | No. One modulator trained over all speeds and SINR values | PAPR, as a training penalty | Not found | Yes, two radios about 5 m apart, indoors, no movement | Simulated, 0 to 100 m/s | 1 to 6, 12, 13 |
| [11] ModNet | No. Training phases II and III lead to one fixed modulation for all channels | Not found | Not found | Not found | Simulated, 360 and 500 km/h | 1 to 6 |
| [13] Channel adapter | No. The constellation is learned once, only the receiver adapter is updated | PAPR, as a training constraint | Not found | Not found | Simulated, 30, 120 and 300 km/h | 1 to 6, 8 to 10 |
| [9] OML-CAE | By online training with few pilots | Not found | Not found | Not found, only cited from other work | Not found | 1 to 3 |

**Findings that matter for this project**

* ModNet was described wrongly in the first version of the README. It does not adapt during operation.
* DeepOFDM uses 2 pilot symbols at the 3rd and 12th position as its reference. This is the same position as the DM-RS baseline of this project.
* DeepOFDM reports limited benefit of transmitter learning at low Doppler or with enough pilots, and substantial gains at high Doppler. This supports hypothesis H2.
* The channel adapter paper uses 3.5 GHz, 30 kHz and an uplink with one device antenna, like this project, but with 32 receive antennas.
