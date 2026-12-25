[← The concept and published research](02-concept-and-research.md) · [Contents](../README.md#contents) · [The Layer 1 chain and frame →](04-layer-1-chain.md)

# 3. AI/ML in Layer 1

**Author**: Rajib Dash · Step 3 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** How neural networks behave inside a real-time radio receiver, and what that demands from the design.

**On this page**

* [How AI/ML behaves in L1](#how-aiml-behaves-in-l1)
* [Neural autoencoder: encoder and decoder](#neural-autoencoder-encoder-and-decoder)

## How AI/ML behaves in L1

A neural network in L1 is not used like a chatbot or an image classifier. It is one step in a signal chain that runs every 0.5 ms and may never be late. Seven properties follow from that.

### 1. Training and operation are separate

* **Training** runs offline on GPUs, for hours or days. Encoder and decoder learn together, because the decoder must learn to read exactly the signal that the encoder makes.
* **Operation (inference)** runs in the device and in the base station. The weights are frozen. Nothing learns inside L1 while a call is running.
* **What adapts during operation** is the *input*: the waveform index and the measured context. A new model arrives only as a tested release.

### 2. The network has fixed inputs and outputs

Sizes for the current settings: 612 subcarriers, 14 symbols, one receive antenna.

* **Encoder input:** the LDPC-coded and scrambled bits, for example 4 bits for each data position with 16QAM, and the waveform index.
* **Encoder output:** one complex value for each of the 612 × 14 = 8568 grid positions, with an average power of 1.
* **Decoder input:** the 8568 received complex values after the FFT, the known pilots with their positions, the noise level and the waveform index.
* **Decoder output:** one soft bit (LLR) for each coded bit. The sign is the bit decision, and the size is its certainty.

### 3. The soft bits must be honest

LDPC decoding and HARQ combining add up certainties. A network that is too confident does harm even if most of its decisions are right, because a wrong bit with high certainty cannot be corrected. So the project checks **calibration**: among all bits with a claimed error probability of 10%, about 10% must really be wrong. This is part of WI-4.

The training loss supports it. With binary cross-entropy in bits, the rate that an LDPC code can use is

$$R = Q_m \left(1 - \text{BCE}\right)$$

for $Q_m$ bits per symbol. Lower loss therefore means more data, not only fewer wrong bits.

### 4. The input size changes in every slot

The scheduler may give a device 4 resource blocks now and 51 in the next slot, with another MCS. One network must handle all cases. The design therefore uses convolutions, which slide over the grid and work for any width. Soft bits of unused modulation orders are masked.

### 5. The deadline is hard

The slowest inference counts, not the average. A late result is a lost block. In the proposed TDD pattern, 3.5 ms lie between the last uplink slot and the next grant.

**Example of the size.** A decoder with 8 residual blocks, each with two 3 × 3 convolutions and 64 channels, has about 0.6 million weights. It needs about 5 billion multiplications for one slot. With 2 uplink slots in every 5 ms this is about 2 trillion multiplications per second, for one antenna and one layer. That is why the decoder belongs in the base station, and why its capacity must be planned by the scheduler. This is an estimate for planning, not a finished design.

### 6. The network knows only what it was trained on

A formula-based receiver becomes worse gradually. A network can fail suddenly on a channel it has not seen. A neural receiver trained on generic 3GPP channels has performed *worse* than a conventional one at a real location [21]. Three measures follow:

* Some channel profiles, speeds and combinations are kept out of training and used only for tests.
* The agent allows a learned waveform only inside the trained range of delay, Doppler and SINR.
* Failed blocks and drifting soft-bit statistics lead back to standard OFDM.

### 7. The correct answer is known only sometimes

Training on real data needs the true bits. In a live network they are known when the CRC is correct: the decoded block can be encoded again and compared with the soft bits. Failed blocks have no known answer. Real training data is therefore biased toward *good* channels, although the network needs the bad ones most. Test calls with known data can fill that gap.

### One-sided and two-sided models

* **One-sided:** only the receiver is a network. The transmitted signal stays standard, so the base station vendor can introduce it alone. This is WI-4.
* **Two-sided:** encoder and decoder are a pair. Device and base station often come from different vendors, so both must agree on the pair, test it together and withdraw it together. This is WI-5 and WI-6, and the harder step for standardization.

The 3GPP Release 18 study on AI/ML for the air interface covered CSI feedback, beam management and positioning [62]. It did not cover a learned transmit waveform. For CSI compression, 3GPP already works on a two-sided model, and that work is the closest example to follow [25].

### Three learning loops at three speeds

* **Every slot:** no learning. The decoder calculates soft bits, and link adaptation corrects the MCS.
* **Every 20 to 100 ms:** the [control agent](10-agent-and-mlops.md#waveform-control-agent) learns *which* waveform works best for which channel. It never changes network weights.
* **Weeks:** new weights are trained, tested against release limits and installed as a pair. See [MLOps](10-agent-and-mlops.md#how-mlops-influences-l1).

## Neural autoencoder: encoder and decoder

An autoencoder is two neural networks trained together: an **encoder** that produces a representation, and a **decoder** that recovers the input from it. In this project the radio channel sits between them, so the representation must survive fading, Doppler, interference and noise.

This differs from an autoencoder for images, which *compresses* data. Here the encoder makes the signal *robust*.

**Diagram 8: training and operation.**

![training and operation](diagrams/08-training-and-operation.png)

| | Neural encoder $f_\theta$ | Neural decoder $g_\phi$ |
|---|---|---|
| Location, uplink | Device | Base station |
| Location, downlink | Base station | Device |
| Input | Coded bits and the waveform index | Received OFDM grid, remaining pilots and the waveform index |
| Output | One complex symbol per grid position, with normalized power | One soft bit (LLR) for each coded bit |
| Grid in the current configuration | 612 subcarriers × 14 symbols | The same grid, for each receive antenna or beam |
| Replaces | QAM mapping, and possibly pilots | Channel estimation, equalization and demapping |
| Does not replace | LDPC encoder, OFDM modulator, beamforming | LDPC decoder, HARQ combining, synchronization |
| Proposed first design | Learned constellation table for each waveform index, then a small convolutional network | Convolutional residual network over time and frequency |
| Main limit | Device power and complexity, PAPR and EVM | Processing time |

**Training loss.** Both networks minimize the binary cross-entropy between transmitted and estimated bits. Lower cross-entropy means a higher bit-wise mutual information, the rate that a conventional LDPC system can use [45].

**The gradient problem.** The encoder learns only if the gradient can pass back through the channel. A simulated channel allows this. A real channel does not, so over-the-air training needs one of these methods:

* Train in simulation, then fine-tune only the decoder on real data [6].
* Estimate the encoder gradient from transmissions and feedback [7].
* Use meta-learning to adapt with few pilots [8], [9].

**One-sided and two-sided use**

| Option | Learned part | Standard impact |
|---|---|---|
| Neural decoder only (WI-4) | Receiver | Can work with the standard transmitted signal |
| Autoencoder (WI-5 and WI-6) | Encoder and decoder | Both ends need matching versions and signaling |

---

[← The concept and published research](02-concept-and-research.md) · [Contents](../README.md#contents) · [The Layer 1 chain and frame →](04-layer-1-chain.md)
