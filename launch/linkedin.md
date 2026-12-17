# What does a smaller GPU footprint cost?

I built Low VRAM AI to measure this on a 6 GB Windows laptop. Sequential offload saved 2055 MiB of peak tensor allocation for one SD 1.5 workload. The same image took about seven seconds longer and used more host memory. I’ve shared the [method and measurements](https://github.com/waybe123/Low-VRAM-AI/blob/main/BENCHMARKS.md) for anyone testing similar hardware.

[Source](https://github.com/waybe123/Low-VRAM-AI) · [Download earlier Windows preview](https://github.com/waybe123/Low-VRAM-AI/releases/download/v0.2.0-preview/Low-VRAM-AI-Windows-x64-Portable.zip). Development results apply to source on main.
