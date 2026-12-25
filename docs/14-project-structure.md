[← Research plan and work items](13-research-plan.md) · [Contents](../README.md#contents) · [Users and traffic: low latency, FWA and others →](15-users-and-traffic.md)

# 14. Project structure and risks

**Author**: Rajib Dash · Step 14 of 18 · [Glossary](glossary.md) · Numbers such as [5]: [references](references.md)

**In short:** Where the code lives, how it is built, and what could go wrong.

**On this page**

* [Project structure](#project-structure)
* [Risks](#risks)

## Project structure

> This is the planned layout. The base project and WI-2 exist: `pyproject.toml`, `Dockerfile`, the files in `configs/`, `config.py`, `context.py`, `channel/`, `phy/ofdm.py`, `agent/`, `cpp/` with the numerology calculations, tests for both languages, the calculation, dataset and check scripts, `AGENTS.md`, `CLAUDE.md`, and an empty `docs/literature_review.md`. Everything else is added when its work item starts.

```
Adaptive-waveform/
├── README.md
├── AGENTS.md                   Instructions for AI coding agents
├── CLAUDE.md                   Points Claude Code to AGENTS.md
├── pyproject.toml              Package definition and pinned dependencies
├── Dockerfile                  Linux environment, for CPU or GPU
├── configs/
│   ├── system.yaml             Carrier, bandwidth, subcarrier spacing, antennas
│   ├── channel.yaml            Delay spread, speed, SINR and interference grid, held-out cases
│   ├── constraints.yaml        PAPR and ACLR limits
│   ├── link.yaml               Pilots, HARQ and link adaptation (exists)
│   ├── agent.yaml              Safety limits and learning settings (exists)
│   ├── impairments.yaml        Frequency, timing and phase errors, power amplifier (exists)
│   ├── link_budget.yaml        Power, noise figure and margins (exists)
│   ├── training.yaml           Networks and their training (exists)
│   ├── robustness.yaml         Stress cases for trained networks (exists)
│   └── experiments/            One file per experiment, such as wi3_baselines.yaml
├── src/adaptive_waveform/
│   ├── config.py               Loads and validates the configuration files
│   ├── context.py              Delay, Doppler and SINR estimates
│   ├── channel/
│   │   ├── models.py           3GPP TDL-A to TDL-E channels with Doppler
│   │   ├── uplink.py           Complete uplink: amplifier, channel, interference, noise
│   │   ├── dataset.py          Saves and loads training, held-out and unseen channels
│   │   ├── blockage.py         Sudden loss of signal strength
│   │   ├── impairments.py      Frequency offset, phase noise, timing error, power amplifier
│   │   └── interference.py     Interference signal and SINR scaling
│   ├── phy/
│   │   ├── ofdm.py             Shared OFDM modulator and demodulator, with optional CP
│   │   ├── pusch.py            Uplink data with CP-OFDM or DFT-s-OFDM (exists)
│   │   ├── reference_signals.py  DM-RS (exists)
│   │   ├── coding.py           CRC, segmentation, rate matching and HARQ combining (exists)
│   │   ├── ldpc.py             LDPC encoder and decoder (exists)
│   │   ├── modulation.py       QAM, soft bits, scrambling, MCS and block sizes (exists)
│   │   ├── beamforming.py      Precoding, combining and PRG handling
│   │   └── lmmse.py            Conventional receiver (exists)
│   ├── models/
│   │   ├── encoder.py          Neural encoder, fixed or conditioned (exists)
│   │   ├── decoder.py          Neural decoder for one user (exists)
│   │   └── adapter.py          Channel adapter
│   ├── training/
│   │   ├── channel.py          Simplified channel for training (exists)
│   │   ├── trainer.py          End-to-end training (exists)
│   │   ├── evaluation.py       Fair comparison in the complete uplink (exists)
│   │   └── meta.py             Meta-learning
│   ├── mlops/
│   │   ├── registry.py         Encoder and decoder pairs with versions
│   │   ├── release_checks.py   BLER, EVM, ACLR and latency conditions
│   │   └── monitor.py          Drift detection and rollback decision
│   ├── agent/
│   │   └── controller.py       Waveform control agent with safety rules (exists)
│   ├── mac/
│   │   ├── scheduler.py        Waveform, MCS, K2 and decoder capacity for each slot
│   │   ├── signaling.py        RRC list, MAC CE activation and DCI index
│   │   └── l1_interface.py     Slot commands and reports between L2 and L1
│   ├── link/
│   │   ├── simulate.py         Complete link with HARQ (exists)
│   │   ├── adaptation.py       MCS selection and outer loop (exists)
│   │   └── fallback.py         Switch to conventional OFDM
│   ├── metrics.py              PAPR and ACLR (exists)
│   └── ota/                    Software-defined radio interface, capture and synchronization
├── cpp/
│   ├── CMakeLists.txt
│   ├── include/adaptive_waveform/   Public headers
│   ├── src/                    OFDM processing, neural receiver inference, radio I/O
│   └── tests/                  Checks against the same reference values as Python
├── scripts/
│   ├── check_papr_precoding.py  PAPR after beamforming (exists)
│   ├── make_channel_dataset.py  Writes the channel sets to data/ (exists)
│   ├── check_channel.py        Completion check of WI-2 (exists)
│   ├── make_results.py         Runs all checks and saves their output (exists)
│   ├── check_standard_link.py  Standard link against theory and 3GPP (exists)
│   ├── check_baseline.py       Throughput that a learned waveform must beat (exists)
│   ├── traffic_gain.py         Effect of fewer pilots on packets (exists)
│   ├── check_sounding.py       Context of one device from SRS (exists)
│   ├── check_poor_channel.py   Limits and context errors in poor channels (exists)
│   ├── check_adaptation_need.py  Best number of pilots for each channel (exists)
│   ├── check_blockage.py       Reaction time of the agent (exists)
│   ├── make_figures.py         Creates the figures of this document (exists)
│   ├── make_paper.py           Creates the research paper as a PDF (exists)
│   ├── link_budget.py          Path loss and range for each waveform (exists)
│   ├── capacity_tradeoff.py    Ideal capacity limits and effect of load (exists)
│   ├── train_waveforms.py      Trains one encoder and decoder pair (exists)
│   ├── evaluate_waveforms.py   Compares the trained pairs with the standard (exists)
│   ├── check_standard_choice.py  Is the standard signal in the comparison good? (exists)
│   └── plot.py                 Builds figures from saved results
├── tests/                      Reference curve, metric and channel statistics checks
│   └── reference/              Reference values shared by the Python and C++ tests
├── docs/
│   ├── 01-purpose.md to 18-technical-debt.md   Detail pages of the README
│   ├── results/                Saved output of all checks (exists)
│   ├── references.md, glossary.md
│   ├── diagrams/               Images of the diagrams, with their Mermaid source (exists)
│   ├── figures/                Result figures (exists)
│   ├── paper/                  Research paper: text and PDF (exists)
│   └── literature_review.md    Output of WI-1
├── .github/workflows/ci.yml    Runs all tests on GitHub
├── data/                       Channel datasets and captures, not in git
└── results/                    Checkpoints and raw results, not in git
```

**Design rules**

* **One OFDM modulator.** The baselines and the learned waveforms all use `phy/ofdm.py`. This enforces the OFDM-only scope and keeps comparisons fair.
* **One simulation loop.** Every scheme has the same interface and runs through `link/simulate.py`, with the same channels, SINR definition and metrics.
* **No fixed values in code.** Carrier frequency, speed range and limits come from `configs/`.
* **Reproducible results.** Each run saves its configuration, random seed and code version next to its results.

**Diagram 27: how the software parts work together.**

![how the software parts work together](diagrams/27-how-the-software-parts-work-together.png)

**Python and C++**

| Language | Used for | Reason |
|---|---|---|
| Python | Channel simulation, model design, training, evaluation and plots | Sionna and PyTorch are Python libraries |
| C++ (C++17) | OFDM processing, neural receiver inference, radio I/O and latency measurement | L1 deadlines need predictable execution time |

* Python is the reference. The C++ code must reproduce its results within a stated tolerance.
* Both languages test against the same files in `tests/reference/`.
* Trained models are exported to a file that the C++ code loads, so no model is written twice. The export format and inference library are chosen in WI-11.

**Coding agents**

This is separate from the [waveform control agent](10-agent-and-mlops.md#waveform-control-agent), which is part of the product.

AI coding agents can work in this repository. `AGENTS.md` gives them the project scope, commands and rules, and `CLAUDE.md` points Claude Code to the same file.

* One work item, or a smaller part of it, per task. The completion check in the work item table is the goal.
* An agent runs the Python and C++ tests before it reports a task as finished.
* An agent does not invent results, citations or 3GPP values. Unknown values stay marked as open.
* A person reviews changes to reference values, configuration limits and research conclusions.

**Where each work item lives**

* **WI-1:** `docs/literature_review.md`
* **WI-2:** `channel/`, `context.py`, `configs/channel.yaml`
* **WI-3:** `phy/`, `link/simulate.py`, `metrics.py`, `tests/`
* **WI-4:** `models/decoder.py`, `training/trainer.py`
* **WI-5:** `models/encoder.py`, `models/autoencoder.py`, `training/losses.py`
* **WI-6:** `models/`, `context.py`
* **WI-7:** `link/adaptation.py`, `mac/`, `link/fallback.py`, `context.py`
* **WI-8:** `models/adapter.py`, `training/meta.py`
* **WI-9:** `ota/`
* **WI-10:** `scripts/`, `results/`, `docs/`
* **WI-11:** `cpp/`, `tests/reference/`
* **WI-12:** `mlops/`, `link/fallback.py`
* **WI-14:** `agent/`, `mac/scheduler.py`, `configs/agent.yaml`
* **WI-13:** `phy/beamforming.py`, `models/`, `configs/system.yaml`

**Environment**

* Python 3.11 or newer, PyTorch, and Sionna. Sionna 2.2.1 requires PyTorch 2.9.1 or newer [35].
* Current PyTorch releases have no prebuilt package for Intel Macs. On such a machine, use the Linux container for development and small tests, and a Linux computer or cloud service with a GPU for training.

**Getting started**

```
# Configuration code and tests, on any computer
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/python scripts/make_channel_dataset.py
.venv/bin/python scripts/check_channel.py

# C++ code and tests, needs CMake 3.20 or newer and a C++17 compiler
cmake -S cpp -B build
cmake --build build
ctest --test-dir build --output-on-failure

# Full simulation environment, on a computer with Docker
docker build -t adaptive-waveform .
docker run --rm adaptive-waveform
```

**Build order:** environment and configuration, then WI-2, WI-3 and WI-4. The remaining folders are added when their work item starts. WI-1 runs in parallel.

## Risks

* **Little gain over OFDM with a neural receiver:** Report the regions with and without gain, since the boundary is itself a useful result
* **Poor performance on unseen or poor channels:** Held-out and poor channel tests, limits in the agent, site-specific fine-tuning [20] and OFDM fallback
* **Transmitter and receiver use different context:** Shared quantized context, protected signaling and fallback
* **Out-of-band emission or power amplifier distortion:** PAPR and ACLR constraints, and an amplifier model in training
* **Training data from over-the-air tests is noisy:** Prefer decoded bits to estimated channels as labels. Measured data helped an end-to-end receiver consistently, while a channel estimator got worse with fully measured training [34]

---

[← Research plan and work items](13-research-plan.md) · [Contents](../README.md#contents) · [Users and traffic: low latency, FWA and others →](15-users-and-traffic.md)
