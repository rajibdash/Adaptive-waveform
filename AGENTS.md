# Instructions for coding agents

Read [README.md](README.md) first. It explains the project in plain words. The work items, their
completion checks and the planned layout are in [docs/13-research-plan.md](docs/13-research-plan.md)
and [docs/14-project-structure.md](docs/14-project-structure.md).

Keep the README short and in plain sentences, without tables. Details belong in `docs/`.

## Scope

- Use only the OFDM waveform category: CP-OFDM, DFT-s-OFDM and learned waveforms on the OFDM structure. Do not add OTFS or AFDM.
- Use SINR, not SNR, in code, plots and documents. SINR = signal / (interference + noise).
- Use the 3GPP definition of ACLR: wanted power / leaked power, so higher is better.
- Condition the transmitter on slowly changing channel statistics, not on instantaneous CSI.

## Two kinds of agent

- This file is for coding agents that change the repository.
- The waveform control agent in `src/adaptive_waveform/agent/` is part of the product. Its safety rules must stay fixed code that learning cannot override. Every safety rule needs a test.

## Commands

```
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
cmake -S cpp -B build && cmake --build build
ctest --test-dir build --output-on-failure
```

Simulation and training need Linux. Use the Dockerfile.

## Working rules

- Work on one work item (WI) at a time, and use its completion check as the goal.
- Create a file from the planned layout only when its work item needs it.
- Python is the reference implementation. C++ must match it, tested with the shared files in `tests/reference/`.
- Read parameters from `configs/`. Do not write carrier, speed, SINR or limit values in code.
- Run the Python and C++ tests before reporting a task as finished, and report failures as they are.
- Never invent results, citations or 3GPP values. Give the source, or mark the value as open.
- Ask a person before changing `tests/reference/`, agreed values in `configs/`, or research conclusions.
- Do not commit files from `data/` or `results/`.
