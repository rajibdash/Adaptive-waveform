# Glossary

**Author**: Rajib Dash

[Contents](../README.md#contents)

* **ACK, NACK:** Feedback: block received, or not received
* **ACLR:** Wanted power divided by power leaked into the next channel
* **Autoencoder:** Neural encoder, channel and neural decoder trained as one system
* **BLER, CRC:** Share of blocks with errors, and the checksum that finds them
* **Context:** Delay spread, Doppler spread and average SINR. They change slowly
* **CP, FFT:** Cyclic prefix, a copy of the symbol end. Fast Fourier transform, which creates and separates the subcarriers
* **CQI:** Channel quality report from the device
* **CSI:** The detailed channel at one moment. It changes quickly
* **CSI-RS and SRS:** Downlink and uplink reference signals used to measure the channel
* **CU, DU:** Central and distributed unit of a base station
* **DAPS, LTM:** Two fast handover types: two active cells, or a change by lower layers
* **DM-RS:** Pilots sent with the data, used to estimate the channel
* **EVM:** Error vector magnitude. Distance between the sent and the ideal symbols
* **F1, Xn, E2, O1, A1, NG:** Interfaces between base station parts, base stations, controllers and core network
* **FAPI:** Common interface between L1 and L2 software
* **gNB and UE:** 5G base station and user device
* **GPU:** Processor for training and running neural networks
* **HARQ:** Retransmission with combining of the received copies
* **ICI:** Inter-carrier interference. Subcarriers disturb each other
* **K2:** Number of slots between an uplink grant and the uplink data
* **LDPC:** The error correction code for 5G data
* **LLR:** Soft bit: the value of a bit and how certain it is
* **LMMSE:** Best linear estimate when noise and channel statistics are known
* **MCS:** Modulation and coding scheme, which sets the data rate
* **MLOps:** Managing models after design: data, training, release, monitoring and rollback
* **Mobility index:** Maximum Doppler shift divided by the subcarrier spacing
* **MPR:** Maximum power reduction. How far a device may lower its power to keep the signal clean
* **MU-MIMO:** Several devices served on the same time and frequency through different beams
* **Multipath profile:** Received power at each delay
* **N1, N2:** Shortest device processing time for downlink data, and for an uplink grant
* **Neural decoder:** The learned receiver part. Turns received symbols into soft bits. It is *not* the LDPC decoder
* **Neural encoder:** The learned transmitter part. Turns coded bits into symbols on the OFDM grid
* **OLLA:** Outer loop link adaptation. Corrects the SINR estimate from ACK and NACK results
* **PAPR:** Peak-to-average power ratio. High values waste amplifier power
* **PDSCH, PDCCH, PBCH:** Downlink channels for data, control and broadcast
* **PRB:** Physical resource block, 12 subcarriers
* **PRG:** Group of resource blocks that share the same precoding
* **PT-RS:** Reference signal that tracks phase noise
* **PUSCH, PUCCH, PRACH:** Uplink channels for data, control and first access
* **QPSK, QAM:** Standard constellations with 2 or more bits per symbol
* **RIC:** RAN intelligent controller, a network control platform
* **RLC, PDCP:** L2 layers above the MAC
* **RMS delay spread:** Typical width of the multipath profile
* **RRC, MAC CE, DCI:** Signaling at L3, L2 and L1, from slow to fast
* **Service class (5QI):** Number that sets the allowed delay and error rate of a data flow
* **SINR, INR:** Signal divided by interference plus noise. Interference divided by noise
* **Slice:** A logical network for one kind of service, such as broadband or factory control
* **SSB:** Synchronization signals and broadcast channel together
* **TDD, 7D1S2U:** Uplink and downlink take turns, here 7 downlink, 1 special and 2 uplink slots
* **TDL, CDL:** 3GPP channel models without angles, and with angles
* **TTI:** Transmission time interval. One slot in this project
* **UCI:** Uplink control information, such as ACK and channel reports
