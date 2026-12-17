# Show HN — A Windows runtime that retries CUDA allocation failures with CPU offload

https://github.com/waybe123/Low-VRAM-AI

I constrained a PyTorch worker to 1800 MiB on a 6 GB laptop GPU. It failed during generation. A second worker completed the same job under the same cap with sequential offload and matched the uncapped PNG. The pair took 57.56 seconds. I’m looking for independent reproductions and feedback on the estimator.

[Source](https://github.com/waybe123/Low-VRAM-AI) · [Download earlier Windows preview](https://github.com/waybe123/Low-VRAM-AI/releases/download/v0.2.0-preview/Low-VRAM-AI-Windows-x64-Portable.zip). Development results apply to source on main.
