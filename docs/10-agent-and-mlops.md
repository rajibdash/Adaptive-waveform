[← Scheduler, K2 and interfaces](09-scheduler-and-interfaces.md) · [Contents](../README.md#contents) · [Requirements, budgets and KPIs →](11-system-engineering.md)

# 10. Control agent and model operation

**Author**: Rajib Dash · Step 10 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** How a waveform is chosen while the link runs, and how trained models are released and withdrawn.

**On this page**

* [Waveform control agent](#waveform-control-agent)
* [How MLOps influences L1](#how-mlops-influences-l1)

## Waveform control agent

The agent is the software that controls the adaptive waveform while the link is running. It sits in the MAC scheduler (L2), observes the link, picks a waveform, and learns from the result. The neural encoder and decoder *create and receive* the signal. The agent decides *which one to use, and when*.

**Diagram 24: agent control loop.**

![agent control loop](diagrams/24-agent-control-loop.png)

* **Observes:** Doppler, delay spread, SINR, power headroom, age of the context, time before the uplink data, decoder capacity, urgency of the data
* **Decides:** One waveform from the active list, at most every 20 ms by default
* **Reward:** Delivered bits divided by *all* resource elements, including pilots. A failed block gives 0
* **Learning method:** Contextual bandit: an average reward for each waveform in each group of similar link conditions, plus a bonus for waveforms with few results
* **Changing conditions:** Old results slowly lose weight
* **Delayed results:** Each decision keeps its context group, so a result can arrive many slots later

**Safety rules.** These are fixed code, and learning cannot override them:

* Context older than 100 ms, or an invalid measurement: use standard OFDM.
* Poor channel (SINR below −5 dB, or delay or Doppler outside the trained range): use the robust standard waveform, DFT-s-OFDM. It is left only when the SINR is 2 dB above the limit.
* Link not confirmed after a handover, beam change, lost connection or detected drift: use standard OFDM.
* Four failed blocks in a row on another waveform: use standard OFDM for 200 ms.
* Urgent data: use standard OFDM.
* Not enough preparation time for this K2, or no decoder capacity: the waveform is not offered.
* A retransmission always keeps the waveform of the first transmission.

The numbers are provisional and set in `configs/agent.yaml`.

**Why this method first.** A contextual bandit is small, fast and easy to inspect. It fits because a waveform choice has little effect on later link conditions. Deeper reinforcement learning has been studied for link adaptation, where generalization to unseen conditions is a main difficulty [55]. It can be compared later against this simpler agent. A large language model is not suitable inside this loop, because its response time and predictability do not fit L1 and L2 timing.

**How the agent works with other loops**

| Loop | Speed | Controls |
|---|---|---|
| Link adaptation | Every slot | MCS for the current waveform |
| **Waveform control agent** | Every 20 to 100 ms | Waveform |
| MLOps | Hours to weeks | Which trained models are available |

**Current state.** The code is in `agent/controller.py`, with tests for each safety rule, delayed learning and changing conditions. The tests use *invented* rewards, so they show that the logic works and say nothing about real waveform gains. Until WI-5 and WI-6 are finished, the agent can only choose between CP-OFDM and DFT-s-OFDM.

## How MLOps influences L1

MLOps covers what happens to a model after it is designed: data collection, training, release, monitoring and rollback. In L1 it matters more than in most software, because a wrong model breaks the radio link itself, and because the encoder and decoder sit in *different devices*.

**Diagram 25: model life cycle.**

![model life cycle](diagrams/25-model-life-cycle.png)

3GPP already describes a similar life cycle for AI in the network, with data collection, training, inference, monitoring and management, including switching and fallback to non-AI operation. For two-sided CSI compression, the control protocol covers model pairing, activation, fallback and version synchronization between vendors [24]. A learned waveform is also two-sided, so it needs the same functions.

**Influence on each L1 part**

| L1 part | How MLOps influences it | Rule |
|---|---|---|
| Neural encoder and decoder | A version mismatch between the two ends causes decoding failure | Release them as a pair, with one pair ID. The waveform index refers to that pair |
| Neural decoder alone | Can be updated without changing the transmitted signal | Shadow test it next to the conventional receiver on the same signal |
| Neural encoder alone | Cannot be shadow tested, because a changed signal is really transmitted | Check EVM, ACLR and PAPR offline first, then release to a few users |
| Beamforming | New antenna weights, tilt or beam sets change the channel seen by the model | Treat a beam configuration change as a trigger for revalidation |
| MU-MIMO | One user on an old version affects the joint decoder | Pair only users whose versions are compatible |
| Link adaptation | Each new model changes the SINR needed for a given BLER | Rebuild the SINR-to-BLER table for every release |
| HARQ | A model change during retransmissions gives soft bits on a different scale | Change versions only between HARQ processes, not inside one |
| Processing time | A larger model may miss the slot deadline | Worst-case C++ latency is a release condition |
| Fallback | Needed when monitoring detects a problem | Standard OFDM always stays available |

**Three time scales**

* **Every slot:** Waveform index, MCS, and the choice between neural and conventional receiver. *Where it runs:* C++ L1.
* **Seconds to minutes:** Monitoring decisions, model activation and deactivation. *Where it runs:* Network management.
* **Hours to weeks:** Data collection, retraining, validation and release. *Where it runs:* Python training environment.

Training never runs inside the slot deadline.

**What to monitor**

* CRC failure rate compared with the 10% target of link adaptation
* Soft-bit calibration: whether the confidence matches the real error rate
* Context outside the range used in training
* Inference time and missed deadlines
* Transmit EVM and ACLR

**Data and labels.** Bits that pass the CRC are nearly error-free labels, so they suit receiver training [34]. They carry a bias, because failed blocks are missing. Failed blocks must be recorded and counted separately. User data in recordings also needs privacy protection.

**Evidence.** One study benchmarks how DeepRx-type receivers behave when conditions drift away from training, and proposes detection with rollback to a conventional receiver [49]. In O-RAN tests, models degraded strongly after network reconfiguration, and preparing them *before* the change reduced AI downtime by 85% to 94% compared with reactive retraining [50].

**In this repository.** Each training run stores its configuration, data version, random seed, code version and metrics. Model tracking and registry tools are not chosen yet.

---

[← Scheduler, K2 and interfaces](09-scheduler-and-interfaces.md) · [Contents](../README.md#contents) · [Requirements, budgets and KPIs →](11-system-engineering.md)
