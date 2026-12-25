# Security policy

**Author**: Rajib Dash

This is a research project and not a product. It must not be used in a live network. See the [disclaimer](README.md#15-disclaimer).

## Supported versions

There are no releases yet. Only the newest state of the `main` branch is maintained, and security fixes are made only there.

## Report a vulnerability

Please do not describe a security problem in a public issue, because others could use it before it is fixed.

1. Open the [Security tab](https://github.com/rajibdash/Adaptive-waveform/security) of the repository and choose **Report a vulnerability**. Only the maintainer can read this report.
2. If this button is missing, open an [issue](https://github.com/rajibdash/Adaptive-waveform/issues) that only asks for a private contact. Leave out all details of the problem.

Helpful information:

* the file or function, and the commit
* the steps to show the problem
* what an attacker could do with it

This is a small research project, so there is no guaranteed response time.

## What matters most here

* **Model files.** Load trained models only with the function `load` in [trainer.py](src/adaptive_waveform/training/trainer.py). It reads only weights and settings, so a model file cannot run code. Still, use only files from a source that you trust.
* **Safety rules of the control agent.** A way to make learning override a fixed safety rule is treated as a security problem. The rules are described in [control agent and model operation](docs/10-agent-and-mlops.md#waveform-control-agent).
* **Packages.** Problems in PyTorch, NumPy or other packages should be reported to those projects. Please tell us too if this project has to change its version.

Known gaps, such as missing signatures for model files, are listed in the [technical debt](docs/18-technical-debt.md).
